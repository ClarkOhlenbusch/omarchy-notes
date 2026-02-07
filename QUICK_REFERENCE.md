# Quick Reference Card

Essential commands and information for Omarchy Notes.

## Installation

```bash
cd /home/clark/Work/Notes/omarchy-notes
./setup.sh          # Automated install (creates venv)
./verify.sh         # Check installation
```

## Virtual Environment

```bash
# Activate venv (use commands directly)
source venv/bin/activate

# Or use venv Python without activating
./venv/bin/omarchy-notes <command>

# Deactivate when done
deactivate
```

## CLI Commands

**With venv activated:**
```bash
source venv/bin/activate

# Recording
omarchy-notes record "Session Title"
omarchy-notes record "test" --list-devices

# Viewing
omarchy-notes list
omarchy-notes list --status completed
omarchy-notes show <session-id>

# Searching
omarchy-notes search "query"
omarchy-notes search "word1 OR word2"
omarchy-notes search "\"exact phrase\""
```

**Without activating (use venv Python):**
```bash
./venv/bin/omarchy-notes record "Session Title"
./venv/bin/omarchy-notes list
./venv/bin/omarchy-notes search "query"
```

## GUI

```bash
./omarchy-notes-gui

# Workflow: Record → Enter title → Start → Stop
```

## MCP Integration

**Config file**: `~/.config/claude/claude_desktop_config.json`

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

Or use the bash launcher (auto-uses venv):
```json
{
  "mcpServers": {
    "omarchy-notes": {
      "command": "/home/clark/Work/Notes/omarchy-notes/mcp-server/run_server.py"
    }
  }
}
```

**Example queries in Claude Code**:
```
"What are we discussing right now?"
"Search my notes for authentication"
"List my recent meetings"
"Show me session 5"
```

## File Locations

```
~/.local/share/omarchy-notes/    # Data directory
  └── notes.db                   # Database

~/.config/omarchy-notes/         # Config
  └── config.yaml                # User settings

/home/clark/Work/Notes/omarchy-notes/  # Application
```

## Configuration

**Edit**: `~/.config/omarchy-notes/config.yaml`

```yaml
audio:
  sample_rate: 48000
  system_volume: 0.6
  mic_volume: 0.8

transcription:
  model: "medium.en"     # tiny.en, base.en, small.en, medium.en, large
  vad_enabled: true

generation:
  auto_generate: true
  time_interval: 300     # seconds
```

## Common Tasks

**List audio devices**:
```bash
omarchy-notes record "test" --list-devices
```

**View database**:
```bash
sqlite3 ~/.local/share/omarchy-notes/notes.db
> SELECT * FROM sessions;
```

**Backup database**:
```bash
cp ~/.local/share/omarchy-notes/notes.db ~/backup/notes-backup.db
```

**Check logs**:
```bash
omarchy-notes record "test" --log-level DEBUG
```

**Test MCP server**:
```bash
python mcp-server/run_server.py
# Should wait for input
```

## Transcription Models

| Model | Size | Speed | Accuracy |
|-------|------|-------|----------|
| tiny.en | 75MB | Fastest | Basic |
| base.en | 150MB | Fast | Good |
| small.en | 500MB | Medium | Better |
| medium.en | 1.5GB | Slower | Best |
| large | 3GB | Slowest | Excellent |

## MCP Tools

| Tool | Purpose |
|------|---------|
| get_live_transcript | Current meeting transcript |
| search_meetings | Search all recordings |
| get_meeting_details | Full session details |
| list_sessions | List recent sessions |
| update_session | Update metadata |
| generate_meeting_notes | Generate summary/notes |

## Keyboard Shortcuts

**CLI**:
- `Ctrl+C` - Stop recording

**GUI**:
- `Ctrl+R` - Start recording (when implemented)
- `Ctrl+Q` - Quit application

## Troubleshooting

**No audio**:
```bash
systemctl --user status pipewire pipewire-pulse
omarchy-notes record "test" --list-devices
```

**Slow transcription**:
```yaml
# Change model in config
transcription:
  model: "small.en"  # or base.en
```

**Database locked**:
```bash
lsof ~/.local/share/omarchy-notes/notes.db
```

**Import errors**:
```bash
pip install -e .
```

**GUI won't start**:
```bash
python -c "import gi; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk"
```

## Help & Documentation

- `omarchy-notes --help` - CLI help
- `README.md` - Project overview
- `QUICKSTART.md` - 5-minute guide
- `INSTALL.md` - Installation details
- `USAGE.md` - Complete usage guide
- `MCP_SETUP.md` - Agent integration
- `DEVELOPMENT.md` - Developer guide

## Version Info

```bash
python -c "import omarchy_notes; print(omarchy_notes.__version__)"
```

## System Requirements

- Arch Linux (or Arch-based)
- Python 3.10+
- GTK4 + libadwaita
- PipeWire/PulseAudio
- ~2GB disk space (with models)
- 4GB+ RAM recommended

## Getting Started

1. Install: `./setup.sh`
2. Verify: `./verify.sh`
3. Activate venv: `source venv/bin/activate`
4. Record: `omarchy-notes record "test"`
5. View: `omarchy-notes show 1`
6. Search: `omarchy-notes search "test"`

For detailed guides, see the documentation files.

---

**Quick Start**:
```bash
./setup.sh
source venv/bin/activate
omarchy-notes record "First Recording"
```
