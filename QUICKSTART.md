# Quick Start Guide

Get up and running with Omarchy Notes in 5 minutes.

## Installation (2 minutes)

```bash
cd ~/Work/Notes/omarchy-notes
./setup.sh
```

This will:
- Install system dependencies (requires sudo)
- Create Python virtual environment
- Install Python packages in venv
- Create default configuration
- Initialize data directories

**Note**: The setup uses a virtual environment (venv) to avoid conflicts with system Python packages. This is the recommended approach on modern Arch Linux.

## First Recording (2 minutes)

### Option 1: CLI

```bash
# Activate the virtual environment
source venv/bin/activate

# List your audio devices
omarchy-notes record "test" --list-devices

# Start recording
omarchy-notes record "My First Recording"

# Speak into your microphone for a few seconds
# Press Ctrl+C to stop

# View the transcript
omarchy-notes list
omarchy-notes show 1

# Deactivate when done
deactivate
```

Or without activating:
```bash
./venv/bin/omarchy-notes record "My First Recording"
```

### Option 2: GUI

```bash
# Launch the GUI
./omarchy-notes-gui

# Click "Record"
# Enter a title
# Click "Start"
# Speak into your microphone
# Watch the live transcript appear
# Click "Stop" when done
```

## Search Your Notes (1 minute)

```bash
# With venv activated
source venv/bin/activate
omarchy-notes search "hello"
omarchy-notes search "recording"

# Or without activating
./venv/bin/omarchy-notes search "hello"
```

## What's Next?

### Basic Usage
- Read [USAGE.md](USAGE.md) for detailed usage instructions
- Configure settings in `~/.config/omarchy-notes/config.yaml`
- Try different transcription models for accuracy vs speed

### Advanced Features

**Dual Audio Capture:**
- Automatically captures microphone + system audio
- Great for recording calls, presentations, etc.
- Configure volume levels in config file

**MCP Integration:**
- Connect to Claude Code or other AI agents
- Query your notes conversationally
- See [MCP_SETUP.md](MCP_SETUP.md) for setup

**Note Generation:**
- Download LLM model for automatic summaries
- See [INSTALL.md](INSTALL.md) for model download
- Enable auto-generation in config

## Troubleshooting

**No audio devices:**
```bash
# Verify PipeWire is running
systemctl --user status pipewire pipewire-pulse
```

**Slow transcription:**
```bash
# Use a smaller model
# Edit ~/.config/omarchy-notes/config.yaml
# Change: model: "small.en"
```

**GUI won't start:**
```bash
# Test GTK4 installation
python -c "import gi; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk"
```

For more help, see [INSTALL.md](INSTALL.md) troubleshooting section.

## Key Features

- **Real-time Transcription**: See text as you speak
- **Full-Text Search**: Find anything across all recordings
- **Local & Private**: All processing happens on your machine
- **Dual Audio**: Captures mic + system audio simultaneously
- **AI Integration**: Query notes through Claude Code via MCP
- **Auto Notes**: Generate summaries, action items, key points

## Directory Structure

```
~/.local/share/omarchy-notes/   # Data directory
  ├── notes.db                  # SQLite database
  └── models/                   # AI models
      ├── whisper/              # Transcription models (auto-downloaded)
      └── llama/                # Generation models (manual download)

~/.config/omarchy-notes/        # Configuration
  └── config.yaml               # User config
```

## Next Steps

1. **Record more sessions** - Build up your knowledge base
2. **Try different models** - Balance speed vs accuracy
3. **Set up MCP** - Enable AI agent queries
4. **Download LLM** - Enable note generation
5. **Customize config** - Tune for your hardware

Enjoy using Omarchy Notes!
