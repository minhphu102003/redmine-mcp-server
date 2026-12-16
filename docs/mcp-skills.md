# Skills over MCP (SEP-2640)

The server can hand its **Agent Skills** to the agent directly over MCP, so you
do not have to copy `SKILL.md` files into `~/.agents/skills` or upload ZIPs to
Claude Desktop. The feature implements the MCP *Skills extension* (SEP-2640):
the server advertises the skill folders it ships and the client lists/reads them
through the same connection it already uses for tools.

- Implementation: `src/redmine_mcp_server/skills_setup.py`
- Payload: the `skills/` folder of this repo (baked into the Docker image at `/app/skills`)
- Verification script: `scripts/verify_skills.py`

> **Client support is experimental.** Clients must opt in to the extension, and
> OpenCode's opt-in flag (`"experimental": { "mcp_skills": true }`) is not part of
> its released contract — it can change or disappear between versions. Treat
> local installation (`scripts/install-skills-*.ps1`) as the supported path and
> this page as the experimental alternative.

## How the server serves skills

1. On startup `register_skills(mcp)` looks for a skills directory in this order:
   - `REDMINE_SKILLS_DIR` when set (must be an existing directory, otherwise skills are disabled with a warning),
   - `/app/skills` (Docker image),
   - `<repo>/.agents/skills`,
   - `<repo>/skills`,
   - `$PWD/.agents/skills`.
2. Every immediate sub-folder containing a `SKILL.md` becomes a skill. A folder
   with broken YAML frontmatter is skipped with a warning instead of failing the
   whole listing, so one bad skill never takes the server down.
3. Each file of a skill is exposed as an MCP resource:
   `skill://<skill-name>/<file>` — for example
   `skill://redmine-issue-workflow/SKILL.md` or
   `skill://boss-project-oversight/widget-template.html`.

Optional environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `REDMINE_SKILLS_DIR` | auto-detect | Serve this directory instead of the bundled `skills/` |
| `REDMINE_SKILLS_RELOAD` | `false` | Re-scan the directory on every `skills/list` (dev only) |

Skills are read-only text; nothing in them is executed by the server.

## Client support

| Client | Result |
|---|---|
| **opencode v2.4+** | Full support behind a flag — see below. Skills appear namespaced per server (`redmine:redmine-issue-workflow`) so they never collide with skills installed locally. |
| **FastMCP-based clients** (any client that registers `SkillsClientExtension`) | Full support: `list_skills()`, `get_skill()`, `read_skill()`. `scripts/verify_skills.py` is such a client. |
| **Claude Desktop, Codex, Cline, VS Code, Grok** | Tools work normally. Skills show up only as plain resources (`resources/list`) unless the client implements SEP-2640; install the skills locally as described in the [README](../README.md#3-install-the-skills-for-your-lane-one-command). |

### Enabling it in opencode

Add the experimental flag to `~/.config/opencode/opencode.json` and restart
opencode (or reload the location):

```json
{
  "experimental": { "mcp_skills": true }
}
```

You can check what the client sees:

```bash
opencode api GET /api/skill     # ids look like "redmine:redmine-issue-workflow"
```

Without the flag opencode connects and lists tools but ignores the skills
extension — there is no error, the skills are simply absent.

## Verify a deployment

Run the checker against a running server. It lists the skills, reads every file,
rejects an unknown skill URI and compares the tool count:

```bash
python scripts/verify_skills.py \
  --url http://127.0.0.1:8000/mcp/ \
  --redmine-url https://redmine.yourcompany.com \
  --api-key "$REDMINE_API_KEY"
```

Expected output:

```
skills: 11 -> ['boss-project-oversight', 'bug-reporting', ...]
expected: 11 from <repo>/skills
  redmine-issue-workflow: files=['README.md', 'SKILL.md'] resources=2 verify=OK
  ...
  unknown URI rejected: MCPError
tools: 22
PASS
```

`tools: 22` is the default tool groups. Add `--header X-MCP-Tools=wiki,personnel,sheets,memory`
(or the equivalent client header) and `--expected-tools 42` to verify the full
surface; see [MCP Tools](./mcp-tools.md#tool-groups-per-connection-filtering).

## Why two delivery paths exist

Serving skills over MCP keeps a deployment self-updating: when the image is
rebuilt with a new `SKILL.md`, every connected agent gets the new version on the
next restart. Installing skills locally stays useful for clients that do not
speak SEP-2640, and for people who want to tweak a skill per project.
