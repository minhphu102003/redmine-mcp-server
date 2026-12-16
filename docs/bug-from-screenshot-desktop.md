# Bug from screenshot on OpenCode Desktop

A guide for **testers who work only in the Desktop app**. You attach a screenshot,
confirm one draft, and the agent creates the Redmine issue with the image attached
and embedded in the description.

Setup is one-time: one config entry for the MCP server, one PowerShell command to
install the skill, two environment variables. After that everything happens in the
chat window — no terminal, no JSON editing.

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
- [ ] **Redmine MCP server connected** — see section 3. `/mcps` in OpenCode must show
      the server as `connected`. If it needs a sign-in, finish that first.
- [ ] **The skill installed locally** — see section 4. OpenCode has no official
      support for skills served over MCP, so `bug-from-screenshot` must exist as a
      folder on your machine. The MCP connection alone is not enough.
- [ ] **A vision model selected.** Free options on the OpenCode provider:
      `opencode/nemotron-3.5-super-vl-free`, `opencode/deepseek-v4.1-flash-free`,
      `opencode/mimo-v2.6-flash-free`, `opencode/muse-ember-1.1-free`,
      `opencode/hy4-flash-free`, `opencode/subq-savant-1.4-free`.
      A text-only model cannot see the screenshot (see Troubleshooting).
- [ ] **Redmine account that may create the tracker you need.** A dev account
      often cannot create `Bug` / `Enhancement` / `Testing Task`; a tester account
      usually can. The skill only offers trackers your account is allowed to use.
- [ ] **Upload credentials** — see section 5.

---

## 3. Connect the Redmine MCP server (Render)

The team server runs on Render. Add it to your OpenCode config once — no Docker, no
local install of the MCP server.

Open `%USERPROFILE%\.config\opencode\opencode.json` (create it if missing) and merge
this entry into the existing `mcp.servers` object, keeping whatever is already there:

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "redmine-render": {
        "type": "remote",
        "url": "https://<your-service>.onrender.com/mcp",
        "oauth": false,
        "headers": {
          "X-Redmine-URL": "https://<your-redmine-host>",
          "X-Redmine-API-Key": "{env:REDMINE_API_KEY}"
        }
      }
    }
  }
}
```

Replace the two placeholders (ask your lead for the values):

| Placeholder | What goes there | Example shape |
|---|---|---|
| `https://<your-service>.onrender.com/mcp` | The deployed MCP server, ending in `/mcp` | `https://redmine-mcp-latest.onrender.com/mcp` |
| `https://<your-redmine-host>` | The Redmine URL **you open in the browser** | `https://redmine.example.edu.vn` |

**`X-Redmine-URL` must be the public URL, not an internal host.** The server talks to
Redmine with it, and every attachment link on the issue is built from it — a
container-internal or private host produces dead image links on Redmine.

Optional extras in the same `headers` object:

| Header | Purpose |
|---|---|
| `"X-MCP-Tools": "wiki,personnel,sheets,memory"` | exposes the non-default tool groups (42 tools instead of 22) |
| `"X-Redmine-API-Key": "<literal key>"` | only if you cannot use the `{env:...}` placeholder — avoid committing it |

Notes:

- **No API key in the file.** `{env:REDMINE_API_KEY}` is resolved at startup from your
  environment, so set that variable (section 5) before launching OpenCode.
- **Keep the whole file valid JSON.** If you already have a `redmine` entry, add
  `redmine-render` as another key inside `servers`, separated by a comma.
- **Restart OpenCode** after editing, then check `/mcps` — the entry must read
  `connected`.
- **`"oauth": false` is intentional — keep it.** OpenCode treats remote servers as
  OAuth servers by default; this server authenticates with headers only, so without
  the flag a 401 (typo in a header, wrong path, Render cold-start error) sends
  OpenCode into an OAuth sign-in flow that cannot succeed and shows `needs
  authentication` instead of the real error.
- **Render free tier sleeps.** The first call after idle can take 30–60 s; the agent
  tool call may time out once — just retry. To give the server more room, add:

  ```jsonc
  "timeout": { "startup": 60000, "catalog": 60000 }
  ```
- **The connection gives you the tools, not the skill.** OpenCode does not officially
  support skills served over MCP (`experimental.mcp_skills` is not a released
  contract), so `bug-from-screenshot` is always installed locally — section 4.

---

## 4. Install the skill (required — this is the supported path)

The skill lives as files on your machine; OpenCode loads it from the global skills
folder. Do this once per machine.

### Option A — this skill only (official, one command)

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

### Why not "skills over MCP"?

OpenCode does not officially support skills served over MCP — `experimental.mcp_skills`
is not part of the released contract and can change or disappear between versions. The
deployed server may still expose a copy of the skill, but the supported path is the
local folder installed by A or B above. Re-run the installer to update; nothing depends
on the server image or on a client flag.

If you turned on `experimental.mcp_skills` earlier and now see two copies
(`bug-from-screenshot` and `redmine-render:bug-from-screenshot`), remove that flag and
keep the local one.

### Verify it loaded

```powershell
opencode api get /api/skill
```

Look for `bug-from-screenshot` in the list. Skills hot-reload; if it looks stale, run
`/reload` in OpenCode.

---

## 5. Upload credentials (one-time)

The upload step runs **on your machine**, not on the Render server: the server cannot
read files from your disk, so the image is uploaded from your PC straight to Redmine.
That step needs the Redmine URL and API key. The skill resolves them itself, in this
order:

1. **Environment variables (recommended)**

   Set once in Windows → *Edit environment variables for your account*:

   | Variable | Value |
   |---|---|
   | `REDMINE_URL` | same public URL as `X-Redmine-URL`, e.g. `https://redmine.example.edu.vn` |
   | `REDMINE_API_KEY` | your key from Redmine → *My account* → *API access key* |

   `REDMINE_API_KEY` is also what feeds `{env:REDMINE_API_KEY}` in the MCP config, so
   these two variables cover both halves: the agent's calls and the upload.

   Restart OpenCode after setting them.

2. **Existing OpenCode MCP config** — if `X-Redmine-URL` and `X-Redmine-API-Key` are
   already in `%USERPROFILE%\.config\opencode\opencode.json`, the skill reads them from
   there. Both literal values and `{env:NAME}` placeholders work.

Check that one of the two is reachable:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\.config\opencode\skills\bug-from-screenshot\upload-attachment.ps1" -CheckOnly
```

`{"configured":true,"source":"env"}` means you are ready.

> Keep the key out of shared files. Prefer `"X-Redmine-API-Key": "{env:REDMINE_API_KEY}"`
> in config, and never paste a key into chat.

---

## 6. Use it

1. Open OpenCode Desktop on the project you want the issue in.
2. Attach the screenshot (drag-and-drop, file picker, or paste) and send something like:

   > "tạo bug từ ảnh này"
   > "bug từ screenshot này, expected là bấm Đăng nhập phải vào được dashboard"
   > "log bug kèm ảnh chụp"

3. Answer the short questions — only what the image cannot show: steps to
   reproduce, expected result, priority, module, and whether anything sensitive
   is visible in the picture.
4. Choose the tracker when asked (see section 8).
5. Reply to confirm the draft. The agent uploads the image and creates the issue.

Supported formats: PNG, JPEG, GIF, WebP. Desktop accepts up to 20 MiB per
selection, and OpenCode resizes images above 2000 px by default — screenshots of
dense text may lose sharpness, so prefer a crop of the relevant area.

**If you paste from the clipboard and the agent cannot find the file**, save the
screenshot to a folder (for example `bug-evidence\` in the project) and attach
that file instead. The model sees the picture either way, but the upload needs
the real file on disk.

---

## 7. What gets created on Redmine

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

## 8. Choosing the tracker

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

## 9. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| The agent says it cannot see the image | Active model is text-only. Switch to a vision model and retry |
| `/mcps` shows the Render server as failed or disconnected | Wrong URL (must end in `/mcp`), invalid JSON in `opencode.json`, or the service is asleep — retry and re-check the config |
| `/mcps` shows `needs authentication` | `"oauth": false` was removed — the server uses headers, not OAuth (section 3) |
| First request after idle is slow / times out | Render free tier cold start; retry once |
| `{"error":"credentials missing"}` | Set `REDMINE_URL` + `REDMINE_API_KEY` (section 5), restart OpenCode |
| Upload fails with 401 / 403 | Key wrong, expired, or lacking permission to add issues/attachments |
| Upload fails with 422 | File larger than Redmine allows — crop or compress it |
| Issue has a broken/dead image link | `X-Redmine-URL` points at an internal or private host instead of the public Redmine URL (section 3) |
| Only `Task` / `Common` offered | Your account cannot create QA trackers in that project — ask a Manager, or use the offered tracker |
| Issue created without the image | The agent reports this explicitly; attach the file on the Redmine web UI, or retry after fixing the upload error |
| Issue unassigned although you chose someone | You sent a membership id instead of a user id — tell the agent to re-read project members and retry |
| Skill missing from `/api/skill` | Not installed locally, or wrong folder (must be `...\skills\bug-from-screenshot\SKILL.md`) — install with section 4 / Option A, then `/reload` |
| Two copies of the skill appear | `experimental.mcp_skills` is still enabled — remove the flag and keep the local install |
| Image pasted, no file path found | Save the screenshot to a folder and attach the file (section 6) |

---

## 10. Security notes

- The screenshot is sent to your model provider. Crop or blur tokens, passwords,
  customer data, and internal URLs before attaching.
- The API key is read by the script itself; it is never printed, never put in the
  command line, and never written into the issue.
- The key travels in an `X-Redmine-API-Key` header to the Render service, so only
  point `url` at a service you control — never at an unknown deployment.
- Redmine enforces its own file size limit; the skill reports the exact error
  instead of guessing.
- If the MCP server runs in `REDMINE_MCP_READ_ONLY=true`, the skill blocks
  creation and only presents the draft.

---

## 11. Update and uninstall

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

To disconnect the server instead, delete the `redmine-render` entry from
`%USERPROFILE%\.config\opencode\opencode.json` and restart OpenCode.

---

## 12. Optional: test against a local Redmine

Only needed when you have no Render deployment yet, or when you are changing the
skill itself. Skip it for normal tester work.

1. Build and run this repo's server against your local Redmine:

   ```powershell
   docker build -t redmine-mcp-local:test .
   docker run -d --name redmine-mcp-local --network <redmine-network> `
     -p 127.0.0.1:8011:8000 `
     -e REDMINE_AUTH_MODE=dynamic `
     -e REDMINE_SECURITY_STRICT=false `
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
   host and uses `REDMINE_URL` from the environment. This container-internal value is
   test-only — it makes attachment links unopenable from your browser, which is
   expected for a throwaway environment.

3. Verify the skill is served, then attach a screenshot and follow section 6:

   ```powershell
   .venv\Scripts\python scripts\verify_skills.py --url http://127.0.0.1:8011/mcp/ `
     --redmine-url http://redmine-app:3000 --api-key $env:REDMINE_API_KEY
   ```

4. Clean up afterwards: `docker rm -f redmine-mcp-local`, delete the local
   `opencode.jsonc`, and remove any test issue you created.
