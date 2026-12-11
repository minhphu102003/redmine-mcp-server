"""Tests for the MCP server surface (tools only, no prompts)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from redmine_mcp_server.redmine_handler import mcp  # noqa: E402


@pytest.mark.asyncio
async def test_server_exposes_no_prompts():
    """The server must not register any MCP prompts (tool descriptions are enough)."""
    prompts = await mcp.list_prompts()
    assert prompts == []


@pytest.mark.asyncio
async def test_server_still_exposes_all_tools():
    """Default tool groups stay registered (reporting/workflow tools removed)."""
    tools = await mcp.list_tools()
    names = {t.name for t in tools}
    # 22 tools from the default groups: issues, projects, time, search.
    assert len(tools) == 22
    assert "create_redmine_project" in names
    assert "add_redmine_project_members" in names


@pytest.mark.asyncio
async def test_heavy_groups_are_opt_in():
    """Wiki, personnel, sheets and memory tools stay hidden until requested."""
    tools = await mcp.list_tools()
    names = {t.name for t in tools}
    assert "read_google_sheet" not in names
    assert "list_personnel" not in names
    assert "get_user_memory" not in names
    assert "get_redmine_wiki_page" not in names


@pytest.mark.asyncio
async def test_every_tool_has_description():
    """Every registered tool must carry a non-empty description for agents."""
    tools = await mcp.list_tools()
    missing = [t.name for t in tools if not (t.description or "").strip()]
    assert not missing, f"Tools missing descriptions: {missing}"
