"""Serve bundled Agent Skills over the MCP Skills extension (SEP-2640)."""

from __future__ import annotations

import logging
import os
from pathlib import Path

from fastmcp.skills import Skill
from fastmcp.skills.provider import SkillsDirectoryProvider, _scan_skill_roots

logger = logging.getLogger(__name__)

_SKILLS_DIR_ENV = "REDMINE_SKILLS_DIR"
_SKILLS_RELOAD_ENV = "REDMINE_SKILLS_RELOAD"
_TRUTHY = {"1", "true", "yes", "on"}


class TolerantSkillsDirectoryProvider(SkillsDirectoryProvider):
    """Serve valid skill folders and warn about invalid ones instead of failing."""

    def _scan(self) -> dict[str, Skill]:
        skills, invalid = _scan_skill_roots(self._roots)
        for line in invalid:
            logger.warning("Skipping invalid skill folder: %s", line)
        return skills


def _candidate_skills_dirs() -> list[Path]:
    here = Path(__file__).resolve()
    return [
        Path("/app/skills"),
        here.parents[2] / ".agents" / "skills",
        here.parents[2] / "skills",
        Path.cwd() / ".agents" / "skills",
    ]


def resolve_skills_dir() -> Path | None:
    configured = os.getenv(_SKILLS_DIR_ENV, "").strip()
    if configured:
        path = Path(configured).expanduser()
        if path.is_dir():
            return path
        logger.warning(
            "%s=%s is not a directory; skills will not be served", _SKILLS_DIR_ENV, path
        )
        return None
    for candidate in _candidate_skills_dirs():
        if candidate.is_dir():
            return candidate
    return None


def register_skills(mcp) -> None:
    skills_dir = resolve_skills_dir()
    if skills_dir is None:
        logger.info("No skills directory found; Skills extension not registered")
        return
    reload = os.getenv(_SKILLS_RELOAD_ENV, "false").strip().lower() in _TRUTHY
    try:
        mcp.add_provider(TolerantSkillsDirectoryProvider(skills_dir, reload=reload))
    except Exception:
        logger.exception("Failed to register skills from %s", skills_dir)
        return
    logger.info("Serving skills from %s (reload=%s)", skills_dir, reload)
