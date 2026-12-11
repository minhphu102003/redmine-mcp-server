"""Verify that the Redmine MCP server serves Agent Skills over SEP-2640."""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import sys
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from fastmcp.skills import SkillsClientExtension

DEFAULT_SKILLS_DIR = Path(__file__).resolve().parents[1] / "skills"


def _local_skill_names(skills_dir: Path) -> tuple[str, ...]:
    """Skill folder names bundled in this checkout (folder/SKILL.md)."""
    if not skills_dir.is_dir():
        return ()
    return tuple(sorted(p.parent.name for p in skills_dir.glob("*/SKILL.md")))


def _linked_targets(skill_md: str) -> set[str]:
    targets = set()
    for target in re.findall(r"\]\(([^)]+)\)", skill_md):
        if target.startswith(("http://", "https://", "#")):
            continue
        targets.add(target.split("#")[0].removeprefix("./"))
    return targets


async def run(args: argparse.Namespace) -> int:
    transport = StreamableHttpTransport(
        args.url,
        headers={
            "X-Redmine-URL": args.redmine_url,
            "X-Redmine-API-Key": args.api_key,
        },
    )
    failures: list[str] = []

    async with Client(transport, extensions=[SkillsClientExtension()]) as client:
        skills = await client.list_skills()
        by_name = {skill.frontmatter.name: skill for skill in skills}
        expected_skills = _local_skill_names(args.skills_dir)
        print(f"skills: {len(skills)} -> {sorted(by_name)}")
        if expected_skills:
            print(f"expected: {len(expected_skills)} from {args.skills_dir}")

        for name in expected_skills:
            if name not in by_name:
                failures.append(f"missing skill {name!r}")

        for name, entry in sorted(by_name.items()):
            try:
                await client.get_skill(entry.uri)
                skill = await client.read_skill(entry.uri)
            except Exception as exc:
                failures.append(f"{name}: {exc}")
                continue

            files = sorted(skill.files)
            linked = _linked_targets(skill.files["SKILL.md"].decode("utf-8", "replace"))
            unlinked = [
                path for path in files if path != "SKILL.md" and path not in linked
            ]
            print(f"  {name}: files={files} resources={len(entry.resources)} verify=OK")
            if unlinked:
                print(f"    warn: not linked from SKILL.md: {unlinked}")

        try:
            await client.get_skill("skill://does-not-exist/SKILL.md")
            failures.append("unknown skill URI was not rejected")
        except Exception as exc:
            print(f"  unknown URI rejected: {type(exc).__name__}")

        tools = await client.list_tools()
        print(f"tools: {len(tools)}")
        if args.expected_tools and len(tools) != args.expected_tools:
            failures.append(f"tools={len(tools)}, expected {args.expected_tools}")

    if failures:
        print("FAIL")
        for failure in failures:
            print(f" - {failure}")
        return 1
    print("PASS")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--url",
        default=os.getenv("REDMINE_MCP_URL", "http://127.0.0.1:18000/mcp"),
        help="MCP endpoint URL",
    )
    parser.add_argument(
        "--redmine-url",
        default=os.getenv("REDMINE_URL", "http://redmine:3000"),
        help="X-Redmine-URL header",
    )
    parser.add_argument(
        "--api-key",
        default=os.getenv("REDMINE_API_KEY", "dummy"),
        help="X-Redmine-API-Key header",
    )
    parser.add_argument(
        "--expected-tools",
        type=int,
        default=int(os.getenv("EXPECTED_TOOLS", "22")),
        help="Expected tool count (0 to skip)",
    )
    parser.add_argument(
        "--skills-dir",
        type=Path,
        default=DEFAULT_SKILLS_DIR,
        help="Local skills directory used to derive the expected skill names",
    )
    args = parser.parse_args()
    sys.exit(asyncio.run(run(args)))


if __name__ == "__main__":
    main()
