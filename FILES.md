# Omarchy Notes - File Listing

## Project Files

This document lists all files in the Omarchy Notes project.

### Root Directory

```
omarchy-notes/
├── pyproject.toml              # Python package configuration
├── setup.sh                    # Automated setup script (executable)
├── omarchy-notes-gui           # GUI launcher (executable)
├── .gitignore                  # Git ignore rules
├── README.md                   # Project overview
├── INSTALL.md                  # Installation instructions
├── USAGE.md                    # Usage guide
├── QUICKSTART.md               # Quick start guide
├── MCP_SETUP.md                # MCP integration guide
├── PROJECT_SUMMARY.md          # Implementation summary
└── FILES.md                    # This file
```

### Source Code (src/omarchy_notes/)

```
src/omarchy_notes/
├── __init__.py                 # Package initialization
├── __main__.py                 # CLI entry point (3800+ lines)
│
├── core/                       # Core functionality
│   ├── __init__.py
│   ├── config.py               # Configuration management (200+ lines)
│   ├── events.py               # Event bus (80+ lines)
│   └── session.py              # Session manager (130+ lines)
│
├── audio/                      # Audio capture
│   ├── __init__.py
│   ├── capture.py              # Single-source capture (140+ lines)
│   └── mixer.py                # Dual-source mixer (250+ lines)
│
├── transcription/              # Transcription engine
│   ├── __init__.py
│   └── engine.py               # faster-whisper integration (200+ lines)
│
├── generation/                 # Note generation
│   ├── __init__.py
│   ├── engine.py               # llama.cpp integration (130+ lines)
│   └── triggers.py             # Auto-generation triggers (180+ lines)
│
├── storage/                    # Database layer
│   ├── __init__.py
│   ├── models.py               # Pydantic models (60+ lines)
│   ├── schema.py               # SQLite schema (150+ lines)
│   └── db.py                   # Database operations (450+ lines)
│
├── mcp/                        # MCP server
│   ├── __init__.py
│   ├── server.py               # Server implementation (30+ lines)
│   └── tools.py                # Tool implementations (280+ lines)
│
└── gui/                        # GTK4 GUI
    ├── __init__.py
    ├── app.py                  # Main application (450+ lines)
    └── widgets/
        └── __init__.py
```

### MCP Server

```
mcp-server/
├── run_server.py               # Standalone server runner (executable)
└── mcp-config.json             # Example MCP configuration
```

### Configuration

```
config/
└── default.yaml                # Default configuration template
```

### Tests

```
tests/
└── test_basic.py               # Unit tests (100+ lines)
```

## File Statistics

### Source Code
- **Python files**: 25
- **Total lines of code**: ~3500+
- **Modules**: 7 (core, audio, transcription, generation, storage, mcp, gui)

### Documentation
- **Markdown files**: 8
- **Total documentation**: ~3500+ lines
- **Configuration**: 2 YAML files

### Scripts
- **Executable scripts**: 3 (setup.sh, omarchy-notes-gui, run_server.py)
- **Configuration files**: 2 (pyproject.toml, mcp-config.json)

## Key File Descriptions

### Entry Points

**CLI**: `src/omarchy_notes/__main__.py`
- Main CLI application
- Commands: record, list, show, search
- Rich terminal output
- Live transcript display

**GUI**: `omarchy-notes-gui` → `src/omarchy_notes/gui/app.py`
- GTK4 application
- Recording controls
- Live transcript viewer
- Notes display

**MCP Server**: `mcp-server/run_server.py`
- Standalone MCP server
- Stdio communication
- Tool implementations

### Core Modules

**Configuration**: `src/omarchy_notes/core/config.py`
- YAML configuration loading
- Pydantic validation
- Default values
- Directory management

**Database**: `src/omarchy_notes/storage/db.py`
- SQLite operations
- FTS5 full-text search
- Session management
- Transcript storage

**Transcription**: `src/omarchy_notes/transcription/engine.py`
- faster-whisper integration
- Real-time processing
- VAD support
- Audio buffering

**Audio**: `src/omarchy_notes/audio/mixer.py`
- Dual-source capture
- Volume mixing
- PyAudio integration
- Thread-safe operation

### Documentation Files

**README.md**
- Project overview
- Feature list
- Quick start
- Installation

**INSTALL.md**
- Detailed installation steps
- System dependencies
- Model setup
- Troubleshooting

**USAGE.md**
- Comprehensive usage guide
- CLI commands
- GUI workflow
- MCP integration
- Configuration options

**QUICKSTART.md**
- 5-minute quick start
- Essential commands
- First recording
- Next steps

**MCP_SETUP.md**
- MCP integration guide
- Claude Code setup
- Available tools
- Usage examples
- Troubleshooting

**PROJECT_SUMMARY.md**
- Implementation summary
- Technical decisions
- Architecture overview
- File structure
- Statistics

## Dependencies

### External Python Packages
Defined in `pyproject.toml`:
- pyaudio
- faster-whisper
- llama-cpp-python
- mcp
- PyGObject
- aiosqlite
- pydantic
- PyYAML
- click
- rich
- loguru
- numpy

### System Dependencies
Listed in setup.sh:
- python
- python-pip
- python-gobject
- gtk4
- libadwaita
- portaudio
- pipewire/pipewire-pulse
- sqlite
- ffmpeg

## Generated/Runtime Files

Not in repository, created at runtime:

```
~/.local/share/omarchy-notes/
├── notes.db                    # SQLite database
├── notes.db-journal            # SQLite journal
└── models/
    ├── whisper/                # faster-whisper models
    │   └── *.bin               # Auto-downloaded
    └── llama/                  # llama.cpp models
        └── *.gguf              # Manual download

~/.config/omarchy-notes/
└── config.yaml                 # User configuration
```

## Build Artifacts

Generated by pip install:
```
src/omarchy_notes.egg-info/
build/
dist/
```

## Total Project Size

- **Source code**: ~3500 lines
- **Documentation**: ~3500 lines
- **Configuration**: ~200 lines
- **Tests**: ~100 lines
- **Total**: ~7300+ lines

## File Permissions

Executable files:
- `setup.sh` (755)
- `omarchy-notes-gui` (755)
- `mcp-server/run_server.py` (755)

## Notes

- All Python files include proper docstrings
- Configuration uses YAML for readability
- Tests use pytest framework
- Documentation uses Markdown
- Scripts use bash (for setup)
- MCP uses JSON for configuration

## Verification

To verify all files exist:
```bash
cd /home/clark/Work/Notes/omarchy-notes
find . -type f \( -name "*.py" -o -name "*.md" -o -name "*.yaml" -o -name "*.toml" -o -name "*.json" -o -name "*.sh" \) | wc -l
```

Should show ~45 files (excluding generated files).
