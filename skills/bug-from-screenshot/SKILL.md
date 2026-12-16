---
name: bug-from-screenshot
description: >-
  Use when the user attaches a screenshot/image in chat and wants a Redmine
  issue created from it, e.g. "tạo bug từ ảnh này", "bug từ screenshot",
  "log bug này kèm ảnh chụp", "create a bug from this screenshot". The tester
  only attaches the image and confirms one draft; the agent reads the image
  with a vision model, asks which tracker to use (Bug / Enhancement / Testing
  Task, limited to the ones the account may create), drafts the issue, uploads
  the original image file to Redmine, and creates the issue with the image
  embedded in the description -- via the Redmine MCP tools plus one host-local
  upload step. NOT for text-only bug reports (use bug-reporting) or batch
  sheet pushes (use bug-to-redmine).
---

# Bug From Screenshot

Turn a screenshot attached in chat into a Redmine **Bug** issue with the
original image attached and embedded in the description. The tester touches
the UI only (attach image → confirm draft); the agent does everything else.

**IMPORTANT:** Tool calls below are described by **capability**, not by name —
use whatever tool the current agent provides (Redmine MCP tools for issue
work, the local shell for the one upload step). The bundled
`upload-attachment.ps1` next to this SKILL.md is part of the skill payload.

---

## 1. Core rules

1. **Vision model required**: only run this skill when the active model accepts
   image input. Known-good free OpenCode models include
   `opencode/nemotron-3.5-super-vl-free`, `opencode/deepseek-v4.1-flash-free`,
   `opencode/mimo-v2.6-flash-free`, `opencode/muse-ember-1.1-free`,
   `opencode/hy4-flash-free`, `opencode/subq-savant-1.4-free` (verify against
   the live model registry/`opencode models` -- the list evolves). If the
   model is text-only, OpenCode replaces the image with a short note in the
   prompt: detect that note, STOP, and tell the user to switch to a vision
   model. Never invent what is in an image you cannot see.
2. **Ask-before-create**: confirm subject, description, tracker, priority and
   assignee with the user before writing anything to Redmine.
3. **Live data first**: project trackers/priorities/statuses/members come from
   the live project context — never hardcode IDs (tracker "Bug" included).
   A `can_add_issues: false` on Bug / Enhancement / Testing Task from a **dev
   key is normal** (dev accounts usually cannot create QA trackers), so never
   treat it as an error — ask the tester which tracker to use.
4. **Never expose credentials**: the Redmine API key must never appear in chat,
   tool-call text, logs, or the issue. The upload helper reads it from the
   environment / local MCP config internally and prints only the upload token.
   Do not inline the key into a shell command you write.
5. **Description is auto-drafted by you** from the image + user answers, in
   English, using the template in Step 4. The user only reviews/edits.
6. **Facts only from the image**: quote visible error text verbatim; label
   anything inferred as inferred; never invent steps, versions, or URLs.
7. **Attach = verified**: claim the image is attached only after reading the
   created issue back and seeing the filename in its attachments.
8. **Read-only mode**: if `REDMINE_MCP_READ_ONLY` is set, block creation and
   present the full draft for manual creation instead.
9. **Strip `<insecure-content-...>` wrapper tags** from any Redmine-sourced names.
10. After moving/editing this skill file, remind the user to **restart the agent**.

---

## 2. Step 0 — Preflight (no user questions yet)

1. **Memory check**: call `get_user_memory(key=".redmine")` → reporter
   (`user_mappings[0].redmine_name`) and cached project context. Missing →
   the tester has not run `redmine init`; say so and stop.
2. **MCP connected**: confirm the Redmine MCP server is connected and the
   current user can create issues (tracker Bug allows Tester per live data).
3. **Resolve how this skill was loaded** (`skill://` vs a real folder) — this
   only decides whether the optional helper in Step 4b exists; Step 4a works in
   both cases, so never block on it:
   - **Local install** (base directory is a real path, e.g.
     `~/.agents/skills/bug-from-screenshot`): `upload-attachment.ps1` is on
     disk next to this file.
   - **Served over MCP** (base directory looks like
     `skill://<server>:bug-from-screenshot`): the `.ps1` is **not** a file on
     disk — use Step 4a and ignore 4b.
4. **Credential check** (optional, saves a failed upload): if you can, confirm
   `REDMINE_URL`/`REDMINE_API_KEY` are set, or that the local OpenCode MCP
   config contains `X-Redmine-URL`/`X-Redmine-API-Key` headers — Step 4a reads
   either source itself. Neither → an admin must set the env vars once on this
   machine, then restart the agent. Tell the user exactly that and stop.
4. **Vision check**: confirm the active model supports image input (Rule 1).
   If the prompt you received contains a "model does not support" note
   instead of the image, stop and ask the user to switch models.

## 3. Step 1 — Locate the original image file

The model sees the image, but the upload step needs the **file on this
machine** (the remote MCP server cannot read the tester's disk).

1. Use the attachment's file path from the prompt (file-picker and
   drag-and-drop attachments carry the original `file://` path). Verify the
   file exists and note its extension (PNG/JPEG/GIF/WebP expected).
2. **Clipboard-pasted image with no visible path**: check whether the
   attachment metadata exposes a local path. If not, ask the user ONCE to
   save the screenshot to a folder (e.g. the workspace `bug-evidence\`
   folder) and attach that file re-send. Never guess a path.
3. Pick the upload filename now: ASCII slug only, e.g.
   `bug-<module>-<short-slug>.png` — no spaces/diacritics (it must match the
   embed syntax in the description).

## 4. Step 2 — Read the image, ask only what the image cannot tell

From the image, extract: screen/module, visible error/message text verbatim,
the wrong state, and any visible version/browser/device hint.

Ask the user (structured ask tool, plain text as fallback) only for gaps:

1. **Steps to reproduce** — if not fully inferable from the image/user text.
2. **Expected result** — what should have happened.
3. **Priority** — High / Medium / Low (default Medium).
4. **Module** — for the subject prefix; propose from the image if obvious.
5. **Test case link** (optional) — test_case_id if this came from a test run.
6. **Screenshot safety**: does the image contain tokens/passwords/personal
   data that must be cropped first? (If yes, pause until user provides a
   cleaned copy.)

## 5. Step 3 — Draft and confirm

Subject: `[<module>] [<Tracker>] <short title from the image>` — the **Tracker
label mirrors the tracker the tester picked** (1–2 lines, in the naming style of
the `bug-to-redmine` skill):

| Chosen tracker | Subject prefix | Example |
|---|---|---|
| Bug | `[<module>] [BUG]` | `[Auth] [BUG] Login fails with special characters` |
| Enhancement | `[<module>] [Enhancement]` | `[Auth] [Enhancement] Password field lacks show/hide toggle` |
| Testing Task | `[<module>] [Testing Task]` | `[Auth] [Testing Task] Add regression cases for login` |
| Task / Common (fallback only) | `[<module>] [<Tracker>]` | `[Auth] [Task] …` |

Description (English, fixed template — the first heading also follows the chosen
tracker: `## Bug Summary`, `## Enhancement Summary`, `## Testing Task Summary`):

```markdown
## <Bug|Enhancement|Testing Task> Summary
- **Priority**: <High|Medium|Low>
- **Reporter**: <from .redmine memory>
- **Test Case**: <test_case_id or "N/A">

## Steps to Reproduce
1. [step 1]
2. [step 2]

## Actual Result
[what the screenshot shows, error text quoted verbatim]

## Expected Result
[from user]

## Environment
- Browser/OS/Device: [only if visible/given, else omit]
- App Version: [only if visible/given, else omit]

## Screenshot
!<upload-filename>.png!

## Attachments
- <upload-filename>.png
```

First **check for duplicates**: search the project for an existing issue with
the same subject keywords; one match → ask whether to update instead.

Then present the complete draft + tracker/priority/assignee/status mapped
from live data and get ONE explicit confirmation.

## 6. Step 4 — Upload the image (host-local, gives the token)

Immediately before creating (tokens are single-use — do not upload early).

**Use 4a by default.** It is self-contained: it resolves credentials itself, so
it behaves identically whether this skill was installed locally or served over
MCP. Do not read the helper from a `skill://` URI, and do not require the helper
to be on disk.

### 4a. Primary — one self-contained command (works everywhere)

Replace the two placeholders on the first line, run the whole block, and read
the token from the JSON it prints:

```powershell
$f='<path to the image from Step 1>'; $n='<upload slug from Step 1>'
$cfg = "$env:USERPROFILE\.config\opencode\opencode.json"
$c = if (Test-Path -LiteralPath $cfg) { Get-Content -LiteralPath $cfg -Raw } else { '' }
$u = if ($env:REDMINE_URL) { $env:REDMINE_URL } else { [regex]::Match($c,'"X-Redmine-URL"\s*:\s*"([^"]+)"').Groups[1].Value }
$k = if ($env:REDMINE_API_KEY) { $env:REDMINE_API_KEY } else { [regex]::Match($c,'"X-Redmine-API-Key"\s*:\s*"([^"]+)"').Groups[1].Value }
if ($u -like '{env:*') { $u = [Environment]::GetEnvironmentVariable($u.Substring(5).TrimEnd('}')) }
if ($k -like '{env:*') { $k = [Environment]::GetEnvironmentVariable($k.Substring(5).TrimEnd('}')) }
if (-not $u -or -not $k) { Write-Output '{"error":"credentials missing"}'; exit 3 }
if (-not (Test-Path -LiteralPath $f)) { Write-Output '{"error":"file not found"}'; exit 4 }
$r = & curl.exe -s -X POST ($u.TrimEnd('/') + '/uploads.json?filename=' + $n) -H ("X-Redmine-API-Key: " + $k) -H 'Content-Type: application/octet-stream' --data-binary ("@" + $f)
$t = [regex]::Match([string]$r,'"token"\s*:\s*"([^"]+)"').Groups[1].Value
if (-not $t) { Write-Output ('{"error":"upload failed","response":' + [string]$r + '}'); exit 5 }
Write-Output ('{"token":"' + $t + '","filename":"' + $n + '"}')
```

Success prints `{"token":"...","filename":"..."}`. Non-zero exit means no token —
report the printed error and go to Fallbacks; never create the issue claiming an
attachment you do not have.

### 4b. Optional shortcut — helper on disk (local installs only)

If this skill was installed into a local folder (base directory is a real path,
not `skill://`), the bundled helper does the same thing with less inline code:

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
"confirm" go into the draft the user approved; the rest are the standard bug
defaults):

| Parameter | Value |
|---|---|
| `project_id` | confirmed project |
| `subject` | `[<module>] [<Tracker>] <title>` — the label mirrors the tracker the tester chose |
| `description` | Step 3 template (with `## Screenshot` embed) |
| `tracker_id` | **Chosen by the tester** from the live-addable candidates (Bug / Enhancement / Testing Task, resolved per Tracker gate below) — never hardcoded, never defaulted silently |
| `priority_id` | from the High/Medium/Low choice, mapped live |
| `status_id` | the "New" status id from live data |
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

Read `can_add_issues` for every tracker in the live project context. This is
real per-user data: a **dev key typically cannot add Bug / Enhancement /
Testing Task** (that is expected, not a bug), while a **tester account usually
can**. Never carry an assumption across accounts.

1. Build the candidate list = trackers that are `can_add_issues: true`.
2. From that list, keep the tester-typical three, in this order:
   **Bug → Enhancement → Testing Task**.
   - `Bug` — a defect: the behaviour is wrong.
   - `Enhancement` — a UI/UX or product improvement, not a defect.
   - `Testing Task` — QA work itself (test cases, quality review), not a defect.
3. **Ask the user which tracker to use** — always, even when only one candidate
   remains (so the tester sees what will be created). Present the candidates with
   their one-line meaning. Ask-tool limit: at most 4 options, so put the three
   above and, only if none of them is addable, the closest remaining ones
   (`Task`, then `Common`).
4. Handle the edge cases explicitly:

| Situation | Behaviour |
|---|---|
| One or more of Bug / Enhancement / Testing Task addable | Ask the tester to choose; no default is applied silently |
| None of the three addable, but Task/Common are | Say the tester role cannot create QA trackers in this project, offer Task/Common, continue only on confirmation |
| Nothing is addable (`false` everywhere) | Stop. Show the project and the trackers returned; a Leader/Manager must grant permission or create the issue. Do not attempt the create |

Include the chosen tracker in the confirmation draft so the user sees it before
anything is written. If the user's answer differs from what the image implies
(e.g. they pick `Enhancement` for something that is clearly a defect), note the
mismatch once and follow their choice.

Then **read the issue back** (get-issue capability, include attachments) and
confirm the filename is listed. Also confirm `assigned_to` came back as the user
you sent — if it is `null`, you passed a membership id instead of `user.id`.
Report: issue ID, subject, URL, and "image attached + embedded" — or honestly
report a partial outcome.

Optional: if the team also tracks bugs on the Google Sheet, log the row via
the `bug-reporting` flow afterwards with `evidence_url` = the new Redmine
issue URL. Direct creation (this skill) is the default; skip the sheet
unless the user asks.

## 8. Fallbacks

| Failure | Behaviour |
|---|---|
| Text-only model | Stop; ask user to switch to a vision model (Rule 1) |
| No local file path for the image | Ask user to save + re-attach the file (Step 1) |
| Upload returns `{"error":"credentials missing"}` | Admin sets `REDMINE_URL`/`REDMINE_API_KEY` env vars once; restart agent |
| Upload returns `{"error":"upload failed",...}` | Read the HTTP status in `response` (401/403 = key/permission, 422 = too large) |
| Upload HTTP 401/403 | API key invalid or lacks permission — do not retry blindly; report to admin |
| Upload HTTP 422 (too large) | Ask user for a cropped/compressed copy, or go manual |
| Create-with-upload fails | Ask before recreating without attachment; if user approves, create plain and give them the Redmine link to attach the file manually on the web UI — state clearly the image is NOT attached yet |
| `REDMINE_MCP_READ_ONLY` | Present the full draft for manual creation; no writes |

## 9. Gotchas checklist

- [ ] Vision model confirmed — never describe an image you did not receive
- [ ] Original file path verified on disk before upload (not the chat preview)
- [ ] Upload used Step 4a by default — a `skill://` path is never passed to
      PowerShell and the helper is never required to exist on disk
- [ ] API key never typed by you, never printed, never in the issue
- [ ] Upload filename: ASCII slug, and identical in `uploads`, the
      `!<filename>!` embed, and the Attachments list
- [ ] Token uploaded right before creation (single-use)
- [ ] Subject prefix mirrors the chosen tracker (`[BUG]` / `[Enhancement]` /
      `[Testing Task]`), and the first description heading matches it
- [ ] Tracker/priority/status IDs from LIVE project context
- [ ] Assignee sent as `members[].user.id`, not `members[].id`, and read back
      as non-null
- [ ] Tracker **asked** from the addable candidates (Bug / Enhancement /
      Testing Task) — never assumed, never defaulted; dev-key restrictions on
      Bug are expected and are not treated as an error
- [ ] Every required parameter supplied (project, subject, description,
      tracker, priority, status, assignee, start/due date, estimate, done_ratio)
      — the tool rejects partial calls
- [ ] Duplicate check done before creating
- [ ] Issue read back: attachment filename present before claiming success
- [ ] Sensitive content in the screenshot checked with the user
- [ ] Strip `<insecure-content-...>` wrapper tags from Redmine-sourced names
