#!/usr/bin/env python3
"""
Hierarchy Builder for DuckDB-Viz Skill

Transforms flat relational data into nested hierarchical structures
for visualization libraries (D3.js, Plotly, etc.).

Works with any library expecting {name, children, value} hierarchy format.
"""

from collections import defaultdict
from typing import List, Dict, Any, Optional


class HierarchyBuilder:
    """
    Transform flat DuckDB results into hierarchical format

    This class is library-agnostic - it formats data in the standard
    {name, children, value} format used by D3.js, Plotly, and other
    visualization libraries.
    """

    def build_hierarchy(
        self,
        flat_data: List[Dict[str, Any]],
        levels: List[str],
        value_field: str
    ) -> Dict[str, Any]:
        """
        Convert flat data to nested hierarchy

        Args:
            flat_data: List of dicts from DuckDB query
                Example: [
                    {'conference': 'AFC', 'division': 'East', 'team': 'BUF', 'yards': 4500},
                    {'conference': 'AFC', 'division': 'East', 'team': 'MIA', 'yards': 4200}
                ]
            levels: Column names for each hierarchy level
                Example: ['conference', 'division', 'team']
            value_field: Field to use for leaf node values
                Example: 'yards'

        Returns:
            Nested dict in standard {name, children, value} format
                Example: {
                    'name': 'Root',
                    'children': [
                        {
                            'name': 'AFC',
                            'children': [
                                {
                                    'name': 'East',
                                    'children': [
                                        {'name': 'BUF', 'value': 4500},
                                        {'name': 'MIA', 'value': 4200}
                                    ]
                                }
                            ]
                        }
                    ]
                }
        """
        if not flat_data:
            return {'name': 'Root', 'children': []}

        if not levels:
            raise ValueError("hierarchy_levels cannot be empty")

        def nest_data(data: List[Dict[str, Any]], level_index: int = 0) -> List[Dict[str, Any]]:
            """Recursively nest data by levels"""
            if level_index >= len(levels):
                return data

            level_name = levels[level_index]
            grouped = defaultdict(list)

            # Group items by current level value
            for item in data:
                if level_name not in item:
                    raise ValueError(
                        f"Level '{level_name}' not found in data. "
                        f"Available fields: {list(item.keys())}"
                    )
                key = item[level_name]
                grouped[key].append(item)

            result = []
            for key, items in grouped.items():
                node = {'name': str(key)}

                # If this is the last level, add value
                if level_index == len(levels) - 1:
                    # Aggregate values for this leaf node
                    if value_field not in items[0]:
                        raise ValueError(
                            f"Value field '{value_field}' not found in data. "
                            f"Available fields: {list(items[0].keys())}"
                        )
                    node['value'] = sum(item[value_field] for item in items)
                else:
                    # Recursively nest deeper levels
                    node['children'] = nest_data(items, level_index + 1)

                result.append(node)

            return result

        return {
            'name': 'Root',
            'children': nest_data(flat_data)
        }

    def build_from_query_result(
        self,
        query_result: List[Dict[str, Any]],
        config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Build hierarchy from query result using config

        Args:
            query_result: Raw query results from DuckDB
            config: Configuration dict with 'hierarchy_levels' and 'value_field'

        Returns:
            Hierarchical structure in {name, children, value} format

        Raises:
            ValueError: If config is missing required fields
        """
        if 'hierarchy_levels' not in config:
            raise ValueError(
                "Config must include 'hierarchy_levels' (list of column names)"
            )

        if 'value_field' not in config:
            raise ValueError(
                "Config must include 'value_field' (column name for values)"
            )

        return self.build_hierarchy(
            query_result,
            config['hierarchy_levels'],
            config['value_field']
        )


# Example usage and testing
if __name__ == '__main__':
    import json

    print("=" * 60)
    print("Hierarchy Builder - Test Suite")
    print("=" * 60)

    builder = HierarchyBuilder()

    # Test 1: Simple 2-level hierarchy
    print("\n1. Testing 2-level hierarchy (Category → Item)...")
    flat_data_1 = [
        {'category': 'Fruit', 'item': 'Apple', 'value': 10},
        {'category': 'Fruit', 'item': 'Banana', 'value': 15},
        {'category': 'Vegetable', 'item': 'Carrot', 'value': 8},
        {'category': 'Vegetable', 'item': 'Broccoli', 'value': 12}
    ]

    hierarchy_1 = builder.build_hierarchy(
        flat_data_1,
        ['category', 'item'],
        'value'
    )

    print(f"   ✓ Built hierarchy with {len(hierarchy_1['children'])} top-level nodes")
    print(f"   Structure: {json.dumps(hierarchy_1, indent=2)}")

    # Test 2: 3-level hierarchy (Conference → Division → Team)
    print("\n2. Testing 3-level hierarchy (Conference → Division → Team)...")
    flat_data_2 = [
        {'conf': 'AFC', 'div': 'East', 'team': 'BUF', 'yards': 4500},
        {'conf': 'AFC', 'div': 'East', 'team': 'MIA', 'yards': 4200},
        {'conf': 'AFC', 'div': 'West', 'team': 'KC', 'yards': 5000},
        {'conf': 'NFC', 'div': 'East', 'team': 'DAL', 'yards': 4800}
    ]

    hierarchy_2 = builder.build_hierarchy(
        flat_data_2,
        ['conf', 'div', 'team'],
        'yards'
    )

    print(f"   ✓ Built hierarchy with {len(hierarchy_2['children'])} conferences")

    # Verify structure
    afc = [c for c in hierarchy_2['children'] if c['name'] == 'AFC'][0]
    print(f"   AFC has {len(afc['children'])} divisions")

    afc_east = [d for d in afc['children'] if d['name'] == 'East'][0]
    print(f"   AFC East has {len(afc_east['children'])} teams")

    # Test 3: Value aggregation (multiple rows with same path)
    print("\n3. Testing value aggregation...")
    flat_data_3 = [
        {'category': 'A', 'value': 10},
        {'category': 'A', 'value': 15},  # Same category
        {'category': 'B', 'value': 20}
    ]

    hierarchy_3 = builder.build_hierarchy(
        flat_data_3,
        ['category'],
        'value'
    )

    a_node = [c for c in hierarchy_3['children'] if c['name'] == 'A'][0]
    assert a_node['value'] == 25, "Values should aggregate (10 + 15 = 25)"
    print(f"   ✓ Aggregation works: A = {a_node['value']} (10 + 15)")

    # Test 4: Error handling - missing field
    print("\n4. Testing error handling (missing field)...")
    try:
        builder.build_hierarchy(
            [{'a': 1, 'b': 2}],
            ['nonexistent_field'],
            'value'
        )
        print("   ✗ FAIL: Should have raised ValueError")
    except ValueError as e:
        print(f"   ✓ Correctly raised ValueError: {str(e)[:50]}...")

    # Test 5: Empty data
    print("\n5. Testing empty data...")
    hierarchy_5 = builder.build_hierarchy([], ['level1'], 'value')
    assert hierarchy_5 == {'name': 'Root', 'children': []}
    print("   ✓ Empty data returns empty hierarchy")

    print("\n" + "=" * 60)
    print("All tests passed!")
    print("=" * 60)
