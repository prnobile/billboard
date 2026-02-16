"""
Unit tests for A2UI JSON validation

Tests the A2UIValidator class for validating A2UI JSON payloads
according to the schema specification.
"""

import pytest
import sys
from pathlib import Path

# Import from the billboard package (installed via pip install -e)
from billboard.server.a2ui_validator import A2UIValidator, ValidationError, validate_a2ui


class TestA2UIValidation:
    """Test A2UI JSON schema validation"""

    def test_valid_a2ui_structure(self):
        """Valid A2UI JSON passes validation"""
        a2ui = {
            "version": "1.0",
            "query": "SELECT player, touchdowns FROM nfl_stats",
            "chart_type": "bar",
            "config": {
                "x_field": "player",
                "y_field": "touchdowns"
            }
        }
        assert validate_a2ui(a2ui) == True

    def test_missing_required_fields(self):
        """Missing required fields raises ValidationError"""
        a2ui = {
            "version": "1.0",
            "chart_type": "bar"
            # Missing: query, config
        }
        with pytest.raises(ValidationError, match="Missing required fields"):
            validate_a2ui(a2ui)

    def test_unsupported_chart_type(self):
        """Unsupported chart type raises ValueError"""
        a2ui = {
            "version": "1.0",
            "query": "SELECT * FROM data",
            "chart_type": "force_directed",  # Not supported in v1.0
            "config": {}
        }
        with pytest.raises(ValidationError, match="not currently supported"):
            validate_a2ui(a2ui)

    def test_supported_chart_types(self):
        """All supported chart types with minimal config validate successfully"""
        # Chart types that don't require specific config
        simple_types = [
            'bar', 'line', 'scatter', 'area', 'histogram', 'pie',
            'heatmap', 'pivot', 'datagrid'
        ]
        for chart_type in simple_types:
            a2ui = {
                "version": "1.0",
                "query": "SELECT * FROM data",
                "chart_type": chart_type,
                "config": {}
            }
            assert validate_a2ui(a2ui) == True

        # Icicle requires specific config (tested separately)
        # See test_icicle_valid_config

    def test_invalid_version(self):
        """Invalid version raises ValidationError"""
        a2ui = {
            "version": "2.0",  # Unsupported version
            "query": "SELECT * FROM data",
            "chart_type": "bar",
            "config": {}
        }
        with pytest.raises(ValidationError, match="Unsupported A2UI version"):
            validate_a2ui(a2ui)

    def test_empty_query(self):
        """Empty query raises ValidationError"""
        a2ui = {
            "version": "1.0",
            "query": "",  # Empty query
            "chart_type": "bar",
            "config": {}
        }
        with pytest.raises(ValidationError, match="cannot be empty"):
            validate_a2ui(a2ui)

    def test_icicle_requires_hierarchy_levels(self):
        """Icicle chart requires hierarchy_levels in config"""
        a2ui = {
            "version": "1.0",
            "query": "SELECT * FROM data",
            "chart_type": "icicle",
            "config": {}  # Missing hierarchy_levels
        }
        with pytest.raises(ValidationError, match="hierarchy_levels"):
            validate_a2ui(a2ui)

    def test_icicle_requires_value_field(self):
        """Icicle chart requires value_field in config"""
        a2ui = {
            "version": "1.0",
            "query": "SELECT * FROM data",
            "chart_type": "icicle",
            "config": {
                "hierarchy_levels": ["level1", "level2"]
                # Missing value_field
            }
        }
        with pytest.raises(ValidationError, match="value_field"):
            validate_a2ui(a2ui)

    def test_icicle_valid_config(self):
        """Icicle chart with valid config passes validation"""
        a2ui = {
            "version": "1.0",
            "query": "SELECT conf, div, team, yards FROM stats",
            "chart_type": "icicle",
            "config": {
                "hierarchy_levels": ["conf", "div", "team"],
                "value_field": "yards"
            }
        }
        assert validate_a2ui(a2ui) == True

    def test_pivot_config_optional(self):
        """Pivot table config is optional"""
        a2ui = {
            "version": "1.0",
            "query": "SELECT * FROM data",
            "chart_type": "pivot",
            "config": {}  # Empty config is OK for pivot
        }
        assert validate_a2ui(a2ui) == True

    def test_pivot_rows_must_be_list(self):
        """Pivot rows must be a list if provided"""
        a2ui = {
            "version": "1.0",
            "query": "SELECT * FROM data",
            "chart_type": "pivot",
            "config": {
                "rows": "team"  # Should be list, not string
            }
        }
        with pytest.raises(ValidationError, match="must be a list"):
            validate_a2ui(a2ui)

    def test_unknown_chart_type(self):
        """Completely unknown chart type raises ValidationError"""
        a2ui = {
            "version": "1.0",
            "query": "SELECT * FROM data",
            "chart_type": "unknown_chart_xyz",
            "config": {}
        }
        with pytest.raises(ValidationError, match="Unknown chart type"):
            validate_a2ui(a2ui)

    def test_config_must_be_dict(self):
        """Config must be a dictionary"""
        a2ui = {
            "version": "1.0",
            "query": "SELECT * FROM data",
            "chart_type": "bar",
            "config": "invalid"  # Should be dict
        }
        with pytest.raises(ValidationError, match="must be an object"):
            validate_a2ui(a2ui)

    def test_validator_returns_tuple(self):
        """Validator.validate() returns (bool, error_msg) tuple"""
        validator = A2UIValidator()

        # Valid case
        valid_a2ui = {
            "version": "1.0",
            "query": "SELECT 1",
            "chart_type": "bar",
            "config": {}
        }
        is_valid, error = validator.validate(valid_a2ui)
        assert is_valid == True
        assert error is None

        # Invalid case
        invalid_a2ui = {
            "version": "1.0",
            "chart_type": "bar"
            # Missing query and config
        }
        is_valid, error = validator.validate(invalid_a2ui)
        assert is_valid == False
        assert error is not None
        assert "Missing required fields" in error


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
