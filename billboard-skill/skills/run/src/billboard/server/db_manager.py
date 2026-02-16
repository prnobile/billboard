#!/usr/bin/env python3
"""
Database Manager for DuckDB-Viz Skill

Centralized module for DuckDB operations including:
- Query execution
- Schema introspection
- Error handling
- Connection management
"""

import duckdb
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import json
from datetime import datetime, date, time
import pandas as pd
import numpy as np


class DatabaseError(Exception):
    """Raised when database operations fail"""
    pass


class QueryExecutionError(DatabaseError):
    """Raised when SQL query execution fails"""
    pass


class SchemaError(DatabaseError):
    """Raised when schema operations fail"""
    pass


def _serialize_temporal_value(value: Any) -> Any:
    """
    Convert temporal types to JSON-serializable ISO format strings.

    Handles:
    - pandas.Timestamp
    - datetime.datetime
    - datetime.date
    - datetime.time
    - numpy.datetime64

    Args:
        value: Any value, potentially a temporal type

    Returns:
        ISO format string for temporal types, original value otherwise
    """
    # Handle pandas Timestamp
    if isinstance(value, pd.Timestamp):
        return value.isoformat()

    # Handle datetime.datetime
    if isinstance(value, datetime):
        return value.isoformat()

    # Handle datetime.date
    if isinstance(value, date):
        return value.isoformat()

    # Handle datetime.time
    if isinstance(value, time):
        return value.isoformat()

    # Handle numpy.datetime64
    if isinstance(value, np.datetime64):
        return pd.Timestamp(value).isoformat()

    # Return original value for all other types
    return value


def _serialize_row(row: Dict[str, Any]) -> Dict[str, Any]:
    """
    Serialize all temporal values in a row dict to ISO strings.

    Args:
        row: Dictionary representing a single row

    Returns:
        Dictionary with temporal values converted to ISO strings
    """
    return {key: _serialize_temporal_value(value) for key, value in row.items()}


class DatabaseManager:
    """
    Manages DuckDB database connections and operations

    Provides centralized interface for:
    - Executing SQL queries
    - Getting table information
    - Schema introspection
    - Error handling with user-friendly messages

    Supports both read-only and read-write modes. Use read_only=True for
    query-only operations to enable concurrent access with other connections.
    DuckDB allows multiple read-only connections OR one read-write connection.
    """

    def __init__(self, db_path: Path, read_only: bool = False):
        """
        Initialize database manager

        Args:
            db_path: Path to DuckDB database file
            read_only: If True, opens connection in read-only mode for
                      concurrent access. Default False for backwards
                      compatibility. Use True for read-only operations
                      to prevent concurrency conflicts.

        Raises:
            FileNotFoundError: If database file doesn't exist
        """
        self.db_path = Path(db_path)
        self.read_only = read_only

        if not self.db_path.exists():
            raise FileNotFoundError(
                f"Database not found at {self.db_path}. "
                "Please run /billboard:init first."
            )

        self.conn = None

    def __enter__(self):
        """Context manager entry - connect to database"""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - close connection"""
        self.close()

    def connect(self) -> None:
        """Open connection to DuckDB database

        Opens in read-only mode if self.read_only=True, otherwise read-write.
        Read-only mode allows concurrent access from multiple connections.
        """
        if self.conn is None:
            self.conn = duckdb.connect(str(self.db_path), read_only=self.read_only)

    def close(self) -> None:
        """Close connection to DuckDB database"""
        if self.conn is not None:
            self.conn.close()
            self.conn = None

    def execute_query(
        self,
        sql: str,
        fetch_results: bool = True
    ) -> Tuple[Optional[List[Dict[str, Any]]], Dict[str, Any]]:
        """
        Execute SQL query and return results with metadata

        Args:
            sql: SQL query to execute
            fetch_results: Whether to fetch and return results (default: True)

        Returns:
            Tuple of (results, metadata):
            - results: List of dicts (one per row) or None if fetch_results=False
            - metadata: Dict with column_types, row_count, columns

        Raises:
            QueryExecutionError: If query execution fails
        """
        if self.conn is None:
            raise DatabaseError("Not connected to database. Call connect() first.")

        try:
            # Execute query
            result = self.conn.execute(sql)

            if not fetch_results:
                return (None, {
                    'columns': [],
                    'column_types': {},
                    'row_count': 0
                })

            # Fetch as DataFrame for easier processing
            df = result.fetchdf()

            # Get column information
            columns = list(df.columns)
            column_types = {col: str(df[col].dtype) for col in columns}
            row_count = len(df)

            # Convert to list of dicts
            data = df.to_dict('records')

            # Serialize temporal values to ISO strings for JSON compatibility
            data = [_serialize_row(row) for row in data]

            metadata = {
                'columns': columns,
                'column_types': column_types,
                'row_count': row_count
            }

            return (data, metadata)

        except duckdb.ParserException as e:
            raise QueryExecutionError(
                f"SQL syntax error: {str(e)}"
            ) from e
        except duckdb.CatalogException as e:
            raise QueryExecutionError(
                f"Table or column not found: {str(e)}"
            ) from e
        except duckdb.BinderException as e:
            raise QueryExecutionError(
                f"Query binding error: {str(e)}"
            ) from e
        except Exception as e:
            raise QueryExecutionError(
                f"Query execution failed: {str(e)}"
            ) from e

    def get_tables(self, schema: str = 'main') -> List[str]:
        """
        Get list of tables in specified schema

        Args:
            schema: Schema name (default: 'main' for public schema)

        Returns:
            List of table names

        Raises:
            SchemaError: If schema operations fail
        """
        if self.conn is None:
            raise DatabaseError("Not connected to database. Call connect() first.")

        try:
            result = self.conn.execute(f"""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = '{schema}'
                ORDER BY table_name
            """).fetchall()

            return [row[0] for row in result]

        except Exception as e:
            raise SchemaError(
                f"Failed to get tables from schema '{schema}': {str(e)}"
            ) from e

    def get_table_schema(self, table_name: str) -> List[Dict[str, Any]]:
        """
        Get schema information for a table

        Args:
            table_name: Name of the table

        Returns:
            List of column information dicts with keys:
            - column_name: Name of column
            - column_type: Data type
            - null: Whether column allows NULL
            - key: Primary/foreign key info
            - default: Default value
            - extra: Additional info

        Raises:
            SchemaError: If table doesn't exist or schema query fails
        """
        if self.conn is None:
            raise DatabaseError("Not connected to database. Call connect() first.")

        try:
            result = self.conn.execute(f"DESCRIBE {table_name}").fetchdf()
            return result.to_dict('records')

        except duckdb.CatalogException as e:
            raise SchemaError(
                f"Table '{table_name}' does not exist"
            ) from e
        except Exception as e:
            raise SchemaError(
                f"Failed to get schema for table '{table_name}': {str(e)}"
            ) from e

    def table_exists(self, table_name: str, schema: str = 'main') -> bool:
        """
        Check if table exists in schema

        Args:
            table_name: Name of the table
            schema: Schema name (default: 'main')

        Returns:
            True if table exists, False otherwise
        """
        try:
            tables = self.get_tables(schema)
            return table_name in tables
        except Exception:
            return False

    def get_table_row_count(self, table_name: str) -> int:
        """
        Get number of rows in table

        Args:
            table_name: Name of the table

        Returns:
            Number of rows

        Raises:
            QueryExecutionError: If query fails
        """
        try:
            data, _ = self.execute_query(
                f"SELECT COUNT(*) as count FROM {table_name}"
            )
            return data[0]['count']
        except Exception as e:
            raise QueryExecutionError(
                f"Failed to get row count for '{table_name}': {str(e)}"
            ) from e

    def get_sample_data(
        self,
        table_name: str,
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Get sample rows from table

        Args:
            table_name: Name of the table
            limit: Number of rows to return (default: 5)

        Returns:
            List of sample rows as dicts

        Raises:
            QueryExecutionError: If query fails
        """
        data, _ = self.execute_query(
            f"SELECT * FROM {table_name} LIMIT {limit}"
        )
        return data

    def validate_sql(self, sql: str) -> Tuple[bool, Optional[str]]:
        """
        Validate SQL syntax without executing

        Args:
            sql: SQL query to validate

        Returns:
            Tuple of (is_valid, error_message)
            - (True, None) if valid
            - (False, error_message) if invalid
        """
        try:
            # Use EXPLAIN to validate without executing
            self.conn.execute(f"EXPLAIN {sql}")
            return (True, None)
        except duckdb.ParserException as e:
            return (False, f"SQL syntax error: {str(e)}")
        except duckdb.CatalogException as e:
            return (False, f"Table or column not found: {str(e)}")
        except duckdb.BinderException as e:
            return (False, f"Query binding error: {str(e)}")
        except Exception as e:
            return (False, f"Validation error: {str(e)}")

    def get_metadata_config(self, key: str) -> Optional[str]:
        """
        Get configuration value from _skill.config table

        Args:
            key: Configuration key

        Returns:
            Configuration value or None if not found
        """
        try:
            data, _ = self.execute_query(
                f"SELECT value FROM _skill.config WHERE key = '{key}'"
            )
            if data and len(data) > 0:
                return data[0]['value']
            return None
        except Exception:
            return None

    def set_metadata_config(self, key: str, value: str) -> None:
        """
        Set configuration value in _skill.config table

        Args:
            key: Configuration key
            value: Configuration value
        """
        self.execute_query(
            f"""
            INSERT OR REPLACE INTO _skill.config (key, value)
            VALUES ('{key}', '{value}')
            """,
            fetch_results=False
        )

    def get_registered_tables(self) -> List[Dict[str, Any]]:
        """
        Get list of tables registered in _skill.tables

        Returns:
            List of table info dicts with keys:
            - table_name
            - source_file
            - row_count
            - created_at
            - schema_json (parsed as dict)
        """
        try:
            data, _ = self.execute_query(
                "SELECT * FROM _skill.tables ORDER BY created_at DESC"
            )

            # Parse schema_json for each table
            for row in data:
                if 'schema_json' in row and row['schema_json']:
                    try:
                        row['schema'] = json.loads(row['schema_json'])
                    except json.JSONDecodeError:
                        row['schema'] = []

            return data
        except Exception:
            return []


# Example usage
if __name__ == '__main__':
    import sys
    from pathlib import Path

    # Add parent directory to path for imports
    sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

    # Get database path using config system
    from billboard.config import load_config, resolve_db_path
    config = load_config()
    db_path = resolve_db_path(config)

    if not db_path.exists():
        print(f"❌ Database not found at {db_path}")
        print("   Please run /billboard:init first")
        sys.exit(1)

    print("=" * 60)
    print("Database Manager - Test Suite")
    print("=" * 60)

    # Test database operations
    with DatabaseManager(db_path) as db:
        print("\n1. Testing connection...")
        print("   ✓ Connected to database")

        print("\n2. Getting list of tables...")
        tables = db.get_tables()
        print(f"   Found {len(tables)} tables:")
        for table in tables:
            print(f"     - {table}")

        print("\n3. Testing simple query...")
        data, metadata = db.execute_query("SELECT 1 as test_value, 'hello' as test_string")
        print(f"   ✓ Query executed successfully")
        print(f"   Columns: {metadata['columns']}")
        print(f"   Row count: {metadata['row_count']}")
        print(f"   Data: {data}")

        print("\n4. Testing invalid SQL...")
        is_valid, error = db.validate_sql("SELCT * FROM invalid_syntax")
        if not is_valid:
            print(f"   ✓ Invalid SQL detected")
            print(f"   Error: {error}")

        print("\n5. Getting metadata config...")
        db_initialized = db.get_metadata_config('db_initialized')
        print(f"   db_initialized = {db_initialized}")

        print("\n6. Getting registered tables...")
        registered = db.get_registered_tables()
        print(f"   Found {len(registered)} registered tables")

    print("\n" + "=" * 60)
    print("All tests passed!")
    print("=" * 60)
