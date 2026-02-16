#!/usr/bin/env python3
"""
Billboard Server Launcher

Simple wrapper script to start the Billboard visualization server.
This script exists for compatibility with the SKILL.md documentation.
"""

import argparse
import sys
from pathlib import Path

# Add src to path so we can import billboard package
SKILL_DIR = Path(__file__).parent.parent
SRC_DIR = SKILL_DIR / 'src'
sys.path.insert(0, str(SRC_DIR))

from billboard.server.app import run_server


def main():
    parser = argparse.ArgumentParser(
        description='Start the Billboard visualization server',
        prog='server.py'
    )
    parser.add_argument(
        '--port', '-p',
        type=int,
        default=11824,
        help='Port to run server on (default: 11824)'
    )
    parser.add_argument(
        '--debug', '-d',
        action='store_true',
        help='Enable debug mode'
    )

    args = parser.parse_args()
    run_server(port=args.port, debug=args.debug)


if __name__ == '__main__':
    main()
