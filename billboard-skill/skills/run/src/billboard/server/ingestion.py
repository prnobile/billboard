#!/usr/bin/env python3
"""
DuckDB Visualization Skill - Data Ingestion

Handles loading data from various sources into DuckDB:
- Local CSV, JSON, Parquet files
- Remote URLs (HTTP/HTTPS)
- Automatic schema detection
- Table registration in metadata schema
"""

import duckdb
import requests
import json
from pathlib import Path
from urllib.parse import urlparse
import tempfile
from datetime import datetime


class DataIngestion:
    """
    Data ingestion manager for loading files into DuckDB

    Supports both read-only and read-write modes. Use read_only=True for
    query-only operations (list_tables, get_table_info) to enable
    concurrent access with other connections.
    """

    # Supported file extensions
    SUPPORTED_FORMATS = {'.csv', '.json', '.parquet'}

    def __init__(self, db_path, read_only: bool = False):
        """
        Initialize data ingestion manager

        Args:
            db_path: Path to DuckDB database file
            read_only: If True, opens connection in read-only mode for
                      concurrent access. Default False for backwards
                      compatibility. Use True for read-only operations
                      (list_tables, get_table_info) to prevent concurrency
                      conflicts.
        """
        self.db_path = Path(db_path)
        self.read_only = read_only
        if not self.db_path.exists():
            raise FileNotFoundError(f"Database not found: {db_path}")

        self.conn = duckdb.connect(str(self.db_path), read_only=self.read_only)

    def ingest_local_file(self, file_path, table_name=None, description=''):
        """
        Load local file into DuckDB

        Args:
            file_path: Path to local file (CSV, JSON, or Parquet)
            table_name: Optional table name (auto-generated from filename if not provided)
            description: Human-readable description of the data

        Returns:
            dict with table_name, row_count, columns, and schema info

        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file type is not supported
        """
        path = Path(file_path).resolve()

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        # Auto-generate table name if not provided
        if table_name is None:
            table_name = self._generate_table_name(path.stem)

        # Validate table name (alphanumeric and underscores only)
        if not table_name.replace('_', '').isalnum():
            raise ValueError(
                f"Invalid table name: {table_name}. "
                "Use only letters, numbers, and underscores."
            )

        # Get file extension
        suffix = path.suffix.lower()
        if suffix not in self.SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported file type: {suffix}. "
                f"Supported formats: {', '.join(self.SUPPORTED_FORMATS)}"
            )

        # Load data using DuckDB's auto-detect functions
        try:
            if suffix == '.csv':
                query = f"CREATE OR REPLACE TABLE {table_name} AS SELECT * FROM read_csv_auto('{path}')"
            elif suffix == '.json':
                query = f"CREATE OR REPLACE TABLE {table_name} AS SELECT * FROM read_json_auto('{path}')"
            elif suffix == '.parquet':
                query = f"CREATE OR REPLACE TABLE {table_name} AS SELECT * FROM read_parquet('{path}')"

            self.conn.execute(query)

        except Exception as e:
            raise RuntimeError(f"Failed to load file: {e}")

        # Get table metadata
        row_count = self.conn.execute(
            f"SELECT COUNT(*) FROM {table_name}"
        ).fetchone()[0]

        schema = self.conn.execute(
            f"DESCRIBE {table_name}"
        ).fetchdf().to_dict('records')

        # Register in metadata schema
        self._register_table(
            table_name=table_name,
            source_file=str(path),
            row_count=row_count,
            schema=schema,
            description=description
        )

        return {
            'table_name': table_name,
            'source_file': str(path),
            'row_count': row_count,
            'columns': [col['column_name'] for col in schema],
            'column_types': {col['column_name']: col['column_type'] for col in schema},
            'schema': schema,
            'description': description
        }

    def ingest_remote_url(self, url, table_name=None, description=''):
        """
        Download and load remote file into DuckDB

        Args:
            url: HTTP/HTTPS URL to file
            table_name: Optional table name (auto-generated from URL if not provided)
            description: Human-readable description of the data

        Returns:
            dict with table_name, row_count, columns, and schema info

        Raises:
            requests.RequestException: If download fails
            ValueError: If file type cannot be determined or is not supported
        """
        # Download file
        try:
            response = requests.get(url, stream=True, timeout=30)
            response.raise_for_status()
        except requests.RequestException as e:
            raise RuntimeError(f"Failed to download file: {e}")

        # Detect file type from URL or Content-Type
        parsed = urlparse(url)
        path = Path(parsed.path)
        suffix = path.suffix.lower()

        if suffix not in self.SUPPORTED_FORMATS:
            # Try to detect from Content-Type header
            content_type = response.headers.get('Content-Type', '').lower()
            if 'csv' in content_type:
                suffix = '.csv'
            elif 'json' in content_type:
                suffix = '.json'
            elif 'parquet' in content_type:
                suffix = '.parquet'
            else:
                raise ValueError(
                    f"Cannot determine file type from URL: {url}. "
                    "Please ensure URL ends with .csv, .json, or .parquet"
                )

        # Auto-generate table name if not provided
        if table_name is None:
            table_name = self._generate_table_name(path.stem)

        # Save to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            for chunk in response.iter_content(chunk_size=8192):
                tmp.write(chunk)
            tmp_path = tmp.name

        # Load from temp file
        try:
            result = self.ingest_local_file(tmp_path, table_name, description=description)
            # Update source to show URL instead of temp path
            result['source_file'] = url
            self._update_source_url(table_name, url)
            return result
        finally:
            # Clean up temp file
            Path(tmp_path).unlink(missing_ok=True)

    def list_tables(self):
        """
        List all tables with metadata

        Returns:
            list of dicts with table information
        """
        result = self.conn.execute("""
            SELECT table_name, source_file, row_count, created_at, description
            FROM _skill.tables
            ORDER BY created_at DESC
        """).fetchdf()

        return result.to_dict('records')

    def get_table_info(self, table_name):
        """
        Get detailed information about a specific table

        Args:
            table_name: Name of table

        Returns:
            dict with table metadata and schema
        """
        # Get metadata
        metadata = self.conn.execute("""
            SELECT table_name, source_file, row_count, created_at, schema_json, description
            FROM _skill.tables
            WHERE table_name = ?
        """, [table_name]).fetchone()

        if not metadata:
            raise ValueError(f"Table not found: {table_name}")

        table_name, source_file, row_count, created_at, schema_json, description = metadata

        return {
            'table_name': table_name,
            'source_file': source_file,
            'row_count': row_count,
            'created_at': str(created_at),
            'schema': json.loads(schema_json) if schema_json else [],
            'description': description or ''
        }

    def delete_table(self, table_name):
        """
        Delete a table and its metadata

        Args:
            table_name: Name of table to delete

        Raises:
            ValueError: If table not found in _skill.tables
        """
        # Check if table exists in metadata
        exists = self.conn.execute("""
            SELECT 1 FROM _skill.tables WHERE table_name = ?
        """, [table_name]).fetchone()

        if not exists:
            raise ValueError(f"Table '{table_name}' not found in metadata.")

        # Drop table
        self.conn.execute(f"DROP TABLE IF EXISTS {table_name}")

        # Remove from metadata
        self.conn.execute("""
            DELETE FROM _skill.tables
            WHERE table_name = ?
        """, [table_name])

    def _generate_table_name(self, base_name):
        """
        Generate a valid table name from a filename

        Args:
            base_name: Base name (e.g., filename without extension)

        Returns:
            Valid table name
        """
        # Convert to lowercase, replace hyphens and spaces with underscores
        table_name = base_name.lower()
        table_name = table_name.replace('-', '_').replace(' ', '_')

        # Remove any non-alphanumeric characters except underscores
        table_name = ''.join(c for c in table_name if c.isalnum() or c == '_')

        # Ensure it starts with a letter or underscore
        if table_name and table_name[0].isdigit():
            table_name = f"table_{table_name}"

        # Handle empty names
        if not table_name:
            table_name = f"table_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        return table_name

    def _register_table(self, table_name, source_file, row_count, schema, description=''):
        """
        Register table in metadata schema

        Args:
            table_name: Name of table
            source_file: Source file path or URL
            row_count: Number of rows
            schema: Schema information (list of dicts)
            description: Human-readable description of the data
        """
        self.conn.execute("""
            INSERT OR REPLACE INTO _skill.tables
            (table_name, source_file, row_count, schema_json, description)
            VALUES (?, ?, ?, ?, ?)
        """, [table_name, source_file, row_count, json.dumps(schema), description])

    def _update_source_url(self, table_name, url):
        """
        Update the source_file to show URL for remote files

        Args:
            table_name: Name of table
            url: Source URL
        """
        self.conn.execute("""
            UPDATE _skill.tables
            SET source_file = ?
            WHERE table_name = ?
        """, [url, table_name])

    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()

    def __enter__(self):
        """Context manager entry"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.close()


# Convenience functions for command-line usage
if __name__ == '__main__':
    import sys
    import argparse

    # Add parent directory to path for imports
    sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

    parser = argparse.ArgumentParser(
        description='Load data into DuckDB visualization database'
    )
    parser.add_argument('source', help='Path to local file or URL')
    parser.add_argument('--table', '-t', help='Table name (auto-generated if not provided)')
    parser.add_argument('--db', default=None,
                       help='Path to DuckDB database (default: from config or .billboard/data.duckdb)')

    args = parser.parse_args()

    # Resolve database path using config system
    from billboard.config import load_config, resolve_db_path
    if args.db:
        db_path = Path(args.db).resolve()
    else:
        config = load_config()
        db_path = resolve_db_path(config)

    try:
        with DataIngestion(db_path) as ingestor:
            # Detect if source is URL or local file
            if args.source.startswith(('http://', 'https://')):
                print(f"📥 Downloading from URL: {args.source}")
                result = ingestor.ingest_remote_url(args.source, args.table)
            else:
                print(f"📁 Loading local file: {args.source}")
                result = ingestor.ingest_local_file(args.source, args.table)

            print(f"\n✅ Successfully loaded data!")
            print(f"   Table name: {result['table_name']}")
            print(f"   Rows: {result['row_count']:,}")
            print(f"   Columns: {', '.join(result['columns'])}")

    except Exception as e:
        print(f"\n❌ Error: {e}", file=sys.stderr)
        sys.exit(1)
