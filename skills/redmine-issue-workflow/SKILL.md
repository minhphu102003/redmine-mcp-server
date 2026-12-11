---
name: redmine-issue-workflow
description: Use when creating or updating a Redmine issue (also triggers on Vietnamese "tạo issue/task trên Redmine", "tạo task", "create issue", "cập nhật issue", "update issue", "đọc commit rồi update issue", "tạo issue từ code"). Covers gathering project context, verifying IDs against live data, mapping commit authors to Redmine members via `.redmine` `user_mappings`, applying the [Module] [Role] naming rule, asking for the correct tracker (Bug for fixes, Task for Developer work, Feature only for large items that a Leader/Manager closes), recording the deployment environment (Dev/STG/PROD) so testers know where to verify, checking for duplicates before creating, filling the standard English description template, and updating existing issues by comparing code context with current issue fields. Use ONLY for Redmine issue creation/update, not for general Redmine queries or wiki work.
---

# Redmine Issue Workflow

Create or update a Redmine issue from a description, uncommitted code changes, a GitHub PR, or a specific commit. **Generic across projects and agents** — no hardcoded project/member IDs, tool names, or instance values. The only source of truth is live Redmine data fetched in the current session. Tools are described by **capability**, not name.

---

## 1. Core rules

1. **Live data first** — never trust memory or this skill's examples. Exception: a fresh `.redmine` cache (≤ 14 days) is a trusted fast path for static lists. Anything missing from cache or dynamic (allowed status transitions, parent-issue validity) must be fetched live. Stale cache → warn + suggest `redmine init`; no cache → live lookups.
2. **Verify before creating/updating**: project, trackers, statuses, priorities, members, versions, categories.
3. **Issue content is English** (subject + description).
4. **Ask-before-act**: every required parameter is confirmed with the user — never silently chosen. Use the agent's structured ask tool; plain text as fallback. Ask-tool limits: 1–4 questions per call, ≤ 4 clickable options per question. For longer lists, embed full numbered list in question text. Batch confirmations when possible. This rule applies to all "default" fields below (status, priority, tracker, assignee, dates, category, version, custom fields, estimated_hours, done_ratio).
5. **Description is auto-drafted by you**, not the user: fill the template (Step 6) fully from context. The user only reviews/edits at confirmation.
6. **Dates are pre-proposed**: start = commit date or today, due = start + 1 day — present as defaults, user adjusts.
7. **Two modes**: **create** (new issue) and **update** (existing issue). User chooses first.
8. **Subject format**: `[<module>] [<role>] <title>` — module and role chosen by the user, title comes from input.
9. **"Task này đang làm gì?"** — this question appears in both create and update flows to gather context about the work.
10. After moving/editing this skill file, remind the user to **restart the agent** for the skill to load.
11. **Tracker is a decision, not a default.** The tracker controls who may create the issue, which assignee is legal, and which status transitions exist. Always ask (Step 3e). Developer implementation work → **Task**; **Feature** is a large container that only Leader/Manager can close; **Bug** is for defect fixes.
12. **Every code change records its deployment environment.** Dev / Staging / Production (or "not deployed yet") goes into the fixed `## 8. Deployment` block, so a tester can see exactly where to retest.

---

## Lifecycle map

```mermaid
flowchart TD
    U["User: create or update issue"] --> M{"Create or Update?"}
    M -->|Create| C["Load project context<br/>.redmine cache or live"]
    M -->|Update| R["Read issue + journals"]
    C --> T{"What kind of work?"}
    T -->|Defect fix| BUG["Bug"]
    T -->|Developer deliverable| TASK["Task<br/>default for Developer"]
    T -->|Large item / story| FEAT["Feature<br/>Leader/Manager owns Done/Closed"]
    T -->|QA work| TEST["Testing Task"]
    T -->|UI/UX proposal| ENH["Enhancement"]
    T -->|Ops / account request| SUP["Support"]
    T -->|Meeting / admin| COM["Common"]
    BUG --> S["Subject: [Module] [Role] Title"]
    TASK --> S
    FEAT --> S
    TEST --> S
    ENH --> S
    SUP --> S
    COM --> S
    S --> DESC["Auto-draft English description 1-9"]
    DESC --> DEP{"Code change?"}
    DEP -->|Yes| ENV["Record deployment<br/>Dev / STG / PROD<br/>in section 8"]
    DEP -->|No| SKIP["Section 8 =<br/>Not deployed yet"]
    ENV --> CONF["Confirm all fields with user"]
    SKIP --> CONF
    CONF --> WRITE["Create or update in Redmine"]
    WRITE --> HANDOFF["After merge/deploy:<br/>move status per live workflow<br/>append changelog"]
    HANDOFF --> QA["Tester verifies on the<br/>environment ticked in section 8"]
```

---

## Step 0 — Create hay Update?

Hỏi user:

**"Bạn muốn tạo issue mới hay cập nhật issue có sẵn?"**
1. **Tạo issue mới** (create) → Step 1
2. **Cập nhật issue** (update) → Step 5

---

## Step 1 — Gather Redmine project context

1. **Cache check (fast path)**: if `.redmine` exists at git worktree root and fresh (≤ 14 days) → use its lists. Stale → warn + suggest `redmine init`. Missing ID → fetch live. No file → fetch all live. If the cache predates a tracker that now exists (e.g. `Enhancement`) or its `trackers` list disagrees with live data, refresh with `redmine init` or fetch that list live.
2. **List projects** → find target project and its ID.
3. **Get project issue context** → trackers, members + roles, categories, versions, custom_fields, statuses, priorities.
4. **Statuses**: from context when present; otherwise call separate status-list tool.
5. **Priorities**: from context. **Never assume** `1=Low, 2=Normal, 3=High, 4=Urgent` — instances differ.

---

## Step 2 — Task này đang làm gì?

Ask the user for the context of the work:

**"Task này đang làm gì?"**

| # | Mode | Input | Agent |
|---|------|-------|-------|
| 1 | **describe** | User gõ mô tả tay | Dùng trực tiếp làm title/description |
| 2 | **changes** | Code chưa commit | `git status` + `git diff --stat` + `git diff` |
| 3 | **PR** | PR trên GitHub | User paste link/number → `gh api pulls/<n>` |
| 4 | **commit** | Commit cụ thể | User paste hash → `git show <hash>` |

### Mode: describe
- User cung cấp: mô tả task (title và/hoặc description)
- Agent: draft title nếu user chỉ cung description

### Mode: changes
- User cung cấp: không gì (dùng working tree hiện tại)
- Agent: `git status` + `git diff --stat` + `git diff`
- Draft title từ files changed và nội dung diff
- Author: `git config user.name` / `user.email`

### Mode: PR
- User cung cấp: PR number hoặc URL
- Agent: `gh api "repos/<owner>/<repo>/pulls/<n>"` → title, body, state, merged date, files changed, author
- Also: `pulls/<n>/commits` → latest commit for subject/date

### Mode: commit
- User cung cấp: commit hash
- Agent: `git show <hash>` hoặc `gh api repos/.../commits/<sha>` → subject, files changed, author, date
- Local: `git log -1 --format="%s%n%b%n%an <%ae>" <sha>` + `git diff <sha>~1 <sha> --stat`

---

## Step 3 — Map data to issue

### 3a. Author → Redmine member

- Read `.redmine` `user_mappings` (set up by `redmine-init`); match by `github` login or `git_email` → use `redmine_user_id` directly.
- No mapping or no confident match → **ask the user**.

### 3b. Ask user — `[Module] [Role]`

Ask two questions:

1. **Module/Feature name**: what module does this change belong to? (e.g. `Auth`, `Payment`, `Dashboard`, `Chat`)
2. **Role**: what layer?
   - `Backend`
   - `Frontend`
   - `Mobile`
   - `Devops`
   - `Other` — gõ tay

The user chooses both. Never auto-detect from files changed.

### 3c. Title from input

- **describe mode**: title do user cung cấp, hoặc agent draft từ description
- **changes mode**: draft title từ git diff (files + changes summary)
- **PR mode**: PR title
- **commit mode**: commit subject
- **Meaningless title** (e.g. "fix", "update", "wip") → ask user to clarify or provide title

### 3d. Subject format

**subject** = `[<module>] [<role>] <title>` — e.g. `[Auth] [Backend] Fix login timeout`

### 3e. Tracker — ask explicitly (the tracker governs the workflow)

In this Redmine, the tracker decides who may create the issue, which assignee is legal, and which status transitions exist. **Never silently pick a tracker, and never default Developer implementation work to `Feature`.**

| Tracker | Use for | Who can create | Assignee allowed | Who can move it to Done / Closed |
|---------|---------|----------------|------------------|----------------------------------|
| **Bug** | Defect / regression — the behaviour is wrong | Developer, Tester, reporter | Developer or the Tester who found it | Tester verifies; Developer hands off `In Progress → Testing` |
| **Task** | Concrete Developer deliverable — **default for Developer work** | Developer / Leader / Manager | Developer / Designer / Technical Leader / Manager (not a pure Tester) | Leader / Manager |
| **Feature** | Large product item or user story; split it into child Tasks | **Developer allowed (as proposal)** / Leader / Manager / BA | Developer / Designer / Technical Leader / Manager | **Only Leader / Manager** |
| **Enhancement** | UI/UX or product improvement proposal (not a defect) | Tester / Designer / Leader (Developer role cannot create) | Tester / Designer / Leader | Leader / Manager after review |
| **Testing Task** | QA work: test cases, quality review | Tester / QA Leader | Tester / QA Leader | Tester / QA Leader |
| **Support** | Operational support, accounts, permissions, data checks | Non-developer roles only (Developer cannot create) | Support / ops owner | Not self-closed by Developer |
| **Common** | Meetings, seminars, training, admin | Anyone (assign self) | Self, or Manager assigns | Manager / Leader |

> This table reflects the current CSE tracker governance. Live data wins: if `get_project_issue_context` or the allowed-status tool disagrees, follow the live value and tell the user.

**What is a hard block vs. only a warning**

- **Hard block (permission denied):** Developer cannot create `Enhancement` or `Support`. Do not attempt them — propose `Task` or ask a Leader/Manager.
- **Not a block — advisory warning only:** Developer **can** create `Feature`. The role permission `add_issues` is enabled on Feature and the New Issue screen only shows a warning box with a "Đổi sang Task ngay" button. The actual restriction is on transitions: Developer's Feature workflow allows only New / In Progress / Review / Testing — `Done` / `Closed` are absent, so a Developer-created Feature cannot be closed by its author.
- Do not tell the user "you cannot create a Feature". Say: "You can, but you will not be able to move it to Done/Closed — Task is usually the right choice."

Ask one structured question:

> **Tracker nào cho issue này?**
> 1. **Task** — recommended for Developer implementation work (normal coding / design / fix deliverable).
> 2. **Feature** — only when this is a large item/story that should contain child Tasks; only Leader/Manager can close it.
> 3. **Bug** — the change fixes a defect.
> 4. **Other** — Testing Task / Enhancement / Support / Common (ask which one).

Rules:
- Developer + ordinary coding work + chooses **Feature** → this is **allowed**; warn once: *"Feature is a large container; you can create it as a proposal, but only Leader/Manager can move it to Done/Closed. Create a Task instead?"* If they agree, use **Task**; if they insist, create the Feature and say plainly that a Leader/Manager must close it.
- Input is a defect fix but the user picks **Feature/Task** → warn and confirm **Bug**.
- Developer tries **Enhancement** or **Support** → real permission block: state that the role cannot create those trackers; propose Task or ask a Leader.
- If the tracker has required custom fields, fetch project context with that `tracker_id` and include them at confirmation.

### 3f. Deployment environment (Dev / Staging / Production)

Every issue that carries code changes (commit, PR, working tree) must say where it was deployed — testers read this to know where to retest.

1. Ask: **"Đã deploy lên môi trường nào?"**
   - Dev
   - Staging (STG)
   - Production (PROD)
   - Not deployed yet
2. Write the `## 8. Deployment` block (Step 6) with a checkbox per environment, the commit/build and the deploy date. Include a URL **only** if the user supplied one — never invent it.
3. A later deploy **updates** the block: tick the next environment, add the new commit/date, keep the history. Do not erase the previous environment.
4. If the change is not merged/deployed yet, leave all boxes unchecked and write `Not deployed yet`.

Handoff to testers:
- Retest only on a **checked** environment; an unchecked environment means "not ready to verify".
- A Production Bug must be re-verified on **Production** after the Production deploy — a Dev-only or STG-only check is not enough.
- If the fix exists only on Dev, say so explicitly so the tester does not expect it on STG/PROD.

### 3g. Other issue defaults (all confirmed per Rule 4)
- **description** = auto-drafted English template (Step 6) — never ask user to write it.
- **tracker**: confirmed in 3e — never inferred from change type.
- status **New**, priority **Normal**, estimated_hours **8**, done_ratio **0** — confirm actual IDs from live data.
- **custom fields**: if project has required custom fields → ask user at confirmation; otherwise skip.
- **category** (optional): only ask if project/cache has categories (non-empty list). Best-match from context → propose. No clear match → propose none.
- **target version** (optional): only ask if project/cache has open versions. List open versions, let user pick or skip.
- dates pre-proposed (Rule 6); assignee = mapped member (3a).

---

## Step 4 — Create the issue

1. **Check for duplicate**: search target project by subject keyword (without prefix) — one match → ask user whether to update instead; multiple → ask which; none → proceed.
2. **Confirm** full param plan per Rule 4: subject, drafted description, tracker/status/priority/assignee, optional fields (category, version, custom fields). Batch confirmations when possible.
3. **Create** with all fields: `project_id, subject, description, tracker_id, priority_id, status_id, assigned_to_id, start_date, due_date, estimated_hours, done_ratio` plus optional `category_id`, `fixed_version_id`. The description must contain sections 1–7, `## 8. Deployment` (always present; write `Not deployed yet` when nothing is deployed), and `## 9. PR`.
4. **Verify returned values** — mismatch → update with correct value + note.
5. **Read-only server** (`REDMINE_MCP_READ_ONLY`): blocked → present full draft for manual creation.
6. **Report**: issue ID, subject, project, tracker, status, assignee, priority, dates, estimate, category, target version.

---

## Step 5 — Update issue

### 5a. Find issue

1. Ask user: **"Issue ID hoặc Redmine link?"**
2. Read issue info: subject, description, status, assignee, tracker, priority, estimated_hours, done_ratio, category, fixed_version, custom_fields.

### 5b. Gather Redmine context

Same as Step 1 — use cache or fetch live for statuses, priorities, members.

### 5c. Task này đang làm gì?

> Reuse Step 2 — same 4 modes (describe/changes/PR/commit). Ask: "Task này đang làm gì? Cung cấp context để so sánh với issue hiện tại."

### 5d. Diff context vs current issue + propose changes

| Source | Proposed changes |
|--------|-----------------|
| PR merged | Status → `Testing` or `Review` per the live workflow — never `Done` for Developer work on `Feature` (`Done`/`Closed` belongs to the verifier or Leader/Manager); done_ratio → 100 |
| PR open | Status → In Progress |
| PR closed (not merged) | Status → Closed/Rejected (ask) |
| Deployed to an environment | Tick that environment in `## 8. Deployment` with commit/build/date/by |
| Commit | Append changelog entry to description |
| Changes | Update description with diff summary |
| Describe | Update fields theo user mô tả |

Show this diff table for transparency:

```markdown
| Field | Issue hiện tại | Context (code/PR/commit) | Khác? |
|-------|---------------|--------------------------|-------|
| Subject | [Module] [Role] ... | PR title / commit subject | ✅/❌ |
| Status | Open | PR merged → Testing/Review (not Done) | ❌ |
| Assignee | John Doe | Jane Smith (commit author) | ❌ |
| Files changed | — | file1.py, file2.py | ℹ️ |
| Deployment | Dev only | Dev + STG (section 8) | ℹ️ |
| Description | (9 sections incl. deployment) | (PR body / diff summary) | ℹ️ |
```

### 5e. Confirm

Present: issue ID + current info, proposed changes, diff summary — per Rule 4. Hỏi user muốn update field nào (subject, description, status/assignee/priority, time log, category/version).

### 5f. Execute update

1. Update issue with confirmed fields (`status_id`, `done_ratio`, `description`, `assigned_to_id`, etc.).
2. If time logging confirmed → get valid `activity_id` first, then create time entry.
3. **Changelog entry format** (append to description, don't replace):

```markdown
## Changelog
- **<date>** — PR #<n> merged by <author>: <commit subject>
  - Files changed: <file1>, <file2>, ...
  - <one-line summary>
```

4. **Read-only server**: blocked → present full change list for manual application.
5. **Invalid status transition** → fetch allowed statuses, suggest nearest valid one.
6. **Report**: issue ID, subject, updated fields, time logged (if any), changelog entry.

---

## Step 6 — Description template (English, fixed format)

Agent drafts the entire description from context; user only reviews/edits at confirmation. Fill all sections fully in English — sections 1–7, `## 8. Deployment` (always present; `Not deployed yet` when no deploy has happened), then `## 9. PR`:

```markdown
## 1. Context
- Describe the problem/business context this change solves.

## 2. User story
- **As a** [role — e.g. system admin / ingest pipeline]
- **I want** [capability — e.g. upload PDF/DOCX and get Markdown via API]
- **So that** [business value — e.g. documents can be chunked, embedded, and loaded into the knowledge base]

## 3. Scope
- In scope:
  - [item 1]
  - [item 2]
- Out of scope:
  - [item 1]
  - [item 2]

## 4. Proposed solution
- Describe the high-level implementation approach.

## 5. Related data and integrations
- API/Service: [e.g. parsing service, endpoint]
- Schema/Fields: [relevant request/response fields]
- Constraints: [e.g. supported formats, limitations]

## 6. Acceptance criteria
- [ ] AC1: [verifiable outcome]
- [ ] AC2: [verifiable outcome]
- [ ] AC3: [verifiable outcome]

## 7. Success measurement
- KPI/metrics: [e.g. 100% test pass rate]

## 8. Deployment
- [ ] **Dev** — Commit/build: [sha or build] · Deployed: [YYYY-MM-DD HH:mm] · By: [name] · URL (optional): [only if the user provided one]
- [ ] **Staging (STG)** — Commit/build: [sha or build] · Deployed: [YYYY-MM-DD HH:mm] · By: [name] · URL (optional): [only if the user provided one]
- [ ] **Production (PROD)** — Commit/build: [sha or build] · Deployed: [YYYY-MM-DD HH:mm] · By: [name] · URL (optional): [only if the user provided one]
- **Verify on:** [Dev / Staging / Production]
- **Notes:** [migrations / env vars / feature flags / rollback]

## 9. PR
PR: [GitHub PR URL]
```

> Headers verbatim (1-9). User story uses bolded **As a / I want / So that**. Append PR link as section 9; no PR yet → `Commit: <sha>` or `Commit: working-tree changes`. Reference actual code/files in section 1 / 4. Section 8 keeps its three environment checkboxes even when nothing is deployed yet (`Not deployed yet`); URLs appear only when the user gave one.
