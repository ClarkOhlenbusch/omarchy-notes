# Changelog

All notable changes to Omarchy Notes are documented in this file.

## [0.1.0] - 2026-02-07

### Added - Initial Release

#### Phase 1: Foundation
- Configuration management system with YAML support
- SQLite database with FTS5 full-text search
- Pydantic models for type safety
- Audio capture using PyAudio
- Real-time transcription with faster-whisper
- CLI interface with rich output
- Session management (create, list, view)
- Full-text search across transcripts
- Database schema with cascade deletes
- Automatic model downloading

**CLI Commands:**
- `omarchy-notes record <title>` - Start recording
- `omarchy-notes list` - List sessions
- `omarchy-notes show <id>` - Show session details
- `omarchy-notes search <query>` - Search transcripts

#### Phase 2: Core Features
- Dual-source audio mixer (microphone + system audio)
- Software audio mixing with configurable volumes
- Event bus for component communication
- Session manager with lifecycle support
- Note generation engine using llama.cpp
- Automatic generation triggers:
  - Time-based (every N seconds)
  - Silence-based (after N seconds of silence)
- Background note generation
- Multiple prompt templates (summary, action items, key points)
- Voice Activity Detection (VAD) integration
- Audio buffer with overlap support

#### Phase 3: MCP Server
- MCP server implementation
- Standard MCP protocol support
- Stdio-based communication

**MCP Tools:**
- `get_live_transcript` - Get real-time transcript
- `search_meetings` - Full-text search
- `get_meeting_details` - Get session details
- `list_sessions` - List recent sessions
- `update_session` - Update metadata
- `generate_meeting_notes` - Trigger note generation

**Integration:**
- Claude Code support
- MCP configuration examples
- Server deployment scripts

#### Phase 4: GTK4 GUI
- GTK4 application with libadwaita
- Main application window
- Recording controls (record/pause/stop)
- Live transcript viewer with auto-scroll
- Notes display panel
- Timer display
- Session title dialog
- Status indicators
- Wayland support
- Dark/light theme support

### Documentation
- README.md - Project overview
- INSTALL.md - Installation guide
- USAGE.md - Comprehensive usage guide
- QUICKSTART.md - Quick start guide
- MCP_SETUP.md - MCP integration guide
- PROJECT_SUMMARY.md - Implementation summary
- FILES.md - File listing
- CHANGELOG.md - This file

### Configuration
- Default YAML configuration
- User configuration override support
- Environment-aware paths
- Model path configuration
- Audio device configuration
- Transcription settings
- Generation settings
- GUI preferences

### Testing
- Unit tests for core functionality
- Database tests
- FTS5 search tests
- Session lifecycle tests
- Configuration tests

### Scripts
- setup.sh - Automated installation
- omarchy-notes-gui - GUI launcher
- run_server.py - MCP server

### Features

**Audio Processing:**
- Single and dual-source capture
- Volume mixing
- Ring buffer
- PyAudio integration
- PipeWire/PulseAudio support

**Transcription:**
- Real-time processing
- Multiple model sizes (tiny to large)
- Voice Activity Detection
- Chunk-based processing with overlap
- Automatic model caching
- Language support (configurable)

**Storage:**
- SQLite database
- FTS5 full-text search with BM25 ranking
- Timestamped segments
- Session metadata (JSON)
- Cascade deletes
- Efficient queries

**Note Generation:**
- llama.cpp integration
- Quantized model support (Q4_K_M, Q5_K_M)
- Multiple prompt templates
- Background generation
- Configurable parameters
- GPU acceleration support

**Search:**
- FTS5 full-text search
- Boolean operators (AND, OR)
- Phrase search
- Prefix matching
- Ranked results

**Privacy:**
- 100% local processing
- No external API calls
- Local model storage
- No telemetry

### Technical Details

**Architecture:**
- Modular design
- Event-driven communication
- Thread-safe operations
- Async transcription
- Database connection management

**Performance:**
- int8 quantization for Whisper
- VAD to skip silence
- Chunked processing
- Background generation
- Lazy loading

**Compatibility:**
- Arch Linux (primary)
- Arch-based distributions
- Python 3.10+
- GTK4
- Wayland/X11

### Dependencies

**System:**
- python (3.10+)
- python-gobject
- gtk4
- libadwaita
- portaudio
- pipewire/pulseaudio
- sqlite
- ffmpeg

**Python:**
- pyaudio (0.2.13+)
- faster-whisper (0.10.0+)
- llama-cpp-python (0.2.0+)
- mcp (0.9.0+)
- PyGObject (3.46.0+)
- aiosqlite (0.19.0+)
- pydantic (2.5.0+)
- PyYAML (6.0+)
- click (8.1.0+)
- rich (13.7.0+)
- loguru (0.7.2+)
- numpy (1.24.0+)

### Known Issues
- None in initial release

### Known Limitations
- Desktop Linux only
- English transcription by default (configurable)
- CPU-based by default (GPU optional)
- Local processing only

## Future Enhancements

### Planned Features
- Additional transcription languages
- Speaker diarization
- Export formats (PDF, Markdown)
- Tagging system
- Search filters
- Bookmarks/highlights
- Real-time collaboration (optional)
- Cloud sync (optional)
- Mobile companion app

### Performance Improvements
- GPU acceleration for transcription
- Model quantization optimization
- Streaming database writes
- Incremental FTS updates
- Memory optimization

### UI Enhancements
- Settings dialog in GUI
- Search interface in GUI
- Session history browser
- Note editing capabilities
- Custom themes
- Keyboard shortcuts
- Drag and drop

### Developer Features
- Plugin system
- Custom prompts
- API for external tools
- Webhooks
- Export API

## Version History

### [0.1.0] - 2026-02-07
- Initial release
- All 4 phases implemented
- Full documentation
- Complete test suite

---

## Versioning

This project uses [Semantic Versioning](https://semver.org/):
- MAJOR version for incompatible API changes
- MINOR version for added functionality (backwards compatible)
- PATCH version for backwards compatible bug fixes

## Contributing

Not currently accepting external contributions, but feedback is welcome via GitHub issues.

## License

MIT License - See LICENSE file for details
