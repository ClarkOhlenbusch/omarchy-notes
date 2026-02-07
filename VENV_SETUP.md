# Virtual Environment Setup

Omarchy Notes uses a Python virtual environment to avoid conflicts with system packages.

## Why Virtual Environment?

Modern Arch Linux uses PEP 668 to protect the system Python environment. This prevents accidental breakage of system tools. The solution is to use a virtual environment for the project.

## Installation with Virtual Environment

The setup script automatically creates and uses a venv:

```bash
./setup.sh
```

This will:
1. Create `venv/` directory
2. Install all Python dependencies in the venv
3. Configure launchers to use the venv

## Using the Application

### Option 1: Use Launchers (Recommended)

The launchers automatically use the venv:

```bash
# GUI (uses venv automatically)
./omarchy-notes-gui

# CLI (use venv Python)
./venv/bin/omarchy-notes record "test"
```

### Option 2: Activate Virtual Environment

Activate the venv to use commands directly:

```bash
# Activate venv
source venv/bin/activate

# Now you can use commands directly
omarchy-notes record "Team Meeting"
omarchy-notes list
omarchy-notes search "query"

# Deactivate when done
deactivate
```

Or use the convenience script:

```bash
source ./activate-venv.sh
```

### Option 3: Use Full Path

Call the venv Python directly:

```bash
./venv/bin/python -m omarchy_notes.gui.app
./venv/bin/omarchy-notes record "test"
```

## MCP Server with Virtual Environment

For Claude Code integration, use the venv Python in your MCP config:

**File**: `~/.config/claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "omarchy-notes": {
      "command": "/home/clark/Work/Notes/omarchy-notes/venv/bin/python",
      "args": ["-m", "omarchy_notes.mcp.server"]
    }
  }
}
```

Or use the bash launcher:

```json
{
  "mcpServers": {
    "omarchy-notes": {
      "command": "/home/clark/Work/Notes/omarchy-notes/mcp-server/run_server.py"
    }
  }
}
```

## Development

For development, activate the venv:

```bash
source venv/bin/activate

# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest tests/

# Code formatting
black src/
ruff check src/

# Deactivate when done
deactivate
```

## Troubleshooting

### "No module named 'omarchy_notes'"

Solution: Use the venv Python or activate the venv:
```bash
source venv/bin/activate
# or
./venv/bin/python -m omarchy_notes.gui.app
```

### "Virtual environment not found"

Solution: Run setup script:
```bash
./setup.sh
```

### "externally-managed-environment" error

This is expected! Use the venv as described above.

### Reinstalling

To reinstall or update:
```bash
# Activate venv
source venv/bin/activate

# Reinstall in development mode
pip install -e .

# Or recreate venv from scratch
rm -rf venv/
./setup.sh
```

## Directory Structure

```
omarchy-notes/
├── venv/                    # Virtual environment (not in git)
│   ├── bin/
│   │   ├── python          # Venv Python
│   │   ├── pip             # Venv pip
│   │   └── omarchy-notes   # CLI command
│   └── lib/                # Installed packages
├── src/omarchy_notes/      # Source code
├── omarchy-notes-gui       # GUI launcher (uses venv)
└── mcp-server/run_server.py  # MCP launcher (uses venv)
```

## Benefits of Virtual Environment

1. **Isolation**: Dependencies don't conflict with system packages
2. **Safety**: System Python remains untouched
3. **Flexibility**: Can install any packages without sudo
4. **Portability**: Easy to recreate or move
5. **Clean**: Can delete venv/ to start fresh

## Alternative: User Installation

If you prefer not to use a venv, you can install to your user directory:

```bash
pip install --user -e .
```

Then add `~/.local/bin` to your PATH:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

However, the venv approach is recommended for better isolation.

## Quick Reference

```bash
# Setup
./setup.sh

# Activate venv
source venv/bin/activate

# Use CLI (when activated)
omarchy-notes record "test"

# Use CLI (without activating)
./venv/bin/omarchy-notes record "test"

# Use GUI
./omarchy-notes-gui

# Deactivate venv
deactivate
```

For more help, see the main documentation files.
