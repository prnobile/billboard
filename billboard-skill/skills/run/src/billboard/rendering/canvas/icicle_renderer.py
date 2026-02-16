#!/usr/bin/env python3
"""
Terminal Icicle Chart Renderer

Renders hierarchical data as icicle charts in terminal with support for:
- Static rendering
- ANSI color output
- Unicode and ASCII box drawing
- Interactive zoom (with tmux)
"""

import os
import sys
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Any, Optional

# Add skill directory to path for imports
# icicle_renderer.py is at: src/billboard/rendering/canvas/icicle_renderer.py
# Need to navigate: canvas -> rendering -> billboard -> src -> run (skill root)
SKILL_DIR = Path(__file__).parent.parent.parent.parent.parent.resolve()
sys.path.insert(0, str(SKILL_DIR / "scripts"))


class IcicleRenderer:
    """Renders hierarchical data as icicle charts in terminal."""

    def __init__(self, width=80, height=20, color_scheme=None, border_style="ascii"):
        """
        Initialize icicle renderer.

        Args:
            width: Terminal width in columns
            height: Terminal height in rows
            color_scheme: Color scheme ('depth', 'category', or None for no colors)
            border_style: Border style ('unicode' or 'ascii')
        """
        self.width = width
        self.height = height
        self.color_scheme = color_scheme
        self.border_style = border_style

    def render(self, hierarchy):
        """
        Render hierarchy to plain text (no ANSI colors).

        Args:
            hierarchy: Hierarchical data structure

        Returns:
            String representation of icicle chart
        """
        lines = self._render_hierarchy(hierarchy, use_colors=False)
        return "\n".join(lines)

    def render_ansi(self, hierarchy):
        """
        Render hierarchy with ANSI color codes.

        Args:
            hierarchy: Hierarchical data structure

        Returns:
            String representation with ANSI escape codes
        """
        lines = self._render_hierarchy(hierarchy, use_colors=True)
        return "\n".join(lines)

    def _render_hierarchy(self, hierarchy, use_colors=False):
        """Internal render method using partition layout."""
        # Get partition layout
        nodes = self.partition_layout(hierarchy, 0, self.width, 0, self.height)

        # Create canvas with None for empty cells
        canvas = [[None for _ in range(self.width)] for _ in range(self.height)]

        # Draw all nodes onto canvas (skip root node which is just a container)
        for node_info in nodes:
            if node_info["depth"] == 0:
                continue  # Skip root
            self._draw_rectangle(canvas, node_info, use_colors)

        # Convert canvas to string, replacing None with space
        lines = []
        for row in canvas:
            line = "".join(char if char is not None else " " for char in row)
            lines.append(line)
        return lines

    def partition_layout(
        self, node, x0, x1, y0, y1, depth=0, max_depth=10, is_last=True
    ):
        """
        Calculate partition layout for icicle chart.

        Args:
            node: Current hierarchy node
            x0, x1: X coordinate range for this node
            y0, y1: Y coordinate range for this node
            depth: Current depth in hierarchy
            max_depth: Maximum depth to render
            is_last: Whether this is the last node at this depth level

        Returns:
            List of dicts with node and rect coordinates
        """
        if depth > max_depth or y1 <= y0 or x1 <= x0:
            return []

        result = []

        # Get node value
        value = node.get("value", node.get("size", 0))

        # Add this node to result with is_last flag
        result.append(
            {"node": node, "rect": (x0, x1, y0, y1), "depth": depth, "is_last": is_last}
        )

        # Process children
        children = node.get("children", [])
        if children and depth < max_depth:
            # Calculate height for child level (remaining space divided by remaining levels)
            remaining_levels = max_depth - depth
            level_height = max(3, (y1 - y0) // remaining_levels)

            # Calculate total value of children for proportional distribution
            children_total = sum(
                child.get("value", child.get("size", 0)) for child in children
            )

            # Place children horizontally within parent's x range
            child_x = x0
            remaining_width = x1 - x0
            for idx, child in enumerate(children):
                child_value = child.get("value", child.get("size", 0))
                is_last = idx == len(children) - 1

                # Use children total for proportional distribution
                if children_total > 0:
                    child_width = int((child_value / children_total) * remaining_width)
                else:
                    child_width = remaining_width // len(children)

                # Ensure minimum width
                child_width = max(child_width, 4)

                # For last child, use all remaining width
                if is_last:
                    child_width = remaining_width

                # Calculate child position
                # Make adjacent rectangles share borders by overlapping
                child_x0 = child_x
                child_x1 = child_x + child_width if not is_last else x1
                child_y0 = y0 + level_height
                child_y1 = y1

                # Recursively process child
                if child_x0 < child_x1 and child_y0 < child_y1:
                    child_nodes = self.partition_layout(
                        child,
                        child_x0,
                        child_x1,
                        child_y0,
                        child_y1,
                        depth + 1,
                        max_depth,
                        is_last=False,  # Will be set in recursive call if needed
                    )
                    result.extend(child_nodes)

                # Move to next child position (shared border)
                child_x = child_x1
                remaining_width -= child_width

        return result

    def _draw_rectangle(self, canvas, node_info, use_colors):
        """
        Draw a rectangle on the canvas for a node.

        Args:
            canvas: 2D array of characters (None = empty)
            node_info: Dict with node and rect (x0, x1, y0, y1)
            use_colors: Whether to add ANSI color codes
        """
        node = node_info["node"]
        x0, x1, y0, y1 = node_info["rect"]
        depth = node_info["depth"]
        is_last = node_info.get("is_last", False)

        label = node.get("name", node.get("label", ""))
        value = node.get("value", node.get("size", 0))

        # Ensure coordinates are within bounds
        x0 = max(0, min(x0, self.width - 1))
        x1 = max(0, min(x1, self.width))
        y0 = max(0, min(y0, self.height - 1))
        y1 = max(0, min(y1, self.height))

        # Ensure minimum size for visible rectangle (need at least 3x3 for borders + label)
        if x1 - x0 < 3 or y1 - y0 < 3:
            return

        # Determine box characters
        if self.border_style == "unicode":
            tl, tr, bl, br = "┌", "┐", "└", "┘"
            h, v = "─", "│"
        else:
            tl, tr, bl, br = "+", "+", "+", "+"
            h, v = "-", "|"

        # Get color prefix/suffix if using colors
        color_prefix = ""
        color_suffix = ""
        if use_colors and self.color_scheme == "depth":
            color_code = 31 + (depth % 6)  # ANSI foreground colors 31-36 (red to cyan)
            color_prefix = f"\033[{color_code}m"
            color_suffix = "\033[0m"

        # Apply colors to border characters
        tl_c = color_prefix + tl + color_suffix if color_prefix else tl
        tr_c = color_prefix + tr + color_suffix if color_prefix else tr
        bl_c = color_prefix + bl + color_suffix if color_prefix else bl
        br_c = color_prefix + br + color_suffix if color_prefix else br
        h_c = color_prefix + h + color_suffix if color_prefix else h
        v_c = color_prefix + v + color_suffix if color_prefix else v

        # Draw rectangle borders
        for y in range(y0, y1):
            for x in range(x0, x1):
                if y < 0 or y >= self.height or x < 0 or x >= self.width:
                    continue

                is_top = y == y0
                is_bottom = y == y1 - 1
                is_left = x == x0
                is_right = x == x1 - 1
                existing = canvas[y][x]

                if is_top:
                    if is_left:
                        if existing is None:
                            canvas[y][x] = tl_c
                    elif is_right and is_last:
                        # Only draw right top corner if this is the last node
                        if existing is None:
                            canvas[y][x] = tr_c
                    else:
                        if existing is None:
                            canvas[y][x] = h_c
                elif is_bottom:
                    if is_left:
                        if existing is None:
                            canvas[y][x] = bl_c
                    elif is_right and is_last:
                        # Only draw right bottom corner if this is the last node
                        if existing is None:
                            canvas[y][x] = br_c
                    else:
                        if existing is None:
                            canvas[y][x] = h_c
                elif is_left:
                    # Draw left border only if cell is empty
                    if existing is None:
                        canvas[y][x] = v_c
                elif is_right and is_last:
                    # Only draw right border if this is the last node
                    # (for shared borders, only the last node draws the right border)
                    if existing is None:
                        canvas[y][x] = v_c

        # Draw label in center
        # Calculate available space for label (excluding borders)
        available_width = (x1 - x0) - 2  # Subtract 2 for left and right borders
        available_height = (y1 - y0) - 2  # Subtract 2 for top and bottom borders

        # Only draw label if there's enough space
        if available_width >= 4 and available_height >= 1:
            # Format label with value
            text = f"{label}: {value}"

            # Truncate text if it's too long, leaving room for ellipsis
            if len(text) > available_width:
                if available_width > 3:
                    text = text[: available_width - 3] + "..."
                else:
                    text = text[:available_width]

            # Calculate center position
            center_y = y0 + (y1 - y0) // 2
            # Start position for left-aligned centered text (with left padding)
            start_x = x0 + 1 + (available_width - len(text)) // 2

            # Ensure label is within vertical bounds (not on borders)
            if y0 + 1 <= center_y < y1 - 1:
                for i, char in enumerate(text):
                    x_pos = start_x + i
                    # Ensure we stay within horizontal bounds (not on borders)
                    if x0 + 1 <= x_pos < x1 - 1:
                        if 0 <= center_y < self.height and 0 <= x_pos < self.width:
                            # Don't overwrite any existing character
                            if canvas[center_y][x_pos] is None:
                                # Apply colors to label
                                if use_colors and color_prefix:
                                    canvas[center_y][x_pos] = (
                                        color_prefix + char + color_suffix
                                    )
                                else:
                                    canvas[center_y][x_pos] = char


def build_hierarchy(data, hierarchy_levels, value_field):
    """
    Build a hierarchical data structure from flat records.

    Args:
        data: List of dictionaries with flat data
        hierarchy_levels: List of field names for each level
        value_field: Field name for numeric values

    Returns:
        Hierarchical data structure
    """
    if not data:
        return []

    root = {"children": []}

    for record in data:
        # Keep track of nodes at each level for value propagation
        node_stack = [root]

        for i, level_field in enumerate(hierarchy_levels):
            level_value = str(record.get(level_field, ""))
            is_last_level = i == len(hierarchy_levels) - 1

            current_level = node_stack[-1]

            # Find or create node at this level
            child: Optional[Dict[str, Any]] = None
            for existing_child in current_level.get("children", []):
                if existing_child.get("name") == level_value:
                    child = existing_child
                    break

            if child is None:
                child = {
                    "name": level_value,
                    "children": [] if not is_last_level else None,
                    "value": 0,
                }
                if "children" not in current_level:
                    current_level["children"] = []
                current_level["children"].append(child)  # type: ignore

            # Add value to this node
            value = float(record.get(value_field, 0))
            child["value"] = child.get("value", 0) + value

            # Propagate value up through all ancestors (except root)
            for ancestor in node_stack[1:]:
                if ancestor is not root:
                    ancestor["value"] = ancestor.get("value", 0) + value  # type: ignore

            node_stack.append(child)

    return root


def _find_node_in_tree(node, target):
    """Recursively search for a node in the tree."""
    if node == target:
        return True
    children = node.get("children", [])
    for child in children:
        if _find_node_in_tree(child, target):
            return True
    return False


def create_nfl_test_data():
    """Create NFL test data for E2E tests."""
    return [
        {"conf": "AFC", "div": "East", "team": "BUF", "yards": 5000},
        {"conf": "AFC", "div": "East", "team": "MIA", "yards": 4500},
        {"conf": "AFC", "div": "West", "team": "KC", "yards": 5500},
        {"conf": "NFC", "div": "East", "team": "PHI", "yards": 4800},
        {"conf": "NFC", "div": "West", "team": "SF", "yards": 5500},
    ]


def simple_hierarchy():
    """Create a simple hierarchy for testing."""
    return {
        "name": "root",
        "children": [{"name": "A", "value": 60}, {"name": "B", "value": 40}],
    }


def create_tmux_session():
    """Create a new tmux session and return session ID."""
    import uuid

    session_id = f"icicle_test_{uuid.uuid4().hex[:8]}"
    subprocess.run(["tmux", "new-session", "-d", "-s", session_id], check=True)
    return session_id


def spawn_interactive_icicle(session_id, hierarchy):
    """Spawn an interactive icicle chart in the given tmux session.

    Note:
        - Focus automatically returns to the original pane (user stays with Claude Code)
        - Charts display message: "To close this chart, just ask Claude"
    """
    # Create a new pane in the session
    result = subprocess.run(
        ["tmux", "split-window", "-t", session_id, "-P", "-F", "#{pane_id}", "bash"],
        capture_output=True,
        text=True,
        check=True,
    )
    pane_id = result.stdout.strip()

    # Focus back on the original pane (user stays with Claude Code)
    subprocess.run(["tmux", "select-pane", "-t", ":.!"], check=True)

    # Generate interactive script
    script = _generate_interactive_script(hierarchy)

    # Write script to temp file
    script_file = tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False)
    script_file.write(script)
    script_file.close()

    # Send command to run the script with pane ID environment variable
    subprocess.run(
        [
            "tmux",
            "send-keys",
            "-t",
            pane_id,
            f"TMUX_PANE_ID={pane_id} python3 {script_file.name}",
            "Enter",
        ],
        check=True,
    )

    return pane_id


def _generate_interactive_script(hierarchy):
    """Generate an interactive Python script for the icicle chart."""
    import json

    hierarchy_json = json.dumps(hierarchy)

    # Compute the path to the canvas directory at generation time
    # This is where icicle_renderer.py lives, so the generated script can import it
    canvas_dir = str(Path(__file__).parent.resolve())

    return f'''#!/usr/bin/env python3
import sys
import os
import json

# Add canvas directory to path for icicle_renderer import
sys.path.insert(0, "{canvas_dir}")

from icicle_renderer import IcicleRenderer

# Parse hierarchy from JSON - use repr to avoid f-string interpretation
hierarchy_data = json.loads(repr({hierarchy_json}))

renderer = IcicleRenderer()

print("\\n[Interactive Icicle Chart - Press 'q' then Enter to quit]\\n")

# Initial render before waiting for input
print(chr(27) + "[2J")  # Clear screen
print(chr(27) + "[H")   # Move cursor to top-left
output = renderer.render(hierarchy_data)
print(output)
print("\\nPress 'q' then Enter to quit")

try:
    while True:
        # Wait for input
        import select
        if select.select([sys.stdin], [], [], None)[0]:
            line = sys.stdin.readline().strip()
            if line.lower() == 'q':
                print("\\nExiting...")
                # Kill pane after script exits
                pane_id = os.environ.get('TMUX_PANE_ID', '')
                if pane_id:
                    import subprocess
                    subprocess.run(['tmux', 'kill-pane', '-t', pane_id], check=False)
                break
            else:
                # Re-render on any keypress (including Enter)
                print(chr(27) + "[2J")  # Clear screen
                print(chr(27) + "[H")   # Move cursor to top-left
                output = renderer.render(hierarchy_data)
                print(output)
                print("\\nPress 'q' then Enter to quit")
except (EOFError, KeyboardInterrupt):
    print("\\nExiting...")
    pane_id = os.environ.get('TMUX_PANE_ID', '')
    if pane_id:
        import subprocess
        subprocess.run(['tmux', 'kill-pane', '-t', pane_id], check=False)
'''


def tmux_capture_pane(pane_id):
    """Capture the content of a tmux pane."""
    result = subprocess.run(
        ["tmux", "capture-pane", "-t", pane_id, "-p"],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def tmux_send_mouse_click(pane_id, x, y):
    """
    Simulate a mouse click in a tmux pane.

    Note: This function is limited in functionality as proper mouse click
    simulation in tmux requires the pane to be in copy mode or have mouse
    mode enabled in the application. For most use cases, this will be a
    no-op since the interactive icicle chart doesn't fully support mouse
    navigation yet.
    """
    # Try to send mouse event, but don't fail if not in appropriate mode
    result = subprocess.run(
        ["tmux", "send-keys", "-t", pane_id, "-X", "mouse"],
        capture_output=True,
        text=True
    )
    if result.returncode != 0:
        # Not in copy mode or mouse mode not supported - log but don't fail
        import sys
        print(f"Warning: Mouse click simulation not available (tmux not in appropriate mode)", file=sys.stderr)
    time.sleep(0.1)


def tmux_send_keys(pane_id, keys):
    """Send keys to a tmux pane."""
    subprocess.run(["tmux", "send-keys", "-t", pane_id, keys, "Enter"], check=True)


def tmux_pane_exists(pane_id):
    """Check if a tmux pane still exists."""
    result = subprocess.run(
        ["tmux", "list-panes", "-a", "-F", "#{pane_id}"], capture_output=True, text=True
    )
    return pane_id in result.stdout


def tmux_kill_session(session_id):
    """Kill a tmux session."""
    subprocess.run(["tmux", "kill-session", "-t", session_id], check=False)


def query_to_icicle(sql, hierarchy_levels, value_field, db_path=None):
    """
    Run SQL query and generate icicle chart.

    Args:
        sql: SQL query to execute
        hierarchy_levels: List of field names for hierarchy
        value_field: Field name for values
        db_path: Path to DuckDB database (default: auto-detect or use 'test.duckdb')

    Returns:
        Result dict with status and pane_id or output
    """
    try:
        import duckdb

        # Auto-detect database if not specified
        if db_path is None:
            import glob
            import os

            # Look for test databases in current directory
            test_dbs = glob.glob("test_*.duckdb")
            if test_dbs:
                # Use the most recently modified test database
                db_path = max(test_dbs, key=os.path.getmtime)
            else:
                db_path = "test.duckdb"

        conn = duckdb.connect(db_path)
        result = conn.execute(sql).fetchall()
        columns = [desc[0] for desc in conn.description]
        conn.close()

        # Convert to list of dicts
        data = [dict(zip(columns, row)) for row in result]

        # Build hierarchy
        hierarchy = build_hierarchy(data, hierarchy_levels, value_field)

        # Render
        renderer = IcicleRenderer()
        output = renderer.render(hierarchy)

        return {"status": "success", "output": output, "hierarchy": hierarchy}

    except Exception as e:
        return {"status": "error", "error": str(e)}


def setup_test_database(db_name):
    """
    Setup a test database with sample data.

    Args:
        db_name: Name of the database file
    """
    try:
        import duckdb

        conn = duckdb.connect(db_name)

        # Create tables based on db_name
        if "nfl" in db_name.lower():
            conn.execute("""
                CREATE TABLE IF NOT EXISTS nfl_data (
                    conference VARCHAR,
                    division VARCHAR,
                    team VARCHAR,
                    yards INTEGER
                )
            """)
            conn.execute("""
                INSERT INTO nfl_data VALUES
                ('AFC', 'East', 'BUF', 5000),
                ('AFC', 'East', 'MIA', 4500),
                ('AFC', 'West', 'KC', 5500),
                ('NFC', 'East', 'PHI', 4800),
                ('NFC', 'West', 'SF', 5500)
            """)

        elif "film_permits" in db_name.lower():
            conn.execute("""
                CREATE TABLE IF NOT EXISTS film_permits (
                    Borough VARCHAR,
                    Category VARCHAR,
                    permit_count INTEGER
                )
            """)
            conn.execute("""
                INSERT INTO film_permits VALUES
                ('Manhattan', 'Television', 120),
                ('Manhattan', 'Film', 100),
                ('Brooklyn', 'Television', 80),
                ('Brooklyn', 'Film', 70),
                ('Queens', 'Film', 40),
                ('Bronx', 'Television', 30)
            """)

        conn.close()

    except Exception as e:
        print(f"Error setting up database: {e}")
