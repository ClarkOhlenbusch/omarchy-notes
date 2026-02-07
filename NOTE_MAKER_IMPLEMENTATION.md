# Note Maker Implementation Summary

## Overview

This document summarizes the implementation of the **Note Maker** feature for Omarchy Notes - a lightweight, local LLM-powered system that converts meeting transcripts into structured notes, inspired by Hyprnote and Granola.

## What Was Implemented

### 1. Template System (`src/omarchy_notes/generation/templates.py`)

A flexible template system for different meeting types:

- **YAML-based templates** with frontmatter and sections
- **5 built-in templates**:
  - `general` - Default for general meetings
  - `daily-standup` - Engineering standups
  - `customer-interview` - Customer discovery
  - `one-on-one` - 1:1 meetings
  - `brainstorming` - Ideation sessions

Each template defines:
- System prompt for the LLM
- Sections with specific prompts
- Output format

**Example note format**:
```markdown
# Meeting Title

## Summary
Brief overview of the discussion.

## Key Points
- Important point 1
- Important point 2

## Action Items
- [Task] - [Owner]

## Decisions Made
1. Decision one

## Open Questions
- Question to follow up
```

### 2. Model Manager (`src/omarchy_notes/generation/model_manager.py`)

Manages downloading and tracking of local LLM models:

**Recommended Models with 128K Context Window**:

| Model | Size | Context | Best For |
|-------|------|---------|----------|
| **Gemma 3 4B** | ~3.3 GB | 128K tokens | Best quality |
| **Llama 3.2 3B** | ~2.0 GB | 128K tokens | Fastest inference |
| **Phi-4 Mini** | ~2.5 GB | 128K tokens | Excellent reasoning |
| **Qwen 2.5 3B** | ~2.0 GB | 128K tokens | Balanced option |
| **Qwen 2.5 7B** | ~4.5 GB | 128K tokens | Higher quality |

**Context Capacity**:
- 30 min meeting: ~7,500 tokens
- 1 hour meeting: ~15,000 tokens
- 2 hour meeting: ~30,000 tokens
- All fit comfortably in 128K context

### 3. Note Generator V2 (`src/omarchy_notes/generation/engine_v2.py`)

Enhanced generation engine:

- **128K context window support** (configurable)
- **Template-based generation** with structured output
- **Intelligent transcript truncation** if context is exceeded
- **Section parsing** from LLM output
- **Streaming/incremental generation** support

Key improvements over v1:
- Lower temperature (0.3) for more structured output
- Larger max_tokens (2000) for complete notes
- Automatic section parsing
- Token counting and budget management

### 4. CLI Commands

New commands added:

```bash
# Model management
omarchy-notes models list              # List available and downloaded models
omarchy-notes models download <id>     # Download a model
omarchy-notes models recommend         # Show recommended model for your system

# Template management
omarchy-notes templates list           # List available templates
omarchy-notes templates show <id>      # Show template details

# Note generation
omarchy-notes generate-notes <session> # Generate notes for a session
omarchy-notes generate-notes <session> --template daily-standup
```

### 5. Configuration Updates

Updated `config/default.yaml`:

```yaml
generation:
  # Recommended models
  model_path: "~/.local/share/omarchy-notes/models/gemma-3-4b-it-Q4_K_M.gguf"
  
  # 32K or 128K context (32K safer for most systems)
  n_ctx: 32768
  
  # Lower temperature for structured output
  temperature: 0.3
  max_tokens: 2000
  
  # Template settings
  default_template: "general"
  templates_dir: "~/.config/omarchy-notes/templates"
```

## Usage

### Quick Start

1. **Download a model**:
   ```bash
   omarchy-notes models download gemma-3-4b
   # or for faster download:
   omarchy-notes models download llama-3.2-3b
   ```

2. **Record a meeting**:
   ```bash
   omarchy-notes record "Team Standup"
   ```

3. **Generate notes**:
   ```bash
   omarchy-notes generate-notes 1 --template daily-standup
   ```

### Using Different Templates

```bash
# General meeting
omarchy-notes generate-notes 1 --template general

# Customer interview
omarchy-notes generate-notes 2 --template customer-interview

# 1:1 meeting
omarchy-notes generate-notes 3 --template one-on-one
```

### View Available Templates

```bash
omarchy-notes templates list
omarchy-notes templates show daily-standup
```

## Architecture

```
┌─────────────────┐
│   Transcript    │
│    Buffer       │
└────────┬────────┘
         │
         ▼
┌─────────────────┐     ┌─────────────────┐
│  Template Mgr   │────▶│  Build Prompt   │
│  (sections)     │     │  with template  │
└─────────────────┘     └────────┬────────┘
                                 │
                                 ▼
┌─────────────────┐     ┌─────────────────┐
│  Parse Output   │◀────│   Local LLM     │
│  (sections)     │     │   (128K ctx)    │
└────────┬────────┘     └─────────────────┘
         │
         ▼
┌─────────────────┐
│ Format Markdown │
│    Notes        │
└─────────────────┘
```

## Memory Requirements

| Model | Context | RAM Needed |
|-------|---------|------------|
| Gemma 3 4B | 32K | ~6 GB |
| Gemma 3 4B | 128K | ~19 GB |
| Llama 3.2 3B | 32K | ~4 GB |
| Llama 3.2 3B | 128K | ~12 GB |

For most users, 32K context is sufficient (supports ~2 hour meetings).

## Comparison with Existing System

| Feature | Old (v1) | New (v2) |
|---------|----------|----------|
| Model | Mistral 7B | Gemma 3 4B / Llama 3.2 3B |
| Context | 4K tokens | Up to 128K tokens |
| Output | Plain text | Structured markdown |
| Templates | None | 5+ built-in |
| Sections | Single | Multiple (Summary, Action Items, etc.) |
| Size | ~4GB | ~2-3.5GB |
| Temperature | 0.7 | 0.3 (more focused) |

## Future Enhancements

Potential improvements:

1. **Live note streaming** - Generate notes incrementally during recording
2. **Custom templates** - User-defined templates via CLI
3. **Template editor** - GUI for creating/editing templates
4. **Obsidian export** - Direct export to Obsidian format
5. **Note chat** - Ask questions about generated notes
6. **Speaker diarization** - Attribute notes to speakers
7. **Hybrid summarization** - Combine with user memos like Granola

## Files Added/Modified

### New Files
- `config/templates/general.yaml`
- `config/templates/daily-standup.yaml`
- `config/templates/customer-interview.yaml`
- `config/templates/one-on-one.yaml`
- `config/templates/brainstorming.yaml`
- `src/omarchy_notes/generation/templates.py`
- `src/omarchy_notes/generation/model_manager.py`
- `src/omarchy_notes/generation/engine_v2.py`
- `NOTE_MAKER_DESIGN.md`
- `NOTE_MAKER_IMPLEMENTATION.md`

### Modified Files
- `src/omarchy_notes/generation/__init__.py`
- `src/omarchy_notes/generation/engine.py` (legacy, kept for compatibility)
- `src/omarchy_notes/core/config.py`
- `src/omarchy_notes/__main__.py`
- `config/default.yaml`

## Testing

Verify the implementation:

```bash
# Check imports
python -c "from omarchy_notes.generation import *; print('OK')"

# List models and templates
omarchy-notes models list
omarchy-notes templates list

# Test with mock data (after downloading a model)
omarchy-notes record "Test"
omarchy-notes generate-notes 1
```

## References

- **Hyprnote**: https://github.com/fastrepl/hyprnote - Open source inspiration
- **Granola**: https://www.granola.ai/ - Closed source inspiration
- **Gemma 3**: https://ai.google.dev/gemma/docs/core
- **Llama 3.2**: https://ai.meta.com/blog/llama-3-2-connect-2024-vision-edge-mobile-devices/
