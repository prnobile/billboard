#!/usr/bin/env python3
"""
A2UI JSON Schema Validator

Validates A2UI JSON payloads for DuckDB-Viz skill.
Ensures chart specifications are well-formed before processing.
"""

from typing import Dict, Any, List, Optional, Tuple
import json


class ValidationError(Exception):
    """Raised when A2UI JSON validation fails"""
    pass


# Supported chart types in v1.0
SUPPORTED_CHART_TYPES = {
    # Flat data charts (D3.js)
    'bar', 'line', 'scatter', 'area', 'histogram', 'pie',

    # Hierarchical charts (D3.js)
    'icicle',

    # Matrix charts (D3.js)
    'heatmap',

    # Perspective.js
    'pivot', 'datagrid'
}


# Unsupported chart types (planned for future)
UNSUPPORTED_CHART_TYPES = {
    # Hierarchical (future)
    'tree', 'treemap', 'sunburst', 'partition', 'pack',

    # Network (future)
    'force', 'force_directed', 'sankey', 'chord', 'arc',

    # Geographic (future)
    'bubble_map', 'choropleth', 'geo'
}


class A2UIValidator:
    """
    Validates A2UI JSON payloads

    A2UI JSON Schema (v1.0):
    {
        "version": "1.0",                    # Required: A2UI version
        "query": "SELECT ...",                # Required: SQL query to execute
        "chart_type": "bar",                  # Required: Type of chart
        "config": {                           # Required: Chart configuration
            "x_field": "column_name",         # Chart-specific config
            "y_field": "column_name",
            ...
        },
        "metadata": {                         # Optional: Additional metadata
            "title": "Chart Title",
            "description": "..."
        }
    }
    """

    def __init__(self):
        self.supported_types = SUPPORTED_CHART_TYPES
        self.unsupported_types = UNSUPPORTED_CHART_TYPES

    def validate(self, a2ui_json: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        Validate A2UI JSON payload

        Args:
            a2ui_json: A2UI JSON object to validate

        Returns:
            Tuple of (is_valid, error_message)
            - (True, None) if valid
            - (False, error_message) if invalid
        """
        try:
            self._validate_structure(a2ui_json)
            self._validate_version(a2ui_json)
            self._validate_query(a2ui_json)
            self._validate_chart_type(a2ui_json)
            self._validate_config(a2ui_json)
            return (True, None)
        except ValidationError as e:
            return (False, str(e))

    def validate_or_raise(self, a2ui_json: Dict[str, Any]) -> None:
        """
        Validate A2UI JSON payload, raising ValidationError if invalid

        Args:
            a2ui_json: A2UI JSON object to validate

        Raises:
            ValidationError: If validation fails
        """
        is_valid, error_msg = self.validate(a2ui_json)
        if not is_valid:
            raise ValidationError(error_msg)

    def _validate_structure(self, a2ui_json: Dict[str, Any]) -> None:
        """Validate basic JSON structure"""
        if not isinstance(a2ui_json, dict):
            raise ValidationError(
                f"A2UI JSON must be an object, got {type(a2ui_json).__name__}"
            )

        required_fields = ['version', 'query', 'chart_type', 'config']
        missing_fields = [f for f in required_fields if f not in a2ui_json]

        if missing_fields:
            raise ValidationError(
                f"Missing required fields: {', '.join(missing_fields)}. "
                f"Required: {', '.join(required_fields)}"
            )

    def _validate_version(self, a2ui_json: Dict[str, Any]) -> None:
        """Validate A2UI version"""
        version = a2ui_json.get('version')

        if not isinstance(version, str):
            raise ValidationError(
                f"'version' must be a string, got {type(version).__name__}"
            )

        # Currently only support version 1.0
        if version not in ['1.0']:
            raise ValidationError(
                f"Unsupported A2UI version: {version}. Supported versions: 1.0"
            )

    def _validate_query(self, a2ui_json: Dict[str, Any]) -> None:
        """Validate SQL query field"""
        query = a2ui_json.get('query')

        if not isinstance(query, str):
            raise ValidationError(
                f"'query' must be a string, got {type(query).__name__}"
            )

        if not query.strip():
            raise ValidationError("'query' cannot be empty")

        # Basic SQL validation (check for dangerous keywords)
        query_upper = query.upper()

        # Allow most SQL operations, but warn about potentially destructive ones
        # Note: DuckDB connection should be read-only or have proper permissions
        dangerous_keywords = ['DROP DATABASE', 'DROP SCHEMA _skill']
        for keyword in dangerous_keywords:
            if keyword in query_upper:
                raise ValidationError(
                    f"Query contains potentially dangerous operation: {keyword}"
                )

    def _validate_chart_type(self, a2ui_json: Dict[str, Any]) -> None:
        """Validate chart type"""
        chart_type = a2ui_json.get('chart_type')

        if not isinstance(chart_type, str):
            raise ValidationError(
                f"'chart_type' must be a string, got {type(chart_type).__name__}"
            )

        chart_type = chart_type.lower()

        # Check if unsupported (but known future type)
        if chart_type in self.unsupported_types:
            raise ValidationError(
                f"Chart type '{chart_type}' is not currently supported. "
                f"This chart type is planned for future implementation. "
                f"Supported types: {', '.join(sorted(self.supported_types))}"
            )

        # Check if unknown type
        if chart_type not in self.supported_types:
            raise ValidationError(
                f"Unknown chart type '{chart_type}'. "
                f"Supported types: {', '.join(sorted(self.supported_types))}"
            )

    def _validate_config(self, a2ui_json: Dict[str, Any]) -> None:
        """Validate chart configuration"""
        config = a2ui_json.get('config')

        if not isinstance(config, dict):
            raise ValidationError(
                f"'config' must be an object, got {type(config).__name__}"
            )

        chart_type = a2ui_json.get('chart_type', '').lower()

        # Chart-specific validation
        if chart_type == 'icicle':
            self._validate_icicle_config(config)
        elif chart_type == 'pivot':
            self._validate_pivot_config(config)
        elif chart_type in ['bar', 'line', 'scatter', 'area']:
            self._validate_flat_chart_config(config, chart_type)

    def _validate_icicle_config(self, config: Dict[str, Any]) -> None:
        """Validate icicle chart configuration"""
        if 'hierarchy_levels' not in config:
            raise ValidationError(
                "Icicle chart requires 'hierarchy_levels' in config "
                "(list of column names for each hierarchy level)"
            )

        hierarchy_levels = config['hierarchy_levels']
        if not isinstance(hierarchy_levels, list):
            raise ValidationError(
                "'hierarchy_levels' must be a list of column names"
            )

        if len(hierarchy_levels) < 1:
            raise ValidationError(
                "'hierarchy_levels' must contain at least one level"
            )

        if 'value_field' not in config:
            raise ValidationError(
                "Icicle chart requires 'value_field' in config "
                "(column name to use for node values)"
            )

    def _validate_pivot_config(self, config: Dict[str, Any]) -> None:
        """Validate Perspective pivot table configuration"""
        # Pivot config is optional - Perspective can auto-configure
        # But if provided, validate structure

        if 'rows' in config and not isinstance(config['rows'], list):
            raise ValidationError("'rows' must be a list of column names")

        if 'columns' in config and not isinstance(config['columns'], list):
            raise ValidationError("'columns' must be a list of column names")

        if 'aggregates' in config and not isinstance(config['aggregates'], dict):
            raise ValidationError("'aggregates' must be an object mapping column to aggregation function")

    def _validate_flat_chart_config(self, config: Dict[str, Any], chart_type: str) -> None:
        """Validate configuration for flat data charts (bar, line, scatter, area)"""
        # For most flat charts, we expect x_field and y_field
        # But these can be optional if data has specific structure
        pass  # Minimal validation - config is flexible


def validate_a2ui(a2ui_json: Dict[str, Any]) -> bool:
    """
    Convenience function to validate A2UI JSON

    Args:
        a2ui_json: A2UI JSON object to validate

    Returns:
        True if valid

    Raises:
        ValidationError: If validation fails
    """
    validator = A2UIValidator()
    validator.validate_or_raise(a2ui_json)
    return True


def get_supported_chart_types() -> List[str]:
    """Get list of supported chart types"""
    return sorted(SUPPORTED_CHART_TYPES)


def get_unsupported_chart_types() -> List[str]:
    """Get list of unsupported chart types (planned for future)"""
    return sorted(UNSUPPORTED_CHART_TYPES)


# Example usage and testing
if __name__ == '__main__':
    import sys

    # Test valid A2UI
    valid_a2ui = {
        "version": "1.0",
        "query": "SELECT player, touchdowns FROM nfl_stats ORDER BY touchdowns DESC LIMIT 10",
        "chart_type": "bar",
        "config": {
            "x_field": "player",
            "y_field": "touchdowns",
            "title": "Top 10 Touchdown Leaders"
        }
    }

    # Test invalid A2UI (missing fields)
    invalid_a2ui_missing = {
        "version": "1.0",
        "chart_type": "bar"
        # Missing: query, config
    }

    # Test invalid A2UI (unsupported chart type)
    invalid_a2ui_unsupported = {
        "version": "1.0",
        "query": "SELECT * FROM data",
        "chart_type": "force_directed",  # Not supported in v1.0
        "config": {}
    }

    validator = A2UIValidator()

    print("=" * 60)
    print("A2UI Validator - Test Suite")
    print("=" * 60)

    # Test 1: Valid A2UI
    print("\n1. Testing valid A2UI...")
    is_valid, error = validator.validate(valid_a2ui)
    if is_valid:
        print("   ✓ PASS: Valid A2UI accepted")
    else:
        print(f"   ✗ FAIL: {error}")
        sys.exit(1)

    # Test 2: Invalid A2UI (missing fields)
    print("\n2. Testing invalid A2UI (missing fields)...")
    is_valid, error = validator.validate(invalid_a2ui_missing)
    if not is_valid:
        print(f"   ✓ PASS: Invalid A2UI rejected")
        print(f"   Error: {error}")
    else:
        print("   ✗ FAIL: Invalid A2UI incorrectly accepted")
        sys.exit(1)

    # Test 3: Invalid A2UI (unsupported chart type)
    print("\n3. Testing invalid A2UI (unsupported chart type)...")
    is_valid, error = validator.validate(invalid_a2ui_unsupported)
    if not is_valid:
        print(f"   ✓ PASS: Unsupported chart type rejected")
        print(f"   Error: {error}")
    else:
        print("   ✗ FAIL: Unsupported chart type incorrectly accepted")
        sys.exit(1)

    # Test 4: Icicle validation
    print("\n4. Testing icicle chart validation...")
    icicle_a2ui = {
        "version": "1.0",
        "query": "SELECT conf, div, team, SUM(yards) as total FROM stats GROUP BY 1,2,3",
        "chart_type": "icicle",
        "config": {
            "hierarchy_levels": ["conf", "div", "team"],
            "value_field": "total"
        }
    }
    is_valid, error = validator.validate(icicle_a2ui)
    if is_valid:
        print("   ✓ PASS: Valid icicle config accepted")
    else:
        print(f"   ✗ FAIL: {error}")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("All tests passed!")
    print("=" * 60)

    print("\nSupported chart types:")
    for chart_type in get_supported_chart_types():
        print(f"  - {chart_type}")
