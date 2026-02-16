"""
Tests for CLI input validation.

Tests cover:
- Chart type validation
- Location validation
- Render type validation
- Combination validation (chart_type + location + render_type)
- JSON config validation
- SQL query validation
- Icicle config validation
- Data validation for chart types

Spec references:
- /specs/cli-interface.md
- /specs/error-handling.md
- /specs/chart-types.md
- /specs/renderer-routing.md
"""

import pytest
from typing import Dict, Any, List

from billboard.validators import (
    validate_chart_type,
    validate_location,
    validate_render_type,
    validate_combination,
    validate_json_config,
    validate_sql_query,
    validate_icicle_config,
    validate_data_for_chart,
    get_supported_chart_types,
    get_supported_renderers,
)
from billboard.constants import (
    SUPPORTED_CHART_TYPES,
    UNSUPPORTED_CHART_TYPES,
    RENDERER_MATRIX,
    VALID_LOCATIONS,
)


class TestValidateChartType:
    """Tests for chart type validation."""

    @pytest.mark.parametrize("chart_type", SUPPORTED_CHART_TYPES)
    def test_supported_chart_types_valid(self, chart_type):
        """All supported chart types pass validation."""
        is_valid, error = validate_chart_type(chart_type)
        assert is_valid is True
        assert error is None

    @pytest.mark.parametrize("chart_type", SUPPORTED_CHART_TYPES)
    def test_supported_chart_types_case_insensitive(self, chart_type):
        """Chart type validation is case insensitive."""
        is_valid, error = validate_chart_type(chart_type.upper())
        assert is_valid is True

    def test_pivot_rejected_with_suggestion(self):
        """pivot chart type is rejected with helpful suggestion."""
        is_valid, error = validate_chart_type("pivot")
        assert is_valid is False
        assert "pivot" in error.lower()
        assert "PIVOT" in error or "query" in error.lower()

    def test_datagrid_rejected_with_suggestion(self):
        """datagrid chart type is rejected with helpful suggestion."""
        is_valid, error = validate_chart_type("datagrid")
        assert is_valid is False
        assert "datagrid" in error.lower()

    def test_unknown_chart_type_rejected(self):
        """Unknown chart type is rejected with supported types."""
        is_valid, error = validate_chart_type("unknown")
        assert is_valid is False
        assert "unknown" in error.lower()
        # Should list supported types
        for supported in SUPPORTED_CHART_TYPES[:3]:
            assert supported in error

    def test_empty_chart_type_rejected(self):
        """Empty chart type is rejected."""
        is_valid, error = validate_chart_type("")
        assert is_valid is False


class TestValidateLocation:
    """Tests for location validation."""

    def test_terminal_valid(self):
        """terminal location is valid."""
        is_valid, error = validate_location("terminal")
        assert is_valid is True
        assert error is None

    def test_browser_valid(self):
        """browser location is valid."""
        is_valid, error = validate_location("browser")
        assert is_valid is True
        assert error is None

    def test_location_case_insensitive(self):
        """Location validation is case insensitive."""
        is_valid, error = validate_location("TERMINAL")
        assert is_valid is True

    def test_invalid_location_rejected(self):
        """Invalid location is rejected."""
        is_valid, error = validate_location("invalid")
        assert is_valid is False
        assert "terminal" in error.lower() or "browser" in error.lower()

    def test_empty_location_rejected(self):
        """Empty location is rejected."""
        is_valid, error = validate_location("")
        assert is_valid is False


class TestValidateRenderType:
    """Tests for render type validation."""

    def test_plotext_for_bar_terminal(self):
        """plotext is valid for bar at terminal."""
        is_valid, error = validate_render_type("bar", "terminal", "plotext")
        assert is_valid is True

    def test_d3js_for_bar_browser(self):
        """d3js is valid for bar at browser."""
        is_valid, error = validate_render_type("bar", "browser", "d3js")
        assert is_valid is True

    def test_invalid_renderer_rejected(self):
        """Invalid renderer is rejected with suggestions."""
        is_valid, error = validate_render_type("bar", "terminal", "invalid")
        assert is_valid is False
        assert "plotext" in error

    def test_pie_terminal_not_supported(self):
        """pie at terminal is not supported."""
        is_valid, error = validate_render_type("pie", "terminal", "plotext")
        assert is_valid is False

    def test_heatmap_terminal_not_supported(self):
        """heatmap at terminal is not supported."""
        is_valid, error = validate_render_type("heatmap", "terminal", "plotext")
        assert is_valid is False


class TestValidateCombination:
    """Tests for chart_type + location + render_type combination validation."""

    @pytest.mark.parametrize("chart_type,location,renderer", [
        ("bar", "terminal", "plotext"),
        ("line", "terminal", "plotext"),
        ("scatter", "terminal", "plotext"),
        ("histogram", "terminal", "plotext"),
        ("hbar", "terminal", "plotext"),
    ])
    def test_valid_terminal_combinations(self, chart_type, location, renderer):
        """Valid terminal combinations pass."""
        is_valid, error = validate_combination(chart_type, location, renderer)
        assert is_valid is True, f"{chart_type}/{location}/{renderer} should be valid"

    @pytest.mark.parametrize("chart_type", [
        "bar", "line", "scatter", "area", "histogram", "pie", "icicle", "heatmap"
    ])
    def test_valid_browser_combinations(self, chart_type):
        """Valid browser combinations pass."""
        is_valid, error = validate_combination(chart_type, "browser", "d3js")
        assert is_valid is True, f"{chart_type}/browser/d3js should be valid"

    def test_combination_without_render_type(self):
        """Combination without explicit render_type passes if supported."""
        is_valid, error = validate_combination("bar", "terminal", None)
        assert is_valid is True

    def test_pie_terminal_fails(self):
        """pie at terminal fails with helpful message."""
        is_valid, error = validate_combination("pie", "terminal", None)
        assert is_valid is False
        assert "browser" in error.lower()

    def test_heatmap_terminal_fails(self):
        """heatmap at terminal fails with helpful message."""
        is_valid, error = validate_combination("heatmap", "terminal", None)
        assert is_valid is False
        assert "browser" in error.lower()

    def test_area_terminal_fails(self):
        """area at terminal fails with helpful message."""
        is_valid, error = validate_combination("area", "terminal", None)
        assert is_valid is False

    def test_invalid_chart_type_fails(self):
        """Invalid chart type fails."""
        is_valid, error = validate_combination("invalid", "terminal", None)
        assert is_valid is False

    def test_invalid_location_fails(self):
        """Invalid location fails."""
        is_valid, error = validate_combination("bar", "invalid", None)
        assert is_valid is False


class TestValidateJsonConfig:
    """Tests for JSON config string validation."""

    def test_valid_json_object(self):
        """Valid JSON object passes."""
        is_valid, error, config = validate_json_config('{"key": "value"}')
        assert is_valid is True
        assert config == {"key": "value"}

    def test_complex_json_object(self):
        """Complex JSON object passes."""
        json_str = '{"color": "blue", "bins": 20, "labels": ["a", "b", "c"]}'
        is_valid, error, config = validate_json_config(json_str)
        assert is_valid is True
        assert config["color"] == "blue"
        assert config["bins"] == 20
        assert config["labels"] == ["a", "b", "c"]

    def test_empty_object(self):
        """Empty JSON object passes."""
        is_valid, error, config = validate_json_config('{}')
        assert is_valid is True
        assert config == {}

    def test_invalid_json_syntax(self):
        """Invalid JSON syntax fails."""
        is_valid, error, config = validate_json_config('{"key": }')
        assert is_valid is False
        assert config is None

    def test_json_array_rejected(self):
        """JSON array is rejected (must be object)."""
        is_valid, error, config = validate_json_config('[1, 2, 3]')
        assert is_valid is False
        assert "object" in error.lower()

    def test_json_string_rejected(self):
        """JSON string is rejected (must be object)."""
        is_valid, error, config = validate_json_config('"just a string"')
        assert is_valid is False

    def test_trailing_comma_rejected(self):
        """Trailing comma is invalid JSON."""
        is_valid, error, config = validate_json_config('{"key": "value",}')
        assert is_valid is False


class TestValidateSqlQuery:
    """Tests for SQL query validation."""

    def test_simple_select(self):
        """Simple SELECT query passes."""
        is_valid, error = validate_sql_query("SELECT * FROM table")
        assert is_valid is True

    def test_select_with_where(self):
        """SELECT with WHERE passes."""
        is_valid, error = validate_sql_query("SELECT a, b FROM t WHERE x > 5")
        assert is_valid is True

    def test_select_with_group_by(self):
        """SELECT with GROUP BY passes."""
        is_valid, error = validate_sql_query("SELECT cat, COUNT(*) FROM t GROUP BY cat")
        assert is_valid is True

    def test_select_with_semicolon(self):
        """SELECT with trailing semicolon passes."""
        is_valid, error = validate_sql_query("SELECT * FROM t;")
        assert is_valid is True

    def test_select_with_cte(self):
        """SELECT with CTE (WITH clause) passes."""
        query = "WITH cte AS (SELECT * FROM t) SELECT * FROM cte"
        is_valid, error = validate_sql_query(query)
        assert is_valid is True

    def test_show_tables(self):
        """SHOW TABLES passes."""
        is_valid, error = validate_sql_query("SHOW TABLES")
        assert is_valid is True

    def test_describe_table(self):
        """DESCRIBE table passes."""
        is_valid, error = validate_sql_query("DESCRIBE my_table")
        assert is_valid is True

    def test_pragma_statement(self):
        """PRAGMA statement passes."""
        is_valid, error = validate_sql_query("PRAGMA table_info('my_table')")
        assert is_valid is True

    def test_empty_query_rejected(self):
        """Empty query is rejected."""
        is_valid, error = validate_sql_query("")
        assert is_valid is False
        assert "empty" in error.lower()

    def test_whitespace_only_rejected(self):
        """Whitespace-only query is rejected."""
        is_valid, error = validate_sql_query("   \n  \t  ")
        assert is_valid is False

    def test_insert_rejected(self):
        """INSERT statement is rejected."""
        is_valid, error = validate_sql_query("INSERT INTO t VALUES (1)")
        assert is_valid is False
        assert "SELECT" in error

    def test_update_rejected(self):
        """UPDATE statement is rejected."""
        is_valid, error = validate_sql_query("UPDATE t SET x = 1")
        assert is_valid is False

    def test_delete_rejected(self):
        """DELETE statement is rejected."""
        is_valid, error = validate_sql_query("DELETE FROM t WHERE x = 1")
        assert is_valid is False

    def test_drop_rejected(self):
        """DROP statement is rejected."""
        is_valid, error = validate_sql_query("DROP TABLE t")
        assert is_valid is False

    def test_multi_statement_select_last(self):
        """Multi-statement with SELECT last passes."""
        query = "CREATE TABLE t AS SELECT 1; SELECT * FROM t"
        is_valid, error = validate_sql_query(query)
        assert is_valid is True


class TestValidateIcicleConfig:
    """Tests for icicle chart config validation."""

    def test_empty_config_valid(self):
        """Empty config is valid (hierarchy inferred)."""
        is_valid, error = validate_icicle_config({})
        assert is_valid is True

    def test_hierarchy_levels_list(self):
        """hierarchy_levels as list is valid."""
        config = {"hierarchy_levels": ["region", "country", "city"]}
        is_valid, error = validate_icicle_config(config)
        assert is_valid is True

    def test_hierarchy_levels_not_list(self):
        """hierarchy_levels not a list is invalid."""
        config = {"hierarchy_levels": "region"}
        is_valid, error = validate_icicle_config(config)
        assert is_valid is False
        assert "list" in error.lower()

    def test_hierarchy_levels_empty(self):
        """Empty hierarchy_levels is invalid."""
        config = {"hierarchy_levels": []}
        is_valid, error = validate_icicle_config(config)
        assert is_valid is False

    def test_value_field_string(self):
        """value_field as string is valid."""
        config = {"value_field": "population"}
        is_valid, error = validate_icicle_config(config)
        assert is_valid is True

    def test_value_field_not_string(self):
        """value_field not a string is invalid."""
        config = {"value_field": 123}
        is_valid, error = validate_icicle_config(config)
        assert is_valid is False

    def test_both_fields_valid(self):
        """Both hierarchy_levels and value_field is valid."""
        config = {
            "hierarchy_levels": ["a", "b"],
            "value_field": "count"
        }
        is_valid, error = validate_icicle_config(config)
        assert is_valid is True


class TestValidateDataForChart:
    """Tests for data validation against chart requirements."""

    def test_bar_chart_two_columns(self):
        """Bar chart with 2 columns passes."""
        data = [{"category": "A", "value": 10}]
        is_valid, error = validate_data_for_chart(data, "bar", {})
        assert is_valid is True

    def test_bar_chart_one_column_fails(self):
        """Bar chart with 1 column fails."""
        data = [{"value": 10}]
        is_valid, error = validate_data_for_chart(data, "bar", {})
        assert is_valid is False
        assert "2 columns" in error

    def test_histogram_one_column(self):
        """Histogram with 1 column passes."""
        data = [{"value": 10}]
        is_valid, error = validate_data_for_chart(data, "histogram", {})
        assert is_valid is True

    def test_heatmap_three_columns(self):
        """Heatmap with 3 columns passes."""
        data = [{"x": "A", "y": "B", "value": 10}]
        is_valid, error = validate_data_for_chart(data, "heatmap", {})
        assert is_valid is True

    def test_heatmap_two_columns_fails(self):
        """Heatmap with 2 columns fails."""
        data = [{"x": "A", "y": "B"}]
        is_valid, error = validate_data_for_chart(data, "heatmap", {})
        assert is_valid is False
        assert "3 columns" in error

    def test_empty_data_fails(self):
        """Empty data fails for any chart type."""
        is_valid, error = validate_data_for_chart([], "bar", {})
        assert is_valid is False
        assert "no data" in error.lower()

    def test_icicle_two_columns(self):
        """Icicle with 2 columns passes."""
        data = [{"level": "A", "value": 10}]
        is_valid, error = validate_data_for_chart(data, "icicle", {})
        assert is_valid is True


class TestHelperFunctions:
    """Tests for helper functions."""

    def test_get_supported_chart_types(self):
        """get_supported_chart_types returns correct list."""
        types = get_supported_chart_types()
        assert types == SUPPORTED_CHART_TYPES
        # Verify it's a copy
        types.append("test")
        assert "test" not in get_supported_chart_types()

    def test_get_supported_renderers_terminal_bar(self):
        """get_supported_renderers returns correct renderers."""
        renderers = get_supported_renderers("bar", "terminal")
        assert "plotext" in renderers

    def test_get_supported_renderers_browser_bar(self):
        """get_supported_renderers returns correct browser renderers."""
        renderers = get_supported_renderers("bar", "browser")
        assert "d3js" in renderers

    def test_get_supported_renderers_unsupported(self):
        """get_supported_renderers returns empty for unsupported."""
        renderers = get_supported_renderers("pie", "terminal")
        assert renderers == []
