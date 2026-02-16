# Billboard

Claude Code skill with an associated CLI tool and webserver that lets you create charts from any dataset and display them in your terminal or browser. 

## What You Can Do

**Visualize any data source**
- Load CSV, JSON, or Parquet files (local or from URLs)
- Query with SQL and instantly see results as charts
- Choose from various chart types: bar, line, scatter, area, histogram, pie, heatmap, icicle

**Render anywhere**
- **Terminal mode**: Text-based charts in tmux panes or printed by Claude
- **Browser mode**: Interactive visualizations show up in a separate browser window

**Token efficiency** Claude Code can always write HTML or Python and show charts, but the CLI enables visualizations with significantly fewer tokens. 

## Quick Start

Add marketplace and install skill
```bash
/plugin marketplace add prnobile/billboard
/plugin install billboard@billboard-marketplace
```

Run init flow after installing plugin (restart claude code first)
```
/billboard:init
```

## How It Works

**Components include:**
- Local DuckDB database 
- `billboard` CLI tool (Python)
- Flask (Python) web server and app
- Claude Code plugin with two skills:
  - `/billboard:init` installs the components
  - `/billboard:run` uses the CLI to ingest data and create visualizations
- Node.js MCP Server *(experimental POC)*

**Browser Visualization:**
- Claude uses `billboard` CLI to send a structured payload (SQL query + chart type + config) to the server
- Server broadcasts visualization via WebSocket; browser renders using Vega-Lite or D3.js

**Terminal Visualization:**
- Claude uses `billboard` CLI to send a SQL query to the server
- Server executes the query and returns raw data to the CLI
- CLI renders the chart locally (typically using Plotext):
  - tmux workflow: `billboard` creates a new pane if needed, and then publishes the visualization
  - non-tmux workflow: `billboard` uses stdout to publish the visualization, and instructs Claude to reprint it directly for the user

**Claude Desktop MCP App Visualization:** *(experimental POC)*
- Claude Desktop sends requests to a lightweight Node.js MCP server that wraps the flask web server
- Results returned to dedicated UI bundles (e.g. `ui://billboard/chart`) served as MCP resources (also using Vega-Lite or D3.js)

**CLI Reference:**
| Command | Purpose |
|---------|---------|
| `init` | One-time initial setup |
| `create-table` | Ingest data files |
| `list-tables` | List ingested tables |
| `post` | Create charts from SQL queries |
| `drop-table` | Remove tables |

## Examples

**Browser**

![Browser examples](Examples/Browser/full_screenshot.png)

**Terminal (tmux)**

![Terminal examples](Examples/tmux/full_screenshot.png)

Additional examples available in [Examples](https://github.com/prnobile/billboard/tree/main/Examples).

## Future Opportunities 

This is a personal project. As I have time, I'd love to:
- Further build out the MCP App for Claude Desktop - experimental POC started but requires larger [refactor](https://github.com/prnobile/billboard/issues/1)
- Create more capabilities within the CLI itself (such as the full `billboard:init` flow, adding/removing tables, etc.)
- Add more visualization/chart types across browser and terminal render locations
