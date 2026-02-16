/**
 * DuckDB Visualization Skill - Socket.IO Client
 * Visualization feed with infinite scroll pagination
 */

// Global socket instance
let socket = null;

// UI Elements (will be initialized after DOM loads)
let statusIndicator, statusText, tablesList;
let refreshTablesBtn, vizFeed, sidebar, sidebarToggle;

// Pagination state
const INITIAL_LOAD = 5;   // Load 5 visualizations on page load
const SCROLL_LOAD = 3;    // Load 3 more when scrolling
let currentOffset = 0;
let isLoading = false;
let hasMore = true;

/**
 * Initialize Socket.IO connection and event handlers
 */
function initializeSocketIO() {
    console.log('Initializing Socket.IO connection...');

    // Verify Socket.IO library is loaded
    if (typeof io === 'undefined') {
        console.error('Socket.IO library not loaded! Retrying in 500ms...');
        setTimeout(initializeSocketIO, 500);
        return;
    }

    if (typeof io !== 'function') {
        console.error('Socket.IO "io" is not a function!');
        updateConnectionStatus(false);
        return;
    }

    try {
        socket = io({
            transports: ['websocket', 'polling'],
            reconnectionDelay: 1000,
            reconnectionDelayMax: 5000,
            reconnectionAttempts: 5
        });

        if (!socket) {
            console.error('io() returned null/undefined!');
            updateConnectionStatus(false);
            return;
        }

        // Connection events
        socket.on('connect', () => {
            console.log('Connected to WebSocket');
            updateConnectionStatus(true);
            fetchTables();
        });

        socket.on('disconnect', () => {
            console.log('Disconnected from WebSocket');
            updateConnectionStatus(false);
        });

        socket.on('connect_error', (error) => {
            console.error('Connection error:', error);
            updateConnectionStatus(false);
        });

        socket.on('connection_response', (data) => {
            console.log('Connection response:', data);
        });

        // Handle new visualization pushed from server (prepend to feed)
        socket.on('render_visualization', (a2uiJson) => {
            console.log('Received new visualization:', a2uiJson);
            const viz = {
                id: a2uiJson.visualization_id,
                a2ui: a2uiJson,
                created_at: a2uiJson.created_at || new Date().toISOString(),
                sql_query: a2uiJson.query,
                description: a2uiJson.description
            };
            renderVisualizationToFeed([viz], true);
        });

        // Handle visualization deletion
        socket.on('visualization_deleted', (data) => {
            console.log('Visualization deleted:', data.id);
            const element = document.getElementById(`viz-${data.id}`);
            if (element) {
                element.remove();
            }
        });

        console.log('Socket.IO initialized successfully');
    } catch (error) {
        console.error('Failed to initialize Socket.IO:', error);
        updateConnectionStatus(false);
    }
}

/**
 * Update connection status indicator
 */
function updateConnectionStatus(connected) {
    if (connected) {
        statusIndicator.className = 'status-connected';
        statusIndicator.textContent = '●';
        statusText.textContent = 'Connected';
    } else {
        statusIndicator.className = 'status-disconnected';
        statusIndicator.textContent = '✕';
        statusText.textContent = 'Disconnected';
    }
}

/**
 * Fetch list of available tables with columns
 */
async function fetchTables() {
    // Add spinning animation to refresh button
    if (refreshTablesBtn) {
        refreshTablesBtn.classList.add('refreshing');
    }

    try {
        const response = await fetch('/tables');
        const data = await response.json();

        if (data.tables && data.tables.length > 0) {
            tablesList.innerHTML = `
                <ul class="tables-list">
                    ${data.tables.map(table => {
                        const description = generateTableDescription(table);
                        return `
                        <li class="table-item">
                            <div class="table-header" onclick="toggleTableColumns(this)">
                                <span class="expand-icon">▶</span>
                                <span class="table-icon">📊</span>
                                <code class="table-name" data-tooltip="${escapeHtml(description)}">${escapeHtml(table.name)}</code>
                            </div>
                            <ul class="columns-list">
                                ${table.columns.map(col => `
                                    <li class="column-item">
                                        <span class="column-name">${escapeHtml(col.name)}</span>
                                        <span class="column-type">${escapeHtml(col.type)}</span>
                                    </li>
                                `).join('')}
                            </ul>
                        </li>
                    `}).join('')}
                </ul>
            `;
        } else {
            tablesList.innerHTML = `
                <p class="info">No tables found in database</p>
                <p class="hint">Load data using the skill to create tables</p>
            `;
        }
    } catch (error) {
        console.error('Error fetching tables:', error);
        tablesList.innerHTML = `<p class="error">Failed to fetch tables</p>`;
    } finally {
        // Remove spinning animation
        if (refreshTablesBtn) {
            refreshTablesBtn.classList.remove('refreshing');
        }
    }
}

/**
 * Toggle table columns visibility
 */
function toggleTableColumns(headerElement) {
    const tableItem = headerElement.closest('.table-item');
    const expandIcon = headerElement.querySelector('.expand-icon');

    tableItem.classList.toggle('expanded');

    if (tableItem.classList.contains('expanded')) {
        expandIcon.textContent = '▼';
    } else {
        expandIcon.textContent = '▶';
    }
}

/**
 * Initialize the feed with first page of visualizations
 */
async function initializeFeed() {
    try {
        isLoading = true;
        const response = await fetch(`/visualizations?offset=0&limit=${INITIAL_LOAD}`);
        const data = await response.json();

        if (data.success) {
            vizFeed.innerHTML = '';

            if (data.visualizations.length === 0) {
                vizFeed.innerHTML = '<p class="placeholder">No visualizations yet. Send a visualization from Claude to get started!</p>';
            } else {
                renderVisualizationToFeed(data.visualizations, false);
            }

            currentOffset = INITIAL_LOAD;
            hasMore = data.pagination.has_more;

            console.log(`Loaded ${data.visualizations.length} visualizations`);
        }
    } catch (error) {
        console.error('Error loading feed:', error);
        vizFeed.innerHTML = '<p class="error">Failed to load visualizations</p>';
    } finally {
        isLoading = false;
    }
}

/**
 * Render visualizations to the feed
 * @param {Array} visualizations - Array of visualization objects
 * @param {boolean} prepend - If true, add to top; if false, append before sentinel
 */
function renderVisualizationToFeed(visualizations, prepend = false) {
    const sentinel = document.getElementById('scroll-sentinel');

    visualizations.forEach(viz => {
        const vizElement = createVisualizationElement(viz);

        // Remove placeholder if it exists
        const placeholder = vizFeed.querySelector('.placeholder');
        if (placeholder) {
            placeholder.remove();
        }

        if (prepend) {
            // New visualizations go to the top
            vizFeed.insertBefore(vizElement, vizFeed.firstChild);
        } else {
            // Scrolled content goes before the sentinel
            vizFeed.insertBefore(vizElement, sentinel);
        }
    });
}

/**
 * Format SQL with newlines before major clauses and apply syntax highlighting
 */
function formatAndHighlightSQL(sql) {
    if (!sql) return '';

    // Add newlines before major SQL clauses for better readability
    let formatted = sql
        .replace(/\s+FROM\s+/gi, '\nFROM ')
        .replace(/\s+WHERE\s+/gi, '\nWHERE ')
        .replace(/\s+GROUP BY\s+/gi, '\nGROUP BY ')
        .replace(/\s+HAVING\s+/gi, '\nHAVING ')
        .replace(/\s+ORDER BY\s+/gi, '\nORDER BY ')
        .replace(/\s+LIMIT\s+/gi, '\nLIMIT ')
        .replace(/\s+OFFSET\s+/gi, '\nOFFSET ')
        .trim();

    // Apply syntax highlighting if highlight.js is available
    if (window.hljs) {
        try {
            const highlighted = hljs.highlight(formatted, { language: 'sql' }).value;
            return `<code class="hljs sql">${highlighted}</code>`;
        } catch (error) {
            console.error('Error highlighting SQL:', error);
            return `<code>${escapeHtml(formatted)}</code>`;
        }
    }

    return `<code>${escapeHtml(formatted)}</code>`;
}

/**
 * Create a DOM element for a single visualization
 */
function createVisualizationElement(viz) {
    const container = document.createElement('div');
    container.className = 'viz-item';
    container.id = `viz-${viz.id}`;

    // Extract title and description from config (preferred) or top-level
    const config = viz.a2ui?.config || {};
    const title = config.title || '';
    const description = config.description || viz.description || '';

    // Format timestamps
    const relativeTime = formatTimestamp(viz.created_at);
    const exactTime = formatExactTimestamp(viz.created_at);

    // Header with metadata - timestamp moved to right of title
    const header = document.createElement('div');
    header.className = 'viz-header';
    header.innerHTML = `
        <div class="viz-metadata">
            <div class="viz-title-row">
                ${title ? `<div class="viz-title">${escapeHtml(title)}</div>` : ''}
                <span class="viz-timestamp" data-tooltip="${exactTime}">${relativeTime}</span>
            </div>
            ${description ? `<div class="viz-description">${escapeHtml(description)}</div>` : ''}
            ${viz.sql_query ? `<div class="viz-query">${formatAndHighlightSQL(viz.sql_query)}</div>` : ''}
        </div>
        <div class="viz-actions">
            <button class="delete-btn" onclick="deleteVisualization(${viz.id})">Delete</button>
        </div>
    `;

    // Content container for the actual visualization
    const content = document.createElement('div');
    content.className = 'viz-content';

    container.appendChild(header);
    container.appendChild(content);

    // Render the visualization
    if (window.a2uiRenderer && viz.a2ui) {
        try {
            window.a2uiRenderer.render(viz.a2ui, content);
        } catch (error) {
            console.error('Error rendering visualization:', error);
            content.innerHTML = `<div class="error">Failed to render: ${error.message}</div>`;
        }
    } else {
        content.innerHTML = '<div class="error">Renderer not available</div>';
    }

    return container;
}

/**
 * Load more visualizations when scrolling
 */
async function loadMore() {
    if (isLoading || !hasMore) return;

    const loadingIndicator = document.getElementById('loading-indicator');
    const feedEnd = document.getElementById('feed-end');
    const sentinel = document.getElementById('scroll-sentinel');

    try {
        isLoading = true;
        if (loadingIndicator) loadingIndicator.classList.remove('hidden');

        const response = await fetch(`/visualizations?offset=${currentOffset}&limit=${SCROLL_LOAD}`);
        const data = await response.json();

        if (data.success) {
            renderVisualizationToFeed(data.visualizations, false);
            currentOffset += SCROLL_LOAD;
            hasMore = data.pagination.has_more;

            if (!hasMore) {
                if (feedEnd) feedEnd.classList.remove('hidden');
                if (sentinel) sentinel.style.display = 'none';
            }

            console.log(`Loaded ${data.visualizations.length} more visualizations`);
        }
    } catch (error) {
        console.error('Error loading more:', error);
    } finally {
        isLoading = false;
        if (loadingIndicator) loadingIndicator.classList.add('hidden');
    }
}

/**
 * Delete a visualization
 */
async function deleteVisualization(vizId) {
    if (!confirm('Are you sure you want to delete this visualization?')) return;

    try {
        const response = await fetch(`/visualizations/${vizId}`, { method: 'DELETE' });
        const data = await response.json();

        if (data.success) {
            const element = document.getElementById(`viz-${vizId}`);
            if (element) {
                element.remove();
            }
            console.log(`Deleted visualization ${vizId}`);
        } else {
            alert('Failed to delete: ' + data.error);
        }
    } catch (error) {
        console.error('Error deleting visualization:', error);
        alert('Failed to delete visualization');
    }
}

/**
 * Format timestamp for display (relative time)
 */
function formatTimestamp(timestamp) {
    const date = new Date(timestamp);
    const now = new Date();
    const diffMs = now - date;
    const diffMins = Math.floor(diffMs / 60000);

    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins} minute${diffMins > 1 ? 's' : ''} ago`;

    const diffHours = Math.floor(diffMins / 60);
    if (diffHours < 24) return `${diffHours} hour${diffHours > 1 ? 's' : ''} ago`;

    const diffDays = Math.floor(diffHours / 24);
    if (diffDays < 7) return `${diffDays} day${diffDays > 1 ? 's' : ''} ago`;

    return date.toLocaleDateString();
}

/**
 * Format timestamp for tooltip (exact local time)
 */
function formatExactTimestamp(timestamp) {
    const date = new Date(timestamp);
    return date.toLocaleString(undefined, {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: 'numeric',
        minute: '2-digit',
        second: '2-digit'
    });
}

/**
 * Generate natural language description for a table based on its columns
 */
function generateTableDescription(table) {
    const columnCount = table.columns.length;
    const columnNames = table.columns.map(c => c.name).join(', ');

    // Create a brief description based on columns
    if (columnCount === 0) {
        return `Empty table with no columns`;
    } else if (columnCount <= 3) {
        return `Table with ${columnCount} column${columnCount > 1 ? 's' : ''}: ${columnNames}`;
    } else {
        const firstThree = table.columns.slice(0, 3).map(c => c.name).join(', ');
        return `Table with ${columnCount} columns: ${firstThree}, and ${columnCount - 3} more`;
    }
}

/**
 * Escape HTML to prevent XSS
 */
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

/**
 * Setup infinite scroll using scroll event listener
 * (More reliable than IntersectionObserver for scroll containers)
 */
function setupInfiniteScroll() {
    if (!vizFeed) {
        console.error('vizFeed not found for infinite scroll');
        return;
    }

    // Use scroll event listener - fires when user scrolls
    vizFeed.addEventListener('scroll', () => {
        // Check if we're near the bottom (within 200px)
        const scrollTop = vizFeed.scrollTop;
        const scrollHeight = vizFeed.scrollHeight;
        const clientHeight = vizFeed.clientHeight;
        const distanceFromBottom = scrollHeight - scrollTop - clientHeight;

        // Debug: log scroll position occasionally
        if (distanceFromBottom < 300) {
            console.log(`Scroll: ${distanceFromBottom}px from bottom, isLoading: ${isLoading}, hasMore: ${hasMore}`);
        }

        // Trigger load when within 200px of bottom
        if (distanceFromBottom < 200 && !isLoading && hasMore) {
            console.log('Near bottom, loading more...');
            loadMore();
        }
    });

    console.log('Infinite scroll set up with scroll listener');
}

/**
 * Toggle sidebar collapse/expand
 */
function toggleSidebar() {
    sidebar.classList.toggle('collapsed');
    const isCollapsed = sidebar.classList.contains('collapsed');
    sidebarToggle.textContent = isCollapsed ? '☰' : '✕';
    localStorage.setItem('sidebarCollapsed', isCollapsed);
    console.log(`Sidebar ${isCollapsed ? 'collapsed' : 'expanded'}`);
}

/**
 * Initialize DOM elements and event listeners
 */
function initializeDOMElements() {
    console.log('Initializing DOM elements...');

    // Get UI element references
    statusIndicator = document.getElementById('status-indicator');
    statusText = document.getElementById('status-text');
    tablesList = document.getElementById('tables-list');
    refreshTablesBtn = document.getElementById('refresh-tables-btn');
    vizFeed = document.getElementById('viz-feed');
    sidebar = document.getElementById('sidebar');
    sidebarToggle = document.getElementById('sidebar-toggle');

    // Verify all elements exist
    if (!statusIndicator || !statusText || !tablesList ||
        !refreshTablesBtn || !vizFeed || !sidebar || !sidebarToggle) {
        console.error('Some DOM elements not found!');
        return false;
    }

    // Event Listeners
    refreshTablesBtn.addEventListener('click', fetchTables);
    sidebarToggle.addEventListener('click', toggleSidebar);

    // Keyboard shortcut for sidebar toggle (Ctrl+B or Cmd+B)
    document.addEventListener('keydown', (e) => {
        if ((e.ctrlKey || e.metaKey) && e.key === 'b') {
            e.preventDefault();
            toggleSidebar();
        }
    });

    // Restore sidebar state from localStorage, default to collapsed on first load
    const sidebarCollapsed = localStorage.getItem('sidebarCollapsed');
    if (sidebarCollapsed === null || sidebarCollapsed === 'true') {
        sidebar.classList.add('collapsed');
        sidebarToggle.textContent = '☰';
    }

    // Initialize feed and infinite scroll
    initializeFeed();
    setupInfiniteScroll();

    console.log('DOM elements initialized');
    return true;
}

/**
 * Main initialization
 */
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        console.log('The Billboard - Initializing...');
        if (initializeDOMElements()) {
            initializeSocketIO();
        }
    });
} else {
    console.log('The Billboard - Initializing (DOM already loaded)...');
    if (initializeDOMElements()) {
        initializeSocketIO();
    }
}

// Make functions available globally for onclick handlers
window.deleteVisualization = deleteVisualization;
window.toggleTableColumns = toggleTableColumns;
