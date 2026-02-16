#!/usr/bin/env python3
"""
billboard CLI - Command-line visualization tool for DuckDB data.

Subcommand-based CLI with four commands:
- post: Post charts from SQL queries
- list-tables: List ingested tables
- create-table: Ingest data and create tables
- drop-table: Remove tables
"""

import argparse
import sys
import json
import select
import requests
from typing import Optional, Dict, Any

from . import __version__
from .constants import (
    SUPPORTED_CHART_TYPES,
    RENDERER_MATRIX,
    DEFAULT_RENDERERS,
    DEFAULT_SERVER_PORT,
    EXIT_SUCCESS,
    EXIT_ERROR,
    EXIT_INTERNAL_ERROR,
    SAMPLE_DATA_URL,
    SAMPLE_TABLE_NAME,
    SAMPLE_TABLE_DESCRIPTION,
    USER_DATA_DIR,
)
from .config import (
    load_config,
    save_config,
    validate_config,
    resolve_location,
    resolve_renderer,
    resolve_db_path,
    ensure_billboard_dir,
    is_initialized,
    get_user_config_path,
    get_user_db_path,
)
from .validators import (
    validate_chart_type,
    validate_combination,
    validate_json_config,
    validate_sql_query,
    validate_icicle_config,
    validate_table_name,
    validate_source_path,
    validate_source_url,
)
from .errors import (
    print_error,
    print_warning,
    error_unsupported_chart_type,
    error_unsupported_combination,
    error_location_not_set,
    error_location_ask,
    error_missing_query,
    error_invalid_json,
    error_config_invalid_value,
    error_internal,
    error_server_not_running,
    error_missing_table_flag,
    error_missing_description_flag,
    error_invalid_table_name,
    error_file_not_found,
    error_unsupported_format,
    error_url_download_failed,
    error_table_already_exists,
    error_table_not_found,
    error_ingestion_failed,
    error_drop_failed,
    error_query_metadata_failed,
    error_already_initialized,
    error_network_failed,
    error_permission_denied,
    error_init_failed,
)
from .rendering.terminal import render_terminal
from .rendering.browser import render_browser


def create_parser() -> argparse.ArgumentParser:
    """Create and configure argument parser with subcommands."""
    parser = argparse.ArgumentParser(
        prog="billboard",
        description="Visualize DuckDB query results in terminal or browser.",
    )

    # Top-level flags
    parser.add_argument(
        "--version",
        action="version",
        version=f"billboard {__version__}",
    )

    # Subcommands
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # --- post subcommand ---
    post_parser = subparsers.add_parser(
        "post",
        help="Post a chart from a SQL query",
        description="Post charts from DuckDB query results.",
        epilog="Run 'billboard post --list-types' to see supported chart types.",
    )

    # Positional arguments for post
    post_parser.add_argument(
        "chart_type",
        nargs="?",
        help="Type of chart to render (e.g., bar, line, icicle)",
    )
    post_parser.add_argument(
        "query",
        nargs="?",
        help="SQL query to execute. Can also be provided via stdin.",
    )

    # Options for post
    post_parser.add_argument(
        "--location",
        choices=["terminal", "browser"],
        help="Where to render the visualization",
    )
    post_parser.add_argument(
        "--render-type",
        dest="render_type",
        help="Specific renderer to use (e.g., plotext, d3js)",
    )
    post_parser.add_argument(
        "--title",
        help="Title for the visualization",
    )
    post_parser.add_argument(
        "--description",
        help="Description for the visualization",
    )
    post_parser.add_argument(
        "--config",
        dest="config_json",
        help="JSON string with chart-specific configuration",
    )
    post_parser.add_argument(
        "--pane",
        dest="pane_mode",
        default="default",
        help=(
            "Tmux pane mode: 'default' (reuse existing or create new), "
            "'new' (always create new), 'overwrite' (use first existing), "
            "or pane ID like '%%42' (use specific pane)"
        ),
    )

    # Discovery options for post
    post_parser.add_argument(
        "--list-types",
        action="store_true",
        help="List supported chart types and exit",
    )
    post_parser.add_argument(
        "--list-renderers",
        action="store_true",
        help="List supported renderers by chart type and exit",
    )

    # --- list-tables subcommand ---
    list_tables_parser = subparsers.add_parser(
        "list-tables",
        help="List tables in the database",
        description="List tables ingested via create-table.",
    )
    list_tables_parser.add_argument(
        "table_name",
        nargs="?",
        help="Optional: filter to a specific table name",
    )
    list_tables_parser.add_argument(
        "--columns",
        action="store_true",
        help="Include column names and types in output",
    )
    list_tables_parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Output in JSON format",
    )

    # --- create-table subcommand ---
    create_table_parser = subparsers.add_parser(
        "create-table",
        help="Ingest data and create a new table",
        description="Ingest data from local files or remote URLs into the database.",
    )
    create_table_parser.add_argument(
        "source",
        help="Path to local file or HTTP/HTTPS URL",
    )
    create_table_parser.add_argument(
        "--table",
        dest="table_name",
        required=True,
        help="Name for the table in the database",
    )
    create_table_parser.add_argument(
        "--description",
        dest="description",
        required=True,
        help="Natural language description of the data",
    )
    create_table_parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Output result in JSON format",
    )

    # --- drop-table subcommand ---
    drop_table_parser = subparsers.add_parser(
        "drop-table",
        help="Remove a table from the database",
        description="Drop a table and remove its metadata.",
    )
    drop_table_parser.add_argument(
        "table_name",
        help="Name of the table to drop",
    )
    drop_table_parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Output result in JSON format",
    )

    # --- init subcommand ---
    init_parser = subparsers.add_parser(
        "init",
        help="Initialize billboard for first-time setup",
        description="Set up ~/.billboard/ directory, database, and configuration.",
    )
    init_parser.add_argument(
        "--location",
        choices=["terminal", "browser"],
        help="Set default visualization location",
    )
    init_parser.add_argument(
        "--with-sample-data",
        dest="with_sample_data",
        action="store_true",
        default=None,
        help="Download NYC Squirrel Census sample dataset (default)",
    )
    init_parser.add_argument(
        "--no-sample-data",
        dest="with_sample_data",
        action="store_false",
        help="Skip sample data download",
    )
    init_parser.add_argument(
        "--db-path",
        dest="db_path",
        help="Custom database location (default: ~/.billboard/data.duckdb)",
    )
    init_parser.add_argument(
        "--force",
        action="store_true",
        help="Reinitialize even if already set up (deletes existing data)",
    )

    return parser


def read_stdin_query() -> Optional[str]:
    """
    Read SQL query from stdin if available.

    Returns:
        Query string if available, None otherwise
    """
    # Check if stdin has data (non-blocking)
    if not sys.stdin.isatty():
        # stdin is a pipe or file
        try:
            # Try to read with timeout
            if select.select([sys.stdin], [], [], 0.0)[0]:
                return sys.stdin.read().strip()
        except Exception:
            pass
    return None


def handle_list_types() -> int:
    """Print supported chart types and exit."""
    for chart_type in SUPPORTED_CHART_TYPES:
        print(chart_type)
    return EXIT_SUCCESS


def handle_list_renderers() -> int:
    """Print supported renderers grouped by chart type and exit."""
    for location in ["terminal", "browser"]:
        print(f"{location.upper()}:")
        for chart_type in SUPPORTED_CHART_TYPES:
            renderers = RENDERER_MATRIX.get(location, {}).get(chart_type, [])
            if renderers:
                print(f"  {chart_type}: {', '.join(renderers)}")
        print()
    return EXIT_SUCCESS


def handle_post(args) -> int:
    """Handle the post subcommand."""
    # Handle discovery commands first
    if args.list_types:
        return handle_list_types()

    if args.list_renderers:
        return handle_list_renderers()

    # Load and validate configuration
    config = load_config()
    is_valid, error_msg = validate_config(config)
    if not is_valid:
        return error_config_invalid_value("config.json", "", error_msg)

    # Validate chart type is provided
    if not args.chart_type:
        print_error(
            "Chart type is required.",
            resolution="Provide chart type as first argument: billboard post <chart_type> <query>",
            hints=["Run 'billboard post --list-types' to see supported types."],
        )
        return EXIT_ERROR

    # Validate chart type
    is_valid, error_msg = validate_chart_type(args.chart_type)
    if not is_valid:
        return error_unsupported_chart_type(args.chart_type)

    chart_type = args.chart_type.lower()

    # Resolve query: positional argument > stdin
    query = args.query
    if not query:
        query = read_stdin_query()

    if not query:
        return error_missing_query()

    # Validate SQL query
    is_valid, error_msg = validate_sql_query(query)
    if not is_valid:
        print_error(error_msg)
        return EXIT_ERROR

    # Parse config JSON if provided
    chart_config: Dict[str, Any] = {}
    if args.config_json:
        is_valid, error_msg, parsed = validate_json_config(args.config_json)
        if not is_valid:
            return error_invalid_json("--config", args.config_json, error_msg)
        chart_config = parsed or {}

    # Resolve location
    location, location_error = resolve_location(config, args.location)

    if location_error == "ask":
        return error_location_ask()
    elif location_error == "not_set":
        return error_location_not_set()

    if not location:
        return error_location_not_set()

    # Resolve renderer
    render_type = resolve_renderer(chart_type, location, config, args.render_type)

    # Validate the complete combination
    is_valid, error_msg = validate_combination(chart_type, location, render_type)
    if not is_valid:
        if args.render_type:
            return error_unsupported_combination(chart_type, location, args.render_type)
        else:
            return error_unsupported_combination(chart_type, location)

    # Chart-specific config validation
    if chart_type == "icicle":
        is_valid, error_msg = validate_icicle_config(chart_config)
        if not is_valid:
            print_error(error_msg)
            return EXIT_ERROR

    # Route to appropriate rendering path
    try:
        server_port = config.get("server_port", DEFAULT_SERVER_PORT)
        if location == "terminal":
            db_path = resolve_db_path(config)
            return render_terminal(
                chart_type=chart_type,
                query=query,
                db_path=db_path,
                render_type=render_type,
                config=chart_config,
                title=args.title,
                description=args.description,
                pane_mode=args.pane_mode,
                server_port=server_port,
            )
        else:  # browser
            return render_browser(
                chart_type=chart_type,
                query=query,
                render_type=render_type,
                config=chart_config,
                server_port=server_port,
                title=args.title,
                description=args.description,
            )

    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return EXIT_ERROR
    except Exception as e:
        return error_internal(str(e))


def _get_server_url(config: Dict[str, Any]) -> str:
    """Get the server base URL from config."""
    port = config.get("server_port", DEFAULT_SERVER_PORT)
    return f"http://localhost:{port}"


def handle_list_tables(args) -> int:
    """Handle the list-tables subcommand."""
    config = load_config()
    server_url = _get_server_url(config)

    try:
        response = requests.get(f"{server_url}/tables", timeout=5)
    except requests.ConnectionError:
        port = config.get("server_port", DEFAULT_SERVER_PORT)
        return error_server_not_running(port)
    except requests.Timeout:
        port = config.get("server_port", DEFAULT_SERVER_PORT)
        return error_server_not_running(port)

    if response.status_code != 200:
        return error_query_metadata_failed()

    data = response.json()
    tables = data.get('tables', [])

    # Filter by table name if provided
    if args.table_name:
        tables = [t for t in tables if t.get("table_name") == args.table_name]
        if not tables:
            if args.json_output:
                print("[]")
            else:
                print(f"Table '{args.table_name}' not found.")
                print("Run 'billboard list-tables' to see available tables.")
            return EXIT_ERROR

    if not tables:
        if args.json_output:
            print("[]")
        else:
            print("No tables found. Use 'billboard create-table' to ingest data.")
        return EXIT_SUCCESS

    if args.json_output:
        output = []
        for table in tables:
            entry = {
                "table_name": table.get("table_name", ""),
                "row_count": table.get("row_count", 0),
                "description": table.get("description", ""),
                "source_file": table.get("source_file", ""),
                "created_at": table.get("created_at", ""),
            }
            if args.columns:
                entry["columns"] = table.get("columns", [])
            output.append(entry)
        print(json.dumps(output, indent=2))
    else:
        # Plain text table output
        # Header
        print(f"{'TABLE_NAME':<20} {'ROWS':>8}   DESCRIPTION")
        for table in tables:
            name = table.get("table_name", "")
            row_count = table.get("row_count", 0)
            desc = table.get("description", "")
            row_str = f"{row_count:,}" if row_count else "0"
            print(f"{name:<20} {row_str:>8}   {desc}")
            if args.columns:
                columns = table.get("columns", [])
                if columns:
                    col_strs = [f"{c['name']} ({c['type']})" for c in columns]
                    print(f"  Columns: {', '.join(col_strs)}")

    return EXIT_SUCCESS


def handle_create_table(args) -> int:
    """Handle the create-table subcommand."""
    config = load_config()
    server_url = _get_server_url(config)

    # Validate table name
    is_valid, error_msg = validate_table_name(args.table_name)
    if not is_valid:
        return error_invalid_table_name(args.table_name)

    # Validate source
    source = args.source
    if source.startswith(('http://', 'https://')):
        is_valid, error_msg = validate_source_url(source)
        if not is_valid:
            print_error(error_msg)
            return EXIT_ERROR
    else:
        is_valid, error_msg = validate_source_path(source)
        if not is_valid:
            # Determine specific error type
            from pathlib import Path
            path = Path(source).resolve()
            if not path.exists():
                return error_file_not_found(source)
            suffix = path.suffix.lower()
            if suffix not in {'.csv', '.json', '.parquet'}:
                return error_unsupported_format(suffix)
            print_error(error_msg)
            return EXIT_ERROR

    # Send ingestion request to server
    try:
        response = requests.post(
            f"{server_url}/ingest",
            json={
                "source": source,
                "table_name": args.table_name,
                "description": args.description,
            },
            timeout=30,
        )
    except requests.ConnectionError:
        port = config.get("server_port", DEFAULT_SERVER_PORT)
        return error_server_not_running(port)
    except requests.Timeout:
        port = config.get("server_port", DEFAULT_SERVER_PORT)
        return error_server_not_running(port)

    if response.status_code == 400:
        error_data = response.json()
        error_text = error_data.get('error', '')
        if 'already exists' in error_text.lower():
            return error_table_already_exists(args.table_name)
        print_error(error_text)
        return EXIT_ERROR

    if response.status_code == 404:
        return error_file_not_found(source)

    if response.status_code != 200:
        error_data = response.json()
        return error_ingestion_failed(error_data.get('error', 'Unknown error'))

    result = response.json()

    if args.json_output:
        output = {
            "success": True,
            "table_name": result.get("table_name", ""),
            "row_count": result.get("row_count", 0),
            "columns": result.get("columns", []),
            "column_types": result.get("column_types", {}),
            "source": source,
            "description": args.description,
        }
        print(json.dumps(output, indent=2))
    else:
        table_name = result.get("table_name", "")
        row_count = result.get("row_count", 0)
        columns = result.get("columns", [])
        column_types = result.get("column_types", {})
        col_count = len(columns)
        print(f"Created table '{table_name}' ({row_count:,} rows, {col_count} columns)")
        print(f"  Source: {source}")
        if columns and column_types:
            col_strs = [f"{c} ({column_types.get(c, 'UNKNOWN')})" for c in columns]
            print(f"  Columns: {', '.join(col_strs)}")

    return EXIT_SUCCESS


def handle_drop_table(args) -> int:
    """Handle the drop-table subcommand."""
    config = load_config()
    server_url = _get_server_url(config)

    # Send delete request to server
    try:
        response = requests.delete(
            f"{server_url}/tables/{args.table_name}",
            timeout=10,
        )
    except requests.ConnectionError:
        port = config.get("server_port", DEFAULT_SERVER_PORT)
        return error_server_not_running(port)
    except requests.Timeout:
        port = config.get("server_port", DEFAULT_SERVER_PORT)
        return error_server_not_running(port)

    if response.status_code == 404:
        return error_table_not_found(args.table_name)

    if response.status_code != 200:
        error_data = response.json()
        return error_drop_failed(args.table_name, error_data.get('error', 'Unknown error'))

    if args.json_output:
        output = {
            "success": True,
            "table_name": args.table_name,
        }
        print(json.dumps(output, indent=2))
    else:
        print(f"Dropped table '{args.table_name}'.")

    return EXIT_SUCCESS


def handle_init(args) -> int:
    """Handle the init subcommand."""
    import duckdb
    from pathlib import Path

    # Determine database path
    if args.db_path:
        db_path = Path(args.db_path).expanduser().resolve()
    else:
        db_path = get_user_db_path()

    # Check if already initialized
    if db_path.exists() and not args.force:
        return error_already_initialized(str(db_path))

    # If force, delete existing database
    if args.force and db_path.exists():
        try:
            db_path.unlink()
        except PermissionError:
            return error_permission_denied(str(db_path))
        except Exception as e:
            return error_init_failed(f"Could not remove existing database: {e}")

    # Create ~/.billboard/ directory
    try:
        ensure_billboard_dir()
    except PermissionError:
        return error_permission_denied(str(USER_DATA_DIR))
    except OSError as e:
        return error_init_failed(f"Could not create directory: {e}")

    # Ensure database parent directory exists
    try:
        db_path.parent.mkdir(parents=True, exist_ok=True)
    except PermissionError:
        return error_permission_denied(str(db_path.parent))
    except OSError as e:
        return error_init_failed(f"Could not create database directory: {e}")

    # Get location preference
    location = args.location
    if not location:
        # Interactive mode - prompt user
        if sys.stdin.isatty():
            print("\nWelcome to Billboard!")
            print("\nWhere would you like charts to render by default?")
            print("  [1] Terminal (text-based charts)")
            print("  [2] Browser (interactive D3.js charts)")
            print()
            while True:
                try:
                    choice = input("Enter 1 or 2: ").strip()
                    if choice == "1":
                        location = "terminal"
                        break
                    elif choice == "2":
                        location = "browser"
                        break
                    else:
                        print("Please enter 1 or 2.")
                except (EOFError, KeyboardInterrupt):
                    print("\nInitialization cancelled.")
                    return EXIT_ERROR
        else:
            # Non-interactive mode without --location
            location = "terminal"  # Default to terminal

    # Create the database and schema
    print(f"\nCreating database at {db_path}...")
    try:
        conn = duckdb.connect(str(db_path))

        # Create _skill schema
        conn.execute("CREATE SCHEMA IF NOT EXISTS _skill")

        # Create config table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS _skill.config (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Create tables registry
        conn.execute("""
            CREATE TABLE IF NOT EXISTS _skill.tables (
                table_name TEXT PRIMARY KEY,
                source_file TEXT,
                row_count INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                schema_json TEXT,
                description TEXT NOT NULL DEFAULT ''
            )
        """)

        # Mark as initialized
        conn.execute("""
            INSERT OR REPLACE INTO _skill.config (key, value)
            VALUES ('db_initialized', 'true')
        """)

        conn.close()
        print("  Database created successfully.")

    except Exception as e:
        return error_init_failed(f"Could not create database: {e}")

    # Save config to ~/.billboard/config.json
    config_path = get_user_config_path()
    config = {
        "default_location": location,
        "renderer_preferences": {},
        "server_port": DEFAULT_SERVER_PORT,
        "data_path": str(USER_DATA_DIR),
        "db_path": str(db_path),
    }

    print(f"Saving configuration to {config_path}...")
    if not save_config(config, config_path):
        print_warning("Could not save config file, but database was created.")

    # Download sample data if requested (default: True)
    with_sample_data = args.with_sample_data
    if with_sample_data is None:
        with_sample_data = True  # Default to downloading sample data

    if with_sample_data:
        print(f"\nDownloading sample data (NYC Squirrel Census)...")
        try:
            # Use the ingestion module directly to avoid needing the server
            from .server.ingestion import DataIngestion

            ingestor = DataIngestion(str(db_path))
            result = ingestor.ingest_remote_url(
                url=SAMPLE_DATA_URL,
                table_name=SAMPLE_TABLE_NAME,
                description=SAMPLE_TABLE_DESCRIPTION,
            )
            row_count = result.get("row_count", 0)
            print(f"  Downloaded {row_count:,} rows into '{SAMPLE_TABLE_NAME}' table.")

        except Exception as e:
            # Sample data download failure should not fail init
            print_warning(f"Could not download sample data: {e}")
            print("  You can still use billboard without sample data.")
            print("  Tip: Use --no-sample-data to skip this step next time.")

    # Print success message
    print("\n" + "=" * 50)
    print("Billboard initialized successfully!")
    print("=" * 50)
    print(f"\n  Database: {db_path}")
    print(f"  Config: {config_path}")
    print(f"  Default location: {location}")
    if with_sample_data:
        print(f"\n  Sample data: '{SAMPLE_TABLE_NAME}' table")
        print("\nTry your first chart:")
        print(f"  billboard post bar \"SELECT primary_fur_color, COUNT(*) FROM {SAMPLE_TABLE_NAME} GROUP BY 1\"")
    else:
        print("\nNext steps:")
        print("  1. Ingest data: billboard create-table <file> --table <name> --description '<desc>'")
        print("  2. Create a chart: billboard post bar \"SELECT ... FROM <table>\"")

    return EXIT_SUCCESS


def main() -> int:
    """
    Main entry point for billboard CLI.

    Returns:
        Exit code (0 for success, non-zero for error)
    """
    parser = create_parser()
    args = parser.parse_args()

    # Route to subcommand handler
    if args.command == "post":
        return handle_post(args)
    elif args.command == "list-tables":
        return handle_list_tables(args)
    elif args.command == "create-table":
        return handle_create_table(args)
    elif args.command == "drop-table":
        return handle_drop_table(args)
    elif args.command == "init":
        return handle_init(args)
    else:
        # No subcommand provided - show help
        parser.print_help()
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
