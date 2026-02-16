#!/usr/bin/env python3
"""
Terminal Canvas for Chart Display

Spawns a tmux pane to display charts with full ANSI color support.
Inspired by claude-canvas (https://github.com/dvdsgl/claude-canvas).

The key insight: Claude Code can't display ANSI colors in its chat output,
but a separate tmux pane CAN. So we spawn a pane and render charts there.
"""

import os
import sys
import subprocess
import tempfile
import json
import time
from pathlib import Path


def is_in_tmux():
    """Check if we're running inside a tmux session."""
    return bool(os.environ.get("TMUX"))


def get_pane_id_file():
    """Get the path to the pane ID tracking file (deprecated, use session storage).

    Note: This function is kept for backward compatibility during migration.
    New code should use get_session_pane_id() and set_session_pane_id().
    """
    return Path("/tmp/claude-chart-canvas-pane-id")


# Session-scoped pane tracking using tmux user-options
# This provides automatic cleanup when the tmux session ends

TMUX_PANE_OPTION = "@claude_chart_pane_id"


def get_session_pane_id():
    """Get the pane ID from tmux session-scoped storage.

    Uses tmux user-options to store pane ID directly in the session.
    This provides automatic cleanup when the session ends.

    Returns:
        str or None: The pane ID if set, None otherwise
    """
    if not is_in_tmux():
        return None

    try:
        result = subprocess.run(
            ["tmux", "show-option", "-qv", "-s", TMUX_PANE_OPTION],
            capture_output=True,
            text=True
        )
        pane_id = result.stdout.strip()
        return pane_id if pane_id else None
    except subprocess.SubprocessError:
        return None


def set_session_pane_id(pane_id):
    """Store pane ID in tmux session-scoped storage.

    Args:
        pane_id: The pane ID to store (e.g., "%5")

    Returns:
        bool: True if successful, False otherwise
    """
    if not is_in_tmux():
        return False

    try:
        subprocess.run(
            ["tmux", "set-option", "-s", TMUX_PANE_OPTION, pane_id],
            capture_output=True,
            text=True,
            check=True
        )
        return True
    except subprocess.SubprocessError:
        return False


def clear_session_pane_id():
    """Remove pane ID from tmux session-scoped storage.

    Returns:
        bool: True if successful, False otherwise
    """
    if not is_in_tmux():
        return False

    try:
        subprocess.run(
            ["tmux", "set-option", "-su", "-s", TMUX_PANE_OPTION],
            capture_output=True,
            text=True,
            check=True
        )
        return True
    except subprocess.SubprocessError:
        return False


def migrate_from_file_to_session():
    """Migrate pane ID from tmp file to session storage (one-time migration).

    If a pane ID exists in the tmp file but not in session storage,
    migrate it to session storage and clean up the file.

    Returns:
        str or None: The migrated pane ID, or None if no migration needed
    """
    # Check if session already has a pane ID
    if get_session_pane_id():
        return None

    # Check if there's a pane ID in the old tmp file
    pane_file = get_pane_id_file()
    if not pane_file.exists():
        return None

    pane_id = pane_file.read_text().strip()
    if not pane_id:
        pane_file.unlink(missing_ok=True)
        return None

    # Verify the pane still exists
    result = subprocess.run(
        ["tmux", "list-panes", "-a", "-F", "#{pane_id}"],
        capture_output=True,
        text=True
    )

    if pane_id not in result.stdout:
        # Pane no longer exists, clean up the file
        pane_file.unlink(missing_ok=True)
        return None

    # Migrate to session storage
    if set_session_pane_id(pane_id):
        # Clean up the old file
        pane_file.unlink(missing_ok=True)
        return pane_id

    return None


def get_existing_pane():
    """Get the existing chart canvas pane if it exists.

    Uses session-scoped storage (tmux user-options) for pane tracking.
    Falls back to file-based storage for backward compatibility during migration.
    """
    # First, try to migrate from file-based to session-based storage
    migrate_from_file_to_session()

    # Get pane ID from session storage
    pane_id = get_session_pane_id()
    if not pane_id:
        return None

    # Verify the pane still exists
    result = subprocess.run(
        ["tmux", "list-panes", "-a", "-F", "#{pane_id}"],
        capture_output=True,
        text=True
    )

    if pane_id in result.stdout:
        return pane_id

    # Pane no longer exists, clean up session storage
    clear_session_pane_id()
    return None


def get_current_pane():
    """Get the current pane ID (where Claude Code is running)."""
    result = subprocess.run(
        ["tmux", "display-message", "-p", "#{pane_id}"],
        capture_output=True,
        text=True
    )
    if result.returncode == 0:
        return result.stdout.strip()
    return None


def list_all_panes():
    """List all panes in the current tmux session."""
    result = subprocess.run(
        ["tmux", "list-panes", "-F", "#{pane_id}"],
        capture_output=True,
        text=True
    )
    if result.returncode == 0:
        return [p.strip() for p in result.stdout.strip().split("\n") if p.strip()]
    return []


def get_first_other_pane():
    """Get the first pane that is not the current pane."""
    current = get_current_pane()
    all_panes = list_all_panes()
    for pane in all_panes:
        if pane != current:
            return pane
    return None


def pane_exists(pane_id):
    """Check if a specific pane ID exists."""
    result = subprocess.run(
        ["tmux", "list-panes", "-a", "-F", "#{pane_id}"],
        capture_output=True,
        text=True
    )
    return pane_id in result.stdout


def get_terminal_dimensions():
    """Get the current tmux pane dimensions (width, height in characters).

    Returns:
        tuple: (width, height) or (80, 24) as fallback
    """
    try:
        width_result = subprocess.run(
            ["tmux", "display-message", "-p", "#{pane_width}"],
            capture_output=True, text=True
        )
        height_result = subprocess.run(
            ["tmux", "display-message", "-p", "#{pane_height}"],
            capture_output=True, text=True
        )
        width = int(width_result.stdout.strip())
        height = int(height_result.stdout.strip())
        return (width, height)
    except (ValueError, subprocess.SubprocessError):
        return (80, 24)  # Fallback defaults


def get_smart_default_position():
    """Determine the best pane position based on terminal dimensions.

    Returns:
        str: "bottom" if height > 130% of width, otherwise "right"
    """
    width, height = get_terminal_dimensions()
    # If terminal is tall (height > 130% of width), use bottom pane
    if height > width * 1.3:
        return "bottom"
    return "right"


def create_chart_pane(size_percent=45, position="auto"):
    """Create a new tmux pane for charts.

    Args:
        size_percent: Percentage of screen for the new pane (default 45%)
        position: Where to place the pane:
            - "auto": Smart default (bottom if tall terminal, right otherwise)
            - "right": Pane on right side (horizontal split)
            - "left": Pane on left side (horizontal split, before)
            - "bottom": Pane on bottom (vertical split)
            - "top": Pane on top (vertical split, before)

    Returns:
        The pane ID of the newly created pane.

    Note:
        Focus automatically returns to the original pane (Claude Code pane).
        Charts display a message: "To close this chart, just ask Claude"
    """
    # Resolve "auto" to actual position
    if position == "auto":
        position = get_smart_default_position()

    # Build tmux split-window command based on position
    # -h = horizontal split, -v = vertical split
    # -b = before (creates pane to left/top instead of right/bottom)
    if position == "right":
        split_args = ["-h"]
    elif position == "left":
        split_args = ["-h", "-b"]
    elif position == "bottom":
        split_args = ["-v"]
    elif position == "top":
        split_args = ["-v", "-b"]
    else:
        split_args = ["-h"]  # Default to right

    result = subprocess.run(
        ["tmux", "split-window"] + split_args + ["-P", "-F", "#{pane_id}",
         "-l", f"{size_percent}%", "bash"],
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        raise RuntimeError(f"Failed to create tmux pane: {result.stderr}")

    pane_id = result.stdout.strip()

    # Set the pane title
    subprocess.run(["tmux", "select-pane", "-t", pane_id, "-T", "The Billboard"], capture_output=True)

    # Save the pane ID to session-scoped storage
    set_session_pane_id(pane_id)

    # Focus back on the original pane (user stays with Claude Code)
    subprocess.run(["tmux", "select-pane", "-t", ":.!"], check=True)

    return pane_id, position


def send_to_pane(pane_id, command):
    """Send a command to the specified tmux pane."""
    # Set the pane title
    subprocess.run(["tmux", "select-pane", "-t", pane_id, "-T", "The Billboard"], capture_output=True)

    # Interrupt any running command
    subprocess.run(["tmux", "send-keys", "-t", pane_id, "C-c"], check=True)
    time.sleep(0.1)

    # Clear the terminal
    subprocess.run(["tmux", "send-keys", "-t", pane_id, "clear", "Enter"], check=True)
    time.sleep(0.1)

    # Send the new command
    subprocess.run(["tmux", "send-keys", "-t", pane_id, command, "Enter"], check=True)


def close_chart_pane():
    """Close the chart canvas pane and clear session storage."""
    pane_id = get_existing_pane()
    if pane_id:
        subprocess.run(["tmux", "kill-pane", "-t", pane_id], check=True)
        # Clear session storage
        clear_session_pane_id()
        # Also clean up any legacy tmp file (for complete migration)
        get_pane_id_file().unlink(missing_ok=True)
        return True
    return False


def validate_pane_content(pane_id, wait_seconds=1):
    """
    Validate that content was successfully pushed to a pane.

    Args:
        pane_id: The tmux pane ID to validate
        wait_seconds: Seconds to wait before capturing (allows chart to render)

    Returns:
        dict with validation results:
            - success: bool - True if no errors detected
            - content: str - Captured pane content
            - errors: list - Any error messages found
            - warnings: list - Any warning messages found
    """
    import time

    # Wait for chart to render
    time.sleep(wait_seconds)

    try:
        # Capture pane content
        result = subprocess.run(
            ["tmux", "capture-pane", "-t", pane_id, "-p"],
            capture_output=True,
            text=True,
            check=True
        )
        content = result.stdout

        # Check for common error patterns
        errors = []
        warnings = []
        error_patterns = [
            "Traceback (most recent call last)",
            "Error:",
            "ERROR:",
            "Exception:",
            "FileNotFoundError",
            "ModuleNotFoundError",
            "ImportError",
            "SyntaxError",
            "NameError",
            "TypeError",
            "ValueError",
            "KeyError",
        ]

        warning_patterns = [
            "Warning:",
            "WARNING:",
            "warn:",
        ]

        for line in content.split("\n"):
            for pattern in error_patterns:
                if pattern in line:
                    errors.append(line.strip())
                    break
            for pattern in warning_patterns:
                if pattern in line:
                    warnings.append(line.strip())
                    break

        success = len(errors) == 0

        return {
            "success": success,
            "content": content,
            "errors": errors,
            "warnings": warnings,
        }

    except subprocess.CalledProcessError as e:
        return {
            "success": False,
            "content": "",
            "errors": [f"Failed to capture pane content: {e}"],
            "warnings": [],
        }


def generate_chart_script(chart_type, data, config):
    """Generate a Python script that renders the chart using plotext."""

    # Convert data and config to JSON for embedding
    # Use repr() to properly escape quotes and special characters
    data_json = json.dumps(data)
    config_json = json.dumps(config)

    # Escape single quotes for embedding in Python single-quoted string
    data_json_escaped = data_json.replace("\\", "\\\\").replace("'", "\\'")
    config_json_escaped = config_json.replace("\\", "\\\\").replace("'", "\\'")

    script = f'''#!/usr/bin/env python3
import plotext as plt
import json

# Chart data and configuration
data = json.loads('{data_json_escaped}')
config = json.loads('{config_json_escaped}')

# Chart settings
plt.clear_figure()
plt.theme("pro")  # Good theme for terminal visibility

# Set white background for better contrast
plt.canvas_color("white")
plt.axes_color("white")
plt.ticks_color("black")

title = config.get("title", "{chart_type.title()} Chart")
x_label = config.get("x_label", "X")
y_label = config.get("y_label", "Y")
color = config.get("color", "blue")

# Extract data
labels = data.get("labels", [])
values = data.get("values", [])
x = data.get("x", labels if labels else list(range(len(values))))
y = data.get("y", values)
use_numeric_x = data.get("use_numeric_x", False)

chart_type = "{chart_type}"

if chart_type == "bar":
    plt.bar(x, y, color=color)
elif chart_type == "hbar":
    plt.bar(x, y, orientation="h", color=color)
elif chart_type == "line":
    # Get marker type from config or use default
    marker = config.get("marker", "braille")
    if use_numeric_x:
        # Use numeric indices for x-axis, labels as ticks
        x_numeric = list(range(len(y)))
        plt.plot(x_numeric, y, marker=marker, color=color)
        plt.xticks(x_numeric, labels if labels else x)
    else:
        plt.plot(x, y, marker=marker, color=color)
elif chart_type == "scatter":
    # Get marker type from config or use default based on context
    marker = config.get("marker", "braille" if not use_numeric_x else "hd")
    if use_numeric_x:
        # Use numeric indices for x-axis, labels as ticks
        x_numeric = list(range(len(y)))
        plt.scatter(x_numeric, y, marker=marker, color=color)
        plt.xticks(x_numeric, labels if labels else x)
    else:
        plt.scatter(x, y, marker=marker, color=color)
elif chart_type == "histogram":
    bins = config.get("bins", 15)
    plt.hist(y, bins=bins, color=color)
elif chart_type == "multiple_lines":
    # Expects data.series = [{{"label": ..., "x": ..., "y": ...}}, ...]
    colors = ["blue", "red", "green", "orange", "purple", "cyan", "magenta", "yellow"]
    for i, series in enumerate(data.get("series", [])):
        c = colors[i % len(colors)]
        plt.plot(series["x"], series["y"], label=series.get("label", f"Series {{i+1}}"),
                 marker="braille", color=c)
else:
    # Default to bar
    plt.bar(x, y, color=color)

plt.title(title)
plt.xlabel(x_label)
plt.ylabel(y_label)
plt.show()

# Keep the chart visible
input("\\n[To close this chart, just ask Claude to close it]")
'''
    return script


def spawn_chart(chart_type, data, config, reuse_pane=True, position="auto", pane_mode="default"):
    """
    Spawn or reuse a tmux pane and display a chart.

    Args:
        chart_type: Type of chart (bar, line, scatter, histogram, hbar, multiple_lines)
        data: Chart data dict with labels/values or x/y or series
        config: Chart config dict with title, x_label, y_label, color, etc.
        reuse_pane: If True, reuse existing pane; if False, always create new (deprecated, use pane_mode)
        position: Where to place the pane:
            - "auto": Smart default (bottom if height > 130% of width, right otherwise)
            - "right": Pane on right side
            - "left": Pane on left side
            - "bottom": Pane on bottom
            - "top": Pane on top
        pane_mode: How to handle pane selection:
            - "default": Reuse tracked pane or create new (default behavior)
            - "new": Always create a new pane
            - "overwrite": Use first existing pane (other than current)
            - pane ID string (e.g., "%42"): Use specific pane

    Returns:
        dict with status, pane_id, and position

    Note:
        - Focus automatically returns to the original pane (user stays with Claude Code)
        - Charts display message: "To close this chart, just ask Claude"
    """
    if not is_in_tmux():
        return {
            "success": False,
            "error": "Not running in tmux. Terminal canvas requires tmux.",
            "hint": "Start Claude Code inside a tmux session to use terminal charts."
        }

    # Determine which pane to use based on pane_mode
    pane_id = None
    actual_position = position

    if pane_mode == "new":
        # Always create a new pane
        pass  # pane_id remains None, will create below
    elif pane_mode == "overwrite":
        # Use first existing pane (other than current)
        pane_id = get_first_other_pane()
        if not pane_id:
            return {
                "success": False,
                "error": "No other panes exist to overwrite. Current panes: " +
                        ", ".join(list_all_panes())
            }
    elif pane_mode == "default":
        # Default behavior: reuse tracked pane or create new
        pane_id = get_existing_pane() if reuse_pane else None
    elif pane_mode.startswith("%"):
        # Specific pane ID provided
        if pane_exists(pane_mode):
            pane_id = pane_mode
        else:
            return {
                "success": False,
                "error": f"Pane {pane_mode} does not exist. Available panes: " +
                        ", ".join(list_all_panes())
            }
    else:
        return {
            "success": False,
            "error": f"Invalid pane_mode: {pane_mode}. " +
                    "Use 'default', 'new', 'overwrite', or a pane ID like '%42'"
        }

    # Create pane if needed
    if not pane_id:
        try:
            pane_id, actual_position = create_chart_pane(size_percent=45, position=position)
        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to create chart pane: {e}"
            }

    # Generate the chart script
    script_content = generate_chart_script(chart_type, data, config)

    # Write to a temp file
    script_file = tempfile.NamedTemporaryFile(
        mode='w',
        suffix='.py',
        prefix='chart_',
        delete=False
    )
    script_file.write(script_content)
    script_file.close()

    # Make it executable
    os.chmod(script_file.name, 0o755)

    # Send the command to run the chart
    send_to_pane(pane_id, f"python3 {script_file.name}")

    # Determine panel location for message
    position_labels = {
        "right": "right panel",
        "left": "left panel",
        "bottom": "bottom panel",
        "top": "top panel"
    }
    panel_location = position_labels.get(actual_position, "right panel")

    return {
        "success": True,
        "pane_id": pane_id,
        "position": actual_position,
        "message": f"Chart displayed in tmux pane. Look at the {panel_location}!",
        "script_path": script_file.name
    }


def main():
    """CLI interface for chart canvas."""
    import argparse

    parser = argparse.ArgumentParser(description="Terminal Canvas for Charts")
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # spawn command
    spawn_parser = subparsers.add_parser("spawn", help="Spawn a chart in tmux pane")
    spawn_parser.add_argument("--type", default="bar",
                              choices=["bar", "hbar", "line", "scatter", "histogram", "multiple_lines"],
                              help="Chart type")
    spawn_parser.add_argument("--data", type=str, help="JSON data")
    spawn_parser.add_argument("--config", type=str, default="{}", help="JSON config")

    # close command
    subparsers.add_parser("close", help="Close the chart pane")

    # status command
    subparsers.add_parser("status", help="Check if chart pane exists")

    # demo command
    subparsers.add_parser("demo", help="Show a demo chart")

    args = parser.parse_args()

    if args.command == "spawn":
        data = json.loads(args.data) if args.data else {"labels": ["A", "B", "C"], "values": [10, 20, 15]}
        config = json.loads(args.config)
        result = spawn_chart(args.type, data, config)
        print(json.dumps(result, indent=2))

    elif args.command == "close":
        if close_chart_pane():
            print("Chart pane closed.")
        else:
            print("No chart pane to close.")

    elif args.command == "status":
        pane_id = get_existing_pane()
        if pane_id:
            print(f"Chart pane active: {pane_id}")
        else:
            print("No chart pane active.")

    elif args.command == "demo":
        # Demo chart
        demo_data = {
            "labels": ["Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island"],
            "values": [450, 380, 220, 85, 45]
        }
        demo_config = {
            "title": "Film Permits by Borough",
            "x_label": "Borough",
            "y_label": "Permits",
            "color": "blue"
        }
        result = spawn_chart("bar", demo_data, demo_config)
        print(json.dumps(result, indent=2))

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
