#!/usr/bin/env python3
"""
A2UI Generator - Generate A2UI JSON for visualizations

Generates A2UI JSON from visualization descriptions, using DataTransformer to ensure
correct data format. Works with any JavaScript visualization library:
- Vega-Lite: Standard charts (bar, line, scatter, area, histogram, pie)
- D3.js: Specialized charts (icicle, heatmap)
- Perspective.js: Interactive tables (pivot, datagrid)

Phase 7: Hybrid Architecture - Vega-Lite for standard charts, D3 for specialized.
"""

from .transformer import DataTransformer
import json


class A2UIGenerator:
    """
    Generate A2UI JSON for visualizations

    Library-agnostic generator that creates declarative visualization specifications.
    Routes to appropriate renderer:
    - Vega-Lite: bar, line, scatter, area, histogram, pie (built-in tooltips, zoom)
    - D3.js: icicle, heatmap (specialized visualizations)
    - Perspective.js: pivot, datagrid (interactive tables)
    """

    # Chart types that use Vega-Lite (standard charts with built-in interactions)
    VEGA_CHART_TYPES = {'bar', 'line', 'scatter', 'area', 'histogram', 'pie'}

    # Chart types that use D3 (specialized/custom charts)
    D3_CHART_TYPES = {'icicle', 'heatmap'}

    # Chart types that use Perspective (interactive tables)
    PERSPECTIVE_CHART_TYPES = {'pivot', 'datagrid'}

    def __init__(self):
        self.transformer = DataTransformer()

    def get_renderer_type(self, chart_type: str) -> str:
        """
        Get the renderer type for a given chart type

        Args:
            chart_type: The chart type

        Returns:
            'vega', 'd3', or 'perspective'
        """
        if chart_type in self.VEGA_CHART_TYPES:
            return 'vega'
        elif chart_type in self.D3_CHART_TYPES:
            return 'd3'
        elif chart_type in self.PERSPECTIVE_CHART_TYPES:
            return 'perspective'
        else:
            return 'unknown'

    def generate_vega_spec(self, chart_type: str, data: list, config: dict) -> dict:
        """
        Generate a Vega-Lite specification for standard charts

        This method generates a complete Vega-Lite spec that can be rendered
        client-side using vega-embed. Includes built-in tooltips and interactions.

        Args:
            chart_type: One of 'bar', 'line', 'scatter', 'area', 'histogram', 'pie'
            data: List of data objects
            config: Chart configuration (x_field, y_field, color, labels, etc.)

        Returns:
            Vega-Lite specification dict
        """
        if chart_type not in self.VEGA_CHART_TYPES:
            raise ValueError(f"Chart type '{chart_type}' is not a Vega chart type")

        # Base spec structure with improved label spacing
        base_config = {
            "background": "transparent",
            "title": {"color": "white", "fontSize": 16},
            "axis": {
                "labelColor": "white",
                "titleColor": "white",
                "gridColor": "#444",
                "domainColor": "#666",
                "labelPadding": 6,
                "titlePadding": 12
            },
            "axisX": {
                "labelLimit": 150,
                "titlePadding": 20
            },
            "axisY": {
                "labelLimit": 100,
                "titlePadding": 20
            },
            "legend": {"labelColor": "white", "titleColor": "white"},
            "view": {"stroke": "transparent"},
            "padding": {"left": 20, "right": 20, "top": 20, "bottom": 20}
        }

        spec = {
            "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
            "width": 700,
            "height": 380,
            "data": {"values": data},
            "config": base_config
        }

        # Chart-specific configuration
        if chart_type == 'bar':
            spec.update(self._vega_bar_spec(data, config))
        elif chart_type == 'line':
            spec.update(self._vega_line_spec(data, config))
        elif chart_type == 'scatter':
            spec.update(self._vega_scatter_spec(data, config))
        elif chart_type == 'area':
            spec.update(self._vega_area_spec(data, config))
        elif chart_type == 'histogram':
            spec.update(self._vega_histogram_spec(data, config))
        elif chart_type == 'pie':
            spec.update(self._vega_pie_spec(data, config))

        return spec

    def _vega_bar_spec(self, data: list, config: dict) -> dict:
        """Generate Vega-Lite bar chart spec components"""
        x_field = config.get('x_field', 'label')
        y_field = config.get('y_field', 'value')
        color = config.get('color', '#4fc3f7')

        return {
            "mark": {"type": "bar", "color": color, "tooltip": True},
            "encoding": {
                "x": {
                    "field": x_field,
                    "type": "nominal",
                    "axis": {"labelAngle": -45, "title": config.get('x_label', x_field)},
                    "sort": None
                },
                "y": {
                    "field": y_field,
                    "type": "quantitative",
                    "axis": {"title": config.get('y_label', y_field)}
                },
                "tooltip": [
                    {"field": x_field, "type": "nominal", "title": config.get('x_label', x_field)},
                    {"field": y_field, "type": "quantitative", "title": config.get('y_label', y_field), "format": ",.0f"}
                ]
            }
        }

    def _vega_line_spec(self, data: list, config: dict) -> dict:
        """Generate Vega-Lite line chart spec components"""
        x_field = config.get('x_field', 'x')
        y_field = config.get('y_field', 'y')
        color = config.get('color', '#4fc3f7')
        is_numeric = len(data) > 0 and isinstance(data[0].get(x_field), (int, float))

        return {
            "layer": [
                {"mark": {"type": "line", "color": color, "strokeWidth": config.get('line_width', 2)}},
                {"mark": {"type": "point", "color": color, "filled": True, "size": 50}}
            ],
            "encoding": {
                "x": {
                    "field": x_field,
                    "type": "quantitative" if is_numeric else "ordinal",
                    "axis": {"labelAngle": 0 if is_numeric else -45, "title": config.get('x_label', x_field)},
                    "sort": None
                },
                "y": {
                    "field": y_field,
                    "type": "quantitative",
                    "axis": {"title": config.get('y_label', y_field)}
                },
                "tooltip": [
                    {"field": x_field, "type": "quantitative" if is_numeric else "nominal", "title": config.get('x_label', x_field)},
                    {"field": y_field, "type": "quantitative", "title": config.get('y_label', y_field), "format": ",.2f"}
                ]
            }
        }

    def _vega_scatter_spec(self, data: list, config: dict) -> dict:
        """Generate Vega-Lite scatter plot spec components"""
        x_field = config.get('x_field', 'x')
        y_field = config.get('y_field', 'y')
        color = config.get('color', '#4fc3f7')
        point_size = (config.get('point_size', 5)) * 15
        is_numeric = len(data) > 0 and isinstance(data[0].get(x_field), (int, float))

        return {
            "mark": {"type": "point", "color": color, "filled": True, "size": point_size, "opacity": 0.7},
            "encoding": {
                "x": {
                    "field": x_field,
                    "type": "quantitative" if is_numeric else "ordinal",
                    "axis": {"title": config.get('x_label', x_field)},
                    "scale": {"zero": False}
                },
                "y": {
                    "field": y_field,
                    "type": "quantitative",
                    "axis": {"title": config.get('y_label', y_field)},
                    "scale": {"zero": False}
                },
                "tooltip": [
                    {"field": x_field, "type": "quantitative" if is_numeric else "nominal", "title": config.get('x_label', x_field)},
                    {"field": y_field, "type": "quantitative", "title": config.get('y_label', y_field), "format": ",.2f"}
                ]
            }
        }

    def _vega_area_spec(self, data: list, config: dict) -> dict:
        """Generate Vega-Lite area chart spec components"""
        x_field = config.get('x_field', 'x')
        y_field = config.get('y_field', 'y')
        color = config.get('color', '#4fc3f7')
        fill_opacity = config.get('fill_opacity', 0.5)
        is_numeric = len(data) > 0 and isinstance(data[0].get(x_field), (int, float))

        return {
            "mark": {
                "type": "area",
                "color": color,
                "opacity": fill_opacity,
                "line": {"color": color, "strokeWidth": 2}
            },
            "encoding": {
                "x": {
                    "field": x_field,
                    "type": "quantitative" if is_numeric else "ordinal",
                    "axis": {"labelAngle": 0 if is_numeric else -45, "title": config.get('x_label', x_field)},
                    "sort": None
                },
                "y": {
                    "field": y_field,
                    "type": "quantitative",
                    "axis": {"title": config.get('y_label', y_field)}
                },
                "tooltip": [
                    {"field": x_field, "type": "quantitative" if is_numeric else "nominal", "title": config.get('x_label', x_field)},
                    {"field": y_field, "type": "quantitative", "title": config.get('y_label', y_field), "format": ",.2f"}
                ]
            }
        }

    def _vega_histogram_spec(self, data: list, config: dict) -> dict:
        """Generate Vega-Lite histogram spec components"""
        value_field = config.get('value_field', 'value')
        color = config.get('color', '#4fc3f7')
        num_bins = config.get('bins', 20)

        return {
            "mark": {"type": "bar", "color": color, "tooltip": True},
            "encoding": {
                "x": {
                    "bin": {"maxbins": num_bins},
                    "field": value_field,
                    "type": "quantitative",
                    "axis": {"title": config.get('x_label', value_field)}
                },
                "y": {
                    "aggregate": "count",
                    "type": "quantitative",
                    "axis": {"title": config.get('y_label', 'Count')}
                },
                "tooltip": [
                    {"bin": {"maxbins": num_bins}, "field": value_field, "type": "quantitative", "title": "Range"},
                    {"aggregate": "count", "type": "quantitative", "title": "Count"}
                ]
            }
        }

    def _vega_pie_spec(self, data: list, config: dict) -> dict:
        """Generate Vega-Lite pie chart spec components"""
        label_field = config.get('name_field') or config.get('label_field') or config.get('x_field', 'label')
        value_field = config.get('value_field') or config.get('y_field', 'value')

        # Calculate total for percentage
        total = sum(d.get(value_field, 0) for d in data)

        # Add percentage to data
        for d in data:
            d['_percentage'] = f"{(d.get(value_field, 0) / total * 100):.1f}%" if total > 0 else "0%"

        return {
            "width": 400,
            "height": 400,
            "mark": {"type": "arc", "tooltip": True, "innerRadius": 0},
            "encoding": {
                "theta": {"field": value_field, "type": "quantitative", "stack": True},
                "color": {
                    "field": label_field,
                    "type": "nominal",
                    "legend": {"title": label_field, "orient": "right"}
                },
                "tooltip": [
                    {"field": label_field, "type": "nominal", "title": label_field},
                    {"field": value_field, "type": "quantitative", "title": "Value", "format": ",.0f"},
                    {"field": "_percentage", "type": "nominal", "title": "Percentage"}
                ]
            }
        }

    def _configure_perspective(self, query, data_preview):
        """
        Determine optimal Perspective configuration based on query and data

        This method analyzes the natural language query and data structure to
        automatically configure Perspective pivot tables with intelligent defaults.

        Args:
            query: Natural language query string (e.g., "Show stats by team and position")
            data_preview: First few rows of data (list of dicts)

        Returns:
            Config dict with rows, columns, aggregates, filters, expressions
        """
        if not data_preview:
            return {}

        sample = data_preview[0]
        all_columns = list(sample.keys())
        query_lower = query.lower()

        # Categorize columns by type
        categorical_cols = []
        numeric_cols = []
        temporal_cols = []

        for col in all_columns:
            value = sample[col]
            col_lower = col.lower()

            # Check for temporal
            time_keywords = ['date', 'time', 'year', 'month', 'day', 'week']
            if any(kw in col_lower for kw in time_keywords):
                temporal_cols.append(col)
            # Check for categorical (strings or small set of values)
            elif isinstance(value, str):
                categorical_cols.append(col)
            # Numeric
            elif isinstance(value, (int, float)):
                numeric_cols.append(col)

        config = {
            'rows': [],
            'columns': [],
            'aggregates': {},
            'sort': [],
            'filter': [],
            'expressions': []
        }

        # Determine rows (dimensions to group by)
        # Priority: explicitly mentioned fields, then categorical fields
        for col in categorical_cols:
            if col.lower() in query_lower:
                config['rows'].append(col)

        # If no rows identified, use first 1-2 categorical columns
        if not config['rows'] and categorical_cols:
            config['rows'] = categorical_cols[:2]

        # Determine columns (split by dimension)
        # Look for "by X and Y" pattern or second dimension
        by_pattern_keywords = ['by', 'across', 'split by']
        for keyword in by_pattern_keywords:
            if keyword in query_lower:
                # Use next categorical field not in rows
                remaining_categorical = [c for c in categorical_cols
                                        if c not in config['rows']]
                if remaining_categorical:
                    config['columns'] = [remaining_categorical[0]]
                    break

        # Determine aggregates (what to calculate)
        # Default: sum for counts/quantities, avg for rates/percentages
        for col in numeric_cols:
            col_lower = col.lower()

            # Determine aggregation function based on column name
            if any(kw in col_lower for kw in ['count', 'total', 'sum']):
                config['aggregates'][col] = 'sum'
            elif any(kw in col_lower for kw in ['avg', 'mean', 'average', 'rate', 'pct', 'percent']):
                config['aggregates'][col] = 'avg'
            elif 'min' in col_lower:
                config['aggregates'][col] = 'min'
            elif 'max' in col_lower:
                config['aggregates'][col] = 'max'
            else:
                # Default: sum for whole numbers, avg for decimals
                if isinstance(sample[col], int):
                    config['aggregates'][col] = 'sum'
                else:
                    config['aggregates'][col] = 'avg'

        # Determine sorting
        # Look for "top", "bottom", "highest", "lowest" in query
        if any(kw in query_lower for kw in ['top', 'highest', 'most', 'best']):
            # Sort by first numeric column descending
            if numeric_cols:
                config['sort'] = [[numeric_cols[0], 'desc']]
        elif any(kw in query_lower for kw in ['bottom', 'lowest', 'least', 'worst']):
            if numeric_cols:
                config['sort'] = [[numeric_cols[0], 'asc']]

        # Determine filters
        # Look for filter keywords: "where", "only", "filter"
        # This is more complex - would need NLP, so we leave empty for now
        # User can add filters interactively

        # Determine expressions (calculated columns)
        # Look for ratio/percentage requests
        if 'percentage' in query_lower or 'percent' in query_lower or '% of' in query_lower:
            # Create percentage expressions if we have numeric columns
            if len(numeric_cols) >= 2:
                config['expressions'].append(
                    f'"{numeric_cols[0]}_percent" = "{numeric_cols[0]}" / "{numeric_cols[1]}" * 100'
                )

        return config

    def generate_visualization(self, query_result, chart_type, config,
                               natural_query=None):
        """
        Generate A2UI JSON with properly formatted data

        Args:
            query_result: Raw query results from DuckDB (list of dicts)
            chart_type: 'bar', 'line', 'icicle', 'pivot', etc.
            config: Chart configuration (axes, colors, hierarchy levels, etc.)
            natural_query: Optional natural language query for recommendation

        Returns:
            A2UI JSON object with data transformed for chart type
        """

        # For Perspective (pivot/datagrid), configure initial view
        if chart_type in ['pivot', 'datagrid'] and natural_query:
            perspective_config = self._configure_perspective(
                natural_query,
                query_result[:5]  # Use first 5 rows as preview
            )
            # Merge with user config (user config takes precedence)
            for key in ['rows', 'columns', 'aggregates', 'sort', 'filter', 'expressions']:
                if key not in config or not config[key]:
                    config[key] = perspective_config.get(key, [] if key != 'aggregates' else {})

        # Transform data based on chart type requirements
        # (flat, hierarchical, network, geo, matrix)
        transformed_data = self.transformer.transform(
            query_result,
            chart_type,
            config
        )

        # Build A2UI structure
        a2ui = {
            "version": "1.0",
            "chart_type": chart_type,
            "data": transformed_data,
            "config": config
        }

        return a2ui

    def validate_a2ui(self, a2ui):
        """
        Validate A2UI JSON structure

        Args:
            a2ui: A2UI JSON object

        Returns:
            True if valid

        Raises:
            ValueError: If validation fails
        """
        # Check required fields
        required_fields = ['version', 'chart_type', 'data', 'config']
        for field in required_fields:
            if field not in a2ui:
                raise ValueError(f"Missing required field: {field}")

        # Check chart type is supported
        if a2ui['chart_type'] not in self.transformer.CHART_TYPE_FORMATS:
            supported = ', '.join(sorted(self.transformer.CHART_TYPE_FORMATS.keys()))
            raise ValueError(
                f"Chart type '{a2ui['chart_type']}' is not currently supported. "
                f"Supported types: {supported}"
            )

        return True
