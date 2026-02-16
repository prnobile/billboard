"""
Tests for CLI error handling.

Tests cover:
- Error message formatting
- Specific error functions
- Exit codes for different error types
- Error output to stderr
- Validation errors
- Database errors
- Renderer errors
- Server errors
- Configuration errors

Spec reference: /specs/error-handling.md, /specs/examples.md

NOTE: CLI now uses subcommands (billboard post <chart_type> <query>).
All chart-type and query errors occur within the post subcommand context.
"""

import pytest
import sys
from io import StringIO
from unittest.mock import patch, MagicMock

from billboard.errors import (
    format_error,
    format_warning,
    print_error,
    print_warning,
    error_unsupported_chart_type,
    error_unsupported_combination,
    error_location_not_set,
    error_location_ask,
    error_missing_query,
    error_invalid_json,
    error_database_not_found,
    error_sql_execution,
    error_empty_result,
    error_insufficient_columns,
    error_server_not_running,
    error_server_post_failed,
    error_config_invalid_value,
    error_internal,
)
from billboard.constants import (
    EXIT_ERROR,
    EXIT_INTERNAL_ERROR,
    SUPPORTED_CHART_TYPES,
)


class TestFormatError:
    """Tests for format_error function."""

    def test_basic_error_format(self):
        """Basic error has problem statement."""
        result = format_error("Something went wrong")
        assert "Error:" in result
        assert "Something went wrong" in result

    def test_error_with_context(self):
        """Error includes context when provided."""
        result = format_error("Failed", context="Query: SELECT *")
        assert "Context:" in result
        assert "SELECT *" in result

    def test_error_with_cause(self):
        """Error includes cause when provided."""
        result = format_error("Failed", cause="Table not found")
        assert "Cause:" in result
        assert "Table not found" in result

    def test_error_with_resolution(self):
        """Error includes resolution when provided."""
        result = format_error("Failed", resolution="Check table name")
        assert "Resolution:" in result
        assert "Check table name" in result

    def test_error_with_hints(self):
        """Error includes hints as bullet points."""
        result = format_error(
            "Failed",
            hints=["Try option A", "Try option B"]
        )
        assert "Suggestions:" in result
        assert "- Try option A" in result
        assert "- Try option B" in result

    def test_error_full_format(self):
        """Error with all fields is properly formatted."""
        result = format_error(
            "Operation failed",
            context="Input: xyz",
            cause="Invalid format",
            resolution="Use valid input",
            hints=["Check docs", "Ask for help"]
        )

        assert "Error: Operation failed" in result
        assert "Context: Input: xyz" in result
        assert "Cause: Invalid format" in result
        assert "Resolution: Use valid input" in result
        assert "- Check docs" in result
        assert "- Ask for help" in result


class TestFormatWarning:
    """Tests for format_warning function."""

    def test_basic_warning(self):
        """Basic warning format."""
        result = format_warning("This is a warning")
        assert "Warning:" in result
        assert "This is a warning" in result

    def test_warning_with_context(self):
        """Warning includes context."""
        result = format_warning("Config missing", context="File: config.json")
        assert "Warning:" in result
        assert "Context:" in result
        assert "config.json" in result


class TestPrintError:
    """Tests for print_error function."""

    def test_print_error_to_stderr(self, capsys):
        """print_error writes to stderr."""
        print_error("Test error")
        captured = capsys.readouterr()

        assert "Error:" in captured.err
        assert "Test error" in captured.err
        assert captured.out == ""  # Nothing to stdout

    def test_print_error_with_all_fields(self, capsys):
        """print_error handles all fields."""
        print_error(
            "Problem occurred",
            context="Context info",
            cause="Known cause",
            resolution="Fix it",
            hints=["Hint 1", "Hint 2"]
        )
        captured = capsys.readouterr()

        assert "Problem occurred" in captured.err
        assert "Context info" in captured.err
        assert "Known cause" in captured.err
        assert "Fix it" in captured.err
        assert "Hint 1" in captured.err


class TestPrintWarning:
    """Tests for print_warning function."""

    def test_print_warning_to_stderr(self, capsys):
        """print_warning writes to stderr."""
        print_warning("Test warning")
        captured = capsys.readouterr()

        assert "Warning:" in captured.err
        assert captured.out == ""


class TestErrorUnsupportedChartType:
    """Tests for error_unsupported_chart_type function."""

    def test_returns_exit_error(self):
        """Returns EXIT_ERROR code."""
        result = error_unsupported_chart_type("invalid")
        assert result == EXIT_ERROR

    def test_known_unsupported_pivot(self, capsys):
        """pivot type shows specific guidance."""
        error_unsupported_chart_type("pivot")
        captured = capsys.readouterr()

        assert "pivot" in captured.err.lower()
        assert "PIVOT" in captured.err or "query" in captured.err.lower()

    def test_known_unsupported_datagrid(self, capsys):
        """datagrid type shows specific guidance."""
        error_unsupported_chart_type("datagrid")
        captured = capsys.readouterr()

        assert "datagrid" in captured.err.lower()

    def test_unknown_type_lists_supported(self, capsys):
        """Unknown type lists supported types."""
        error_unsupported_chart_type("xyz")
        captured = capsys.readouterr()

        assert "xyz" in captured.err
        # Should mention at least some supported types
        found_supported = any(t in captured.err for t in SUPPORTED_CHART_TYPES)
        assert found_supported


class TestErrorUnsupportedCombination:
    """Tests for error_unsupported_combination function."""

    def test_returns_exit_error(self):
        """Returns EXIT_ERROR code."""
        result = error_unsupported_combination("pie", "terminal")
        assert result == EXIT_ERROR

    def test_suggests_other_location(self, capsys):
        """Suggests browser when terminal not supported."""
        error_unsupported_combination("pie", "terminal")
        captured = capsys.readouterr()

        assert "browser" in captured.err.lower()

    def test_invalid_renderer_shows_valid(self, capsys):
        """Invalid renderer shows valid options."""
        error_unsupported_combination("bar", "terminal", "invalid")
        captured = capsys.readouterr()

        assert "plotext" in captured.err


class TestErrorLocationNotSet:
    """Tests for error_location_not_set function."""

    def test_returns_exit_error(self):
        """Returns EXIT_ERROR code."""
        result = error_location_not_set()
        assert result == EXIT_ERROR

    def test_mentions_location_flag(self, capsys):
        """Mentions --location flag."""
        error_location_not_set()
        captured = capsys.readouterr()

        assert "--location" in captured.err

    def test_mentions_config(self, capsys):
        """Mentions config.json option."""
        error_location_not_set()
        captured = capsys.readouterr()

        assert "config" in captured.err.lower()


class TestErrorLocationAsk:
    """Tests for error_location_ask function."""

    def test_returns_exit_error(self):
        """Returns EXIT_ERROR code."""
        result = error_location_ask()
        assert result == EXIT_ERROR

    def test_mentions_prompt_user(self, capsys):
        """Mentions prompting user."""
        error_location_ask()
        captured = capsys.readouterr()

        assert "ask" in captured.err.lower() or "prompt" in captured.err.lower()

    def test_mentions_session_only(self, capsys):
        """Mentions session-only preference."""
        error_location_ask()
        captured = capsys.readouterr()

        assert "session" in captured.err.lower()


class TestErrorMissingQuery:
    """Tests for error_missing_query function."""

    def test_returns_exit_error(self):
        """Returns EXIT_ERROR code."""
        result = error_missing_query()
        assert result == EXIT_ERROR

    def test_mentions_query(self, capsys):
        """Mentions query is missing."""
        error_missing_query()
        captured = capsys.readouterr()

        assert "query" in captured.err.lower()

    def test_shows_examples(self, capsys):
        """Shows usage examples."""
        error_missing_query()
        captured = capsys.readouterr()

        assert "billboard" in captured.err or "SELECT" in captured.err


class TestErrorInvalidJson:
    """Tests for error_invalid_json function."""

    def test_returns_exit_error(self):
        """Returns EXIT_ERROR code."""
        result = error_invalid_json("--config", "{bad}", "Parse error")
        assert result == EXIT_ERROR

    def test_shows_field_name(self, capsys):
        """Shows which field had invalid JSON."""
        error_invalid_json("--config", "{bad}", "Parse error")
        captured = capsys.readouterr()

        assert "--config" in captured.err

    def test_shows_value(self, capsys):
        """Shows the invalid value."""
        error_invalid_json("--config", "{bad}", "Parse error")
        captured = capsys.readouterr()

        assert "bad" in captured.err

    def test_truncates_long_value(self, capsys):
        """Truncates very long values."""
        long_value = "x" * 200
        error_invalid_json("--config", long_value, "Parse error")
        captured = capsys.readouterr()

        # Should be truncated
        assert "..." in captured.err


class TestErrorDatabaseNotFound:
    """Tests for error_database_not_found function."""

    def test_returns_exit_error(self):
        """Returns EXIT_ERROR code."""
        result = error_database_not_found("/path/to/db.duckdb")
        assert result == EXIT_ERROR

    def test_shows_path(self, capsys):
        """Shows database path."""
        error_database_not_found("/path/to/db.duckdb")
        captured = capsys.readouterr()

        assert "/path/to/db.duckdb" in captured.err

    def test_suggests_setup(self, capsys):
        """Suggests running setup."""
        error_database_not_found("/path/to/db.duckdb")
        captured = capsys.readouterr()

        assert "setup" in captured.err.lower()


class TestErrorSqlExecution:
    """Tests for error_sql_execution function."""

    def test_returns_exit_error(self):
        """Returns EXIT_ERROR code."""
        result = error_sql_execution("SELECT * FROM t", "Table not found")
        assert result == EXIT_ERROR

    def test_shows_query(self, capsys):
        """Shows the query that failed."""
        error_sql_execution("SELECT * FROM t", "Table not found")
        captured = capsys.readouterr()

        assert "SELECT" in captured.err

    def test_shows_error_message(self, capsys):
        """Shows the database error message."""
        error_sql_execution("SELECT * FROM t", "Table not found")
        captured = capsys.readouterr()

        assert "Table not found" in captured.err

    def test_truncates_long_query(self, capsys):
        """Truncates very long queries."""
        long_query = "SELECT " + ", ".join(f"col{i}" for i in range(100)) + " FROM t"
        error_sql_execution(long_query, "Error")
        captured = capsys.readouterr()

        assert "..." in captured.err


class TestErrorEmptyResult:
    """Tests for error_empty_result function."""

    def test_returns_exit_error(self):
        """Returns EXIT_ERROR code."""
        result = error_empty_result("SELECT * FROM empty_table")
        assert result == EXIT_ERROR

    def test_mentions_no_results(self, capsys):
        """Mentions no results returned."""
        error_empty_result("SELECT * FROM empty_table")
        captured = capsys.readouterr()

        assert "no result" in captured.err.lower() or "no data" in captured.err.lower()


class TestErrorInsufficientColumns:
    """Tests for error_insufficient_columns function."""

    def test_returns_exit_error(self):
        """Returns EXIT_ERROR code."""
        result = error_insufficient_columns("bar", 2, 1)
        assert result == EXIT_ERROR

    def test_shows_chart_type(self, capsys):
        """Shows which chart type."""
        error_insufficient_columns("bar", 2, 1)
        captured = capsys.readouterr()

        assert "bar" in captured.err.lower() or "Bar" in captured.err

    def test_shows_required_columns(self, capsys):
        """Shows required column count."""
        error_insufficient_columns("bar", 2, 1)
        captured = capsys.readouterr()

        assert "2" in captured.err

    def test_shows_actual_columns(self, capsys):
        """Shows actual column count."""
        error_insufficient_columns("bar", 2, 1)
        captured = capsys.readouterr()

        assert "1" in captured.err


class TestErrorServerNotRunning:
    """Tests for error_server_not_running function."""

    def test_returns_exit_error(self):
        """Returns EXIT_ERROR code."""
        result = error_server_not_running(11824)
        assert result == EXIT_ERROR

    def test_shows_port(self, capsys):
        """Shows the port number."""
        error_server_not_running(11824)
        captured = capsys.readouterr()

        assert "11824" in captured.err

    def test_suggests_start_server(self, capsys):
        """Suggests starting the server."""
        error_server_not_running(11824)
        captured = capsys.readouterr()

        assert "start" in captured.err.lower() or "server" in captured.err.lower()


class TestErrorServerPostFailed:
    """Tests for error_server_post_failed function."""

    def test_returns_exit_error(self):
        """Returns EXIT_ERROR code."""
        result = error_server_post_failed(500, "Internal error")
        assert result == EXIT_ERROR

    def test_shows_status_code(self, capsys):
        """Shows HTTP status code."""
        error_server_post_failed(500, "Internal error")
        captured = capsys.readouterr()

        assert "500" in captured.err

    def test_shows_response(self, capsys):
        """Shows server response."""
        error_server_post_failed(400, "Bad request")
        captured = capsys.readouterr()

        assert "Bad request" in captured.err


class TestErrorConfigInvalidValue:
    """Tests for error_config_invalid_value function."""

    def test_returns_exit_error(self):
        """Returns EXIT_ERROR code."""
        result = error_config_invalid_value("server_port", "abc", "integer 1024-65535")
        assert result == EXIT_ERROR

    def test_shows_field_name(self, capsys):
        """Shows the invalid field name."""
        error_config_invalid_value("server_port", "abc", "integer 1024-65535")
        captured = capsys.readouterr()

        assert "server_port" in captured.err

    def test_shows_expected(self, capsys):
        """Shows expected format."""
        error_config_invalid_value("server_port", "abc", "integer 1024-65535")
        captured = capsys.readouterr()

        assert "1024" in captured.err or "integer" in captured.err.lower()


class TestErrorInternal:
    """Tests for error_internal function."""

    def test_returns_internal_error_code(self):
        """Returns EXIT_INTERNAL_ERROR code."""
        result = error_internal("Unexpected crash")
        assert result == EXIT_INTERNAL_ERROR

    def test_shows_error_message(self, capsys):
        """Shows the error message."""
        error_internal("Unexpected crash")
        captured = capsys.readouterr()

        assert "Unexpected crash" in captured.err

    def test_suggests_reporting(self, capsys):
        """Suggests reporting the issue."""
        error_internal("Unexpected crash")
        captured = capsys.readouterr()

        assert "report" in captured.err.lower() or "bug" in captured.err.lower()


class TestErrorOutputLocation:
    """Tests that all errors write to stderr."""

    @pytest.mark.parametrize("error_func,args", [
        (error_unsupported_chart_type, ["invalid"]),
        (error_unsupported_combination, ["pie", "terminal"]),
        (error_location_not_set, []),
        (error_location_ask, []),
        (error_missing_query, []),
        (error_invalid_json, ["--config", "{}", "error"]),
        (error_database_not_found, ["/path"]),
        (error_sql_execution, ["SELECT 1", "error"]),
        (error_empty_result, ["SELECT 1"]),
        (error_insufficient_columns, ["bar", 2, 1]),
        (error_server_not_running, [11824]),
        (error_server_post_failed, [500, "error"]),
        (error_config_invalid_value, ["field", "value", "expected"]),
        (error_internal, ["error"]),
    ])
    def test_error_writes_to_stderr(self, capsys, error_func, args):
        """All error functions write to stderr, not stdout."""
        error_func(*args)
        captured = capsys.readouterr()

        assert captured.out == ""  # Nothing to stdout
        assert captured.err != ""  # Something to stderr


class TestExitCodeConsistency:
    """Tests for exit code consistency."""

    def test_validation_errors_return_exit_error(self):
        """Validation errors return EXIT_ERROR."""
        assert error_unsupported_chart_type("x") == EXIT_ERROR
        assert error_missing_query() == EXIT_ERROR
        assert error_invalid_json("f", "{}", "e") == EXIT_ERROR

    def test_database_errors_return_exit_error(self):
        """Database errors return EXIT_ERROR."""
        assert error_database_not_found("/p") == EXIT_ERROR
        assert error_sql_execution("q", "e") == EXIT_ERROR
        assert error_empty_result("q") == EXIT_ERROR

    def test_server_errors_return_exit_error(self):
        """Server errors return EXIT_ERROR."""
        assert error_server_not_running(8080) == EXIT_ERROR
        assert error_server_post_failed(500, "e") == EXIT_ERROR

    def test_internal_errors_return_internal_error(self):
        """Internal errors return EXIT_INTERNAL_ERROR."""
        assert error_internal("e") == EXIT_INTERNAL_ERROR
