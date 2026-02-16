/**
 * Vega-Lite Adapter
 *
 * Converts A2UI JSON to Vega-Lite specifications for standard charts.
 * Provides built-in tooltips, zoom, pan, and other interactions.
 *
 * Supported chart types:
 * - bar, line, scatter, area, histogram, pie
 */

const VegaAdapter = {
    // Chart types that should use Vega-Lite
    vegaChartTypes: new Set(['bar', 'line', 'scatter', 'area', 'histogram', 'pie']),

    /**
     * Check if a chart type should use Vega-Lite
     * @param {string} chartType - The chart type to check
     * @returns {boolean}
     */
    isVegaChart(chartType) {
        return this.vegaChartTypes.has(chartType);
    },

    /**
     * Convert A2UI JSON to Vega-Lite spec
     * @param {string} chartType - The chart type
     * @param {Array} data - The data array
     * @param {Object} config - A2UI config
     * @returns {Object} Vega-Lite specification
     */
    toVegaLiteSpec(chartType, data, config) {
        const converters = {
            bar: this._barSpec.bind(this),
            line: this._lineSpec.bind(this),
            scatter: this._scatterSpec.bind(this),
            area: this._areaSpec.bind(this),
            histogram: this._histogramSpec.bind(this),
            pie: this._pieSpec.bind(this)
        };

        const converter = converters[chartType];
        if (!converter) {
            throw new Error(`No Vega-Lite converter for chart type: ${chartType}`);
        }

        return converter(data, config);
    },

    /**
     * Render Vega-Lite spec in container
     * @param {HTMLElement} container - DOM container
     * @param {Object} spec - Vega-Lite specification
     */
    async render(container, spec) {
        if (typeof vegaEmbed === 'undefined') {
            throw new Error('Vega-Embed not loaded');
        }

        // Clear container
        container.innerHTML = '';

        // Create container div for vega
        const vegaDiv = document.createElement('div');
        vegaDiv.className = 'vega-visualization';
        container.appendChild(vegaDiv);

        // Embed with options
        const result = await vegaEmbed(vegaDiv, spec, {
            actions: {
                export: true,
                source: false,
                compiled: false,
                editor: false
            },
            theme: 'dark',
            renderer: 'svg'
        });

        return result;
    },

    /**
     * Get base Vega-Lite config for dark theme with improved label spacing
     */
    _getBaseConfig() {
        return {
            background: 'transparent',
            title: {
                color: 'white',
                fontSize: 16
            },
            axis: {
                labelColor: 'white',
                titleColor: 'white',
                gridColor: '#444',
                domainColor: '#666',
                labelPadding: 6,
                titlePadding: 12
            },
            axisX: {
                labelLimit: 150,
                titlePadding: 20
            },
            axisY: {
                labelLimit: 100,
                titlePadding: 20
            },
            legend: {
                labelColor: 'white',
                titleColor: 'white'
            },
            view: {
                stroke: 'transparent'
            },
            padding: {
                left: 20,
                right: 20,
                top: 20,
                bottom: 20
            }
        };
    },

    /**
     * Bar chart specification
     */
    _barSpec(data, config) {
        const xField = config.x_field || 'label';
        const yField = config.y_field || 'value';
        const color = config.color || '#4fc3f7';

        return {
            $schema: 'https://vega.github.io/schema/vega-lite/v5.json',
            width: 700,
            height: 380,
            data: { values: data },
            mark: {
                type: 'bar',
                color: color,
                tooltip: true
            },
            encoding: {
                x: {
                    field: xField,
                    type: 'nominal',
                    axis: {
                        labelAngle: -45,
                        title: config.x_label || xField
                    },
                    sort: null
                },
                y: {
                    field: yField,
                    type: 'quantitative',
                    axis: {
                        title: config.y_label || yField
                    }
                },
                tooltip: [
                    { field: xField, type: 'nominal', title: config.x_label || xField },
                    { field: yField, type: 'quantitative', title: config.y_label || yField, format: ',.0f' }
                ]
            },
            config: this._getBaseConfig()
        };
    },

    /**
     * Line chart specification
     */
    _lineSpec(data, config) {
        const xField = config.x_field || 'x';
        const yField = config.y_field || 'y';
        const color = config.color || '#4fc3f7';

        // Detect if x-axis is numeric
        const isNumeric = data.length > 0 && typeof data[0][xField] === 'number';

        return {
            $schema: 'https://vega.github.io/schema/vega-lite/v5.json',
            width: 700,
            height: 380,
            data: { values: data },
            layer: [
                {
                    mark: {
                        type: 'line',
                        color: color,
                        strokeWidth: config.line_width || 2
                    }
                },
                {
                    mark: {
                        type: 'point',
                        color: color,
                        filled: true,
                        size: 50
                    }
                }
            ],
            encoding: {
                x: {
                    field: xField,
                    type: isNumeric ? 'quantitative' : 'ordinal',
                    axis: {
                        labelAngle: isNumeric ? 0 : -45,
                        title: config.x_label || xField
                    },
                    sort: null
                },
                y: {
                    field: yField,
                    type: 'quantitative',
                    axis: {
                        title: config.y_label || yField
                    }
                },
                tooltip: [
                    { field: xField, type: isNumeric ? 'quantitative' : 'nominal', title: config.x_label || xField },
                    { field: yField, type: 'quantitative', title: config.y_label || yField, format: ',.2f' }
                ]
            },
            config: this._getBaseConfig()
        };
    },

    /**
     * Scatter plot specification
     */
    _scatterSpec(data, config) {
        const xField = config.x_field || 'x';
        const yField = config.y_field || 'y';
        const color = config.color || '#4fc3f7';
        const pointSize = (config.point_size || 5) * 15; // Scale for Vega

        // Detect if x-axis is numeric
        const isNumeric = data.length > 0 && typeof data[0][xField] === 'number';

        // Build tooltip fields from data
        const tooltipFields = [
            { field: xField, type: isNumeric ? 'quantitative' : 'nominal', title: config.x_label || xField },
            { field: yField, type: 'quantitative', title: config.y_label || yField, format: ',.2f' }
        ];

        // Add any additional fields from config
        if (config.tooltip_fields) {
            for (const field of config.tooltip_fields) {
                if (field !== xField && field !== yField) {
                    tooltipFields.push({ field: field, type: 'nominal' });
                }
            }
        }

        return {
            $schema: 'https://vega.github.io/schema/vega-lite/v5.json',
            width: 700,
            height: 380,
            data: { values: data },
            mark: {
                type: 'point',
                color: color,
                filled: true,
                size: pointSize,
                opacity: 0.7
            },
            encoding: {
                x: {
                    field: xField,
                    type: isNumeric ? 'quantitative' : 'ordinal',
                    axis: {
                        labelAngle: isNumeric ? 0 : -45,
                        title: config.x_label || xField
                    },
                    scale: { zero: false }
                },
                y: {
                    field: yField,
                    type: 'quantitative',
                    axis: {
                        title: config.y_label || yField
                    },
                    scale: { zero: false }
                },
                tooltip: tooltipFields
            },
            config: this._getBaseConfig()
        };
    },

    /**
     * Area chart specification
     */
    _areaSpec(data, config) {
        const xField = config.x_field || 'x';
        const yField = config.y_field || 'y';
        const color = config.color || '#4fc3f7';
        const fillOpacity = config.fill_opacity || 0.5;

        // Detect if x-axis is numeric
        const isNumeric = data.length > 0 && typeof data[0][xField] === 'number';

        return {
            $schema: 'https://vega.github.io/schema/vega-lite/v5.json',
            width: 700,
            height: 380,
            data: { values: data },
            layer: [
                {
                    mark: {
                        type: 'area',
                        color: color,
                        opacity: fillOpacity,
                        line: {
                            color: color,
                            strokeWidth: 2
                        }
                    }
                }
            ],
            encoding: {
                x: {
                    field: xField,
                    type: isNumeric ? 'quantitative' : 'ordinal',
                    axis: {
                        labelAngle: isNumeric ? 0 : -45,
                        title: config.x_label || xField
                    },
                    sort: null
                },
                y: {
                    field: yField,
                    type: 'quantitative',
                    axis: {
                        title: config.y_label || yField
                    }
                },
                tooltip: [
                    { field: xField, type: isNumeric ? 'quantitative' : 'nominal', title: config.x_label || xField },
                    { field: yField, type: 'quantitative', title: config.y_label || yField, format: ',.2f' }
                ]
            },
            config: this._getBaseConfig()
        };
    },

    /**
     * Histogram specification
     */
    _histogramSpec(data, config) {
        const valueField = config.value_field || 'value';
        const color = config.color || '#4fc3f7';
        const numBins = config.bins || 20;

        return {
            $schema: 'https://vega.github.io/schema/vega-lite/v5.json',
            width: 700,
            height: 380,
            data: { values: data },
            mark: {
                type: 'bar',
                color: color,
                tooltip: true
            },
            encoding: {
                x: {
                    bin: { maxbins: numBins },
                    field: valueField,
                    type: 'quantitative',
                    axis: {
                        title: config.x_label || valueField
                    }
                },
                y: {
                    aggregate: 'count',
                    type: 'quantitative',
                    axis: {
                        title: config.y_label || 'Count'
                    }
                },
                tooltip: [
                    { bin: { maxbins: numBins }, field: valueField, type: 'quantitative', title: 'Range' },
                    { aggregate: 'count', type: 'quantitative', title: 'Count' }
                ]
            },
            config: this._getBaseConfig()
        };
    },

    /**
     * Pie chart specification (using arc mark)
     */
    _pieSpec(data, config) {
        const labelField = config.name_field || config.label_field || config.x_field || 'label';
        const valueField = config.value_field || config.y_field || 'value';

        // Calculate total for percentage
        const total = data.reduce((sum, d) => sum + (d[valueField] || 0), 0);

        // Add percentage to data
        const dataWithPct = data.map(d => ({
            ...d,
            _percentage: ((d[valueField] / total) * 100).toFixed(1) + '%'
        }));

        return {
            $schema: 'https://vega.github.io/schema/vega-lite/v5.json',
            width: 400,
            height: 400,
            data: { values: dataWithPct },
            mark: {
                type: 'arc',
                tooltip: true,
                innerRadius: 0
            },
            encoding: {
                theta: {
                    field: valueField,
                    type: 'quantitative',
                    stack: true
                },
                color: {
                    field: labelField,
                    type: 'nominal',
                    legend: {
                        title: labelField,
                        orient: 'right'
                    }
                },
                tooltip: [
                    { field: labelField, type: 'nominal', title: labelField },
                    { field: valueField, type: 'quantitative', title: 'Value', format: ',.0f' },
                    { field: '_percentage', type: 'nominal', title: 'Percentage' }
                ]
            },
            config: this._getBaseConfig()
        };
    }
};

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = VegaAdapter;
}
