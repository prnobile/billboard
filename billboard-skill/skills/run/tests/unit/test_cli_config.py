"""
Tests for CLI configuration management.

Tests cover:
- Configuration loading from config.json
- Default values for missing config
- Configuration validation
- Configuration saving (atomic writes)
- Path resolution (db_path, data_path)
- Dot notation for nested keys
- Renderer resolution priority
- Location resolution priority

Spec reference: /specs/config-management.md

NOTE: This test file tests the config module functions directly and does not
invoke the CLI. Therefore, it does not require updates for the subcommand-based
CLI migration (billboard <chart> <query> -> billboard post <chart> <query>).
The config module functions remain unchanged.
"""

import json
import pytest
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

from billboard.config import (
    load_config,
    validate_config,
    save_config,
    get_config_value,
    set_config_value,
    resolve_renderer,
    resolve_location,
    resolve_db_path,
    DEFAULT_CONFIG,
)
from billboard.constants import (
    VALID_DEFAULT_LOCATIONS,
    VALID_LOCATIONS,
    DEFAULT_SERVER_PORT,
)


class TestLoadConfig:
    """Tests for load_config function."""

    def test_load_missing_file_returns_defaults(self, tmp_path):
        """Missing config file returns default configuration."""
        config_path = tmp_path / "nonexistent.json"
        config = load_config(config_path)
        assert config == DEFAULT_CONFIG

    def test_load_valid_config(self, temp_config_file, default_config):
        """Valid config file is loaded correctly."""
        config_data = {"default_location": "terminal", "server_port": 8080}
        config_path = temp_config_file(config_data)
        config = load_config(config_path)

        assert config["default_location"] == "terminal"
        assert config["server_port"] == 8080

    def test_load_partial_config_merges_defaults(self, temp_config_file):
        """Partial config is merged with defaults."""
        config_data = {"default_location": "browser"}
        config_path = temp_config_file(config_data)
        config = load_config(config_path)

        assert config["default_location"] == "browser"
        assert config["server_port"] == DEFAULT_SERVER_PORT

    def test_load_invalid_json_returns_defaults(self, invalid_json_config_file):
        """Invalid JSON returns defaults with warning."""
        config = load_config(invalid_json_config_file)
        assert config == DEFAULT_CONFIG

    def test_load_empty_file_returns_defaults(self, tmp_path):
        """Empty file returns defaults."""
        config_path = tmp_path / "config.json"
        config_path.write_text("")
        config = load_config(config_path)
        assert config == DEFAULT_CONFIG

    def test_load_preserves_renderer_preferences(self, temp_config_file):
        """renderer_preferences are preserved from config."""
        config_data = {
            "renderer_preferences": {
                "bar": {"terminal": "plotext", "browser": "d3js"}
            }
        }
        config_path = temp_config_file(config_data)
        config = load_config(config_path)

        assert config["renderer_preferences"]["bar"]["terminal"] == "plotext"


class TestValidateConfig:
    """Tests for validate_config function."""

    def test_validate_default_config(self, default_config):
        """Default config is valid."""
        is_valid, error = validate_config(default_config)
        assert is_valid is True
        assert error is None

    def test_validate_terminal_location(self, terminal_config):
        """terminal location is valid."""
        is_valid, error = validate_config(terminal_config)
        assert is_valid is True

    def test_validate_browser_location(self, browser_config):
        """browser location is valid."""
        is_valid, error = validate_config(browser_config)
        assert is_valid is True

    def test_validate_ask_location(self, ask_config):
        """ask location is valid."""
        is_valid, error = validate_config(ask_config)
        assert is_valid is True

    def test_validate_invalid_location(self, default_config):
        """Invalid default_location fails validation."""
        config = default_config.copy()
        config["default_location"] = "invalid"
        is_valid, error = validate_config(config)

        assert is_valid is False
        assert "default_location" in error

    def test_validate_server_port_valid_range(self, default_config):
        """Valid server_port in range passes."""
        for port in [1024, 8080, 11824, 65535]:
            config = default_config.copy()
            config["server_port"] = port
            is_valid, error = validate_config(config)
            assert is_valid is True, f"Port {port} should be valid"

    def test_validate_server_port_below_range(self, default_config):
        """server_port below 1024 fails."""
        config = default_config.copy()
        config["server_port"] = 80
        is_valid, error = validate_config(config)

        assert is_valid is False
        assert "server_port" in error

    def test_validate_server_port_above_range(self, default_config):
        """server_port above 65535 fails."""
        config = default_config.copy()
        config["server_port"] = 70000
        is_valid, error = validate_config(config)

        assert is_valid is False
        assert "server_port" in error

    def test_validate_server_port_not_integer(self, default_config):
        """Non-integer server_port fails."""
        config = default_config.copy()
        config["server_port"] = "8080"
        is_valid, error = validate_config(config)

        assert is_valid is False
        assert "integer" in error.lower()

    def test_validate_renderer_preferences_valid(self, default_config):
        """Valid renderer_preferences pass."""
        config = default_config.copy()
        config["renderer_preferences"] = {
            "bar": {"terminal": "plotext", "browser": "d3js"}
        }
        is_valid, error = validate_config(config)
        assert is_valid is True

    def test_validate_renderer_preferences_invalid_location(self, default_config):
        """Invalid location in renderer_preferences fails."""
        config = default_config.copy()
        config["renderer_preferences"] = {
            "bar": {"invalid": "plotext"}
        }
        is_valid, error = validate_config(config)

        assert is_valid is False
        assert "location" in error.lower()

    def test_validate_renderer_preferences_not_dict(self, default_config):
        """Non-dict renderer_preferences fails."""
        config = default_config.copy()
        config["renderer_preferences"] = "invalid"
        is_valid, error = validate_config(config)

        assert is_valid is False


class TestSaveConfig:
    """Tests for save_config function."""

    def test_save_creates_file(self, tmp_path):
        """save_config creates config file."""
        config_path = tmp_path / "config.json"
        config = {"default_location": "terminal"}

        result = save_config(config, config_path)

        assert result is True
        assert config_path.exists()

    def test_save_writes_valid_json(self, tmp_path):
        """Saved file contains valid JSON."""
        config_path = tmp_path / "config.json"
        config = {"default_location": "browser", "server_port": 9000}

        save_config(config, config_path)
        loaded = json.loads(config_path.read_text())

        assert loaded["default_location"] == "browser"
        assert loaded["server_port"] == 9000

    def test_save_creates_parent_directories(self, tmp_path):
        """save_config creates parent directories."""
        config_path = tmp_path / "subdir" / "config.json"
        config = {"default_location": "terminal"}

        result = save_config(config, config_path)

        assert result is True
        assert config_path.exists()

    def test_save_overwrites_existing(self, temp_config_file):
        """save_config overwrites existing file."""
        config_path = temp_config_file({"default_location": "terminal"})

        new_config = {"default_location": "browser"}
        save_config(new_config, config_path)

        loaded = json.loads(config_path.read_text())
        assert loaded["default_location"] == "browser"


class TestGetConfigValue:
    """Tests for get_config_value with dot notation."""

    def test_get_top_level_key(self, default_config):
        """Get top-level key works."""
        value = get_config_value(default_config, "default_location")
        assert value == "not_set"

    def test_get_nested_key(self):
        """Get nested key with dot notation works."""
        config = {
            "renderer_preferences": {
                "bar": {"terminal": "plotext"}
            }
        }
        value = get_config_value(config, "renderer_preferences.bar.terminal")
        assert value == "plotext"

    def test_get_missing_key_returns_default(self, default_config):
        """Missing key returns default value."""
        value = get_config_value(default_config, "nonexistent", "default")
        assert value == "default"

    def test_get_missing_nested_returns_default(self, default_config):
        """Missing nested key returns default value."""
        value = get_config_value(default_config, "a.b.c", "default")
        assert value == "default"

    def test_get_default_is_none(self, default_config):
        """Default default value is None."""
        value = get_config_value(default_config, "nonexistent")
        assert value is None


class TestSetConfigValue:
    """Tests for set_config_value with dot notation."""

    def test_set_top_level_key(self, default_config):
        """Set top-level key works."""
        config = default_config.copy()
        set_config_value(config, "default_location", "browser")
        assert config["default_location"] == "browser"

    def test_set_nested_key(self, default_config):
        """Set nested key with dot notation works."""
        config = default_config.copy()
        set_config_value(config, "renderer_preferences.bar.terminal", "plotext")

        assert config["renderer_preferences"]["bar"]["terminal"] == "plotext"

    def test_set_creates_intermediate_dicts(self, default_config):
        """Setting creates intermediate dictionaries."""
        config = {}
        set_config_value(config, "a.b.c", "value")

        assert config["a"]["b"]["c"] == "value"

    def test_set_returns_config(self, default_config):
        """set_config_value returns modified config."""
        config = default_config.copy()
        result = set_config_value(config, "test", "value")

        assert result is config


class TestResolveRenderer:
    """Tests for resolve_renderer priority chain."""

    def test_cli_flag_highest_priority(self, default_config):
        """CLI flag takes highest priority."""
        renderer = resolve_renderer("bar", "terminal", default_config, "custom")
        assert renderer == "custom"

    def test_config_preference_second_priority(self, default_config):
        """Config preference takes second priority."""
        config = default_config.copy()
        config["renderer_preferences"] = {"bar": {"terminal": "custom_renderer"}}

        renderer = resolve_renderer("bar", "terminal", config, None)
        assert renderer == "custom_renderer"

    def test_default_renderer_lowest_priority(self, default_config):
        """Hardcoded default is used as fallback."""
        renderer = resolve_renderer("bar", "terminal", default_config, None)
        assert renderer == "plotext"

    def test_browser_default_renderer(self, default_config):
        """Browser default renderer is d3js."""
        renderer = resolve_renderer("bar", "browser", default_config, None)
        assert renderer == "d3js"

    def test_icicle_browser_renderer(self, default_config):
        """Icicle browser default is d3js."""
        renderer = resolve_renderer("icicle", "browser", default_config, None)
        assert renderer == "d3js"


class TestResolveLocation:
    """Tests for resolve_location priority chain."""

    def test_cli_flag_highest_priority(self, default_config):
        """CLI flag takes highest priority."""
        location, error = resolve_location(default_config, "terminal")
        assert location == "terminal"
        assert error is None

    def test_config_default_second_priority(self, terminal_config):
        """Config default_location takes second priority."""
        location, error = resolve_location(terminal_config, None)
        assert location == "terminal"
        assert error is None

    def test_ask_returns_error_state(self, ask_config):
        """ask config returns error state for prompting."""
        location, error = resolve_location(ask_config, None)
        assert location is None
        assert error == "ask"

    def test_not_set_returns_error_state(self, default_config):
        """not_set config returns error state for prompting."""
        location, error = resolve_location(default_config, None)
        assert location is None
        assert error == "not_set"

    def test_cli_overrides_ask(self, ask_config):
        """CLI flag overrides ask config."""
        location, error = resolve_location(ask_config, "browser")
        assert location == "browser"
        assert error is None


class TestResolveDbPath:
    """Tests for resolve_db_path function."""

    def test_default_db_path(self, default_config):
        """Default db_path is resolved correctly."""
        # When db_path and data_path are not set, should return DEFAULT_DB_PATH
        config = {}
        path = resolve_db_path(config)
        # Should return a Path object (the default path)
        assert isinstance(path, Path)

    def test_absolute_db_path(self, default_config):
        """Absolute db_path is used directly."""
        config = default_config.copy()
        config["db_path"] = "/absolute/path/to/db.duckdb"

        path = resolve_db_path(config)
        assert str(path) == "/absolute/path/to/db.duckdb"

    def test_relative_db_path(self, default_config):
        """Relative db_path is resolved relative to SKILL_DIR."""
        config = default_config.copy()
        config["db_path"] = "relative/db.duckdb"

        path = resolve_db_path(config)
        assert isinstance(path, Path)
        assert "relative" in str(path)
