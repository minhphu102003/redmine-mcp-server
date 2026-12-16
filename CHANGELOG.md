# Changelog

All notable changes to this project will be documented in this file.


The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [2.1.0] - 2026-12-16

### Added
- **`bug-from-screenshot` skill**: a tester attaches a screenshot in chat and the
  agent creates a Redmine issue with the original image uploaded and embedded in
  the description. Reads the image with a vision model, asks only what the image
  cannot tell, asks which tracker to use (`Bug` / `Enhancement` / `Testing Task`,
  limited to what the account may create), drafts the English description, uploads
  the file and creates the issue through the MCP tools.
- **One-command installer** for that skill only:
  `scripts/install-skill-bug-from-screenshot.ps1` installs `SKILL.md` +
  `upload-attachment.ps1` into the OpenCode global skills folder.
- **Host-local upload helper** (`upload-attachment.ps1`) that resolves credentials
  from `REDMINE_URL`/`REDMINE_API_KEY` or the local OpenCode MCP config and prints
  only the upload token. It is shipped by the tester/user/Claude Desktop installers.
- **Tester guide** for OpenCode Desktop: `docs/bug-from-screenshot-desktop.md`.
- **Tests** for the documented inline upload command
  (`tests/test_bug_from_screenshot_upload.py`).

### Changed
- `bug-to-redmine` description template documents the `## Screenshot` embed line.

## [2.0.0] - 2026-12-11

### Changed (BREAKING)
- **Stateless-only transport**: the server now serves a single stateless
  Streamable HTTP endpoint on `/mcp` (protocol 2026-07-28). Each request is
  self-contained — no `Mcp-Session-Id`, no server-side session, so any replica or
  spun-down serverless instance can serve it. The legacy HTTP+SSE mount (`/sse`)
  and the `--transport stdio` hybrid mode are **removed**; `--transport` only
  accepts `http`. Clients must use Streamable HTTP (use `mcp-remote` if they only
  speak stdio). `server.json` now advertises a `streamable-http` package transport
- **FastMCP 4.2** (was `>=3.0,<4`) and **Python 3.11+** (was 3.10); CI and the
  publish matrix dropped 3.10
- **`subscriptions/listen` disabled** at import time: a stateless deployment must
  not hold long-lived streams open

### Added
- **Project tools**: `create_redmine_project` (modules, trackers, parent, custom
  fields, visibility), `list_redmine_roles` (role ids/names), and
  `add_redmine_project_members` (resolve user/group by id, name or login; assign
  roles by name or id; per-member failure reporting)
- **Per-connection tool groups** via the `X-MCP-Tools` header (`tool_groups.py`):
  the default groups expose 22 tools; `wiki`, `personnel`, `sheets` and `memory`
  are opt-in, for 42 in total. `tools/call` outside the enabled groups is rejected
- **Skills over MCP (SEP-2640)**: `skills_setup.py` serves every folder in
  `skills/` (11 skills) as `skill://<name>/<file>` resources with a tolerant
  scanner; `REDMINE_SKILLS_DIR` and `REDMINE_SKILLS_RELOAD` control the source.
  opencode v2 lists them when `"experimental": { "mcp_skills": true }` is set,
  namespaced per server (`redmine:<skill>`)
- **`scripts/verify_skills.py`**: end-to-end check of skills, resources and tool
  count over Streamable HTTP
- **Workflow guards**: `update_redmine_issue` and `reopen_bug` validate status
  transitions against Redmine's live `allowed_statuses` and return the allowed
  list on refusal; `create_redmine_issue` refuses trackers the caller's role
  cannot add (`can_add_issues`)
- **`current_user` in `get_project_issue_context`**: id, login, name, admin flag
  and the caller's roles in that project, so agents can reason about permissions
- **Public URL for user-facing links**: `X-Redmine-Public-URL` (dynamic mode) →
  `REDMINE_PUBLIC_URL` → client URL, so issue links do not leak an internal host
  (`http://redmine:3000`)
- **Docker**: image published as `tobitobi123/redmine-mcp`; the build copies
  `skills/` into `/app/skills` so skills over MCP work out of the box

### Fixed
- Three skills (`boss-project-oversight`, `status-sync`, `user-story-writing`)
  used unquoted YAML descriptions containing `: ` and were rejected by the skills
  scanner; they now use `>-` block scalars

## [Unreleased]
### Added
- **Personnel & performance tools (boss oversight, read-only)**: `list_personnel` (unique project members across projects with projects+roles, group memberships skipped, per-project errors kept — boss step 1: pick a person) and `get_person_work_summary` (one person's day or Mon–Sun week performance grouped by project: hours logged, issues touched/closed in the window, current backlog with fixed overdue rule `open status + due_date < today`, plus an `evidence` block with filters/query time/totals for Redmine-UI cross-checks — boss step 3; the agent renders the UI). Person resolution uses the admin `/users.json` API (ambiguous names return candidates, never guessed). Tool count 37 → 39
- **`boss-project-oversight` agent skill** at `skills/boss-project-oversight/`: 3-step flow (personnel list → ask day-or-week verbatim → grouped summary with evidence footer), one person per run, read-only, no memory tools. Wired into `install-skills.ps1`, `install-skills-user.ps1`, and the Claude Desktop ZIP installer
- **Oversight widget data + skill spec**: `get_person_work_summary` gains `compact` mode (person + window + `widget_data` + totals + evidence only), per-issue `estimated_hours`/`actual_hours` (actual joins time entries on that issue inside the window), a `completed` rule (`done_ratio == 100` updated in the window, even with an open status), and `widget_data` keyed `Thứ 2`…`Chủ nhật` with `{id, name, project, est, actual, url}` items (2-decimal rounding) ready to embed verbatim; the skill's Step 3 is template-first (reads sibling `widget-template.html` before rendering, slots-only edits, version pin, pre-emit checklist) with a compact embedded fallback when the file is absent
- **Installers ship the boss widget template**: shared `Install-Skill` helpers accept generic `-ExtraExtensions` (default empty — other skills unchanged); the per-repo, user-level, Claude Code, and Claude Desktop installers pass `@('.html')` for `boss-project-oversight` only, so `widget-template.html` lands next to `SKILL.md` (warn-and-continue when the file does not exist yet)
- **`install-skills-user.ps1`** — new user-level installer that copies the 6 tester skills (`redmine-init`, `testcase-generation`, `bug-reporting`, `bug-to-redmine`, `status-sync`, `reopen-bug`) to `$env:USERPROFILE\.agents\skills` (the opencode global auto-scan path; same path is auto-scanned by the ChatGPT desktop app — confirmed). One-liner: `irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skills-user.ps1 | iex`. Idempotent; supports optional `-GitHubToken` to lift the unauthenticated API rate limit. Output is a per-skill file list and an auto-scan coverage note.
- **`scripts/_lib/Install-Skill.ps1`** — shared helper module (`Install-SkillFromLocal`, `Install-SkillFromGitHub`) that all six `install-skills*.ps1` scripts now dot-source. Both helpers copy `SKILL.md` plus every `*.md` in the skill folder except `README.md`, so future template files are picked up automatically (no more hardcoded per-skill extra-file lists).
- **`scripts/install-skills-codex.ps1`** — new local installer that copies **all** skills under `skills/` (auto-discovered via `SKILL.md`, so future skills need no script change) to `$env:USERPROFILE\.agents\skills` for Codex auto-loading. Ships `.html` payloads when a skill has them (boss templates), skips `README.md`, idempotent.

### Changed
- **`install-skills.ps1` / `install-skills-user.ps1` / `install-skills-claude-desktop.ps1` now include `boss-project-oversight`** alongside the existing skills
- **All six `install-skills*.ps1` scripts now use the shared `Install-Skill` helper** — the hardcoded per-skill extra-file lists (`member-rules-catalog.md`, `google-sheets-schema.md`, `USER_STORY_TEMPLATE.md`) are gone. New `*.md` files added under `skills/<skill>/` are picked up automatically on the next install. `README.md` is filtered out everywhere (previously Claude Code and Claude Desktop ZIP installers were including it).
- **`install-skills-claude-code.ps1` no longer copies `README.md`** — only `SKILL.md` and the other `*.md` template files land in `~/.claude/skills/<skill>/`. Same/timestamped-update logic is preserved.
- **`install-skills-claude-desktop.ps1` ZIP packages no longer include `README.md`** — the Contents API filter now skips `README.md` so the uploaded ZIP contains only the skill payload.

### Added
- **Issue relation tools**: `create_redmine_issue_relation` (create a dependency between two issues — `precedes`/`follows` with optional `delay`, `blocks`/`blocked`, `relates`, `duplicates`/`duplicated`, `copied_to`/`copied_from`; validates the relation type, rejects self-relations, verifies both issues exist before creating, wraps subject text as insecure content) and `delete_redmine_issue_relation` (delete an existing relation by ID). Both respect read-only mode
- **`redmine-planning` agent skill**: a user-facing skill at `skills/redmine-planning/` that breaks **one user story** down into tasks with the right assignees (optionally via lower-level sub-stories) in two checkpoints: (1) build and confirm the story's business proposal — every ambiguous point (context, role, capability, value, acceptance criteria) is resolved by the user, never self-interpreted, and technically infeasible requirements are asked back (state persisted as JSON in the `.redmine` plan section, nothing written to Redmine yet); (2) after the user's go-ahead, ground the breakdown in repository architecture read ONLY from `AGENTS.md`/`CLAUDE.md`/`ARCHITECTURE.md` (never scanning the repo), break the story into tasks with estimates = implementation time + 20 % buffer (leaf tasks 4–8 h, each justified with the risks it covers) and assignees from module ownership, collect dependencies as `precedes`/`follows` issue relations, then create the story, sub-stories and tasks. Scope is ONE story per run — whole-sprint planning is declined (context overflow) and the plan always belongs to the repo's project (planning another repo is refused). Includes an update mode (add tasks to a story, change estimates/version/priority, add/remove dependencies) and a README with installation steps
- **Skill installer script**: `scripts/install-skills.ps1` installs the agent skills into a target repository's `.agents/skills/` (only the `SKILL.md` files, no READMEs) so every agent (opencode, Agent SDK) can use them. One-liner from any repo: `irm https://raw.githubusercontent.com/minhphu102003/redmine-mcp-server/develop/scripts/install-skills.ps1 | iex`; running the script from a local clone copies from the local `skills/` folder instead of downloading
- **`redmine-issue-workflow` agent skill**: a user-facing skill at `skills/redmine-issue-workflow/` that teaches AI agents the exact workflow for creating a Redmine issue from a GitHub commit (live-data verification, author→member mapping, `[FE/BE/Devops]` naming, English description template). The folder includes a README with installation steps for opencode plus GitHub CLI (`gh`) install and OAuth login instructions
- **`redmine-init` agent skill**: a user-facing skill at `skills/redmine-init/` that maps the current repository to its Redmine project and writes a `.redmine` JSON cache file at the git worktree root. The cache snapshots the project ID plus static ID lists (trackers, statuses, priorities, members, versions, categories, custom fields) with a `fetched_at` timestamp, so issue-creation skills can skip live lookups for static values. Includes a README with installation steps for opencode

### Changed
- **`redmine-planning` task description template upgraded**: task descriptions are no longer a single paragraph — every task follows a 6-section template: `## Deliverable` (one concrete outcome, "I wrote code" is not done), `## Scope of work` (2–5 implementation steps grounded in the architecture context), `## Acceptance` (1–3 pass/fail checks that trace to the story's acceptance criteria — each AC scenario maps to a task), `## Out of scope` (explicitly names the other task(s) owning the leftover work so two tasks never silently overlap), `## Dependencies` (mirrors exactly the confirmed `precedes` pairs — same list stored as `depends_on` and created as issue relations), and `## Risks` (the problems justifying the estimate). The `Part of story #<ref>` line stays at the top; the schema example and README structure notes were updated to match
- **`redmine-init` asks for member working rules**: during init, for each GitHub↔Redmine-mapped member the skill asks the user for that person's working rules — role/stack (backend, frontend/web, mobile, devops, AI/LLM, data analyst, QA, full-stack, **lead**, data engineer, security, SRE, PM, ...) and personal conventions (required tests, code-review expectations, AI-assistant usage policy, reporting cadence, definition of done). The user can answer or skip per member ("bỏ qua"); nothing is ever invented. Answers are stored in `.redmine` as `member_rules` (per-member `roles` tags + verbatim rule bullets) so planning/issue skills can respect each person's constraints. The skill embeds a researched catalog of rule areas per role (incl. **Lead**: architecture decisions, review/approval gates, delegation, risk ownership) to prompt the user; refresh keeps existing entries and only re-asks when the user asks to update
- **`redmine-planning` proposes assignees from `member_rules`**: when breaking a story into tasks, the assignee proposals now respect each member's stored roles/stack and personal rules (a task is only proposed to someone whose roles fit the work and whose rules don't exclude it — e.g. backend work is never proposed to a frontend-only member, and a lead's review/approval rules surface as a separate review task/check, not as the implementation assignee); no fitting candidate → the user is asked, never silently overridden. The `.redmine` schema example includes the `member_rules` key
- **`redmine-planning` story description template upgraded**: the story template now includes `## Out of scope` (what the story deliberately does NOT cover — prevents scope creep and estimate disputes during task breakdown) and `## Notes & open questions` (dependencies, assumptions, unresolved `[?]` points); acceptance criteria are guided to 3–5 pass/fail conditions covering the happy path plus edge cases (invalid input, authorization, retry, partial failure) with Given/When/Then for state-dependent behavior (each scenario maps to a task in Checkpoint 2); `As a` must name a specific role (never "a user") and `So that` must carry a real business value (delete-test); Checkpoint 1 confirmation (2d) adds a quick quality check on role/value/criteria/out-of-scope before presenting the draft
- **`redmine-planning` skill deduplicated and fixed**: the SKILL.md frontmatter description was cut from ~3000 chars (it was being truncated at 2000 and duplicated the whole skill) to a ~1300-char summary of triggers + scope + key constraints; the checkpoint diagram and rule prose repeated in the body (never-scan-repo, no self-interpretation, estimate rule, dates, one-plan-in-memory, plan-scope, cache, read-only) were consolidated into the core rules, and the gotchas checklist was trimmed to the items not already covered by the rules. The schema example now matches its own tracker IDs (Story = 3, Task = 4 — previously the `decisions` referenced IDs absent from the `trackers` list) and shows a `created` plan with real `redmine_id`s (previously `proposed` with tasks present, contradicting the rule that tasks are only broken down in Checkpoint 2); Checkpoint 2 step 6 now bumps `updated_at` instead of recording `created_at`
- **`get_redmine_issue` and `list_redmine_issues` now return planning fields**: every serialized issue includes `start_date` and `due_date` (`YYYY-MM-DD`, `null` when unset) plus `estimated_hours` and `done_ratio`; `_issue_to_dict_selective` accepts them in the `fields` parameter (they were previously silently skipped, so requesting `["start_date", "due_date"]` returned nothing for those keys)
- **`get_project_issue_context` now returns `priorities`**: the consolidated project context includes the complete list of issue priorities defined in Redmine (`id`, `name`), fetched concurrently with the other sections via the enumerations endpoint (`/enumerations/issue_priorities.json`), so agents can pick a valid `priority_id` before creating an issue without sampling existing issues
- **Priority fallback fix**: `_resolve_priority_id_by_name` (used to set the default priority when `priority_id` is omitted at creation) used `client.issue_priority.all`, a resource python-redmine 2.5 does not register, so the fallback silently failed; it now lists priorities via the enumerations endpoint like the new context section
- **`redmine-issue-workflow` consumes the `.redmine` cache**: Step 1 now checks for a `.redmine` file at the git worktree root and uses its static ID lists as the fast path when `fetched_at` is within 14 days, warning the user and suggesting a `redmine init` refresh when stale; any ID missing from the cache is still verified live
- **`redmine-issue-workflow` deduplicates and maps the tracker by change type**: before creating, the skill searches the target project for an existing matching issue (found → asks the user to update it instead of duplicating); the tracker is chosen by change type (fix/bugfix/hotfix → Bug, otherwise Feature) instead of always defaulting to Feature; required custom fields are asked at confirmation; updates no longer re-append changelog entries for a PR already recorded, and read-only servers get a full text draft for manual creation instead of a silent failure
- **`redmine-issue-workflow` uses the agent's structured ask UI**: param confirmations now go through the agent's ask/choice tool when available (opencode `question`, Codex `request_user_input`) with live option lists, batching 1–4 questions per call; full option lists are embedded as numbered text in the question and answered by typing the number/name (custom/free-text input), with up to 4 clickable shortcuts of the most likely picks, plus a plain-text fallback for agents without an ask tool and for non-interactive sessions (e.g. Codex `exec`)
- **`redmine-issue-workflow` auto-drafts the description and dates**: the agent now generates the full English description from the commit/PR/repo context (template in Section 6) instead of the user writing it from scratch — the user only reviews/edits the draft at confirmation; `start_date`/`due_date` are pre-proposed (commit date, +1 day) and adjustable, never invented by the user
- **`get_project_issue_context` now returns `statuses`**: the consolidated project context includes all issue statuses defined in Redmine (`id`, `name`, `is_closed`), fetched concurrently with the other sections, so agents can pick a valid `status_id` before creating an issue without a separate `list_redmine_issue_statuses` call
- **Issue web links in create results**: `create_redmine_issue` now returns a `url` key on the created issue (built from the Redmine client base URL, e.g. `https://redmine.example.com/issues/42`); `create_redmine_issue_with_subtasks` inherits it on the parent and every created subtask, so agents can hand the user a clickable link right after creation
- **All core issue fields are now required**: `create_redmine_issue` and `create_redmine_issue_with_subtasks` expose `tracker_id` (1 = Bug, 2 = Feature, 3 = Support, 4 = Common, 5 = Testing Task), `priority_id`, `status_id`, `assigned_to_id`, `start_date`, `due_date`, `estimated_hours` and `done_ratio` as dedicated required parameters (in addition to the already-required `project_id`, `subject` and `description`), so no issue can be created with any core field missing. `fields` remains optional and is now limited to `category_id`, `fixed_version_id` and custom fields. Every subtask must also carry all required fields; subtasks with missing fields are reported in `failed_subtasks` instead of being created (breaking change for clients that previously omitted these fields)

### Removed
- **MCP prompts**: all prompt playbooks (`redmine_server_operating_prompt` and the 28 per-tool prompts) are removed from the MCP surface. All agent-facing guidance now lives in tool `description`s (docstrings) and per-parameter `Field(description=...)` metadata, which clients expose to agents by default; no prompt bootstrapping is required

### Fixed
- **Unlimited issue nesting**: `create_redmine_issue` no longer rejects a `parent_issue_id` whose parent is itself a subtask. Redmine supports unlimited nesting depth, so subtasks of subtasks (3+ levels) can now be created; the previous "at most two nesting levels" check was removed while keeping parent-exists and same-project validation

### Changed
- **Log time via issue update**: `update_redmine_issue` accepts optional `spent_hours`/`activity_id`/`time_comments`/`spent_on` parameters and creates a time entry on the issue after a successful update (returned under the `time_entry` key; a logging failure keeps the update and reports `time_entry_error: true`). Logging requires `spent_hours > 0`; empty `fields` now skips the issue update call
- **Per-parameter tool descriptions**: every MCP tool now documents each input parameter (purpose, valid values, defaults) via `Annotated[..., Field(description=...)]`, so the `inputSchema` properties are self-describing for agents; enum constraints added for `mode` (workflow context), `action` (time entries) and `report_type` (scrum report)
- **Subtask support**: `create_redmine_issue` accepts `parent_issue_id` to create an issue as a child of an existing task (validated: parent exists, same project, not already a subtask); `list_redmine_issues` and `search_redmine_issues` accept a `parent_id` filter; every serialized issue now includes a `parent` key (`{id, subject}` or `null`)
- **`redmine-init` stores GitHub↔Redmine account mapping**: during init, the agent detects the current GitHub identity via `gh api user` (falls back to `git config`), matches against the project member list, and stores the mapping in `.redmine` under `user_mappings`. The `redmine-issue-workflow` skill reads this mapping first — if a commit author matches a stored entry, the assignee is set automatically without asking. Optional: map additional committers via `git shortlog -sne --since="6 months"` (compact, few lines). Default: map only the current user to save tokens.
- **`redmine-issue-workflow` supports updating existing issues from PRs/commits**: new Step 5 (Section 6) reads the latest PR/commit (not full git history), finds the matching existing issue by ID or subject prefix, proposes status/done_ratio/description changelog/time log updates, confirms with the user, and executes. Changelog entries are appended to the existing description (never replaced). Time logging uses the issue's `estimated_hours` by default.
- **Agent-facing tool descriptions**: docstrings of core workflow tools (`get_redmine_issue`, `list_redmine_projects`, `get_project_issue_context`, `list_redmine_issues`, `search_redmine_issues`, `create_redmine_issue`, `create_redmine_issue_with_subtasks`, `update_redmine_issue`, `manage_time_entries`) enriched with usage guidance; these are exposed as MCP tool `description`s and are visible to agents even when prompts are not loaded
- **Consolidated project metadata tool**: new `get_project_issue_context` tool fetches trackers, issue categories, members, versions, and issue custom fields for a project in one call (sections fetched concurrently, per-section error isolation, optional `tracker_id` filter for custom fields)
- **Removed legacy tools**: `list_project_trackers`, `list_project_issue_categories`, `list_project_members`, `list_redmine_versions`, and `list_project_issue_custom_fields` are removed from the MCP surface and replaced by `get_project_issue_context` (their internal implementations remain available for reuse)

## [1.1.0] - 2026-03-21
### Fixed
- Version and auth mode are now logged at module import time, ensuring they appear in Docker deployments where the server is started via `uvicorn main:app` directly (bypassing `main()`)
- Pass `log_config=None` to `uvicorn.run()` to preserve the configured logging format in local deployments

### Changed
- Migrated from `mcp[cli]>=1.25.0,<2` to `fastmcp>=3.0.0,<4` (standalone FastMCP v3 package)

### Dependencies
- Bump `uvicorn` from 0.40.0 to 0.42.0
- Bump `black` from 26.1.0 to 26.3.1
- Bump `python-dotenv` from 1.2.1 to 1.2.2
- Updated import from `mcp.server.fastmcp` to `fastmcp`
- Replaced `mcp.streamable_http_app()` with `mcp.http_app(stateless_http=True)` (v3 API)
- Removed `mcp.settings.stateless_http` runtime mutation (`stateless_http` is now passed to `http_app()`)
- Removed `host=` parameter from `FastMCP()` constructor (not a valid v3 parameter; DNS rebinding protection removed from FastMCP v3 entirely — no behaviour change for Docker deployments)
- Converted `list_redmine_issues` and `search_redmine_issues` from `**kwargs` to explicit parameters (FastMCP v3 no longer supports `**kwargs` tool functions); additional arbitrary filters still available via `filters={}` / `options={}` dict parameters

## [1.0.0] - 2026-03-14
### Added
- **New MCP Tool: `list_project_members`** - List members and groups of a Redmine project
  - Returns user/group info along with assigned roles
  - Supports both numeric project IDs and string identifiers
- **New MCP Tools: Time Tracking** - Full time entry management
  - `list_time_entries` - List time entries with filtering by project, issue, user, and date range
  - `create_time_entry` - Log time against projects or issues with activity and date support
  - `update_time_entry` - Modify existing time entries (hours, comments, activity, date)
  - `list_time_entry_activities` - Discover available activity types (Development, Design, etc.) for time entry creation
  - All tools support pagination and use `_get_redmine_client()` for OAuth compatibility
- **50 new unit tests** for project members and time tracking tools (`test_project_members.py`, `test_time_entries.py`)
- **26 new integration tests** covering all 21 MCP tools with zero skips — includes project members (4), time entries (7), custom fields (3), search issues (3), summarize project (3), global search (4), and cleanup (2)
- **OAuth2 per-user authentication mode** (`REDMINE_AUTH_MODE=oauth`)
  - New `oauth_middleware.py`: Starlette middleware that validates `Authorization: Bearer <token>` headers against Redmine's `/users/current.json` before forwarding MCP requests
  - Per-request token isolation via `contextvars.ContextVar` — safe under async concurrent load
  - `GET /.well-known/oauth-protected-resource` endpoint (RFC 8707) — points MCP clients to the authorization server
  - `GET /.well-known/oauth-authorization-server` endpoint (RFC 8414) — advertises Redmine's Doorkeeper OAuth endpoints (`/oauth/authorize`, `/oauth/token`, `/oauth/revoke`) since Redmine does not serve this document itself
  - `POST /revoke` endpoint (RFC 7009) — proxies token revocation to Redmine's `/oauth/revoke`, enabling proper disconnect flow from MCP clients
  - PKCE (`S256`) and both `client_secret_post` / `client_secret_basic` token endpoint auth methods advertised
  - Requires Redmine 6.1+ (Doorkeeper OAuth2 support)
- **`REDMINE_AUTH_MODE` environment variable** — selects `legacy` (default) or `oauth` mode; legacy mode is unchanged so existing deployments require no changes
- **`REDMINE_MCP_BASE_URL` environment variable** — public base URL of this server, used in OAuth discovery documents (only required in oauth mode)
- **`_get_redmine_client()` factory function** in `redmine_handler.py` — creates a per-request Redmine client using OAuth token → API key → username/password priority; replaces the module-level shared client
- **33 new unit tests** for OAuth middleware, discovery endpoints, token revocation, and auth selection logic (`tests/test_oauth_middleware.py`)
- **Prompt Injection Protection** - User-controlled content from Redmine is now wrapped in unique boundary tags to prevent prompt injection attacks against LLM consumers
  - New `wrap_insecure_content()` function wraps non-empty strings in `<insecure-content-{boundary}>` tags with a random 16-character hex boundary per call
  - Applied to 6 helper functions: `_issue_to_dict` (description), `_issue_to_dict_selective` (description), `_journals_to_list` (notes), `_resource_to_dict` (excerpt), `_wiki_page_to_dict` (text), `_version_to_dict` (description)
  - 22 new tests in `test_prompt_injection.py`
- **Read-Only Mode** - Block all write operations via `REDMINE_MCP_READ_ONLY=true` environment variable
  - Guards 5 write tools: `create_redmine_issue`, `update_redmine_issue`, `create_redmine_wiki_page`, `update_redmine_wiki_page`, `delete_redmine_wiki_page`
  - Read tools (`get_redmine_issue`, `list_redmine_projects`, `list_redmine_issues`, etc.) remain fully functional
  - Local operations (`cleanup_attachment_files`) are not restricted
  - 15 new tests in `test_read_only_mode.py`
  - Updated `.env.example` and `.env.docker` with `REDMINE_MCP_READ_ONLY` variable
- **Journal Pagination on `get_redmine_issue`** - New `journal_limit` and `journal_offset` parameters for paginating through issue journals
  - When `journal_limit` is set, response includes `journal_pagination` metadata (`total`, `offset`, `limit`, `count`, `has_more`)
  - Default behavior unchanged (returns all journals without pagination metadata)
  - 9 new tests covering limit, offset, combined pagination, edge cases, and backward compatibility
- **Include Flags on `get_redmine_issue`** - Three new boolean parameters for fetching additional issue data
  - `include_watchers` (default: `false`) - Returns watcher list with `id` and `name`
  - `include_relations` (default: `false`) - Returns issue relations with `id`, `issue_id`, `issue_to_id`, `relation_type`
  - `include_children` (default: `false`) - Returns child issues with `id`, `subject`, `tracker`
  - All flags default to `false` for backward compatibility
  - Include parameters are passed to the Redmine API for server-side inclusion
  - 11 new tests covering all flags, combinations, missing attributes, and structure validation

### Breaking
- **Removed `list_my_redmine_issues`** - Deprecated since v0.11.0. Use `list_redmine_issues(assigned_to_id='me')` instead.
  - All references in docstrings updated to point to `list_redmine_issues()`

### Fixed
- **Custom routes (well-known endpoints) not served at runtime** — `mcp.run()` created a fresh internal app discarding route registrations; switched to `uvicorn.run(app, ...)` so the decorated app instance is always what serves requests
- **`REDMINE_URL` KeyError at import time** — `oauth_middleware.py` now uses `os.environ.get()` instead of `os.environ[]`, so the server starts cleanly even if `REDMINE_URL` is not set before import
- **Legacy client recreated on every tool call** — `_get_redmine_client()` now caches a singleton `_legacy_client` in legacy mode instead of building a new `Redmine()` instance per request
- **OAuth routes exposed in legacy mode** — well-known endpoints and `/revoke` are now only registered when `REDMINE_AUTH_MODE=oauth`

### Changed
- `main()` now runs via `uvicorn.run(app, ...)` directly instead of `mcp.run(transport="streamable-http")` to ensure custom route registrations are preserved

### Improved
- **Code Quality** - Added `.flake8` config for Black compatibility (E203 ignore)

### Contributors
- @mihajlovicjj — OAuth2 per-user authentication, `/revoke` endpoint, discovery endpoints, and 33 new tests ([#71](https://github.com/jztan/redmine-mcp-server/pull/71))
- @mihajlovicjj — Project members and time tracking tools with 50 new tests ([#72](https://github.com/jztan/redmine-mcp-server/pull/72))

## [0.12.1] - 2026-03-05

### Fixed
- **421 Misdirected Request in Docker/public deployments** ([#69](https://github.com/jztan/redmine-mcp-server/issues/69))
  - Pass `SERVER_HOST` to FastMCP so DNS rebinding protection is configured correctly
  - When host is `0.0.0.0` (Docker/public), FastMCP skips auto-enabling DNS rebinding protection, avoiding 421 errors for connections via public IPs

## [0.12.0] - 2026-02-19

### Added
- **New MCP Tool: `list_project_issue_custom_fields`** - Discover issue custom fields for a Redmine project
  - Lists custom field metadata (`id`, `name`, `field_format`, `is_required`, `multiple`, `default_value`)
  - Includes allowed values (`possible_values`) and tracker bindings (`trackers`)
  - Optional `tracker_id` filter to show only fields applicable to a specific tracker
  - 7 unit tests covering serialization, filtering, validation, and error handling
- **New MCP Tool: `list_redmine_versions`** - List versions/milestones for a Redmine project
  - Filter by `project_id` (numeric or string identifier)
  - Optional `status_filter` parameter (open, locked, closed)
  - Client-side filtering with input validation
  - 18 unit tests covering helper, basic functionality, filtering, and error handling
  - 6 integration tests for project ID, string identifier, structure, filtering, and error handling
- **`fixed_version_id` filter** documented for `list_redmine_issues` tool
- **opencode MCP client configuration** added to README with stdio transport via FastMCP proxy (NOTE: opencode has compatibility issues - not recommended)
- `get_redmine_issue` now supports `include_custom_fields` (default: `true`) and can return serialized issue `custom_fields`.
- `update_redmine_issue` now supports updating custom fields by name (for example `{"size": "S"}`) by resolving project custom-field metadata.

### Fixed
- **Required custom field handling** for `create_redmine_issue` and `update_redmine_issue` ([#65](https://github.com/jztan/redmine-mcp-server/issues/65))
  - Auto-retry on validation errors for missing required custom fields (e.g., "cannot be blank", "is not included in the list")
  - Fills values from Redmine custom field `default_value` or `REDMINE_REQUIRED_CUSTOM_FIELD_DEFAULTS` env var
  - Opt-in via `REDMINE_AUTOFILL_REQUIRED_CUSTOM_FIELDS=true` environment variable
  - `create_redmine_issue` now accepts `fields` as a JSON object string for flexible custom field payloads
  - Added `REDMINE_REQUIRED_CUSTOM_FIELD_DEFAULTS` env var for specifying fallback values per field name
  - Updated `.env.example` and `.env.docker` with new environment variables

### Breaking
- **`create_redmine_issue` `extra_fields` parameter** — Previously, passing `extra_fields` as a plain string would forward it directly to Redmine as an attribute. Now it is parsed as a JSON object (or dict) and merged into the issue payload. Callers who relied on the old behaviour of sending a raw `extra_fields` string attribute should migrate to `fields` or provide a JSON object string instead.

### Changed
- **Dependency Updates**
  - `black` upgraded from 25.12.0 to 26.1.0
- Improved issue update validation for named custom fields with clear errors when values are not allowed for the target custom field.

### Contributors
- @sebastianelsner — custom field discovery tool, required custom field handling, and custom field update support ([#65](https://github.com/jztan/redmine-mcp-server/pull/65), [#66](https://github.com/jztan/redmine-mcp-server/pull/66))

### Improved
- **Test Coverage** - 44 new unit tests for custom field helper functions (`redmine_handler.py` lines 474-640)
  - Covers `_is_true_env`, `_normalize_field_label`, `_parse_create_issue_fields`, `_extract_possible_values`, `_extract_missing_required_field_names`, `_load_required_custom_field_defaults`, `_is_missing_custom_field_value`, `_is_allowed_custom_field_value`, `_resolve_required_custom_field_value`
  - `redmine_handler.py` coverage improved from 94% to 97% (with integration tests)
  - Overall coverage improved from 95% to 98%
- **Documentation** - Updated README and tool-reference.md
  - Tool count updated from 15 to 17
  - Added `list_project_issue_custom_fields` to Project Management category in README
  - Added full `list_project_issue_custom_fields` documentation to tool-reference.md
  - Added `list_redmine_versions` to Project Management category in README
  - Added full tool documentation to tool-reference.md with parameters, examples, and usage guidance
  - Documented `fixed_version_id` parameter for `list_redmine_issues`

## [0.11.0] - 2026-02-14

### Added
- **New MCP Tool: `list_redmine_issues`** - General-purpose issue listing with flexible filtering ([#64](https://github.com/jztan/redmine-mcp-server/issues/64))
  - Filter by `project_id`, `status_id`, `tracker_id`, `assigned_to_id`, `priority_id`, `sort`
  - `assigned_to_id` supports numeric user IDs or `'me'` for the authenticated user
  - `fields` parameter for selective field returns to reduce token usage
  - Full pagination support with `limit`, `offset`, and `include_pagination_info`
  - Supports string project identifiers (e.g., `"my-project"`) in addition to numeric IDs
- **Comprehensive Test Suite** - 34 unit tests and 15 integration tests for the new tool
  - Covers filters, pagination, field selection, combined filters, error handling, and MCP parameter unwrapping
  - Integration tests verify real Redmine API behavior including sort order and field selection

### Changed
- **`list_my_redmine_issues` refactored** as a thin wrapper around `list_redmine_issues(assigned_to_id='me')`
  - Full backward compatibility maintained
  - All existing calls continue to work unchanged

### Deprecated
- **`list_my_redmine_issues`** - Will be removed in a future release
  - Use `list_redmine_issues(assigned_to_id='me')` instead
  - Wrapper delegates all parameters to `list_redmine_issues`

### Improved
- **Documentation** - Updated README and tool-reference.md
  - Tool count updated from 14 to 15
  - Tool reference now the single source of truth for tool documentation

## [0.10.0] - 2026-01-11

### Added
- **Wiki Page Editing** - Three new MCP tools for full wiki page lifecycle management
  - `create_redmine_wiki_page(project_id, wiki_page_title, text, comments)` - Create new wiki pages
  - `update_redmine_wiki_page(project_id, wiki_page_title, text, comments)` - Update existing wiki pages
  - `delete_redmine_wiki_page(project_id, wiki_page_title)` - Delete wiki pages
  - Includes change log comment support for create/update operations
  - 17 new tests with comprehensive error handling coverage
- **Centralized Error Handler** - New `_handle_redmine_error()` function for consistent, actionable error messages
  - Handles 12 error types: SSL, connection, timeout, auth, forbidden, server error, validation, version mismatch, protocol, not found, and more
  - Error messages include specific error types, actionable guidance, and relevant context (URLs, resource IDs, environment variables)
  - All 10 MCP tools updated to use centralized error handling
  - 21 new tests added for comprehensive error handling coverage

### Changed
- **Logging Improvements** - Replaced remaining `print()` statements with proper `logger` calls throughout codebase

### Improved
- **Code Coverage Target** - Increased Codecov target from 70% to 80%
- **Test Coverage** - Improved `redmine_handler.py` coverage from 93% to 99%
  - Added 29 new tests covering edge cases and error handling paths
  - Total test count increased from 302 to 331
  - Only 5 module initialization lines remain uncovered (import-time code)
- **Documentation** - Added MCP architecture lessons blog post to README resources section

## [0.9.1] - 2026-01-04

### Removed
- **BREAKING**: Removed deprecated `download_redmine_attachment()` function
  - Was deprecated in v0.4.0 with security advisory (CWE-22, CVSS 7.5)
  - Use `get_redmine_attachment_download_url()` instead for secure attachment downloads

### Changed
- **Dependency Updates**
  - `mcp[cli]` pinned to >=1.25.0,<2 (from >=1.19.0) for latest stable v1.x
  - `uvicorn` upgraded from 0.38.0 to 0.40.0

### Improved
- **Test Coverage** - Improved from 76% to 88% with comprehensive test suite enhancements
- **CI/CD** - Moved coverage upload from PR workflow to publish workflow

## [0.9.0] - 2025-12-21

### Added
- **Global Search Tool** - `search_entire_redmine(query, resources, limit, offset)` for searching across issues and wiki pages
  - Supports resource type filtering (`issues`, `wiki_pages`)
  - Server-side pagination with configurable limit (max 100) and offset
  - Returns categorized results with count breakdown by type
  - Requires Redmine 3.3.0+ for search API support
- **Wiki Page Retrieval** - `get_redmine_wiki_page(project_id, wiki_page_title, version, include_attachments)` for retrieving wiki content
  - Supports both string and integer project identifiers
  - Optional version parameter for retrieving specific page versions
  - Optional attachment metadata inclusion
  - Returns full page content with author and project info
- **Version Logging** - Server now logs version at startup

### Changed
- **Logging Improvements** - Replaced `print()` with `logging` module for consistent log formatting

## [0.8.1] - 2025-12-11

### Added
- **Test Coverage Badge** - Added test coverage tracking via Codecov integration
- **Unit Tests for AttachmentFileManager** - Comprehensive test coverage for file management module

### Changed
- **Dependency Updates** - Updated core and development dependencies to latest versions
  - `python-dotenv` upgraded from 1.1.0 to 1.2.1
  - `pytest-mock` upgraded from 3.14.1 to 3.15.1
  - `pytest-cov` upgraded from 6.2.1 to 7.0.0
  - `pytest` upgraded from 8.4.0 to 9.0.2
  - `uvicorn` upgraded from 0.34.2 to 0.38.0
  - `pytest-asyncio` upgraded from 1.0.0 to 1.3.0
  - `black` upgraded from 25.9.0 to 25.12.0
- **CI/CD Improvements** - Updated GitHub Actions dependencies
  - `actions/checkout` upgraded from 4 to 6
  - `actions/setup-python` upgraded from 5 to 6
  - `actions/github-script` upgraded from 7 to 8

### Improved
- **Issue Management Workflows** - Added GitHub issue templates and automation
  - Bug report and feature request issue templates
  - Stale issue manager workflow for automatic issue cleanup
  - Lock closed issues workflow
  - Auto-close label removal workflow
- **Dependabot Integration** - Configured automated dependency updates for uv, GitHub Actions, and Docker

## [0.8.0] - 2025-12-08

### Security
- **Removed private keys from repository** - Addresses GitGuardian secret exposure alert
  - Test SSL certificates now generated dynamically in CI/CD pipeline
  - Added `generate-test-certs.sh` script for local and CI certificate generation
  - Updated `.gitignore` to exclude all generated certificate files
  - Private keys no longer stored in version control

### Added
- **SSL Certificate Configuration** - Comprehensive SSL/TLS support for secure Redmine connections
  - **Self-Signed Certificates** - `REDMINE_SSL_CERT` environment variable for custom CA certificates
    - Support for `.pem`, `.crt`, `.cer` certificate formats
    - Path validation with existence and file type checks
    - Clear error messages for troubleshooting
  - **Mutual TLS (mTLS)** - `REDMINE_SSL_CLIENT_CERT` environment variable for client certificate authentication
    - Support for separate certificate and key files (comma-separated format)
    - Support for combined certificate files
    - Compatibility with unencrypted private keys (Python requests requirement)
  - **SSL Verification Control** - `REDMINE_SSL_VERIFY` environment variable to enable/disable verification
    - Defaults to `true` for security (secure by default)
    - Warning logs when SSL verification is disabled
    - Development/testing flexibility with explicit configuration
  - **Integration Testing** - 9 comprehensive integration tests with real SSL certificates
    - Test certificate generation using OpenSSL
    - Validation of all SSL configuration scenarios
    - Certificate path resolution and error handling tests

### Changed
- Enhanced Redmine client initialization with SSL configuration support
- Updated environment variable parsing for SSL options
- Improved error handling for SSL certificate validation

### Improved
- **Security** - Secure by default with SSL verification enabled
  - Certificate path validation prevents configuration errors
  - Clear warnings for insecure configurations (SSL disabled)
  - Comprehensive logging for SSL setup and errors
- **Flexibility** - Support for various SSL deployment scenarios
  - Self-signed certificates for internal infrastructure
  - Mutual TLS for high-security environments
  - Docker-compatible certificate mounting
- **Documentation** - Extensive updates across all documentation:
  - **README.md** - New SSL Certificate Configuration section with examples
    - Environment variables table updated with SSL options
    - Collapsible sections for different SSL scenarios
    - Link to troubleshooting guide for SSL issues
  - **docs/troubleshooting.md** - Comprehensive SSL troubleshooting section
    - 8 detailed troubleshooting scenarios with solutions
    - OpenSSL command examples for certificate validation
    - Docker deployment SSL configuration guide
    - Troubleshooting checklist for common issues
  - **docs/tool-reference.md** - New Security Best Practices section
    - SSL/TLS configuration best practices
    - Authentication security guidelines
    - File handling security features
    - Docker deployment security recommendations

### Fixed
- **CI/CD** - Added SSL certificate generation step to PyPI publish workflow
  - Tests were failing in GitHub Actions due to missing test certificates
  - Certificate generation now runs before tests in all CI workflows

### Technical Details
- **Test Coverage** - Added 29 comprehensive tests (20 unit + 9 integration)
  - Unit tests for environment variable parsing and SSL configuration logic
  - Integration tests with real certificate files
  - Error handling tests for missing/invalid certificates
- **Certificate Validation** - Robust path validation with clear error messages
  - `Path.resolve()` for symlink resolution
  - File existence and type checks
  - Original and resolved paths in error messages
- **Client Certificate Support** - Flexible format handling
  - Split comma-separated paths with `maxsplit=1`
  - Strip whitespace from paths
  - Support both tuple and single file formats
- **Code Quality** - All changes PEP 8 compliant and formatted with Black
- **Backward Compatibility** - Fully compatible with existing deployments
  - SSL verification enabled by default (same as before)
  - No changes required for users without custom SSL needs
  - Optional SSL configuration for advanced scenarios
## [0.7.1] - 2025-12-02

### Fixed
- **Critical: Redmine client initialization failure when installed via pip** ([#40](https://github.com/jztan/redmine-mcp-server/issues/40))
  - `.env` file is now loaded from the current working directory first, then falls back to package directory
  - Previously, the server only looked for `.env` relative to the installed package location (site-packages), causing "Redmine client not initialized" errors for pip-installed users
  - Added helpful warning messages when `REDMINE_URL` or authentication credentials are missing
  - Removed redundant `load_dotenv()` call from `main.py` to avoid duplicate initialization

### Added
- **Regression Tests** - Added 8 new tests in `test_env_loading.py` to prevent future regressions:
  - Tests for `.env` loading from current working directory
  - Tests for warning messages when configuration is missing
  - Tests for CWD precedence over package directory

### Migration Notes
- **No Breaking Changes** - Existing configurations continue to work
- **Recommended** - Place your `.env` file in the directory where you run the server (current working directory)
- **Fallback** - If no `.env` found in CWD, the package directory is checked as before

## [0.7.0] - 2025-11-29

### Added
- **Search Optimization** - Comprehensive enhancements to `search_redmine_issues()` to prevent MCP token overflow
  - **Pagination Support** - Server-side pagination with `limit` (default: 25, max: 1000) and `offset` parameters
  - **Field Selection** - Optional `fields` parameter for selective field inclusion to reduce token usage
  - **Native Search Filters** - Support for Redmine Search API native filters:
    - `scope` parameter (values: "all", "my_project", "subprojects")
    - `open_issues` parameter for filtering open issues only
  - **Pagination Metadata** - Optional structured response with `include_pagination_info` parameter
  - **Helper Function** - Added `_issue_to_dict_selective()` for efficient field filtering

### Changed
- **Default Behavior** - `search_redmine_issues()` now returns max 25 issues by default (was unlimited)
  - Prevents MCP token overflow (25,000 token limit)
  - Use `limit` parameter to customize page size
  - Fully backward compatible for existing usage patterns

### Improved
- **Performance** - Significant improvements for search operations:
  - Memory efficient: Uses server-side pagination
  - Token efficient: Default limit keeps responses under 2,000 tokens
  - ~95% token reduction possible with minimal field selection
  - ~87% faster response times for large result sets
- **Documentation** - Comprehensive updates:
  - Updated `docs/tool-reference.md` with detailed search parameters and examples
  - Added "When to Use" guidance (search vs list_my_redmine_issues)
  - Documented Search API limitations and filtering capabilities
  - Added performance tips and best practices

### Technical Details
- **Search API Limitations** - Documented that Search API supports text search with scope/open_issues filters only
  - For advanced filtering by project_id, status_id, priority_id, etc., use `list_my_redmine_issues()`
  - Search API does not provide total_count (pagination uses conservative estimation)
- **Test Coverage** - Added 81 comprehensive unit tests:
  - 29 tests for field selection helper
  - 22 tests for pagination support  - 15 tests for field selection integration
  - 15 tests for native filters
- **Code Quality** - All changes are PEP 8 compliant and formatted with Black

### Migration Notes
- **Fully Backward Compatible** - No breaking changes for existing code
- **New Default Limit** - If you need more than 25 results, explicitly set `limit` parameter
- **Field Selection** - `fields=None` (default) returns all fields for backward compatibility
- **Pagination** - Use `include_pagination_info=True` for structured responses with metadata

## [0.6.0] - 2025-10-25

### Changed
- **Dependency Updates** - Updated core dependencies to latest versions
  - `fastapi[standard]` upgraded from >=0.115.12 to >=0.120.0
  - `mcp[cli]` upgraded from >=1.14.1 to >=1.19.0

### Security
- **MCP Security Fix** - Includes security patch from MCP v1.19.0 (CVE-2025-62518)

### Improved
- **FastAPI Enhancements** - Benefits from latest bug fixes and improvements:
  - Mixed Pydantic v2/v1 mode for gradual migration support
  - Fixed `StreamingResponse` behavior with `yield` dependencies
  - Enhanced OpenAPI schema support (array values, external_docs parameter)
  - Improved Pydantic 2.12.0+ compatibility
  - Better validation error handling for Form and File parameters
- **MCP Protocol Improvements** - Enhanced capabilities from latest updates:
  - Tool metadata support in FastMCP decorators
  - OAuth scope selection and step-up authorization
  - Paginated list decorators for prompts, resources, and tools
  - Improved Unicode support for HTTP transport
  - Enhanced documentation structure and testing guidance
  - Better OAuth protected resource metadata handling per RFC 9728

### Notes
- Pydantic v1 support is deprecated in FastAPI v0.119.0 and will be removed in a future version
- All existing functionality remains backward compatible
- No breaking changes for current users
- Python 3.10-3.13 support maintained (Python 3.14 support available in dependencies but not yet tested in this project)

## [0.5.2] - 2025-10-09

### Documentation
- **Major README reorganization** - Comprehensive cleanup for professional, user-focused documentation
  - Created separate documentation guides:
    - `docs/tool-reference.md` - Complete tool documentation with examples
    - `docs/troubleshooting.md` - Comprehensive troubleshooting guide
    - `docs/contributing.md` - Complete developer guide with setup, testing, and contribution guidelines
  - Refactored MCP client configurations with collapsible `<details>` sections
  - Removed development-focused content from README (moved to contributing guide)
  - Streamlined README structure:
    - Cleaner Quick Start with proper navigation
    - Focused Features section (replaced "Comprehensive Testing" with "Pagination Support")
    - Removed redundant sections (Usage, Python Version Compatibility, development notes)
    - Added proper Troubleshooting and Contributing sections
    - Enhanced Additional Resources with all documentation links

### Improved
- **Professional documentation structure** - README now focuses purely on end-user usage
- **Better information architecture** - Clear separation between user docs and developer docs
- **Enhanced discoverability** - All documentation easily accessible with proper linking
- **Cleaner presentation** - Collapsible sections and categorized lists reduce visual clutter
- **Industry-standard pattern** - Documentation structure matches professional open-source projects

### Fixed
- Quick Start .env reference now properly links to Installation section
- Contributing link in quick navigation now points to correct location
- Removed duplicate and redundant information across README
- All internal documentation links verified and corrected

## [0.5.1] - 2025-10-08

### Documentation
- **Updated MCP client configurations** - Comprehensive update to all MCP client setup instructions
  - VS Code: Added native MCP support with CLI, Command Palette, and manual configuration methods
  - Codex CLI: New section with CLI command and TOML configuration format
  - Kiro: Updated to use mcp-client-http bridge for HTTP transport compatibility
  - Generic clients: Expanded with both HTTP and command-based configuration formats
  - Removed Continue extension section (replaced by VS Code native support)
- All configurations verified against official documentation and real-world examples

### Improved
- Enhanced README MCP client configuration section for better user experience
- Clearer installation instructions for various MCP-compatible clients
- More accurate configuration examples reflecting current client capabilities

## [0.5.0] - 2025-09-25

### Added
- **Python 3.10+ support** - Expanded compatibility from Python 3.13+ to Python 3.10+
- CI/CD matrix testing across Python 3.10, 3.11, 3.12, and 3.13 versions
- Python version compatibility matrix in documentation
- GitHub Actions workflows for multi-version testing before PyPI publication

### Changed
- **BREAKING**: Minimum Python requirement lowered from 3.13+ to 3.10+
- Updated project classifiers to include Python 3.10, 3.11, and 3.12
- Enhanced CI/CD pipeline with comprehensive multi-version testing
- Version bumped to 0.5.0 for major compatibility expansion

### Improved
- **10x larger potential user base** with Python 3.10+ support
- Full backward compatibility maintained across all Python versions
- Zero source code changes required for compatibility expansion
- Enhanced documentation with deployment-specific Python version guidance
- Updated all metadata files (server.json, roadmap.md) for version consistency

### Fixed
- Docker deployment script now correctly uses `.env.docker` instead of `.env`
- Maintains proper deployment compatibility (local uses `.env`, Docker uses `.env.docker`)

### Technical
- Configuration-only implementation approach for maximum safety
- Ultra-minimal development setup (Python 3.13.1 local, CI handles multi-version)
- All 71 tests validated across Python 3.10-3.13 via GitHub Actions
- Maintained Docker deployment with Python 3.13 for optimal performance

## [0.4.5] - 2025-09-24

### Improved
- Enhanced PyPI installation documentation with step-by-step instructions
- Simplified installation process with clearer configuration examples
- Updated development documentation with improved setup guidance
- Streamlined package management and dependency handling

### Documentation
- Added comprehensive PyPI installation guide as primary installation method
- Improved environment configuration examples with practical defaults
- Enhanced README structure for better user onboarding experience
- Updated development workflow documentation

## [0.4.4] - 2025-09-23

### Fixed
- PyPI badges and links in README now point to correct package name `redmine-mcp-server`
- Previously pointed to old package name `mcp-redmine`

## [0.4.3] - 2025-09-23

### Added
- MCP Registry support with server.json configuration
- MCP server name identifier in README for registry validation

### Changed
- Updated README with registry identification metadata
- Version bump for PyPI republication with registry validation support

## [0.4.2] - 2025-09-23

### Added
- PyPI package publishing support as `redmine-mcp-server`
- Console script entry point: `redmine-mcp-server` command
- Comprehensive package metadata for PyPI distribution
- GitHub Actions workflow for automated PyPI publishing

### Changed
- Updated package name from `mcp-redmine` to `redmine-mcp-server` for PyPI
- Enhanced pyproject.toml with full package metadata and classifiers
- Added main() function for console script execution

### Improved
- Better package discoverability with keywords and classifications
- Professional package structure following PyPI best practices
- Automated release workflow for seamless publishing

## [0.4.1] - 2025-09-23

### Fixed
- GitHub Actions CI test failure in security validation tests
- Updated test assertions to handle Redmine client initialization state properly
- Security validation tests now pass consistently in CI environments

### Improved
- Enhanced GitHub Actions workflow with manual dispatch trigger
- Added verbose test output for better CI debugging
- Improved test reliability across different environments

## [0.4.0] - 2025-09-22

### Added
- `get_redmine_attachment_download_url()` - Secure replacement for attachment downloads
- Comprehensive security validation test suite
- Server-controlled storage and expiry policies for enhanced security

### Changed
- Updated MCP library to v1.14.1
- Integration tests now create their own test attachments for reliability
- Attachment files always use UUID-based directory structure

### Deprecated
- `download_redmine_attachment()` - Use `get_redmine_attachment_download_url()` instead
  - ⚠️ SECURITY: `save_dir` parameter vulnerable to path traversal (CWE-22, CVSS 7.5)
  - `expires_hours` parameter exposes server policies to clients
  - Will be removed in v0.5.0

### Fixed
- Path traversal vulnerability in attachment downloads eliminated
- Integration test no longer skipped due to missing attachments

### Security
- **CRITICAL**: Fixed path traversal vulnerability in attachment downloads (CVSS 7.5)
- Removed client control over server storage configuration
- Enhanced logging for security events and deprecated function usage

## [0.3.1] - 2025-09-21

### Fixed
- Integration test compatibility with new attachment download API format
- Test validation now properly checks HTTP download URLs instead of file paths
- Comprehensive validation of all attachment response fields (download_url, filename, content_type, size, expires_at, attachment_id)

## [0.3.0] - 2025-09-21

### Added
- **Automatic file cleanup system** with configurable intervals and expiry times
- `AUTO_CLEANUP_ENABLED` environment variable for enabling/disabling automatic cleanup (default: true)
- `CLEANUP_INTERVAL_MINUTES` environment variable for cleanup frequency (default: 10 minutes)
- `ATTACHMENT_EXPIRES_MINUTES` environment variable for default attachment expiry (default: 60 minutes)
- Background cleanup task with lazy initialization via MCP tool calls
- Cleanup status endpoint (`/cleanup/status`) for monitoring background task
- `CleanupTaskManager` class for managing cleanup task lifecycle
- Enhanced health check endpoint with cleanup task initialization
- Comprehensive file management configuration documentation in README

### Changed
- **BREAKING**: `CLEANUP_INTERVAL_HOURS` replaced with `CLEANUP_INTERVAL_MINUTES` for finer control
- Default attachment expiry configurable via environment variable instead of hardcoded 24 hours
- Cleanup task now starts automatically when first MCP tool is called (lazy initialization)
- Updated `.env.example` with new minute-based configuration options

### Improved
- More granular control over cleanup timing with minute-based intervals
- Better resource management with automatic cleanup task lifecycle
- Enhanced monitoring capabilities with cleanup status endpoint
- Clearer documentation with practical configuration examples for development and production

## [0.2.1] - 2025-09-20

### Added
- HTTP file serving endpoint (`/files/{file_id}`) for downloaded attachments
- Secure UUID-based file URLs with automatic expiry (24 hours default)
- New `file_manager.py` module for attachment storage and cleanup management
- `cleanup_attachment_files` MCP tool for expired file management
- PUBLIC_HOST/PUBLIC_PORT environment variables for external URL generation
- PEP 8 compliance standards and development tools (flake8, black)
- Storage statistics tracking for attachment management

### Changed
- **BREAKING**: `download_redmine_attachment` now returns `download_url` instead of `file_path`
- Attachment downloads now provide HTTP URLs for external access
- Docker URL generation fixed (uses localhost instead of 0.0.0.0)
- Dependencies optimized (httpx moved to dev/test dependencies)

### Fixed
- Docker container URL accessibility issues for downloaded attachments
- URL generation for external clients in containerized environments

### Improved
- Code quality with full PEP 8 compliance across all Python modules
- Test coverage for new HTTP URL return format
- Documentation updated with file serving details

## [0.2.0] - 2025-09-20

### Changed
- **BREAKING**: Migrated from FastAPI/SSE to FastMCP streamable HTTP transport
- **BREAKING**: MCP endpoint changed from `/sse` to `/mcp`
- Updated server architecture to use FastMCP's native HTTP capabilities
- Simplified initialization and removed FastAPI dependency layer

### Added
- Native FastMCP streamable HTTP transport support
- opencode CLI setup command documentation (NOTE: opencode has compatibility issues - not recommended)
- Stateless HTTP mode for better scalability
- Smart issue summarization tool with comprehensive project analytics

### Improved
- Better MCP protocol compliance with native FastMCP implementation
- Reduced complexity by removing custom FastAPI/SSE layer
- Updated all documentation to reflect new transport method
- Enhanced health check endpoint with service identification

### Migration Notes
- Existing MCP clients need to update endpoint from `/sse` to `/mcp`
- opencode users can now use: `claude mcp add --transport http redmine http://127.0.0.1:8000/mcp` (NOTE: opencode has compatibility issues - not recommended)
- Server initialization simplified with `mcp.run(transport="streamable-http")`

## [0.1.6] - 2025-06-19
### Added
- New MCP tool `search_redmine_issues` for querying issues by text.

## [0.1.5] - 2025-06-18
### Added
- `get_redmine_issue` can now return attachment metadata via a new
  `include_attachments` parameter.
- New MCP tool `download_redmine_attachment` for downloading attachments.

## [0.1.4] - 2025-05-28

### Removed
- Deprecated `get_redmine_issue_comments` tool. Use `get_redmine_issue` with
  `include_journals=True` to retrieve comments.

### Changed
- `get_redmine_issue` now includes issue journals by default. A new
  `include_journals` parameter allows opting out of comment retrieval.

## [0.1.3] - 2025-05-27

### Added
- New MCP tool `list_my_redmine_issues` for retrieving issues assigned to the current user
- New MCP tool `get_redmine_issue_comments` for retrieving issue comments
## [0.1.2] - 2025-05-26

### Changed
- Roadmap moved to its own document with updated plans
- Improved README badges and links

### Added
- New MCP tools `create_redmine_issue` and `update_redmine_issue` for managing issues
- Documentation updates describing the new tools
- Integration tests for issue creation and update
- Integration test for Redmine issue management

## [0.1.1] - 2025-05-25

### Changed
- Updated project documentation with correct repository URLs
- Updated LICENSE with proper copyright (2025 Kevin Tan and contributors)
- Enhanced VS Code integration documentation
- Improved .gitignore to include test coverage files


## [0.1.0] - 2025-05-25

### Added
- Initial release of Redmine MCP Server
- MIT License for open source distribution
- Core MCP server implementation with FastAPI and SSE transport
- Two primary MCP tools:
  - `get_redmine_issue(issue_id)` - Retrieve detailed issue information
  - `list_redmine_projects()` - List all accessible Redmine projects
- Comprehensive authentication support (username/password and API key)
- Modern Python project structure with uv package manager
- Complete testing framework with 20 tests:
  - 10 unit tests for core functionality
  - 7 integration tests for end-to-end workflows
  - 3 connection validation tests
- Docker containerization support:
  - Multi-stage Dockerfile with security hardening
  - Docker Compose configuration with health checks
  - Automated deployment script with comprehensive management
  - Production-ready container setup with non-root user
- Comprehensive documentation:
  - Detailed README.md with installation and usage instructions
  - Complete API documentation with examples
  - Docker deployment guide
  - Testing framework documentation
- Git Flow workflow implementation with standard branching strategy
- Environment configuration templates and examples
- Advanced test runner with coverage reporting and flexible execution

### Technical Features
- **Architecture**: FastAPI application with Server-Sent Events (SSE) transport
- **Security**: Authentication with Redmine instances, non-root Docker containers
- **Testing**: pytest framework with mocks, fixtures, and comprehensive coverage
- **Deployment**: Docker support with automated scripts and health monitoring
- **Documentation**: Complete module docstrings and user guides
- **Development**: Modern Python toolchain with uv, Git Flow, and automated testing

### Dependencies
- Python 3.13+
- FastAPI with standard extensions
- MCP CLI tools
- python-redmine for Redmine API integration
- Docker for containerization
- pytest ecosystem for testing

### Compatibility
- Compatible with Redmine 3.x and 4.x instances
- Supports both username/password and API key authentication
- Works with Docker and docker-compose
- Tested on macOS and Linux environments

[0.12.1]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.12.1
[0.12.0]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.12.0
[0.11.0]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.11.0
[0.10.0]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.10.0
[0.9.1]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.9.1
[0.9.0]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.9.0
[0.8.1]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.8.1
[0.8.0]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.8.0
[0.7.1]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.7.1
[0.7.0]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.7.0
[0.6.0]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.6.0
[0.5.2]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.5.2
[0.5.1]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.5.1
[0.5.0]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.5.0
[0.4.5]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.4.5
[0.4.4]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.4.4
[0.4.3]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.4.3
[0.4.2]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.4.2
[0.4.1]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.4.1
[0.4.0]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.4.0
[0.3.1]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.3.1
[0.3.0]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.3.0
[0.2.1]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.2.1
[0.2.0]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.2.0
[0.1.6]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.1.6
[0.1.5]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.1.5
[0.1.4]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.1.4
[0.1.3]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.1.3
[0.1.2]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.1.2
[0.1.1]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.1.1
[0.1.0]: https://github.com/jztan/redmine-mcp-server/releases/tag/v0.1.0
