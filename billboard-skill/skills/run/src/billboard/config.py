"""
Configuration management for billboard CLI.

Handles loading, validation, and saving of config.json.
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
import tempfile
import os

from .constants import (
    CONFIG_FILE,
    DEFAULT_SERVER_PORT,
    DATA_DIR,
    VALID_DEFAULT_LOCATIONS,
    VALID_LOCATIONS,
    DEFAULT_RENDERERS,
    USER_DATA_DIR,
    USER_CONFIG_FILE,
    USER_DB_PATH,
)
from .errors import print_warning


def ensure_billboard_dir() -> Path:
    """
    Ensure the ~/.billboard/ directory exists.

    Returns:
        Path to the billboard directory

    Raises:
        PermissionError: If directory cannot be created
        OSError: If directory creation fails for other reasons
    """
    USER_DATA_DIR.mkdir(parents=True, exist_ok=True)
    return USER_DATA_DIR


def is_initialized() -> bool:
    """
    Check if billboard has been initialized.

    Returns:
        True if ~/.billboard/data.duckdb exists, False otherwise
    """
    return USER_DB_PATH.exists()


def get_user_config_path() -> Path:
    """
    Get the path to the user config file.

    Returns:
        Path to ~/.billboard/config.json
    """
    return USER_CONFIG_FILE


def get_user_db_path() -> Path:
    """
    Get the path to the user database file.

    Returns:
        Path to ~/.billboard/data.duckdb
    """
    return USER_DB_PATH


# Default configuration values
# Uses ~/.billboard/ as the default data directory
DEFAULT_CONFIG = {
    "default_location": "not_set",
    "renderer_preferences": {},
    "server_port": DEFAULT_SERVER_PORT,
    "data_path": str(USER_DATA_DIR),
    "db_path": str(USER_DB_PATH),
}


def load_config(config_path: Optional[Path] = None) -> Dict[str, Any]:
    """
    Load configuration from config.json.

    Resolution order:
    1. Explicit config_path if provided
    2. ~/.billboard/config.json (user config)
    3. SKILL_DIR/config.json (project config)
    4. Default values

    Args:
        config_path: Optional path to config file.

    Returns:
        Configuration dictionary with defaults applied for missing values.
    """
    # Determine which config file to use
    if config_path:
        path = config_path
    elif USER_CONFIG_FILE.exists():
        path = USER_CONFIG_FILE
    elif CONFIG_FILE.exists():
        path = CONFIG_FILE
    else:
        # No config file exists - use defaults silently
        return DEFAULT_CONFIG.copy()

    try:
        with open(path, "r") as f:
            config = json.load(f)

        # Merge with defaults for any missing keys
        result = DEFAULT_CONFIG.copy()
        result.update(config)
        return result

    except json.JSONDecodeError as e:
        # Invalid JSON - warn and use defaults
        print_warning(
            f"Invalid JSON in config file: {e}",
            context=f"File: {path}"
        )
        return DEFAULT_CONFIG.copy()

    except Exception as e:
        # Other read errors - warn and use defaults
        print_warning(
            f"Could not read config file: {e}",
            context=f"File: {path}"
        )
        return DEFAULT_CONFIG.copy()


def validate_config(config: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """
    Validate configuration values.

    Args:
        config: Configuration dictionary to validate

    Returns:
        Tuple of (is_valid, error_message)
    """
    # Validate default_location
    default_location = config.get("default_location", "not_set")
    if default_location not in VALID_DEFAULT_LOCATIONS:
        return (
            False,
            f"Invalid default_location '{default_location}'. "
            f"Must be one of: {', '.join(VALID_DEFAULT_LOCATIONS)}"
        )

    # Validate server_port
    server_port = config.get("server_port", DEFAULT_SERVER_PORT)
    if not isinstance(server_port, int):
        return (False, f"server_port must be an integer, got {type(server_port).__name__}")
    if not (1024 <= server_port <= 65535):
        return (False, f"server_port must be between 1024 and 65535, got {server_port}")

    # Validate renderer_preferences structure
    renderer_prefs = config.get("renderer_preferences", {})
    if not isinstance(renderer_prefs, dict):
        return (False, "renderer_preferences must be an object")

    for chart_type, location_prefs in renderer_prefs.items():
        if not isinstance(location_prefs, dict):
            return (
                False,
                f"renderer_preferences.{chart_type} must be an object mapping location to renderer"
            )
        for location, renderer in location_prefs.items():
            if location not in VALID_LOCATIONS:
                return (
                    False,
                    f"Invalid location '{location}' in renderer_preferences.{chart_type}"
                )
            if not isinstance(renderer, str):
                return (
                    False,
                    f"renderer_preferences.{chart_type}.{location} must be a string"
                )

    return (True, None)


def save_config(config: Dict[str, Any], config_path: Optional[Path] = None) -> bool:
    """
    Save configuration to config.json using atomic write.

    Args:
        config: Configuration dictionary to save
        config_path: Optional path to config file. Defaults to CONFIG_FILE.

    Returns:
        True if successful, False otherwise
    """
    path = config_path or CONFIG_FILE

    try:
        # Ensure parent directory exists
        path.parent.mkdir(parents=True, exist_ok=True)

        # Write to temp file first (atomic write)
        fd, temp_path = tempfile.mkstemp(
            dir=path.parent,
            prefix=".config_",
            suffix=".json"
        )
        try:
            with os.fdopen(fd, "w") as f:
                json.dump(config, f, indent=2)

            # Atomic rename
            os.rename(temp_path, path)
            return True

        except Exception:
            # Clean up temp file on failure
            if os.path.exists(temp_path):
                os.unlink(temp_path)
            raise

    except Exception as e:
        print_warning(f"Could not save config: {e}")
        return False


def get_config_value(config: Dict[str, Any], key: str, default: Any = None) -> Any:
    """
    Get a configuration value with dot notation support.

    Args:
        config: Configuration dictionary
        key: Key to look up (supports dot notation like "renderer_preferences.bar.terminal")
        default: Default value if key not found

    Returns:
        Configuration value or default
    """
    parts = key.split(".")
    value = config

    for part in parts:
        if isinstance(value, dict) and part in value:
            value = value[part]
        else:
            return default

    return value


def set_config_value(config: Dict[str, Any], key: str, value: Any) -> Dict[str, Any]:
    """
    Set a configuration value with dot notation support.

    Args:
        config: Configuration dictionary (will be modified in place)
        key: Key to set (supports dot notation)
        value: Value to set

    Returns:
        Modified configuration dictionary
    """
    parts = key.split(".")
    current = config

    # Navigate to the parent of the target key
    for part in parts[:-1]:
        if part not in current:
            current[part] = {}
        current = current[part]

    # Set the value
    current[parts[-1]] = value
    return config


def resolve_renderer(
    chart_type: str,
    location: str,
    config: Dict[str, Any],
    cli_render_type: Optional[str] = None
) -> str:
    """
    Resolve the renderer to use based on CLI flag, config, and defaults.

    Priority: CLI flag > config.renderer_preferences > hardcoded defaults

    Args:
        chart_type: Type of chart
        location: Render location (terminal/browser)
        config: Configuration dictionary
        cli_render_type: Optional render type from CLI flag

    Returns:
        Renderer name to use
    """
    # Priority 1: CLI flag
    if cli_render_type:
        return cli_render_type

    # Priority 2: Config renderer_preferences
    renderer_prefs = config.get("renderer_preferences", {})
    chart_prefs = renderer_prefs.get(chart_type, {})
    if location in chart_prefs:
        return chart_prefs[location]

    # Priority 3: Hardcoded defaults
    location_defaults = DEFAULT_RENDERERS.get(location, {})
    return location_defaults.get(chart_type, "")


def resolve_location(
    config: Dict[str, Any],
    cli_location: Optional[str] = None
) -> Tuple[Optional[str], Optional[str]]:
    """
    Resolve the render location based on CLI flag and config.

    Priority: CLI flag > config.default_location

    Args:
        config: Configuration dictionary
        cli_location: Optional location from CLI flag

    Returns:
        Tuple of (location, error_state) where error_state is:
        - None if location is resolved
        - "ask" if user needs to be prompted (session-only)
        - "not_set" if user needs to be prompted (can save)
    """
    # Priority 1: CLI flag
    if cli_location:
        return (cli_location, None)

    # Priority 2: Config default_location
    default_location = config.get("default_location", "not_set")

    if default_location in ("terminal", "browser"):
        return (default_location, None)
    elif default_location == "ask":
        return (None, "ask")
    else:  # "not_set" or invalid
        return (None, "not_set")


def resolve_db_path(config: Dict[str, Any]) -> Path:
    """
    Resolve the database path from configuration.

    Resolution order:
    1. db_path in config (absolute path used directly)
    2. db_path in config (relative path resolved against USER_DATA_DIR)
    3. data_path in config:
       - If file exists, use it
       - If directory, use <data_path>/data.duckdb
    4. Default: ~/.billboard/data.duckdb

    Args:
        config: Configuration dictionary

    Returns:
        Resolved Path to database file
    """
    # Check db_path first
    db_path_str = config.get("db_path")
    if db_path_str:
        db_path = Path(db_path_str).expanduser()
        if db_path.is_absolute():
            return db_path.resolve()

        # Relative path - resolve against USER_DATA_DIR
        resolved = (USER_DATA_DIR / db_path).resolve()
        return resolved

    # Check data_path
    data_path_str = config.get("data_path")
    if data_path_str:
        data_path = Path(data_path_str).expanduser()
        if not data_path.is_absolute():
            data_path = USER_DATA_DIR / data_path

        # If it's a file, use it directly
        if data_path.is_file():
            return data_path.resolve()

        # If it's a directory, use data.duckdb inside it
        if data_path.is_dir():
            return (data_path / "data.duckdb").resolve()

    # Default: ~/.billboard/data.duckdb
    return USER_DB_PATH
