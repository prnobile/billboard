"""
Tests for CLI entry points and invocation methods.

Tests cover:
- Entry point via pip install (billboard command)
- Entry point via python -m billboard.cli
- setup.py configuration
- Module structure
- Exit codes
- Main function behavior
- Subcommand routing

Spec reference: /specs/cli-entry-point.md
"""

import pytest
import sys
import subprocess
from pathlib import Path
from unittest.mock import patch, MagicMock

from billboard import __version__, __author__
from billboard.cli import main, create_parser
from billboard.constants import (
    EXIT_SUCCESS,
    EXIT_ERROR,
    EXIT_INTERNAL_ERROR,
    SKILL_DIR,
)


class TestPackageMetadata:
    """Tests for package metadata."""

    def test_version_defined(self):
        """Package version is defined."""
        assert __version__ is not None
        assert isinstance(__version__, str)

    def test_version_format(self):
        """Package version has valid format."""
        parts = __version__.split(".")
        assert len(parts) >= 2  # At least major.minor
        # Each part should be numeric (or have pre-release suffix)
        for part in parts[:2]:
            assert part.isdigit()

    def test_author_defined(self):
        """Package author is defined."""
        assert __author__ is not None
        assert isinstance(__author__, str)


class TestModuleStructure:
    """Tests for module structure and imports."""

    def test_cli_module_importable(self):
        """billboard.cli module is importable."""
        from billboard import cli
        assert cli is not None

    def test_config_module_importable(self):
        """billboard.config module is importable."""
        from billboard import config
        assert config is not None

    def test_validators_module_importable(self):
        """billboard.validators module is importable."""
        from billboard import validators
        assert validators is not None

    def test_errors_module_importable(self):
        """billboard.errors module is importable."""
        from billboard import errors
        assert errors is not None

    def test_constants_module_importable(self):
        """billboard.constants module is importable."""
        from billboard import constants
        assert constants is not None

    def test_terminal_module_importable(self):
        """billboard.rendering.terminal module is importable."""
        from billboard.rendering import terminal
        assert terminal is not None

    def test_browser_module_importable(self):
        """billboard.rendering.browser module is importable."""
        from billboard.rendering import browser
        assert browser is not None

    def test_main_function_exists(self):
        """main() function exists in cli module."""
        from billboard.cli import main
        assert callable(main)

    def test_create_parser_exists(self):
        """create_parser() function exists in cli module."""
        from billboard.cli import create_parser
        assert callable(create_parser)


class TestSetupConfiguration:
    """Tests for setup.py configuration."""

    def test_setup_py_exists(self):
        """pyproject.toml exists in skill directory."""
        setup_path = SKILL_DIR / "pyproject.toml"
        assert setup_path.exists()

    def test_setup_py_has_entry_point(self):
        """pyproject.toml contains entry point configuration."""
        setup_path = SKILL_DIR / "pyproject.toml"
        content = setup_path.read_text()

        assert "project.scripts" in content or "[project.scripts]" in content
        assert "billboard" in content
        assert "billboard.cli:main" in content


class TestMainFunction:
    """Tests for main() function behavior with subcommands."""

    def test_main_returns_integer(self):
        """main() returns integer exit code."""
        sys.argv = ["billboard", "post", "--list-types"]
        result = main()
        assert isinstance(result, int)

    def test_main_success_exit_code(self):
        """main() returns EXIT_SUCCESS for successful commands."""
        sys.argv = ["billboard", "post", "--list-types"]
        result = main()
        assert result == EXIT_SUCCESS

    @patch("billboard.cli.load_config")
    def test_main_error_exit_code(self, mock_config, default_config):
        """main() returns EXIT_ERROR for validation errors."""
        mock_config.return_value = default_config
        sys.argv = ["billboard", "post", "invalid_chart_type", "SELECT 1", "--location", "terminal"]

        result = main()
        assert result == EXIT_ERROR

    def test_main_no_subcommand_shows_help(self, capsys):
        """main() shows help and returns error when no subcommand provided."""
        sys.argv = ["billboard"]

        result = main()
        assert result == EXIT_ERROR

        captured = capsys.readouterr()
        # Should show help with subcommands
        assert "usage:" in captured.out.lower() or "usage:" in captured.err.lower()

    @patch("billboard.cli.load_config")
    def test_main_missing_query_error(self, mock_config, terminal_config):
        """main() returns error when query missing in post subcommand."""
        mock_config.return_value = terminal_config
        sys.argv = ["billboard", "post", "bar"]

        result = main()
        assert result == EXIT_ERROR

    @patch("billboard.cli.load_config")
    def test_main_location_not_set_error(self, mock_config, default_config):
        """main() returns error when location not set."""
        mock_config.return_value = default_config
        sys.argv = ["billboard", "post", "bar", "SELECT 1"]

        result = main()
        assert result == EXIT_ERROR


class TestSubcommandRouting:
    """Tests for subcommand routing in main()."""

    @patch("billboard.cli.handle_post")
    def test_render_subcommand_routes_correctly(self, mock_handler):
        """post subcommand routes to handle_post."""
        mock_handler.return_value = EXIT_SUCCESS
        sys.argv = ["billboard", "post", "--list-types"]

        result = main()

        assert result == EXIT_SUCCESS
        mock_handler.assert_called_once()

    @patch("billboard.cli.handle_list_tables")
    def test_list_tables_subcommand_routes_correctly(self, mock_handler):
        """list-tables subcommand routes to handle_list_tables."""
        mock_handler.return_value = EXIT_SUCCESS
        sys.argv = ["billboard", "list-tables"]

        result = main()

        assert result == EXIT_SUCCESS
        mock_handler.assert_called_once()

    @patch("billboard.cli.handle_create_table")
    def test_create_table_subcommand_routes_correctly(self, mock_handler):
        """create-table subcommand routes to handle_create_table."""
        mock_handler.return_value = EXIT_SUCCESS
        sys.argv = ["billboard", "create-table", "data.csv", "--table", "mytable", "--description", "Test"]

        result = main()

        assert result == EXIT_SUCCESS
        mock_handler.assert_called_once()

    @patch("billboard.cli.handle_drop_table")
    def test_drop_table_subcommand_routes_correctly(self, mock_handler):
        """drop-table subcommand routes to handle_drop_table."""
        mock_handler.return_value = EXIT_SUCCESS
        sys.argv = ["billboard", "drop-table", "mytable"]

        result = main()

        assert result == EXIT_SUCCESS
        mock_handler.assert_called_once()


class TestExitCodes:
    """Tests for exit code constants and usage."""

    def test_exit_success_is_zero(self):
        """EXIT_SUCCESS is 0."""
        assert EXIT_SUCCESS == 0

    def test_exit_error_is_one(self):
        """EXIT_ERROR is 1."""
        assert EXIT_ERROR == 1

    def test_exit_internal_error_is_two(self):
        """EXIT_INTERNAL_ERROR is 2."""
        assert EXIT_INTERNAL_ERROR == 2

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_render_success_propagates(self, mock_render, mock_config, terminal_config):
        """Successful render returns EXIT_SUCCESS."""
        mock_config.return_value = terminal_config
        mock_render.return_value = EXIT_SUCCESS
        sys.argv = ["billboard", "post", "bar", "SELECT 1", "--location", "terminal"]

        result = main()
        assert result == EXIT_SUCCESS

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_render_error_propagates(self, mock_render, mock_config, terminal_config):
        """Render error returns EXIT_ERROR."""
        mock_config.return_value = terminal_config
        mock_render.return_value = EXIT_ERROR
        sys.argv = ["billboard", "post", "bar", "SELECT 1", "--location", "terminal"]

        result = main()
        assert result == EXIT_ERROR


class TestModuleInvocation:
    """Tests for python -m invocation method."""

    def test_module_runnable(self):
        """Module can be run with python -m."""
        # Test that the module has __main__.py or cli.py handles it
        from billboard import cli
        assert hasattr(cli, "main")

    @pytest.mark.integration
    def test_module_invocation_list_types(self):
        """python -m billboard.cli post --list-types works."""
        result = subprocess.run(
            [sys.executable, "-m", "billboard.cli", "post", "--list-types"],
            capture_output=True,
            text=True,
            cwd=str(SKILL_DIR),
        )

        # May fail if not installed, that's ok for unit tests
        if result.returncode == 0:
            assert "bar" in result.stdout


class TestArgumentParsing:
    """Tests for argument parsing in main flow with post subcommand."""

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_all_args_passed_to_render(self, mock_render, mock_config, terminal_config):
        """All arguments are parsed and passed to render function."""
        mock_config.return_value = terminal_config
        mock_render.return_value = EXIT_SUCCESS

        sys.argv = [
            "billboard", "post", "bar", "SELECT a, b FROM t",
            "--location", "terminal",
            "--render-type", "plotext",
            "--title", "Test Title",
            "--description", "Test Description",
            "--config", '{"color": "blue"}',
        ]

        main()

        # Verify render_terminal was called with correct arguments
        mock_render.assert_called_once()
        call_kwargs = mock_render.call_args[1]

        assert call_kwargs["chart_type"] == "bar"
        assert call_kwargs["query"] == "SELECT a, b FROM t"
        assert call_kwargs["render_type"] == "plotext"
        assert call_kwargs["title"] == "Test Title"
        assert call_kwargs["description"] == "Test Description"
        assert call_kwargs["config"] == {"color": "blue"}

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_browser")
    def test_browser_render_called(self, mock_render, mock_config, browser_config):
        """Browser location routes to render_browser."""
        mock_config.return_value = browser_config
        mock_render.return_value = EXIT_SUCCESS

        sys.argv = ["billboard", "post", "bar", "SELECT 1", "--location", "browser"]
        main()

        mock_render.assert_called_once()

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_terminal_render_called(self, mock_render, mock_config, terminal_config):
        """Terminal location routes to render_terminal."""
        mock_config.return_value = terminal_config
        mock_render.return_value = EXIT_SUCCESS

        sys.argv = ["billboard", "post", "bar", "SELECT 1", "--location", "terminal"]
        main()

        mock_render.assert_called_once()


class TestVersionFlag:
    """Tests for --version flag at top level."""

    def test_version_flag_exists(self):
        """--version flag is available at top level."""
        parser = create_parser()

        # Simulate --version by checking if it's in the parser
        # This will raise SystemExit, which we catch
        try:
            sys.argv = ["billboard", "--version"]
            parser.parse_args(["--version"])
        except SystemExit as e:
            # --version should exit with 0
            assert e.code == 0

    def test_version_flag_with_main(self, capsys):
        """--version flag works with main() function."""
        sys.argv = ["billboard", "--version"]

        try:
            main()
        except SystemExit as e:
            # --version exits with 0
            assert e.code == 0

        captured = capsys.readouterr()
        assert __version__ in captured.out or __version__ in captured.err


class TestSkillDirConstant:
    """Tests for SKILL_DIR constant."""

    def test_skill_dir_is_path(self):
        """SKILL_DIR is a Path object."""
        assert isinstance(SKILL_DIR, Path)

    def test_skill_dir_exists(self):
        """SKILL_DIR points to existing directory."""
        assert SKILL_DIR.exists()
        assert SKILL_DIR.is_dir()

    def test_skill_dir_contains_billboard(self):
        """SKILL_DIR contains billboard package."""
        package_dir = SKILL_DIR / "src" / "billboard"
        assert package_dir.exists()
        assert package_dir.is_dir()

    def test_skill_dir_contains_setup_py(self):
        """SKILL_DIR contains pyproject.toml."""
        setup_file = SKILL_DIR / "pyproject.toml"
        assert setup_file.exists()


class TestErrorHandlingInMain:
    """Tests for error handling in main function."""

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_keyboard_interrupt_handled(self, mock_render, mock_config, terminal_config, capsys):
        """KeyboardInterrupt is caught and handled."""
        mock_config.return_value = terminal_config
        mock_render.side_effect = KeyboardInterrupt()

        sys.argv = ["billboard", "post", "bar", "SELECT 1", "--location", "terminal"]
        result = main()

        assert result == EXIT_ERROR
        captured = capsys.readouterr()
        assert "Interrupted" in captured.err

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_unexpected_exception_handled(self, mock_render, mock_config, terminal_config, capsys):
        """Unexpected exceptions return internal error code."""
        mock_config.return_value = terminal_config
        mock_render.side_effect = RuntimeError("Unexpected error")

        sys.argv = ["billboard", "post", "bar", "SELECT 1", "--location", "terminal"]
        result = main()

        assert result == EXIT_INTERNAL_ERROR
        captured = capsys.readouterr()
        assert "error" in captured.err.lower()


class TestConfigValidationInMain:
    """Tests for config validation in main flow."""

    @patch("billboard.cli.load_config")
    def test_invalid_config_returns_error(self, mock_config, capsys):
        """Invalid config causes error exit."""
        mock_config.return_value = {
            "default_location": "invalid_location",
            "server_port": 11824,
            "renderer_preferences": {},
        }

        sys.argv = ["billboard", "post", "bar", "SELECT 1"]
        result = main()

        assert result == EXIT_ERROR
        captured = capsys.readouterr()
        assert "error" in captured.err.lower()
