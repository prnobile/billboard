"""
Pytest configuration for Playwright UI tests.

Also provides a custom pytest plugin for failure-only output:
- Suppresses output for passing tests
- Shows detailed failure information with critical context
- Outputs "All N tests succeeded." when all tests pass
"""
import pytest
from typing import Dict, List, Any


# =============================================================================
# Custom Pytest Plugin for Failure-Only Output
# =============================================================================

class FailureOnlyReporter:
    """
    Custom pytest reporter that only outputs failure details.

    Why this exists:
    - Reduces noise in CI/CD pipelines and development
    - Agents can quickly identify and resolve failures
    - Success is communicated with a single summary line
    """

    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.errors = 0
        self.skipped = 0
        self.failures: List[Dict[str, Any]] = []
        self._quiet_mode = False

    def record_pass(self):
        self.passed += 1

    def record_fail(self, nodeid: str, longrepr: str, location: tuple = None):
        self.failed += 1
        self.failures.append({
            'nodeid': nodeid,
            'longrepr': str(longrepr),
            'location': location,
        })

    def record_error(self, nodeid: str, longrepr: str, location: tuple = None):
        self.errors += 1
        self.failures.append({
            'nodeid': nodeid,
            'longrepr': str(longrepr),
            'location': location,
            'is_error': True,
        })

    def record_skip(self):
        self.skipped += 1

    @property
    def total(self):
        return self.passed + self.failed + self.errors + self.skipped

    @property
    def all_passed(self):
        return self.failed == 0 and self.errors == 0


# Global reporter instance
_reporter = FailureOnlyReporter()


def pytest_configure(config):
    """Initialize the failure-only reporter."""
    global _reporter
    _reporter = FailureOnlyReporter()
    _reporter._quiet_mode = config.option.quiet > 0 or getattr(config.option, 'failure_only', False)


def pytest_addoption(parser):
    """Add custom command-line option for failure-only mode."""
    parser.addoption(
        "--failure-only",
        action="store_true",
        default=False,
        help="Only output test failures with detailed error messages"
    )


def pytest_runtest_logreport(report):
    """
    Process test reports and track results.

    This hook is called for each test phase (setup, call, teardown).
    We only care about the 'call' phase for pass/fail tracking.
    """
    global _reporter

    if report.when == 'call':
        if report.outcome == 'passed':
            _reporter.record_pass()
        elif report.outcome == 'failed':
            _reporter.record_fail(
                nodeid=report.nodeid,
                longrepr=report.longrepr,
                location=report.location if hasattr(report, 'location') else None
            )
        elif report.outcome == 'skipped':
            _reporter.record_skip()
    elif report.when == 'setup' and report.outcome == 'failed':
        _reporter.record_error(
            nodeid=report.nodeid,
            longrepr=report.longrepr,
            location=report.location if hasattr(report, 'location') else None
        )
    elif report.when == 'teardown' and report.outcome == 'failed':
        _reporter.record_error(
            nodeid=report.nodeid,
            longrepr=report.longrepr,
            location=report.location if hasattr(report, 'location') else None
        )


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    """
    Print custom summary at the end of test run.

    Outputs:
    - "All N tests succeeded." if no failures
    - Detailed failure information if there are failures
    """
    global _reporter

    failure_only = config.option.quiet > 0 or getattr(config.option, 'failure_only', False)

    if not failure_only:
        return

    writer = terminalreporter

    if _reporter.all_passed:
        total = _reporter.total
        if _reporter.skipped > 0:
            writer.write_line(f"\nAll {_reporter.passed} tests succeeded. ({_reporter.skipped} skipped)", green=True)
        else:
            writer.write_line(f"\nAll {total} tests succeeded.", green=True)
    else:
        writer.write_line("\n" + "=" * 70, red=True)
        writer.write_line("FAILURES", red=True)
        writer.write_line("=" * 70, red=True)

        for i, failure in enumerate(_reporter.failures, 1):
            is_error = failure.get('is_error', False)
            label = "ERROR" if is_error else "FAILURE"

            writer.write_line(f"\n[{i}/{len(_reporter.failures)}] {label}: {failure['nodeid']}", red=True)
            writer.write_line("-" * 70)

            if failure.get('location'):
                loc = failure['location']
                if isinstance(loc, tuple) and len(loc) >= 2:
                    writer.write_line(f"Location: {loc[0]}:{loc[1]}")

            writer.write_line("\nDetails:")
            longrepr = failure['longrepr']
            for line in str(longrepr).split('\n'):
                writer.write_line(f"  {line}")

            writer.write_line("")

        writer.write_line("=" * 70, red=True)
        summary_parts = []
        if _reporter.failed > 0:
            summary_parts.append(f"{_reporter.failed} failed")
        if _reporter.errors > 0:
            summary_parts.append(f"{_reporter.errors} errors")
        if _reporter.passed > 0:
            summary_parts.append(f"{_reporter.passed} passed")
        if _reporter.skipped > 0:
            summary_parts.append(f"{_reporter.skipped} skipped")

        writer.write_line(f"SUMMARY: {', '.join(summary_parts)} (total: {_reporter.total})", red=True)


# =============================================================================
# Playwright Browser Configuration
# =============================================================================

@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    """Configure browser context"""
    return {
        **browser_context_args,
        "viewport": {"width": 1280, "height": 720},
    }
