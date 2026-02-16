---
description: Build a local duckdb database and visualize your data in the terminal or in a web UI
version: 1.0.0
user-invocable: true
---

# Billboard: Data Visualization Skill

Use the `billboard` CLI to visualize data. DuckDB for local storage, Python server for browser visualizations, tmux panes or stdout for terminal.

## When to Use

- Data visualization from files (CSV, JSON, Parquet)
- SQL queries with visual results
- Charts, graphs, data exploration

**Examples**: "Visualize this CSV", "Create a bar chart of sales by region", "Show trends in this dataset"

---

## Quick Start

`billboard post <chart_type> "<query>" [--location terminal|browser] [--title "..."] [--config '{...}']`

---

## CLI Reference

### Subcommands

| Command | Purpose |
|---------|---------|
| `post` | Create charts from SQL queries |
| `list-tables` | List ingested tables |
| `create-table` | Ingest data files |
| `drop-table` | Remove tables |

### Data Management

```
billboard create-table /path/to/data.csv --table my_table --description "Description"
billboard create-table https://example.com/data.csv --table my_table --description "Description"
billboard list-tables [--columns] [--json]
billboard drop-table my_table
```

---

## Chart Types Available

| Chart | Terminal | Browser | Notes |
|-------|----------|---------|-------|
| bar | Yes | Yes | |
| line | Yes | Yes | |
| scatter | Yes | Yes | |
| area | No | Yes | Browser only |
| histogram | Yes | Yes | |
| hbar | Yes | No | Terminal only |
| pie | No | Yes | Browser only |
| icicle | No | Yes | Browser only, requires config (terminal in development) |
| heatmap | No | Yes | Browser only, requires config |

### Chart Selection Guide

| Data Shape | Chart |
|------------|-------|
| 1 numeric column | histogram |
| 1 categorical + 1 numeric | bar, hbar |
| Ordered dimension + 1 numeric | line, area |
| 2 numeric columns | scatter |
| 2 categorical + 1 numeric | heatmap |
| Hierarchy levels + 1 numeric | icicle |
| Part-to-whole (few categories) | pie |

### Data Requirements

**2-column charts** (bar, hbar, line, scatter, area, pie):
Min 2 columns — category/x + numeric value/y. Pie: label is categorical, value is numeric, percentages auto-calculated.

**1-column chart** (histogram):
Min 1 numeric column.

**3-column chart** (heatmap, browser only):
Min 3 columns — x category, y category, numeric value.

**Hierarchy chart** (icicle, browser only):
Min 2 columns — 1+ hierarchy levels (leftmost) + 1 numeric value (rightmost).
Browser: hierarchy_levels and value_field **required** in config.

**Nulls:** Terminal replaces NULL y-values with 0. Browser: filter NULLs in query.

**Column Labels:** Always add meaningful column aliases in your SQL queries because they become the axes in the charts. 

### Config Options

See `skills/reference/config.md` for all config options, defaults, and chart-specific overrides. Reference this only when additional customization is needed for the visualizations. 

---

## Schema Context

**Always check table schemas before writing queries.**

### Recommended: Use list-tables command

```bash
# List all tables with schemas
billboard list-tables --columns --json

# Get schema for a specific table
billboard list-tables my_table --columns --json
```

**Never guess column names — verify they exist first.**

---

## Terminal Display

**The CLI automatically detects tmux and provides instructions in its output:** Always read and follow the CLI's output messages — they tell you exactly what to do.

---

## Reference Files

Load from `skills/reference/` only when the specific situation applies:

| Condition | File |
|-----------|------|
| `--location browser` | `server.md` |
| default_location is "ask" or "not_set" | `location-preference.md` |
| Need chart config options/defaults | `config.md` |

---

## Error Quick Reference

| Error | Action |
|-------|--------|
| Billboard not installed | Run `/billboard:init` |
| Database not initialized | Run `/billboard:init` |
| Invalid chart type | Run `billboard post --list-types` |
| Server not running (browser mode) | See `skills/reference/server.md` |


## Tips
- use `<>` instead of `!=` (`!=` needs to be escaped in the shell)


## Demos
If the user asks for a demo, or asks to see one of each chart type, check their default location (browser or terminal) and then use the sample data to show one chart of each type that is available for that render location. 