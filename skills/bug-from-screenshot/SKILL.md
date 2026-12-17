---
name: bug-from-screenshot
description: >-
  Use when the tester attaches a screenshot/image in chat and wants a Redmine CSE
  issue created from it, e.g. "tạo bug từ ảnh này", "bug từ screenshot",
  "log bug này kèm ảnh chụp", "create a bug from this screenshot". The tester
  only attaches the image and confirms one draft; the agent reads the image with
  a vision model, asks which tracker to use (Bug / Feature / Testing Task,
  limited to what the account may create), drafts the Vietnamese issue
  description from the CSE template, uploads the original image file to Redmine,
  and creates the issue with the image embedded -- via the Redmine MCP tools plus
  one host-local upload step. NOT for text-only bug reports (use bug-reporting)
  or batch sheet pushes (use bug-to-redmine).
---

# Bug From Screenshot (Redmine CSE)

Turn a screenshot attached in chat into a Redmine CSE issue with the original
image attached and embedded in the description. The tester touches the UI only
(attach image → confirm draft); the agent does everything else.

**IMPORTANT:** Tool calls below are described by **capability**, not by name — use
whatever tool the current agent provides (Redmine MCP tools for issue work, the
local shell for the one upload step). The bundled `upload-attachment.ps1` next to
this SKILL.md is part of the skill payload.

## Flow at a glance

```mermaid
flowchart TD
    A["Tester attaches image<br/>+ asks for an issue"] --> B{"Vision model?"}
    B -->|No| X["STOP: switch to a vision model"]
    B -->|Yes| C["Step 0: preflight<br/>live get_project_issue_context<br/>memory optional"]
    C --> D["Step 1: locate the original<br/>image file on this machine"]
    D --> E["Step 2: read the image<br/>ask only missing facts:<br/>steps, expected, priority,<br/>module, severity, TC link"]
    E --> F["Step 3: draft subject + description<br/>Vietnamese CSE template<br/>for the chosen tracker"]
    F --> G{"Duplicate issue<br/>already exists?"}
    G -->|Yes| H["Ask: update the existing issue?"]
    G -->|No| I["Show ONE confirmation draft<br/>tracker / priority / assignee"]
    I --> J["Step 4: upload image<br/>POST /uploads.json -> token"]
    J --> K["Step 5: create issue<br/>extra_fields.uploads<br/>+ !filename! embed"]
    K --> L["Read issue back<br/>attachment + assignee present"]
    L --> M["Report issue ID + URL<br/>or honest partial result"]
```

---

## 1. Core rules

1. **Vision model required**: only run this skill when the active model accepts
   image input. Known-good free OpenCode models include
   `opencode/nemotron-3.5-super-vl-free`, `opencode/deepseek-v4.1-flash-free`,
   `opencode/mimo-v2.6-flash-free`, `opencode/muse-ember-1.1-free`,
   `opencode/hy4-flash-free`, `opencode/subq-savant-1.4-free` (verify against the
   live registry/`opencode models` — the list evolves). If the model is text-only,
   OpenCode replaces the image with a short note: detect that note, STOP, and ask
   the user to switch to a vision model. Never invent what is in an image you
   cannot see.
2. **Ask-before-create**: confirm subject, description, tracker, priority and
   assignee with the user before writing anything to Redmine.
3. **Live data first**: project trackers/priorities/statuses/members come from the
   live project context (`get_project_issue_context`) — never hardcode IDs, the
   tracker `Bug` included. CSE has **no `Enhancement` tracker**: the product
   improvement tracker here is `Feature`. A `can_add_issues: false` on
   Bug / Feature / Testing Task from a **dev key is normal** (dev accounts usually
   cannot create QA trackers), so never treat it as an error — ask the tester.
4. **Never expose credentials**: the Redmine API key must never appear in chat,
   tool-call text, logs, or the issue. The upload step reads it from the
   environment / local MCP config internally and prints only the upload token. Do
   not inline the key into a shell command you write.
5. **Description is auto-drafted by you** from the image + user answers, in
   **Vietnamese**, following the CSE template for the chosen tracker (Step 3). The
   user only reviews/edits.
6. **Facts only from the image**: quote visible error text verbatim; label anything
   inferred as inferred; never invent steps, versions, or URLs.
7. **Attach = verified**: claim the image is attached only after reading the
   created issue back and seeing the filename in its attachments.
8. **Read-only mode**: if `REDMINE_MCP_READ_ONLY` is set, block creation and present
   the full draft for manual creation instead.
9. **Strip `<insecure-content-...>` wrapper tags** from Redmine-sourced names.
10. After moving/editing this skill file, remind the user to **restart the agent**.

---

## 2. Step 0 — Preflight (no user questions yet)

1. **Context (memory optional — never a blocker)**: gather the reporter and
   project context from **live MCP data** first. Some MCP builds expose a memory
   tool (`get_user_memory` / `set_user_memory`); the public `redmine-render`
   server does not. If the tool exists and has `key=".redmine"`, use it as a
   shortcut for the reporter (`user_mappings[0].redmine_name`) and cached
   project. **If the memory tool is missing or the entry is absent, do NOT stop**
   — continue with live calls:
   - reporter = the current user from `get_project_issue_context`
     (`current_user`) or the project members.
   - project context (trackers, priorities, statuses, members, custom fields) =
     `get_project_issue_context(project_id)`.
   - target project unknown → use the local `.redmine` file at the workspace root
     if present, else list projects (`list_redmine_projects`) or ask the tester
     once.
   Running `redmine-init` is optional and only fills a cache; never require it.
2. **MCP connected**: confirm the Redmine MCP server is connected and the current
   user can create issues in the target project.
3. **Upload path**: Step 4a is self-contained and always works. Only if this skill
   was installed into a real folder does the optional helper in 4b also exist.
4. **Credential check** (optional, saves a failed upload): confirm `REDMINE_URL` /
   `REDMINE_API_KEY` are set, or that the local OpenCode MCP config has
   `X-Redmine-URL` / `X-Redmine-API-Key` headers. **CSE gotcha:** the on-prem MCP
   entry often points at an internal host (`http://redmine:3000`,
   `http://10.80.80.8`). The upload runs on the tester's machine, so it needs the
   public URL — prefer `REDMINE_URL=https://redminecse.duytan.edu.vn`. If only an
   internal host is available, ask an admin to set the env vars once and restart
   the agent, then stop.
5. **Vision check**: confirm the active model supports image input (Rule 1). If the
   prompt contains a "model does not support" note instead of the image, stop and
   ask the user to switch models.

## 3. Step 1 — Locate the original image file

The model sees the image, but the upload step needs the **file on this machine**
(the remote MCP server cannot read the tester's disk).

1. Use the attachment's file path from the prompt (file-picker and drag-and-drop
   attachments carry the original path). Verify the file exists and note its
   extension (PNG/JPEG/GIF/WebP expected).
2. **Clipboard-pasted image with no visible path**: check the attachment metadata
   for a local path. If there is none, ask the user ONCE to save the screenshot to
   a folder (e.g. the workspace `bug-evidence\` folder) and attach that file again.
   Never guess a path.
3. Pick the upload filename now: ASCII slug only, e.g.
   `bug-<module>-<short-slug>.png` — no spaces/diacritics (it must match the embed
   syntax in the description).

## 4. Step 2 — Read the image, ask only what the image cannot tell

From the image, extract: screen/module, visible error/message text verbatim, the
wrong state, and any visible version/browser/device hint.

Ask the user (structured ask tool, plain text as fallback) only for gaps:

1. **Các bước tái hiện** — if not fully inferable from the image/user text.
2. **Kết quả mong đợi** — what should have happened.
3. **Priority** — Low / Normal / High / Urgent (default Normal; CSE also has
   `Immediate`, use it only when the tester says production is down).
4. **Module** — for the subject prefix; propose from the image if obvious.
5. **Severity** — Blocker / Critical / Major / Minor (CSE bug template field).
6. **Test case link** (optional) — `TC-xxx` if this came from a test run.
7. **Screenshot safety**: does the image contain tokens/passwords/personal data
   that must be cropped first? (If yes, pause until the user provides a cleaned
   copy.)

## 5. Step 3 — Draft and confirm

Subject: `[<Module>] [<Tracker>] <short title from the image>` — keeps the CSE rule
that the subject starts with `[Module]` (see `docs/ISSUE_WRITING_GUIDELINE.md`) and
mirrors the tracker the tester picked:

| Chosen tracker | Subject prefix | Example |
|---|---|---|
| Bug | `[<Module>] [Bug]` | `[Auth] [Bug] Đăng nhập báo sai mật khẩu với tài khoản hợp lệ` |
| Feature | `[<Module>] [Feature]` | `[Auth] [Feature] Thêm nút hiện/ẩn mật khẩu ở form đăng nhập` |
| Testing Task | `[<Module>] [Testing Task]` | `[Auth] [Testing Task] Bổ sung test case hồi quy cho luồng đăng nhập` |
| Task / Common (fallback only) | `[<Module>] [<Tracker>]` | `[Auth] [Task] …` |

Description — **Vietnamese**, following the CSE template for the chosen tracker
(the same headings Redmine CSE enforces when
`REDMINE_ENFORCE_ISSUE_TEMPLATE=true`, plus the screenshot section).

**Bug:**

```markdown
## Mục tiêu
- <bug ảnh hưởng tới người dùng/chức năng nào — 1–2 dòng>

## Môi trường
- App version: <chỉ ghi khi thấy/được cho biết>
- Browser/OS/Device: <chỉ ghi khi thấy/được cho biết>
- Tài khoản/role: <role dùng khi tái hiện>

## Bước tái hiện
1. [bước 1]
2. [bước 2]
3. [bước 3]

## Kết quả hiện tại
- <hành vi thực tế; trích nguyên văn thông báo lỗi trong ảnh>

## Kết quả mong đợi
- <hành vi đúng mong muốn>

## Mức độ ảnh hưởng
- Severity: <Blocker|Critical|Major|Minor>
- Phạm vi ảnh hưởng: <màn hình/luồng bị ảnh hưởng>

## Tiêu chí chấp nhận
- [ ] Bug không còn tái hiện theo các bước trên
- [ ] Không gây regression các luồng liên quan

## Ảnh chụp màn hình
!<upload-filename>.png!

## Đính kèm
- <upload-filename>.png
```

**Feature** (use the CSE Feature template, same screenshot section):

```markdown
## Bối cảnh
## User story
- As a ...
- I want ...
- So that ...
## Phạm vi
- In scope:
- Out of scope:
## Đề xuất giải pháp
## Dữ liệu và tích hợp liên quan
## Tiêu chí chấp nhận
- [ ] AC1:
## Đo lường thành công
## Ảnh chụp màn hình
!<upload-filename>.png!
```

**Testing Task:**

```markdown
## Mục tiêu
- <phạm vi kiểm thử được giao>
## Phạm vi kiểm thử
- In scope:
- Out of scope:
## Các bước kiểm thử
1.
## Tiêu chí hoàn thành
- [ ] Test case đã cập nhật/chạy xong
- [ ] Kết quả ghi lại trong sheet/báo cáo
## Ảnh chụp màn hình
!<upload-filename>.png!
```

First **check for duplicates**: search the project for an existing issue with the
same subject keywords; one match → ask whether to update instead.

Then present the complete draft + tracker/priority/assignee/status mapped from live
data and get ONE explicit confirmation.

## 6. Step 4 — Upload the image (host-local, gives the token)

Immediately before creating (tokens are single-use — do not upload early).

**Use 4a by default.** It is self-contained: it resolves credentials itself, so it
behaves identically whether this skill was installed locally or served over MCP. Do
not read the helper from a `skill://` URI, and do not require the helper to be on
disk.

### 4a. Primary — one self-contained command (works everywhere)

Replace the two placeholders on the first line, run the whole block, and read the
token from the JSON it prints:

```powershell
$f='<path to the image from Step 1>'; $n='<upload slug from Step 1>'
$cfg = "$env:USERPROFILE\.config\opencode\opencode.json"
$c = if (Test-Path -LiteralPath $cfg) { Get-Content -LiteralPath $cfg -Raw } else { '' }
$k = if ($env:REDMINE_API_KEY) { $env:REDMINE_API_KEY } else { [regex]::Match($c,'"X-Redmine-API-Key"\s*:\s*"([^"]+)"').Groups[1].Value }
$rawU = $env:REDMINE_URL
$urls = @([regex]::Matches($c,'"X-Redmine-URL"\s*:\s*"([^"]+)"') | ForEach-Object { $_.Groups[1].Value })
$u = $rawU
if (-not $u) {
  $u = $urls | Where-Object { $_ -match '^https?://[^/:]+\.[^/:]+' } | Select-Object -First 1
}
if ($u -like '{env:*') { $u = [Environment]::GetEnvironmentVariable($u.Substring(5).TrimEnd('}')) }
if ($k -like '{env:*') { $k = [Environment]::GetEnvironmentVariable($k.Substring(5).TrimEnd('}')) }
if (-not $u -and ($rawU -or $urls.Count -gt 0)) { Write-Output '{"error":"internal host","hint":"set REDMINE_URL to the public URL"}'; exit 6 }
if (-not $u -or -not $k) { Write-Output '{"error":"credentials missing"}'; exit 3 }
if (-not (Test-Path -LiteralPath $f)) { Write-Output '{"error":"file not found"}'; exit 4 }
$r = & curl.exe -s -S -X POST ($u.TrimEnd('/') + '/uploads.json?filename=' + $n) -H ("X-Redmine-API-Key: " + $k) -H 'Content-Type: application/octet-stream' --data-binary ("@" + $f) 2>&1
$t = [regex]::Match([string]$r,'"token"\s*:\s*"([^"]+)"').Groups[1].Value
if (-not $t) { Write-Output ('{"error":"upload failed","response":' + [string]$r + '}'); exit 5 }
Write-Output ('{"token":"' + $t + '","filename":"' + $n + '"}')
```

Success prints `{"token":"...","filename":"..."}`. Non-zero exit means no token —
report the printed error and go to Fallbacks; never create the issue claiming an
attachment you do not have.

**CSE-specific behaviour of this block** (why it does not just take the first
header it finds):

- `REDMINE_URL` wins when set. It is the only option that is guaranteed usable from
  a laptop.
- With no env var, it scans **all** `X-Redmine-URL` values in the config and picks
  the first **public-looking** one (`host` contains a dot), skipping the
  container/LAN entries such as `http://redmine:3000`. Nothing public found →
  `{"error":"internal host"}` with exit code 6: set `REDMINE_URL` and retry.
- An internal URL that came from `REDMINE_URL` itself is respected, so local
  testing against `http://127.0.0.1:8088` still works.

### 4b. Optional shortcut — helper on disk (local installs only)

If this skill was installed into a real folder (not `skill://`), the bundled helper
does the same thing with less inline code:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill-dir>\upload-attachment.ps1" `
  -FilePath "<path from Step 1>" -UploadFilename "<slug from Step 1>"
```

Output is `{"token":"...","filename":"...","content_type":"..."}`. If the file is
not on disk (skill served over MCP), ignore this section and use 4a — never
materialize or execute a `skill://` path.

## 7. Step 5 — Create the issue via MCP, then verify

Create the issue with the Redmine MCP (create-issue capability). The tool takes
dedicated **required** parameters — supply every one of them (values marked
"confirm" go into the draft the user approved):

| Parameter | Value |
|---|---|
| `project_id` | confirmed project |
| `subject` | `[<Module>] [<Tracker>] <title>` — mirrors the tracker the tester chose |
| `description` | Step 3 template (with the `## Ảnh chụp màn hình` embed) |
| `tracker_id` | **chosen by the tester** from the live-addable candidates (Bug / Feature / Testing Task) — never hardcoded, never defaulted silently |
| `priority_id` | from the Low/Normal/High/Urgent choice, mapped live (CSE: 1 Low, 2 Normal, 3 High, 4 Urgent, 5 Immediate — still verify against live data) |
| `status_id` | the `New` status id from live data |
| `assigned_to_id` | live **user** id — `members[].user.id`, **not** `members[].id` (that is the membership id; Redmine silently ignores it and the issue ends up unassigned). Only when the user confirmed an assignee; otherwise ask (the parameter is required, so confirm rather than guess) |
| `start_date` | today (`YYYY-MM-DD`) |
| `due_date` | today + 1 day (propose; let the user adjust) |
| `estimated_hours` | 0 for a bug report unless the user says otherwise |
| `done_ratio` | `0` |
| `fields` | optional extras only: `category_id`, `fixed_version_id`, `custom_fields` |
| `extra_fields` | `{"uploads":[{"token":"<token>","filename":"<slug>.png","content_type":"image/png"}]}` |

If the tool rejects the call because a required custom field is missing, fetch
project context with that `tracker_id` and ask the user for the value — do not
retry blindly.

### Tracker gate (always ask — never assume)

Read `can_add_issues` for every tracker in the live project context. This is real
per-user data: a **dev key typically cannot add Bug / Feature / Testing Task**,
while a **tester account usually can**. Never carry an assumption across accounts.

1. Build the candidate list = trackers that are `can_add_issues: true`.
2. From that list keep the tester-typical three, in this order:
   **Bug → Feature → Testing Task**.
   - `Bug` — a defect: the behaviour is wrong.
   - `Feature` — a product/UX improvement or a large item, not a defect. (CSE has
     no `Enhancement`; do not offer one.)
   - `Testing Task` — QA work itself (test cases, quality review), not a defect.
3. **Ask the user which tracker to use** — always, even when only one candidate
   remains. Ask-tool limit: at most 4 options, so put the three above and, only if
   none is addable, the closest remaining ones (`Task`, then `Common`).
4. Handle the edge cases explicitly:

| Situation | Behaviour |
|---|---|
| One or more of Bug / Feature / Testing Task addable | Ask the tester to choose; no default is applied silently |
| None of the three addable, but Task/Common are | Say the account cannot create QA trackers in this project, offer Task/Common, continue only on confirmation |
| Nothing is addable (`false` everywhere) | Stop. Show the project and the trackers returned; a Leader/Manager must grant permission or create the issue. Do not attempt the create |

Include the chosen tracker in the confirmation draft so the user sees it before
anything is written. If the answer differs from what the image implies (e.g. they
pick `Feature` for something that is clearly a defect), note the mismatch once and
follow their choice.

Then **read the issue back** (get-issue capability, include attachments) and confirm
the filename is listed. Also confirm `assigned_to` came back as the user you sent —
if it is `null`, you passed a membership id instead of `user.id`. Report: issue ID,
subject, URL, and "image attached + embedded" — or honestly report a partial
outcome.

Optional: if the team also tracks bugs on the Google Sheet, log the row via the
`bug-reporting` flow afterwards with `evidence_url` = the new Redmine issue URL.
Direct creation (this skill) is the default; skip the sheet unless the user asks.

## 8. Fallbacks

| Failure | Behaviour |
|---|---|
| Text-only model | Stop; ask user to switch to a vision model (Rule 1) |
| Memory tool unavailable / `.redmine` memory missing | Continue with live `get_project_issue_context` + `current_user`; never stop and never require `redmine-init` |
| No local file path for the image | Ask user to save + re-attach the file (Step 1) |
| Upload returns `{"error":"credentials missing"}` | Admin sets `REDMINE_URL`/`REDMINE_API_KEY` env vars once; restart agent |
| Upload returns `{"error":"internal host",...}` | Config points at `redmine:3000` / `10.80.80.8`; set `REDMINE_URL` to the public URL and retry |
| Upload returns `{"error":"upload failed",...}` | Read the HTTP status in `response` (401/403 = key/permission, 422 = too large) |
| Upload HTTP 401/403 | API key invalid or lacks permission — do not retry blindly; report to admin |
| Upload HTTP 422 (too large) | Ask user for a cropped/compressed copy, or go manual |
| Create-with-upload fails | Ask before recreating without the attachment; if the user approves, create plain and give them the Redmine link to attach the file manually on the web UI — state clearly the image is NOT attached yet |
| `REDMINE_MCP_READ_ONLY` | Present the full draft for manual creation; no writes |

## 9. Gotchas checklist

- [ ] Vision model confirmed — never describe an image you did not receive
- [ ] Preflight used live `get_project_issue_context` (memory tool/`.redmine` entry is optional, never blocks)
- [ ] Original file path verified on disk before upload (not the chat preview)
- [ ] Upload used Step 4a by default — a `skill://` path is never passed to
      PowerShell and the helper is never required to exist on disk
- [ ] Upload host is the **public** Redmine URL, not `redmine:3000` / `10.80.80.8`
- [ ] API key never typed by you, never printed, never in the issue
- [ ] Upload filename: ASCII slug, identical in `uploads`, the `!<filename>!`
      embed, and the attachments list
- [ ] Token uploaded right before creation (single-use)
- [ ] Subject prefix mirrors the chosen tracker (`[Bug]` / `[Feature]` /
      `[Testing Task]`) and starts with `[Module]`
- [ ] Description uses the **Vietnamese CSE template** for that tracker, with the
      `## Ảnh chụp màn hình` section
- [ ] Tracker/priority/status IDs from LIVE project context
- [ ] Assignee sent as `members[].user.id`, not `members[].id`, and read back as
      non-null
- [ ] Tracker **asked** from the addable candidates — never assumed, never
      defaulted; dev-key restrictions are expected and are not an error
- [ ] Every required parameter supplied (project, subject, description, tracker,
      priority, status, assignee, start/due date, estimate, done_ratio) — the tool
      rejects partial calls
- [ ] Duplicate check done before creating
- [ ] Issue read back: attachment filename present before claiming success
- [ ] Sensitive content in the screenshot checked with the user
- [ ] Strip `<insecure-content-...>` wrapper tags from Redmine-sourced names
