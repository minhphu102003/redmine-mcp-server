# Bug from screenshot on OpenCode Desktop

A guide for **testers who work only in the Desktop app**. You attach a screenshot,
confirm one draft, and the agent creates the Redmine issue with the image attached
and embedded in the description. No terminal, no JSON editing.

Agent-facing instructions live in
[`skills/bug-from-screenshot/SKILL.md`](../skills/bug-from-screenshot/SKILL.md).
This page is for humans setting it up and using it.

---

## 1. What it does

| Step | Who | What happens |
|---|---|---|
| 1 | Tester | Attaches a screenshot in chat (+ a short note if needed) |
| 2 | Agent | Reads the image with a vision model and asks only what the image cannot tell (steps, expected result, priority, module) |
| 3 | Agent | Asks which tracker to use (Bug / Enhancement / Testing Task), then drafts the subject + English description and checks for duplicates |
| 4 | Tester | Confirms the draft once in chat |
| 5 | Agent | Uploads the original image file to Redmine and creates the issue with the image embedded |
| 6 | Agent | Reads the issue back and reports the link, confirming the attachment is there |

The only manual work left is attaching the picture and clicking "yes" on the draft.

---

## 2. Before you start

Checklist (one-time, per machine):

- [ ] **OpenCode Desktop** installed (v2.x). The CLI works too; the flow is the same.
- [ ] **Redmine MCP server connected** — `/mcps` in OpenCode shows the Redmine
      server as `connected`. If it needs a sign-in, finish that first.
- [ ] **A vision model selected.** Free options on the OpenCode provider:
      `opencode/nemotron-3.5-super-vl-free`, `opencode/deepseek-v4.1-flash-free`,
      `opencode/mimo-v2.6-flash-free`, `opencode/muse-ember-1.1-free`,
      `opencode/hy4-flash-free`, `opencode/subq-savant-1.4-free`.
      A text-only model cannot see the screenshot (see Troubleshooting).
- [ ] **Redmine account that may create the tracker you need.** A dev account
      often cannot create `Bug` / `Enhancement` / `Testing Task`; a tester account
      usually can. The skill only offers trackers your account is allowed to use.
- [ ] **Upload credentials** — one of the two options in section 4.

---

## 3. Install the skill

### Option A — this skill only (one command)

```powershell
irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skill-bug-from-screenshot.ps1 | iex
```

It downloads `SKILL.md` + `upload-attachment.ps1` into
`%USERPROFILE%\.config\opencode\skills\bug-from-screenshot`, the global folder
OpenCode scans automatically. Nothing else to configure.

### Option B — all QA skills

```powershell
irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skills-tester.ps1 | iex
```

### Option C — served by the MCP server (no local files)

If the server image includes the skill, enable MCP skills once and restart OpenCode:

```jsonc
{
  "experimental": { "mcp_skills": true }
}
```

The skill then appears as `redmine:bug-from-screenshot` and updates whenever the
image is rebuilt. Over MCP the helper script is not a file on disk; the skill's
primary upload command is self-contained and does not need it.

### Verify it loaded

```powershell
opencode api get /api/skill
```

Look for `bug-from-screenshot` (local install) or `redmine:bug-from-screenshot`
(MCP). Skills hot-reload; if the list looks stale, run `/reload` in OpenCode.

---

## 4. Upload credentials (one-time)

The upload step runs on your machine, so it needs the Redmine URL and API key.
The skill resolves them itself, in this order:

1. **Environment variables (recommended)**

   Set once in Windows → *Edit environment variables for your account*:

   | Variable | Value |
   |---|---|
   | `REDMINE_URL` | e.g. `https://redminecse.duytan.edu.vn` |
   | `REDMINE_API_KEY` | your key from Redmine → *My account* → *API access key* |

   Restart OpenCode after setting them.

2. **Existing OpenCode MCP config** — if your Redmine MCP entry already sends
   `X-Redmine-URL` and `X-Redmine-API-Key` headers (`~/.config/opencode/opencode.json`),
   the skill reads them from there. Both literal values and `{env:NAME}` placeholders work.

Check that one of the two is reachable:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\.config\opencode\skills\bug-from-screenshot\upload-attachment.ps1" -CheckOnly
```

`{"configured":true,"source":"env"}` means you are ready.

> Keep the key out of shared files. Prefer `"X-Redmine-API-Key": "{env:REDMINE_API_KEY}"`
> in config, and never paste a key into chat.

---

## 5. Use it

1. Open OpenCode Desktop on the project you want the issue in.
2. Attach the screenshot (drag-and-drop, file picker, or paste) and send something like:

   > "tạo bug từ ảnh này"
   > "bug từ screenshot này, expected là bấm Đăng nhập phải vào được dashboard"
   > "log bug kèm ảnh chụp"

3. Answer the short questions — only what the image cannot show: steps to
   reproduce, expected result, priority, module, and whether anything sensitive
   is visible in the picture.
4. Choose the tracker when asked (see section 7).
5. Reply to confirm the draft. The agent uploads the image and creates the issue.

Supported formats: PNG, JPEG, GIF, WebP. Desktop accepts up to 20 MiB per
selection, and OpenCode resizes images above 2000 px by default — screenshots of
dense text may lose sharpness, so prefer a crop of the relevant area.

**If you paste from the clipboard and the agent cannot find the file**, save the
screenshot to a folder (for example `bug-evidence\` in the project) and attach
that file instead. The model sees the picture either way, but the upload needs
the real file on disk.

---

## 6. What gets created on Redmine

**Subject:** `[<Module>] [<Tracker>] <short title>`

| Tracker chosen | Example subject |
|---|---|
| Bug | `[Auth] [BUG] Login fails with valid credentials` |
| Enhancement | `[Auth] [Enhancement] Password field lacks show/hide toggle` |
| Testing Task | `[Auth] [Testing Task] Add regression cases for login` |

**Description** (English, fixed template — the first heading follows the tracker):

```markdown
## Bug Summary
- **Priority**: High
- **Reporter**: <your Redmine name>
- **Test Case**: TC-012

## Steps to Reproduce
1. Open the login screen
2. Enter valid credentials
3. Press "Dang nhap"

## Actual Result
<what the screenshot shows, error text quoted verbatim>

## Expected Result
<what should have happened>

## Environment
- Browser/OS/Device: Chrome / Windows 11
- App Version: v2.4.4

## Screenshot
!bug-login.png!

## Attachments
- bug-login.png
```

| Field | Value |
|---|---|
| Tracker | what you picked in the tracker question |
| Priority | mapped from High / Medium / Low |
| Status | New |
| Assignee | your live selection (only when confirmed) |
| Dates | start = today, due = today + 1 day |
| Estimated hours | 0, done ratio 0 |
| Attachments | the original screenshot file, byte-for-byte |

The image shows **inline** in the description (Redmine renders `!filename!`) and
is also listed under *Attachments* on the issue.

---

## 7. Choosing the tracker

The skill reads the live project and only offers trackers your account may create:

| Situation | What you see |
|---|---|
| Tester account | `Bug`, `Enhancement`, `Testing Task` offered |
| Dev account | `Bug` / `Enhancement` / `Testing Task` are usually blocked — `Task` / `Common` offered instead |
| No issue permission at all | The skill stops and asks a Leader/Manager to grant access or create the issue |

Pick by meaning, not by habit:

- **Bug** — the behaviour is wrong.
- **Enhancement** — a UI/UX or product improvement, not a defect.
- **Testing Task** — the QA work itself (writing cases, reviewing quality).

---

## 8. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| The agent says it cannot see the image | Active model is text-only. Switch to a vision model and retry |
| `{"error":"credentials missing"}` | Set `REDMINE_URL` + `REDMINE_API_KEY` (section 4), restart OpenCode |
| Upload fails with 401 / 403 | Key wrong, expired, or lacking permission to add issues/attachments |
| Upload fails with 422 | File larger than Redmine allows — crop or compress it |
| Only `Task` / `Common` offered | Your account cannot create QA trackers in that project — ask a Manager, or use the offered tracker |
| Issue created without the image | The agent reports this explicitly; attach the file on the Redmine web UI, or retry after fixing the upload error |
| Issue unassigned although you chose someone | You sent a membership id instead of a user id — tell the agent to re-read project members and retry |
| Skill missing from `/api/skill` | Wrong folder (must be `...\skills\bug-from-screenshot\SKILL.md`), or run `/reload` |
| Image pasted, no file path found | Save the screenshot to a folder and attach the file (section 5) |

---

## 9. Security notes

- The screenshot is sent to your model provider. Crop or blur tokens, passwords,
  customer data, and internal URLs before attaching.
- The API key is read by the script itself; it is never printed, never put in the
  command line, and never written into the issue.
- Redmine enforces its own file size limit; the skill reports the exact error
  instead of guessing.
- If the MCP server runs in `REDMINE_MCP_READ_ONLY=true`, the skill blocks
  creation and only presents the draft.

---

## 10. Update and uninstall

```powershell
# update: re-run the installer (idempotent)
irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skill-bug-from-screenshot.ps1 | iex

# uninstall
irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skill-bug-from-screenshot.ps1 -OutFile install.ps1
.\install.ps1 -Uninstall
```

Installed files:

```text
%USERPROFILE%\.config\opencode\skills\bug-from-screenshot\
├── SKILL.md
└── upload-attachment.ps1
```

---

## 11. Try it without touching production

The skill can be exercised against a local Redmine before the production image is
rebuilt:

1. Build and run this repo's server against your local Redmine:

   ```powershell
   docker build -t redmine-mcp-local:test .
   docker run -d --name redmine-mcp-local --network <redmine-network> \
     -p 127.0.0.1:8011:8000 \
     -e REDMINE_AUTH_MODE=dynamic \
     -e REDMINE_SECURITY_STRICT=false \
     redmine-mcp-local:test
   ```

   `REDMINE_SECURITY_STRICT=false` is required locally because the default guard
   blocks private/loopback Redmine URLs.

2. Point OpenCode at it with a **project-scoped** `opencode.jsonc` (keep it out of git):

   ```jsonc
   {
     "$schema": "https://opencode.ai/config.json",
     "mcp": {
       "servers": {
         "redmine-local": {
           "type": "remote",
           "url": "http://127.0.0.1:8011/mcp",
           "oauth": false,
           "headers": {
             "X-Redmine-URL": "http://redmine-app:3000",
             "X-Redmine-API-Key": "{env:REDMINE_API_KEY}"
           }
         }
       }
     }
   }
   ```

   `X-Redmine-URL` is what the **container** sees; the upload script runs on the
   host and uses `REDMINE_URL` from the environment.

3. Verify the skill is served, then attach a screenshot and follow section 5:

   ```powershell
   .venv\Scripts\python scripts\verify_skills.py --url http://127.0.0.1:8011/mcp/ `
     --redmine-url http://redmine-app:3000 --api-key $env:REDMINE_API_KEY
   ```

4. Clean up afterwards: `docker rm -f redmine-mcp-local`, delete the local
   `opencode.jsonc`, and remove any test issue you created.
