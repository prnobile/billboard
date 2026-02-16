"""
Constants and path definitions for The Billboard CLI.

Centralizes all path resolution and constant values.
"""

from pathlib import Path

# Package directory - the billboard package
PACKAGE_DIR = Path(__file__).resolve().parent

# Skill directory - the root of the billboard skill
SKILL_DIR = Path(__file__).parent.parent.parent.resolve()

# User data directory - project-local .billboard/
# Uses current working directory so each project has its own database
USER_DATA_DIR = Path.cwd() / ".billboard"
USER_CONFIG_FILE = USER_DATA_DIR / "config.json"
USER_DB_PATH = USER_DATA_DIR / "data.duckdb"

# Configuration paths (skill directory fallbacks)
CONFIG_FILE = SKILL_DIR / "config.json"
DATA_DIR = SKILL_DIR / "data"
PID_FILE = SKILL_DIR / "server.pid"

# Default paths now use user data directory
# This ensures user data persists across skill updates
DEFAULT_DB_PATH = USER_DB_PATH
DEFAULT_CONFIG_PATH = USER_CONFIG_FILE

# Sample data URL for init command
SAMPLE_DATA_URL = "https://data.cityofnewyork.us/api/views/vfnx-vebw/rows.csv?accessType=DOWNLOAD"
SAMPLE_TABLE_NAME = "sample_squirrels"
SAMPLE_TABLE_DESCRIPTION = "NYC Squirrel Census 2018 - Sightings of squirrels in Central Park"

# Tmux pane tracking - Session-scoped storage
# Uses tmux user-options for automatic cleanup when session ends
TMUX_PANE_OPTION = "@billboard_pane_id"

# Server defaults
DEFAULT_SERVER_PORT = 11824
DEFAULT_SERVER_HOST = "127.0.0.1"

# Supported chart types by location and renderer
SUPPORTED_CHART_TYPES = [
    "bar", "line", "scatter", "area", "histogram", "hbar", "pie", "icicle", "heatmap"
]

# Chart types explicitly not supported (with helpful messages)
UNSUPPORTED_CHART_TYPES = {
    "pivot": "Use DuckDB PIVOT queries and display results in terminal instead.",
    "datagrid": "Execute query directly in terminal to see tabular results.",
}

# Chart types in active development (location-specific)
IN_DEVELOPMENT_CHART_TYPES = {
    "terminal": ["icicle"],  # Under development for terminal
    "browser": [],           # None for browser
}

# Renderer support matrix
# Format: {location: {chart_type: [render_type, ...]}}
RENDERER_MATRIX = {
    "terminal": {
        "bar": ["plotext"],
        "line": ["plotext"],
        "scatter": ["plotext"],
        "histogram": ["plotext"],
        "hbar": ["plotext"],
        # "icicle": ["custom_terminal"],  # IN DEVELOPMENT
    },
    "browser": {
        "bar": ["d3js"],
        "line": ["d3js"],
        "scatter": ["d3js"],
        "area": ["d3js"],
        "histogram": ["d3js"],
        "pie": ["d3js"],
        "icicle": ["d3js"],
        "heatmap": ["d3js"],
    },
}

# Default renderers by location
DEFAULT_RENDERERS = {
    "terminal": {
        "bar": "plotext",
        "line": "plotext",
        "scatter": "plotext",
        "histogram": "plotext",
        "hbar": "plotext",
        # "icicle": "custom_terminal",  # IN DEVELOPMENT
    },
    "browser": {
        "bar": "d3js",
        "line": "d3js",
        "scatter": "d3js",
        "area": "d3js",
        "histogram": "d3js",
        "pie": "d3js",
        "icicle": "d3js",
        "heatmap": "d3js",
    },
}

# Valid location values
VALID_LOCATIONS = ["terminal", "browser"]

# Valid default_location config values (includes special states)
VALID_DEFAULT_LOCATIONS = ["terminal", "browser", "ask", "not_set"]

# Exit codes
EXIT_SUCCESS = 0
EXIT_ERROR = 1
EXIT_INTERNAL_ERROR = 2
