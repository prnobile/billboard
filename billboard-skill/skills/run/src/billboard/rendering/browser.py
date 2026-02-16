"""
Browser rendering path for billboard CLI.

Handles communication with the visualization server for browser-based
rendering using D3.js.
"""

import sys
import json
from pathlib import Path
from typing import Dict, Any, Optional

from ..constants import DEFAULT_SERVER_PORT, EXIT_SUCCESS, EXIT_ERROR
from ..errors import (
    print_error,
    error_server_not_running,
    error_server_post_failed,
)


def render_browser(
    chart_type: str,
    query: str,
    render_type: str,
    config: Dict[str, Any],
    server_port: int = DEFAULT_SERVER_PORT,
    title: Optional[str] = None,
    description: Optional[str] = None,
) -> int:
    """
    Send visualization request to server for browser rendering.

    Args:
        chart_type: Type of chart to render
        query: SQL query to execute
        render_type: Renderer to use (d3js)
        config: Chart-specific configuration
        server_port: Server port number
        title: Optional chart title
        description: Optional chart description

    Returns:
        Exit code (0 for success, non-zero for error)
    """
    try:
        import requests
    except ImportError:
        print_error(
            "requests module not installed.",
            resolution="Run: pip install requests"
        )
        return EXIT_ERROR

    # Build A2UI payload
    a2ui_payload = build_a2ui_payload(
        chart_type=chart_type,
        query=query,
        render_type=render_type,
        config=config,
        title=title,
        description=description,
    )

    # Validate payload
    is_valid, error_msg = validate_a2ui_payload(a2ui_payload)
    if not is_valid:
        print_error(f"Invalid visualization payload: {error_msg}")
        return EXIT_ERROR

    # Send to server
    url = f"http://localhost:{server_port}/visualize"

    try:
        response = requests.post(
            url,
            json=a2ui_payload,
            timeout=10.0,
        )

        if response.status_code == 200:
            print(f"Visualization request sent to server", flush=True)
            print(f"View in browser: http://localhost:{server_port}", flush=True)
            return EXIT_SUCCESS
        else:
            # Try to get error details from response
            try:
                error_detail = response.json().get("error", response.text)
            except Exception:
                error_detail = response.text

            return error_server_post_failed(response.status_code, error_detail)

    except requests.exceptions.ConnectionError:
        return error_server_not_running(server_port)
    except requests.exceptions.Timeout:
        print_error(
            "Request to visualization server timed out.",
            resolution="Check if the server is responding and try again."
        )
        return EXIT_ERROR
    except Exception as e:
        print_error(f"Failed to send visualization request: {e}")
        return EXIT_ERROR


def build_a2ui_payload(
    chart_type: str,
    query: str,
    render_type: str,
    config: Dict[str, Any],
    title: Optional[str] = None,
    description: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Build A2UI JSON payload for visualization server.

    Args:
        chart_type: Type of chart
        query: SQL query
        render_type: Renderer name
        config: Chart configuration
        title: Optional title
        description: Optional description

    Returns:
        A2UI JSON payload
    """
    payload = {
        "version": "1.0",
        "query": query,
        "chart_type": chart_type.lower(),
        "config": config.copy(),
    }

    # Add render_type to config
    payload["config"]["render_type"] = render_type

    # Add optional metadata
    if title:
        payload["config"]["title"] = title
    if description:
        if "metadata" not in payload:
            payload["metadata"] = {}
        payload["metadata"]["description"] = description

    return payload


def validate_a2ui_payload(payload: Dict[str, Any]) -> tuple[bool, Optional[str]]:
    """
    Validate A2UI payload before sending to server.

    Args:
        payload: A2UI JSON payload

    Returns:
        Tuple of (is_valid, error_message)
    """
    # Check required fields
    required_fields = ["version", "query", "chart_type", "config"]
    for field in required_fields:
        if field not in payload:
            return (False, f"Missing required field: {field}")

    # Check version
    if payload["version"] != "1.0":
        return (False, f"Unsupported A2UI version: {payload['version']}")

    # Check query is not empty
    if not payload["query"].strip():
        return (False, "Query cannot be empty")

    # Check config is a dict
    if not isinstance(payload["config"], dict):
        return (False, "Config must be an object")

    return (True, None)


def check_server_health(port: int = DEFAULT_SERVER_PORT) -> bool:
    """
    Check if visualization server is running and healthy.

    Args:
        port: Server port number

    Returns:
        True if server is healthy, False otherwise
    """
    try:
        import requests
    except ImportError:
        return False

    try:
        response = requests.get(
            f"http://localhost:{port}/health",
            timeout=2.0,
        )
        if response.status_code == 200:
            data = response.json()
            return data.get("status") == "healthy"
        return False
    except Exception:
        return False
