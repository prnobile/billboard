"""
Tests for the create-table subcommand.

Validates:
- Argument parsing (source, --table, --description, --json)
- Table name validation
- Source path validation (local files)
- Source URL validation (remote files)
- Server communication and error handling
- Success output formatting (plain text and JSON)

Why these tests matter:
- create-table is the primary data ingestion pathway, so validation
  must catch errors before sending data to the server
- Table name rules prevent SQL injection and naming conflicts
- Source validation provides early feedback before network round-trips
"""

import json
import sys
import os
from pathlib import Path
from unittest.mock import patch, MagicMock
import pytest

from billboard.cli import create_parser, main, handle_create_table
from billboard.constants import EXIT_SUCCESS, EXIT_ERROR, EXIT_INTERNAL_ERROR
from billboard.validators import validate_table_name, validate_source_path, validate_source_url


# =============================================================================
# Test Fixtures
# =============================================================================

@pytest.fixture
def sample_csv_file(tmp_path):
    """Create a sample CSV file for testing."""
    csv_file = tmp_path / "data.csv"
    csv_file.write_text("name,value\nAlice,10\nBob,20\nCharlie,30\n")
    return str(csv_file)


@pytest.fixture
def sample_json_file(tmp_path):
    """Create a sample JSON file for testing."""
    json_file = tmp_path / "data.json"
    json_file.write_text('[{"name": "Alice", "value": 10}, {"name": "Bob", "value": 20}]')
    return str(json_file)


@pytest.fixture
def sample_parquet_file(tmp_path):
    """Create a sample parquet file (just the path - content doesn't matter for CLI tests)."""
    parquet_file = tmp_path / "data.parquet"
    parquet_file.write_bytes(b"PAR1fake_parquet_content")
    return str(parquet_file)


@pytest.fixture
def unsupported_file(tmp_path):
    """Create a file with unsupported extension."""
    txt_file = tmp_path / "data.txt"
    txt_file.write_text("some text data")
    return str(txt_file)


@pytest.fixture
def mock_server_ingest_success():
    """Mock successful server ingestion response."""
    def _create(table_name="test_table", row_count=100, columns=None, column_types=None):
        if columns is None:
            columns = ["name", "value"]
        if column_types is None:
            column_types = {"name": "VARCHAR", "value": "DOUBLE"}
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "success": True,
            "table_name": table_name,
            "row_count": row_count,
            "columns": columns,
            "column_types": column_types,
            "description": "Test description"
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
    """Verify create-table argument parsing."""

    def test_create_table_subcommand_recognized(self):
        """create-table is recognized as a valid subcommand."""
        parser = create_parser()
        args = parser.parse_args(["create-table", "data.csv", "--table", "my_table", "--description", "test"])
        assert args.command == "create-table"

    def test_source_positional_argument(self):
        """Source is captured as positional argument."""
        parser = create_parser()
        args = parser.parse_args(["create-table", "/path/to/file.csv", "--table", "t", "--description", "d"])
        assert args.source == "/path/to/file.csv"

    def test_table_flag_required(self):
        """--table is required and raises error if missing."""
        parser = create_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["create-table", "data.csv", "--description", "test"])

    def test_description_flag_required(self):
        """--description is required and raises error if missing."""
        parser = create_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["create-table", "data.csv", "--table", "my_table"])

    def test_json_flag_default_false(self):
        """--json defaults to False."""
        parser = create_parser()
        args = parser.parse_args(["create-table", "data.csv", "--table", "t", "--description", "d"])
        assert args.json_output is False

    def test_json_flag_set(self):
        """--json sets json_output to True."""
        parser = create_parser()
        args = parser.parse_args(["create-table", "data.csv", "--table", "t", "--description", "d", "--json"])
        assert args.json_output is True

    def test_url_as_source(self):
        """HTTP URL is accepted as source."""
        parser = create_parser()
        args = parser.parse_args(["create-table", "https://example.com/data.csv", "--table", "t", "--description", "d"])
        assert args.source == "https://example.com/data.csv"


# =============================================================================
# TestTableNameValidation
# =============================================================================

class TestTableNameValidation:
    """Verify table name validation rules."""

    def test_valid_simple_name(self):
        """Simple alphanumeric names are valid."""
        is_valid, _ = validate_table_name("sales_data")
        assert is_valid

    def test_valid_with_numbers(self):
        """Names with numbers (not leading) are valid."""
        is_valid, _ = validate_table_name("table_2024")
        assert is_valid

    def test_invalid_starts_with_digit(self):
        """Names starting with digit are invalid."""
        is_valid, error = validate_table_name("2024_sales")
        assert not is_valid
        assert "digit" in error.lower()

    def test_invalid_special_characters(self):
        """Names with special characters are invalid."""
        is_valid, error = validate_table_name("my-table")
        assert not is_valid

    def test_invalid_spaces(self):
        """Names with spaces are invalid."""
        is_valid, error = validate_table_name("my table")
        assert not is_valid

    def test_invalid_empty(self):
        """Empty names are invalid."""
        is_valid, error = validate_table_name("")
        assert not is_valid

    def test_invalid_skill_prefix(self):
        """Names starting with _skill are reserved."""
        is_valid, error = validate_table_name("_skill_tables")
        assert not is_valid
        assert "reserved" in error.lower()

    @patch("billboard.cli.requests.post")
    def test_invalid_name_returns_error(self, mock_post, cli_runner, sample_csv_file):
        """Invalid table name returns EXIT_ERROR without server call."""
        exit_code, _, stderr = cli_runner([
            "create-table", sample_csv_file,
            "--table", "123invalid",
            "--description", "test"
        ])
        assert exit_code == EXIT_ERROR
        mock_post.assert_not_called()


# =============================================================================
# TestSourceValidation
# =============================================================================

class TestSourceValidation:
    """Verify source path/URL validation."""

    def test_valid_csv_path(self, sample_csv_file):
        """CSV files are valid sources."""
        is_valid, _ = validate_source_path(sample_csv_file)
        assert is_valid

    def test_valid_json_path(self, sample_json_file):
        """JSON files are valid sources."""
        is_valid, _ = validate_source_path(sample_json_file)
        assert is_valid

    def test_valid_parquet_path(self, sample_parquet_file):
        """Parquet files are valid sources."""
        is_valid, _ = validate_source_path(sample_parquet_file)
        assert is_valid

    def test_invalid_nonexistent_path(self):
        """Non-existent paths are invalid."""
        is_valid, error = validate_source_path("/nonexistent/file.csv")
        assert not is_valid
        assert "not found" in error.lower()

    def test_invalid_unsupported_extension(self, unsupported_file):
        """Unsupported extensions are invalid."""
        is_valid, error = validate_source_path(unsupported_file)
        assert not is_valid
        assert "unsupported" in error.lower()

    def test_valid_http_url(self):
        """HTTP URLs are valid."""
        is_valid, _ = validate_source_url("http://example.com/data.csv")
        assert is_valid

    def test_valid_https_url(self):
        """HTTPS URLs are valid."""
        is_valid, _ = validate_source_url("https://example.com/data.csv")
        assert is_valid

    def test_invalid_ftp_url(self):
        """FTP URLs are invalid."""
        is_valid, error = validate_source_url("ftp://example.com/data.csv")
        assert not is_valid

    @patch("billboard.cli.requests.post")
    def test_file_not_found_returns_error(self, mock_post, cli_runner):
        """Non-existent file returns EXIT_ERROR."""
        exit_code, _, stderr = cli_runner([
            "create-table", "/nonexistent/file.csv",
            "--table", "my_table",
            "--description", "test"
        ])
        assert exit_code == EXIT_ERROR
        assert "not found" in stderr.lower()

    @patch("billboard.cli.requests.post")
    def test_unsupported_format_returns_error(self, mock_post, cli_runner, unsupported_file):
        """Unsupported file format returns EXIT_ERROR."""
        exit_code, _, stderr = cli_runner([
            "create-table", unsupported_file,
            "--table", "my_table",
            "--description", "test"
        ])
        assert exit_code == EXIT_ERROR
        assert "unsupported" in stderr.lower()


# =============================================================================
# TestSuccessOutput
# =============================================================================

class TestSuccessOutput:
    """Verify success output formatting."""

    @patch("billboard.cli.requests.post")
    def test_plain_text_success(self, mock_post, cli_runner, sample_csv_file, mock_server_ingest_success):
        """Successful ingestion shows table info in plain text."""
        mock_post.return_value = mock_server_ingest_success(table_name="my_data", row_count=3)
        exit_code, stdout, _ = cli_runner([
            "create-table", sample_csv_file,
            "--table", "my_data",
            "--description", "Test data"
        ])
        assert exit_code == EXIT_SUCCESS
        assert "my_data" in stdout
        assert "3" in stdout
        assert "Source:" in stdout

    @patch("billboard.cli.requests.post")
    def test_plain_text_shows_columns(self, mock_post, cli_runner, sample_csv_file, mock_server_ingest_success):
        """Success output shows column information."""
        mock_post.return_value = mock_server_ingest_success()
        exit_code, stdout, _ = cli_runner([
            "create-table", sample_csv_file,
            "--table", "test_table",
            "--description", "Test"
        ])
        assert exit_code == EXIT_SUCCESS
        assert "Columns:" in stdout

    @patch("billboard.cli.requests.post")
    def test_json_success_output(self, mock_post, cli_runner, sample_csv_file, mock_server_ingest_success):
        """--json produces valid JSON with required fields."""
        mock_post.return_value = mock_server_ingest_success(table_name="my_data", row_count=50)
        exit_code, stdout, _ = cli_runner([
            "create-table", sample_csv_file,
            "--table", "my_data",
            "--description", "Test",
            "--json"
        ])
        assert exit_code == EXIT_SUCCESS
        data = json.loads(stdout)
        assert data["success"] is True
        assert data["table_name"] == "my_data"
        assert data["row_count"] == 50
        assert "columns" in data
        assert "column_types" in data
        assert "source" in data
        assert "description" in data


# =============================================================================
# TestServerRouting
# =============================================================================

class TestServerRouting:
    """Verify server communication for create-table."""

    @patch("billboard.cli.requests.post")
    def test_calls_ingest_endpoint(self, mock_post, cli_runner, sample_csv_file, mock_server_ingest_success):
        """create-table POSTs to /ingest."""
        mock_post.return_value = mock_server_ingest_success()
        cli_runner([
            "create-table", sample_csv_file,
            "--table", "t",
            "--description", "d"
        ])
        mock_post.assert_called_once()
        call_url = mock_post.call_args[1].get("url") or mock_post.call_args[0][0]
        assert "/ingest" in call_url

    @patch("billboard.cli.requests.post")
    def test_sends_correct_payload(self, mock_post, cli_runner, sample_csv_file, mock_server_ingest_success):
        """Request payload includes source, table_name, and description."""
        mock_post.return_value = mock_server_ingest_success()
        cli_runner([
            "create-table", sample_csv_file,
            "--table", "my_table",
            "--description", "My data description"
        ])
        call_kwargs = mock_post.call_args[1]
        payload = call_kwargs.get("json", {})
        assert payload["table_name"] == "my_table"
        assert payload["description"] == "My data description"
        assert sample_csv_file in payload["source"]

    @patch("billboard.cli.requests.post")
    def test_server_not_running(self, mock_post, cli_runner, sample_csv_file):
        """Connection error reports server not running."""
        import requests as req
        mock_post.side_effect = req.ConnectionError("refused")
        exit_code, _, stderr = cli_runner([
            "create-table", sample_csv_file,
            "--table", "t",
            "--description", "d"
        ])
        assert exit_code == EXIT_ERROR

    @patch("billboard.cli.requests.post")
    def test_table_already_exists_error(self, mock_post, cli_runner, sample_csv_file):
        """Server 400 with 'already exists' returns specific error."""
        mock_response = MagicMock()
        mock_response.status_code = 400
        mock_response.json.return_value = {"error": "Table 'my_table' already exists"}
        mock_post.return_value = mock_response
        exit_code, _, stderr = cli_runner([
            "create-table", sample_csv_file,
            "--table", "my_table",
            "--description", "d"
        ])
        assert exit_code == EXIT_ERROR
        assert "already exists" in stderr.lower()

    @patch("billboard.cli.requests.post")
    def test_server_error_response(self, mock_post, cli_runner, sample_csv_file):
        """Server 500 returns ingestion failure."""
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.json.return_value = {"error": "Database error"}
        mock_post.return_value = mock_response
        exit_code, _, stderr = cli_runner([
            "create-table", sample_csv_file,
            "--table", "t",
            "--description", "d"
        ])
        assert exit_code != EXIT_SUCCESS

    @patch("billboard.cli.requests.post")
    def test_url_source_sent_to_server(self, mock_post, cli_runner, mock_server_ingest_success):
        """URL sources are passed to server without local validation."""
        mock_post.return_value = mock_server_ingest_success()
        cli_runner([
            "create-table", "https://example.com/data.csv",
            "--table", "remote_data",
            "--description", "Remote data"
        ])
        call_kwargs = mock_post.call_args[1]
        payload = call_kwargs.get("json", {})
        assert payload["source"] == "https://example.com/data.csv"
