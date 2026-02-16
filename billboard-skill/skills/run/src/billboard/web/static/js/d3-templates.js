/**
 * D3.js Visualization Templates
 *
 * Pre-built chart templates based on D3.js and Observable Gallery patterns.
 * Each template renders a specific chart type from standardized data formats.
 *
 * Chart types (Phase 7 - Hybrid Architecture):
 * - Standard charts (bar, line, scatter, area, histogram, pie) - Now use Vega-Lite
 *   D3 templates kept as fallback if Vega-Lite is unavailable
 * - Specialized charts (icicle, heatmap) - Use D3 with D3Utils
 *
 * Uses D3Utils for shared functionality (tooltips, hover, dimensions).
 */

const D3Templates = {
    /**
     * Bar Chart Template
     *
     * Data format: [{label: string, value: number}, ...]
     * Config: {x_field, y_field, color, title, x_label, y_label}
     */
    bar: {
        render(container, data, config) {
            container.innerHTML = '';

            const xField = config.x_field || 'label';
            const yField = config.y_field || 'value';
            const color = config.color || '#4fc3f7';

            const dims = D3Utils.setupDimensions({});
            const { svg, g } = D3Utils.createSVG(container, dims.outerWidth, dims.outerHeight, dims.margin);

            // X scale
            const x = d3.scaleBand()
                .domain(data.map(d => d[xField]))
                .range([0, dims.width])
                .padding(0.1);

            // Y scale
            const y = d3.scaleLinear()
                .domain([0, d3.max(data, d => d[yField])])
                .nice()
                .range([dims.height, 0]);

            // Draw bars
            g.selectAll('.bar')
                .data(data)
                .enter().append('rect')
                .attr('class', 'bar')
                .attr('x', d => x(d[xField]))
                .attr('width', x.bandwidth())
                .attr('y', d => y(d[yField]))
                .attr('height', d => dims.height - y(d[yField]))
                .attr('fill', color)
                .on('mouseover', function(event, d) {
                    d3.select(this).attr('fill', d3.color(color).darker());
                })
                .on('mouseout', function() {
                    d3.select(this).attr('fill', color);
                });

            // X axis
            g.append('g')
                .attr('transform', `translate(0,${dims.height})`)
                .call(d3.axisBottom(x))
                .selectAll('text')
                .attr('transform', 'rotate(-45)')
                .style('text-anchor', 'end');

            // Y axis
            g.append('g')
                .call(d3.axisLeft(y));

            // Axis labels
            D3Utils.addAxisLabels(g, {
                width: dims.width,
                height: dims.height,
                xLabel: config.x_label,
                yLabel: config.y_label
            });
        }
    },

    /**
     * Line Chart Template
     *
     * Data format: [{x: value, y: value}, ...]
     * Config: {x_field, y_field, color, title, x_label, y_label}
     */
    line: {
        render(container, data, config) {
            container.innerHTML = '';

            const xField = config.x_field || 'x';
            const yField = config.y_field || 'y';
            const color = config.color || '#4fc3f7';

            const dims = D3Utils.setupDimensions({});
            const { svg, g } = D3Utils.createSVG(container, dims.outerWidth, dims.outerHeight, dims.margin);

            // Detect if x-axis is numeric or categorical/temporal
            const firstXValue = data[0][xField];
            const isNumeric = typeof firstXValue === 'number';

            // X scale - use scaleLinear for numbers, scalePoint for strings/dates
            let x;
            if (isNumeric) {
                x = d3.scaleLinear()
                    .domain(d3.extent(data, d => d[xField]))
                    .range([0, dims.width]);
            } else {
                x = d3.scalePoint()
                    .domain(data.map(d => d[xField]))
                    .range([0, dims.width])
                    .padding(0.5);
            }

            // Y scale
            const y = d3.scaleLinear()
                .domain(d3.extent(data, d => d[yField]))
                .nice()
                .range([dims.height, 0]);

            // Line generator
            const line = d3.line()
                .x(d => x(d[xField]))
                .y(d => y(d[yField]));

            // Draw line
            g.append('path')
                .datum(data)
                .attr('fill', 'none')
                .attr('stroke', color)
                .attr('stroke-width', config.line_width || 2)
                .attr('d', line);

            // Draw points
            g.selectAll('.dot')
                .data(data)
                .enter().append('circle')
                .attr('class', 'dot')
                .attr('cx', d => x(d[xField]))
                .attr('cy', d => y(d[yField]))
                .attr('r', 4)
                .attr('fill', color);

            // X axis - rotate labels for date strings
            const xAxis = g.append('g')
                .attr('transform', `translate(0,${dims.height})`)
                .call(d3.axisBottom(x));

            if (!isNumeric) {
                xAxis.selectAll('text')
                    .attr('transform', 'rotate(-45)')
                    .style('text-anchor', 'end');
            }

            // Y axis
            g.append('g')
                .call(d3.axisLeft(y));

            // Axis labels
            D3Utils.addAxisLabels(g, {
                width: dims.width,
                height: dims.height,
                xLabel: config.x_label,
                yLabel: config.y_label
            });
        }
    },

    /**
     * Scatter Plot Template
     *
     * Data format: [{x: value, y: value}, ...]
     * Config: {x_field, y_field, color, title, x_label, y_label}
     */
    scatter: {
        render(container, data, config) {
            container.innerHTML = '';

            const xField = config.x_field || 'x';
            const yField = config.y_field || 'y';
            const color = config.color || '#4fc3f7';
            const pointSize = config.point_size || 5;

            const dims = D3Utils.setupDimensions({});
            const { svg, g } = D3Utils.createSVG(container, dims.outerWidth, dims.outerHeight, dims.margin);

            // Detect if x-axis is numeric or categorical/temporal
            const firstXValue = data[0][xField];
            const isNumeric = typeof firstXValue === 'number';

            // X scale - use scaleLinear for numbers, scalePoint for strings/dates
            let x;
            if (isNumeric) {
                x = d3.scaleLinear()
                    .domain(d3.extent(data, d => d[xField]))
                    .nice()
                    .range([0, dims.width]);
            } else {
                x = d3.scalePoint()
                    .domain(data.map(d => d[xField]))
                    .range([0, dims.width])
                    .padding(0.5);
            }

            // Y scale
            const y = d3.scaleLinear()
                .domain(d3.extent(data, d => d[yField]))
                .nice()
                .range([dims.height, 0]);

            // Draw points
            g.selectAll('.dot')
                .data(data)
                .enter().append('circle')
                .attr('class', 'dot')
                .attr('cx', d => x(d[xField]))
                .attr('cy', d => y(d[yField]))
                .attr('r', pointSize)
                .attr('fill', color)
                .attr('opacity', 0.7);

            // X axis - rotate labels for date strings
            const xAxis = g.append('g')
                .attr('transform', `translate(0,${dims.height})`)
                .call(d3.axisBottom(x));

            if (!isNumeric) {
                xAxis.selectAll('text')
                    .attr('transform', 'rotate(-45)')
                    .style('text-anchor', 'end');
            }

            // Y axis
            g.append('g')
                .call(d3.axisLeft(y));

            // Axis labels
            D3Utils.addAxisLabels(g, {
                width: dims.width,
                height: dims.height,
                xLabel: config.x_label,
                yLabel: config.y_label
            });
        }
    },

    /**
     * Area Chart Template
     *
     * Data format: [{x: value, y: value}, ...]
     * Config: {x_field, y_field, color, title, x_label, y_label}
     */
    area: {
        render(container, data, config) {
            container.innerHTML = '';

            const xField = config.x_field || 'x';
            const yField = config.y_field || 'y';
            const color = config.color || '#4fc3f7';
            const fillOpacity = config.fill_opacity || 0.5;

            const dims = D3Utils.setupDimensions({});
            const { svg, g } = D3Utils.createSVG(container, dims.outerWidth, dims.outerHeight, dims.margin);

            // Detect if x-axis is numeric or categorical/temporal
            const firstXValue = data[0][xField];
            const isNumeric = typeof firstXValue === 'number';

            // X scale - use scaleLinear for numbers, scalePoint for strings/dates
            let x;
            if (isNumeric) {
                x = d3.scaleLinear()
                    .domain(d3.extent(data, d => d[xField]))
                    .range([0, dims.width]);
            } else {
                x = d3.scalePoint()
                    .domain(data.map(d => d[xField]))
                    .range([0, dims.width])
                    .padding(0.5);
            }

            // Y scale
            const y = d3.scaleLinear()
                .domain([0, d3.max(data, d => d[yField])])
                .nice()
                .range([dims.height, 0]);

            // Area generator
            const area = d3.area()
                .x(d => x(d[xField]))
                .y0(dims.height)
                .y1(d => y(d[yField]));

            // Draw area
            g.append('path')
                .datum(data)
                .attr('fill', color)
                .attr('fill-opacity', fillOpacity)
                .attr('d', area);

            // Draw line on top
            const line = d3.line()
                .x(d => x(d[xField]))
                .y(d => y(d[yField]));

            g.append('path')
                .datum(data)
                .attr('fill', 'none')
                .attr('stroke', color)
                .attr('stroke-width', 2)
                .attr('d', line);

            // X axis - rotate labels for date strings
            const xAxis = g.append('g')
                .attr('transform', `translate(0,${dims.height})`)
                .call(d3.axisBottom(x));

            if (!isNumeric) {
                xAxis.selectAll('text')
                    .attr('transform', 'rotate(-45)')
                    .style('text-anchor', 'end');
            }

            // Y axis
            g.append('g')
                .call(d3.axisLeft(y));

            // Axis labels
            D3Utils.addAxisLabels(g, {
                width: dims.width,
                height: dims.height,
                xLabel: config.x_label,
                yLabel: config.y_label
            });
        }
    },

    /**
     * Histogram Template
     *
     * Data format: [{value: number}, ...]
     * Config: {value_field, bins, color, title, x_label, y_label}
     */
    histogram: {
        render(container, data, config) {
            container.innerHTML = '';

            const valueField = config.value_field || 'value';
            const numBins = config.bins || 20;
            const color = config.color || '#4fc3f7';

            const dims = D3Utils.setupDimensions({});
            const { svg, g } = D3Utils.createSVG(container, dims.outerWidth, dims.outerHeight, dims.margin);

            // X scale
            const x = d3.scaleLinear()
                .domain(d3.extent(data, d => d[valueField]))
                .nice()
                .range([0, dims.width]);

            // Create bins
            const bins = d3.bin()
                .domain(x.domain())
                .thresholds(x.ticks(numBins))
                .value(d => d[valueField])
                (data);

            // Y scale
            const y = d3.scaleLinear()
                .domain([0, d3.max(bins, d => d.length)])
                .nice()
                .range([dims.height, 0]);

            // Draw bars
            g.selectAll('.bar')
                .data(bins)
                .enter().append('rect')
                .attr('class', 'bar')
                .attr('x', d => x(d.x0) + 1)
                .attr('width', d => Math.max(0, x(d.x1) - x(d.x0) - 1))
                .attr('y', d => y(d.length))
                .attr('height', d => dims.height - y(d.length))
                .attr('fill', color);

            // X axis
            g.append('g')
                .attr('transform', `translate(0,${dims.height})`)
                .call(d3.axisBottom(x));

            // Y axis
            g.append('g')
                .call(d3.axisLeft(y));

            // Axis labels
            D3Utils.addAxisLabels(g, {
                width: dims.width,
                height: dims.height,
                xLabel: config.x_label,
                yLabel: config.y_label
            });
        }
    },

    /**
     * Pie Chart Template
     *
     * Data format: [{label: string, value: number}, ...]
     * Config: {label_field, value_field, title}
     */
    pie: {
        render(container, data, config) {
            container.innerHTML = '';

            const labelField = config.name_field || config.label_field || config.x_field || 'label';
            const valueField = config.value_field || config.y_field || 'value';

            const width = 800;
            const height = 500;
            const chartWidth = 500;
            const legendWidth = 300;
            const radius = Math.min(chartWidth, height) / 2 - 40;

            const svg = d3.select(container)
                .append('svg')
                .attr('width', width)
                .attr('height', height);

            // Pie chart group
            const pieGroup = svg.append('g')
                .attr('transform', `translate(${chartWidth/2},${height/2})`);

            // Color scale
            const color = d3.scaleOrdinal(d3.schemeCategory10);

            // Pie generator
            const pie = d3.pie()
                .value(d => d[valueField]);

            // Arc generator
            const arc = d3.arc()
                .innerRadius(0)
                .outerRadius(radius);

            // Draw slices
            const slices = pieGroup.selectAll('.slice')
                .data(pie(data))
                .enter().append('g')
                .attr('class', 'slice');

            slices.append('path')
                .attr('d', arc)
                .attr('fill', (d, i) => color(i))
                .attr('stroke', 'white')
                .attr('stroke-width', 2);

            // Calculate total for percentages
            const total = d3.sum(data, d => d[valueField]);

            // Add labels with name, value, and percentage
            slices.append('text')
                .attr('transform', d => `translate(${arc.centroid(d)})`)
                .attr('text-anchor', 'middle')
                .attr('fill', 'white')
                .attr('font-weight', 'bold')
                .attr('font-size', '14px')
                .each(function(d) {
                    const label = d.data[labelField];
                    const value = d.data[valueField];
                    const percentage = ((value / total) * 100).toFixed(1);

                    // Only show labels if slice is large enough (> 3%)
                    if (percentage > 3) {
                        const text = d3.select(this);
                        // Line 1: Name
                        text.append('tspan')
                            .attr('x', 0)
                            .attr('dy', '-0.3em')
                            .text(label);
                        // Line 2: Value
                        text.append('tspan')
                            .attr('x', 0)
                            .attr('dy', '1.2em')
                            .attr('font-size', '12px')
                            .text(value.toLocaleString());
                        // Line 3: Percentage
                        text.append('tspan')
                            .attr('x', 0)
                            .attr('dy', '1.2em')
                            .attr('font-size', '12px')
                            .text(`(${percentage}%)`);
                    }
                });

            // Add legend
            const legend = svg.append('g')
                .attr('transform', `translate(${chartWidth + 20}, 50)`);

            const legendItems = legend.selectAll('.legend-item')
                .data(data)
                .enter().append('g')
                .attr('class', 'legend-item')
                .attr('transform', (d, i) => `translate(0, ${i * 30})`);

            // Legend color boxes
            legendItems.append('rect')
                .attr('width', 18)
                .attr('height', 18)
                .attr('fill', (d, i) => color(i));

            // Legend text
            legendItems.append('text')
                .attr('x', 24)
                .attr('y', 9)
                .attr('dy', '0.35em')
                .style('font-size', '14px')
                .text((d, i) => {
                    const label = d[labelField];
                    const value = d[valueField];
                    const percentage = ((value / total) * 100).toFixed(1);
                    return `${label}: ${value.toLocaleString()} (${percentage}%)`;
                });
        }
    },

    /**
     * Icicle Chart Template (Hierarchical, Zoomable)
     *
     * Data format: {name: string, children: [...], value: number}
     * Config: {title}
     *
     * Uses D3Utils for tooltips and hover effects.
     */
    icicle: {
        render(container, data, config) {
            container.innerHTML = '';

            const width = 800;
            const fullHeight = 500;

            // Create hierarchy
            const root = d3.hierarchy(data)
                .sum(d => d.value)
                .sort((a, b) => b.value - a.value);

            // Partition layout with full height (includes root)
            const partition = d3.partition()
                .size([width, fullHeight])
                .padding(1);

            partition(root);

            // Calculate the root's height to offset visible content
            const rootHeight = root.y1 - root.y0;
            const visibleHeight = fullHeight - rootHeight + 30; // +30 for instruction text

            // Create SVG with reduced height (excluding root space)
            const { svg } = D3Utils.createSVG(container, width, visibleHeight);

            // Create tooltip using D3Utils
            const tooltip = D3Utils.createTooltip(container);

            // Color scale using D3Utils - start from depth 1 colors
            const color = D3Utils.createColorScale('categorical', d3.range(10));

            // Keep track of current focus node
            let focus = root;

            // Filter out root node (depth 0) for rendering
            const visibleNodes = root.descendants().filter(d => d.depth > 0);

            // Create cell groups (excluding root)
            // Use 'g.cell' selector to avoid matching the empty g from createSVG
            const cell = svg.selectAll('g.cell')
                .data(visibleNodes)
                .enter().append('g')
                .attr('class', 'cell');

            // Add rectangles with click handler - offset y by rootHeight
            const rects = cell.append('rect')
                .attr('x', d => d.x0)
                .attr('y', d => d.y0 - rootHeight)
                .attr('width', d => d.x1 - d.x0)
                .attr('height', d => d.y1 - d.y0)
                .attr('fill', d => color(d.depth))
                .attr('fill-opacity', 0.6)
                .attr('stroke', 'white')
                .attr('cursor', 'pointer')
                .on('click', clicked);

            // Apply hover effect using D3Utils
            D3Utils.applyHover(rects, {
                baseOpacity: 0.6,
                hoverOpacity: 0.9
            });

            // Apply tooltip using D3Utils
            D3Utils.applyTooltip(rects, tooltip, {
                content: (d) => {
                    // Build hierarchy path
                    let path = [];
                    let node = d;
                    while (node.parent) {
                        path.unshift(node.data.name);
                        node = node.parent;
                    }

                    return D3Utils.buildTooltipHTML(d, {
                        title: d.data.name,
                        fields: [
                            { field: 'value', label: 'Value', format: 'number' },
                            { field: (n) => `Level ${n.depth}`, label: 'Depth' }
                        ],
                        footer: (n) => {
                            let footer = '';
                            if (path.length > 1) {
                                footer += `<strong>Path:</strong><br/>${path.join(' → ')}`;
                            }
                            if (n.children) {
                                footer += `${footer ? '<br/>' : ''}${n.children.length} subcategories`;
                            }
                            return footer;
                        }
                    });
                }
            });

            // Add labels - offset y by rootHeight
            const labels = cell.append('text')
                .attr('x', d => d.x0 + 4)
                .attr('y', d => d.y0 - rootHeight + 13)
                .attr('fill', 'white')
                .attr('font-size', '11px')
                .attr('font-weight', 'bold')
                .attr('pointer-events', 'none')
                .style('user-select', 'none');

            // Add name on first line
            labels.append('tspan')
                .attr('x', d => d.x0 + 4)
                .text(d => {
                    const rectWidth = d.x1 - d.x0;
                    return rectWidth > 50 ? d.data.name : '';
                });

            // Add value on second line
            labels.append('tspan')
                .attr('x', d => d.x0 + 4)
                .attr('dy', '1.2em')
                .attr('font-size', '10px')
                .attr('font-weight', 'normal')
                .text(d => {
                    const rectWidth = d.x1 - d.x0;
                    const rectHeight = d.y1 - d.y0;
                    return (rectWidth > 60 && rectHeight > 25) ? d.value.toLocaleString() : '';
                });

            // Zoom function
            function clicked(event, p) {
                // Toggle between clicked node and its parent (or root)
                const newFocus = focus === p ? (p.parent || root) : p;
                focus = newFocus;

                // Calculate the y offset based on focus
                const yOffset = focus === root ? rootHeight : focus.y0;

                visibleNodes.forEach(d => {
                    d.target = {
                        x0: (d.x0 - focus.x0) / (focus.x1 - focus.x0) * width,
                        x1: (d.x1 - focus.x0) / (focus.x1 - focus.x0) * width,
                        y0: d.y0 - yOffset,
                        y1: d.y1 - yOffset
                    };
                });

                const t = cell.transition().duration(750);

                // Transition rectangles
                t.select('rect')
                    .attr('x', d => d.target.x0)
                    .attr('y', d => d.target.y0)
                    .attr('width', d => d.target.x1 - d.target.x0)
                    .attr('height', d => d.target.y1 - d.target.y0);

                // Transition text
                t.selectAll('text')
                    .attr('x', d => d.target.x0 + 4)
                    .attr('y', d => d.target.y0 + 13);

                t.selectAll('text tspan:first-child')
                    .attr('x', d => d.target.x0 + 4)
                    .text(d => {
                        const rectWidth = d.target.x1 - d.target.x0;
                        return rectWidth > 50 ? d.data.name : '';
                    });

                t.selectAll('text tspan:last-child')
                    .attr('x', d => d.target.x0 + 4)
                    .text(d => {
                        const rectWidth = d.target.x1 - d.target.x0;
                        const rectHeight = d.target.y1 - d.target.y0;
                        return (rectWidth > 60 && rectHeight > 25) ? d.value.toLocaleString() : '';
                    });
            }

            // Add instruction text
            svg.append('text')
                .attr('x', width / 2)
                .attr('y', visibleHeight - 10)
                .attr('text-anchor', 'middle')
                .attr('font-size', '12px')
                .attr('fill', '#666')
                .text('Click any segment to zoom in/out');
        }
    },

    /**
     * Heatmap Template (Matrix)
     *
     * Data format: [{x: value, y: value, value: number}, ...]
     * Config: {x_field, y_field, value_field, color_scheme, x_label, y_label}
     *
     * Uses D3Utils for tooltips and hover effects.
     */
    heatmap: {
        render(container, data, config) {
            container.innerHTML = '';

            // Data is already transformed to use 'x', 'y', 'value' keys
            const xField = 'x';
            const yField = 'y';
            const valueField = 'value';

            // Setup dimensions using D3Utils
            const dims = D3Utils.setupDimensions({});

            // Create SVG using D3Utils
            const { svg, g } = D3Utils.createSVG(
                container,
                dims.outerWidth,
                dims.outerHeight,
                dims.margin
            );

            // Create tooltip using D3Utils
            const tooltip = D3Utils.createTooltip(container);

            // Get unique x and y values
            const xValues = [...new Set(data.map(d => d[xField]))];
            const yValues = [...new Set(data.map(d => d[yField]))];

            // X scale
            const x = d3.scaleBand()
                .domain(xValues)
                .range([0, dims.width])
                .padding(0.01);

            // Y scale
            const y = d3.scaleBand()
                .domain(yValues)
                .range([0, dims.height])
                .padding(0.01);

            // Color scale - use 0 to max for better contrast
            const maxValue = d3.max(data, d => d[valueField]);

            // Use a simple linear color scale instead of sequential
            const colorScale = d3.scaleLinear()
                .domain([0, maxValue * 0.5, maxValue])
                .range(['#ffffcc', '#fd8d3c', '#d7301f'])  // Yellow -> Orange -> Red
                .clamp(true);

            // Draw cells
            const cells = g.selectAll('.heatmap-cell')
                .data(data)
                .enter().append('g')
                .attr('class', 'heatmap-cell');

            const rects = cells.append('rect')
                .attr('x', d => x(d[xField]))
                .attr('y', d => y(d[yField]))
                .attr('width', x.bandwidth())
                .attr('height', y.bandwidth())
                .attr('fill', d => colorScale(d[valueField]))
                .attr('stroke', '#fff')
                .attr('stroke-width', 1)
                .attr('cursor', 'pointer');

            // Apply hover effect using D3Utils
            rects
                .on('mouseover.hover', function() {
                    d3.select(this).attr('stroke', '#333').attr('stroke-width', 2);
                })
                .on('mouseout.hover', function() {
                    d3.select(this).attr('stroke', '#fff').attr('stroke-width', 1);
                });

            // Apply tooltip using D3Utils
            D3Utils.applyTooltip(rects, tooltip, {
                content: (d) => D3Utils.buildTooltipHTML(d, {
                    title: `${d[xField]} / ${d[yField]}`,
                    fields: [
                        { field: xField, label: config.x_label || 'X' },
                        { field: yField, label: config.y_label || 'Y' },
                        { field: valueField, label: 'Value', format: 'number' }
                    ]
                })
            });

            // Add text labels to cells (if cells are large enough)
            if (x.bandwidth() > 30 && y.bandwidth() > 20) {
                cells.append('text')
                    .attr('x', d => x(d[xField]) + x.bandwidth() / 2)
                    .attr('y', d => y(d[yField]) + y.bandwidth() / 2)
                    .attr('text-anchor', 'middle')
                    .attr('dominant-baseline', 'middle')
                    .attr('font-size', '10px')
                    .attr('fill', d => d[valueField] > maxValue * 0.6 ? 'white' : 'black')
                    .text(d => D3Utils.formatValue(d[valueField], 'number'));
            }

            // X axis with rotated labels
            g.append('g')
                .attr('transform', `translate(0,${dims.height})`)
                .call(d3.axisBottom(x))
                .selectAll('text')
                .attr('transform', 'rotate(-45)')
                .style('text-anchor', 'end');

            // Y axis
            g.append('g')
                .call(d3.axisLeft(y));

            // Add axis labels using D3Utils
            D3Utils.addAxisLabels(g, {
                width: dims.width,
                height: dims.height,
                xLabel: config.x_label,
                yLabel: config.y_label
            });
        }
    }
};

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = D3Templates;
}
