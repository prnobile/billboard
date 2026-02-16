#!/usr/bin/env python3
"""
Query to Chart - Run SQL queries and display results in terminal canvas.

This script bridges DuckDB queries with the terminal chart canvas,
allowing you to visualize query results with full ANSI color support.
"""

import os
import sys
import json
from pathlib import Path

# query_chart.py is at: src/billboard/rendering/canvas/query_chart.py
# Use relative imports for modules in the same package

try:
    import duckdb
except ImportError:
    print("Error: duckdb not installed. Run: pip install duckdb")
    sys.exit(1)

# Import from the same canvas directory
from .chart_canvas import spawn_chart, is_in_tmux

# Import config system for database path resolution
from ...config import load_config, resolve_db_path


def get_db_path():
    """Get the path to the DuckDB database using the config system."""
    config = load_config()
    return resolve_db_path(config)


def query_to_chart(sql, chart_type="bar", x_field=None, y_field=None, title=None, color="blue"):
    """
    Run a SQL query and display the results as a chart.

    Args:
        sql: SQL query to execute
        chart_type: Type of chart (bar, line, scatter, histogram, hbar)
        x_field: Column to use for X axis (defaults to first column)
        y_field: Column to use for Y axis (defaults to second column)
        title: Chart title
        color: Bar/line color

    Returns:
        Result dict with status
    """
    db_path = get_db_path()

    if not db_path.exists():
        return {
            "success": False,
            "error": f"Database not found: {db_path}",
            "hint": "Run /billboard:init first to create the database."
        }

    # Execute query
    try:
        conn = duckdb.connect(str(db_path), read_only=True)
        result = conn.execute(sql).fetchdf()
        conn.close()
    except Exception as e:
        return {
            "success": False,
            "error": f"Query failed: {e}"
        }

    if result.empty:
        return {
            "success": False,
            "error": "Query returned no results"
        }

    # Get column names
    columns = list(result.columns)

    # Determine x and y fields
    x_col = x_field if x_field else columns[0]
    y_col = y_field if y_field else (columns[1] if len(columns) > 1 else columns[0])

    if x_col not in columns:
        return {"success": False, "error": f"Column '{x_col}' not found"}
    if y_col not in columns:
        return {"success": False, "error": f"Column '{y_col}' not found"}

    # Prepare data for chart
    x_values = result[x_col].tolist()
    y_values = result[y_col].tolist()

    # Convert to appropriate types
    # For labels (x), convert to strings
    if chart_type in ["bar", "hbar"]:
        x_values = [str(v) for v in x_values]

    # For values (y), ensure numeric
    try:
        y_values = [float(v) for v in y_values]
    except (ValueError, TypeError):
        return {"success": False, "error": f"Column '{y_col}' contains non-numeric values"}

    data = {
        "labels": x_values,
        "values": y_values,
        "x": x_values,
        "y": y_values
    }

    config = {
        "title": title or f"{y_col} by {x_col}",
        "x_label": x_col,
        "y_label": y_col,
        "color": color
    }

    return spawn_chart(chart_type, data, config)


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Query to Chart - SQL to Terminal Visualization")
    parser.add_argument("sql", help="SQL query to execute")
    parser.add_argument("--type", default="bar",
                        choices=["bar", "hbar", "line", "scatter", "histogram"],
                        help="Chart type")
    parser.add_argument("--x", dest="x_field", help="Column for X axis")
    parser.add_argument("--y", dest="y_field", help="Column for Y axis")
    parser.add_argument("--title", help="Chart title")
    parser.add_argument("--color", default="blue", help="Chart color")

    args = parser.parse_args()

    result = query_to_chart(
        args.sql,
        chart_type=args.type,
        x_field=args.x_field,
        y_field=args.y_field,
        title=args.title,
        color=args.color
    )

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
