#!/usr/bin/env python3
"""
Data Transformer for DuckDB-Viz Skill

Transform DuckDB query results into formats expected by different
visualization types (flat, hierarchical, matrix, etc.).

This module is library-agnostic - it formats data based on structure type,
not specific libraries. Works with D3.js, Perspective.js, and any other
JavaScript visualization library.
"""

from typing import List, Dict, Any
from .hierarchy import HierarchyBuilder


class DataTransformer:
    """
    Transform query results into chart-type-specific formats

    Maps chart types to required data formats and performs transformations.
    Currently supports 10 chart types in v1.0:
    - Flat data: bar, line, scatter, area, histogram, pie
    - Hierarchical data: icicle
    - Matrix data: heatmap
    - Pivot data: pivot, datagrid (Perspective handles client-side)
    """

    # Map chart types to required data formats
    # CURRENTLY SUPPORTED CHART TYPES (v1.0)
    CHART_TYPE_FORMATS = {
        # Flat data (no transformation needed) - D3.js basic charts
        'bar': 'flat',
        'line': 'flat',
        'scatter': 'flat',
        'area': 'flat',
        'histogram': 'flat',
        'pie': 'flat',

        # Hierarchical data (D3.js) - Currently only icicle is supported
        'icicle': 'hierarchy',

        # Matrix data (D3.js)
        'heatmap': 'matrix',

        # Perspective.js (pivot tables and data grids)
        'pivot': 'flat',      # Perspective handles pivoting client-side
        'datagrid': 'flat'    # Interactive sortable/filterable table
    }

    def __init__(self):
        self.hierarchy_builder = HierarchyBuilder()

    def transform(
        self,
        query_result: List[Dict[str, Any]],
        chart_type: str,
        config: Dict[str, Any]
    ) -> Any:
        """
        Transform query result based on chart type requirements

        Args:
            query_result: Raw data from DuckDB (list of dicts)
            chart_type: Type of chart to render (bar, line, icicle, etc.)
            config: Chart-specific configuration

        Returns:
            Data in format expected by the chart type:
            - flat: List of dicts (no transformation)
            - hierarchy: Nested {name, children, value} structure
            - matrix: List of dicts with x, y, value fields

        Raises:
            ValueError: If chart_type is not supported
        """
        chart_type = chart_type.lower()

        if chart_type not in self.CHART_TYPE_FORMATS:
            raise ValueError(
                f"Chart type '{chart_type}' is not currently supported. "
                f"Supported types: {', '.join(sorted(self.CHART_TYPE_FORMATS.keys()))}"
            )

        format_type = self.CHART_TYPE_FORMATS[chart_type]

        if format_type == 'flat':
            return self._transform_flat(query_result)
        elif format_type == 'hierarchy':
            return self._transform_hierarchy(query_result, config)
        elif format_type == 'matrix':
            return self._transform_matrix(query_result, config)
        else:
            raise ValueError(f"Unknown format type: {format_type}")

    def _transform_flat(self, query_result: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        No transformation needed for flat data charts

        Flat data charts (bar, line, scatter, area, histogram, pie)
        work directly with list of dicts from DuckDB.
        """
        return query_result

    def _transform_hierarchy(
        self,
        query_result: List[Dict[str, Any]],
        config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Build nested hierarchy from flat data (for icicle charts)

        Args:
            query_result: Flat data from DuckDB
            config: Must contain 'hierarchy_levels' and 'value_field'

        Returns:
            Nested hierarchy in {name, children, value} format
        """
        return self.hierarchy_builder.build_from_query_result(query_result, config)

    def _transform_matrix(
        self,
        query_result: List[Dict[str, Any]],
        config: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Transform to matrix format for heatmaps

        For heatmaps, query should return data with x, y, value columns.
        Usually already in correct format from SQL query.

        Example query:
            SELECT category as x, subcategory as y, COUNT(*) as value
            FROM data
            GROUP BY category, subcategory
        """
        # Validate that data has required fields
        if query_result and len(query_result) > 0:
            sample = query_result[0]
            required_fields = ['x', 'y', 'value']

            # Check if data already has x, y, value
            if all(field in sample for field in required_fields):
                return query_result

            # Otherwise, try to map from config
            if 'x_field' in config and 'y_field' in config and 'value_field' in config:
                return [
                    {
                        'x': row[config['x_field']],
                        'y': row[config['y_field']],
                        'value': row[config['value_field']]
                    }
                    for row in query_result
                ]

            # If neither works, return as-is and let frontend handle it
            return query_result

        return query_result

    def get_supported_chart_types(self) -> List[str]:
        """Get list of supported chart types"""
        return sorted(self.CHART_TYPE_FORMATS.keys())

    def get_format_for_chart_type(self, chart_type: str) -> str:
        """Get the data format required for a chart type"""
        chart_type = chart_type.lower()
        if chart_type not in self.CHART_TYPE_FORMATS:
            raise ValueError(f"Unknown chart type: {chart_type}")
        return self.CHART_TYPE_FORMATS[chart_type]


# Example usage and testing
if __name__ == '__main__':
    print("=" * 60)
    print("Data Transformer - Test Suite")
    print("=" * 60)

    transformer = DataTransformer()

    # Test 1: Flat data (no transformation)
    print("\n1. Testing flat data transformation (bar chart)...")
    flat_data = [
        {'player': 'Mahomes', 'touchdowns': 28},
        {'player': 'Allen', 'touchdowns': 25},
        {'player': 'Prescott', 'touchdowns': 23}
    ]

    result_flat = transformer.transform(flat_data, 'bar', {})
    assert result_flat == flat_data
    print("   ✓ Flat data unchanged (correct)")

    # Test 2: All flat chart types
    print("\n2. Testing all flat chart types...")
    flat_types = ['bar', 'line', 'scatter', 'area', 'histogram', 'pie', 'pivot', 'datagrid']
    for chart_type in flat_types:
        result = transformer.transform(flat_data, chart_type, {})
        assert result == flat_data
    print(f"   ✓ All {len(flat_types)} flat chart types work correctly")

    # Test 3: Hierarchical data (icicle)
    print("\n3. Testing hierarchical transformation (icicle)...")
    hierarchical_data = [
        {'conf': 'AFC', 'div': 'East', 'team': 'BUF', 'yards': 4500},
        {'conf': 'AFC', 'div': 'East', 'team': 'MIA', 'yards': 4200},
        {'conf': 'AFC', 'div': 'West', 'team': 'KC', 'yards': 5000},
        {'conf': 'NFC', 'div': 'East', 'team': 'DAL', 'yards': 4800}
    ]

    config_icicle = {
        'hierarchy_levels': ['conf', 'div', 'team'],
        'value_field': 'yards'
    }

    result_hierarchy = transformer.transform(hierarchical_data, 'icicle', config_icicle)

    assert result_hierarchy['name'] == 'Root'
    assert 'children' in result_hierarchy
    assert len(result_hierarchy['children']) == 2  # AFC, NFC
    print("   ✓ Hierarchy built correctly")
    print(f"   Structure: {len(result_hierarchy['children'])} conferences")

    # Test 4: Matrix data (heatmap)
    print("\n4. Testing matrix transformation (heatmap)...")
    matrix_data = [
        {'x': 'A', 'y': 1, 'value': 0.5},
        {'x': 'A', 'y': 2, 'value': 0.7},
        {'x': 'B', 'y': 1, 'value': 0.3}
    ]

    result_matrix = transformer.transform(matrix_data, 'heatmap', {})
    assert result_matrix == matrix_data
    print("   ✓ Matrix data preserved (already in correct format)")

    # Test 5: Matrix data with field mapping
    print("\n5. Testing matrix with field mapping...")
    matrix_data_unmapped = [
        {'category': 'A', 'subcategory': 1, 'count': 10},
        {'category': 'B', 'subcategory': 2, 'count': 20}
    ]

    config_matrix = {
        'x_field': 'category',
        'y_field': 'subcategory',
        'value_field': 'count'
    }

    result_mapped = transformer.transform(matrix_data_unmapped, 'heatmap', config_matrix)
    assert result_mapped[0]['x'] == 'A'
    assert result_mapped[0]['y'] == 1
    assert result_mapped[0]['value'] == 10
    print("   ✓ Field mapping works correctly")

    # Test 6: Unsupported chart type
    print("\n6. Testing unsupported chart type...")
    try:
        transformer.transform(flat_data, 'force_directed', {})
        print("   ✗ FAIL: Should have raised ValueError")
    except ValueError as e:
        assert "not currently supported" in str(e)
        print(f"   ✓ Correctly raised ValueError")

    # Test 7: Get supported types
    print("\n7. Testing get_supported_chart_types()...")
    supported = transformer.get_supported_chart_types()
    assert len(supported) == 10
    assert 'bar' in supported
    assert 'icicle' in supported
    print(f"   ✓ Returns {len(supported)} supported types")

    # Test 8: Get format for chart type
    print("\n8. Testing get_format_for_chart_type()...")
    assert transformer.get_format_for_chart_type('bar') == 'flat'
    assert transformer.get_format_for_chart_type('icicle') == 'hierarchy'
    assert transformer.get_format_for_chart_type('heatmap') == 'matrix'
    print("   ✓ Format lookup works correctly")

    # Test 9: Empty data
    print("\n9. Testing empty data...")
    result_empty = transformer.transform([], 'bar', {})
    assert result_empty == []
    print("   ✓ Empty data handled correctly")

    print("\n" + "=" * 60)
    print("All tests passed!")
    print("=" * 60)
    print(f"\nSupported chart types ({len(transformer.get_supported_chart_types())}):")
    for ct in transformer.get_supported_chart_types():
        fmt = transformer.get_format_for_chart_type(ct)
        print(f"  - {ct:12} ({fmt})")
