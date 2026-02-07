# Installation Guide

## System Requirements

- Arch Linux (or Arch-based distribution)
- Python 3.10 or higher
- PipeWire or PulseAudio
- GTK4 and libadwaita

## Installation Steps

### 1. Install System Dependencies

```bash
sudo pacman -S python python-pip python-gobject gtk4 libadwaita \
               portaudio pipewire pipewire-pulse sqlite ffmpeg
```

### 2. Clone or Extract Repository

```bash
cd ~/Work/Notes
# Repository should be at: ~/Work/Notes/omarchy-notes/
```

### 3. Install Python Package

**Note**: Arch Linux uses PEP 668 to protect system Python. We use a virtual environment.

```bash
cd omarchy-notes

# Create virtual environment
python -m venv venv

# Activate it
source venv/bin/activate

# Install package
pip install -e .

# Deactivate (optional)
deactivate
```

Or simply run the setup script which does this automatically:
```bash
./setup.sh
```

### 4. Verify Installation

```bash
omarchy-notes --help
```

You should see the CLI help message.

### 5. Optional: Install AI Models

**Transcription Model (faster-whisper):**

The medium.en model (~1.5GB) will be downloaded automatically on first use. No action needed.

**Note Generation Model (llama.cpp):**

Download a quantized model (optional, for Phase 2):

```bash
# Create models directory
mkdir -p ~/.local/share/omarchy-notes/models/llama

# Download Mistral 7B Instruct Q4_K_M (recommended, ~4GB)
cd ~/.local/share/omarchy-notes/models/llama
wget https://huggingface.co/TheBloke/Mistral-7B-Instruct-v0.2-GGUF/resolve/main/mistral-7b-instruct-v0.2.Q4_K_M.gguf
mv mistral-7b-instruct-v0.2.Q4_K_M.gguf mistral-7b-instruct.Q4_K_M.gguf
```

Alternative models:
- Smaller/faster: Q4_K_S (~3.5GB)
- Better quality: Q5_K_M (~5GB)

### 6. Configuration

The default configuration works out of the box. To customize:

```bash
mkdir -p ~/.config/omarchy-notes
cp config/default.yaml ~/.config/omarchy-notes/config.yaml
# Edit config.yaml as needed
```

## Usage

### CLI Mode

**List audio devices:**
```bash
omarchy-notes record "test" --list-devices
```

**Start recording:**
```bash
omarchy-notes record "Team Meeting"
```

**List sessions:**
```bash
omarchy-notes list
```

**View session:**
```bash
omarchy-notes show 1
```

**Search:**
```bash
omarchy-notes search "project timeline"
```

### GUI Mode

**Launch GUI:**
```bash
./omarchy-notes-gui
```

Or:
```bash
python -m omarchy_notes.gui.app
```

### MCP Server (Agent Integration)

**Add to Claude Code config:**

Edit `~/.config/claude/claude_desktop_config.json` or use Claude Code's MCP settings:

```json
{
  "mcpServers": {
    "omarchy-notes": {
      "command": "python",
      "args": [
        "/home/clark/Work/Notes/omarchy-notes/mcp-server/run_server.py"
      ]
    }
  }
}
```

Then in Claude Code:
```
"Search my meeting notes for discussions about authentication"
"What are we talking about in the current meeting?"
```

## Troubleshooting

### Audio Issues

**No audio devices found:**
```bash
# List devices
omarchy-notes record "test" --list-devices

# Verify PipeWire is running
systemctl --user status pipewire pipewire-pulse
```

**System audio not captured:**
- Ensure you have a monitor device (e.g., "Monitor of ...")
- Check PipeWire configuration
- The app will fallback to mic-only if system audio unavailable

### Transcription Issues

**Model download fails:**
```bash
# Manually set cache directory
export HF_HOME=~/.cache/huggingface
```

**Slow transcription:**
- Use a smaller model: `medium.en` → `small.en` → `base.en`
- Reduce chunk duration in config
- Disable VAD if CPU-constrained

### GUI Issues

**GUI won't start:**
```bash
# Verify GTK4 installation
python -c "import gi; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk; print(Gtk.MAJOR_VERSION)"
```

**Blank window:**
- Check log output for errors
- Try running with `--log-level DEBUG`

## Development

**Install dev dependencies:**
```bash
pip install -e ".[dev]"
```

**Run tests:**
```bash
pytest
```

**Format code:**
```bash
black src/
ruff check src/
```

## Uninstallation

```bash
pip uninstall omarchy-notes
rm -rf ~/.local/share/omarchy-notes
rm -rf ~/.config/omarchy-notes
```
