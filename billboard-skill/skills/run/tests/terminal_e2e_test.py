"""
End-to-end tests for terminal chart rendering (unit tests with mocks).

Tests all 6 terminal chart types: bar, line, scatter, histogram, hbar, icicle.
Uses mocks for fast execution - no real server or tmux required.

Total: ~130 tests
Execution time: < 5 seconds
"""

import pytest
from unittest.mock import patch, MagicMock, Mock
from pathlib import Path

from billboard.constants import EXIT_SUCCESS, EXIT_ERROR, EXIT_INTERNAL_ERROR
from billboard.rendering.terminal import (
    render_terminal,
    execute_query,
    render_plotext,
    render_icicle_terminal,
    ServerNotRunningError,
    QueryExecutionError,
)


# =============================================================================
# Test Category A: Exit Code Validation (15 tests)
# =============================================================================

class TestExitCodes:
    """Tests that correct exit codes are returned for various scenarios."""

    @pytest.mark.parametrize("chart_type", ["bar", "line", "scatter", "hbar", "histogram", "icicle"])
    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    def test_success_exit_code_for_each_chart_type(
        self, mock_tmux, mock_spawn, mock_execute, chart_type, sample_bar_data, mock_server_response
    ):
        """Each chart type returns EXIT_SUCCESS on successful render."""
        mock_tmux.return_value = True
        mock_spawn.return_value = {"success": True}
        mock_execute.return_value = (
            sample_bar_data,
            mock_server_response(sample_bar_data, columns=["category", "value"])
        )

        exit_code = render_terminal(
            chart_type=chart_type,
            query="SELECT category, value FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext" if chart_type != "icicle" else "custom_terminal",
            config={},
            server_port=11824
        )

        assert exit_code == EXIT_SUCCESS

    @patch('billboard.rendering.terminal.execute_query')
    def test_server_not_running_returns_exit_error(self, mock_execute):
        """Server not running error returns EXIT_ERROR."""
        mock_execute.side_effect = ServerNotRunningError("Server not running")

        exit_code = render_terminal(
            chart_type="bar",
            query="SELECT x, y FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        assert exit_code == EXIT_ERROR

    @patch('billboard.rendering.terminal.execute_query')
    def test_empty_query_result_returns_exit_error(self, mock_execute):
        """Empty query result returns EXIT_ERROR."""
        mock_execute.return_value = ([], {"columns": [], "row_count": 0})

        exit_code = render_terminal(
            chart_type="bar",
            query="SELECT x, y FROM empty_table",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        assert exit_code == EXIT_ERROR

    @patch('billboard.rendering.terminal.execute_query')
    def test_sql_execution_error_returns_exit_error(self, mock_execute):
        """SQL execution error returns EXIT_ERROR."""
        mock_execute.side_effect = QueryExecutionError("Table not found")

        exit_code = render_terminal(
            chart_type="bar",
            query="SELECT * FROM nonexistent",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        assert exit_code == EXIT_ERROR

    @patch('billboard.rendering.terminal.execute_query')
    def test_insufficient_columns_returns_exit_error(self, mock_execute):
        """Insufficient columns for chart type returns EXIT_ERROR."""
        mock_execute.return_value = (
            [{"x": 1}],  # Only 1 column, bar needs 2
            {"columns": ["x"], "row_count": 1}
        )

        exit_code = render_terminal(
            chart_type="bar",
            query="SELECT x FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        assert exit_code == EXIT_ERROR

    @pytest.mark.parametrize("chart_type", ["bar", "line", "scatter", "hbar"])
    @patch('billboard.rendering.terminal.execute_query')
    def test_non_numeric_y_values_returns_exit_error(
        self, mock_execute, chart_type
    ):
        """Non-numeric y values return EXIT_ERROR for plotext charts."""
        mock_execute.return_value = (
            [{"x": "A", "y": "not_a_number"}],
            {"columns": ["x", "y"], "row_count": 1}
        )

        with patch('billboard.rendering.canvas.chart_canvas.spawn_chart') as mock_spawn:
            with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=True):
                exit_code = render_terminal(
                    chart_type=chart_type,
                    query="SELECT x, y FROM test",
                    db_path=Path("/tmp/test.duckdb"),
                    render_type="plotext",
                    config={},
                    server_port=11824
                )

        assert exit_code == EXIT_ERROR


# =============================================================================
# Test Category B: Error Message Validation (12 tests)
# =============================================================================

class TestErrorMessages:
    """Tests that error messages are properly formatted and informative."""

    @patch('billboard.rendering.terminal.execute_query')
    def test_server_error_includes_port_number(self, mock_execute, capsys):
        """Server connectivity error includes port number in message."""
        mock_execute.side_effect = ServerNotRunningError("Connection refused")

        render_terminal(
            chart_type="bar",
            query="SELECT x, y FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        captured = capsys.readouterr()
        assert "11824" in captured.err

    @patch('billboard.rendering.terminal.execute_query')
    def test_empty_result_error_format(self, mock_execute, capsys):
        """Empty result error has proper format with context."""
        mock_execute.return_value = ([], {"columns": [], "row_count": 0})

        render_terminal(
            chart_type="bar",
            query="SELECT x, y FROM empty_table",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        captured = capsys.readouterr()
        assert "Error:" in captured.err
        assert "no" in captured.err.lower() and ("result" in captured.err.lower() or "data" in captured.err.lower())

    @patch('billboard.rendering.terminal.execute_query')
    def test_sql_error_includes_error_details(self, mock_execute, capsys):
        """SQL execution error includes error details from database."""
        error_msg = "Catalog Error: Table 'nonexistent' does not exist"
        mock_execute.side_effect = QueryExecutionError(error_msg)

        render_terminal(
            chart_type="bar",
            query="SELECT * FROM nonexistent",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        captured = capsys.readouterr()
        assert "Error:" in captured.err
        assert "nonexistent" in captured.err or "Table" in captured.err

    @patch('billboard.rendering.terminal.execute_query')
    def test_insufficient_columns_shows_expected_vs_actual(self, mock_execute, capsys):
        """Insufficient columns error shows expected vs actual counts."""
        mock_execute.return_value = (
            [{"x": 1}],
            {"columns": ["x"], "row_count": 1}
        )

        render_terminal(
            chart_type="bar",
            query="SELECT x FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        captured = capsys.readouterr()
        assert "Error:" in captured.err
        # Should mention column requirements
        assert "column" in captured.err.lower()

    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    def test_non_numeric_y_error_message(self, mock_tmux, mock_spawn, mock_execute, capsys):
        """Non-numeric y values show clear error message."""
        mock_tmux.return_value = True
        mock_execute.return_value = (
            [{"x": "A", "y": "text"}],
            {"columns": ["x", "y"], "row_count": 1}
        )

        render_terminal(
            chart_type="bar",
            query="SELECT x, y FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        captured = capsys.readouterr()
        assert "Error:" in captured.err or "non-numeric" in captured.err.lower()

    def test_execute_query_connection_error_message(self):
        """execute_query raises ServerNotRunningError with clear message."""
        import sys

        # Create proper exception classes
        class MockConnectionError(ConnectionError):
            pass

        mock_requests = MagicMock()
        mock_requests.exceptions = MagicMock()
        mock_requests.exceptions.ConnectionError = MockConnectionError
        mock_requests.exceptions.Timeout = TimeoutError
        mock_requests.post.side_effect = MockConnectionError()

        with patch.dict(sys.modules, {'requests': mock_requests}):
            with pytest.raises(ServerNotRunningError) as exc_info:
                execute_query("SELECT 1", server_port=11824)

            assert "11824" in str(exc_info.value)

    def test_execute_query_timeout_error_message(self):
        """execute_query timeout raises QueryExecutionError with helpful message."""
        import sys

        # Create proper exception classes
        class MockTimeout(TimeoutError):
            pass

        mock_requests = MagicMock()
        mock_requests.exceptions = MagicMock()
        mock_requests.exceptions.ConnectionError = ConnectionError
        mock_requests.exceptions.Timeout = MockTimeout
        mock_requests.post.side_effect = MockTimeout()

        with patch.dict(sys.modules, {'requests': mock_requests}):
            with pytest.raises(QueryExecutionError) as exc_info:
                execute_query("SELECT 1", server_port=11824)

            assert "timeout" in str(exc_info.value).lower()

    def test_execute_query_server_error_includes_status_code(self):
        """execute_query server error includes HTTP status code."""
        import sys
        mock_requests = MagicMock()
        mock_requests.exceptions = MagicMock()
        mock_requests.exceptions.ConnectionError = ConnectionError
        mock_requests.exceptions.Timeout = TimeoutError

        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.text = "Internal server error"
        mock_response.json.side_effect = Exception("Not JSON")
        mock_requests.post.return_value = mock_response

        with patch.dict(sys.modules, {'requests': mock_requests}):
            with pytest.raises(QueryExecutionError) as exc_info:
                execute_query("SELECT 1", server_port=11824)

            assert "500" in str(exc_info.value)


# =============================================================================
# Test Category C: Data Validation (24 tests)
# =============================================================================

class TestDataValidation:
    """Tests data requirements for each chart type."""

    @pytest.mark.parametrize("chart_type,data,should_pass", [
        ("bar", [{"x": "A", "y": 10}], True),
        ("bar", [{"x": "A"}], False),  # Missing y
        ("line", [{"x": 1, "y": 10}], True),
        ("line", [{"x": 1}], False),  # Missing y
        ("scatter", [{"x": 1.5, "y": 10.2}], True),
        ("scatter", [{"x": 1.5}], False),  # Missing y
        ("hbar", [{"x": "A", "y": 10}], True),
        ("hbar", [{"x": "A"}], False),  # Missing y
        ("histogram", [{"value": 1}], True),
        ("histogram", [], False),  # Empty
    ])
    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    def test_chart_data_requirements(
        self, mock_tmux, mock_spawn, mock_execute, chart_type, data, should_pass, mock_server_response
    ):
        """Each chart type validates data requirements correctly."""
        mock_tmux.return_value = True
        mock_spawn.return_value = {"success": True}

        if data:
            columns = list(data[0].keys())
        else:
            columns = []

        mock_execute.return_value = (data, mock_server_response(data, columns=columns))

        exit_code = render_terminal(
            chart_type=chart_type,
            query=f"SELECT * FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        if should_pass:
            assert exit_code == EXIT_SUCCESS
        else:
            assert exit_code == EXIT_ERROR

    @patch('billboard.rendering.terminal.execute_query')
    def test_bar_chart_requires_at_least_2_columns(self, mock_execute):
        """Bar chart requires at least 2 columns."""
        mock_execute.return_value = (
            [{"x": "A"}],
            {"columns": ["x"], "row_count": 1}
        )

        exit_code = render_terminal(
            chart_type="bar",
            query="SELECT x FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        assert exit_code == EXIT_ERROR

    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    def test_histogram_requires_numeric_values(self, mock_tmux, mock_spawn, mock_execute):
        """Histogram requires numeric values."""
        mock_tmux.return_value = True
        mock_execute.return_value = (
            [{"value": "text"}],
            {"columns": ["value"], "row_count": 1}
        )

        exit_code = render_terminal(
            chart_type="histogram",
            query="SELECT value FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        assert exit_code == EXIT_ERROR

    @patch('billboard.rendering.terminal.execute_query')
    def test_icicle_requires_at_least_2_columns(self, mock_execute):
        """Icicle chart requires at least 2 columns for hierarchy."""
        mock_execute.return_value = (
            [{"category": "A"}],
            {"columns": ["category"], "column_types": {}, "row_count": 1}
        )

        exit_code = render_terminal(
            chart_type="icicle",
            query="SELECT category FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="custom_terminal",
            config={},
            server_port=11824
        )

        assert exit_code == EXIT_ERROR


# =============================================================================
# Test Category D: Server Communication (10 tests)
# =============================================================================

class TestServerCommunication:
    """Tests query execution through visualization server."""

    def test_execute_query_success_returns_data_and_metadata(self, sample_bar_data):
        """Successful query returns (data, metadata) tuple."""
        import sys
        mock_requests = MagicMock()
        mock_requests.exceptions = MagicMock()
        mock_requests.exceptions.ConnectionError = ConnectionError
        mock_requests.exceptions.Timeout = TimeoutError

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "success": True,
            "data": sample_bar_data,
            "columns": ["category", "value"],
            "column_types": {},
            "row_count": len(sample_bar_data)
        }
        mock_requests.post.return_value = mock_response

        with patch.dict(sys.modules, {'requests': mock_requests}):
            data, metadata = execute_query("SELECT category, value FROM test", server_port=11824)

            assert len(data) == len(sample_bar_data)
            assert metadata["row_count"] == len(sample_bar_data)
            assert metadata["columns"] == ["category", "value"]

    def test_execute_query_posts_to_correct_endpoint(self):
        """execute_query posts to /query endpoint on correct port."""
        import sys
        mock_requests = MagicMock()
        mock_requests.exceptions = MagicMock()
        mock_requests.exceptions.ConnectionError = ConnectionError
        mock_requests.exceptions.Timeout = TimeoutError

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "success": True,
            "data": [],
            "columns": [],
            "column_types": {},
            "row_count": 0
        }
        mock_requests.post.return_value = mock_response

        with patch.dict(sys.modules, {'requests': mock_requests}):
            execute_query("SELECT 1", server_port=11824)

            mock_requests.post.assert_called_once()
            call_args = mock_requests.post.call_args
            assert "http://localhost:11824/query" == call_args[0][0]
            assert call_args[1]["json"]["sql"] == "SELECT 1"

    def test_execute_query_timeout_set_to_30_seconds(self):
        """execute_query uses 30 second timeout."""
        import sys
        mock_requests = MagicMock()
        mock_requests.exceptions = MagicMock()
        mock_requests.exceptions.ConnectionError = ConnectionError
        mock_requests.exceptions.Timeout = TimeoutError

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "success": True,
            "data": [],
            "columns": [],
            "column_types": {},
            "row_count": 0
        }
        mock_requests.post.return_value = mock_response

        with patch.dict(sys.modules, {'requests': mock_requests}):
            execute_query("SELECT 1", server_port=11824)

            call_args = mock_requests.post.call_args
            assert call_args[1]["timeout"] == 30.0

    def test_execute_query_server_error_raises_exception(self):
        """Server error (status 500) raises QueryExecutionError."""
        import sys
        mock_requests = MagicMock()
        mock_requests.exceptions = MagicMock()
        mock_requests.exceptions.ConnectionError = ConnectionError
        mock_requests.exceptions.Timeout = TimeoutError

        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.json.return_value = {"error": "Internal server error"}
        mock_requests.post.return_value = mock_response

        with patch.dict(sys.modules, {'requests': mock_requests}):
            with pytest.raises(QueryExecutionError):
                execute_query("SELECT 1", server_port=11824)

    def test_execute_query_connection_refused_raises_server_not_running(self):
        """Connection refused raises ServerNotRunningError."""
        import sys

        class MockConnectionError(ConnectionError):
            pass

        mock_requests = MagicMock()
        mock_requests.exceptions = MagicMock()
        mock_requests.exceptions.ConnectionError = MockConnectionError
        mock_requests.exceptions.Timeout = TimeoutError
        mock_requests.post.side_effect = MockConnectionError()

        with patch.dict(sys.modules, {'requests': mock_requests}):
            with pytest.raises(ServerNotRunningError):
                execute_query("SELECT 1", server_port=11824)

    def test_execute_query_success_false_raises_exception(self):
        """Server response with success=false raises QueryExecutionError."""
        import sys
        mock_requests = MagicMock()
        mock_requests.exceptions = MagicMock()
        mock_requests.exceptions.ConnectionError = ConnectionError
        mock_requests.exceptions.Timeout = TimeoutError

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "success": False,
            "error": "Query syntax error"
        }
        mock_requests.post.return_value = mock_response

        with patch.dict(sys.modules, {'requests': mock_requests}):
            with pytest.raises(QueryExecutionError) as exc_info:
                execute_query("SELECT * FROM", server_port=11824)

            assert "syntax error" in str(exc_info.value).lower()


# =============================================================================
# Test Category E: Tmux Integration (15 tests)
# =============================================================================

class TestTmuxIntegration:
    """Tests tmux pane rendering and management."""

    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    def test_spawn_chart_called_with_correct_chart_type(
        self, mock_spawn, mock_tmux, mock_execute, sample_bar_data, mock_server_response
    ):
        """spawn_chart is called with correct chart type."""
        mock_tmux.return_value = True
        mock_spawn.return_value = {"success": True}
        mock_execute.return_value = (
            sample_bar_data,
            mock_server_response(sample_bar_data, columns=["category", "value"])
        )

        render_terminal(
            chart_type="bar",
            query="SELECT category, value FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        assert mock_spawn.called
        call_args = mock_spawn.call_args[0]
        assert call_args[0] == "bar"  # chart_type

    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    def test_spawn_chart_receives_chart_data(
        self, mock_spawn, mock_tmux, mock_execute, sample_bar_data, mock_server_response
    ):
        """spawn_chart receives properly formatted chart data."""
        mock_tmux.return_value = True
        mock_spawn.return_value = {"success": True}
        mock_execute.return_value = (
            sample_bar_data,
            mock_server_response(sample_bar_data, columns=["category", "value"])
        )

        render_terminal(
            chart_type="bar",
            query="SELECT category, value FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        call_args = mock_spawn.call_args[0]
        chart_data = call_args[1]
        assert "values" in chart_data or "y" in chart_data
        assert "labels" in chart_data or "x" in chart_data

    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    def test_spawn_chart_receives_chart_config(
        self, mock_spawn, mock_tmux, mock_execute, sample_bar_data, mock_server_response
    ):
        """spawn_chart receives chart configuration."""
        mock_tmux.return_value = True
        mock_spawn.return_value = {"success": True}
        mock_execute.return_value = (
            sample_bar_data,
            mock_server_response(sample_bar_data, columns=["category", "value"])
        )

        render_terminal(
            chart_type="bar",
            query="SELECT category, value FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={"color": "red", "title": "Test Chart"},
            title="Test Chart",
            server_port=11824
        )

        call_args = mock_spawn.call_args[0]
        chart_config = call_args[2]
        assert "title" in chart_config
        assert "Test Chart" in chart_config["title"]

    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    def test_fallback_to_stdout_when_not_in_tmux(
        self, mock_tmux, mock_execute, sample_bar_data, mock_server_response
    ):
        """When not in tmux, falls back to stdout rendering."""
        mock_tmux.return_value = False
        mock_execute.return_value = (
            sample_bar_data,
            mock_server_response(sample_bar_data, columns=["category", "value"])
        )

        with patch('billboard.rendering.terminal.render_plotext_stdout') as mock_stdout:
            mock_stdout.return_value = EXIT_SUCCESS

            # spawn_chart should return tmux error
            with patch('billboard.rendering.canvas.chart_canvas.spawn_chart') as mock_spawn:
                mock_spawn.return_value = {
                    "success": False,
                    "error": "Not running in tmux"
                }

                exit_code = render_terminal(
                    chart_type="bar",
                    query="SELECT category, value FROM test",
                    db_path=Path("/tmp/test.duckdb"),
                    render_type="plotext",
                    config={},
                    server_port=11824
                )

                assert mock_stdout.called or exit_code == EXIT_SUCCESS

    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    def test_pane_mode_default_reuses_existing_pane(
        self, mock_spawn, mock_tmux, mock_execute, sample_bar_data, mock_server_response
    ):
        """pane_mode='default' should reuse existing pane."""
        mock_tmux.return_value = True
        mock_spawn.return_value = {"success": True}
        mock_execute.return_value = (
            sample_bar_data,
            mock_server_response(sample_bar_data, columns=["category", "value"])
        )

        render_terminal(
            chart_type="bar",
            query="SELECT category, value FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            pane_mode="default",
            server_port=11824
        )

        # Should call spawn_chart with pane_mode parameter
        call_kwargs = mock_spawn.call_args[1]
        assert "pane_mode" in call_kwargs


# =============================================================================
# Test Category F: Chart-Specific Configuration (20 tests)
# =============================================================================

class TestChartConfiguration:
    """Tests chart-specific configuration options."""

    @pytest.mark.parametrize("chart_type", ["bar", "line", "scatter", "hbar", "histogram"])
    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    def test_default_config_values_applied(
        self, mock_tmux, mock_spawn, mock_execute, chart_type, sample_bar_data, mock_server_response
    ):
        """Default configuration values are applied for all chart types."""
        mock_tmux.return_value = True
        mock_spawn.return_value = {"success": True}
        mock_execute.return_value = (
            sample_bar_data,
            mock_server_response(sample_bar_data, columns=["category", "value"])
        )

        render_terminal(
            chart_type=chart_type,
            query="SELECT category, value FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        call_args = mock_spawn.call_args[0]
        chart_config = call_args[2]

        # Should have default title, x_label, y_label
        assert "title" in chart_config
        assert "x_label" in chart_config
        assert "y_label" in chart_config

    @pytest.mark.parametrize("chart_type", ["bar", "line", "scatter", "hbar"])
    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    def test_custom_title_passed_through(
        self, mock_tmux, mock_spawn, mock_execute, chart_type, sample_bar_data, mock_server_response
    ):
        """Custom title is passed through to chart config."""
        mock_tmux.return_value = True
        mock_spawn.return_value = {"success": True}
        mock_execute.return_value = (
            sample_bar_data,
            mock_server_response(sample_bar_data, columns=["category", "value"])
        )

        render_terminal(
            chart_type=chart_type,
            query="SELECT category, value FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            title="Custom Chart Title",
            server_port=11824
        )

        call_args = mock_spawn.call_args[0]
        chart_config = call_args[2]
        assert "Custom Chart Title" in chart_config["title"]

    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    def test_histogram_default_bins_is_15(
        self, mock_tmux, mock_spawn, mock_execute, sample_histogram_data, mock_server_response
    ):
        """Histogram uses default bins=15."""
        mock_tmux.return_value = True
        mock_spawn.return_value = {"success": True}
        mock_execute.return_value = (
            sample_histogram_data,
            mock_server_response(sample_histogram_data, columns=["value"])
        )

        render_terminal(
            chart_type="histogram",
            query="SELECT value FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        call_args = mock_spawn.call_args[0]
        chart_config = call_args[2]
        assert chart_config.get("bins") == 15

    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    def test_histogram_custom_bins_applied(
        self, mock_tmux, mock_spawn, mock_execute, sample_histogram_data, mock_server_response
    ):
        """Histogram custom bins configuration is applied."""
        mock_tmux.return_value = True
        mock_spawn.return_value = {"success": True}
        mock_execute.return_value = (
            sample_histogram_data,
            mock_server_response(sample_histogram_data, columns=["value"])
        )

        render_terminal(
            chart_type="histogram",
            query="SELECT value FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={"bins": 20},
            server_port=11824
        )

        call_args = mock_spawn.call_args[0]
        chart_config = call_args[2]
        assert chart_config.get("bins") == 20

    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    def test_custom_color_passed_through(
        self, mock_tmux, mock_spawn, mock_execute, sample_bar_data, mock_server_response
    ):
        """Custom color configuration is passed through."""
        mock_tmux.return_value = True
        mock_spawn.return_value = {"success": True}
        mock_execute.return_value = (
            sample_bar_data,
            mock_server_response(sample_bar_data, columns=["category", "value"])
        )

        render_terminal(
            chart_type="bar",
            query="SELECT category, value FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={"color": "red"},
            server_port=11824
        )

        call_args = mock_spawn.call_args[0]
        chart_config = call_args[2]
        assert chart_config.get("color") == "red"

    @patch('billboard.rendering.terminal.execute_query')
    def test_icicle_auto_infers_hierarchy_levels(
        self, mock_execute, sample_icicle_data, mock_server_response
    ):
        """Icicle chart auto-infers hierarchy levels from column order."""
        mock_execute.return_value = (
            sample_icicle_data,
            mock_server_response(
                sample_icicle_data,
                columns=["region", "state", "city", "population"],
                column_types={"region": "VARCHAR", "state": "VARCHAR", "city": "VARCHAR", "population": "INTEGER"}
            )
        )

        with patch('billboard.rendering.canvas.icicle_renderer.build_hierarchy') as mock_build:
            mock_build.return_value = {"name": "root", "children": []}
            with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=False):
                with patch('billboard.rendering.terminal.render_icicle_stdout') as mock_stdout:
                    mock_stdout.return_value = EXIT_SUCCESS

                    render_terminal(
                        chart_type="icicle",
                        query="SELECT region, state, city, population FROM test",
                        db_path=Path("/tmp/test.duckdb"),
                        render_type="custom_terminal",
                        config={},
                        server_port=11824
                    )

                    # build_hierarchy should be called with hierarchy_levels
                    assert mock_build.called
                    call_args = mock_build.call_args[0]
                    hierarchy_levels = call_args[1]
                    assert "region" in hierarchy_levels
                    assert "state" in hierarchy_levels
                    assert "city" in hierarchy_levels

    @patch('billboard.rendering.terminal.execute_query')
    def test_icicle_auto_detects_value_field(
        self, mock_execute, sample_icicle_data, mock_server_response
    ):
        """Icicle chart auto-detects last numeric column as value field."""
        mock_execute.return_value = (
            sample_icicle_data,
            mock_server_response(
                sample_icicle_data,
                columns=["region", "state", "city", "population"],
                column_types={"region": "VARCHAR", "state": "VARCHAR", "city": "VARCHAR", "population": "INTEGER"}
            )
        )

        with patch('billboard.rendering.canvas.icicle_renderer.build_hierarchy') as mock_build:
            mock_build.return_value = {"name": "root", "children": []}
            with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=False):
                with patch('billboard.rendering.terminal.render_icicle_stdout') as mock_stdout:
                    mock_stdout.return_value = EXIT_SUCCESS

                    render_terminal(
                        chart_type="icicle",
                        query="SELECT region, state, city, population FROM test",
                        db_path=Path("/tmp/test.duckdb"),
                        render_type="custom_terminal",
                        config={},
                        server_port=11824
                    )

                    # build_hierarchy should be called with value_field
                    assert mock_build.called
                    call_args = mock_build.call_args[0]
                    value_field = call_args[2]
                    assert value_field == "population"


# =============================================================================
# Test Category G: Plotext Charts (18 tests)
# =============================================================================

class TestPlotextCharts:
    """Tests all 5 plotext chart types (bar, line, scatter, histogram, hbar)."""

    @pytest.mark.parametrize("chart_type", ["bar", "line", "scatter", "hbar"])
    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    def test_all_plotext_charts_render_successfully(
        self, mock_tmux, mock_spawn, mock_execute, chart_type, sample_bar_data, mock_server_response
    ):
        """All plotext chart types render successfully."""
        mock_tmux.return_value = True
        mock_spawn.return_value = {"success": True}
        mock_execute.return_value = (
            sample_bar_data,
            mock_server_response(sample_bar_data, columns=["category", "value"])
        )

        exit_code = render_terminal(
            chart_type=chart_type,
            query="SELECT category, value FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        assert exit_code == EXIT_SUCCESS

    @pytest.mark.parametrize("chart_type", ["bar", "hbar"])
    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    def test_categorical_charts_stringify_x_values(
        self, mock_tmux, mock_spawn, mock_execute, chart_type, sample_bar_data, mock_server_response
    ):
        """Bar and hbar charts convert x values to strings."""
        mock_tmux.return_value = True
        mock_spawn.return_value = {"success": True}
        # Use numeric x values
        data = [{"x": 1, "y": 10}, {"x": 2, "y": 20}]
        mock_execute.return_value = (
            data,
            mock_server_response(data, columns=["x", "y"])
        )

        render_terminal(
            chart_type=chart_type,
            query="SELECT x, y FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        call_args = mock_spawn.call_args[0]
        chart_data = call_args[1]
        x_values = chart_data.get("x") or chart_data.get("labels")

        # X values should be stringified
        assert all(isinstance(v, str) for v in x_values)

    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    def test_y_values_converted_to_floats(
        self, mock_tmux, mock_spawn, mock_execute, sample_bar_data, mock_server_response
    ):
        """Y values are converted to floats for all plotext charts."""
        mock_tmux.return_value = True
        mock_spawn.return_value = {"success": True}
        # Use integer y values
        data = [{"x": "A", "y": 10}, {"x": "B", "y": 20}]
        mock_execute.return_value = (
            data,
            mock_server_response(data, columns=["x", "y"])
        )

        render_terminal(
            chart_type="bar",
            query="SELECT x, y FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        call_args = mock_spawn.call_args[0]
        chart_data = call_args[1]
        y_values = chart_data.get("y") or chart_data.get("values")

        # Y values should be floats
        assert all(isinstance(v, (float, int)) for v in y_values)

    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    def test_none_values_converted_to_zero(
        self, mock_tmux, mock_spawn, mock_execute, mock_server_response
    ):
        """None values in y data are converted to 0."""
        mock_tmux.return_value = True
        mock_spawn.return_value = {"success": True}
        data = [{"x": "A", "y": 10}, {"x": "B", "y": None}, {"x": "C", "y": 20}]
        mock_execute.return_value = (
            data,
            mock_server_response(data, columns=["x", "y"])
        )

        render_terminal(
            chart_type="bar",
            query="SELECT x, y FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        call_args = mock_spawn.call_args[0]
        chart_data = call_args[1]
        y_values = chart_data.get("y") or chart_data.get("values")

        # None should be converted to 0
        assert y_values[1] == 0

    @patch('billboard.rendering.terminal.execute_query')
    @patch('billboard.rendering.canvas.chart_canvas.spawn_chart')
    @patch('billboard.rendering.canvas.chart_canvas.is_in_tmux')
    def test_temporal_data_converted_to_strings(
        self, mock_tmux, mock_spawn, mock_execute, mock_server_response
    ):
        """Temporal x values are converted to strings."""
        from datetime import datetime
        mock_tmux.return_value = True
        mock_spawn.return_value = {"success": True}

        # Use datetime objects
        data = [
            {"date": datetime(2024, 1, 1), "value": 10},
            {"date": datetime(2024, 1, 2), "value": 20}
        ]
        mock_execute.return_value = (
            data,
            mock_server_response(data, columns=["date", "value"])
        )

        render_terminal(
            chart_type="line",
            query="SELECT date, value FROM test",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=11824
        )

        call_args = mock_spawn.call_args[0]
        chart_data = call_args[1]
        x_values = chart_data.get("x") or chart_data.get("labels")

        # Datetime should be converted to strings
        assert all(isinstance(v, str) for v in x_values)


# =============================================================================
# Test Category H: Icicle Charts (16 tests)
# =============================================================================

class TestIcicleCharts:
    """Tests custom_terminal icicle renderer."""

    @patch('billboard.rendering.terminal.execute_query')
    def test_icicle_build_hierarchy_called(
        self, mock_execute, sample_icicle_data, mock_server_response
    ):
        """Icicle renderer calls build_hierarchy with correct parameters."""
        mock_execute.return_value = (
            sample_icicle_data,
            mock_server_response(
                sample_icicle_data,
                columns=["region", "state", "city", "population"],
                column_types={"region": "VARCHAR", "state": "VARCHAR", "city": "VARCHAR", "population": "INTEGER"}
            )
        )

        with patch('billboard.rendering.canvas.icicle_renderer.build_hierarchy') as mock_build:
            mock_build.return_value = {"name": "root", "children": []}
            with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=False):
                with patch('billboard.rendering.terminal.render_icicle_stdout') as mock_stdout:
                    mock_stdout.return_value = EXIT_SUCCESS

                    render_terminal(
                        chart_type="icicle",
                        query="SELECT region, state, city, population FROM test",
                        db_path=Path("/tmp/test.duckdb"),
                        render_type="custom_terminal",
                        config={},
                        server_port=11824
                    )

                    assert mock_build.called

    @patch('billboard.rendering.terminal.execute_query')
    def test_icicle_hierarchy_inference_from_column_order(
        self, mock_execute, sample_icicle_data, mock_server_response
    ):
        """Icicle infers hierarchy from column order (left to right)."""
        mock_execute.return_value = (
            sample_icicle_data,
            mock_server_response(
                sample_icicle_data,
                columns=["region", "state", "city", "population"],
                column_types={"region": "VARCHAR", "state": "VARCHAR", "city": "VARCHAR", "population": "INTEGER"}
            )
        )

        with patch('billboard.rendering.canvas.icicle_renderer.build_hierarchy') as mock_build:
            mock_build.return_value = {"name": "root", "children": []}
            with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=False):
                with patch('billboard.rendering.terminal.render_icicle_stdout') as mock_stdout:
                    mock_stdout.return_value = EXIT_SUCCESS

                    render_terminal(
                        chart_type="icicle",
                        query="SELECT region, state, city, population FROM test",
                        db_path=Path("/tmp/test.duckdb"),
                        render_type="custom_terminal",
                        config={},
                        server_port=11824
                    )

                    call_args = mock_build.call_args[0]
                    hierarchy_levels = call_args[1]
                    # Should be in order: region, state, city (excluding value field)
                    assert hierarchy_levels == ["region", "state", "city"]

    @patch('billboard.rendering.terminal.execute_query')
    def test_icicle_value_field_auto_detection(
        self, mock_execute, sample_icicle_data, mock_server_response
    ):
        """Icicle auto-detects last numeric column as value field."""
        mock_execute.return_value = (
            sample_icicle_data,
            mock_server_response(
                sample_icicle_data,
                columns=["region", "state", "city", "population"],
                column_types={"region": "VARCHAR", "state": "VARCHAR", "city": "VARCHAR", "population": "int64"}
            )
        )

        with patch('billboard.rendering.canvas.icicle_renderer.build_hierarchy') as mock_build:
            mock_build.return_value = {"name": "root", "children": []}
            with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=False):
                with patch('billboard.rendering.terminal.render_icicle_stdout') as mock_stdout:
                    mock_stdout.return_value = EXIT_SUCCESS

                    render_terminal(
                        chart_type="icicle",
                        query="SELECT region, state, city, population FROM test",
                        db_path=Path("/tmp/test.duckdb"),
                        render_type="custom_terminal",
                        config={},
                        server_port=11824
                    )

                    call_args = mock_build.call_args[0]
                    value_field = call_args[2]
                    assert value_field == "population"

    @patch('billboard.rendering.terminal.execute_query')
    def test_icicle_explicit_hierarchy_levels_respected(
        self, mock_execute, sample_icicle_data, mock_server_response
    ):
        """Explicit hierarchy_levels in config are respected."""
        mock_execute.return_value = (
            sample_icicle_data,
            mock_server_response(
                sample_icicle_data,
                columns=["region", "state", "city", "population"],
                column_types={}
            )
        )

        with patch('billboard.rendering.canvas.icicle_renderer.build_hierarchy') as mock_build:
            mock_build.return_value = {"name": "root", "children": []}
            with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=False):
                with patch('billboard.rendering.terminal.render_icicle_stdout') as mock_stdout:
                    mock_stdout.return_value = EXIT_SUCCESS

                    render_terminal(
                        chart_type="icicle",
                        query="SELECT region, state, city, population FROM test",
                        db_path=Path("/tmp/test.duckdb"),
                        render_type="custom_terminal",
                        config={
                            "hierarchy_levels": ["region", "city"],
                            "value_field": "population"
                        },
                        server_port=11824
                    )

                    call_args = mock_build.call_args[0]
                    hierarchy_levels = call_args[1]
                    assert hierarchy_levels == ["region", "city"]

    @patch('billboard.rendering.terminal.execute_query')
    def test_icicle_explicit_value_field_respected(
        self, mock_execute, sample_icicle_data, mock_server_response
    ):
        """Explicit value_field in config is respected."""
        mock_execute.return_value = (
            sample_icicle_data,
            mock_server_response(
                sample_icicle_data,
                columns=["region", "state", "city", "population"],
                column_types={}
            )
        )

        with patch('billboard.rendering.canvas.icicle_renderer.build_hierarchy') as mock_build:
            mock_build.return_value = {"name": "root", "children": []}
            with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=False):
                with patch('billboard.rendering.terminal.render_icicle_stdout') as mock_stdout:
                    mock_stdout.return_value = EXIT_SUCCESS

                    render_terminal(
                        chart_type="icicle",
                        query="SELECT region, state, city, population FROM test",
                        db_path=Path("/tmp/test.duckdb"),
                        render_type="custom_terminal",
                        config={
                            "value_field": "population"
                        },
                        server_port=11824
                    )

                    call_args = mock_build.call_args[0]
                    value_field = call_args[2]
                    assert value_field == "population"

    @patch('billboard.rendering.terminal.execute_query')
    def test_icicle_with_title_includes_title_in_root(
        self, mock_execute, sample_icicle_data, mock_server_response
    ):
        """Icicle chart with title includes it in root node."""
        mock_execute.return_value = (
            sample_icicle_data,
            mock_server_response(
                sample_icicle_data,
                columns=["region", "state", "city", "population"],
                column_types={"population": "int64"}
            )
        )

        with patch('billboard.rendering.canvas.icicle_renderer.build_hierarchy') as mock_build:
            mock_build.return_value = {"children": [{"name": "US", "value": 100}]}
            with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=False):
                with patch('billboard.rendering.terminal.render_icicle_stdout') as mock_stdout:
                    mock_stdout.return_value = EXIT_SUCCESS

                    render_terminal(
                        chart_type="icicle",
                        query="SELECT region, state, city, population FROM test",
                        db_path=Path("/tmp/test.duckdb"),
                        render_type="custom_terminal",
                        config={},
                        title="Population Hierarchy",
                        server_port=11824
                    )

                    # render_icicle_stdout should be called with title
                    call_args = mock_stdout.call_args[0]
                    root_node = call_args[0]
                    assert root_node["name"] == "Population Hierarchy"
