"""Per-connection tool group filtering via the ``X-MCP-Tools`` header.

Clients may enable extra tool groups on a connection (tools/list and
tools/call) by sending a comma-separated list of groups to add on top of
the defaults::

    X-MCP-Tools: wiki,personnel,sheets,memory

Groups (default ON: issues, projects, time, search;
default OFF: wiki, personnel, sheets, memory):

- issues     - issue CRUD, relations, status helpers
- projects   - project/role/member listing and creation
- time       - time entry tools
- search     - global Redmine search
- wiki       - wiki page tools (additionally gated by _WIKI_TOOLS_ENABLED)
- personnel  - personnel listing and work summary
- sheets     - Google Sheets tools
- memory     - server-side user memory tools

Behavior:
- No header (or empty) -> default groups only (22 tools), keeping heavy,
  rarely-used tools out of the initial tools/list payload.
- Header present -> listed groups are ADDED to the defaults, e.g.
  ``X-MCP-Tools: wiki,personnel,sheets,memory`` exposes all 42 tools.
  Unknown group names are ignored with a warning (defaults still apply).
- No HTTP request context (stdio transport) -> default groups.
"""

from __future__ import annotations

import logging
from typing import Any, Sequence

from fastmcp.exceptions import ToolError
from fastmcp.server.dependencies import get_http_headers
from fastmcp.server.middleware import Middleware

logger = logging.getLogger(__name__)

HEADER_NAME = "x-mcp-tools"

TOOL_GROUPS: dict[str, list[str]] = {
    "issues": [
        "get_redmine_issue",
        "list_redmine_issues",
        "search_redmine_issues",
        "create_redmine_issue",
        "create_redmine_issue_with_subtasks",
        "update_redmine_issue",
        "create_redmine_issue_relation",
        "delete_redmine_issue_relation",
        "list_redmine_issue_statuses",
        "get_redmine_issue_allowed_statuses",
    ],
    "projects": [
        "list_redmine_projects",
        "create_redmine_project",
        "list_redmine_roles",
        "add_redmine_project_members",
        "get_project_issue_context",
    ],
    "time": [
        "manage_time_entries",
        "list_time_entries",
        "create_time_entry",
        "update_time_entry",
        "delete_time_entry",
        "list_time_entry_activities",
    ],
    "search": [
        "search_entire_redmine",
    ],
    "wiki": [
        "get_redmine_wiki_page",
        "create_redmine_wiki_page",
        "update_redmine_wiki_page",
        "delete_redmine_wiki_page",
    ],
    "personnel": [
        "list_personnel",
        "get_person_work_summary",
    ],
    "sheets": [
        "read_google_sheet",
        "write_google_sheet",
        "append_google_sheet",
        "get_sheet_metadata",
        "create_test_cases_on_sheet",
        "create_redmine_issues_from_bugs",
        "sync_redmine_status_to_sheet",
        "reopen_bug",
        "set_sheet_data_validation",
        "create_test_sheet_structure",
    ],
    "memory": [
        "get_user_memory",
        "set_user_memory",
        "delete_user_memory",
        "list_user_memory",
    ],
}

DEFAULT_GROUPS: frozenset[str] = frozenset(
    {"issues", "projects", "time", "search"}
)


def parse_groups(raw: str | None) -> set[str]:
    """Parse an ``X-MCP-Tools`` header value into enabled group names.

    Additive semantics: the default groups are always enabled and the
    header lists groups to *add*. Unknown names are dropped with a
    warning.
    """
    groups: set[str] = set(DEFAULT_GROUPS)
    if raw is None or not raw.strip():
        return groups
    for token in raw.split(","):
        name = token.strip().lower()
        if not name:
            continue
        if name in TOOL_GROUPS:
            groups.add(name)
        else:
            logger.warning(
                "X-MCP-Tools: unknown group %r ignored (valid: %s)",
                name,
                ", ".join(sorted(TOOL_GROUPS)),
            )
    return groups


def enabled_tool_names(raw: str | None) -> set[str]:
    """Return the set of tool names allowed for the given header value."""
    names: set[str] = set()
    for group in parse_groups(raw):
        names.update(TOOL_GROUPS[group])
    return names


class ToolGroupMiddleware(Middleware):
    """Filter tools/list and guard tools/call per connection group allowlist."""

    def _allowed(self) -> tuple[set[str], set[str]]:
        raw = get_http_headers().get(HEADER_NAME)
        groups = parse_groups(raw)
        names: set[str] = set()
        for group in groups:
            names.update(TOOL_GROUPS[group])
        return names, groups

    async def on_list_tools(
        self,
        context: Any,
        call_next: Any,
    ) -> Sequence[Any]:
        tools = await call_next(context)
        allowed, groups = self._allowed()
        filtered = [t for t in tools if t.name in allowed]
        if len(filtered) != len(tools):
            logger.info(
                "tools/list filtered to %d/%d tools (groups: %s)",
                len(filtered),
                len(tools),
                ", ".join(sorted(groups)) or "none",
            )
        return filtered

    async def on_call_tool(self, context: Any, call_next: Any) -> Any:
        allowed, groups = self._allowed()
        name = getattr(context.message, "name", "") or ""
        if name not in allowed:
            raise ToolError(
                f"Tool {name!r} is disabled for this connection. "
                f"Enabled groups: [{', '.join(sorted(groups)) or 'none'}]. "
                f"Send the X-MCP-Tools header to add more groups."
            )
        return await call_next(context)
