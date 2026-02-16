/**
 * D3 Utilities - Shared utilities for D3.js visualizations
 *
 * Provides reusable functions for common D3.js operations:
 * - Tooltip creation and management
 * - Hover effects
 * - Dimension setup
 * - SVG creation
 * - Axis labels
 * - Zoom interactions
 *
 * Used by custom D3 templates (icicle, heatmap) to reduce code duplication.
 */

const D3Utils = {
    /**
     * Default dimensions for charts with improved margins for label spacing
     */
    defaultDimensions: {
        width: 800,
        height: 500,
        margin: { top: 30, right: 30, bottom: 80, left: 80 }
    },

    /**
     * Setup dimensions from config with defaults
     * @param {Object} config - Chart configuration
     * @returns {Object} Dimensions object with width, height, margin, inner dimensions
     */
    setupDimensions(config) {
        const margin = config.margin || this.defaultDimensions.margin;
        const width = (config.width || this.defaultDimensions.width) - margin.left - margin.right;
        const height = (config.height || this.defaultDimensions.height) - margin.top - margin.bottom;

        return {
            margin,
            width,
            height,
            outerWidth: width + margin.left + margin.right,
            outerHeight: height + margin.top + margin.bottom
        };
    },

    /**
     * Create SVG element with proper dimensions and group
     * @param {HTMLElement} container - DOM container
     * @param {number} width - Outer width
     * @param {number} height - Outer height
     * @param {Object} margin - Margin object {top, right, bottom, left}
     * @returns {Object} Object containing svg and g (group) selections
     */
    createSVG(container, width, height, margin = { top: 0, right: 0, bottom: 0, left: 0 }) {
        const svg = d3.select(container)
            .append('svg')
            .attr('width', width)
            .attr('height', height);

        const g = svg.append('g')
            .attr('transform', `translate(${margin.left},${margin.top})`);

        return { svg, g };
    },

    /**
     * Create tooltip div for a container
     * @param {HTMLElement} container - DOM container
     * @param {Object} options - Tooltip options
     * @returns {Object} D3 selection of tooltip div
     */
    createTooltip(container, options = {}) {
        const defaults = {
            backgroundColor: 'rgba(0, 0, 0, 0.9)',
            color: 'white',
            padding: '12px',
            borderRadius: '6px',
            fontSize: '13px',
            maxWidth: '300px',
            lineHeight: '1.5',
            boxShadow: '0 4px 6px rgba(0, 0, 0, 0.3)',
            zIndex: '1000'
        };

        const styles = { ...defaults, ...options };

        return d3.select(container)
            .append('div')
            .attr('class', 'd3-tooltip')
            .style('position', 'absolute')
            .style('visibility', 'hidden')
            .style('background-color', styles.backgroundColor)
            .style('color', styles.color)
            .style('padding', styles.padding)
            .style('border-radius', styles.borderRadius)
            .style('font-size', styles.fontSize)
            .style('pointer-events', 'none')
            .style('box-shadow', styles.boxShadow)
            .style('z-index', styles.zIndex)
            .style('max-width', styles.maxWidth)
            .style('line-height', styles.lineHeight);
    },

    /**
     * Apply tooltip behavior to a D3 selection
     * @param {Object} selection - D3 selection
     * @param {Object} tooltip - D3 selection of tooltip div
     * @param {Object} config - Tooltip configuration
     * @param {Function} config.content - Function to generate tooltip HTML (receives d, i)
     * @param {number} config.offsetX - X offset from cursor (default: 15)
     * @param {number} config.offsetY - Y offset from cursor (default: -10)
     */
    applyTooltip(selection, tooltip, config) {
        const { content, offsetX = 15, offsetY = -10 } = config;

        selection
            .on('mouseover.tooltip', function(event, d) {
                const html = typeof content === 'function' ? content(d, this) : content;
                tooltip
                    .html(html)
                    .style('visibility', 'visible');
            })
            .on('mousemove.tooltip', function(event) {
                tooltip
                    .style('top', (event.pageY + offsetY) + 'px')
                    .style('left', (event.pageX + offsetX) + 'px');
            })
            .on('mouseout.tooltip', function() {
                tooltip.style('visibility', 'hidden');
            });
    },

    /**
     * Apply hover effect to a D3 selection
     * @param {Object} selection - D3 selection
     * @param {Object} config - Hover configuration
     * @param {string|Function} config.baseOpacity - Base opacity (default: 0.6)
     * @param {string|Function} config.hoverOpacity - Hover opacity (default: 0.9)
     * @param {Function} config.onHover - Optional callback on hover (receives d, element)
     * @param {Function} config.onLeave - Optional callback on leave (receives d, element)
     */
    applyHover(selection, config = {}) {
        const {
            baseOpacity = 0.6,
            hoverOpacity = 0.9,
            onHover,
            onLeave
        } = config;

        selection
            .on('mouseover.hover', function(event, d) {
                d3.select(this).attr('fill-opacity', hoverOpacity);
                if (onHover) onHover(d, this);
            })
            .on('mouseout.hover', function(event, d) {
                d3.select(this).attr('fill-opacity', baseOpacity);
                if (onLeave) onLeave(d, this);
            });
    },

    /**
     * Add axis labels to SVG
     * @param {Object} svg - D3 selection of svg group
     * @param {Object} config - Label configuration
     * @param {number} config.width - Inner width
     * @param {number} config.height - Inner height
     * @param {string} config.xLabel - X-axis label text
     * @param {string} config.yLabel - Y-axis label text
     * @param {string} config.color - Label color (default: 'white')
     */
    addAxisLabels(svg, config) {
        const { width, height, xLabel, yLabel, color = 'white' } = config;

        if (xLabel) {
            svg.append('text')
                .attr('x', width / 2)
                .attr('y', height + 65)
                .attr('text-anchor', 'middle')
                .attr('fill', color)
                .text(xLabel);
        }

        if (yLabel) {
            svg.append('text')
                .attr('transform', 'rotate(-90)')
                .attr('x', -height / 2)
                .attr('y', -55)
                .attr('text-anchor', 'middle')
                .attr('fill', color)
                .text(yLabel);
        }
    },

    /**
     * Format value for display in tooltips
     * @param {*} value - Value to format
     * @param {string} type - Value type ('number', 'percent', 'currency', 'date', 'auto')
     * @returns {string} Formatted value
     */
    formatValue(value, type = 'auto') {
        if (value === null || value === undefined) return 'N/A';

        if (type === 'auto') {
            if (typeof value === 'number') {
                type = Number.isInteger(value) ? 'number' : 'decimal';
            } else {
                return String(value);
            }
        }

        switch (type) {
            case 'number':
                return value.toLocaleString();
            case 'decimal':
                return value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
            case 'percent':
                return (value * 100).toFixed(1) + '%';
            case 'currency':
                return '$' + value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
            case 'date':
                return new Date(value).toLocaleDateString();
            default:
                return String(value);
        }
    },

    /**
     * Build tooltip HTML from field configuration
     * @param {Object} d - Data object
     * @param {Object} config - Tooltip configuration
     * @param {Array} config.fields - Array of field configs [{field, label, format}]
     * @param {string} config.title - Optional title field or string
     * @param {Function} config.footer - Optional footer function (receives d)
     * @returns {string} Tooltip HTML
     */
    buildTooltipHTML(d, config) {
        const { fields = [], title, footer } = config;

        let html = '';

        // Title
        if (title) {
            const titleText = typeof title === 'function' ? title(d) :
                              typeof title === 'string' && d[title] ? d[title] : title;
            html += `<div style="font-weight: bold; margin-bottom: 8px; border-bottom: 1px solid #666; padding-bottom: 6px;">${titleText}</div>`;
        }

        // Fields
        for (const fieldConfig of fields) {
            const { field, label, format } = typeof fieldConfig === 'string'
                ? { field: fieldConfig, label: fieldConfig, format: 'auto' }
                : fieldConfig;

            const value = typeof field === 'function' ? field(d) : d[field];
            const formattedValue = this.formatValue(value, format);
            const displayLabel = label || field;

            html += `<div style="margin-bottom: 4px;"><strong>${displayLabel}:</strong> ${formattedValue}</div>`;
        }

        // Footer
        if (footer) {
            const footerText = typeof footer === 'function' ? footer(d) : footer;
            if (footerText) {
                html += `<div style="margin-top: 8px; padding-top: 6px; border-top: 1px solid #666; font-size: 11px; color: #ccc;">${footerText}</div>`;
            }
        }

        return html;
    },

    /**
     * Apply click-to-zoom behavior for hierarchical charts
     * @param {Object} selection - D3 selection of clickable elements
     * @param {Object} config - Zoom configuration
     * @param {Object} config.root - Root node of hierarchy
     * @param {Function} config.onZoom - Callback when zoom occurs (receives focusNode)
     * @param {Function} config.getTarget - Function to calculate target positions
     */
    applyZoomClick(selection, config) {
        const { root, onZoom, getTarget } = config;
        let focus = root;

        selection.on('click.zoom', function(event, p) {
            // Toggle focus
            focus = focus === p ? (p.parent || root) : p;

            // Calculate target positions for all nodes
            if (getTarget) {
                root.each(d => {
                    d.target = getTarget(d, focus);
                });
            }

            // Callback for custom zoom animation
            if (onZoom) {
                onZoom(focus, p);
            }
        });
    },

    /**
     * Color scale factory for different schemes
     * @param {string} scheme - Color scheme name or 'categorical'
     * @param {Array} domain - Domain values
     * @returns {Function} D3 color scale
     */
    createColorScale(scheme = 'categorical', domain = []) {
        if (scheme === 'categorical' || scheme === 'category10') {
            return d3.scaleOrdinal(d3.schemeCategory10).domain(domain);
        }

        // Sequential schemes
        const sequentialSchemes = {
            blues: d3.interpolateBlues,
            greens: d3.interpolateGreens,
            oranges: d3.interpolateOranges,
            purples: d3.interpolatePurples,
            reds: d3.interpolateReds,
            viridis: d3.interpolateViridis,
            plasma: d3.interpolatePlasma,
            warm: d3.interpolateWarm,
            cool: d3.interpolateCool
        };

        if (sequentialSchemes[scheme]) {
            return d3.scaleSequential(sequentialSchemes[scheme]).domain(domain);
        }

        // Default to categorical
        return d3.scaleOrdinal(d3.schemeCategory10).domain(domain);
    }
};

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = D3Utils;
}
