# Omarchy Notes

Local AI note-taking application with real-time transcription and LLM-powered note generation.

## Features

- **Real-time Audio Transcription**: Capture and transcribe conversations using faster-whisper
- **Local LLM Note Generation**: Generate summaries, action items, and key points using llama.cpp
- **Full-Text Search**: Fast search across all transcripts and notes using SQLite FTS5
- **MCP Integration**: Query notes from AI agents like Claude Code
- **GTK4 GUI**: Native Linux interface with Wayland support

## Quick Start

### Automated Setup

```bash
cd omarchy-notes
./setup.sh
```

This creates a virtual environment and installs all dependencies.

### First Recording

**CLI:**
```bash
# Activate virtual environment
source venv/bin/activate

# Record a session
omarchy-notes record "My First Recording"
# Speak into mic, press Ctrl+C to stop
omarchy-notes show 1

# Or without activating (use venv Python directly)
./venv/bin/omarchy-notes record "My First Recording"
```

**GUI:**
```bash
./omarchy-notes-gui
# Click Record, enter title, start speaking
```

For detailed installation instructions, see [INSTALL.md](INSTALL.md).
For usage examples, see [USAGE.md](USAGE.md).
For quick start guide, see [QUICKSTART.md](QUICKSTART.md).

## Usage

### CLI Commands

**Record a new session:**
```bash
omarchy-notes record "Team Meeting"
```

**List sessions:**
```bash
omarchy-notes list
omarchy-notes list --status completed
```

**Show session details:**
```bash
omarchy-notes show <session-id>
```

**Search transcripts and notes:**
```bash
omarchy-notes search "project timeline"
```

**List audio devices:**
```bash
omarchy-notes record "test" --list-devices
```

## Configuration

Configuration file: `~/.config/omarchy-notes/config.yaml`

```yaml
application:
  data_dir: "~/.local/share/omarchy-notes"

audio:
  sample_rate: 48000
  system_volume: 0.6
  mic_volume: 0.8

transcription:
  model: "medium.en"
  chunk_duration: 10
  vad_enabled: true

generation:
  model_path: "~/.local/share/omarchy-notes/models/llama/mistral-7b-instruct.Q4_K_M.gguf"
  auto_generate: true
  time_interval: 300

gui:
  theme: "auto"
  auto_scroll: true
```

## Project Structure

```
omarchy-notes/
├── src/omarchy_notes/
│   ├── core/              # Configuration and session management
│   ├── audio/             # Audio capture and mixing
│   ├── transcription/     # faster-whisper integration
│   ├── generation/        # llama.cpp note generation
│   ├── storage/           # SQLite database with FTS5
│   ├── mcp/               # MCP server for agents
│   └── gui/               # GTK4 user interface
├── config/                # Default configuration
├── models/                # AI models (downloaded on first run)
└── data/                  # Runtime data (database, logs)
```

## Implementation Status

- [x] **Phase 1**: Foundation (audio capture, transcription, storage) - COMPLETE
- [x] **Phase 2**: Core features (dual audio, note generation, events) - COMPLETE
- [x] **Phase 3**: MCP server (agent integration with Claude Code) - COMPLETE
- [x] **Phase 4**: GTK4 GUI (graphical interface) - COMPLETE

All core functionality implemented and ready to use!

## License

MIT
