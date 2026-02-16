# CLI Test Suite Documentation

This directory contains comprehensive tests for the `billboard` CLI tool.

## Test Files Overview

| File | Tests | Coverage |
|------|-------|----------|
| `test_cli_interface.py` | 42 | Argument parsing, command syntax, options |
| `test_cli_config.py` | 45 | Configuration loading, defaults, preferences |
| `test_cli_validation.py` | 93 | Validation logic, error rules |
| `test_cli_discovery.py` | 43 | Discovery commands (--list-types, --list-renderers) |
| `test_cli_entry.py` | 40 | Entry points, installation, invocation methods |
| `test_cli_errors.py` | 74 | Error scenarios from examples.md |
| `test_cli_stdin.py` | 24 | Stdin query handling, pipelines |
| **Total** | **361** | |

## Running Tests

### Run all CLI tests:
```bash
cd .claude/skills/billboard
python3 -m pytest tests/unit/test_cli_*.py -v
```

### Run specific test file:
```bash
python3 -m pytest tests/unit/test_cli_interface.py -v
```

### Run tests with coverage:
```bash
python3 -m pytest tests/unit/test_cli_*.py --cov=billboard --cov-report=html
```

### Run tests by marker:
```bash
python3 -m pytest tests/unit/test_cli_*.py -m "validation" -v
python3 -m pytest tests/unit/test_cli_*.py -m "errors" -v
```

## Test Markers

Tests are organized with pytest markers for filtering:

- `@pytest.mark.integration` - Tests requiring CLI installation/execution
- `@pytest.mark.macos` - macOS-specific tests
- `@pytest.mark.stdin` - Tests involving stdin handling
- `@pytest.mark.config` - Tests involving configuration
- `@pytest.mark.validation` - Tests involving validation logic
- `@pytest.mark.discovery` - Tests for discovery commands
- `@pytest.mark.errors` - Tests for error scenarios

## Test Structure

### test_cli_interface.py
Tests argument parsing via argparse:
- Positional arguments (chart_type, query)
- Options (--location, --render-type, --title, --description, --config)
- Discovery options (--list-types, --list-renderers, --help, --version)
- Combined options and argument ordering

### test_cli_config.py
Tests configuration management:
- Loading config from config.json
- Default values for missing config
- Configuration validation
- Atomic config saving
- Path resolution (db_path, data_path)
- Dot notation for nested keys
- Renderer and location resolution priority

### test_cli_validation.py
Tests input validation:
- Chart type validation (supported, unsupported, unknown)
- Location validation (terminal, browser)
- Render type validation
- Combination validation (chart_type + location + render_type)
- JSON config validation
- SQL query validation
- Icicle and heatmap config validation
- Data validation for chart types

### test_cli_discovery.py
Tests discovery commands:
- `--list-types` output format and content
- `--list-renderers` output format and sections
- `--help` display
- `--version` display
- Discovery command priority

### test_cli_entry.py
Tests entry point mechanisms:
- Package metadata (version, author)
- Module structure and imports
- setup.py configuration
- main() function behavior
- Exit codes
- ccviz.py wrapper script
- Error handling in main

### test_cli_errors.py
Tests error handling:
- Error message formatting
- Specific error functions
- Exit codes for different error types
- Error output to stderr
- All error categories per spec

### test_cli_stdin.py
Tests stdin query handling:
- TTY detection
- Piped input reading
- Stdin vs argument priority
- Multi-line queries
- Edge cases (unicode, newlines)
- Pipe scenarios simulation

## Fixtures (conftest.py)

### Configuration Fixtures
- `default_config` - Default configuration dictionary
- `terminal_config` - Config with terminal as default
- `browser_config` - Config with browser as default
- `ask_config` - Config with 'ask' location
- `temp_config_file` - Factory for temporary config files

### CLI Fixtures
- `cli_runner` - Function to run CLI commands
- `arg_parser` - Fresh argument parser instance
- `mock_terminal_render` - Mock terminal rendering
- `mock_browser_render` - Mock browser rendering

### Test Data Fixtures
- `sample_query` - Simple sample SQL query
- `sample_icicle_query` - Icicle chart SQL query
- `valid_json_config` - Valid JSON config string
- `invalid_json_config` - Invalid JSON config string

### Environment Fixtures
- `clean_env` - Clean environment without TMUX
- `tmux_env` - Environment with TMUX set

## Spec References

These tests are based on the specifications in `/specs/`:
- `cli-interface.md` - CLI interface specification
- `cli-entry-point.md` - Entry point requirements
- `error-handling.md` - Error handling specification
- `config-management.md` - Configuration management
- `chart-types.md` - Supported chart types
- `renderer-routing.md` - Renderer routing logic
- `examples.md` - Usage examples and error scenarios
