"""
Terminal rendering path for billboard CLI.

Handles terminal-based visualization using plotext (for basic charts)
and custom_terminal (for icicle charts).

Query execution is routed through the visualization server to prevent
DuckDB concurrency conflicts (see issue #47).
"""

import sys
import json
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List

# Add canvas directory to path for icicle_renderer and chart_canvas imports
# terminal.py is at: src/billboard/rendering/terminal.py
# Need to navigate: rendering -> billboard -> src -> run (skill root)
SKILL_DIR = Path(__file__).parent.parent.parent.parent.resolve()
# Also add scripts directory for any legacy imports
sys.path.insert(0, str(SKILL_DIR / "scripts"))
# Add canvas directory where icicle_renderer.py and chart_canvas.py live
CANVAS_DIR = Path(__file__).parent / "canvas"
sys.path.insert(0, str(CANVAS_DIR))

from ..constants import EXIT_SUCCESS, EXIT_ERROR, DEFAULT_SERVER_PORT
from ..errors import (
    print_error,
    print_warning,
    error_database_not_found,
    error_sql_execution,
    error_empty_result,
    error_insufficient_columns,
    error_server_not_running,
)
from ..validators import validate_data_for_chart


def render_terminal(
    chart_type: str,
    query: str,
    db_path: Path,
    render_type: str,
    config: Dict[str, Any],
    title: Optional[str] = None,
    description: Optional[str] = None,
    pane_mode: str = "default",
    server_port: int = DEFAULT_SERVER_PORT,
) -> int:
    """
    Execute query and render visualization in terminal.

    Query execution is routed through the visualization server to centralize
    all database access and prevent DuckDB concurrency conflicts.

    Args:
        chart_type: Type of chart to render
        query: SQL query to execute
        db_path: Path to DuckDB database (used only for error messages)
        render_type: Renderer to use (plotext, custom_terminal)
        config: Chart-specific configuration
        title: Optional chart title
        description: Optional chart description
        pane_mode: Tmux pane mode
        server_port: Port number for visualization server

    Returns:
        Exit code (0 for success, non-zero for error)
    """
    # Execute query through server
    try:
        data, metadata = execute_query(query, server_port)
    except ServerNotRunningError as e:
        return error_server_not_running(server_port)
    except QueryExecutionError as e:
        return error_sql_execution(query, str(e))

    # Check for empty results
    if not data:
        return error_empty_result(query)

    # Validate data structure for chart type
    is_valid, error_msg = validate_data_for_chart(data, chart_type, config)
    if not is_valid:
        print_error(error_msg)
        return EXIT_ERROR

    # Route to appropriate renderer
    chart_type = chart_type.lower()

    if chart_type == "icicle":
        return render_icicle_terminal(data, metadata, config, title, pane_mode)
    elif render_type == "plotext" or chart_type in ["bar", "hbar", "line", "scatter", "histogram"]:
        return render_plotext(chart_type, data, metadata, config, title, pane_mode)
    else:
        print_error(f"No terminal renderer available for '{chart_type}'")
        return EXIT_ERROR


class ServerNotRunningError(Exception):
    """Visualization server is not running."""
    pass


class QueryExecutionError(Exception):
    """SQL query execution failed."""
    pass


def execute_query(query: str, server_port: int = DEFAULT_SERVER_PORT) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Execute SQL query through the visualization server.

    All database access is centralized through the server to prevent DuckDB
    concurrency conflicts (see issue #47). The server manages connections
    and ensures proper read/write isolation.

    Args:
        query: SQL query to execute
        server_port: Port number for visualization server

    Returns:
        Tuple of (data, metadata) where:
        - data: List of dicts (one per row)
        - metadata: Dict with columns, column_types, row_count

    Raises:
        ServerNotRunningError: If server is not running
        QueryExecutionError: If query execution fails
    """
    try:
        import requests
    except ImportError:
        raise QueryExecutionError("requests module not installed. Run: pip install requests")

    url = f"http://localhost:{server_port}/query"

    try:
        response = requests.post(
            url,
            json={"sql": query},
            timeout=30.0,  # Allow longer timeout for complex queries
        )

        if response.status_code == 200:
            result = response.json()
            if result.get("success"):
                data = result.get("data", [])
                metadata = {
                    "columns": result.get("columns", []),
                    "column_types": result.get("column_types", {}),
                    "row_count": result.get("row_count", 0),
                }
                return (data, metadata)
            else:
                error_msg = result.get("error", "Unknown error")
                raise QueryExecutionError(error_msg)
        else:
            # Try to get error details from response
            try:
                error_detail = response.json().get("error", response.text)
            except Exception:
                error_detail = response.text
            raise QueryExecutionError(f"Server error (HTTP {response.status_code}): {error_detail}")

    except requests.exceptions.ConnectionError:
        raise ServerNotRunningError(f"Cannot connect to server on port {server_port}")
    except requests.exceptions.Timeout:
        raise QueryExecutionError("Query execution timed out. Try a simpler query or increase timeout.")
    except (ServerNotRunningError, QueryExecutionError):
        raise
    except Exception as e:
        raise QueryExecutionError(str(e))


def render_plotext(
    chart_type: str,
    data: List[Dict[str, Any]],
    metadata: Dict[str, Any],
    config: Dict[str, Any],
    title: Optional[str] = None,
    pane_mode: str = "default",
) -> int:
    """
    Render chart using plotext in terminal.

    Args:
        chart_type: Type of chart (bar, hbar, line, scatter, histogram)
        data: Query result data
        metadata: Query metadata
        config: Chart configuration
        title: Optional chart title
        pane_mode: Tmux pane mode (default, new, overwrite, or pane ID)

    Returns:
        Exit code
    """
    try:
        from chart_canvas import spawn_chart, is_in_tmux
    except ImportError as e:
        print_error(f"Could not import chart_canvas: {e}")
        return EXIT_ERROR

    columns = metadata["columns"]

    # Determine x and y fields
    x_field = config.get("x_field", columns[0])
    y_field = config.get("y_field", columns[1] if len(columns) > 1 else columns[0])

    # Extract data
    x_values = [row.get(x_field) for row in data]
    y_values = [row.get(y_field) for row in data]

    # Check if x_values contain temporal data (datetime, timestamp)
    # Convert to strings to avoid plotext date parsing issues
    def is_temporal(value):
        """Check if a value is a datetime/timestamp type."""
        import pandas as pd
        from datetime import datetime, date
        return isinstance(value, (datetime, date, pd.Timestamp))

    if x_values and is_temporal(x_values[0]):
        # Convert all temporal values to strings
        x_values = [str(v) for v in x_values]

    # Convert x values to strings for categorical charts
    if chart_type in ["bar", "hbar"]:
        x_values = [str(v) for v in x_values]

    # Ensure y values are numeric
    try:
        y_values = [float(v) if v is not None else 0 for v in y_values]
    except (ValueError, TypeError) as e:
        print_error(f"Column '{y_field}' contains non-numeric values: {e}")
        return EXIT_ERROR

    # Prepare chart data
    # For line/scatter charts with string labels, mark that we need numeric x
    chart_data = {
        "labels": x_values,
        "values": y_values,
        "x": x_values,
        "y": y_values,
        "use_numeric_x": chart_type in ["line", "scatter"] and isinstance(x_values[0], str),
    }

    # Prepare chart config
    chart_config = {
        "title": title or config.get("title", f"{y_field} by {x_field}"),
        "x_label": config.get("x_label", x_field),
        "y_label": config.get("y_label", y_field),
        "color": config.get("color", "blue"),
    }

    if chart_type == "histogram":
        chart_config["bins"] = config.get("bins", 15)

    # Spawn chart
    result = spawn_chart(chart_type, chart_data, chart_config, pane_mode=pane_mode)

    if result.get("success"):
        if is_in_tmux():
            print(f"Chart displayed in tmux pane. Look at the right panel!")
            print("ℹ️  TMUX DETECTED: Chart is visible to user in separate pane.")
        else:
            print("⚠️  TMUX NOT DETECTED: Chart rendered to stdout.")
            print("⚠️  AGENT: You MUST include the complete chart output in your response.")
            print("⚠️  The user cannot see stdout directly and needs you to show them the chart.")
        return EXIT_SUCCESS
    else:
        error_msg = result.get("error", "Unknown error")
        hint = result.get("hint", "")

        if "tmux" in error_msg.lower():
            # Fallback to stdout rendering (warning message will be shown by render_plotext_stdout)
            return render_plotext_stdout(chart_type, chart_data, chart_config)

        print_error(error_msg)
        if hint:
            print(f"  Hint: {hint}", file=sys.stderr)
        return EXIT_ERROR


def render_plotext_stdout(
    chart_type: str,
    data: Dict[str, Any],
    config: Dict[str, Any],
) -> int:
    """
    Render chart directly to stdout when tmux is not available.

    Args:
        chart_type: Type of chart
        data: Chart data with x, y, labels, values
        config: Chart configuration

    Returns:
        Exit code
    """
    try:
        import plotext as plt
    except ImportError:
        print_error("plotext module not installed. Run: pip install plotext")
        return EXIT_ERROR

    plt.clear_figure()
    plt.theme("pro")

    x = data.get("x", data.get("labels", []))
    y = data.get("y", data.get("values", []))
    labels = data.get("labels", x)
    color = config.get("color", "blue")

    if chart_type == "bar":
        plt.bar(x, y, color=color)
    elif chart_type == "hbar":
        plt.bar(x, y, orientation="h", color=color)
    elif chart_type == "line":
        # Line charts need numeric x values; use indices with labels as ticks
        x_numeric = list(range(len(y)))
        plt.plot(x_numeric, y, marker="braille", color=color)
        if labels:
            plt.xticks(x_numeric, labels)
    elif chart_type == "scatter":
        # Scatter charts also need numeric x values
        x_numeric = list(range(len(y)))
        plt.scatter(x_numeric, y, marker="braille", color=color)
        if labels:
            plt.xticks(x_numeric, labels)
    elif chart_type == "histogram":
        bins = config.get("bins", 15)
        plt.hist(y, bins=bins, color=color)
    else:
        plt.bar(x, y, color=color)

    plt.title(config.get("title", "Chart"))
    plt.xlabel(config.get("x_label", "X"))
    plt.ylabel(config.get("y_label", "Y"))

    plt.show()
    print("\n⚠️  TMUX NOT DETECTED: Chart rendered to stdout above.")
    print("⚠️  AGENT: You MUST include the complete chart output in your response.")
    print("⚠️  The user cannot see stdout directly and needs you to show them the chart.")
    return EXIT_SUCCESS


def render_icicle_terminal(
    data: List[Dict[str, Any]],
    metadata: Dict[str, Any],
    config: Dict[str, Any],
    title: Optional[str] = None,
    pane_mode: str = "default",
) -> int:
    """
    Render icicle chart in terminal using custom renderer.

    Hierarchy is inferred from column order:
    - Leftmost columns are hierarchy levels
    - Rightmost numeric column is the value

    Args:
        data: Query result data
        metadata: Query metadata
        config: Chart configuration
        title: Optional chart title

    Returns:
        Exit code
    """
    try:
        from icicle_renderer import IcicleRenderer, build_hierarchy
    except ImportError as e:
        print_error(f"Could not import icicle_renderer: {e}")
        return EXIT_ERROR

    columns = metadata["columns"]

    # Determine hierarchy levels and value field
    hierarchy_levels = config.get("hierarchy_levels")
    value_field = config.get("value_field")

    if not hierarchy_levels:
        # Infer from column order: all non-numeric columns except last numeric
        # Find the last numeric column for value
        numeric_types = ["int64", "float64", "int32", "float32", "int", "float"]

        value_col_idx = None
        for i in range(len(columns) - 1, -1, -1):
            col_type = metadata["column_types"].get(columns[i], "")
            if any(t in col_type.lower() for t in numeric_types):
                value_col_idx = i
                break

        if value_col_idx is None:
            # No numeric column found, use last column
            value_col_idx = len(columns) - 1
            print_warning(
                "No numeric column found for icicle values.",
                context=f"Using last column: {columns[value_col_idx]}"
            )

        hierarchy_levels = columns[:value_col_idx]
        value_field = columns[value_col_idx]

    if not value_field:
        value_field = columns[-1]

    if not hierarchy_levels:
        print_error(
            "Cannot create icicle chart: no hierarchy levels identified.",
            context=f"Columns: {', '.join(columns)}",
        )
        return EXIT_ERROR

    # Build hierarchy
    try:
        hierarchy = build_hierarchy(data, hierarchy_levels, value_field)
    except Exception as e:
        print_error(f"Failed to build hierarchy: {e}")
        return EXIT_ERROR

    # Create root node with name
    root = {
        "name": title or "Root",
        "children": hierarchy.get("children", []),
        "value": sum(child.get("value", 0) for child in hierarchy.get("children", [])),
    }

    # Render in tmux pane or stdout
    try:
        from chart_canvas import is_in_tmux
        import os
        import tempfile
        import subprocess
        import json

        if is_in_tmux():
            # Render in tmux pane
            return render_icicle_in_pane(root, config, title)
        else:
            # Fallback to stdout
            return render_icicle_stdout(root, config, title)

    except Exception as e:
        print_error(f"Failed to render icicle chart: {e}")
        return EXIT_ERROR


def render_icicle_in_pane(root: Dict[str, Any], config: Dict[str, Any], title: Optional[str] = None, pane_mode: str = "default") -> int:
    """Render icicle chart in a tmux pane."""
    import os
    import tempfile
    import subprocess
    import json
    from chart_canvas import get_existing_pane, create_chart_pane, send_to_pane, get_first_other_pane, pane_exists, list_all_panes

    # Get or create pane based on pane_mode
    pane_id = None

    if pane_mode == "new":
        # Always create a new pane
        pass  # pane_id remains None, will create below
    elif pane_mode == "overwrite":
        # Use first existing pane (other than current)
        pane_id = get_first_other_pane()
        if not pane_id:
            print_error(f"No other panes exist to overwrite. Current panes: {', '.join(list_all_panes())}")
            return EXIT_ERROR
    elif pane_mode == "default":
        # Default behavior: reuse tracked pane or create new
        pane_id = get_existing_pane()
    elif pane_mode.startswith("%"):
        # Specific pane ID provided
        if pane_exists(pane_mode):
            pane_id = pane_mode
        else:
            print_error(f"Pane {pane_mode} does not exist. Available panes: {', '.join(list_all_panes())}")
            return EXIT_ERROR
    else:
        print_error(f"Invalid pane_mode: {pane_mode}. Use 'default', 'new', 'overwrite', or a pane ID like '%42'")
        return EXIT_ERROR

    # Create pane if needed
    if not pane_id:
        try:
            pane_id, _ = create_chart_pane(size_percent=45, position="auto")
        except Exception as e:
            print_error(f"Failed to create chart pane: {e}")
            return EXIT_ERROR

    # Generate script to render icicle chart
    # Prepare JSON strings
    root_json = json.dumps(root)
    config_json = json.dumps(config)
    title_repr = repr(title)

    # Escape single quotes for shell safety
    root_json_escaped = root_json.replace("\\", "\\\\").replace("'", "\\'")
    config_json_escaped = config_json.replace("\\", "\\\\").replace("'", "\\'")

    # Get the canvas directory path where icicle_renderer.py lives
    canvas_path = CANVAS_DIR

    script_content = f'''#!/usr/bin/env python3
import sys
import json
from pathlib import Path

# Add canvas directory to path (absolute path)
sys.path.insert(0, "{canvas_path}")

from icicle_renderer import IcicleRenderer

# Load hierarchy data
root = json.loads('{root_json_escaped}')

# Render settings
config = json.loads('{config_json_escaped}')
title = {title_repr}

# Get terminal size
import shutil
term_size = shutil.get_terminal_size((80, 24))
width = min(term_size.columns - 2, 120)
height = min(term_size.lines - 4, 40)

renderer = IcicleRenderer(
    width=width,
    height=height,
    color_scheme=config.get("color_scheme", "depth"),
    border_style=config.get("border_style", "unicode"),
)

output = renderer.render_ansi(root)
print(output)

if title:
    print(f"\\n{{title}}")

# Keep the chart visible
input("\\n[To close this chart, just ask Claude to close it]")
'''

    # Write to temp file
    script_file = tempfile.NamedTemporaryFile(
        mode='w',
        suffix='.py',
        prefix='icicle_',
        delete=False
    )
    script_file.write(script_content)
    script_file.close()

    # Make executable
    os.chmod(script_file.name, 0o755)

    # Send to pane
    send_to_pane(pane_id, f"python3 {script_file.name}")

    print("Chart displayed in tmux pane. Look at the right panel!")
    print("ℹ️  TMUX DETECTED: Chart is visible to user in separate pane.")
    return EXIT_SUCCESS


def render_icicle_stdout(root: Dict[str, Any], config: Dict[str, Any], title: Optional[str] = None) -> int:
    """Render icicle chart to stdout (fallback when not in tmux)."""
    try:
        from icicle_renderer import IcicleRenderer
        import shutil

        # Get terminal size
        term_size = shutil.get_terminal_size((80, 24))
        width = min(term_size.columns - 2, 120)
        height = min(term_size.lines - 4, 40)

        renderer = IcicleRenderer(
            width=width,
            height=height,
            color_scheme=config.get("color_scheme", "depth"),
            border_style=config.get("border_style", "unicode"),
        )

        output = renderer.render(root)
        print(output)

        if title:
            print(f"\n{title}")

        print("\n⚠️  TMUX NOT DETECTED: Chart rendered to stdout above.")
        print("⚠️  AGENT: You MUST include the complete chart output in your response.")
        print("⚠️  The user cannot see stdout directly and needs you to show them the chart.")

        return EXIT_SUCCESS
    except Exception as e:
        print_error(f"Failed to render icicle chart: {e}")
        return EXIT_ERROR
