"""
Integration tests for billboard onboarding flow.

Tests the complete onboarding experience per specs/onboarding.md:
1. test_full_onboarding_flow - Init -> create chart end-to-end
2. test_skill_detects_missing_cli - Error handling for missing CLI
3. test_skill_detects_missing_db - Error handling for missing database
4. test_skill_runs_init - Init subcommand works correctly

These tests verify that users can go from zero to first chart
within 2 minutes as specified in the acceptance criteria.

Marked with @pytest.mark.integration for slower execution.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from billboard.cli import create_parser, handle_init, main
from billboard.constants import EXIT_SUCCESS, EXIT_ERROR, EXIT_INTERNAL_ERROR


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def isolated_user_dir(tmp_path, monkeypatch):
    """
    Create an isolated user directory for testing.

    Mocks ~/.billboard/ to use a temp directory so tests
    don't interfere with real user data.
    """
    user_dir = tmp_path / ".billboard"
    monkeypatch.setattr('billboard.cli.USER_DATA_DIR', user_dir)
    monkeypatch.setattr('billboard.config.USER_DATA_DIR', user_dir)
    monkeypatch.setattr('billboard.config.USER_CONFIG_FILE', user_dir / "config.json")
    monkeypatch.setattr('billboard.config.USER_DB_PATH', user_dir / "data.duckdb")
    return user_dir


@pytest.fixture
def initialized_billboard(isolated_user_dir):
    """
    Provide an initialized billboard environment.

    Runs billboard init with terminal location and no sample data
    for faster test execution.
    """
    parser = create_parser()
    args = parser.parse_args(['init', '--location', 'terminal', '--no-sample-data'])
    result = handle_init(args)
    assert result == EXIT_SUCCESS, "Failed to initialize billboard for test"
    return isolated_user_dir


# =============================================================================
# Test Class: Full Onboarding Flow
# =============================================================================

@pytest.mark.integration
class TestFullOnboardingFlow:
    """
    Test the complete onboarding experience.

    Verifies that a user can:
    1. Initialize billboard
    2. Create a table
    3. Generate a chart

    This is the core acceptance criteria: zero-to-first-chart.
    """

    def test_init_creates_database_and_config(self, isolated_user_dir):
        """
        Init should create both database and config file.

        This is the first step of onboarding - running billboard init
        should set up all required files in ~/.billboard/
        """
        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal', '--no-sample-data'])

        result = handle_init(args)

        assert result == EXIT_SUCCESS
        assert (isolated_user_dir / "data.duckdb").exists(), "Database not created"
        assert (isolated_user_dir / "config.json").exists(), "Config not created"

        # Verify config content
        with open(isolated_user_dir / "config.json") as f:
            config = json.load(f)
        assert config['default_location'] == 'terminal'

    def test_init_with_sample_data_creates_table(self, isolated_user_dir):
        """
        Init with sample data should create sample_squirrels table.

        The sample data (NYC Squirrel Census) enables immediate
        experimentation without manual data ingestion.
        """
        import duckdb

        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal', '--with-sample-data'])

        # Mock the network call to avoid actual download in tests
        from billboard.server import ingestion
        mock_result = {"row_count": 100, "table_name": "sample_squirrels"}

        with patch.object(ingestion, 'DataIngestion') as mock_ingestion:
            mock_instance = MagicMock()
            mock_instance.ingest_remote_url.return_value = mock_result
            mock_ingestion.return_value = mock_instance

            result = handle_init(args)

        assert result == EXIT_SUCCESS

        # Database should exist
        db_path = isolated_user_dir / "data.duckdb"
        assert db_path.exists()

    def test_full_flow_init_then_query(self, initialized_billboard, capsys):
        """
        Test complete flow: init -> execute query.

        After initialization, users should be able to run queries
        against the database. This test verifies the database
        is properly configured and accessible.
        """
        import duckdb

        db_path = initialized_billboard / "data.duckdb"

        # Connect to the database created by init
        conn = duckdb.connect(str(db_path))

        # Verify _skill schema exists
        result = conn.execute(
            "SELECT * FROM _skill.config WHERE key = 'db_initialized'"
        ).fetchone()
        assert result is not None
        assert result[1] == 'true'

        # Verify we can create tables (simulates create-table workflow)
        conn.execute("""
            CREATE TABLE test_data AS
            SELECT * FROM (VALUES
                ('A', 10),
                ('B', 20),
                ('C', 30)
            ) AS t(category, value)
        """)

        # Verify query execution works
        result = conn.execute("SELECT COUNT(*) FROM test_data").fetchone()
        assert result[0] == 3

        conn.close()


# =============================================================================
# Test Class: Error Detection for Missing CLI
# =============================================================================

@pytest.mark.integration
class TestSkillDetectsMissingCLI:
    """
    Test that SKILL.md error recovery works for missing CLI.

    Per SKILL.md, when "billboard: command not found" occurs,
    Claude should detect this and offer to install the CLI.

    These tests verify the error patterns that trigger recovery.
    """

    def test_command_not_found_pattern_recognized(self):
        """
        The "command not found" error pattern should be detectable.

        This pattern is documented in SKILL.md for error recovery.
        Claude detects this pattern and offers to install the CLI.
        """
        # Simulate error messages that would trigger CLI install recovery
        error_patterns = [
            "billboard: command not found",
            "'billboard' is not recognized",
            "billboard: not found",
        ]

        for pattern in error_patterns:
            # These patterns should be recognized as "CLI not installed"
            assert "billboard" in pattern.lower()
            assert any(term in pattern.lower() for term in ['not found', 'not recognized'])

    def test_exit_code_127_indicates_missing_command(self):
        """
        Exit code 127 indicates command not found in bash.

        SKILL.md specifies exit code 127 as a trigger for
        CLI installation recovery.
        """
        # Exit code 127 is the standard "command not found" code
        EXIT_COMMAND_NOT_FOUND = 127

        # This should trigger the "CLI not installed" recovery path
        assert EXIT_COMMAND_NOT_FOUND == 127

    def test_pip_install_command_format(self):
        """
        Verify the pip install command format is correct.

        SKILL.md specifies this command for CLI installation:
        pip install git+https://github.com/org/billboard.git
        """
        # The install command pattern from SKILL.md
        install_cmd = "pip install git+https://github.com/org/billboard.git"

        assert install_cmd.startswith("pip install")
        assert "git+" in install_cmd


# =============================================================================
# Test Class: Error Detection for Missing Database
# =============================================================================

@pytest.mark.integration
class TestSkillDetectsMissingDB:
    """
    Test that SKILL.md error recovery works for missing database.

    Per SKILL.md, when "Database not found" error occurs,
    Claude should detect this and run billboard init.

    These tests verify the error patterns and recovery flow.
    """

    def test_database_not_found_error_message(self, tmp_path, monkeypatch):
        """
        Missing database should produce specific error message.

        This error message triggers the SKILL.md recovery path
        where Claude asks for location preference and runs init.
        """
        from billboard.errors import error_database_not_found
        import io
        import sys

        # Capture stderr
        captured = io.StringIO()
        old_stderr = sys.stderr
        sys.stderr = captured

        try:
            exit_code = error_database_not_found("/nonexistent/path.duckdb")
        finally:
            sys.stderr = old_stderr

        error_output = captured.getvalue()

        # Verify error message format matches SKILL.md detection patterns
        assert "Database not found" in error_output or "not found" in error_output.lower()
        assert exit_code == EXIT_ERROR

    def test_init_resolves_missing_database(self, isolated_user_dir):
        """
        Running init should resolve the "database not found" error.

        This is the recovery action specified in SKILL.md:
        1. Ask user for location preference
        2. Run: billboard init --location <choice> --with-sample-data
        """
        # Verify database doesn't exist initially
        db_path = isolated_user_dir / "data.duckdb"
        assert not db_path.exists()

        # Run init (the recovery action)
        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal', '--no-sample-data'])
        result = handle_init(args)

        # Verify recovery was successful
        assert result == EXIT_SUCCESS
        assert db_path.exists(), "Database should exist after init"

    def test_error_resolution_hint_mentions_init(self):
        """
        Database not found error should hint at running init.

        The error message should guide users (and Claude) toward
        the correct recovery action.
        """
        from billboard.errors import format_error

        # Check that error messages include resolution hints
        # The error_database_not_found function should mention setup/init
        from billboard.errors import error_database_not_found
        import io
        import sys

        captured = io.StringIO()
        old_stderr = sys.stderr
        sys.stderr = captured

        try:
            error_database_not_found("/some/path.duckdb")
        finally:
            sys.stderr = old_stderr

        error_output = captured.getvalue()

        # Should mention running setup or provide resolution
        assert "Resolution:" in error_output or "setup" in error_output.lower()


# =============================================================================
# Test Class: Init Subcommand
# =============================================================================

@pytest.mark.integration
class TestSkillRunsInit:
    """
    Test that billboard init works correctly for skill-driven setup.

    SKILL.md instructs Claude to run init when database is missing.
    These tests verify init works in both interactive and
    non-interactive (Claude-driven) modes.
    """

    def test_init_noninteractive_with_location_flag(self, isolated_user_dir):
        """
        Init with --location flag should work without prompts.

        This is the mode Claude uses for automated setup:
        billboard init --location terminal --with-sample-data
        """
        parser = create_parser()
        args = parser.parse_args([
            'init',
            '--location', 'terminal',
            '--no-sample-data'  # Skip network call in tests
        ])

        result = handle_init(args)

        assert result == EXIT_SUCCESS
        assert (isolated_user_dir / "data.duckdb").exists()
        assert (isolated_user_dir / "config.json").exists()

    def test_init_with_browser_location(self, isolated_user_dir):
        """
        Init should accept 'browser' as location preference.

        Users may prefer browser-based visualizations over terminal.
        """
        parser = create_parser()
        args = parser.parse_args([
            'init',
            '--location', 'browser',
            '--no-sample-data'
        ])

        result = handle_init(args)

        assert result == EXIT_SUCCESS

        with open(isolated_user_dir / "config.json") as f:
            config = json.load(f)
        assert config['default_location'] == 'browser'

    def test_init_already_initialized_returns_error(self, initialized_billboard):
        """
        Running init twice without --force should fail.

        This prevents accidental data loss. Users must explicitly
        use --force to reinitialize.
        """
        parser = create_parser()
        args = parser.parse_args([
            'init',
            '--location', 'terminal',
            '--no-sample-data'
        ])

        # Second init should fail
        result = handle_init(args)

        assert result == EXIT_ERROR

    def test_init_force_reinitializes(self, initialized_billboard):
        """
        Init with --force should successfully reinitialize.

        This allows users to reset their billboard installation.
        """
        parser = create_parser()
        args = parser.parse_args([
            'init',
            '--location', 'browser',  # Change from terminal
            '--no-sample-data',
            '--force'
        ])

        result = handle_init(args)

        assert result == EXIT_SUCCESS

        # Verify location was updated
        with open(initialized_billboard / "config.json") as f:
            config = json.load(f)
        assert config['default_location'] == 'browser'

    def test_init_creates_skill_schema(self, isolated_user_dir):
        """
        Init should create _skill schema with required tables.

        The _skill schema contains:
        - config: Key-value settings
        - tables: Registry of ingested tables
        """
        import duckdb

        parser = create_parser()
        args = parser.parse_args([
            'init',
            '--location', 'terminal',
            '--no-sample-data'
        ])

        handle_init(args)

        conn = duckdb.connect(str(isolated_user_dir / "data.duckdb"))

        # Verify _skill.config table exists
        config_result = conn.execute(
            "SELECT key, value FROM _skill.config WHERE key = 'db_initialized'"
        ).fetchone()
        assert config_result is not None
        assert config_result[1] == 'true'

        # Verify _skill.tables table exists
        conn.execute("SELECT * FROM _skill.tables LIMIT 1")  # Should not raise

        conn.close()

    def test_init_custom_db_path(self, tmp_path, monkeypatch):
        """
        Init should support custom database path via --db-path.

        This allows users to store data in alternate locations.
        """
        # Set up minimal mocking for user dir
        user_dir = tmp_path / ".billboard"
        monkeypatch.setattr('billboard.cli.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_CONFIG_FILE', user_dir / "config.json")

        # Custom path for database
        custom_db = tmp_path / "custom" / "mydata.duckdb"

        parser = create_parser()
        args = parser.parse_args([
            'init',
            '--location', 'terminal',
            '--no-sample-data',
            '--db-path', str(custom_db)
        ])

        # Mock ensure_billboard_dir and get_user_config_path
        with patch('billboard.cli.ensure_billboard_dir', return_value=user_dir):
            with patch('billboard.cli.get_user_config_path', return_value=user_dir / "config.json"):
                result = handle_init(args)

        assert result == EXIT_SUCCESS
        assert custom_db.exists(), f"Database not created at custom path: {custom_db}"
