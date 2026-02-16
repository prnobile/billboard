"""
Tests for CLI discovery commands.

Tests cover:
- --list-types: Print supported chart types
- --list-renderers: Print supported renderers grouped by chart type
- --help: Print usage information
- --version: Print version information
- Output format and ordering

Spec reference: /specs/cli-interface.md
"""

import pytest
import sys
from io import StringIO
from unittest.mock import patch

from billboard.cli import (
    main,
    handle_list_types,
    handle_list_renderers,
    create_parser,
)
from billboard.constants import (
    SUPPORTED_CHART_TYPES,
    RENDERER_MATRIX,
    EXIT_SUCCESS,
)
from billboard import __version__


class TestListTypes:
    """Tests for --list-types command."""

    def test_list_types_returns_success(self):
        """--list-types returns exit code 0."""
        result = handle_list_types()
        assert result == EXIT_SUCCESS

    def test_list_types_output_contains_all_types(self, capsys):
        """--list-types outputs all supported chart types."""
        handle_list_types()
        captured = capsys.readouterr()

        for chart_type in SUPPORTED_CHART_TYPES:
            assert chart_type in captured.out

    def test_list_types_order_preserved(self, capsys):
        """--list-types preserves the defined order."""
        handle_list_types()
        captured = capsys.readouterr()
        lines = [line.strip() for line in captured.out.strip().split("\n") if line.strip()]

        assert lines == SUPPORTED_CHART_TYPES

    def test_list_types_one_per_line(self, capsys):
        """--list-types outputs one type per line."""
        handle_list_types()
        captured = capsys.readouterr()
        lines = [line for line in captured.out.split("\n") if line.strip()]

        assert len(lines) == len(SUPPORTED_CHART_TYPES)

    def test_list_types_no_extra_output(self, capsys):
        """--list-types has no extra formatting or headers."""
        handle_list_types()
        captured = capsys.readouterr()

        # Should not have descriptive text
        assert "supported" not in captured.out.lower()
        assert "chart" not in captured.out.lower()

    @pytest.mark.parametrize("chart_type", SUPPORTED_CHART_TYPES)
    def test_each_type_present(self, capsys, chart_type):
        """Each supported chart type is in the output."""
        handle_list_types()
        captured = capsys.readouterr()
        assert chart_type in captured.out


class TestListTypesViaCLI:
    """Tests for --list-types via main() entry point."""

    @patch("billboard.cli.load_config")
    def test_list_types_via_main(self, mock_config, capsys, default_config):
        """--list-types works via main entry point."""
        mock_config.return_value = default_config
        sys.argv = ["billboard", "post", "--list-types"]

        result = main()

        assert result == EXIT_SUCCESS
        captured = capsys.readouterr()
        assert "bar" in captured.out

    @patch("billboard.cli.load_config")
    def test_list_types_ignores_other_args(self, mock_config, capsys, default_config):
        """--list-types is processed even with other arguments."""
        mock_config.return_value = default_config
        sys.argv = ["billboard", "post", "bar", "SELECT 1", "--list-types"]

        result = main()

        # Should list types, not try to render
        assert result == EXIT_SUCCESS
        captured = capsys.readouterr()
        for chart_type in SUPPORTED_CHART_TYPES:
            assert chart_type in captured.out


class TestListRenderers:
    """Tests for --list-renderers command."""

    def test_list_renderers_returns_success(self):
        """--list-renderers returns exit code 0."""
        result = handle_list_renderers()
        assert result == EXIT_SUCCESS

    def test_list_renderers_has_terminal_section(self, capsys):
        """--list-renderers has TERMINAL section."""
        handle_list_renderers()
        captured = capsys.readouterr()
        assert "TERMINAL" in captured.out.upper()

    def test_list_renderers_has_browser_section(self, capsys):
        """--list-renderers has BROWSER section."""
        handle_list_renderers()
        captured = capsys.readouterr()
        assert "BROWSER" in captured.out.upper()

    def test_list_renderers_terminal_before_browser(self, capsys):
        """Terminal section appears before browser section."""
        handle_list_renderers()
        captured = capsys.readouterr()

        terminal_pos = captured.out.upper().find("TERMINAL")
        browser_pos = captured.out.upper().find("BROWSER")

        assert terminal_pos < browser_pos

    def test_list_renderers_shows_plotext(self, capsys):
        """--list-renderers shows plotext renderer."""
        handle_list_renderers()
        captured = capsys.readouterr()
        assert "plotext" in captured.out

    def test_list_renderers_shows_d3js(self, capsys):
        """--list-renderers shows d3js renderer."""
        handle_list_renderers()
        captured = capsys.readouterr()
        assert "d3js" in captured.out

    def test_list_renderers_shows_icicle(self, capsys):
        """--list-renderers shows icicle chart type."""
        handle_list_renderers()
        captured = capsys.readouterr()
        assert "icicle" in captured.out

    def test_list_renderers_bar_terminal_plotext(self, capsys):
        """bar chart shows plotext for terminal."""
        handle_list_renderers()
        captured = capsys.readouterr()

        # In terminal section, bar should have plotext
        lines = captured.out.split("\n")
        in_terminal = False
        for line in lines:
            if "TERMINAL" in line.upper():
                in_terminal = True
            elif "BROWSER" in line.upper():
                in_terminal = False

            if in_terminal and "bar" in line.lower():
                assert "plotext" in line

    def test_list_renderers_all_browser_d3js(self, capsys):
        """All browser chart types show d3js."""
        handle_list_renderers()
        captured = capsys.readouterr()

        lines = captured.out.split("\n")
        in_browser = False
        for line in lines:
            if "BROWSER" in line.upper() and ":" in line and line.strip().endswith(":"):
                # This is the BROWSER: header line
                in_browser = True
                continue
            elif "TERMINAL" in line.upper():
                in_browser = False

            if in_browser and ":" in line and not line.strip().endswith(":"):
                # Chart line has renderer (format: "  chart_type: renderer")
                assert "d3js" in line


class TestListRenderersViaCLI:
    """Tests for --list-renderers via main() entry point."""

    @patch("billboard.cli.load_config")
    def test_list_renderers_via_main(self, mock_config, capsys, default_config):
        """--list-renderers works via main entry point."""
        mock_config.return_value = default_config
        sys.argv = ["billboard", "post", "--list-renderers"]

        result = main()

        assert result == EXIT_SUCCESS
        captured = capsys.readouterr()
        assert "TERMINAL" in captured.out.upper()
        assert "BROWSER" in captured.out.upper()


class TestHelp:
    """Tests for --help command."""

    def test_help_exits_zero(self):
        """--help exits with code 0."""
        parser = create_parser()
        with pytest.raises(SystemExit) as exc_info:
            parser.parse_args(["--help"])
        assert exc_info.value.code == 0

    def test_help_shows_usage(self, capsys):
        """--help shows usage information."""
        parser = create_parser()
        try:
            parser.parse_args(["--help"])
        except SystemExit:
            pass

        captured = capsys.readouterr()
        assert "usage:" in captured.out.lower() or "billboard" in captured.out

    def test_render_help_shows_chart_type(self, capsys):
        """post --help mentions chart_type argument."""
        parser = create_parser()
        try:
            parser.parse_args(["post", "--help"])
        except SystemExit:
            pass

        captured = capsys.readouterr()
        assert "chart_type" in captured.out or "chart" in captured.out.lower()

    def test_render_help_shows_query(self, capsys):
        """post --help mentions query argument."""
        parser = create_parser()
        try:
            parser.parse_args(["post", "--help"])
        except SystemExit:
            pass

        captured = capsys.readouterr()
        assert "query" in captured.out.lower()

    def test_render_help_shows_location_option(self, capsys):
        """post --help mentions --location option."""
        parser = create_parser()
        try:
            parser.parse_args(["post", "--help"])
        except SystemExit:
            pass

        captured = capsys.readouterr()
        assert "--location" in captured.out

    def test_render_help_shows_list_types(self, capsys):
        """post --help mentions --list-types option."""
        parser = create_parser()
        try:
            parser.parse_args(["post", "--help"])
        except SystemExit:
            pass

        captured = capsys.readouterr()
        assert "--list-types" in captured.out


class TestVersion:
    """Tests for --version command."""

    def test_version_exits_zero(self):
        """--version exits with code 0."""
        parser = create_parser()
        with pytest.raises(SystemExit) as exc_info:
            parser.parse_args(["--version"])
        assert exc_info.value.code == 0

    def test_version_shows_version_number(self, capsys):
        """--version shows version number."""
        parser = create_parser()
        try:
            parser.parse_args(["--version"])
        except SystemExit:
            pass

        captured = capsys.readouterr()
        assert __version__ in captured.out

    def test_version_shows_program_name(self, capsys):
        """--version shows program name."""
        parser = create_parser()
        try:
            parser.parse_args(["--version"])
        except SystemExit:
            pass

        captured = capsys.readouterr()
        assert "billboard" in captured.out


class TestDiscoveryPriority:
    """Tests for discovery command priority."""

    @patch("billboard.cli.load_config")
    def test_list_types_before_validation(self, mock_config, default_config):
        """--list-types is processed before chart type validation."""
        mock_config.return_value = default_config
        # Invalid chart type, but --list-types should still work
        sys.argv = ["billboard", "post", "invalid_type", "--list-types"]

        result = main()
        assert result == EXIT_SUCCESS

    @patch("billboard.cli.load_config")
    def test_list_renderers_before_validation(self, mock_config, default_config):
        """--list-renderers is processed before chart type validation."""
        mock_config.return_value = default_config
        # Invalid chart type, but --list-renderers should still work
        sys.argv = ["billboard", "post", "invalid_type", "--list-renderers"]

        result = main()
        assert result == EXIT_SUCCESS

    @patch("billboard.cli.load_config")
    def test_list_types_takes_precedence(self, mock_config, capsys, default_config):
        """--list-types takes precedence over --list-renderers."""
        mock_config.return_value = default_config
        sys.argv = ["billboard", "post", "--list-types", "--list-renderers"]

        result = main()

        assert result == EXIT_SUCCESS
        captured = capsys.readouterr()
        # Should be list-types output (one per line)
        lines = [l.strip() for l in captured.out.strip().split("\n") if l.strip()]
        # list-types has just chart names, list-renderers has sections
        assert lines[0] in SUPPORTED_CHART_TYPES


class TestOutputFormat:
    """Tests for output format consistency."""

    def test_list_types_stdout_only(self, capsys):
        """--list-types writes to stdout only."""
        handle_list_types()
        captured = capsys.readouterr()

        assert captured.out  # Has stdout
        assert not captured.err  # No stderr

    def test_list_renderers_stdout_only(self, capsys):
        """--list-renderers writes to stdout only."""
        handle_list_renderers()
        captured = capsys.readouterr()

        assert captured.out  # Has stdout
        assert not captured.err  # No stderr

    def test_list_types_no_ansi(self, capsys):
        """--list-types output has no ANSI escape codes."""
        handle_list_types()
        captured = capsys.readouterr()

        # ANSI codes start with ESC (\\x1b or \\033)
        assert "\x1b" not in captured.out
        assert "\033" not in captured.out

    def test_list_renderers_no_ansi(self, capsys):
        """--list-renderers output has no ANSI escape codes."""
        handle_list_renderers()
        captured = capsys.readouterr()

        assert "\x1b" not in captured.out
        assert "\033" not in captured.out
