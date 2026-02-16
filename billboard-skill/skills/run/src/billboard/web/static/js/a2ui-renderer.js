/**
 * A2UI Renderer - Main router for visualization rendering
 *
 * This is the central component that receives A2UI JSON and routes it to the
 * appropriate renderer based on chart type:
 * - Vega-Lite: Standard charts with built-in tooltips, zoom, pan
 * - D3.js: Specialized/custom charts
 * - Perspective.js: Interactive tables (DISABLED - kept for future use)
 *
 * Supported chart types (v1.0):
 * - Standard charts (Vega-Lite): bar, line, scatter, area, histogram, pie
 * - Specialized charts (D3.js): icicle, heatmap
 *
 * Phase 5: D3.js rendering implemented
 * Phase 6: Perspective.js rendering implemented
 * Phase 7: Vega-Lite integration for standard charts
 */

class A2UIRenderer {
    constructor(containerElement) {
        this.container = containerElement;

        // Supported chart types (active)
        this.supportedTypes = [
            'bar', 'line', 'scatter', 'area', 'histogram', 'pie',  // Vega-Lite
            'icicle',                                                // D3.js hierarchical
            'heatmap'                                                // D3.js matrix
        ];

        // Disabled chart types (kept for future use)
        this.disabledTypes = new Set(['pivot', 'datagrid']);

        // Chart type to renderer mapping
        this.perspectiveTypes = new Set(['pivot', 'datagrid']);

        // Vega-Lite types (standard charts with built-in interactions)
        this.vegaTypes = new Set([
            'bar', 'line', 'scatter', 'area', 'histogram', 'pie'
        ]);

        // D3 types (specialized charts that need custom rendering)
        this.d3Types = new Set([
            'icicle', 'heatmap'
        ]);

        // Current visualization state
        this.currentVisualization = null;
    }

    /**
     * Main render method - routes A2UI JSON to appropriate renderer
     * @param {Object} a2uiJson - The A2UI JSON to render
     * @param {HTMLElement} targetContainer - Optional container to render into (defaults to this.container)
     */
    async render(a2uiJson, targetContainer = null) {
        const container = targetContainer || this.container;

        if (!container) {
            throw new Error('No container available for rendering');
        }

        try {
            // Validate A2UI structure
            this.validateA2UI(a2uiJson);

            const { chart_type, data, config } = a2uiJson;

            const dataInfo = Array.isArray(data)
                ? `${data.length} data points`
                : 'hierarchical data';
            console.log(`Rendering ${chart_type} chart with ${dataInfo}`);

            // Clear container
            container.innerHTML = '';

            // Route to appropriate renderer
            if (this.disabledTypes.has(chart_type)) {
                this.showMessage(
                    `Chart type "${chart_type}" is temporarily disabled. ` +
                    `Supported types: ${this.supportedTypes.join(', ')}`,
                    'info'
                );
                return;
            } else if (this.vegaTypes.has(chart_type)) {
                await this.renderVega(chart_type, data, config || {}, container);
            } else if (this.d3Types.has(chart_type)) {
                this.renderD3(chart_type, data, config || {}, container);
            } else {
                throw new Error(
                    `Chart type "${chart_type}" is not currently supported. ` +
                    `Supported types: ${this.supportedTypes.join(', ')}`
                );
            }

            // Store current visualization
            this.currentVisualization = {
                a2ui: a2uiJson,
                results: data,
                renderedAt: new Date()
            };

            console.log(`✓ ${chart_type} chart rendered successfully`);

        } catch (error) {
            console.error('A2UI rendering error:', error);
            this.renderError(error, container);
            throw error;
        }
    }

    /**
     * Render Vega-Lite visualization (standard charts with built-in interactions)
     */
    async renderVega(chartType, data, config, container) {
        const targetContainer = container || this.container;

        // Check if VegaAdapter is available
        if (typeof VegaAdapter === 'undefined') {
            console.warn('VegaAdapter not loaded, falling back to D3');
            this.renderD3(chartType, data, config, container);
            return;
        }

        // Check if vegaEmbed is available
        if (typeof vegaEmbed === 'undefined') {
            console.warn('Vega-Embed not loaded, falling back to D3');
            this.renderD3(chartType, data, config, container);
            return;
        }

        try {
            // Convert A2UI to Vega-Lite spec
            const spec = VegaAdapter.toVegaLiteSpec(chartType, data, config);

            // Create visualization container
            const vizDiv = document.createElement('div');
            vizDiv.className = 'vega-visualization';
            vizDiv.id = `vega-viz-${Date.now()}`;
            targetContainer.appendChild(vizDiv);

            // Render using Vega-Embed
            await VegaAdapter.render(vizDiv, spec);

            console.log(`✓ Vega-Lite ${chartType} chart rendered`);
        } catch (error) {
            console.error('Vega rendering error:', error);
            console.log('Falling back to D3 rendering');
            // Fall back to D3 if Vega fails
            this.renderD3(chartType, data, config, container);
        }
    }

    /**
     * Render D3.js visualization (Phase 5)
     */
    renderD3(chartType, data, config, container) {
        const targetContainer = container || this.container;
        // Check if D3 is loaded
        if (typeof d3 === 'undefined') {
            this.showMessage('D3.js library is not loaded', 'error');
            return;
        }

        // Check if D3Templates is available
        if (typeof D3Templates === 'undefined') {
            this.showMessage('D3 templates are not loaded', 'error');
            return;
        }

        // Get template for chart type
        const template = D3Templates[chartType];

        if (!template) {
            this.showMessage(
                `D3 template for '${chartType}' is not available`,
                'error'
            );
            return;
        }

        // Create visualization container
        const vizDiv = document.createElement('div');
        vizDiv.className = 'd3-visualization';
        vizDiv.id = `d3-viz-${Date.now()}`;
        targetContainer.appendChild(vizDiv);

        // Render using D3 template
        try {
            template.render(vizDiv, data, config);
            console.log(`✓ D3 ${chartType} chart rendered`);
        } catch (error) {
            console.error(`D3 rendering error:`, error);
            this.showMessage(`Failed to render ${chartType}: ${error.message}`, 'error');
        }
    }

    /**
     * Render Perspective.js visualization (Phase 6)
     */
    async renderPerspective(chartType, data, config, container) {
        const targetContainer = container || this.container;

        if (!window.perspectiveRenderer) {
            throw new Error('Perspective renderer not available. Check if perspective-renderer.js is loaded.');
        }

        try {
            if (chartType === 'pivot') {
                await window.perspectiveRenderer.renderPivot(
                    targetContainer,
                    data,
                    config
                );
            } else if (chartType === 'datagrid') {
                await window.perspectiveRenderer.renderDataGrid(
                    targetContainer,
                    data,
                    config
                );
            }
            console.log(`✓ Perspective ${chartType} rendered`);
        } catch (error) {
            throw new Error(`Perspective rendering failed: ${error.message}`);
        }
    }

    /**
     * Validate A2UI JSON structure
     */
    validateA2UI(a2uiJson) {
        if (!a2uiJson) {
            throw new Error('A2UI JSON is null or undefined');
        }

        // Check required fields
        const requiredFields = ['version', 'chart_type', 'data', 'config'];
        for (const field of requiredFields) {
            if (!(field in a2uiJson)) {
                throw new Error(`Missing required field: ${field}`);
            }
        }

        // Validate version
        if (a2uiJson.version !== '1.0') {
            console.warn(`A2UI version ${a2uiJson.version} may not be fully supported`);
        }

        // Validate chart type
        if (!this.supportedTypes.includes(a2uiJson.chart_type)) {
            throw new Error(
                `Unsupported chart type: "${a2uiJson.chart_type}". ` +
                `Supported types: ${this.supportedTypes.join(', ')}`
            );
        }

        // Validate data - must be array for most charts, object for hierarchical charts
        const hierarchicalTypes = ['icicle'];
        if (hierarchicalTypes.includes(a2uiJson.chart_type)) {
            if (typeof a2uiJson.data !== 'object' || a2uiJson.data === null) {
                throw new Error('Data must be an object for hierarchical charts');
            }
        } else {
            if (!Array.isArray(a2uiJson.data)) {
                throw new Error('Data must be an array');
            }
        }

        // Validate config is object
        if (typeof a2uiJson.config !== 'object') {
            throw new Error('Config must be an object');
        }

        return true;
    }

    /**
     * Render error message in container
     */
    renderError(error, container) {
        const targetContainer = container || this.container;
        if (targetContainer) {
            targetContainer.innerHTML = `
                <div class="error-container">
                    <h3>Visualization Error</h3>
                    <p class="error-message">${error.message}</p>
                    <details>
                        <summary>Error Details</summary>
                        <pre>${error.stack || 'No stack trace available'}</pre>
                    </details>
                </div>
            `;
        }
    }

    /**
     * Show message in container
     */
    showMessage(message, type = 'info') {
        const className = type === 'error' ? 'error-container' : 'info';
        this.container.innerHTML = `
            <div class="${className}">
                <p>${message}</p>
            </div>
        `;
    }

    /**
     * Clear the container
     */
    clear() {
        this.container.innerHTML = '';
    }

    /**
     * Get list of supported chart types
     */
    getSupportedTypes() {
        return [...this.supportedTypes];
    }
}

// Initialize global A2UI renderer when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    // Initialize renderer - container is optional since we can pass it to render()
    const vizFeed = document.getElementById('viz-feed');
    window.a2uiRenderer = new A2UIRenderer(vizFeed);
    console.log('A2UI Renderer initialized');
    console.log('  Supported chart types:', window.a2uiRenderer.getSupportedTypes());
});
