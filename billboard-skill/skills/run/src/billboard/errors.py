"""
Error handling for billboard CLI.

Provides standardized error messages with:
- Severity prefix
- Problem statement
- Context
- Cause (if known)
- Resolution
"""

import sys
from typing import Optional, List
from .constants import (
    EXIT_ERROR,
    EXIT_INTERNAL_ERROR,
    SUPPORTED_CHART_TYPES,
    RENDERER_MATRIX,
    UNSUPPORTED_CHART_TYPES,
)


def format_error(
    problem: str,
    context: Optional[str] = None,
    cause: Optional[str] = None,
    resolution: Optional[str] = None,
    hints: Optional[List[str]] = None,
) -> str:
    """
    Format an error message with standard structure.

    Args:
        problem: What went wrong (1 sentence)
        context: Relevant details (query, parameters, etc.)
        cause: Why it happened (if known)
        resolution: How to fix it
        hints: Additional suggestions as bullet points

    Returns:
        Formatted error message string
    """
    lines = [f"Error: {problem}"]

    if context:
        lines.append(f"  Context: {context}")

    if cause:
        lines.append(f"  Cause: {cause}")

    if resolution:
        lines.append(f"  Resolution: {resolution}")

    if hints:
        lines.append("  Suggestions:")
        for hint in hints:
            lines.append(f"    - {hint}")

    return "\n".join(lines)


def format_warning(message: str, context: Optional[str] = None) -> str:
    """
    Format a warning message.

    Args:
        message: Warning message
        context: Additional context

    Returns:
        Formatted warning string
    """
    if context:
        return f"Warning: {message}\n  Context: {context}"
    return f"Warning: {message}"


def print_error(
    problem: str,
    context: Optional[str] = None,
    cause: Optional[str] = None,
    resolution: Optional[str] = None,
    hints: Optional[List[str]] = None,
) -> None:
    """Print formatted error to stderr."""
    print(format_error(problem, context, cause, resolution, hints), file=sys.stderr)


def print_warning(message: str, context: Optional[str] = None) -> None:
    """Print formatted warning to stderr."""
    print(format_warning(message, context), file=sys.stderr)


# Specific error functions for common error types


def error_unsupported_chart_type(chart_type: str) -> int:
    """Handle unsupported chart type error."""
    # Check if it's a known unsupported type with alternative
    if chart_type.lower() in UNSUPPORTED_CHART_TYPES:
        suggestion = UNSUPPORTED_CHART_TYPES[chart_type.lower()]
        print_error(
            f"Chart type '{chart_type}' is not supported.",
            cause="This chart type requires interactive features not available in billboard.",
            resolution=suggestion,
        )
    else:
        print_error(
            f"Unknown chart type '{chart_type}'.",
            resolution=f"Use one of the supported types: {', '.join(SUPPORTED_CHART_TYPES)}",
            hints=["Run 'billboard --list-types' to see all supported chart types."],
        )
    return EXIT_ERROR


def error_unsupported_combination(
    chart_type: str, location: str, render_type: Optional[str] = None
) -> int:
    """Handle unsupported chart type + location + render_type combination."""
    supported = RENDERER_MATRIX.get(location, {}).get(chart_type, [])

    if not supported:
        # Chart type not supported at this location
        other_location = "browser" if location == "terminal" else "terminal"
        other_supported = RENDERER_MATRIX.get(other_location, {}).get(chart_type, [])

        if other_supported:
            print_error(
                f"Chart type '{chart_type}' is not supported for location '{location}'.",
                resolution=f"Use --location {other_location} instead, which supports this chart type.",
            )
        else:
            print_error(
                f"Chart type '{chart_type}' is not supported.",
                resolution=f"Use one of: {', '.join(SUPPORTED_CHART_TYPES)}",
            )
    else:
        # Render type not supported
        print_error(
            f"Render type '{render_type}' is not supported for '{chart_type}' at location '{location}'.",
            resolution=f"Use one of: {', '.join(supported)}",
        )

    return EXIT_ERROR


def error_location_not_set() -> int:
    """Handle location not specified error."""
    print_error(
        "Visualization location not specified and default_location is 'not_set'.",
        cause="No default location configured and --location flag not provided.",
        resolution="Use --location terminal or --location browser.",
        hints=[
            "Ask the user: 'Would you like visualizations in terminal or browser?'",
            "Update config.json to set a default_location.",
        ],
    )
    return EXIT_ERROR


def error_location_ask() -> int:
    """Handle location ask error (requires user prompt)."""
    print_error(
        "Visualization location not specified and default_location is 'ask'.",
        cause="Configuration requires prompting user for location preference.",
        resolution="Use --location terminal or --location browser.",
        hints=[
            "Ask the user: 'Would you like this visualization in terminal or browser?'",
            "This preference is session-only and won't be saved.",
        ],
    )
    return EXIT_ERROR


def error_missing_query() -> int:
    """Handle missing query error."""
    print_error(
        "No SQL query provided.",
        cause="Neither positional argument nor stdin contained a query.",
        resolution="Provide a SQL query as an argument or pipe it via stdin.",
        hints=[
            "Example: billboard post bar \"SELECT team, wins FROM standings\"",
            "Example: echo \"SELECT * FROM data\" | billboard post bar",
        ],
    )
    return EXIT_ERROR


def error_invalid_json(field: str, json_str: str, parse_error: str) -> int:
    """Handle invalid JSON error."""
    print_error(
        f"Invalid JSON in {field}.",
        context=f"Value: {json_str[:100]}{'...' if len(json_str) > 100 else ''}",
        cause=parse_error,
        resolution="Ensure the JSON is properly formatted with valid syntax.",
    )
    return EXIT_ERROR


def error_database_not_found(db_path: str) -> int:
    """Handle database not found error."""
    print_error(
        f"Database not found at path: {db_path}",
        resolution="Run setup to create the database, or update config.json with correct db_path.",
        hints=[
            "Check if the database file exists at the specified path.",
            "Run /billboard:init to set up the database",
        ],
    )
    return EXIT_ERROR


def error_sql_execution(query: str, error_msg: str) -> int:
    """Handle SQL execution error."""
    # Truncate long queries
    display_query = query[:200] + "..." if len(query) > 200 else query
    print_error(
        "SQL query execution failed.",
        context=f"Query: {display_query}",
        cause=error_msg,
        resolution="Fix the SQL syntax or verify table/column names.",
    )
    return EXIT_ERROR


def error_empty_result(query: str) -> int:
    """Handle empty result set error."""
    display_query = query[:200] + "..." if len(query) > 200 else query
    print_error(
        "Query returned no results.",
        context=f"Query: {display_query}",
        resolution="Modify the query to return data, or verify the table has records.",
    )
    return EXIT_ERROR


def error_insufficient_columns(chart_type: str, required: int, actual: int) -> int:
    """Handle insufficient columns error."""
    print_error(
        f"{chart_type.title()} chart requires at least {required} columns.",
        context=f"Query returned {actual} column(s).",
        resolution=f"Modify your query to return at least {required} columns.",
    )
    return EXIT_ERROR


def error_server_not_running(port: int) -> int:
    """Handle server not running error."""
    print_error(
        f"Failed to connect to visualization server on port {port}.",
        cause="Server is not running or not responding.",
        resolution="Start the visualization server before using browser location.",
        hints=[
            "Check if another process is using the port.",
            "Start server: python scripts/server.py",
            "Verify server health: curl http://localhost:{port}/health",
        ],
    )
    return EXIT_ERROR


def error_server_post_failed(status_code: int, response: str) -> int:
    """Handle server POST failure."""
    # For 400 errors (validation failures), show the full error message
    if status_code == 400:
        print_error(
            "Visualization request failed",
            context=response,
        )
    else:
        print_error(
            f"Failed to send visualization request: HTTP {status_code}",
            context=f"Server response: {response[:500] if len(response) > 500 else response}",
            resolution="Check server logs for details.",
        )
    return EXIT_ERROR


def error_config_invalid_value(field: str, value: str, expected: str) -> int:
    """Handle invalid config value error."""
    print_error(
        f"Invalid value for config field '{field}'.",
        context=f"Value: {value}",
        resolution=f"Expected: {expected}",
        hints=["Update config.json with a valid value."],
    )
    return EXIT_ERROR


def error_missing_table_flag() -> int:
    """Handle missing --table flag for create-table."""
    print_error(
        "--table is required. Specify a name for the table.",
        resolution="Add --table <name> to your command.",
        hints=["Example: billboard create-table data.csv --table my_data --description 'My data'"],
    )
    return EXIT_ERROR


def error_missing_description_flag() -> int:
    """Handle missing --description flag for create-table."""
    print_error(
        "--description is required. Describe what this data contains.",
        resolution="Add --description '<text>' to your command.",
        hints=["Example: billboard create-table data.csv --table my_data --description 'Monthly sales data'"],
    )
    return EXIT_ERROR


def error_invalid_table_name(name: str) -> int:
    """Handle invalid table name error."""
    print_error(
        f"Invalid table name '{name}'.",
        cause="Must contain only letters, numbers, and underscores, and not start with a digit.",
        resolution="Choose a valid table name.",
        hints=["Valid examples: my_table, sales_data, table_2024"],
    )
    return EXIT_ERROR


def error_file_not_found(path: str) -> int:
    """Handle file not found for create-table source."""
    print_error(
        f"File not found: {path}",
        resolution="Check the file path and try again.",
    )
    return EXIT_ERROR


def error_unsupported_format(ext: str) -> int:
    """Handle unsupported file format for create-table."""
    print_error(
        f"Unsupported file format '{ext}'.",
        resolution="Supported formats: .csv, .json, .parquet",
    )
    return EXIT_ERROR


def error_url_download_failed(url: str, reason: str) -> int:
    """Handle URL download failure for create-table."""
    print_error(
        f"Failed to download from {url}",
        cause=reason,
        resolution="Check the URL and try again.",
    )
    return EXIT_ERROR


def error_table_already_exists(name: str) -> int:
    """Handle table already exists error."""
    print_error(
        f"Table '{name}' already exists.",
        resolution=f"Use 'billboard drop-table {name}' first, or choose a different name.",
    )
    return EXIT_ERROR


def error_table_not_found(name: str) -> int:
    """Handle table not found error."""
    print_error(
        f"Table '{name}' not found.",
        resolution="Run 'billboard list-tables' to see available tables.",
    )
    return EXIT_ERROR


def error_ingestion_failed(reason: str) -> int:
    """Handle data ingestion failure."""
    print_error(
        "Failed to ingest data.",
        cause=reason,
        resolution="Check the source file and try again.",
    )
    return EXIT_INTERNAL_ERROR


def error_drop_failed(name: str, reason: str) -> int:
    """Handle table drop failure."""
    print_error(
        f"Failed to drop table '{name}'.",
        cause=reason,
    )
    return EXIT_INTERNAL_ERROR


def error_query_metadata_failed() -> int:
    """Handle metadata query failure."""
    print_error(
        "Failed to query table metadata.",
        resolution="Check if the server is running and the database is accessible.",
    )
    return EXIT_INTERNAL_ERROR


def error_internal(error_msg: str) -> int:
    """Handle unexpected internal error."""
    print_error(
        "An unexpected error occurred.",
        cause=error_msg,
        resolution="This may be a bug. Please report the issue.",
    )
    return EXIT_INTERNAL_ERROR


# Init-specific error functions


def error_already_initialized(db_path: str) -> int:
    """Handle already initialized error."""
    print_error(
        "Billboard is already initialized.",
        context=f"Database exists at: {db_path}",
        resolution="Use --force to reinitialize (this will delete existing data).",
    )
    return EXIT_ERROR


def error_network_failed(url: str, reason: str) -> int:
    """Handle network failure during sample data download."""
    print_error(
        f"Failed to download sample data from: {url}",
        cause=reason,
        resolution="Check your internet connection and try again.",
        hints=[
            "Use --no-sample-data to skip the sample data download.",
            "You can run 'billboard init --no-sample-data' and download later.",
        ],
    )
    return EXIT_INTERNAL_ERROR


def error_permission_denied(path: str) -> int:
    """Handle permission denied error for directory/file creation."""
    print_error(
        f"Permission denied: {path}",
        cause="Cannot create or write to the specified path.",
        resolution="Check file permissions or choose a different location.",
        hints=[
            "Ensure you have write access to the parent directory.",
            "Use --db-path to specify an alternate database location.",
        ],
    )
    return EXIT_ERROR


def error_disk_full(path: str) -> int:
    """Handle disk full error."""
    print_error(
        f"Not enough disk space to create: {path}",
        cause="The disk is full or quota exceeded.",
        resolution="Free up disk space and try again.",
    )
    return EXIT_INTERNAL_ERROR


def error_init_failed(reason: str) -> int:
    """Handle general initialization failure."""
    print_error(
        "Initialization failed.",
        cause=reason,
        resolution="Check the error message and try again.",
    )
    return EXIT_INTERNAL_ERROR
