---
description: Billboard skill initialization and setup
version: 1.0.0
user-invocable: true
---

# Billboard: Installation & Setup

Handles installation, configuration, and setup of the billboard visualization system.

## When to Use

- User first installs the billboard plugin
- Billboard CLI is not installed or found
- Database is not initialized
- User wants to reset or reconfigure billboard
- Dependencies are missing

---

## Installation Steps

### 1. Check for Existing Installation

```bash
billboard --version 2>&1
```

If exit code is 0, billboard CLI is installed.

### 2. Install Billboard CLI and DuckDB

```bash
pip install -e {PLUGIN_PATH}/skills/run
```

Where `{PLUGIN_PATH}` is the path to the billboard plugin directory. --break-system-packages is preferred over a virtual environment. If you must use a virtual environment, add the details to `skills/run/SKILL.md` afterwards. 

```bash
pip install duckdb-cli
```

Verify:

```bash
billboard --version
duckdb --version
```

### 3. Initialize Database

```bash
billboard init --location <terminal|browser> --with-sample-data
```

**Location options:** `terminal` (text-based charts) or `browser` (interactive D3.js charts)

**Interactive setup** — if user hasn't specified, use AskUserQuestion:

```
Question: "Where should charts render by default?"
Options:
  1. "Terminal - text-based charts (works best with tmux)" → --location terminal
  2. "Browser - interactive charts in a web UI" → --location browser
```

Do not mark either option as recommended.

### 4. Start the Server

```bash
nohup python3 {PLUGIN_PATH}/skills/run/scripts/server.py --port 11824 > /dev/null 2>&1 &
```

Verify:

```bash
curl -s --connect-timeout 2 http://localhost:11824/health
```

Expected: `{"status": "healthy"}`

If port in use: `lsof -i :11824`

### 5. Verify Setup

```bash
billboard list-tables
```

Should show `_skill.tables` and (if sample data installed) `sample_squirrels`.

---

## Database Location

Stored at `./.billboard/data.duckdb` (project-local). Contains user data tables, metadata in `_skill.tables`, and configuration state.

## Configuration

Config file: `./.billboard/config.json`

```json
{
  "default_location": "terminal",
  "server": {
    "port": 11824,
    "host": "localhost"
  }
}
```

**default_location values:** `"terminal"`, `"browser"`, `"ask"` (prompt each time), `"not_set"` (prompt during `post`)

Change anytime with: `billboard init --location <terminal|browser>`

---

## Sample Data

If initialized with `--with-sample-data`, includes NYC Central Park Squirrel Census as `sample_squirrels`.

```bash
billboard post bar "SELECT primary_fur_color, COUNT(*) as count FROM sample_squirrels GROUP BY 1"
```

---

## Dependencies

**Python packages** (installed automatically): duckdb >= 0.9.0, plotext >= 5.2.8, flask >= 3.0.0, flask-socketio >= 5.3.0, flask-cors >= 4.0.0

**CLI tools** (installed during setup): duckdb-cli

**System requirements:** Python 3.10+, pip

**Optional:** Modern web browser (for browser visualizations)

---

## Troubleshooting

### Diagnostic Commands

```bash
billboard list-tables 2>&1
duckdb --version 2>&1
curl -s --connect-timeout 2 http://localhost:11824/health
```

| Output | Meaning | Fix |
|--------|---------|-----|
| `billboard: command not found` | CLI not installed | `pip install -e {PLUGIN_PATH}/skills/run` |
| `Database not found` | DB not initialized | `billboard init --location <choice> --with-sample-data` |
| `no such table: _skill.tables` | DB corrupted | Reset (see below) |
| `duckdb: command not found` | DuckDB CLI missing | `pip install duckdb-cli` |
| Health check: connection refused | Server not running | Start server (step 4) |

### Reset Everything

```bash
rm -rf ./.billboard
billboard init --location <terminal|browser> --with-sample-data
```

---

## Next Steps

After setup, offer to demonstrate charts using sample data. Show chart types matching the user's chosen default_location.  If browser, provide the URL. Load `/billboard:run` for demonstrations. If the user accepts, show one of each type of chart for their default location using the `sample_squirrels` data.
