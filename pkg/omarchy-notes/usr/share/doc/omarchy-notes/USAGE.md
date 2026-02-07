# Usage Guide

## Overview

Omarchy Notes provides three interfaces:
1. **CLI** - Command-line interface for recording and querying
2. **GUI** - GTK4 graphical interface for visual recording
3. **MCP** - Agent integration for AI assistants like Claude Code

## CLI Usage

### Recording Sessions

**Start a new recording:**
```bash
omarchy-notes record "Team Standup"
```

The application will:
- Open your microphone (and system audio if available)
- Start transcribing in real-time
- Display live transcript with timestamps
- Save everything to the database

**Stop recording:**
- Press `Ctrl+C` to stop
- The session will be marked as completed

**List audio devices:**
```bash
omarchy-notes record "test" --list-devices
```

**Use specific device:**
```bash
omarchy-notes record "Meeting" --device 2
```

### Managing Sessions

**List all sessions:**
```bash
omarchy-notes list
```

**List only completed sessions:**
```bash
omarchy-notes list --status completed
```

**Show specific session:**
```bash
omarchy-notes show 1
```

This displays:
- Session metadata
- Complete transcript with timestamps
- Generated notes (if available)

### Searching

**Search transcripts and notes:**
```bash
omarchy-notes search "authentication"
omarchy-notes search "deadline OR milestone"
omarchy-notes search "project AND timeline"
```

Uses SQLite FTS5 syntax:
- `word1 word2` - Both words (AND)
- `word1 OR word2` - Either word
- `"exact phrase"` - Exact match
- `word*` - Prefix match

## GUI Usage

### Starting the GUI

```bash
./omarchy-notes-gui
```

Or:
```bash
python -m omarchy_notes.gui.app
```

### Recording Workflow

1. **Start Recording**
   - Click "Record" button
   - Enter session title
   - Click "Start"

2. **During Recording**
   - Left pane: Live transcript with timestamps
   - Right pane: Generated notes (if enabled)
   - Timer shows elapsed time
   - Speak into microphone

3. **Pause/Resume**
   - Click "Pause" to temporarily stop
   - Click "Resume" to continue

4. **Stop Recording**
   - Click "Stop" to end session
   - Session saved automatically

### Features

- **Auto-scroll**: Transcript automatically scrolls to latest
- **Real-time display**: See transcription as you speak
- **Status indicators**: Visual feedback for recording state

## MCP Server Usage

### Setup

1. **Add to Claude Code:**

Edit `~/.config/claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "omarchy-notes": {
      "command": "python",
      "args": ["/home/clark/Work/Notes/omarchy-notes/mcp-server/run_server.py"]
    }
  }
}
```

2. **Restart Claude Code**

3. **Verify connection:**
```
In Claude Code: "List my recent meetings"
```

### Available Tools

**1. get_live_transcript**
- Get real-time transcript of active recording
- Example: "What are we discussing right now?"

**2. search_meetings**
- Full-text search across all sessions
- Example: "Search my notes for authentication discussions"

**3. get_meeting_details**
- Get complete details of a specific session
- Example: "Show me session 5 in detail"

**4. list_sessions**
- List recent sessions
- Example: "List my last 10 meetings"

**5. update_session**
- Update session metadata
- Example: "Rename session 3 to 'Q1 Planning'"

**6. generate_meeting_notes**
- Trigger note generation (requires LLM model)
- Example: "Generate a summary for session 2"

### Example Queries

```
"What did we discuss in today's standup?"
"Search all my meetings for mentions of the API redesign"
"What action items came up in session 7?"
"List all my meetings from this week"
"What am I currently recording?"
"Find all discussions about database migration"
```

## Configuration

### Config File Location

`~/.config/omarchy-notes/config.yaml`

### Key Settings

**Audio:**
```yaml
audio:
  sample_rate: 48000
  system_volume: 0.6  # System audio level (0.0-1.0)
  mic_volume: 0.8     # Microphone level (0.0-1.0)
```

**Transcription:**
```yaml
transcription:
  model: "medium.en"      # Accuracy vs speed
  vad_enabled: true       # Skip silent segments
  chunk_duration: 10      # Seconds per chunk
```

**Note Generation:**
```yaml
generation:
  auto_generate: true     # Auto-generate notes
  time_interval: 300      # Every 5 minutes
  silence_duration: 60    # After 60s silence
```

### Model Selection

**Transcription Models:**
- `tiny.en` - Fastest, least accurate (~75MB)
- `base.en` - Fast, decent quality (~150MB)
- `small.en` - Balanced (~500MB)
- `medium.en` - Recommended (~1.5GB)
- `large` - Best quality, slowest (~3GB)

**Generation Models:**
- Mistral 7B Q4_K_M - Recommended balance (~4GB)
- Mistral 7B Q5_K_M - Better quality (~5GB)
- Llama 2 7B variants - Alternative option

## Advanced Usage

### Dual Audio Sources

The app automatically captures:
- **Microphone**: Your voice
- **System audio**: Computer speakers/apps

Both are mixed in real-time with configurable volumes.

**If system audio fails:**
- App falls back to mic-only
- Check PipeWire monitor devices
- Adjust `system_volume` in config

### Custom Audio Devices

**Find device names:**
```bash
omarchy-notes record "test" --list-devices
```

**Set in config:**
```yaml
audio:
  mic_device_name: "USB Microphone"
  system_device_name: "Monitor of Built-in Audio"
```

### Transcription Optimization

**For faster transcription:**
- Use smaller model (`small.en` or `base.en`)
- Reduce `chunk_duration` to 5 seconds
- Increase `vad_threshold` to skip more silence

**For better accuracy:**
- Use `medium.en` or `large`
- Disable VAD for noisy environments
- Increase overlap_duration for better continuity

### Database Location

**Default:** `~/.local/share/omarchy-notes/notes.db`

**To backup:**
```bash
cp ~/.local/share/omarchy-notes/notes.db ~/backup/notes-$(date +%Y%m%d).db
```

**To query directly:**
```bash
sqlite3 ~/.local/share/omarchy-notes/notes.db
```

### Batch Operations

**Export all transcripts:**
```bash
sqlite3 ~/.local/share/omarchy-notes/notes.db \
  "SELECT s.title, t.text FROM transcripts t JOIN sessions s ON t.session_id = s.id" \
  > all-transcripts.txt
```

**Delete old sessions:**
```bash
# Through Python
python -c "
from omarchy_notes.storage import Database
from pathlib import Path
db = Database(Path.home() / '.local/share/omarchy-notes/notes.db')
db.connect()
# Custom cleanup query here
"
```

## Tips and Best Practices

### Recording Tips

1. **Clear title**: Use descriptive session titles
2. **Test audio**: Run a quick test before important meetings
3. **Check levels**: Ensure mic isn't too loud/quiet
4. **Minimize noise**: Reduce background noise for better transcription

### Organization

1. **Regular exports**: Backup database periodically
2. **Tag sessions**: Use metadata field for tags
3. **Search syntax**: Learn FTS5 syntax for better searches
4. **Review notes**: Check auto-generated notes for accuracy

### Performance

1. **Model selection**: Balance accuracy vs speed
2. **GPU acceleration**: Set `n_gpu_layers > 0` if you have GPU
3. **Chunk size**: Adjust for your CPU capabilities
4. **VAD tuning**: Fine-tune threshold for your environment

## Troubleshooting

See INSTALL.md for common issues and solutions.

### Quick Checks

**Test recording:**
```bash
omarchy-notes record "test" --list-devices
# Verify devices listed
omarchy-notes record "audio test"
# Speak for 10 seconds, then Ctrl+C
omarchy-notes show 1
# Verify transcript appears
```

**Test MCP:**
```bash
# In Claude Code:
"List my recent meetings"
# Should return results
```

**Check logs:**
```bash
omarchy-notes record "test" --log-level DEBUG
```
