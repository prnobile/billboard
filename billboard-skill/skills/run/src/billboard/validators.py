"""
Input validation for billboard CLI.

Validates chart types, locations, render types, queries, and configurations.
"""

import json
import re
from typing import Dict, Any, Optional, Tuple, List

from .constants import (
    SUPPORTED_CHART_TYPES,
    UNSUPPORTED_CHART_TYPES,
    RENDERER_MATRIX,
    VALID_LOCATIONS,
)


def validate_chart_type(chart_type: str) -> Tuple[bool, Optional[str]]:
    """
    Validate that chart type is supported.

    Args:
        chart_type: Chart type string

    Returns:
        Tuple of (is_valid, error_message)
    """
    chart_type = chart_type.lower()

    if chart_type in SUPPORTED_CHART_TYPES:
        return (True, None)

    if chart_type in UNSUPPORTED_CHART_TYPES:
        suggestion = UNSUPPORTED_CHART_TYPES[chart_type]
        return (
            False,
            f"Chart type '{chart_type}' is not supported. {suggestion}"
        )

    return (
        False,
        f"Unknown chart type '{chart_type}'. "
        f"Supported types: {', '.join(SUPPORTED_CHART_TYPES)}"
    )


def validate_location(location: str) -> Tuple[bool, Optional[str]]:
    """
    Validate that location is valid.

    Args:
        location: Location string

    Returns:
        Tuple of (is_valid, error_message)
    """
    if location.lower() in VALID_LOCATIONS:
        return (True, None)

    return (
        False,
        f"Invalid location '{location}'. Must be one of: {', '.join(VALID_LOCATIONS)}"
    )


def validate_render_type(
    chart_type: str,
    location: str,
    render_type: str
) -> Tuple[bool, Optional[str]]:
    """
    Validate that render type is supported for chart type and location.

    Args:
        chart_type: Type of chart
        location: Render location
        render_type: Renderer to use

    Returns:
        Tuple of (is_valid, error_message)
    """
    supported = RENDERER_MATRIX.get(location, {}).get(chart_type, [])

    if not supported:
        return (
            False,
            f"Chart type '{chart_type}' is not supported at location '{location}'."
        )

    if render_type.lower() in [r.lower() for r in supported]:
        return (True, None)

    return (
        False,
        f"Render type '{render_type}' is not supported for '{chart_type}' at '{location}'. "
        f"Supported renderers: {', '.join(supported)}"
    )


def validate_combination(
    chart_type: str,
    location: str,
    render_type: Optional[str] = None
) -> Tuple[bool, Optional[str]]:
    """
    Validate the complete chart_type + location + render_type combination.

    Args:
        chart_type: Type of chart
        location: Render location
        render_type: Optional specific renderer

    Returns:
        Tuple of (is_valid, error_message)
    """
    # Validate chart type
    is_valid, error = validate_chart_type(chart_type)
    if not is_valid:
        return (False, error)

    # Validate location
    is_valid, error = validate_location(location)
    if not is_valid:
        return (False, error)

    # Check if chart type is supported at this location
    supported_renderers = RENDERER_MATRIX.get(location, {}).get(chart_type.lower(), [])
    if not supported_renderers:
        other_location = "browser" if location == "terminal" else "terminal"
        other_supported = RENDERER_MATRIX.get(other_location, {}).get(chart_type.lower(), [])

        if other_supported:
            return (
                False,
                f"Chart type '{chart_type}' is not supported for location '{location}'. "
                f"Use --location {other_location} instead."
            )
        return (
            False,
            f"Chart type '{chart_type}' is not supported."
        )

    # If render_type specified, validate it
    if render_type:
        is_valid, error = validate_render_type(chart_type, location, render_type)
        if not is_valid:
            return (False, error)

    return (True, None)


def validate_json_config(json_str: str) -> Tuple[bool, Optional[str], Optional[Dict]]:
    """
    Validate and parse JSON config string.

    Args:
        json_str: JSON string to parse

    Returns:
        Tuple of (is_valid, error_message, parsed_config)
    """
    try:
        config = json.loads(json_str)
        if not isinstance(config, dict):
            return (False, "Config must be a JSON object", None)
        return (True, None, config)
    except json.JSONDecodeError as e:
        return (False, f"Invalid JSON: {e}", None)


def validate_sql_query(sql: str) -> Tuple[bool, Optional[str]]:
    """
    Validate SQL query for basic safety.

    Args:
        sql: SQL query string

    Returns:
        Tuple of (is_valid, error_message)
    """
    # Normalize whitespace and strip
    sql = sql.strip()

    if not sql:
        return (False, "SQL query cannot be empty")

    # Remove trailing semicolons for analysis
    sql_normalized = sql.rstrip(";").strip()

    # Split into statements (basic split, doesn't handle all edge cases)
    # For more robust parsing, would need proper SQL parser
    statements = [s.strip() for s in sql_normalized.split(";") if s.strip()]

    if not statements:
        return (False, "SQL query cannot be empty")

    # Check that final statement is SELECT (or WITH for CTEs)
    final_statement = statements[-1].upper()

    # Allow SELECT statements
    if final_statement.startswith("SELECT"):
        return (True, None)

    # Allow WITH ... SELECT (CTEs)
    if final_statement.startswith("WITH"):
        # Very basic check - look for SELECT after WITH
        if "SELECT" in final_statement:
            return (True, None)
        return (False, "WITH clause must end with a SELECT statement")

    # Allow SHOW and DESCRIBE for schema inspection
    if final_statement.startswith(("SHOW", "DESCRIBE", "PRAGMA")):
        return (True, None)

    return (
        False,
        "Query must end with a SELECT statement. "
        "Visualization requires data to be returned from the query."
    )


def validate_icicle_config(config: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """
    Validate configuration for icicle charts.

    For terminal icicle, hierarchy is inferred from column order.
    For browser icicle, config may specify hierarchy_levels and value_field.

    Args:
        config: Chart configuration

    Returns:
        Tuple of (is_valid, error_message)
    """
    # hierarchy_levels is optional for terminal (inferred from column order)
    # but required for browser to be explicit
    hierarchy_levels = config.get("hierarchy_levels")

    if hierarchy_levels is not None:
        if not isinstance(hierarchy_levels, list):
            return (False, "hierarchy_levels must be a list of column names")
        if len(hierarchy_levels) < 1:
            return (False, "hierarchy_levels must have at least one level")

    # value_field is optional - can be inferred from last numeric column
    value_field = config.get("value_field")
    if value_field is not None and not isinstance(value_field, str):
        return (False, "value_field must be a string (column name)")

    return (True, None)


def validate_data_for_chart(
    data: List[Dict[str, Any]],
    chart_type: str,
    config: Dict[str, Any]
) -> Tuple[bool, Optional[str]]:
    """
    Validate that data has required structure for chart type.

    Provides actionable error messages when column count doesn't match
    the expected requirements for a chart type.

    Args:
        data: Query result data (list of dicts)
        chart_type: Type of chart
        config: Chart configuration

    Returns:
        Tuple of (is_valid, error_message)
    """
    if not data:
        return (False, "Query returned no data")

    sample = data[0]
    columns = list(sample.keys())
    num_columns = len(columns)

    chart_type = chart_type.lower()

    # Minimum column requirements with descriptive expectations
    column_requirements = {
        "histogram": {
            "min": 1,
            "expected": "1 numeric column",
            "example": "SELECT column_name FROM table",
        },
        "bar": {
            "min": 2,
            "expected": "2 columns (label, value)",
            "example": "SELECT category, COUNT(*) as count FROM table GROUP BY category",
        },
        "hbar": {
            "min": 2,
            "expected": "2 columns (label, value)",
            "example": "SELECT category, COUNT(*) as count FROM table GROUP BY category",
        },
        "line": {
            "min": 2,
            "expected": "2 columns (x-axis, y-axis)",
            "example": "SELECT date, value FROM table ORDER BY date",
        },
        "scatter": {
            "min": 2,
            "expected": "2 columns (x, y)",
            "example": "SELECT x_value, y_value FROM table",
        },
        "area": {
            "min": 2,
            "expected": "2 columns (x-axis, y-axis)",
            "example": "SELECT date, value FROM table ORDER BY date",
        },
        "pie": {
            "min": 2,
            "expected": "2 columns (label, value)",
            "example": "SELECT category, SUM(amount) as total FROM table GROUP BY category",
        },
        "icicle": {
            "min": 2,
            "expected": "2+ columns (hierarchy levels + value)",
            "example": "SELECT level1, level2, SUM(value) FROM table GROUP BY 1, 2",
        },
        "heatmap": {
            "min": 3,
            "expected": "3 columns (x, y, value)",
            "example": "SELECT x_category, y_category, COUNT(*) as count FROM table GROUP BY 1, 2",
        },
    }

    req = column_requirements.get(chart_type, {"min": 1, "expected": "1+ columns", "example": ""})
    required = req["min"]

    if num_columns < required:
        error_msg = (
            f"{chart_type.title()} chart expects {req['expected']}, "
            f"but query returned {num_columns} column(s).\n"
            f"Available columns: {', '.join(columns)}\n\n"
            f"Solutions:\n"
        )

        if chart_type == "histogram" and num_columns > 1:
            error_msg += (
                f"1. Select a single column: SELECT {columns[0]} FROM your_table\n"
                f"2. Specify which column to use: --config '{{\"value_field\": \"{columns[0]}\"}}'"
            )
        elif chart_type in ["bar", "hbar", "pie"]:
            error_msg += (
                f"1. Ensure your query returns 2 columns (label and value)\n"
                f"   Example: {req['example']}\n"
                f"2. Or specify columns: --config '{{\"x_field\": \"{columns[0]}\", \"y_field\": \"your_value_column\"}}'"
            )
        elif chart_type in ["line", "scatter", "area"]:
            error_msg += (
                f"1. Ensure your query returns 2 columns (x and y values)\n"
                f"   Example: {req['example']}\n"
                f"2. Or specify columns: --config '{{\"x_field\": \"{columns[0]}\", \"y_field\": \"your_y_column\"}}'"
            )
        elif chart_type == "heatmap":
            error_msg += (
                f"1. Ensure your query returns 3 columns (x, y, value)\n"
                f"   Example: {req['example']}\n"
                f"2. Or specify columns: --config '{{\"x_field\": \"col1\", \"y_field\": \"col2\", \"value_field\": \"col3\"}}'"
            )
        else:
            error_msg += f"   Example: {req['example']}"

        return (False, error_msg)

    return (True, None)


def validate_table_name(name: str) -> Tuple[bool, Optional[str]]:
    """
    Validate a table name for use in DuckDB.

    Rules:
    - Must not be empty
    - Must contain only alphanumeric characters and underscores
    - Must not start with a digit
    - Must not conflict with _skill.* internal tables

    Args:
        name: Proposed table name

    Returns:
        Tuple of (is_valid, error_message)
    """
    if not name:
        return (False, "Table name cannot be empty.")

    if name.startswith('_skill'):
        return (False, f"Invalid table name '{name}'. Names starting with '_skill' are reserved for internal use.")

    if name[0].isdigit():
        return (False, f"Invalid table name '{name}'. Must not start with a digit.")

    if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', name):
        return (
            False,
            f"Invalid table name '{name}'. Must contain only letters, numbers, and underscores, and not start with a digit."
        )

    return (True, None)


def validate_source_path(source: str) -> Tuple[bool, Optional[str]]:
    """
    Validate a local file path for ingestion.

    Checks:
    - File exists
    - File has a supported extension (.csv, .json, .parquet)

    Args:
        source: Path to local file

    Returns:
        Tuple of (is_valid, error_message)
    """
    from pathlib import Path

    path = Path(source).resolve()

    if not path.exists():
        return (False, f"File not found: {source}")

    suffix = path.suffix.lower()
    supported = {'.csv', '.json', '.parquet'}
    if suffix not in supported:
        return (False, f"Unsupported file format '{suffix}'. Supported: .csv, .json, .parquet")

    return (True, None)


def validate_source_url(url: str) -> Tuple[bool, Optional[str]]:
    """
    Validate a URL for remote file ingestion.

    Checks:
    - URL starts with http:// or https://
    - URL has a recognizable file extension or is assumed valid

    Args:
        url: HTTP/HTTPS URL to validate

    Returns:
        Tuple of (is_valid, error_message)
    """
    if not url.startswith(('http://', 'https://')):
        return (False, f"Invalid URL '{url}'. Must start with http:// or https://")

    return (True, None)


def get_supported_chart_types() -> List[str]:
    """Get list of supported chart types."""
    return SUPPORTED_CHART_TYPES.copy()


def get_supported_renderers(chart_type: str, location: str) -> List[str]:
    """Get list of supported renderers for a chart type and location."""
    return RENDERER_MATRIX.get(location, {}).get(chart_type.lower(), [])
