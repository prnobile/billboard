#!/usr/bin/env python3
"""
Billboard - Web Server

Flask + Socket.IO server that:
- Serves web interface
- Executes SQL queries against DuckDB
- Broadcasts visualization updates via WebSocket
- Provides REST API for data operations
"""

from flask import Flask, render_template, jsonify, request, send_from_directory
from flask_socketio import SocketIO, emit
from flask_cors import CORS
import duckdb
import json
import os
from pathlib import Path
import sys
from datetime import datetime

# Import skill modules
from .ingestion import DataIngestion
from .db_manager import DatabaseManager, QueryExecutionError
from .a2ui_validator import A2UIValidator, ValidationError
from .transformer import DataTransformer
from ..config import load_config, resolve_db_path
from ..validators import validate_data_for_chart

# Get paths relative to script location
# app.py is at: src/billboard/server/app.py
# Need to navigate: server -> billboard -> src -> run (skill root)
SCRIPT_DIR = Path(__file__).parent          # .../src/billboard/server/
PACKAGE_DIR = SCRIPT_DIR.parent             # .../src/billboard/
SRC_DIR = PACKAGE_DIR.parent                # .../src/
SKILL_DIR = SRC_DIR.parent                  # .../run/ (skill root)
# WEB_DIR is at src/billboard/web/ (package structure)
WEB_DIR = PACKAGE_DIR / 'web'               # .../src/billboard/web/

# Create Flask app
app = Flask(__name__,
            static_folder=str(WEB_DIR / 'static'),
            template_folder=str(WEB_DIR))
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

# DuckDB connection - use config system to resolve path
# This respects user config and defaults to ~/.billboard/data.duckdb
_config = load_config()
db_path = resolve_db_path(_config)


def initialize_visualization_history():
    """Create visualization_history table if it doesn't exist."""
    try:
        with DatabaseManager(db_path) as db:
            # Create sequence for auto-incrementing IDs
            db.conn.execute("""
                CREATE SEQUENCE IF NOT EXISTS _skill.viz_id_seq START 1
            """)

            # Create the visualization history table
            db.conn.execute("""
                CREATE TABLE IF NOT EXISTS _skill.visualization_history (
                    id INTEGER PRIMARY KEY DEFAULT nextval('_skill.viz_id_seq'),
                    a2ui_json TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    sql_query TEXT,
                    description TEXT,
                    session_id TEXT DEFAULT 'shared'
                )
            """)

            # Create index for efficient querying by date
            db.conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_viz_created_at
                ON _skill.visualization_history(created_at DESC)
            """)

            print("Visualization history table initialized")
    except Exception as e:
        print(f"Warning: Could not initialize visualization history: {e}")


def _infer_field_mapping(results, chart_type, config):
    """
    Automatically infer field mappings from query results for D3.js charts.

    This function implements auto-detection based on:
    1. Column count - infers which columns to use based on chart type requirements
    2. Column types - distinguishes categorical vs numeric columns
    3. Column names - uses actual column names as axis labels

    Args:
        results: List of dicts from query result
        chart_type: Type of chart being rendered
        config: Existing config dict

    Returns:
        Dict with inferred x_field, y_field, x_label, y_label, and other mappings
    """
    if not results or len(results) == 0:
        return {}

    inferred = {}
    first_row = results[0]
    columns = list(first_row.keys())
    num_columns = len(columns)

    # Categorize columns by type
    numeric_cols = []
    categorical_cols = []

    for col in columns:
        sample_val = first_row[col]
        if isinstance(sample_val, (int, float)):
            numeric_cols.append(col)
        else:
            categorical_cols.append(col)

    # Chart-specific inference based on column count
    chart_type = chart_type.lower()

    # Histogram: expects 1 numeric column
    if chart_type == 'histogram':
        if 'value_field' not in config:
            if num_columns == 1:
                # Single column - use it as value
                inferred['value_field'] = columns[0]
                inferred['x_label'] = config.get('x_label', columns[0])
            elif numeric_cols:
                # Multiple columns - use first numeric
                inferred['value_field'] = numeric_cols[0]
                inferred['x_label'] = config.get('x_label', numeric_cols[0])

    # Pie chart: expects label + value (2 columns)
    elif chart_type == 'pie':
        if num_columns >= 2:
            # For pie: first column = label, second = value (or first numeric)
            if 'label_field' not in config and 'name_field' not in config and 'x_field' not in config:
                inferred['label_field'] = categorical_cols[0] if categorical_cols else columns[0]
            if 'value_field' not in config and 'y_field' not in config:
                inferred['value_field'] = numeric_cols[0] if numeric_cols else columns[1]

    # Bar chart: expects label + value (2 columns)
    elif chart_type == 'bar' or chart_type == 'hbar':
        if num_columns >= 2:
            if 'x_field' not in config:
                inferred['x_field'] = categorical_cols[0] if categorical_cols else columns[0]
            if 'y_field' not in config:
                inferred['y_field'] = numeric_cols[0] if numeric_cols else columns[1]
            # Auto-set labels from column names
            if 'x_label' not in config:
                inferred['x_label'] = inferred.get('x_field', columns[0])
            if 'y_label' not in config:
                inferred['y_label'] = inferred.get('y_field', columns[1] if num_columns > 1 else columns[0])

    # Line, Scatter, Area: expects x + y (2 columns)
    elif chart_type in ['line', 'scatter', 'area']:
        if num_columns >= 2:
            if 'x_field' not in config:
                # For line/area, prefer first column as x (often temporal/ordered)
                inferred['x_field'] = columns[0]
            if 'y_field' not in config:
                # Use a numeric column for y that isn't already used for x
                x_field = inferred.get('x_field', config.get('x_field', columns[0]))
                # Find numeric columns that aren't the x_field
                y_candidates = [c for c in numeric_cols if c != x_field]
                if y_candidates:
                    inferred['y_field'] = y_candidates[0]
                elif len(columns) > 1:
                    inferred['y_field'] = columns[1]
                else:
                    inferred['y_field'] = columns[0]
            # Auto-set labels from column names
            if 'x_label' not in config:
                inferred['x_label'] = inferred.get('x_field', columns[0])
            if 'y_label' not in config:
                inferred['y_label'] = inferred.get('y_field', columns[1] if num_columns > 1 else columns[0])

    # Heatmap: expects x + y + value (3 columns)
    elif chart_type == 'heatmap':
        if num_columns >= 3:
            if 'x_field' not in config:
                inferred['x_field'] = columns[0]
            if 'y_field' not in config:
                inferred['y_field'] = columns[1]
            if 'value_field' not in config:
                # Use last column or first numeric for value
                inferred['value_field'] = numeric_cols[-1] if numeric_cols else columns[2]
            # Auto-set labels
            if 'x_label' not in config:
                inferred['x_label'] = inferred.get('x_field', columns[0])
            if 'y_label' not in config:
                inferred['y_label'] = inferred.get('y_field', columns[1])

    # Icicle: hierarchy levels + value (server-side transformation handles this)
    elif chart_type == 'icicle':
        # Icicle uses hierarchy_levels and value_field, handled by data_transformer
        pass

    return inferred


@app.route('/')
def index():
    """Serve main web interface"""
    return render_template('index.html')


@app.route('/health')
def health():
    """Health check endpoint"""
    try:
        # Use read-only connection for health check (enables concurrent access)
        with DatabaseManager(db_path, read_only=True) as db:
            # Verify database is accessible
            db.conn.execute("SELECT 1").fetchone()
            return jsonify({
                'status': 'healthy',
                'database': str(db_path),
                'database_exists': db_path.exists()
            })
    except Exception as e:
        return jsonify({
            'status': 'unhealthy',
            'error': str(e)
        }), 500


@app.route('/tables')
def list_tables():
    """List tables registered in _skill.tables with their columns and metadata"""
    try:
        # Use read-only connection for listing tables (enables concurrent access)
        with DataIngestion(db_path, read_only=True) as ingestor:
            tables = ingestor.list_tables()

            tables_with_columns = []
            for table in tables:
                table_name = table['table_name']
                # Get columns for this table from information_schema
                columns_result = ingestor.conn.execute("""
                    SELECT column_name, data_type
                    FROM information_schema.columns
                    WHERE table_schema = 'main' AND table_name = ?
                    ORDER BY ordinal_position
                """, [table_name]).fetchall()

                columns = [{'name': col[0], 'type': col[1]} for col in columns_result]
                tables_with_columns.append({
                    'table_name': table_name,
                    'row_count': table.get('row_count', 0),
                    'description': table.get('description', ''),
                    'source_file': table.get('source_file', ''),
                    'created_at': str(table.get('created_at', '')),
                    'columns': columns
                })

            return jsonify({'tables': tables_with_columns})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/query', methods=['POST'])
def execute_query():
    """
    Execute SQL query and return results

    DEPRECATED: Use /execute endpoint for A2UI JSON format
    This endpoint accepts simple {"sql": "..."} format for backward compatibility
    """
    try:
        data = request.get_json()
        sql = data.get('sql')

        if not sql:
            return jsonify({
                'success': False,
                'error': 'No SQL query provided'
            }), 400

        # Use read-only connection for query execution (enables concurrent access)
        with DatabaseManager(db_path, read_only=True) as db:
            results, metadata = db.execute_query(sql)

            return jsonify({
                'success': True,
                'data': results,
                'columns': metadata['columns'],
                'column_types': metadata['column_types'],
                'row_count': metadata['row_count']
            })

    except QueryExecutionError as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Query execution failed: {str(e)}'
        }), 500


@app.route('/execute', methods=['POST'])
def execute_a2ui():
    """
    Execute query from A2UI JSON and return transformed results

    Phase 5: Enhanced with data transformation

    Request body (A2UI JSON):
        {
            "version": "1.0",
            "query": "SELECT ...",
            "chart_type": "bar",
            "config": {...},
            "metadata": {...}
        }

    Returns:
        {
            "success": true,
            "a2ui": {...},           # Original A2UI JSON with transformed data
            "results": [...],        # Raw query results
            "transformed_data": ..., # Data transformed for chart type
            "metadata": {
                "columns": [...],
                "column_types": {...},
                "row_count": N
            }
        }
    """
    try:
        # Get A2UI JSON from request
        a2ui_json = request.get_json()

        if not a2ui_json:
            return jsonify({
                'success': False,
                'error': 'No A2UI JSON provided in request body'
            }), 400

        # Validate A2UI JSON
        validator = A2UIValidator()
        is_valid, error_msg = validator.validate(a2ui_json)

        if not is_valid:
            return jsonify({
                'success': False,
                'error': f'A2UI validation failed: {error_msg}'
            }), 400

        # Extract SQL query from A2UI
        sql = a2ui_json['query']

        # Use read-only connection for query execution (enables concurrent access)
        with DatabaseManager(db_path, read_only=True) as db:
            results, metadata = db.execute_query(sql)

            # Phase 5: Transform data based on chart type
            transformer = DataTransformer()
            transformed_data = transformer.transform(
                results,
                a2ui_json['chart_type'],
                a2ui_json.get('config', {})
            )

            # Add transformed data to A2UI JSON
            a2ui_with_data = a2ui_json.copy()
            a2ui_with_data['data'] = transformed_data

            return jsonify({
                'success': True,
                'a2ui': a2ui_with_data,
                'results': results,
                'transformed_data': transformed_data,
                'metadata': metadata
            })

    except ValidationError as e:
        return jsonify({
            'success': False,
            'error': f'Validation error: {str(e)}'
        }), 400
    except QueryExecutionError as e:
        return jsonify({
            'success': False,
            'error': f'Query execution error: {str(e)}'
        }), 400
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Unexpected error: {str(e)}'
        }), 500


@app.route('/visualize', methods=['POST'])
def visualize():
    """
    Receive A2UI JSON, transform data, and broadcast to connected clients

    Phase 5: Enhanced with data transformation

    If query is provided, executes it and transforms data before broadcasting.
    """
    try:
        a2ui_json = request.get_json()

        if not a2ui_json:
            return jsonify({
                'success': False,
                'error': 'No visualization data provided'
            }), 400

        # Validate A2UI JSON
        validator = A2UIValidator()
        is_valid, error_msg = validator.validate(a2ui_json)

        if not is_valid:
            return jsonify({
                'success': False,
                'error': f'A2UI validation failed: {error_msg}'
            }), 400

        # If query is provided, execute and transform
        # Use read-only connection for query execution (enables concurrent access)
        if 'query' in a2ui_json:
            with DatabaseManager(db_path, read_only=True) as db:
                results, _ = db.execute_query(a2ui_json['query'])

            # Validate data has enough columns for chart type
            config = a2ui_json.get('config', {})
            is_valid, error_msg = validate_data_for_chart(
                results, a2ui_json['chart_type'], config
            )
            if not is_valid:
                return jsonify({
                    'success': False,
                    'error': error_msg
                }), 400

            # Infer field mappings if not provided (outside of connection context)
            if results and len(results) > 0:
                inferred_fields = _infer_field_mapping(results, a2ui_json['chart_type'], config)
                config.update(inferred_fields)
                a2ui_json['config'] = config

            # Phase 5: Transform data based on chart type
            transformer = DataTransformer()
            transformed_data = transformer.transform(
                results,
                a2ui_json['chart_type'],
                a2ui_json.get('config', {})
            )

            # Add transformed data to A2UI JSON
            a2ui_json['data'] = transformed_data

        # Save to visualization history
        viz_id = None
        try:
            # Generate UTC timestamp for consistency
            utc_timestamp = datetime.utcnow().isoformat() + 'Z'

            with DatabaseManager(db_path) as db:
                cursor = db.conn.execute("""
                    INSERT INTO _skill.visualization_history
                    (a2ui_json, sql_query, description, session_id, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    RETURNING id
                """, [
                    json.dumps(a2ui_json),
                    a2ui_json.get('query', ''),
                    a2ui_json.get('description', ''),
                    'shared',
                    utc_timestamp
                ])
                result = cursor.fetchone()
                if result:
                    viz_id = result[0]
                    # Add ID and timestamp to A2UI before broadcasting
                    a2ui_json['visualization_id'] = viz_id
                    a2ui_json['created_at'] = utc_timestamp
        except Exception as e:
            print(f"Warning: Failed to save visualization to history: {e}")

        # Broadcast to all connected web clients
        socketio.emit('render_visualization', a2ui_json)

        return jsonify({
            'success': True,
            'message': 'Visualization sent to clients',
            'chart_type': a2ui_json.get('chart_type'),
            'visualization_id': viz_id
        })

    except ValidationError as e:
        return jsonify({
            'success': False,
            'error': f'Validation error: {str(e)}'
        }), 400
    except QueryExecutionError as e:
        return jsonify({
            'success': False,
            'error': f'Query execution error: {str(e)}'
        }), 400
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/visualizations', methods=['GET'])
def get_visualizations():
    """
    Retrieve paginated visualization history.

    Query params:
        offset: Starting position (default 0)
        limit: Number of items (default 5, max 50)
    """
    try:
        offset = request.args.get('offset', 0, type=int)
        limit = request.args.get('limit', 5, type=int)
        limit = min(limit, 50)  # Cap at 50

        # Use read-only connection for listing visualizations (enables concurrent access)
        with DatabaseManager(db_path, read_only=True) as db:
            # Get total count
            count_result = db.conn.execute("""
                SELECT COUNT(*) FROM _skill.visualization_history
            """).fetchone()
            total = count_result[0] if count_result else 0

            # Get paginated results ordered by most recent first
            results = db.conn.execute("""
                SELECT id, a2ui_json, created_at, sql_query, description
                FROM _skill.visualization_history
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
            """, [limit, offset]).fetchall()

            visualizations = []
            for row in results:
                created_at = row[2]
                # Format timestamp as ISO string with Z suffix for UTC
                if isinstance(created_at, str):
                    # Already a string (stored as UTC ISO format with Z)
                    if not created_at.endswith('Z'):
                        created_at = created_at + 'Z'
                elif hasattr(created_at, 'isoformat'):
                    # Datetime object - assume it's stored as UTC
                    created_at = created_at.isoformat() + 'Z'

                visualizations.append({
                    'id': row[0],
                    'a2ui': json.loads(row[1]),
                    'created_at': created_at,
                    'sql_query': row[3],
                    'description': row[4]
                })

            return jsonify({
                'success': True,
                'visualizations': visualizations,
                'pagination': {
                    'offset': offset,
                    'limit': limit,
                    'total': total,
                    'has_more': (offset + limit) < total
                }
            })

    except Exception as e:
        print(f"Error fetching visualizations: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/visualizations/<int:viz_id>', methods=['DELETE'])
def delete_visualization(viz_id):
    """Delete a visualization from history."""
    try:
        with DatabaseManager(db_path) as db:
            cursor = db.conn.execute("""
                DELETE FROM _skill.visualization_history
                WHERE id = ?
                RETURNING id
            """, [viz_id])

            deleted = cursor.fetchone()
            if not deleted:
                return jsonify({'success': False, 'error': 'Visualization not found'}), 404

            # Broadcast deletion to all clients
            socketio.emit('visualization_deleted', {'id': viz_id})

            return jsonify({'success': True, 'id': viz_id})

    except Exception as e:
        print(f"Error deleting visualization: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/ingest', methods=['POST'])
def ingest_data():
    """
    Ingest data from local file or remote URL

    Request body:
        {
            "source": "path/to/file.csv" or "https://example.com/data.csv",
            "table_name": "my_table",
            "description": "Human-readable description of the data"
        }
    """
    try:
        data = request.get_json()
        source = data.get('source')
        table_name = data.get('table_name')
        description = data.get('description', '')

        if not source:
            return jsonify({
                'success': False,
                'error': 'No source provided. Provide "source" field with file path or URL.'
            }), 400

        if not description:
            return jsonify({
                'success': False,
                'error': 'No description provided. Provide "description" field describing the data.'
            }), 400

        # Create ingestion manager
        with DataIngestion(db_path) as ingestor:
            # Detect if source is URL or local file
            if source.startswith(('http://', 'https://')):
                result = ingestor.ingest_remote_url(source, table_name, description=description)
            else:
                result = ingestor.ingest_local_file(source, table_name, description=description)

            return jsonify({
                'success': True,
                'table_name': result['table_name'],
                'row_count': result['row_count'],
                'columns': result['columns'],
                'column_types': result['column_types'],
                'description': result.get('description', '')
            })

    except FileNotFoundError as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 404
    except ValueError as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Ingestion failed: {str(e)}'
        }), 500


@app.route('/tables/<table_name>', methods=['GET'])
def get_table_info(table_name):
    """Get detailed information about a specific table"""
    try:
        # Use read-only connection for getting table info (enables concurrent access)
        with DataIngestion(db_path, read_only=True) as ingestor:
            info = ingestor.get_table_info(table_name)
            return jsonify(info)
    except ValueError as e:
        return jsonify({'error': str(e)}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/tables/<table_name>', methods=['DELETE'])
def delete_table(table_name):
    """Delete a table and its metadata"""
    try:
        with DataIngestion(db_path) as ingestor:
            ingestor.delete_table(table_name)
            return jsonify({
                'success': True,
                'table_name': table_name
            })
    except ValueError as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 404
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@socketio.on('connect')
def handle_connect():
    """Handle client WebSocket connection"""
    print('✓ Client connected to WebSocket')
    emit('connection_response', {
        'status': 'connected',
        'message': 'Successfully connected to The Billboard'
    })


@socketio.on('disconnect')
def handle_disconnect():
    """Handle client WebSocket disconnection"""
    print('✗ Client disconnected from WebSocket')


@socketio.on('ping')
def handle_ping():
    """Handle ping from client"""
    emit('pong', {'timestamp': str(Path(__file__).stat().st_mtime)})


def run_server(port=11824, debug=False):
    """
    Start the Flask + Socket.IO server

    Args:
        port: Port to run server on (default: 8000)
        debug: Enable debug mode (default: False)
    """
    print("=" * 60)
    print("The Billboard Server")
    print("=" * 60)
    print(f"🗄️  Database: {db_path}")
    print(f"🌐 Server: http://localhost:{port}")
    print(f"📡 WebSocket: ws://localhost:{port}/socket.io")
    print("=" * 60)
    print()
    print("Press Ctrl+C to stop the server")
    print()

    try:
        # Verify database exists
        if not db_path.exists():
            print(f"❌ Error: Database not found at {db_path}")
            print("   Please run /billboard:init to initialize the database.")
            sys.exit(1)

        # Initialize visualization history table
        initialize_visualization_history()

        # Start server
        socketio.run(
            app,
            host=os.environ.get('BILLBOARD_HOST', 'localhost'),
            port=port,
            debug=debug,
            allow_unsafe_werkzeug=True  # For development
        )
    except KeyboardInterrupt:
        print("\n\n👋 Server stopped")
    except Exception as e:
        print(f"\n❌ Server error: {e}")
        sys.exit(1)


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='The Billboard Server')
    parser.add_argument('--port', type=int, default=8000,
                       help='Port to run server on (default: 8000)')
    parser.add_argument('--debug', action='store_true',
                       help='Enable debug mode')

    args = parser.parse_args()
    run_server(port=args.port, debug=args.debug)
