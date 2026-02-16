"""
Integration tests for terminal chart rendering (real server/subprocess).

Tests complete flow with real visualization server and HTTP requests.
Slower execution - marked with @pytest.mark.integration.

Total: ~25 tests
Execution time: 30-60 seconds
"""

import pytest
import requests
import time
from pathlib import Path
from unittest.mock import patch

from billboard.constants import EXIT_SUCCESS, EXIT_ERROR, DEFAULT_SERVER_PORT
from billboard.rendering.terminal import render_terminal, execute_query


# =============================================================================
# Test Class A: Real Server Execution (10 tests)
# =============================================================================

@pytest.mark.integration
class TestRealServerExecution:
    """Tests using real visualization server with HTTP requests."""

    def test_server_starts_and_responds(self, visualization_server):
        """Visualization server starts and responds to health checks."""
        response = requests.get(f"{visualization_server}/health", timeout=5)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"

    def test_execute_query_with_real_server(self, visualization_server):
        """execute_query works with real server."""
        # Execute query with inline VALUES
        data, metadata = execute_query(
            "SELECT * FROM (VALUES ('A', 10), ('B', 20), ('C', 15)) AS t(category, value)",
            server_port=DEFAULT_SERVER_PORT
        )

        assert len(data) == 3
        assert metadata["row_count"] == 3
        assert metadata["columns"] == ["category", "value"]

    @pytest.mark.parametrize("chart_type", ["bar", "line", "scatter", "hbar"])
    def test_plotext_charts_with_real_server(self, visualization_server, chart_type):
        """Plotext charts render successfully with real server."""
        # Mock tmux to avoid creating actual panes
        with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=True):
            with patch('billboard.rendering.canvas.chart_canvas.spawn_chart') as mock_spawn:
                mock_spawn.return_value = {"success": True}

                exit_code = render_terminal(
                    chart_type=chart_type,
                    query="SELECT * FROM (VALUES ('A', 10), ('B', 20), ('C', 15)) AS t(category, value)",
                    db_path=Path("/tmp/test.duckdb"),
                    render_type="plotext",
                    config={},
                    server_port=DEFAULT_SERVER_PORT
                )

                assert exit_code == EXIT_SUCCESS

    def test_histogram_with_real_server(self, visualization_server):
        """Histogram renders successfully with real server."""
        # Mock tmux
        with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=True):
            with patch('billboard.rendering.canvas.chart_canvas.spawn_chart') as mock_spawn:
                mock_spawn.return_value = {"success": True}

                exit_code = render_terminal(
                    chart_type="histogram",
                    query="SELECT * FROM (VALUES (1), (2), (2), (3), (3), (3), (4), (5)) AS t(value)",
                    db_path=Path("/tmp/test.duckdb"),
                    render_type="plotext",
                    config={},
                    server_port=DEFAULT_SERVER_PORT
                )

                assert exit_code == EXIT_SUCCESS

    def test_icicle_with_real_server(self, visualization_server):
        """Icicle chart renders successfully with real server."""
        # Mock tmux and icicle rendering
        with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=False):
            with patch('billboard.rendering.terminal.render_icicle_stdout') as mock_stdout:
                mock_stdout.return_value = EXIT_SUCCESS

                exit_code = render_terminal(
                    chart_type="icicle",
                    query="SELECT * FROM (VALUES ('US', 'CA', 'SF', 800000), ('US', 'CA', 'LA', 4000000), ('US', 'NY', 'NYC', 8000000)) AS t(region, state, city, population)",
                    db_path=Path("/tmp/test.duckdb"),
                    render_type="custom_terminal",
                    config={},
                    server_port=DEFAULT_SERVER_PORT
                )

                assert exit_code == EXIT_SUCCESS

    def test_empty_result_with_real_server(self, visualization_server):
        """Empty query result returns EXIT_ERROR with real server."""
        exit_code = render_terminal(
            chart_type="bar",
            query="SELECT * FROM (VALUES ('A', 10)) AS t(category, value) WHERE 1=0",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=DEFAULT_SERVER_PORT
        )

        assert exit_code == EXIT_ERROR

    def test_sql_error_with_real_server(self, visualization_server):
        """SQL execution error returns EXIT_ERROR with real server."""
        exit_code = render_terminal(
            chart_type="bar",
            query="SELECT * FROM nonexistent_table_xyz",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=DEFAULT_SERVER_PORT
        )

        assert exit_code == EXIT_ERROR

    def test_custom_config_with_real_server(self, visualization_server):
        """Custom configuration is applied with real server."""
        # Mock tmux
        with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=True):
            with patch('billboard.rendering.canvas.chart_canvas.spawn_chart') as mock_spawn:
                mock_spawn.return_value = {"success": True}

                exit_code = render_terminal(
                    chart_type="bar",
                    query="SELECT * FROM (VALUES ('A', 10), ('B', 20)) AS t(x, y)",
                    db_path=Path("/tmp/test.duckdb"),
                    render_type="plotext",
                    config={"color": "red", "bins": 20},
                    title="Custom Title",
                    server_port=DEFAULT_SERVER_PORT
                )

                assert exit_code == EXIT_SUCCESS
                # Verify config was passed
                call_args = mock_spawn.call_args[0]
                chart_config = call_args[2]
                assert "Custom Title" in chart_config["title"]



# =============================================================================
# Test Class B: End-to-End Flow (6 tests - simplified)
# =============================================================================

@pytest.mark.integration
class TestEndToEndFlow:
    """Tests complete end-to-end flow from query to rendering."""

    def test_bar_chart_complete_flow(self, visualization_server):
        """Complete flow: query → data → validation → render for bar chart."""
        with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=True):
            with patch('billboard.rendering.canvas.chart_canvas.spawn_chart') as mock_spawn:
                mock_spawn.return_value = {"success": True}

                exit_code = render_terminal(
                    chart_type="bar",
                    query="SELECT * FROM (VALUES ('Manhattan', 450), ('Brooklyn', 380), ('Queens', 220)) AS t(borough, permits)",
                    db_path=Path("/tmp/test.duckdb"),
                    render_type="plotext",
                    config={"color": "blue"},
                    title="Film Permits by Borough",
                    server_port=DEFAULT_SERVER_PORT
                )

                assert exit_code == EXIT_SUCCESS
                assert mock_spawn.called

    def test_line_chart_with_dates(self, visualization_server):
        """Line chart with date data."""
        with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=True):
            with patch('billboard.rendering.canvas.chart_canvas.spawn_chart') as mock_spawn:
                mock_spawn.return_value = {"success": True}

                exit_code = render_terminal(
                    chart_type="line",
                    query="SELECT DATE '2024-01-01' + INTERVAL (n) DAY as date, 10 + n as value FROM generate_series(0, 4) as t(n)",
                    db_path=Path("/tmp/test.duckdb"),
                    render_type="plotext",
                    config={},
                    server_port=DEFAULT_SERVER_PORT
                )

                assert exit_code == EXIT_SUCCESS

    def test_scatter_chart_with_floats(self, visualization_server):
        """Scatter chart handles float data correctly."""
        with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=True):
            with patch('billboard.rendering.canvas.chart_canvas.spawn_chart') as mock_spawn:
                mock_spawn.return_value = {"success": True}

                exit_code = render_terminal(
                    chart_type="scatter",
                    query="SELECT n * 1.5 as x, 10.0 + n * 2.3 as y FROM generate_series(1, 10) as t(n)",
                    db_path=Path("/tmp/test.duckdb"),
                    render_type="plotext",
                    config={},
                    server_port=DEFAULT_SERVER_PORT
                )

                assert exit_code == EXIT_SUCCESS

    def test_histogram_with_values(self, visualization_server):
        """Histogram with generated values."""
        with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=True):
            with patch('billboard.rendering.canvas.chart_canvas.spawn_chart') as mock_spawn:
                mock_spawn.return_value = {"success": True}

                exit_code = render_terminal(
                    chart_type="histogram",
                    query="SELECT (n % 30) + 10 as value FROM generate_series(1, 100) as t(n)",
                    db_path=Path("/tmp/test.duckdb"),
                    render_type="plotext",
                    config={"bins": 10},
                    server_port=DEFAULT_SERVER_PORT
                )

                assert exit_code == EXIT_SUCCESS

    def test_query_with_null_values(self, visualization_server):
        """Charts handle NULL values correctly."""
        with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=True):
            with patch('billboard.rendering.canvas.chart_canvas.spawn_chart') as mock_spawn:
                mock_spawn.return_value = {"success": True}

                exit_code = render_terminal(
                    chart_type="bar",
                    query="SELECT * FROM (VALUES ('A', 10), ('B', NULL), ('C', 20)) AS t(category, value)",
                    db_path=Path("/tmp/test.duckdb"),
                    render_type="plotext",
                    config={},
                    server_port=DEFAULT_SERVER_PORT
                )

                assert exit_code == EXIT_SUCCESS

    def test_icicle_with_hierarchy(self, visualization_server):
        """Icicle chart with hierarchical data."""
        with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=False):
            with patch('billboard.rendering.terminal.render_icicle_stdout') as mock_stdout:
                mock_stdout.return_value = EXIT_SUCCESS

                exit_code = render_terminal(
                    chart_type="icicle",
                    query="SELECT * FROM (VALUES ('North America', 'USA', 'NY', 8000000), ('North America', 'USA', 'LA', 4000000), ('Europe', 'UK', 'London', 9000000)) AS t(region, country, city, population)",
                    db_path=Path("/tmp/test.duckdb"),
                    render_type="custom_terminal",
                    config={},
                    title="World Population",
                    server_port=DEFAULT_SERVER_PORT
                )

                assert exit_code == EXIT_SUCCESS


# =============================================================================
# Test Class C: Error Handling (5 tests)
# =============================================================================

@pytest.mark.integration
class TestErrorHandling:
    """Tests error handling with real server."""

    def test_malformed_query_error(self, visualization_server):
        """Malformed SQL query returns clear error."""
        exit_code = render_terminal(
            chart_type="bar",
            query="SELECT * FROM WHERE",  # Malformed
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=DEFAULT_SERVER_PORT
        )

        assert exit_code == EXIT_ERROR

    def test_insufficient_columns_error_with_real_data(self, visualization_server):
        """Insufficient columns error with real server data."""
        exit_code = render_terminal(
            chart_type="bar",  # Requires 2 columns
            query="SELECT n as id FROM generate_series(1, 10) as t(n)",
            db_path=Path("/tmp/test.duckdb"),
            render_type="plotext",
            config={},
            server_port=DEFAULT_SERVER_PORT
        )

        assert exit_code == EXIT_ERROR

    def test_non_numeric_y_values_error(self, visualization_server):
        """Non-numeric y values return error with real server."""
        with patch('billboard.rendering.canvas.chart_canvas.is_in_tmux', return_value=True):
            exit_code = render_terminal(
                chart_type="bar",
                query="SELECT * FROM (VALUES ('A', 'text1'), ('B', 'text2')) AS t(x, y)",
                db_path=Path("/tmp/test.duckdb"),
                render_type="plotext",
                config={},
                server_port=DEFAULT_SERVER_PORT
            )

            assert exit_code == EXIT_ERROR

    def test_connection_refused_when_server_stopped(self):
        """Connection refused when server is not running."""
        from billboard.rendering.terminal import ServerNotRunningError

        with pytest.raises(ServerNotRunningError):
            execute_query("SELECT 1", server_port=55555)

    def test_query_execution_with_server(self, visualization_server):
        """Query execution works with real server."""
        data, metadata = execute_query(
            "SELECT n as id, n * 10 as value FROM generate_series(1, 5) as t(n)",
            server_port=DEFAULT_SERVER_PORT
        )

        assert len(data) == 5
        assert metadata["columns"] == ["id", "value"]
