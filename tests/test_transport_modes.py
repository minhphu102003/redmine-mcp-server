"""
Tests for transport modes in main.py.
"""

import pytest
from unittest.mock import patch, MagicMock


@pytest.mark.unit
class TestTransportModes:
    """Tests for the stateless Streamable HTTP transport."""

    @patch("redmine_mcp_server.main.uvicorn")
    @patch("redmine_mcp_server.main.argparse.ArgumentParser.parse_known_args")
    def test_main_http_mode(self, mock_parse_args, mock_uvicorn):
        """Test that --transport http runs uvicorn in the main thread."""
        from redmine_mcp_server.main import main, app

        # Mock CLI arguments
        mock_args = MagicMock()
        mock_args.transport = "http"
        mock_args.host = "127.0.0.1"
        mock_args.port = 8000
        mock_parse_args.return_value = (mock_args, [])

        with patch("redmine_mcp_server.main.logger"):
            main()

        # Verify uvicorn.run was called once in the main flow
        mock_uvicorn.run.assert_called_once_with(
            app, host="127.0.0.1", port=8000, log_config=None
        )

    def test_transport_is_http_only(self):
        """--transport stdio is no longer accepted (stateless-only server)."""
        from redmine_mcp_server.main import main

        with (
            patch("sys.argv", ["redmine-mcp-server", "--transport", "stdio"]),
            pytest.raises(SystemExit),
        ):
            main()

    def test_app_mounts_health_and_stateless_mcp_only(self):
        """The app serves /health and /mcp but no legacy /sse endpoint."""
        from redmine_mcp_server.main import app

        paths = set()
        for route in app.routes:
            path = getattr(route, "path", None)
            if path:
                paths.add(path)

        assert "/health" in paths
        assert "/mcp" in paths
        assert not any(path.startswith("/sse") for path in paths)
