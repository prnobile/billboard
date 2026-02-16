"""
Unit tests for Database Manager

Tests the DatabaseManager class for executing queries,
managing connections, and handling errors.
"""

import pytest
import sys
from pathlib import Path
import tempfile

# Import from the billboard package (installed via pip install -e)
from billboard.server.db_manager import DatabaseManager, QueryExecutionError, SchemaError
import duckdb


@pytest.fixture
def test_db_path():
    """Create a temporary DuckDB database for testing"""
    # Create a temporary directory and build path
    temp_dir = Path(tempfile.mkdtemp())
    db_path = temp_dir / 'test.duckdb'

    # Initialize database with _skill schema
    conn = duckdb.connect(str(db_path))
    conn.execute("CREATE SCHEMA _skill")
    conn.execute("""
        CREATE TABLE _skill.config (
            key VARCHAR PRIMARY KEY,
            value VARCHAR
        )
    """)
    conn.execute("""
        INSERT INTO _skill.config VALUES ('db_initialized', 'true')
    """)
    conn.execute("""
        CREATE TABLE _skill.tables (
            table_name VARCHAR,
            source_file VARCHAR,
            row_count INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            schema_json VARCHAR
        )
    """)
    conn.close()

    yield db_path

    # Cleanup
    import shutil
    shutil.rmtree(temp_dir)


class TestDatabaseManager:
    """Test DatabaseManager functionality"""

    def test_context_manager(self, test_db_path):
        """Database manager works as context manager"""
        with DatabaseManager(test_db_path) as db:
            assert db.conn is not None

        # Connection should be closed after exiting context
        assert db.conn is None

    def test_execute_simple_query(self, test_db_path):
        """Simple SELECT query returns correct results"""
        with DatabaseManager(test_db_path) as db:
            data, metadata = db.execute_query("SELECT 1 as value, 'test' as name")

            assert len(data) == 1
            assert data[0]['value'] == 1
            assert data[0]['name'] == 'test'
            assert metadata['row_count'] == 1
            assert 'value' in metadata['columns']
            assert 'name' in metadata['columns']

    def test_execute_create_and_select(self, test_db_path):
        """Can create table and query it"""
        with DatabaseManager(test_db_path) as db:
            # Create table
            db.execute_query("""
                CREATE TABLE test_data (
                    id INTEGER,
                    name VARCHAR
                )
            """, fetch_results=False)

            # Insert data
            db.execute_query("""
                INSERT INTO test_data VALUES (1, 'Alice'), (2, 'Bob')
            """, fetch_results=False)

            # Query data
            data, metadata = db.execute_query("SELECT * FROM test_data ORDER BY id")

            assert len(data) == 2
            assert data[0]['name'] == 'Alice'
            assert data[1]['name'] == 'Bob'
            assert metadata['row_count'] == 2

    def test_invalid_sql_syntax(self, test_db_path):
        """Invalid SQL raises QueryExecutionError"""
        with DatabaseManager(test_db_path) as db:
            with pytest.raises(QueryExecutionError, match="syntax error"):
                db.execute_query("SELCT * FROM invalid")

    def test_nonexistent_table(self, test_db_path):
        """Querying nonexistent table raises QueryExecutionError"""
        with DatabaseManager(test_db_path) as db:
            with pytest.raises(QueryExecutionError, match="not found"):
                db.execute_query("SELECT * FROM table_does_not_exist")

    def test_get_tables(self, test_db_path):
        """Can list tables in database"""
        with DatabaseManager(test_db_path) as db:
            # Create test table
            db.execute_query("CREATE TABLE my_table (id INTEGER)", fetch_results=False)

            tables = db.get_tables()
            assert 'my_table' in tables

    def test_table_exists(self, test_db_path):
        """Can check if table exists"""
        with DatabaseManager(test_db_path) as db:
            # Create test table
            db.execute_query("CREATE TABLE existing_table (id INTEGER)", fetch_results=False)

            assert db.table_exists('existing_table') == True
            assert db.table_exists('nonexistent_table') == False

    def test_get_table_schema(self, test_db_path):
        """Can get table schema information"""
        with DatabaseManager(test_db_path) as db:
            # Create table with known schema
            db.execute_query("""
                CREATE TABLE schema_test (
                    id INTEGER,
                    name VARCHAR,
                    value DOUBLE
                )
            """, fetch_results=False)

            schema = db.get_table_schema('schema_test')

            assert len(schema) == 3
            column_names = [col['column_name'] for col in schema]
            assert 'id' in column_names
            assert 'name' in column_names
            assert 'value' in column_names

    def test_get_table_schema_nonexistent(self, test_db_path):
        """Getting schema for nonexistent table raises SchemaError"""
        with DatabaseManager(test_db_path) as db:
            with pytest.raises(SchemaError, match="does not exist"):
                db.get_table_schema('nonexistent_table')

    def test_get_table_row_count(self, test_db_path):
        """Can get row count for table"""
        with DatabaseManager(test_db_path) as db:
            db.execute_query("""
                CREATE TABLE count_test AS
                SELECT * FROM (VALUES (1), (2), (3), (4), (5)) AS t(id)
            """, fetch_results=False)

            count = db.get_table_row_count('count_test')
            assert count == 5

    def test_get_sample_data(self, test_db_path):
        """Can get sample rows from table"""
        with DatabaseManager(test_db_path) as db:
            db.execute_query("""
                CREATE TABLE sample_test AS
                SELECT * FROM (VALUES (1, 'a'), (2, 'b'), (3, 'c')) AS t(id, letter)
            """, fetch_results=False)

            sample = db.get_sample_data('sample_test', limit=2)
            assert len(sample) == 2
            assert sample[0]['id'] == 1

    def test_validate_sql_valid(self, test_db_path):
        """Valid SQL passes validation"""
        with DatabaseManager(test_db_path) as db:
            is_valid, error = db.validate_sql("SELECT 1 as test")
            assert is_valid == True
            assert error is None

    def test_validate_sql_invalid(self, test_db_path):
        """Invalid SQL fails validation"""
        with DatabaseManager(test_db_path) as db:
            is_valid, error = db.validate_sql("SELCT * FROM invalid")
            assert is_valid == False
            assert error is not None

    def test_get_metadata_config(self, test_db_path):
        """Can get configuration from _skill.config"""
        with DatabaseManager(test_db_path) as db:
            value = db.get_metadata_config('db_initialized')
            assert value == 'true'

    def test_set_metadata_config(self, test_db_path):
        """Can set configuration in _skill.config"""
        with DatabaseManager(test_db_path) as db:
            db.set_metadata_config('test_key', 'test_value')
            value = db.get_metadata_config('test_key')
            assert value == 'test_value'

    def test_get_registered_tables(self, test_db_path):
        """Can get registered tables from _skill.tables"""
        with DatabaseManager(test_db_path) as db:
            # Initially should be empty
            tables = db.get_registered_tables()
            assert len(tables) == 0

            # Add a registered table
            db.execute_query("""
                INSERT INTO _skill.tables (table_name, source_file, row_count, schema_json)
                VALUES ('test_table', '/path/to/file.csv', 100, '[]')
            """, fetch_results=False)

            tables = db.get_registered_tables()
            assert len(tables) == 1
            assert tables[0]['table_name'] == 'test_table'


class TestDatabaseManagerReadOnlyMode:
    """Test DatabaseManager read-only mode for concurrent access"""

    def test_read_only_mode_allows_select(self, test_db_path):
        """Read-only mode allows SELECT queries"""
        with DatabaseManager(test_db_path, read_only=True) as db:
            data, metadata = db.execute_query("SELECT 1 as value")
            assert len(data) == 1
            assert data[0]['value'] == 1

    def test_read_only_mode_blocks_write(self, test_db_path):
        """Read-only mode blocks write operations"""
        with DatabaseManager(test_db_path, read_only=True) as db:
            with pytest.raises(QueryExecutionError):
                db.execute_query("CREATE TABLE should_fail (id INTEGER)", fetch_results=False)

    def test_read_only_mode_blocks_insert(self, test_db_path):
        """Read-only mode blocks INSERT operations"""
        with DatabaseManager(test_db_path, read_only=True) as db:
            with pytest.raises(QueryExecutionError):
                db.execute_query(
                    "INSERT INTO _skill.config VALUES ('fail_key', 'fail_value')",
                    fetch_results=False
                )

    def test_multiple_read_only_connections(self, test_db_path):
        """Multiple read-only connections can operate concurrently"""
        # Open multiple read-only connections simultaneously
        with DatabaseManager(test_db_path, read_only=True) as db1:
            with DatabaseManager(test_db_path, read_only=True) as db2:
                with DatabaseManager(test_db_path, read_only=True) as db3:
                    # All should be able to query
                    data1, _ = db1.execute_query("SELECT 1 as value")
                    data2, _ = db2.execute_query("SELECT 2 as value")
                    data3, _ = db3.execute_query("SELECT 3 as value")

                    assert data1[0]['value'] == 1
                    assert data2[0]['value'] == 2
                    assert data3[0]['value'] == 3

    def test_default_mode_is_read_write(self, test_db_path):
        """Default mode (no read_only param) allows write operations"""
        with DatabaseManager(test_db_path) as db:
            # Should succeed because default is read-write
            db.execute_query("CREATE TABLE default_mode_test (id INTEGER)", fetch_results=False)
            tables = db.get_tables()
            assert 'default_mode_test' in tables

    def test_read_only_mode_get_tables(self, test_db_path):
        """Read-only mode can list tables"""
        # First create a table with read-write connection
        with DatabaseManager(test_db_path) as db:
            db.execute_query("CREATE TABLE list_test (id INTEGER)", fetch_results=False)

        # Then verify read-only can see it
        with DatabaseManager(test_db_path, read_only=True) as db:
            tables = db.get_tables()
            assert 'list_test' in tables

    def test_read_only_mode_get_schema(self, test_db_path):
        """Read-only mode can get table schema"""
        # First create a table with read-write connection
        with DatabaseManager(test_db_path) as db:
            db.execute_query(
                "CREATE TABLE schema_ro_test (id INTEGER, name VARCHAR)",
                fetch_results=False
            )

        # Then verify read-only can get schema
        with DatabaseManager(test_db_path, read_only=True) as db:
            schema = db.get_table_schema('schema_ro_test')
            column_names = [col['column_name'] for col in schema]
            assert 'id' in column_names
            assert 'name' in column_names


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
