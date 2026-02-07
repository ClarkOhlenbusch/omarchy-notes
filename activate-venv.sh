#!/bin/bash
# Activate the virtual environment
# Usage: source ./activate-venv.sh

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ -f "$SCRIPT_DIR/venv/bin/activate" ]; then
    source "$SCRIPT_DIR/venv/bin/activate"
    echo "Virtual environment activated!"
    echo "You can now use 'omarchy-notes' command directly."
    echo "To deactivate, run: deactivate"
else
    echo "Error: Virtual environment not found."
    echo "Run ./setup.sh first."
    return 1
fi
