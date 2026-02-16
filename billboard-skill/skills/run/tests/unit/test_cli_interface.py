"""
Tests for CLI interface and argument parsing.

Tests cover:
- Command syntax: billboard post <chart_type> <query> [options]
- Subcommand structure: post, list-tables, create-table, drop-table
- Positional arguments: chart_type, query (under post subcommand)
- Options: --location, --render-type, --title, --description, --config
- Discovery options: --list-types, --list-renderers, --help, --version
- Argument validation and error handling

Spec reference: /specs/cli-subcommands.md
"""

import argparse
import pytest
import sys
from io import StringIO
from unittest.mock import patch, MagicMock

# Import the CLI module
from billboard.cli import create_parser, main, read_stdin_query
from billboard.constants import (
    SUPPORTED_CHART_TYPES,
    EXIT_SUCCESS,
    EXIT_ERROR,
)


class TestArgumentParser:
    """Tests for argparse configuration."""

    def test_parser_creation(self, arg_parser):
        """Parser can be created without errors."""
        assert arg_parser is not None
        assert arg_parser.prog == "billboard"

    def test_parser_description(self, arg_parser):
        """Parser has appropriate description."""
        assert "DuckDB" in arg_parser.description or "visualize" in arg_parser.description.lower()

    def test_render_subparser_epilog(self, arg_parser):
        """Post subparser has epilog with list-types hint."""
        # Get the post subparser
        subparsers_actions = [
            action for action in arg_parser._actions
            if isinstance(action, argparse._SubParsersAction)
        ]
        assert len(subparsers_actions) > 0
        render_parser = subparsers_actions[0].choices['post']
        assert "--list-types" in render_parser.epilog


class TestPositionalArguments:
    """Tests for positional argument handling."""

    def test_chart_type_positional(self, arg_parser):
        """chart_type is first positional argument under post."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1"])
        assert args.chart_type == "bar"

    def test_query_positional(self, arg_parser):
        """query is second positional argument under post."""
        args = arg_parser.parse_args(["post", "bar", "SELECT * FROM test"])
        assert args.query == "SELECT * FROM test"

    def test_chart_type_only(self, arg_parser):
        """chart_type can be provided without query under post."""
        args = arg_parser.parse_args(["post", "bar"])
        assert args.chart_type == "bar"
        assert args.query is None

    def test_render_no_arguments(self, arg_parser):
        """Post with no arguments results in None values."""
        args = arg_parser.parse_args(["post"])
        assert args.chart_type is None
        assert args.query is None

    def test_chart_type_case_preserved(self, arg_parser):
        """Chart type case is preserved for later normalization."""
        args = arg_parser.parse_args(["post", "BAR", "SELECT 1"])
        assert args.chart_type == "BAR"

    def test_query_with_spaces(self, arg_parser):
        """Query with spaces is parsed correctly."""
        query = "SELECT team, wins FROM standings WHERE season = 2024"
        args = arg_parser.parse_args(["post", "bar", query])
        assert args.query == query

    def test_query_with_quotes(self, arg_parser):
        """Query with quotes in value is handled."""
        query = "SELECT * FROM data WHERE name = 'test'"
        args = arg_parser.parse_args(["post", "bar", query])
        assert args.query == query


class TestLocationOption:
    """Tests for --location option."""

    def test_location_terminal(self, arg_parser):
        """--location terminal is accepted."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1", "--location", "terminal"])
        assert args.location == "terminal"

    def test_location_browser(self, arg_parser):
        """--location browser is accepted."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1", "--location", "browser"])
        assert args.location == "browser"

    def test_location_invalid_rejected(self, arg_parser):
        """Invalid location values are rejected by argparse."""
        with pytest.raises(SystemExit):
            arg_parser.parse_args(["post", "bar", "SELECT 1", "--location", "invalid"])

    def test_location_default_none(self, arg_parser):
        """Location defaults to None when not provided."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1"])
        assert args.location is None

    def test_location_before_chart_type(self, arg_parser):
        """Location can appear before chart type."""
        args = arg_parser.parse_args(["post", "--location", "terminal", "bar", "SELECT 1"])
        assert args.location == "terminal"
        assert args.chart_type == "bar"


class TestRenderTypeOption:
    """Tests for --render-type option."""

    def test_render_type_plotext(self, arg_parser):
        """--render-type plotext is accepted."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1", "--render-type", "plotext"])
        assert args.render_type == "plotext"

    def test_render_type_d3js(self, arg_parser):
        """--render-type d3js is accepted."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1", "--render-type", "d3js"])
        assert args.render_type == "d3js"

    def test_render_type_custom_terminal(self, arg_parser):
        """--render-type custom_terminal is accepted."""
        args = arg_parser.parse_args(["post", "icicle", "SELECT 1", "--render-type", "custom_terminal"])
        assert args.render_type == "custom_terminal"

    def test_render_type_default_none(self, arg_parser):
        """render_type defaults to None when not provided."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1"])
        assert args.render_type is None

    def test_render_type_any_value(self, arg_parser):
        """Any string value is accepted (validation happens later)."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1", "--render-type", "anything"])
        assert args.render_type == "anything"


class TestTitleOption:
    """Tests for --title option."""

    def test_title_simple(self, arg_parser):
        """--title accepts simple string."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1", "--title", "My Chart"])
        assert args.title == "My Chart"

    def test_title_with_spaces(self, arg_parser):
        """--title accepts string with spaces."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1", "--title", "Team Performance 2024"])
        assert args.title == "Team Performance 2024"

    def test_title_default_none(self, arg_parser):
        """title defaults to None when not provided."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1"])
        assert args.title is None


class TestDescriptionOption:
    """Tests for --description option."""

    def test_description_simple(self, arg_parser):
        """--description accepts simple string."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1", "--description", "A test chart"])
        assert args.description == "A test chart"

    def test_description_multiword(self, arg_parser):
        """--description accepts multi-word string."""
        desc = "This chart shows the performance metrics for Q1 2024"
        args = arg_parser.parse_args(["post", "bar", "SELECT 1", "--description", desc])
        assert args.description == desc

    def test_description_default_none(self, arg_parser):
        """description defaults to None when not provided."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1"])
        assert args.description is None


class TestConfigOption:
    """Tests for --config JSON option."""

    def test_config_simple_json(self, arg_parser):
        """--config accepts valid JSON string."""
        config = '{"color": "blue"}'
        args = arg_parser.parse_args(["post", "bar", "SELECT 1", "--config", config])
        assert args.config_json == config

    def test_config_complex_json(self, arg_parser):
        """--config accepts complex JSON string."""
        config = '{"color": "blue", "bins": 20, "labels": ["a", "b"]}'
        args = arg_parser.parse_args(["post", "bar", "SELECT 1", "--config", config])
        assert args.config_json == config

    def test_config_default_none(self, arg_parser):
        """config_json defaults to None when not provided."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1"])
        assert args.config_json is None

    def test_config_invalid_json_accepted(self, arg_parser):
        """Invalid JSON is accepted by parser (validation later)."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1", "--config", "not json"])
        assert args.config_json == "not json"


class TestDiscoveryOptions:
    """Tests for discovery command options."""

    def test_list_types_flag(self, arg_parser):
        """--list-types flag is recognized under post."""
        args = arg_parser.parse_args(["post", "--list-types"])
        assert args.list_types is True

    def test_list_renderers_flag(self, arg_parser):
        """--list-renderers flag is recognized under post."""
        args = arg_parser.parse_args(["post", "--list-renderers"])
        assert args.list_renderers is True

    def test_list_types_with_other_args(self, arg_parser):
        """--list-types can coexist with other args (handled in main)."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1", "--list-types"])
        assert args.list_types is True
        assert args.chart_type == "bar"

    def test_help_flag_top_level(self, arg_parser):
        """--help flag triggers help display at top level."""
        with pytest.raises(SystemExit) as exc_info:
            arg_parser.parse_args(["--help"])
        assert exc_info.value.code == 0

    def test_help_flag_render(self, arg_parser):
        """--help flag triggers help display for post subcommand."""
        with pytest.raises(SystemExit) as exc_info:
            arg_parser.parse_args(["post", "--help"])
        assert exc_info.value.code == 0


class TestVersionOption:
    """Tests for --version option."""

    def test_version_flag(self, arg_parser):
        """--version flag triggers version display."""
        with pytest.raises(SystemExit) as exc_info:
            arg_parser.parse_args(["--version"])
        assert exc_info.value.code == 0


class TestSubcommands:
    """Tests for subcommand structure."""

    def test_render_subcommand(self, arg_parser):
        """post subcommand is recognized."""
        args = arg_parser.parse_args(["post", "bar", "SELECT 1"])
        assert args.command == "post"

    def test_list_tables_subcommand(self, arg_parser):
        """list-tables subcommand is recognized."""
        args = arg_parser.parse_args(["list-tables"])
        assert args.command == "list-tables"

    def test_create_table_subcommand(self, arg_parser):
        """create-table subcommand is recognized."""
        args = arg_parser.parse_args(["create-table", "data.csv", "--table", "mytable", "--description", "Test data"])
        assert args.command == "create-table"

    def test_drop_table_subcommand(self, arg_parser):
        """drop-table subcommand is recognized."""
        args = arg_parser.parse_args(["drop-table", "mytable"])
        assert args.command == "drop-table"

    def test_no_subcommand(self, arg_parser):
        """No subcommand results in None command."""
        args = arg_parser.parse_args([])
        assert args.command is None


class TestCombinedOptions:
    """Tests for multiple options combined."""

    def test_all_options_combined(self, arg_parser):
        """All options can be combined."""
        args = arg_parser.parse_args([
            "post",
            "bar",
            "SELECT team, wins FROM standings",
            "--location", "terminal",
            "--render-type", "plotext",
            "--title", "Team Wins",
            "--description", "Shows wins by team",
            "--config", '{"color": "green"}',
        ])
        assert args.chart_type == "bar"
        assert args.query == "SELECT team, wins FROM standings"
        assert args.location == "terminal"
        assert args.render_type == "plotext"
        assert args.title == "Team Wins"
        assert args.description == "Shows wins by team"
        assert args.config_json == '{"color": "green"}'

    def test_options_before_positional(self, arg_parser):
        """Options can appear before positional arguments."""
        args = arg_parser.parse_args([
            "post",
            "--location", "browser",
            "line",
            "SELECT date, value FROM data",
        ])
        assert args.location == "browser"
        assert args.chart_type == "line"

    def test_options_before_positionals(self, arg_parser):
        """Options can appear before positional arguments."""
        args = arg_parser.parse_args([
            "post",
            "--title", "Data Points",
            "--location", "terminal",
            "scatter",
            "SELECT x, y FROM data",
        ])
        assert args.chart_type == "scatter"
        assert args.title == "Data Points"
        assert args.location == "terminal"


class TestMainFunction:
    """Tests for main() entry point behavior."""

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_main_returns_int(self, mock_render, mock_config, terminal_config):
        """main() returns integer exit code."""
        mock_config.return_value = terminal_config
        mock_render.return_value = EXIT_SUCCESS

        sys.argv = ["billboard", "post", "bar", "SELECT 1", "--location", "terminal"]
        result = main()

        assert isinstance(result, int)

    @patch("billboard.cli.load_config")
    def test_main_no_subcommand_error(self, mock_config, default_config):
        """main() returns error when no subcommand provided."""
        mock_config.return_value = default_config

        sys.argv = ["billboard"]
        result = main()

        assert result == EXIT_ERROR

    @patch("billboard.cli.load_config")
    def test_main_render_no_chart_type_error(self, mock_config, default_config):
        """main() returns error when post has no chart type."""
        mock_config.return_value = default_config

        sys.argv = ["billboard", "post"]
        result = main()

        assert result == EXIT_ERROR


class TestReadStdinQuery:
    """Tests for read_stdin_query function."""

    def test_stdin_tty_returns_none(self):
        """Returns None when stdin is a TTY."""
        with patch("sys.stdin") as mock_stdin:
            mock_stdin.isatty.return_value = True
            result = read_stdin_query()
            assert result is None

    def test_stdin_pipe_empty_returns_none(self):
        """Returns None when stdin pipe is empty."""
        with patch("sys.stdin") as mock_stdin:
            mock_stdin.isatty.return_value = False
            with patch("select.select", return_value=([], [], [])):
                result = read_stdin_query()
                assert result is None
