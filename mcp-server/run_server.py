#!/bin/bash
# Standalone MCP server runner

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

# Check if venv exists
if [ ! -d "$PROJECT_DIR/venv" ]; then
    echo "Error: Virtual environment not found at $PROJECT_DIR/venv" >&2
    echo "Please run ./setup.sh first" >&2
    exit 1
fi

# Run MCP server using venv Python
exec "$PROJECT_DIR/venv/bin/python" -m omarchy_notes.mcp.server
