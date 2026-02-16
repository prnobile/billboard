"""
Tests for the drop-table subcommand.

Validates:
- Argument parsing (table_name, --json)
- Success output formatting (plain text and JSON)
- Error handling (table not found, server errors)
- Server communication

Why these tests matter:
- drop-table is destructive and must provide clear feedback
- Error handling must distinguish "table not found" from server failures
- JSON output enables automation and scripting
"""

import json
import sys
from unittest.mock import patch, MagicMock
import pytest

from billboard.cli import create_parser, main, handle_drop_table
from billboard.constants import EXIT_SUCCESS, EXIT_ERROR, EXIT_INTERNAL_ERROR


# =============================================================================
# Test Fixtures
# =============================================================================

@pytest.fixture
def mock_server_delete_success():
    """Mock successful server delete response."""
    def _create(table_name="test_table"):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "success": True,
            "table_name": table_name
        }
        return mock_response
    return _create


@pytest.fixture
def cli_runner():
    """Run CLI with given arguments."""
    import io
    from contextlib import redirect_stdout, redirect_stderr

    def _run(args):
        old_argv = sys.argv
        stdout_capture = io.StringIO()
        stderr_capture = io.StringIO()

        try:
            sys.argv = ["billboard"] + args
            with redirect_stdout(stdout_capture), redirect_stderr(stderr_capture):
                try:
                    exit_code = main()
                except SystemExit as e:
                    exit_code = e.code if isinstance(e.code, int) else 1
            return exit_code, stdout_capture.getvalue(), stderr_capture.getvalue()
        finally:
            sys.argv = old_argv

    return _run


# =============================================================================
# TestArgumentParsing
# =============================================================================

class TestArgumentParsing:
    """Verify drop-table argument parsing."""

    def test_drop_table_subcommand_recognized(self):
        """drop-table is recognized as a valid subcommand."""
        parser = create_parser()
        args = parser.parse_args(["drop-table", "my_table"])
        assert args.command == "drop-table"

    def test_table_name_positional(self):
        """Table name is captured as positional argument."""
        parser = create_parser()
        args = parser.parse_args(["drop-table", "sales_data"])
        assert args.table_name == "sales_data"

    def test_table_name_required(self):
        """Missing table name raises error."""
        parser = create_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["drop-table"])

    def test_json_flag_default_false(self):
        """--json defaults to False."""
        parser = create_parser()
        args = parser.parse_args(["drop-table", "t"])
        assert args.json_output is False

    def test_json_flag_set(self):
        """--json sets json_output to True."""
        parser = create_parser()
        args = parser.parse_args(["drop-table", "t", "--json"])
        assert args.json_output is True


# =============================================================================
# TestSuccessOutput
# =============================================================================

class TestSuccessOutput:
    """Verify success output formatting."""

    @patch("billboard.cli.requests.delete")
    def test_plain_text_success(self, mock_delete, cli_runner, mock_server_delete_success):
        """Successful drop shows confirmation message."""
        mock_delete.return_value = mock_server_delete_success("sales_data")
        exit_code, stdout, _ = cli_runner(["drop-table", "sales_data"])
        assert exit_code == EXIT_SUCCESS
        assert "Dropped table 'sales_data'" in stdout

    @patch("billboard.cli.requests.delete")
    def test_json_success_output(self, mock_delete, cli_runner, mock_server_delete_success):
        """--json produces valid JSON with success and table_name."""
        mock_delete.return_value = mock_server_delete_success("my_table")
        exit_code, stdout, _ = cli_runner(["drop-table", "my_table", "--json"])
        assert exit_code == EXIT_SUCCESS
        data = json.loads(stdout)
        assert data["success"] is True
        assert data["table_name"] == "my_table"


# =============================================================================
# TestErrorHandling
# =============================================================================

class TestErrorHandling:
    """Verify error handling for drop-table."""

    @patch("billboard.cli.requests.delete")
    def test_table_not_found(self, mock_delete, cli_runner):
        """404 response returns table not found error."""
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_response.json.return_value = {"error": "Table not found"}
        mock_delete.return_value = mock_response
        exit_code, _, stderr = cli_runner(["drop-table", "nonexistent"])
        assert exit_code == EXIT_ERROR
        assert "not found" in stderr.lower()

    @patch("billboard.cli.requests.delete")
    def test_server_not_running(self, mock_delete, cli_runner):
        """Connection error reports server not running."""
        import requests as req
        mock_delete.side_effect = req.ConnectionError("refused")
        exit_code, _, stderr = cli_runner(["drop-table", "my_table"])
        assert exit_code == EXIT_ERROR

    @patch("billboard.cli.requests.delete")
    def test_server_error(self, mock_delete, cli_runner):
        """500 response returns drop failure."""
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.json.return_value = {"error": "Database locked"}
        mock_delete.return_value = mock_response
        exit_code, _, stderr = cli_runner(["drop-table", "my_table"])
        assert exit_code == EXIT_INTERNAL_ERROR

    @patch("billboard.cli.requests.delete")
    def test_error_message_suggests_list_tables(self, mock_delete, cli_runner):
        """Table not found error suggests running list-tables."""
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_response.json.return_value = {"error": "not found"}
        mock_delete.return_value = mock_response
        exit_code, _, stderr = cli_runner(["drop-table", "nonexistent"])
        assert "list-tables" in stderr


# =============================================================================
# TestServerRouting
# =============================================================================

class TestServerRouting:
    """Verify server communication for drop-table."""

    @patch("billboard.cli.requests.delete")
    def test_calls_delete_endpoint(self, mock_delete, cli_runner, mock_server_delete_success):
        """drop-table DELETEs to /tables/<name>."""
        mock_delete.return_value = mock_server_delete_success("sales_data")
        cli_runner(["drop-table", "sales_data"])
        mock_delete.assert_called_once()
        call_url = mock_delete.call_args[0][0]
        assert "/tables/sales_data" in call_url

    @patch("billboard.cli.requests.delete")
    def test_timeout_handled(self, mock_delete, cli_runner):
        """Request timeout is handled gracefully."""
        import requests as req
        mock_delete.side_effect = req.Timeout("timed out")
        exit_code, _, stderr = cli_runner(["drop-table", "my_table"])
        assert exit_code == EXIT_ERROR
