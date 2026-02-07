# Development Guide

Guide for developers who want to understand, modify, or extend Omarchy Notes.

## Architecture Overview

### High-Level Design

```
┌─────────────────────────────────────────────────────────────┐
│                        User Interface                        │
│  ┌─────────────────┐              ┌──────────────────────┐  │
│  │   CLI (Click)   │              │   GUI (GTK4)         │  │
│  └────────┬────────┘              └──────────┬───────────┘  │
│           │                                   │              │
│           └───────────────┬───────────────────┘              │
│                           │                                  │
│  ┌────────────────────────▼───────────────────────────────┐ │
│  │              Core Application Logic                     │ │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │ │
│  │  │   Session    │  │  Event Bus   │  │    Config    │ │ │
│  │  │   Manager    │  │              │  │              │ │ │
│  │  └──────────────┘  └──────────────┘  └──────────────┘ │ │
│  └─────────────────────────────────────────────────────────┘ │
│                                                               │
│  ┌────────────────┐  ┌────────────────┐  ┌────────────────┐│
│  │  Audio Capture │  │ Transcription  │  │  Generation    ││
│  │  (PyAudio)     │→ │(faster-whisper)│→ │  (llama.cpp)   ││
│  └────────────────┘  └────────────────┘  └────────────────┘│
│           │                   │                   │          │
│           └───────────────────┼───────────────────┘          │
│                               │                              │
│  ┌────────────────────────────▼───────────────────────────┐ │
│  │          Storage Layer (SQLite + FTS5)                  │ │
│  └─────────────────────────────────────────────────────────┘ │
│                                                               │
│  ┌─────────────────────────────────────────────────────────┐ │
│  │          MCP Server (Agent Integration)                 │ │
│  └─────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

### Component Interaction

1. **User starts recording** (CLI or GUI)
2. **Session Manager** creates new session in database
3. **Audio Capture** starts microphone/system audio
4. **Audio Buffer** accumulates chunks with overlap
5. **Transcription Engine** processes chunks asynchronously
6. **Event Bus** notifies components of new transcripts
7. **Database** stores segments with timestamps
8. **Generation Triggers** activate based on time/silence
9. **Note Generator** creates summaries/action items
10. **MCP Server** provides query interface for agents

## Module Details

### Core Module (`src/omarchy_notes/core/`)

**config.py**: Configuration management
- Loads YAML config files
- Provides defaults
- Validates with Pydantic
- Manages directory paths

**events.py**: Event bus for pub/sub
- Event types: SESSION_STARTED, TRANSCRIPT_ADDED, etc.
- Subscribe/publish pattern
- Decouples components

**session.py**: Session lifecycle management
- Creates/updates sessions
- Manages status (active/paused/completed)
- Tracks elapsed time
- Emits events

### Audio Module (`src/omarchy_notes/audio/`)

**capture.py**: Single-source audio capture
- PyAudio integration
- Microphone input
- Queue-based buffering
- Device detection

**mixer.py**: Dual-source audio mixer
- Two parallel streams (mic + system)
- Software mixing with volume control
- Synchronized capture
- Fallback to single source

### Transcription Module (`src/omarchy_notes/transcription/`)

**engine.py**: Real-time transcription
- faster-whisper integration
- Voice Activity Detection
- Chunk-based processing
- Async callback support
- Audio resampling (48kHz → 16kHz)

**AudioBuffer class**:
- Accumulates audio chunks
- 10-second windows with 2-second overlap
- Timestamp tracking
- Flush support

### Generation Module (`src/omarchy_notes/generation/`)

**engine.py**: LLM-based note generation
- llama.cpp Python bindings
- Multiple prompt templates
- Configurable parameters
- Background generation

**triggers.py**: Automatic generation triggers
- Time-based (every N seconds)
- Silence-based (after N seconds)
- Event-driven activation
- Thread-safe operation

### Storage Module (`src/omarchy_notes/storage/`)

**models.py**: Pydantic data models
- Session, TranscriptSegment, Note
- Type validation
- Enum for status/types

**schema.py**: SQLite database schema
- Tables: sessions, transcripts, notes
- FTS5 virtual tables for search
- Triggers for FTS sync
- Indexes for performance

**db.py**: Database operations
- Session CRUD
- Transcript storage
- Note storage
- FTS5 search
- Connection management

### MCP Module (`src/omarchy_notes/mcp/`)

**server.py**: MCP server implementation
- Standard MCP protocol
- Stdio communication
- Async operation

**tools.py**: MCP tool definitions
- 6 tools for agent queries
- Pydantic argument validation
- Database integration
- Result formatting

### GUI Module (`src/omarchy_notes/gui/`)

**app.py**: GTK4 application
- NotesApp: Main application class
- MainWindow: Application window
- Recording controls
- Live transcript view
- Timer display
- Event integration

## Data Flow

### Recording Flow

```
User clicks Record
  → SessionManager.start_session()
    → Database.create_session()
    → EventBus.emit(SESSION_STARTED)
  → AudioCapture.start()
    → PyAudio opens stream
    → Callback receives chunks
  → AudioBuffer.add(chunk)
    → Returns 10s chunk when ready
  → TranscriptionEngine.transcribe_async()
    → faster-whisper processes
    → Calls callback with segments
  → Database.add_transcript()
    → Saves to SQLite
    → FTS trigger updates search index
  → EventBus.emit(TRANSCRIPT_ADDED)
    → GUI updates display
    → Triggers check for generation
```

### Search Flow

```
User searches "authentication"
  → Database.search_transcripts(query)
    → FTS5 query: "SELECT ... WHERE transcripts_fts MATCH ?"
    → Returns ranked results
  → Display results with context
```

### MCP Flow

```
Claude Code: "What are we discussing?"
  → MCP client calls get_live_transcript
    → Server.call_tool("get_live_transcript")
      → Database.get_active_session()
      → Database.get_latest_transcripts()
      → Format as text
    → Return to client
  → Claude Code processes and responds
```

## Key Design Patterns

### 1. Event-Driven Architecture
```python
# Publisher
event_bus.emit(EventType.TRANSCRIPT_ADDED, {"text": "..."})

# Subscriber
def on_transcript(event):
    print(event.data["text"])

event_bus.subscribe(EventType.TRANSCRIPT_ADDED, on_transcript)
```

### 2. Configuration Pattern
```python
config = get_config()  # Singleton
config.audio.sample_rate  # Hierarchical
config.ensure_directories()  # Convenience methods
```

### 3. Async Processing
```python
# Transcription doesn't block
transcription.transcribe_async(audio, callback=on_result)

# Callback executed on completion
def on_result(segments):
    for seg in segments:
        save_to_db(seg)
```

### 4. Context Managers
```python
with AudioCapture() as capture:
    capture.start()
    # ... use capture
# Automatically cleaned up
```

### 5. Factory Pattern
```python
def create_server() -> Server:
    server = Server("omarchy-notes")
    register_tools(server)
    return server
```

## Database Schema

### Tables

**sessions**
- id (PK)
- title
- start_time
- end_time
- status (active/paused/completed)
- metadata (JSON)

**transcripts**
- id (PK)
- session_id (FK → sessions)
- start_time (relative seconds)
- end_time
- text
- confidence
- speaker

**notes**
- id (PK)
- session_id (FK → sessions)
- note_type (summary/action_items/key_points)
- content
- generated_at
- prompt_template
- metadata (JSON)

### FTS5 Tables

**transcripts_fts**
- Indexes: text, speaker
- Synced via triggers

**notes_fts**
- Indexes: content, note_type
- Synced via triggers

### Indexes
- sessions(status)
- sessions(start_time DESC)
- transcripts(session_id)
- transcripts(session_id, start_time)
- notes(session_id)
- notes(session_id, note_type)

## Adding New Features

### Adding a New CLI Command

1. Edit `src/omarchy_notes/__main__.py`
2. Add command function:
```python
@cli.command()
@click.argument("arg1")
@click.option("--option1", default="value")
def mycommand(arg1, option1):
    """Command description"""
    # Implementation
```

### Adding a New MCP Tool

1. Edit `src/omarchy_notes/mcp/tools.py`
2. Define argument model:
```python
class MyToolArgs(BaseModel):
    param1: str = Field(description="...")
```

3. Add to tool list:
```python
@server.list_tools()
async def list_tools():
    return [
        # ... existing tools
        Tool(
            name="my_tool",
            description="...",
            inputSchema=MyToolArgs.model_json_schema()
        )
    ]
```

4. Add handler:
```python
@server.call_tool()
async def call_tool(name: str, arguments: Dict):
    if name == "my_tool":
        args = MyToolArgs(**arguments)
        # Implementation
        return [TextContent(type="text", text="result")]
```

### Adding a New Note Type

1. Edit `src/omarchy_notes/storage/models.py`:
```python
class NoteType(str, Enum):
    SUMMARY = "summary"
    ACTION_ITEMS = "action_items"
    KEY_POINTS = "key_points"
    MY_TYPE = "my_type"  # Add this
```

2. Add generation method in `src/omarchy_notes/generation/engine.py`:
```python
def generate_my_type(self, transcript_text: str) -> str:
    prompt = f"""..."""
    return self.generate(prompt)
```

### Adding a GUI Widget

1. Create widget in `src/omarchy_notes/gui/widgets/`:
```python
class MyWidget(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        # Build widget
```

2. Add to main window in `src/omarchy_notes/gui/app.py`:
```python
self.my_widget = MyWidget()
content_box.append(self.my_widget)
```

### Adding a Configuration Option

1. Edit `src/omarchy_notes/core/config.py`:
```python
class MyConfig(BaseSettings):
    my_option: str = Field(default="value", description="...")

class Config(BaseSettings):
    my_section: MyConfig = Field(default_factory=MyConfig)
```

2. Update `config/default.yaml`:
```yaml
my_section:
  my_option: "value"
```

3. Use in code:
```python
config = get_config()
value = config.my_section.my_option
```

## Testing

### Running Tests
```bash
pytest tests/ -v
pytest tests/test_basic.py::test_config_defaults -v
```

### Writing Tests
```python
def test_my_feature():
    """Test description"""
    # Setup
    config = Config()

    # Execute
    result = some_function(config)

    # Assert
    assert result == expected
```

### Test Database
```python
with tempfile.TemporaryDirectory() as tmpdir:
    db = Database(Path(tmpdir) / "test.db")
    db.initialize()
    # ... test operations
    db.close()
```

## Debugging

### Enable Debug Logging
```bash
omarchy-notes record "test" --log-level DEBUG
```

### Debug Transcription
```python
# In engine.py, add:
logger.debug(f"Audio shape: {audio_data.shape}")
logger.debug(f"Audio energy: {np.mean(np.abs(audio_data))}")
```

### Debug Database
```bash
sqlite3 ~/.local/share/omarchy-notes/notes.db
> .tables
> SELECT * FROM sessions;
> .quit
```

### Debug MCP Server
```bash
# Run server directly
python mcp-server/run_server.py

# Will wait for stdio input
# Send MCP message manually or use test client
```

### Debug GUI
```bash
# Check GTK warnings
GTK_DEBUG=interactive python -m omarchy_notes.gui.app
```

## Performance Optimization

### Transcription Performance
- Use smaller model (small.en vs medium.en)
- Increase VAD threshold
- Reduce chunk_duration
- Use GPU if available

### Database Performance
- Use indexes for common queries
- Batch inserts for bulk operations
- Use FTS5 for search (not LIKE)
- Vacuum periodically

### Memory Usage
- Stream to database immediately
- Don't accumulate all transcripts in memory
- Use generators for large result sets
- Close connections when done

## Code Style

### Formatting
```bash
black src/
ruff check src/
```

### Conventions
- Type hints for all functions
- Docstrings for public APIs
- Descriptive variable names
- Keep functions focused
- Use Pydantic for validation

### Example Function
```python
def process_transcript(
    session_id: int,
    text: str,
    timestamp: float,
) -> TranscriptSegment:
    """Process and store a transcript segment.

    Args:
        session_id: Session identifier
        text: Transcript text
        timestamp: Time offset in seconds

    Returns:
        Stored transcript segment

    Raises:
        ValueError: If session_id invalid
    """
    # Implementation
```

## Common Tasks

### Adding Support for New Language
1. Edit config: change `transcription.model` to multilingual model
2. Set language parameter in transcription call
3. Update prompts for generation

### Changing Database Location
1. Edit config: `application.data_dir`
2. Or set environment variable
3. Restart application

### Adding Custom Prompts
1. Create prompt template in `generation/engine.py`
2. Add method like `generate_custom()`
3. Expose via CLI/GUI

### Integrating External Service
1. Add dependency to pyproject.toml
2. Create module in src/omarchy_notes/
3. Add configuration options
4. Integrate via events or direct calls

## Troubleshooting Development Issues

### Import Errors
```bash
# Reinstall in development mode
pip install -e .

# Or add to PYTHONPATH
export PYTHONPATH="${PYTHONPATH}:/path/to/omarchy-notes/src"
```

### Audio Not Working
```bash
# List devices
python -c "import pyaudio; pa = pyaudio.PyAudio(); [print(f'{i}: {pa.get_device_info_by_index(i)}') for i in range(pa.get_device_count())]"

# Check PipeWire
systemctl --user status pipewire pipewire-pulse
```

### Database Locked
```bash
# Check for other processes
lsof ~/.local/share/omarchy-notes/notes.db

# Or restart with fresh database
mv notes.db notes.db.backup
```

## Resources

### Documentation
- faster-whisper: https://github.com/guillaumekln/faster-whisper
- llama.cpp: https://github.com/ggerganov/llama.cpp
- MCP: https://modelcontextprotocol.io
- GTK4: https://docs.gtk.org/gtk4/
- SQLite FTS5: https://www.sqlite.org/fts5.html

### Tools
- PyAudio docs: https://people.csail.mit.edu/hubert/pyaudio/
- Pydantic: https://docs.pydantic.dev/
- Click: https://click.palletsprojects.com/

### Community
- Report issues: GitHub Issues
- Discussions: GitHub Discussions

## Contributing

Not currently accepting external contributions, but feedback and bug reports are welcome!

## Next Steps for Developers

1. Read through the codebase module by module
2. Run the tests to understand expected behavior
3. Try adding a small feature (e.g., new CLI option)
4. Experiment with different models
5. Profile performance with real workloads
6. Consider your specific use case and customize

Happy coding!
