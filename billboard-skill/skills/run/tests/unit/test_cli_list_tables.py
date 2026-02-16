"""
Tests for the list-tables subcommand.

Validates:
- Argument parsing (--columns, --json flags)
- Plain text output formatting
- JSON output formatting
- Server communication and error handling
- Empty table list behavior

Why these tests matter:
- list-tables is the primary discovery mechanism for users to find
  what data is available in the database
- Output formatting must be consistent for both human and machine parsing
"""

import json
import sys
from unittest.mock import patch, MagicMock
import pytest

from billboard.cli import create_parser, main, handle_list_tables
from billboard.constants import EXIT_SUCCESS, EXIT_ERROR, EXIT_INTERNAL_ERROR


# =============================================================================
# Test Fixtures
# =============================================================================

@pytest.fixture
def mock_server_list_tables():
    """Mock successful server response for list-tables."""
    def _create(tables=None):
        if tables is None:
            tables = [
                {
                    "table_name": "sales_data",
                    "row_count": 1523,
                    "description": "Monthly sales figures by region",
                    "source_file": "/path/to/sales.csv",
                    "created_at": "2025-01-15T10:30:00",
                    "columns": [
                        {"name": "region", "type": "VARCHAR"},
                        {"name": "amount", "type": "DOUBLE"},
                    ]
                },
                {
                    "table_name": "stock_prices",
                    "row_count": 8291,
                    "description": "Daily stock prices",
                    "source_file": "/path/to/stocks.csv",
                    "created_at": "2025-01-14T09:00:00",
                    "columns": [
                        {"name": "ticker", "type": "VARCHAR"},
                        {"name": "price", "type": "DOUBLE"},
                    ]
                }
            ]
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"tables": tables}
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
    """Verify list-tables subcommand argument parsing."""

    def test_list_tables_subcommand_recognized(self):
        """list-tables is recognized as a valid subcommand."""
        parser = create_parser()
        args = parser.parse_args(["list-tables"])
        assert args.command == "list-tables"

    def test_columns_flag_default_false(self):
        """--columns defaults to False."""
        parser = create_parser()
        args = parser.parse_args(["list-tables"])
        assert args.columns is False

    def test_columns_flag_set(self):
        """--columns flag sets columns to True."""
        parser = create_parser()
        args = parser.parse_args(["list-tables", "--columns"])
        assert args.columns is True

    def test_json_flag_default_false(self):
        """--json defaults to False."""
        parser = create_parser()
        args = parser.parse_args(["list-tables"])
        assert args.json_output is False

    def test_json_flag_set(self):
        """--json flag sets json_output to True."""
        parser = create_parser()
        args = parser.parse_args(["list-tables", "--json"])
        assert args.json_output is True

    def test_both_flags_set(self):
        """Both --columns and --json can be set together."""
        parser = create_parser()
        args = parser.parse_args(["list-tables", "--columns", "--json"])
        assert args.columns is True
        assert args.json_output is True


# =============================================================================
# TestPlainTextOutput
# =============================================================================

class TestPlainTextOutput:
    """Verify plain text output formatting."""

    @patch("billboard.cli.requests.get")
    def test_plain_text_header(self, mock_get, cli_runner, mock_server_list_tables):
        """Output includes TABLE_NAME, ROWS, DESCRIPTION header."""
        mock_get.return_value = mock_server_list_tables()
        exit_code, stdout, _ = cli_runner(["list-tables"])
        assert exit_code == EXIT_SUCCESS
        assert "TABLE_NAME" in stdout
        assert "ROWS" in stdout
        assert "DESCRIPTION" in stdout

    @patch("billboard.cli.requests.get")
    def test_plain_text_table_names(self, mock_get, cli_runner, mock_server_list_tables):
        """Output shows table names."""
        mock_get.return_value = mock_server_list_tables()
        exit_code, stdout, _ = cli_runner(["list-tables"])
        assert "sales_data" in stdout
        assert "stock_prices" in stdout

    @patch("billboard.cli.requests.get")
    def test_plain_text_row_counts(self, mock_get, cli_runner, mock_server_list_tables):
        """Output shows formatted row counts."""
        mock_get.return_value = mock_server_list_tables()
        exit_code, stdout, _ = cli_runner(["list-tables"])
        assert "1,523" in stdout
        assert "8,291" in stdout

    @patch("billboard.cli.requests.get")
    def test_plain_text_descriptions(self, mock_get, cli_runner, mock_server_list_tables):
        """Output shows descriptions."""
        mock_get.return_value = mock_server_list_tables()
        exit_code, stdout, _ = cli_runner(["list-tables"])
        assert "Monthly sales figures by region" in stdout
        assert "Daily stock prices" in stdout

    @patch("billboard.cli.requests.get")
    def test_plain_text_with_columns(self, mock_get, cli_runner, mock_server_list_tables):
        """--columns includes column info in plain text."""
        mock_get.return_value = mock_server_list_tables()
        exit_code, stdout, _ = cli_runner(["list-tables", "--columns"])
        assert "Columns:" in stdout
        assert "region (VARCHAR)" in stdout
        assert "amount (DOUBLE)" in stdout

    @patch("billboard.cli.requests.get")
    def test_empty_table_list(self, mock_get, cli_runner, mock_server_list_tables):
        """Empty list shows helpful message."""
        mock_get.return_value = mock_server_list_tables(tables=[])
        exit_code, stdout, _ = cli_runner(["list-tables"])
        assert exit_code == EXIT_SUCCESS
        assert "No tables found" in stdout
        assert "create-table" in stdout


# =============================================================================
# TestJsonOutput
# =============================================================================

class TestJsonOutput:
    """Verify JSON output formatting."""

    @patch("billboard.cli.requests.get")
    def test_json_output_is_valid(self, mock_get, cli_runner, mock_server_list_tables):
        """--json produces valid JSON output."""
        mock_get.return_value = mock_server_list_tables()
        exit_code, stdout, _ = cli_runner(["list-tables", "--json"])
        assert exit_code == EXIT_SUCCESS
        data = json.loads(stdout)
        assert isinstance(data, list)

    @patch("billboard.cli.requests.get")
    def test_json_output_fields(self, mock_get, cli_runner, mock_server_list_tables):
        """JSON entries have required fields."""
        mock_get.return_value = mock_server_list_tables()
        exit_code, stdout, _ = cli_runner(["list-tables", "--json"])
        data = json.loads(stdout)
        assert len(data) == 2
        entry = data[0]
        assert "table_name" in entry
        assert "row_count" in entry
        assert "description" in entry
        assert "source_file" in entry
        assert "created_at" in entry

    @patch("billboard.cli.requests.get")
    def test_json_output_with_columns(self, mock_get, cli_runner, mock_server_list_tables):
        """--json --columns includes columns in JSON."""
        mock_get.return_value = mock_server_list_tables()
        exit_code, stdout, _ = cli_runner(["list-tables", "--json", "--columns"])
        data = json.loads(stdout)
        entry = data[0]
        assert "columns" in entry
        assert isinstance(entry["columns"], list)
        assert entry["columns"][0]["name"] == "region"

    @patch("billboard.cli.requests.get")
    def test_json_without_columns_flag_excludes_columns(self, mock_get, cli_runner, mock_server_list_tables):
        """--json without --columns excludes columns field."""
        mock_get.return_value = mock_server_list_tables()
        exit_code, stdout, _ = cli_runner(["list-tables", "--json"])
        data = json.loads(stdout)
        entry = data[0]
        assert "columns" not in entry

    @patch("billboard.cli.requests.get")
    def test_json_empty_list(self, mock_get, cli_runner, mock_server_list_tables):
        """--json with no tables outputs empty array."""
        mock_get.return_value = mock_server_list_tables(tables=[])
        exit_code, stdout, _ = cli_runner(["list-tables", "--json"])
        assert exit_code == EXIT_SUCCESS
        assert stdout.strip() == "[]"


# =============================================================================
# TestServerRouting
# =============================================================================

class TestServerRouting:
    """Verify server communication for list-tables."""

    @patch("billboard.cli.requests.get")
    def test_calls_correct_endpoint(self, mock_get, cli_runner, mock_server_list_tables):
        """list-tables calls GET /tables."""
        mock_get.return_value = mock_server_list_tables()
        cli_runner(["list-tables"])
        mock_get.assert_called_once()
        call_url = mock_get.call_args[0][0]
        assert "/tables" in call_url

    @patch("billboard.cli.requests.get")
    def test_server_not_running(self, mock_get, cli_runner):
        """Connection error reports server not running."""
        import requests as req
        mock_get.side_effect = req.ConnectionError("refused")
        exit_code, _, stderr = cli_runner(["list-tables"])
        assert exit_code == EXIT_ERROR
        assert "server" in stderr.lower() or "connect" in stderr.lower()

    @patch("billboard.cli.requests.get")
    def test_server_error_response(self, mock_get, cli_runner):
        """Non-200 response returns error."""
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.json.return_value = {"error": "Internal error"}
        mock_get.return_value = mock_response
        exit_code, _, stderr = cli_runner(["list-tables"])
        assert exit_code != EXIT_SUCCESS
