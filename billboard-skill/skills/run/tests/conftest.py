"""
Pytest fixtures for billboard CLI tests.

Provides shared fixtures for:
- Configuration management
- Database setup
- CLI invocation helpers
- Mock objects

Also provides a custom pytest plugin for failure-only output:
- Suppresses output for passing tests
- Shows detailed failure information with critical context
- Outputs "All N tests succeeded." when all tests pass
"""

import json
import os
import sys
import tempfile
from pathlib import Path

# Add src directory to Python path for package imports
src_dir = Path(__file__).parent.parent / "src"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))
from typing import Dict, Any, List, Optional
from unittest.mock import MagicMock, patch
import pytest


# =============================================================================
# Custom Pytest Plugin for Failure-Only Output
# =============================================================================

class FailureOnlyReporter:
    """
    Custom pytest reporter that only outputs failure details.

    Why this exists:
    - Reduces noise in CI/CD pipelines and development
    - Agents can quickly identify and resolve failures
    - Success is communicated with a single summary line
    """

    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.errors = 0
        self.skipped = 0
        self.failures: List[Dict[str, Any]] = []
        self._quiet_mode = False

    def record_pass(self):
        self.passed += 1

    def record_fail(self, nodeid: str, longrepr: str, location: tuple = None):
        self.failed += 1
        self.failures.append({
            'nodeid': nodeid,
            'longrepr': str(longrepr),
            'location': location,
        })

    def record_error(self, nodeid: str, longrepr: str, location: tuple = None):
        self.errors += 1
        self.failures.append({
            'nodeid': nodeid,
            'longrepr': str(longrepr),
            'location': location,
            'is_error': True,
        })

    def record_skip(self):
        self.skipped += 1

    @property
    def total(self):
        return self.passed + self.failed + self.errors + self.skipped

    @property
    def all_passed(self):
        return self.failed == 0 and self.errors == 0


# Global reporter instance
_reporter = FailureOnlyReporter()


def pytest_configure(config):
    """Initialize the failure-only reporter."""
    global _reporter
    _reporter = FailureOnlyReporter()
    # Check if we're in quiet/failure-only mode
    _reporter._quiet_mode = config.option.quiet > 0 or getattr(config.option, 'failure_only', False)


def pytest_addoption(parser):
    """Add custom command-line option for failure-only mode."""
    parser.addoption(
        "--failure-only",
        action="store_true",
        default=False,
        help="Only output test failures with detailed error messages"
    )


def pytest_runtest_logreport(report):
    """
    Process test reports and track results.

    This hook is called for each test phase (setup, call, teardown).
    We only care about the 'call' phase for pass/fail tracking.
    """
    global _reporter

    if report.when == 'call':
        if report.outcome == 'passed':
            _reporter.record_pass()
        elif report.outcome == 'failed':
            _reporter.record_fail(
                nodeid=report.nodeid,
                longrepr=report.longrepr,
                location=report.location if hasattr(report, 'location') else None
            )
        elif report.outcome == 'skipped':
            _reporter.record_skip()
    elif report.when == 'setup' and report.outcome == 'failed':
        # Setup failures are errors
        _reporter.record_error(
            nodeid=report.nodeid,
            longrepr=report.longrepr,
            location=report.location if hasattr(report, 'location') else None
        )
    elif report.when == 'teardown' and report.outcome == 'failed':
        # Teardown failures are also errors
        _reporter.record_error(
            nodeid=report.nodeid,
            longrepr=report.longrepr,
            location=report.location if hasattr(report, 'location') else None
        )


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    """
    Print custom summary at the end of test run.

    Outputs:
    - "All N tests succeeded." if no failures
    - Detailed failure information if there are failures
    """
    global _reporter

    # Check if failure-only mode is enabled
    failure_only = config.option.quiet > 0 or getattr(config.option, 'failure_only', False)

    if not failure_only:
        # Let pytest handle normal output
        return

    writer = terminalreporter

    if _reporter.all_passed:
        # All tests passed - single line output
        total = _reporter.total
        if _reporter.skipped > 0:
            writer.write_line(f"\nAll {_reporter.passed} tests succeeded. ({_reporter.skipped} skipped)", green=True)
        else:
            writer.write_line(f"\nAll {total} tests succeeded.", green=True)
    else:
        # There are failures - output detailed information
        writer.write_line("\n" + "=" * 70, red=True)
        writer.write_line("FAILURES", red=True)
        writer.write_line("=" * 70, red=True)

        for i, failure in enumerate(_reporter.failures, 1):
            is_error = failure.get('is_error', False)
            label = "ERROR" if is_error else "FAILURE"

            writer.write_line(f"\n[{i}/{len(_reporter.failures)}] {label}: {failure['nodeid']}", red=True)
            writer.write_line("-" * 70)

            # Output location if available
            if failure.get('location'):
                loc = failure['location']
                if isinstance(loc, tuple) and len(loc) >= 2:
                    writer.write_line(f"Location: {loc[0]}:{loc[1]}")

            # Output the full failure representation
            writer.write_line("\nDetails:")
            longrepr = failure['longrepr']
            # Ensure we output all lines of the failure
            for line in str(longrepr).split('\n'):
                writer.write_line(f"  {line}")

            writer.write_line("")

        # Summary line
        writer.write_line("=" * 70, red=True)
        summary_parts = []
        if _reporter.failed > 0:
            summary_parts.append(f"{_reporter.failed} failed")
        if _reporter.errors > 0:
            summary_parts.append(f"{_reporter.errors} errors")
        if _reporter.passed > 0:
            summary_parts.append(f"{_reporter.passed} passed")
        if _reporter.skipped > 0:
            summary_parts.append(f"{_reporter.skipped} skipped")

        writer.write_line(f"SUMMARY: {', '.join(summary_parts)} (total: {_reporter.total})", red=True)

from billboard.constants import (
    SKILL_DIR,
    SUPPORTED_CHART_TYPES,
    RENDERER_MATRIX,
    DEFAULT_RENDERERS,
    VALID_LOCATIONS,
    VALID_DEFAULT_LOCATIONS,
    EXIT_SUCCESS,
    EXIT_ERROR,
    EXIT_INTERNAL_ERROR,
)


# =============================================================================
# Configuration Fixtures
# =============================================================================

@pytest.fixture
def default_config() -> Dict[str, Any]:
    """Return default configuration dictionary."""
    return {
        "default_location": "not_set",
        "renderer_preferences": {},
        "server_port": 11824,
        "data_path": str(SKILL_DIR / "data"),
        "db_path": "data/data.duckdb",
    }


@pytest.fixture
def terminal_config() -> Dict[str, Any]:
    """Return configuration with terminal as default."""
    return {
        "default_location": "terminal",
        "renderer_preferences": {},
        "server_port": 11824,
        "data_path": str(SKILL_DIR / "data"),
        "db_path": "data/data.duckdb",
    }


@pytest.fixture
def browser_config() -> Dict[str, Any]:
    """Return configuration with browser as default."""
    return {
        "default_location": "browser",
        "renderer_preferences": {},
        "server_port": 11824,
        "data_path": str(SKILL_DIR / "data"),
        "db_path": "data/data.duckdb",
    }


@pytest.fixture
def ask_config() -> Dict[str, Any]:
    """Return configuration with 'ask' location."""
    return {
        "default_location": "ask",
        "renderer_preferences": {},
        "server_port": 11824,
        "data_path": str(SKILL_DIR / "data"),
        "db_path": "data/data.duckdb",
    }


@pytest.fixture
def temp_config_file(tmp_path):
    """Create a temporary config file and return its path."""
    config_path = tmp_path / "config.json"

    def _create_config(config_data: Dict[str, Any]) -> Path:
        with open(config_path, "w") as f:
            json.dump(config_data, f, indent=2)
        return config_path

    return _create_config


@pytest.fixture
def invalid_json_config_file(tmp_path) -> Path:
    """Create a config file with invalid JSON."""
    config_path = tmp_path / "config.json"
    config_path.write_text("{ invalid json }")
    return config_path


# =============================================================================
# Database Fixtures
# =============================================================================

@pytest.fixture
def temp_db_path(tmp_path) -> Path:
    """Create a temporary database path."""
    return tmp_path / "test.duckdb"


@pytest.fixture
def mock_db_manager():
    """Mock the db_manager for testing without actual database."""
    with patch("billboard.terminal.db_manager") as mock:
        mock.execute_query = MagicMock(return_value=[
            {"category": "A", "value": 10},
            {"category": "B", "value": 20},
            {"category": "C", "value": 30},
        ])
        yield mock


# =============================================================================
# CLI Invocation Fixtures
# =============================================================================

@pytest.fixture
def cli_runner():
    """
    Fixture for running CLI commands and capturing output.

    Returns a function that runs main() with specified args.
    """
    from billboard.cli import main

    def _run(args: List[str], stdin_data: Optional[str] = None):
        """
        Run CLI with given arguments.

        Args:
            args: Command line arguments (without 'billboard')
            stdin_data: Optional data to provide via stdin

        Returns:
            Tuple of (exit_code, stdout, stderr)
        """
        import io
        from contextlib import redirect_stdout, redirect_stderr

        old_argv = sys.argv
        old_stdin = sys.stdin

        stdout_capture = io.StringIO()
        stderr_capture = io.StringIO()

        try:
            sys.argv = ["billboard"] + args

            if stdin_data is not None:
                sys.stdin = io.StringIO(stdin_data)

            with redirect_stdout(stdout_capture), redirect_stderr(stderr_capture):
                try:
                    exit_code = main()
                except SystemExit as e:
                    exit_code = e.code if isinstance(e.code, int) else 1

            return exit_code, stdout_capture.getvalue(), stderr_capture.getvalue()

        finally:
            sys.argv = old_argv
            sys.stdin = old_stdin

    return _run


@pytest.fixture
def mock_terminal_render():
    """Mock terminal rendering to avoid actual rendering."""
    with patch("billboard.cli.render_terminal") as mock:
        mock.return_value = EXIT_SUCCESS
        yield mock


@pytest.fixture
def mock_browser_render():
    """Mock browser rendering to avoid actual server communication."""
    with patch("billboard.cli.render_browser") as mock:
        mock.return_value = EXIT_SUCCESS
        yield mock


# =============================================================================
# Test Data Fixtures
# =============================================================================

@pytest.fixture
def sample_query() -> str:
    """Return a simple sample SQL query."""
    return "SELECT category, value FROM test_table"


@pytest.fixture
def sample_icicle_query() -> str:
    """Return a sample icicle chart SQL query."""
    return "SELECT region, country, city, SUM(population) as pop FROM world GROUP BY 1, 2, 3"


@pytest.fixture
def sample_heatmap_query() -> str:
    """Return a sample heatmap SQL query."""
    return "SELECT x, y, value FROM heatmap_data"


@pytest.fixture
def sample_histogram_query() -> str:
    """Return a sample histogram SQL query (single column)."""
    return "SELECT temperature FROM weather_data"


@pytest.fixture
def valid_json_config() -> str:
    """Return valid JSON config string."""
    return '{"color": "blue", "title": "Test Chart"}'


@pytest.fixture
def invalid_json_config() -> str:
    """Return invalid JSON config string."""
    return '{"color": "blue",}'  # Trailing comma is invalid


# =============================================================================
# Constants Fixtures
# =============================================================================

@pytest.fixture
def supported_chart_types() -> List[str]:
    """Return list of supported chart types."""
    return SUPPORTED_CHART_TYPES.copy()


@pytest.fixture
def renderer_matrix() -> Dict[str, Dict[str, List[str]]]:
    """Return renderer matrix."""
    return RENDERER_MATRIX.copy()


@pytest.fixture
def valid_locations() -> List[str]:
    """Return valid location values."""
    return VALID_LOCATIONS.copy()


@pytest.fixture
def valid_default_locations() -> List[str]:
    """Return valid default_location values."""
    return VALID_DEFAULT_LOCATIONS.copy()


# =============================================================================
# Mock Fixtures for External Dependencies
# =============================================================================

@pytest.fixture
def mock_plotext():
    """Mock plotext library for terminal chart tests."""
    mock = MagicMock()
    with patch.dict("sys.modules", {"plotext": mock}):
        yield mock


@pytest.fixture
def mock_requests():
    """Mock requests library for browser rendering tests."""
    with patch("billboard.browser.requests") as mock:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"status": "success"}
        mock.post.return_value = mock_response
        yield mock


@pytest.fixture
def mock_stdin_empty():
    """Mock empty stdin (TTY mode)."""
    with patch("sys.stdin") as mock_stdin:
        mock_stdin.isatty.return_value = True
        yield mock_stdin


@pytest.fixture
def mock_stdin_with_query():
    """Mock stdin with a query."""
    query = "SELECT * FROM test_table"

    def _mock(query_text: str = query):
        mock = MagicMock()
        mock.isatty.return_value = False
        mock.read.return_value = query_text
        return mock

    return _mock


# =============================================================================
# Environment Fixtures
# =============================================================================

@pytest.fixture
def clean_env():
    """Provide a clean environment without TMUX."""
    old_environ = os.environ.copy()
    os.environ.pop("TMUX", None)
    yield
    os.environ.clear()
    os.environ.update(old_environ)


@pytest.fixture
def tmux_env():
    """Provide an environment with TMUX set."""
    old_environ = os.environ.copy()
    os.environ["TMUX"] = "/tmp/tmux-1000/default,12345,0"
    yield
    os.environ.clear()
    os.environ.update(old_environ)


# =============================================================================
# Error Testing Fixtures
# =============================================================================

@pytest.fixture
def exit_codes():
    """Return exit code constants."""
    return {
        "success": EXIT_SUCCESS,
        "error": EXIT_ERROR,
        "internal_error": EXIT_INTERNAL_ERROR,
    }


# =============================================================================
# Parser Fixture
# =============================================================================

@pytest.fixture
def arg_parser():
    """Return a fresh argument parser."""
    from billboard.cli import create_parser
    return create_parser()


# =============================================================================
# Terminal Chart Test Fixtures
# =============================================================================

@pytest.fixture
def sample_bar_data():
    """Sample data for bar chart tests."""
    return [
        {"category": "A", "value": 10},
        {"category": "B", "value": 20},
        {"category": "C", "value": 15},
    ]


@pytest.fixture
def sample_line_data():
    """Sample data for line chart tests."""
    return [
        {"x": 1, "y": 10},
        {"x": 2, "y": 15},
        {"x": 3, "y": 12},
        {"x": 4, "y": 18},
        {"x": 5, "y": 14},
    ]


@pytest.fixture
def sample_scatter_data():
    """Sample data for scatter chart tests."""
    return [
        {"x": 1.5, "y": 10.2},
        {"x": 2.3, "y": 15.8},
        {"x": 3.1, "y": 12.5},
        {"x": 4.8, "y": 18.3},
        {"x": 5.5, "y": 14.7},
    ]


@pytest.fixture
def sample_histogram_data():
    """Sample data for histogram tests."""
    return [{"value": v} for v in [1, 2, 2, 3, 3, 3, 4, 4, 4, 4, 5, 5, 6]]


@pytest.fixture
def sample_hbar_data():
    """Sample data for horizontal bar chart tests."""
    return [
        {"category": "Alpha", "value": 25},
        {"category": "Beta", "value": 15},
        {"category": "Gamma", "value": 30},
    ]


@pytest.fixture
def sample_icicle_data():
    """Sample hierarchical data for icicle tests."""
    return [
        {"region": "US", "state": "CA", "city": "SF", "population": 800000},
        {"region": "US", "state": "CA", "city": "LA", "population": 4000000},
        {"region": "US", "state": "NY", "city": "NYC", "population": 8000000},
        {"region": "US", "state": "NY", "city": "Buffalo", "population": 250000},
        {"region": "EU", "state": "UK", "city": "London", "population": 9000000},
        {"region": "EU", "state": "FR", "city": "Paris", "population": 2200000},
    ]


@pytest.fixture
def mock_server_response():
    """Factory for mocking server responses."""
    def _create_response(data, columns=None, success=True, column_types=None):
        if columns is None:
            columns = list(data[0].keys()) if data else []

        if column_types is None:
            column_types = {}

        return {
            "success": success,
            "data": data,
            "columns": columns,
            "column_types": column_types,
            "row_count": len(data),
        }
    return _create_response


@pytest.fixture
def tmux_subprocess_mock():
    """Mock subprocess calls for tmux operations."""
    with patch('subprocess.run') as mock:
        mock.return_value = MagicMock(
            returncode=0,
            stdout="%42",  # Mock pane ID
            stderr=""
        )
        yield mock


# =============================================================================
# Table Management Fixtures
# =============================================================================

@pytest.fixture
def sample_csv_file(tmp_path):
    """Create a sample CSV file for ingestion testing."""
    csv_file = tmp_path / "test_data.csv"
    csv_file.write_text("name,value,category\nAlice,10,A\nBob,20,B\nCharlie,30,A\n")
    return str(csv_file)


@pytest.fixture
def sample_json_file(tmp_path):
    """Create a sample JSON file for ingestion testing."""
    json_file = tmp_path / "test_data.json"
    json_file.write_text('[{"name": "Alice", "value": 10}, {"name": "Bob", "value": 20}]')
    return str(json_file)


@pytest.fixture
def sample_parquet_file(tmp_path):
    """Create a sample parquet file stub for testing."""
    parquet_file = tmp_path / "test_data.parquet"
    parquet_file.write_bytes(b"PAR1fake_content")
    return str(parquet_file)


@pytest.fixture
def mock_server_ingest():
    """Mock successful server ingestion response."""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "success": True,
        "table_name": "test_table",
        "row_count": 100,
        "columns": ["name", "value"],
        "column_types": {"name": "VARCHAR", "value": "DOUBLE"},
        "description": "Test data"
    }
    return mock_response


@pytest.fixture
def mock_server_delete():
    """Mock successful server delete response."""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "success": True,
        "table_name": "test_table"
    }
    return mock_response


@pytest.fixture
def mock_server_list_tables():
    """Mock successful server list-tables response."""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "tables": [
            {
                "table_name": "sales_data",
                "row_count": 1523,
                "description": "Monthly sales figures",
                "source_file": "/path/to/sales.csv",
                "created_at": "2025-01-15T10:30:00",
                "columns": [
                    {"name": "region", "type": "VARCHAR"},
                    {"name": "amount", "type": "DOUBLE"},
                ]
            }
        ]
    }
    return mock_response


@pytest.fixture(scope="module")
def visualization_server():
    """Start visualization server for integration tests."""
    import requests
    import subprocess
    import time
    from billboard.constants import DEFAULT_SERVER_PORT

    # Check if already running
    try:
        response = requests.get(
            f"http://localhost:{DEFAULT_SERVER_PORT}/health",
            timeout=2
        )
        if response.status_code == 200:
            yield f"http://localhost:{DEFAULT_SERVER_PORT}"
            return
    except:
        pass

    # Start server
    server_script = SKILL_DIR / "billboard" / "server" / "app.py"
    proc = subprocess.Popen(
        ["python3", str(server_script), "--port", str(DEFAULT_SERVER_PORT)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    time.sleep(2)  # Wait for startup

    yield f"http://localhost:{DEFAULT_SERVER_PORT}"

    # Cleanup
    proc.terminate()
    proc.wait()
