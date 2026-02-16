"""
Tests for CLI stdin query handling.

Tests cover:
- Reading queries from stdin (piped input)
- Stdin vs argument priority
- Non-blocking stdin reading
- TTY detection
- Empty stdin handling
- Multi-line queries from stdin

Spec reference: /specs/cli-interface.md
"""

import pytest
import sys
import select
from io import StringIO
from unittest.mock import patch, MagicMock

from billboard.cli import main, read_stdin_query
from billboard.constants import EXIT_SUCCESS, EXIT_ERROR


class TestReadStdinQuery:
    """Tests for read_stdin_query function."""

    def test_tty_returns_none(self):
        """When stdin is a TTY, returns None."""
        with patch("sys.stdin") as mock_stdin:
            mock_stdin.isatty.return_value = True
            result = read_stdin_query()
            assert result is None

    def test_empty_pipe_returns_none(self):
        """When stdin pipe is empty, returns None."""
        with patch("sys.stdin") as mock_stdin:
            mock_stdin.isatty.return_value = False
            with patch("select.select", return_value=([], [], [])):
                result = read_stdin_query()
                assert result is None

    def test_pipe_with_query_returns_query(self):
        """When stdin pipe has data, returns the query."""
        mock_stdin = StringIO("SELECT * FROM test")
        mock_stdin.isatty = lambda: False

        with patch("sys.stdin", mock_stdin):
            with patch("select.select", return_value=([mock_stdin], [], [])):
                result = read_stdin_query()
                assert result == "SELECT * FROM test"

    def test_strips_whitespace(self):
        """Strips leading/trailing whitespace from stdin query."""
        mock_stdin = StringIO("  SELECT * FROM test  \n")
        mock_stdin.isatty = lambda: False

        with patch("sys.stdin", mock_stdin):
            with patch("select.select", return_value=([mock_stdin], [], [])):
                result = read_stdin_query()
                assert result == "SELECT * FROM test"

    def test_multiline_query(self):
        """Handles multi-line queries from stdin."""
        query = """SELECT
            category,
            COUNT(*) as count
        FROM data
        GROUP BY category"""

        mock_stdin = StringIO(query)
        mock_stdin.isatty = lambda: False

        with patch("sys.stdin", mock_stdin):
            with patch("select.select", return_value=([mock_stdin], [], [])):
                result = read_stdin_query()
                assert "SELECT" in result
                assert "GROUP BY" in result

    def test_exception_returns_none(self):
        """Returns None when select raises exception."""
        with patch("sys.stdin") as mock_stdin:
            mock_stdin.isatty.return_value = False
            with patch("select.select", side_effect=OSError("Select failed")):
                result = read_stdin_query()
                assert result is None


class TestStdinPriority:
    """Tests for stdin vs argument priority."""

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_argument_takes_priority(self, mock_render, mock_config, terminal_config):
        """Query argument takes priority over stdin."""
        mock_config.return_value = terminal_config
        mock_render.return_value = EXIT_SUCCESS

        # Provide query via argument
        sys.argv = ["billboard", "post", "bar", "SELECT arg FROM t", "--location", "terminal"]

        # Also provide via stdin
        with patch("billboard.cli.read_stdin_query", return_value="SELECT stdin FROM t"):
            main()

        # Should use the argument query, not stdin
        call_kwargs = mock_render.call_args[1]
        assert call_kwargs["query"] == "SELECT arg FROM t"

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_stdin_used_when_no_argument(self, mock_render, mock_config, terminal_config):
        """Stdin query used when argument not provided."""
        mock_config.return_value = terminal_config
        mock_render.return_value = EXIT_SUCCESS

        # No query argument
        sys.argv = ["billboard", "post", "bar", "--location", "terminal"]

        # Provide via stdin
        with patch("billboard.cli.read_stdin_query", return_value="SELECT stdin FROM t"):
            main()

        # Should use stdin query
        call_kwargs = mock_render.call_args[1]
        assert call_kwargs["query"] == "SELECT stdin FROM t"


class TestStdinMissingQuery:
    """Tests for missing query scenarios."""

    @patch("billboard.cli.load_config")
    def test_no_query_no_stdin_error(self, mock_config, terminal_config, capsys):
        """Error when neither argument nor stdin has query."""
        mock_config.return_value = terminal_config

        sys.argv = ["billboard", "post", "bar", "--location", "terminal"]

        with patch("billboard.cli.read_stdin_query", return_value=None):
            result = main()

        assert result == EXIT_ERROR
        captured = capsys.readouterr()
        assert "query" in captured.err.lower()

    @patch("billboard.cli.load_config")
    def test_empty_stdin_error(self, mock_config, terminal_config, capsys):
        """Error when stdin is empty string."""
        mock_config.return_value = terminal_config

        sys.argv = ["billboard", "post", "bar", "--location", "terminal"]

        with patch("billboard.cli.read_stdin_query", return_value=""):
            result = main()

        assert result == EXIT_ERROR


class TestStdinQueryTypes:
    """Tests for different query types via stdin."""

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_simple_select(self, mock_render, mock_config, terminal_config):
        """Simple SELECT works via stdin."""
        mock_config.return_value = terminal_config
        mock_render.return_value = EXIT_SUCCESS

        sys.argv = ["billboard", "post", "bar", "--location", "terminal"]

        with patch("billboard.cli.read_stdin_query", return_value="SELECT a, b FROM t"):
            result = main()

        assert result == EXIT_SUCCESS

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_cte_query(self, mock_render, mock_config, terminal_config):
        """CTE (WITH clause) works via stdin."""
        mock_config.return_value = terminal_config
        mock_render.return_value = EXIT_SUCCESS

        query = "WITH cte AS (SELECT 1 as x) SELECT * FROM cte"
        sys.argv = ["billboard", "post", "bar", "--location", "terminal"]

        with patch("billboard.cli.read_stdin_query", return_value=query):
            result = main()

        assert result == EXIT_SUCCESS

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_complex_query(self, mock_render, mock_config, terminal_config):
        """Complex query with JOINs works via stdin."""
        mock_config.return_value = terminal_config
        mock_render.return_value = EXIT_SUCCESS

        query = """
        SELECT t1.category, SUM(t2.value) as total
        FROM table1 t1
        JOIN table2 t2 ON t1.id = t2.table1_id
        WHERE t1.active = true
        GROUP BY t1.category
        HAVING total > 100
        ORDER BY total DESC
        LIMIT 10
        """
        sys.argv = ["billboard", "post", "bar", "--location", "terminal"]

        with patch("billboard.cli.read_stdin_query", return_value=query):
            result = main()

        assert result == EXIT_SUCCESS


class TestStdinValidation:
    """Tests for stdin query validation."""

    @patch("billboard.cli.load_config")
    def test_invalid_sql_rejected(self, mock_config, terminal_config, capsys):
        """Invalid SQL via stdin is rejected."""
        mock_config.return_value = terminal_config

        sys.argv = ["billboard", "post", "bar", "--location", "terminal"]

        with patch("billboard.cli.read_stdin_query", return_value="INSERT INTO t VALUES (1)"):
            result = main()

        assert result == EXIT_ERROR
        captured = capsys.readouterr()
        assert "SELECT" in captured.err

    @patch("billboard.cli.load_config")
    def test_whitespace_only_rejected(self, mock_config, terminal_config, capsys):
        """Whitespace-only stdin is rejected."""
        mock_config.return_value = terminal_config

        sys.argv = ["billboard", "post", "bar", "--location", "terminal"]

        with patch("billboard.cli.read_stdin_query", return_value="   \n\t   "):
            result = main()

        assert result == EXIT_ERROR


class TestStdinWithOptions:
    """Tests for stdin combined with CLI options."""

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_stdin_with_title(self, mock_render, mock_config, terminal_config):
        """Stdin query works with --title option."""
        mock_config.return_value = terminal_config
        mock_render.return_value = EXIT_SUCCESS

        sys.argv = [
            "billboard", "post", "bar",
            "--location", "terminal",
            "--title", "My Chart"
        ]

        with patch("billboard.cli.read_stdin_query", return_value="SELECT a, b FROM t"):
            main()

        call_kwargs = mock_render.call_args[1]
        assert call_kwargs["query"] == "SELECT a, b FROM t"
        assert call_kwargs["title"] == "My Chart"

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_stdin_with_config(self, mock_render, mock_config, terminal_config):
        """Stdin query works with --config option."""
        mock_config.return_value = terminal_config
        mock_render.return_value = EXIT_SUCCESS

        sys.argv = [
            "billboard", "post", "bar",
            "--location", "terminal",
            "--config", '{"color": "blue"}'
        ]

        with patch("billboard.cli.read_stdin_query", return_value="SELECT a, b FROM t"):
            main()

        call_kwargs = mock_render.call_args[1]
        assert call_kwargs["query"] == "SELECT a, b FROM t"
        assert call_kwargs["config"] == {"color": "blue"}


class TestStdinEdgeCases:
    """Tests for stdin edge cases."""

    def test_stdin_with_semicolon(self):
        """Query with trailing semicolon is handled."""
        mock_stdin = StringIO("SELECT * FROM test;")
        mock_stdin.isatty = lambda: False

        with patch("sys.stdin", mock_stdin):
            with patch("select.select", return_value=([mock_stdin], [], [])):
                result = read_stdin_query()
                assert result == "SELECT * FROM test;"

    def test_stdin_with_unicode(self):
        """Query with unicode characters is handled."""
        query = "SELECT name FROM users WHERE name = 'café'"
        mock_stdin = StringIO(query)
        mock_stdin.isatty = lambda: False

        with patch("sys.stdin", mock_stdin):
            with patch("select.select", return_value=([mock_stdin], [], [])):
                result = read_stdin_query()
                assert result == query
                assert "café" in result

    def test_stdin_with_newlines(self):
        """Query with embedded newlines is handled."""
        query = "SELECT *\nFROM table\nWHERE x > 5"
        mock_stdin = StringIO(query)
        mock_stdin.isatty = lambda: False

        with patch("sys.stdin", mock_stdin):
            with patch("select.select", return_value=([mock_stdin], [], [])):
                result = read_stdin_query()
                assert "\n" in result


class TestStdinPipeScenarios:
    """Tests simulating common pipe scenarios."""

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_echo_pipe(self, mock_render, mock_config, terminal_config):
        """Simulates: echo "SELECT ..." | billboard post bar"""
        mock_config.return_value = terminal_config
        mock_render.return_value = EXIT_SUCCESS

        sys.argv = ["billboard", "post", "bar", "--location", "terminal"]

        with patch("billboard.cli.read_stdin_query", return_value="SELECT category, value FROM data"):
            result = main()

        assert result == EXIT_SUCCESS
        call_kwargs = mock_render.call_args[1]
        assert "SELECT" in call_kwargs["query"]

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_heredoc_pipe(self, mock_render, mock_config, terminal_config):
        """Simulates heredoc piped input."""
        mock_config.return_value = terminal_config
        mock_render.return_value = EXIT_SUCCESS

        heredoc_query = """SELECT
    category,
    COUNT(*) as count,
    AVG(value) as avg_value
FROM data
WHERE active = true
GROUP BY category
HAVING count > 5
ORDER BY avg_value DESC
LIMIT 10"""

        sys.argv = ["billboard", "post", "bar", "--location", "terminal"]

        with patch("billboard.cli.read_stdin_query", return_value=heredoc_query):
            result = main()

        assert result == EXIT_SUCCESS
        call_kwargs = mock_render.call_args[1]
        assert "GROUP BY" in call_kwargs["query"]
        assert "LIMIT 10" in call_kwargs["query"]

    @patch("billboard.cli.load_config")
    @patch("billboard.cli.render_terminal")
    def test_cat_file_pipe(self, mock_render, mock_config, terminal_config):
        """Simulates: cat query.sql | billboard post bar"""
        mock_config.return_value = terminal_config
        mock_render.return_value = EXIT_SUCCESS

        file_content = "SELECT agency, COUNT(*) as requests FROM nyc_311 GROUP BY agency LIMIT 20"

        sys.argv = ["billboard", "post", "bar", "--location", "terminal"]

        with patch("billboard.cli.read_stdin_query", return_value=file_content):
            result = main()

        assert result == EXIT_SUCCESS


