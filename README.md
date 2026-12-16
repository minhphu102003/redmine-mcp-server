# Redmine MCP Server

> 🌐 Tiếng Việt: [README.vi.md](./README.vi.md) · 한국어: [README.ko.md](./README.ko.md) · 日本語: [README.ja.md](./README.ja.md) · 中文: [README.zh.md](./README.zh.md)

Your AI agent works with Redmine so you don't have to. Connect once, install a skill, then just talk — *"create a Redmine issue for this commit"*, *"is An on track this week?"*, *"generate test cases for this story"* — and confirm each step. The agent does the rest.

## Who are you? Pick your lane

| 👔 Boss / Manager | 💻 Developer | 🧪 Tester |
|---|---|---|
| Ask about one employee at a time — *"what is An working on?"*, *"any overdue tasks?"* — and get a visual weekly performance widget grouped by project. Read-only, nothing can be changed by accident. | Commits and PRs become Redmine issues automatically: naming, description, verified IDs, changelog, time logging. You only confirm. | User stories become test cases, bugs flow between Google Sheets and Redmine, statuses sync back. You review and approve. |

Each lane is powered by an agent skill below. Tell your agent which lane you're in with one sentence, and it takes it from there.

## Quick start — 5 minutes

### 1. Get your Redmine API key

Log in to Redmine, open **My account → API access key → Show** and copy the key.

> Redmine 6.1+ can use per-user OAuth2 login instead of a shared key — see [OAuth Setup](./docs/oauth-setup.md). Managers: the oversight skill needs an **admin** key to resolve people.

### 2. Start the server with Docker

```bash
cp .env.example .env.docker
# set REDMINE_URL and REDMINE_API_KEY in .env.docker, then:
docker compose up --build -d
curl http://localhost:8000/health
```

Prefer a prebuilt image? The published one matches this branch:

```bash
docker pull tobitobi123/redmine-mcp:latest
docker run -d --name redmine-mcp-server -p 8000:8000 \
  --env-file .env.docker tobitobi123/redmine-mcp:latest
```

The image embeds the server **and** the skills folder, so skills over MCP work out of the box. Tags are listed on [Docker Hub](https://hub.docker.com/repository/docker/tobitobi123/redmine-mcp/tags).

See [.env.example](./.env.example) for all settings (auth modes, read-only mode, SSL, ...).

### 3. Install the skills for your lane (one command)

**For developers** (issue workflow, planning, daily report):

```powershell
irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skills-dev.ps1 | iex
```

**For testers** (QA test management with Google Sheets):

```powershell
irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skills-tester.ps1 | iex
```

**For both** (all skills):

```powershell
irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skills.ps1 | iex
```

### Where do I run these commands?

- 💻 **Developers — run it inside your repo.** Open a terminal in the repository you work in and paste the command there. The script finds the repo root via `git` and drops the skills into `<repo>/.agents/skills/` (opencode and Agent SDK auto-scan it). No repo, no skills — the dev workflow needs your code next to it.
- 🧪 **Testers — you don't need a repo.** If you do work in one, the tester command above works the same way. Otherwise skip it and use a desktop app instead (below): the user-level install or the ZIP upload puts the QA skills where Claude Desktop, Codex, or opencode desktop can see them — no repository required.
- 👔 **Boss — no repo, no terminal habits needed.** Install a desktop app ([Claude Desktop](https://claude.ai/download), [Codex](https://developers.openai.com/codex/), or [opencode](https://opencode.ai/docs) desktop), connect it to the server once (step 4), then get the oversight skill via the user-level install or the ZIP upload below. From then on it's just chatting.

Then restart your agent and say hello:

- 👔 *"Show me the employee list"* → pick a name → *"this week"*
- 💻 Run `redmine init` once in your repo, then *"create a Redmine issue for this commit"*
- 🧪 *"Generate test cases for this user story"* (needs the Google Sheets setup below)

> **GitHub access is built in** — the dev workflow reads commits/PRs through the `gh` CLI (device flow, no tokens to paste): `gh auth login`.

### 4. Connect your agent to the server

The server speaks **stateless Streamable HTTP** at `http://127.0.0.1:8000/mcp` (protocol 2026-07-28; no session id, no SSE, no stdio). Example for opencode (`opencode.json`):

```json
{
  "mcp": {
    "servers": {
      "redmine": {
        "type": "remote",
        "url": "http://127.0.0.1:8000/mcp/",
        "headers": {
          "X-Redmine-URL": "https://redmine.yourcompany.com",
          "X-Redmine-API-Key": "your_api_key",
          "X-MCP-Tools": "wiki,personnel,sheets,memory"
        }
      }
    }
  }
}
```

- `X-Redmine-*` headers are only needed in `dynamic` auth mode; the default `legacy` mode uses the key from `.env.docker`.
- `X-MCP-Tools` is optional: without it the agent sees the 22 default tools; with it, wiki/personnel/sheets/memory groups are added (42 total). See [tool groups](./docs/mcp-tools.md#tool-groups-per-connection-filtering).
- Want the skills served by the server instead of installed locally? That path is **experimental** — `"experimental": { "mcp_skills": true }` next to `mcp`, see [Skills over MCP](./docs/mcp-skills.md). OpenCode does not officially support it yet, so the supported way to get a skill is the local installers above.

Configs for Claude Desktop, VS Code, Grok, Codex, and Cline live in [integrations.md](./docs/integrations.md). Keep secrets out of git (`"{env:REDMINE_API_KEY}"`, `env_http_headers`, ...). Restart your agent after editing.

### 5. Google Sheets (testers only)

The QA skills track test cases and bugs in Google Sheets via a service account:

1. In [Google Cloud Console](https://console.cloud.google.com): enable **Google Sheets API**, create a **Service Account**, add a **JSON key**, save it as `credentials/service-account.json`.
2. Share your spreadsheet (Editor) with the service account email, e.g. `redmine-mcp-sheets@robotic-jet-430316-k5.iam.gserviceaccount.com`.
3. Paste the sheet URL/ID when `redmine init` (tester flow) asks for it. Sheet ID = the middle of `docs.google.com/spreadsheets/d/SPREADSHEET_ID/edit`.

## All skills

| Skill | Lane | What you say → what you get |
|---|---|---|
| [`redmine-init`](./skills/redmine-init/README.md) | 💻 Dev | *"map this repo"* → repo ↔ Redmine project linked, members/trackers cached |
| [`redmine-issue-workflow`](./skills/redmine-issue-workflow/README.md) | 💻 Dev | *"issue for this commit"* → verified issue created, PR merge → status/time logged |
| [`redmine-planning`](./skills/redmine-planning/README.md) | 💻 Dev | *"break down this story"* → estimated, assigned tasks with dependencies |
| [`redmine-daily-report`](./skills/redmine-daily-report/README.md) | 💻 Dev | *"daily report"* → business + technical summary of yesterday |
| [`boss-project-oversight`](./skills/boss-project-oversight/README.md) | 👔 Boss | *"An's performance this week"* → interactive widget by project (read-only, admin key) |
| [`testcase-generation`](./skills/testcase-generation/README.md) | 🧪 Tester | *"test cases for this story"* → reviewed cases written to Sheets |
| [`bug-reporting`](./skills/bug-reporting/README.md) | 🧪 Tester | *"log this bug"* → bug row with auto ID on Sheets |
| [`bug-to-redmine`](./skills/bug-to-redmine/README.md) | 🧪 Tester | *"push bugs to Redmine"* → issues created, IDs written back |
| [`bug-from-screenshot`](./skills/bug-from-screenshot/README.md) | 🧪 Tester | *"bug from this screenshot"* (attach image) → Redmine Bug issue with the image attached + embedded in the description |

Install just this one skill (global, auto-loaded by OpenCode) with:

```powershell
irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skill-bug-from-screenshot.ps1 | iex
```

Full tester walkthrough (Desktop, credentials, tracker choice, troubleshooting):
[docs/bug-from-screenshot-desktop.md](./docs/bug-from-screenshot-desktop.md).
| [`status-sync`](./skills/status-sync/README.md) | 🧪 Tester | *"are devs done fixing?"* → sheet statuses synced from Redmine |
| [`reopen-bug`](./skills/reopen-bug/README.md) | 🧪 Tester | *"reopen BUG-001"* → issue reopened via allowed workflow, sheet updated |

### Or skip the install: let the server serve the skills

The server can also hand these skills to the agent over MCP (SEP-2640). This is
**experimental**: clients that implement the extension — opencode with
`"experimental": { "mcp_skills": true }`, or a FastMCP-based client — see them
namespace-prefixed (`redmine:redmine-issue-workflow`) and always read the copy
inside the running image, so a rebuilt server updates every agent. OpenCode does
not officially commit to this flag, so prefer the local installers above; clients
without the extension keep working normally with the tools. Details and
verification steps: [Skills over MCP](./docs/mcp-skills.md).

### For Claude Desktop users (testers & boss: no repo needed)

Claude Desktop imports skills as ZIP files — ideal when you don't work inside a repository. There are two bundles: pick yours and build it with `-Lane`:

```powershell
# Testers (7 ZIPs)
irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skills-claude-desktop.ps1 -OutFile install-skills-claude-desktop.ps1; .\install-skills-claude-desktop.ps1 -Lane tester
```

```powershell
# Boss (2 ZIPs)
irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skills-claude-desktop.ps1 -OutFile install-skills-claude-desktop.ps1; .\install-skills-claude-desktop.ps1 -Lane boss
```

Then **Settings → Customize → Skills → Add Skill → Upload ZIP** (repeat per skill):

| ZIP | Bundle | Bundled files |
|---|---|---|
| `redmine-init` | 🧪 Tester (+ 💻 Dev starter, shared) | `SKILL.md`, `google-sheets-schema.md`, `member-rules-catalog.md` |
| `testcase-generation`, `bug-reporting`, `bug-to-redmine`, `status-sync`, `reopen-bug` | 🧪 Tester | `SKILL.md` (+ `USER_STORY_TEMPLATE.md` for `testcase-generation`) |
| `bug-from-screenshot` | 🧪 Tester | `SKILL.md` + `upload-attachment.ps1` |
| `user-story-writing` | 👔 Boss | `SKILL.md` + vendored `USER_STORY_TEMPLATE.md` |
| `boss-project-oversight` | 👔 Boss | `SKILL.md` + `picker-template.html` + `week-picker-template.html` + `widget-template.html` |

Omit `-Lane` (or use `-Lane all`) to build all 9 ZIPs at once.

### For user-level install (opencode global / ChatGPT desktop)

Prefer this when you want skills **everywhere**, not just one repo — opencode and the ChatGPT desktop app both auto-scan `%USERPROFILE%\.agents\skills\`. This is the easiest path for 🧪 testers and 👔 boss working in desktop apps (opencode, Codex, ChatGPT) with no repository involved:

```powershell
irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skills-user.ps1 | iex
```

Installs 8 skills (`redmine-init`, `testcase-generation`, `bug-reporting`, `bug-to-redmine`, `bug-from-screenshot`, `status-sync`, `reopen-bug`, `boss-project-oversight`) plus their template files (`README.md` excluded). Hitting GitHub rate limits on re-runs? Set `$env:GITHUB_TOKEN = "<your_pat>"` first (`public_repo` scope is enough). Uninstall: `Remove-Item -Recurse -Force $env:USERPROFILE\.agents\skills`.

**Install to the folder you're standing in instead** — e.g. run from `D:\` and the skills land in `D:\.agents\skills\`, not under your user profile. Use this when you want the skills scoped to one place on disk (a shared drive, a portable workspace, …) rather than everywhere for your Windows account. Because `irm … | iex` can't take parameters, download the script first, then pass `-Local` (the `;` separators make the whole block safe to paste as a single line):

```powershell
irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skills-user.ps1 -OutFile install-skills-user.ps1; .\install-skills-user.ps1 -Local; Remove-Item install-skills-user.ps1
```

Same 8 skills, same payloads — only the destination changes to `<current-directory>\.agents\skills`. Uninstall: `Remove-Item -Recurse -Force .\.agents` (from that folder).

### For Codex (all skills from a local clone)

Need **every** skill (not just the 7 above), straight from your checkout — e.g. so Codex auto-loads them from `%USERPROFILE%\.agents\skills\`:

```powershell
.\scripts\install-skills-codex.ps1
```

Discovers all folders under `skills\` containing `SKILL.md` (new skills are picked up automatically), copies payloads (`README.md` excluded, `.html` templates included when present) to `$env:USERPROFILE\.agents\skills`. Idempotent — re-run to sync after editing skills. Restart Codex if it was already running.

## 🎬 Video guides

Short walkthroughs — watch first, then follow the steps above. Videos open in GitHub's player. Rows marked *coming soon* are still being recorded.

| Lane | Video | Link |
|---|---|---|
| 🧪 Tester | Setup: desktop app + server connection + QA skills install | <video src="https://github.com/user-attachments/assets/f96c263a-12c7-4c0f-9a86-98b42d65026d" width="360" controls><a href="https://github.com/user-attachments/assets/f96c263a-12c7-4c0f-9a86-98b42d65026d">Watch</a></video> |
| 🧪 Tester | Usage: first end-to-end run (story → test cases → bug → Redmine) | <video src="https://github.com/user-attachments/assets/f96c263a-12c7-4c0f-9a86-98b42d65026d" width="360" controls><a href="https://github.com/user-attachments/assets/f96c263a-12c7-4c0f-9a86-98b42d65026d">Watch</a></video> |
| 💻 Developer | Usage: create / update a Redmine issue with an AI agent | <video src="https://github.com/user-attachments/assets/83f7b986-5ad7-46d0-9975-124468405361" width="360" controls><a href="https://github.com/user-attachments/assets/83f7b986-5ad7-46d0-9975-124468405361">Watch</a></video> |
| 👔 Boss | Setup: desktop app + read-only connection + oversight skill | *coming soon* <!-- VIDEO-BOSS-SETUP: replace with https://... --> |
| 👔 Boss | Usage: employee list → pick a person → pick a week on the calendar → performance widget | <video src="https://github.com/user-attachments/assets/db5a9288-edd8-4d51-a2a4-f335cbace811" width="360" controls><a href="https://github.com/user-attachments/assets/db5a9288-edd8-4d51-a2a4-f335cbace811">Watch</a></video> |

## Under the hood

The server exposes **42 MCP tools** the skills call on your behalf: projects (create/list, members + roles), issues (create/list/update/relations), time entries, wiki pages, personnel & performance summaries, global search, plus Google Sheets and memory tools. See [MCP Tools](./docs/mcp-tools.md) and [Tool Reference](./docs/tool-reference.md).

Only the **22 default tools** (issues, projects, time, search) are listed until a client asks for more with the `X-MCP-Tools` header — that keeps the tool payload small for agents that never touch wiki, personnel, spreadsheets or memory. Write operations honour `REDMINE_MCP_READ_ONLY`, and `update_redmine_issue` / `reopen_bug` refuse status transitions that Redmine's workflow does not allow for the caller's role.

Transport: **stateless Streamable HTTP** (`/mcp`, protocol 2026-07-28) — each request is self-contained, so any replica (or a spun-down serverless instance) can serve it. Python **3.11+**, FastMCP **4.2**. The agent also gets the **skills** of this repo served over MCP.

| Auth mode | When to use |
|---|---|
| `legacy` (default) | Single user / shared credential — one API key in `.env` |
| `oauth` | Per-user login, Redmine 6.1+ — see [OAuth Setup](./docs/oauth-setup.md) |
| `dynamic` | Multi-tenant / shared VPS — agent sends `X-Redmine-URL` + `X-Redmine-API-Key` per request |

Set with `REDMINE_AUTH_MODE=legacy|oauth|dynamic`. Public deployments: prefer `oauth`/`dynamic`; boss machines: add `REDMINE_MCP_READ_ONLY=true`.

## Docs

- [MCP Tools](./docs/mcp-tools.md) — all tools, tool groups and MCP resources
- [Skills over MCP](./docs/mcp-skills.md) — serve the agent skills through the server (SEP-2640)
- [Tool Reference](./docs/tool-reference.md) — detailed parameter reference
- [Docker & VPS deployment](./docs/docker-deployment.md) — local Docker, Docker Hub image, hardened VPS + HTTPS setup
- [Claude Desktop setup](./docs/claude-desktop-setup.md) - MCP + skills on Claude Desktop
- [Bug from screenshot on Desktop](./docs/bug-from-screenshot-desktop.md) - testers: attach a screenshot → Redmine issue with the image attached and embedded
- [OAuth Setup](./docs/oauth-setup.md) — per-user OAuth2 (Redmine 6.1+)
- [Troubleshooting](./docs/troubleshooting.md) — common issues
- [Tool-call logging](./docs/tool-call-logging.md) — per-tool e2e trace (params, output, errors) via `docker logs`
- [Contributing](./docs/contributing.md) — development setup
- [Changelog](./CHANGELOG.md)

## License

MIT — see [LICENSE](./LICENSE).
