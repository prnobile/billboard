"""
Unit tests for billboard init subcommand.

Tests initialization functionality including:
- Database creation
- Config file creation
- Sample data download (mocked)
- --force flag behavior
- Error handling
"""

import pytest
import tempfile
import shutil
from pathlib import Path
from unittest.mock import patch, MagicMock
import json

from billboard.cli import create_parser, handle_init, main
from billboard.config import is_initialized, ensure_billboard_dir, get_user_db_path
from billboard.constants import EXIT_SUCCESS, EXIT_ERROR, EXIT_INTERNAL_ERROR


class TestInitParser:
    """Test init subcommand argument parsing."""

    def test_init_subcommand_exists(self):
        """Init subcommand should be recognized."""
        parser = create_parser()
        args = parser.parse_args(['init'])
        assert args.command == 'init'

    def test_init_location_terminal(self):
        """--location terminal should be accepted."""
        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal'])
        assert args.location == 'terminal'

    def test_init_location_browser(self):
        """--location browser should be accepted."""
        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'browser'])
        assert args.location == 'browser'

    def test_init_with_sample_data_flag(self):
        """--with-sample-data should set with_sample_data to True."""
        parser = create_parser()
        args = parser.parse_args(['init', '--with-sample-data'])
        assert args.with_sample_data is True

    def test_init_no_sample_data_flag(self):
        """--no-sample-data should set with_sample_data to False."""
        parser = create_parser()
        args = parser.parse_args(['init', '--no-sample-data'])
        assert args.with_sample_data is False

    def test_init_db_path_custom(self):
        """--db-path should accept custom path."""
        parser = create_parser()
        args = parser.parse_args(['init', '--db-path', '/custom/path.duckdb'])
        assert args.db_path == '/custom/path.duckdb'

    def test_init_force_flag(self):
        """--force should be recognized."""
        parser = create_parser()
        args = parser.parse_args(['init', '--force'])
        assert args.force is True

    def test_init_all_options_combined(self):
        """All options should work together."""
        parser = create_parser()
        args = parser.parse_args([
            'init',
            '--location', 'browser',
            '--no-sample-data',
            '--db-path', '/tmp/test.duckdb',
            '--force'
        ])
        assert args.location == 'browser'
        assert args.with_sample_data is False
        assert args.db_path == '/tmp/test.duckdb'
        assert args.force is True


class TestInitHandler:
    """Test handle_init function."""

    @pytest.fixture
    def temp_dir(self):
        """Create a temporary directory for each test."""
        temp = tempfile.mkdtemp()
        yield Path(temp)
        shutil.rmtree(temp, ignore_errors=True)

    @pytest.fixture
    def mock_user_dir(self, temp_dir, monkeypatch):
        """Mock USER_DATA_DIR to use temp directory."""
        user_dir = temp_dir / ".billboard"
        monkeypatch.setattr('billboard.cli.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_CONFIG_FILE', user_dir / "config.json")
        monkeypatch.setattr('billboard.config.USER_DB_PATH', user_dir / "data.duckdb")
        return user_dir

    def test_init_creates_database(self, mock_user_dir):
        """Init should create database file."""
        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal', '--no-sample-data'])

        result = handle_init(args)

        assert result == EXIT_SUCCESS
        assert (mock_user_dir / "data.duckdb").exists()

    def test_init_creates_config(self, mock_user_dir):
        """Init should create config.json."""
        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal', '--no-sample-data'])

        result = handle_init(args)

        assert result == EXIT_SUCCESS
        config_path = mock_user_dir / "config.json"
        assert config_path.exists()

        with open(config_path) as f:
            config = json.load(f)
        assert config['default_location'] == 'terminal'

    def test_init_creates_schema(self, mock_user_dir):
        """Init should create _skill schema with tables."""
        import duckdb

        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'browser', '--no-sample-data'])

        result = handle_init(args)

        assert result == EXIT_SUCCESS

        conn = duckdb.connect(str(mock_user_dir / "data.duckdb"))

        # Check config table exists
        result = conn.execute("SELECT * FROM _skill.config WHERE key = 'db_initialized'").fetchone()
        assert result is not None
        assert result[1] == 'true'

        # Check tables registry exists
        conn.execute("SELECT * FROM _skill.tables")  # Should not raise
        conn.close()

    def test_init_sets_location_terminal(self, mock_user_dir):
        """Init should save terminal location preference."""
        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal', '--no-sample-data'])

        handle_init(args)

        with open(mock_user_dir / "config.json") as f:
            config = json.load(f)
        assert config['default_location'] == 'terminal'

    def test_init_sets_location_browser(self, mock_user_dir):
        """Init should save browser location preference."""
        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'browser', '--no-sample-data'])

        handle_init(args)

        with open(mock_user_dir / "config.json") as f:
            config = json.load(f)
        assert config['default_location'] == 'browser'

    def test_init_idempotent_fails_without_force(self, mock_user_dir):
        """Running init twice without --force should fail."""
        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal', '--no-sample-data'])

        # First init should succeed
        result1 = handle_init(args)
        assert result1 == EXIT_SUCCESS

        # Second init should fail
        result2 = handle_init(args)
        assert result2 == EXIT_ERROR

    def test_init_force_reinitializes(self, mock_user_dir):
        """Running init with --force should reinitialize."""
        parser = create_parser()

        # First init with terminal
        args1 = parser.parse_args(['init', '--location', 'terminal', '--no-sample-data'])
        handle_init(args1)

        # Reinit with --force and browser
        args2 = parser.parse_args(['init', '--location', 'browser', '--no-sample-data', '--force'])
        result = handle_init(args2)

        assert result == EXIT_SUCCESS

        with open(mock_user_dir / "config.json") as f:
            config = json.load(f)
        assert config['default_location'] == 'browser'

    def test_init_no_sample_data_skips_download(self, mock_user_dir):
        """--no-sample-data should skip sample data download."""
        import duckdb

        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal', '--no-sample-data'])

        handle_init(args)

        conn = duckdb.connect(str(mock_user_dir / "data.duckdb"))
        tables = conn.execute("SELECT table_name FROM _skill.tables").fetchall()
        conn.close()

        # No tables should be created when --no-sample-data
        assert len(tables) == 0

    def test_init_custom_db_path(self, temp_dir):
        """--db-path should use custom location."""
        custom_path = temp_dir / "custom" / "mydb.duckdb"

        parser = create_parser()
        args = parser.parse_args([
            'init',
            '--location', 'terminal',
            '--no-sample-data',
            '--db-path', str(custom_path)
        ])

        # Mock get_user_config_path to avoid touching real ~/.billboard
        with patch('billboard.cli.get_user_config_path', return_value=temp_dir / "config.json"):
            with patch('billboard.cli.ensure_billboard_dir', return_value=temp_dir):
                result = handle_init(args)

        assert result == EXIT_SUCCESS
        assert custom_path.exists()


class TestInitInteractive:
    """Test interactive mode behavior."""

    @pytest.fixture
    def temp_dir(self):
        """Create a temporary directory for each test."""
        temp = tempfile.mkdtemp()
        yield Path(temp)
        shutil.rmtree(temp, ignore_errors=True)

    def test_init_noninteractive_defaults_to_terminal(self, temp_dir, monkeypatch):
        """Non-interactive mode without --location should default to terminal."""
        user_dir = temp_dir / ".billboard"
        monkeypatch.setattr('billboard.cli.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_CONFIG_FILE', user_dir / "config.json")
        monkeypatch.setattr('billboard.config.USER_DB_PATH', user_dir / "data.duckdb")

        # Mock stdin.isatty to return False (non-interactive)
        monkeypatch.setattr('sys.stdin.isatty', lambda: False)

        parser = create_parser()
        args = parser.parse_args(['init', '--no-sample-data'])

        result = handle_init(args)

        assert result == EXIT_SUCCESS
        with open(user_dir / "config.json") as f:
            config = json.load(f)
        assert config['default_location'] == 'terminal'


class TestInitSampleData:
    """Test sample data download functionality."""

    @pytest.fixture
    def temp_dir(self):
        """Create a temporary directory for each test."""
        temp = tempfile.mkdtemp()
        yield Path(temp)
        shutil.rmtree(temp, ignore_errors=True)

    @pytest.fixture
    def mock_user_dir(self, temp_dir, monkeypatch):
        """Mock USER_DATA_DIR to use temp directory."""
        user_dir = temp_dir / ".billboard"
        monkeypatch.setattr('billboard.cli.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_CONFIG_FILE', user_dir / "config.json")
        monkeypatch.setattr('billboard.config.USER_DB_PATH', user_dir / "data.duckdb")
        return user_dir

    def test_init_with_sample_data_still_creates_database(self, mock_user_dir, capsys):
        """--with-sample-data should still create database even if download fails."""
        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal', '--with-sample-data'])

        # Sample data download may fail (no network), but init should succeed
        result = handle_init(args)

        # Database should be created regardless of sample data result
        assert (mock_user_dir / "data.duckdb").exists()

        # Config should be created
        assert (mock_user_dir / "config.json").exists()

        # Init should succeed (sample data failure is just a warning)
        assert result == EXIT_SUCCESS

    def test_init_default_downloads_sample_data(self, mock_user_dir, capsys):
        """Default behavior (no --no-sample-data) should attempt download."""
        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal'])

        # Run init - sample data is default True
        result = handle_init(args)

        # Capture output to verify sample data was attempted
        captured = capsys.readouterr()

        # Should have attempted to download (message appears even if download fails)
        assert "Downloading sample data" in captured.out or "sample" in captured.out.lower()

        # Init should succeed
        assert result == EXIT_SUCCESS


class TestInitExitCodes:
    """Test init exit codes match specification."""

    @pytest.fixture
    def temp_dir(self):
        """Create a temporary directory for each test."""
        temp = tempfile.mkdtemp()
        yield Path(temp)
        shutil.rmtree(temp, ignore_errors=True)

    @pytest.fixture
    def mock_user_dir(self, temp_dir, monkeypatch):
        """Mock USER_DATA_DIR to use temp directory."""
        user_dir = temp_dir / ".billboard"
        monkeypatch.setattr('billboard.cli.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_CONFIG_FILE', user_dir / "config.json")
        monkeypatch.setattr('billboard.config.USER_DB_PATH', user_dir / "data.duckdb")
        return user_dir

    def test_init_success_returns_0(self, mock_user_dir):
        """Successful init should return exit code 0."""
        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal', '--no-sample-data'])

        result = handle_init(args)

        assert result == EXIT_SUCCESS
        assert result == 0

    def test_init_already_initialized_returns_1(self, mock_user_dir):
        """Already initialized error should return exit code 1."""
        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal', '--no-sample-data'])

        # First init
        handle_init(args)

        # Second init should fail with code 1
        result = handle_init(args)

        assert result == EXIT_ERROR
        assert result == 1


class TestInitErrorScenarios:
    """
    Test error scenarios for init subcommand.

    These tests verify graceful handling of:
    - Network failures during sample data download
    - Disk full / write errors
    - Permission denied errors

    Per onboarding spec (lines 462-469), these error scenarios must be tested
    to ensure the init command provides clear, actionable error messages.
    """

    @pytest.fixture
    def temp_dir(self):
        """Create a temporary directory for each test."""
        temp = tempfile.mkdtemp()
        yield Path(temp)
        shutil.rmtree(temp, ignore_errors=True)

    @pytest.fixture
    def mock_user_dir(self, temp_dir, monkeypatch):
        """Mock USER_DATA_DIR to use temp directory."""
        user_dir = temp_dir / ".billboard"
        monkeypatch.setattr('billboard.cli.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_CONFIG_FILE', user_dir / "config.json")
        monkeypatch.setattr('billboard.config.USER_DB_PATH', user_dir / "data.duckdb")
        return user_dir

    def test_init_network_failure(self, mock_user_dir, capsys):
        """
        Network failure during sample data download should not fail init.

        Per spec: Sample data is optional - network errors should be warnings,
        not fatal errors. The database and config should still be created.
        Exit code should be 0 (success) with a warning message.
        """
        # Import the module first so it can be patched
        from billboard.server import ingestion

        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal', '--with-sample-data'])

        # Mock DataIngestion class at its source module
        mock_instance = MagicMock()
        mock_instance.ingest_remote_url.side_effect = Exception("Network connection failed")

        with patch.object(ingestion, 'DataIngestion', return_value=mock_instance):
            result = handle_init(args)

        # Init should succeed despite network failure (sample data is non-critical)
        assert result == EXIT_SUCCESS

        # Database should still be created
        assert (mock_user_dir / "data.duckdb").exists()

        # Config should still be created
        assert (mock_user_dir / "config.json").exists()

        # Warning should be printed about failed sample data (to stderr)
        captured = capsys.readouterr()
        assert "Could not download sample data" in captured.err

    def test_init_disk_full(self, temp_dir, monkeypatch, capsys):
        """
        Disk full error during database creation should fail with EXIT_INTERNAL_ERROR.

        Per spec: Disk errors should return exit code 2 (internal error)
        with a clear error message explaining the cause.
        """
        import errno
        import duckdb as real_duckdb

        user_dir = temp_dir / ".billboard"
        monkeypatch.setattr('billboard.cli.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_CONFIG_FILE', user_dir / "config.json")
        monkeypatch.setattr('billboard.config.USER_DB_PATH', user_dir / "data.duckdb")

        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal', '--no-sample-data'])

        # Mock duckdb.connect at the duckdb module level (imported locally in handle_init)
        disk_error = OSError(errno.ENOSPC, "No space left on device")
        with patch.object(real_duckdb, 'connect', side_effect=disk_error):
            result = handle_init(args)

        # Should fail with EXIT_INTERNAL_ERROR
        assert result == EXIT_INTERNAL_ERROR

        # Error message should be printed
        captured = capsys.readouterr()
        assert "Error:" in captured.err or "failed" in captured.err.lower() or "Initialization failed" in captured.err

    def test_init_permission_denied_user_dir(self, temp_dir, monkeypatch, capsys):
        """
        Permission denied when creating ~/.billboard/ should fail with EXIT_ERROR.

        Per spec: Permission errors should return exit code 1 (user error)
        with hints about checking permissions and using --db-path alternative.
        """
        user_dir = temp_dir / ".billboard"
        monkeypatch.setattr('billboard.cli.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_CONFIG_FILE', user_dir / "config.json")
        monkeypatch.setattr('billboard.config.USER_DB_PATH', user_dir / "data.duckdb")

        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal', '--no-sample-data'])

        # Mock ensure_billboard_dir to raise PermissionError
        with patch('billboard.cli.ensure_billboard_dir') as mock_ensure:
            mock_ensure.side_effect = PermissionError("Permission denied: /home/user/.billboard")

            result = handle_init(args)

        # Should fail with EXIT_ERROR
        assert result == EXIT_ERROR

        # Error message should contain permission information
        captured = capsys.readouterr()
        assert "Permission denied" in captured.err or "permission" in captured.err.lower()

    def test_init_permission_denied_db_parent(self, temp_dir, monkeypatch, capsys):
        """
        Permission denied when creating database parent directory should fail with EXIT_ERROR.

        Tests the case where the user specifies a custom --db-path in a
        directory that cannot be created due to permissions.
        """
        user_dir = temp_dir / ".billboard"
        monkeypatch.setattr('billboard.cli.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_CONFIG_FILE', user_dir / "config.json")
        monkeypatch.setattr('billboard.config.USER_DB_PATH', user_dir / "data.duckdb")

        # Use a custom path that will need parent creation
        custom_path = "/restricted/dir/mydb.duckdb"

        parser = create_parser()
        args = parser.parse_args([
            'init',
            '--location', 'terminal',
            '--no-sample-data',
            '--db-path', custom_path
        ])

        # Mock ensure_billboard_dir to succeed
        with patch('billboard.cli.ensure_billboard_dir', return_value=user_dir):
            # Mock Path.mkdir to raise PermissionError
            with patch.object(Path, 'mkdir') as mock_mkdir:
                mock_mkdir.side_effect = PermissionError("Permission denied: /restricted/dir")

                result = handle_init(args)

        # Should fail with EXIT_ERROR
        assert result == EXIT_ERROR

        # Error message should mention permission
        captured = capsys.readouterr()
        assert "Permission denied" in captured.err or "permission" in captured.err.lower()

    def test_init_permission_denied_force_delete(self, mock_user_dir, capsys):
        """
        Permission denied when deleting existing database with --force should fail.

        Tests the case where user has --force but cannot delete the old database.
        """
        parser = create_parser()

        # First, create a database
        args1 = parser.parse_args(['init', '--location', 'terminal', '--no-sample-data'])
        result1 = handle_init(args1)
        assert result1 == EXIT_SUCCESS

        # Now try to force reinit with mocked unlink failure
        args2 = parser.parse_args(['init', '--location', 'browser', '--no-sample-data', '--force'])

        with patch.object(Path, 'unlink') as mock_unlink:
            mock_unlink.side_effect = PermissionError("Permission denied: cannot delete database")

            result2 = handle_init(args2)

        # Should fail with EXIT_ERROR
        assert result2 == EXIT_ERROR

        # Error message should mention permission
        captured = capsys.readouterr()
        assert "Permission denied" in captured.err or "permission" in captured.err.lower()

    def test_init_database_creation_failure(self, temp_dir, monkeypatch, capsys):
        """
        General database creation failure should return EXIT_INTERNAL_ERROR.

        Tests that unexpected errors during duckdb.connect are caught and
        reported with a clear error message.
        """
        import duckdb as real_duckdb

        user_dir = temp_dir / ".billboard"
        user_dir.mkdir(parents=True, exist_ok=True)  # Pre-create directory
        monkeypatch.setattr('billboard.cli.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_CONFIG_FILE', user_dir / "config.json")
        monkeypatch.setattr('billboard.config.USER_DB_PATH', user_dir / "data.duckdb")

        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal', '--no-sample-data'])

        # Mock duckdb.connect at the duckdb module level (imported locally in handle_init)
        with patch.object(real_duckdb, 'connect', side_effect=Exception("Corrupted database file")):
            result = handle_init(args)

        # Should fail with EXIT_INTERNAL_ERROR
        assert result == EXIT_INTERNAL_ERROR

        # Error message should be informative
        captured = capsys.readouterr()
        assert "Error:" in captured.err or "failed" in captured.err.lower()

    def test_init_oserror_during_dir_creation(self, temp_dir, monkeypatch, capsys):
        """
        OSError during directory creation should return EXIT_INTERNAL_ERROR.

        Tests handling of non-permission OS errors like disk errors.
        """
        user_dir = temp_dir / ".billboard"
        monkeypatch.setattr('billboard.cli.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_DATA_DIR', user_dir)
        monkeypatch.setattr('billboard.config.USER_CONFIG_FILE', user_dir / "config.json")
        monkeypatch.setattr('billboard.config.USER_DB_PATH', user_dir / "data.duckdb")

        parser = create_parser()
        args = parser.parse_args(['init', '--location', 'terminal', '--no-sample-data'])

        # Mock ensure_billboard_dir to raise OSError (not PermissionError)
        with patch('billboard.cli.ensure_billboard_dir') as mock_ensure:
            mock_ensure.side_effect = OSError("Read-only file system")

            result = handle_init(args)

        # Should fail with EXIT_INTERNAL_ERROR (OSError is caught separately)
        assert result == EXIT_INTERNAL_ERROR

        # Error message should be present
        captured = capsys.readouterr()
        assert "Error:" in captured.err or "failed" in captured.err.lower()
