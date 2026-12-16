"""Verify the inline upload command documented in bug-from-screenshot/SKILL.md.

The command in the skill is the primary upload path for every client (local or
served over MCP), so it must actually work. This test extracts the fenced
PowerShell block from SKILL.md, substitutes the two documented placeholders, runs
it against a mock Redmine, and checks the token output.

Run: .venv/Scripts/python -m pytest tests/test_bug_from_screenshot_upload.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

SKILL_MD = (
    Path(__file__).resolve().parents[1] / "skills" / "bug-from-screenshot" / "SKILL.md"
)


def _inline_command() -> str:
    """Extract the primary upload command from the skill's Step 4a block."""
    text = SKILL_MD.read_text(encoding="utf-8")
    section = text.split("### 4a.", 1)
    assert len(section) == 2, "Step 4a section is missing from SKILL.md"
    block = re.search(r"```powershell\n(.*?)```", section[1], re.DOTALL)
    assert block is not None, "no PowerShell block found in Step 4a"
    return block.group(1)


class _MockRedmine(BaseHTTPRequestHandler):
    captured: dict = {}

    def do_POST(self) -> None:  # noqa: N802 - stdlib naming
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length)
        type(self).captured.update(
            path=self.path,
            query=parse_qs(urlparse(self.path).query),
            headers=dict(self.headers.items()),
            body=body,
        )
        payload = json.dumps({"upload": {"token": "4242.deadbeef"}}).encode()
        self.send_response(201)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args: object) -> None:  # silence test output
        return


@pytest.fixture()
def mock_redmine() -> tuple[str, type[_MockRedmine]]:
    server = HTTPServer(("127.0.0.1", 0), _MockRedmine)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", _MockRedmine
    finally:
        server.shutdown()


def _run(command: str, env: dict, cwd: Path) -> subprocess.CompletedProcess:
    script = cwd / "inline_upload.ps1"
    script.write_text(command, encoding="utf-8")
    return subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )


@pytest.mark.skipif(
    sys.platform != "win32", reason="inline command targets Windows PowerShell"
)
def test_inline_command_uploads_and_returns_token(mock_redmine, tmp_path):
    url, handler = mock_redmine
    image = tmp_path / "shot.png"
    payload = b"\x89PNG\r\n\x1a\n" + b"DATA" * 50
    image.write_bytes(payload)

    command = _inline_command()
    command = command.replace("<path to the image from Step 1>", str(image))
    command = command.replace("<upload slug from Step 1>", "bug-login.png")

    env = {
        k: v
        for k, v in __import__("os").environ.items()
        if k not in ("REDMINE_URL", "REDMINE_API_KEY")
    }
    env["REDMINE_URL"] = url
    env["REDMINE_API_KEY"] = "inline-test-key"

    result = _run(command, env, tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr

    out = json.loads(result.stdout.strip().splitlines()[-1])
    assert out["token"] == "4242.deadbeef"
    assert out["filename"] == "bug-login.png"

    assert handler.captured["query"]["filename"] == ["bug-login.png"]
    assert "application/octet-stream" in handler.captured["headers"].get(
        "Content-Type", ""
    )
    assert handler.captured["body"] == payload
    assert "inline-test-key" not in result.stdout + result.stderr


@pytest.mark.skipif(
    sys.platform != "win32", reason="inline command targets Windows PowerShell"
)
def test_inline_command_reads_mcp_config_headers(mock_redmine, tmp_path):
    """Credential fallback: literal headers in the local OpenCode MCP config."""
    url, handler = mock_redmine
    image = tmp_path / "shot.png"
    image.write_bytes(b"\x89PNG\r\n\x1a\nDATA")

    home = tmp_path / "home"
    (home / ".config" / "opencode").mkdir(parents=True)
    (home / ".config" / "opencode" / "opencode.json").write_text(
        json.dumps(
            {
                "mcp": {
                    "servers": {
                        "redmine": {
                            "type": "remote",
                            "url": "http://unused",
                            "headers": {
                                "X-Redmine-URL": url,
                                "X-Redmine-API-Key": "config-key",
                            },
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    command = _inline_command()
    command = command.replace("<path to the image from Step 1>", str(image))
    command = command.replace("<upload slug from Step 1>", "cfg.png")

    env = {
        k: v
        for k, v in __import__("os").environ.items()
        if k not in ("REDMINE_URL", "REDMINE_API_KEY")
    }
    env["USERPROFILE"] = str(home)
    env["HOME"] = str(home)

    result = _run(command, env, tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (
        json.loads(result.stdout.strip().splitlines()[-1])["token"] == "4242.deadbeef"
    )
    assert "config-key" not in result.stdout + result.stderr


@pytest.mark.skipif(
    sys.platform != "win32", reason="inline command targets Windows PowerShell"
)
def test_inline_command_reports_missing_credentials(tmp_path):
    image = tmp_path / "shot.png"
    image.write_bytes(b"DATA")
    home = tmp_path / "home"
    (home / ".config" / "opencode").mkdir(parents=True)
    (home / ".config" / "opencode" / "opencode.json").write_text("{}", encoding="utf-8")

    command = _inline_command()
    command = command.replace("<path to the image from Step 1>", str(image))
    command = command.replace("<upload slug from Step 1>", "x.png")

    env = {
        k: v
        for k, v in __import__("os").environ.items()
        if k not in ("REDMINE_URL", "REDMINE_API_KEY")
    }
    env["USERPROFILE"] = str(home)
    env["HOME"] = str(home)

    result = _run(command, env, tmp_path)
    assert result.returncode == 3
    assert (
        json.loads(result.stdout.strip().splitlines()[-1])["error"]
        == "credentials missing"
    )
