# AGENTS.md - Guide for AI Coding Assistants

This document gives AI agents (opencode, Cursor, ChatGPT, …) the context needed
to work safely on the `redmine-mcp-server` repository.

## Project overview

`redmine-mcp-server` is a production-ready Model Context Protocol server that
bridges Redmine with AI agents. Python **3.11+**, FastMCP **4.2**, FastAPI/Starlette.

- Transport: one **stateless Streamable HTTP** endpoint on `/mcp` (protocol
  2026-07-28). No SSE, no stdio, no session id. Each request is self-contained.
- Packaging: the `redmine-mcp-server` console script → `redmine_mcp_server.main:main`.
  Image: `tobitobi123/redmine-mcp` (server + `skills/` baked in at `/app/skills`).
- Read-only safety: `REDMINE_MCP_READ_ONLY` guards every write tool.

## Core rules

### 1. Read the private skills first

Before any work, read everything in `.agents/private/skills/`. These hold
project-specific rules (mandatory Context7 lookups, the VPS security playbook)
that are not documented anywhere else.

### 2. Git workflow

1. **Analyze**: `git status`, `git diff`.
2. **Branch**: `feat/`, `fix/`, `chore/`, `refactor/`.
3. **Format**: `uv run --extra dev black src tests`
4. **Lint**: `uv run --extra dev flake8 src`
5. **Test**: `.venv/Scripts/python -m pytest` (Windows) or `uv run pytest`.
6. **Commit**: Conventional Commits.

`black`/`flake8` live in the `dev` extra; when the venv was synced without it use
`uv run --extra dev <tool>`.

### 3. MCP tool development

- Public tools: `@mcp.tool()` + `@log_tool_call` in
  `src/redmine_mcp_server/redmine_handler.py`.
- Implementation: `src/redmine_mcp_server/handler_impl/tools/<domain>.py`, always
  dependency-injected (`get_client`, `handle_error`, `wrap_content`, …) so it can
  be unit-tested without a server.
- Serialization: `src/redmine_mcp_server/serializers/`.
- **Every new tool must be added to a group in `tool_groups.py`**, otherwise it
  is invisible to clients: `tools/list` is filtered to the default groups
  (`issues`, `projects`, `time`, `search` = 22 tools) and only expands when a
  client sends `X-MCP-Tools`. Keep the counts in `docs/mcp-tools.md` and the
  README in sync (they are asserted by `tests/test_tool_surface.py`).
- Wrap all user-controlled content with `wrap_insecure_content()`.
- Support both auth modes through `_get_redmine_client()`; never read
  `REDMINE_URL`/`REDMINE_API_KEY` directly inside a tool.
- Respect `_is_read_only_mode()` and `_READ_ONLY_ERROR` for write operations.

### 4. Skills

`skills/<name>/SKILL.md` is the source of truth; the server serves these over MCP
(SEP-2640) via `skills_setup.py`. Frontmatter must be valid YAML — a description
containing `: ` must be quoted or use a `>-` block scalar, otherwise the folder is
skipped with a warning. Check with:

```bash
python scripts/verify_skills.py --url http://127.0.0.1:8000/mcp/
```

## Repository structure

```
src/redmine_mcp_server/     server code (main, handler, middlewares, tool_groups, skills_setup)
src/redmine_mcp_server/handler_impl/tools/   tool implementations by domain
src/redmine_mcp_server/serializers/          response shaping
skills/                     agent skills served over MCP and by the installers
scripts/                    installers, verify_skills.py, release.py
docs/                       guides (mcp-tools, tool-reference, mcp-skills, docker-deployment, integrations, troubleshooting)
tests/                      unit + integration tests (aim 80%+ coverage)
```

## Authentication modes

| Mode | Credential source |
|---|---|
| `legacy` (default) | one API key / user+password in `.env` |
| `oauth` | per-user OAuth2 tokens (Redmine 6.1+), `RedmineOAuthMiddleware` |
| `dynamic` | per-request `X-Redmine-URL` + `X-Redmine-API-Key` headers (multi-tenant) |

Legacy auth on a public bind is refused unless
`REDMINE_ALLOW_INSECURE_LEGACY_PUBLIC=true`.

## Security considerations

- **Read-only mode**: `REDMINE_MCP_READ_ONLY` — respect the guard in every write path.
- **Public URLs**: use `get_public_url()` (header → `REDMINE_PUBLIC_URL` → client URL)
  for any link returned to a user; the API host may be internal.
- **Workflow guards**: status transitions must be validated against Redmine's
  `allowed_statuses`; never assume a transition is legal.
- **SSL/TLS**: custom CAs and mTLS come from environment variables.

---

*User-facing documentation lives in [README.md](README.md); deployment in
[docs/docker-deployment.md](docs/docker-deployment.md).*
