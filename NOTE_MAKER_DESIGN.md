# Note Maker Design Document

Based on research into Hyprnote (open source) and Granola (closed source), this document outlines the design for a lightweight, local note generation system.

## Research Summary

### Hyprnote (Open Source) Approach
- **GitHub**: https://github.com/fastrepl/hyprnote
- **Templates**: YAML frontmatter + Markdown sections
- **Format**: Structured sections with specific prompts per meeting type
- **Key Features**:
  - Template-driven note generation
  - Sections like: Summary, Action Items, Decisions, Key Points
  - Multiple meeting types: Daily Standup, Board Meeting, Customer Discovery, etc.
  - Runs locally via Ollama or LM Studio

### Granola (Closed Source) Approach
- Combines raw user memos with transcript context
- AI-enhanced notes that reference transcript sections
- Customizable templates for different meeting types
- Clean, structured output with source references

## Note Format Structure

Based on both tools and best practices, notes should follow this structure:

```markdown
# Meeting Title
**Date**: YYYY-MM-DD  
**Duration**: XX minutes  
**Participants**: Name, Name, Name

## Summary
Brief overview (2-4 sentences) of what was discussed.

## Key Points
- Important decision or agreement
- Critical information shared
- Key finding or insight

## Action Items
| Task | Owner | Due Date |
|------|-------|----------|
| Complete something | John | 2026-02-10 |
| Review document | Jane | 2026-02-08 |

## Decisions Made
1. Decision one with brief context
2. Decision two with brief context

## Open Questions
- Question that needs follow-up
- Unclear item to resolve

## Raw Notes (Optional)
Any additional notes or context.
```

## Recommended Lightweight Models (128K Context)

### Primary Recommendations

#### 1. **Google Gemma 3 4B** (Recommended)
- **Size**: ~3.3 GB (Q4_K_M quantized)
- **Context**: 128K tokens (~96K words, ~200 pages)
- **Best For**: High quality summaries, structured output
- **Speed**: Fast on CPU, excellent for real-time use
- **Download**: https://huggingface.co/google/gemma-3-4b-it
- **GGUF**: https://huggingface.co/bartowski/gemma-3-4b-it-GGUF

#### 2. **Meta Llama 3.2 3B**
- **Size**: ~2 GB (Q4_K_M quantized)
- **Context**: 128K tokens
- **Best For**: Fastest inference, good for real-time generation
- **Speed**: Very fast on CPU
- **Download**: https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct
- **GGUF**: https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF

#### 3. **Microsoft Phi-4 Mini (3.8B)**
- **Size**: ~2.5 GB (Q4_K_M quantized)
- **Context**: 128K tokens
- **Best For**: Reasoning tasks, instruction following
- **Download**: https://huggingface.co/microsoft/Phi-4-mini-instruct
- **GGUF**: https://huggingface.co/bartowski/Phi-4-mini-instruct-GGUF

#### 4. **Alibaba Qwen 2.5 7B**
- **Size**: ~4.5 GB (Q4_K_M quantized)
- **Context**: 128K tokens
- **Best For**: Higher quality at the cost of speed
- **Download**: https://huggingface.co/Qwen/Qwen2.5-7B-Instruct
- **GGUF**: https://huggingface.co/bartowski/Qwen2.5-7B-Instruct-GGUF

### Context Window Analysis

| Meeting Duration | Estimated Tokens | Fits in 128K? |
|-----------------|------------------|---------------|
| 30 minutes      | ~7,500 tokens    | ✓ Yes (17x)   |
| 1 hour          | ~15,000 tokens   | ✓ Yes (8.5x)  |
| 2 hours         | ~30,000 tokens   | ✓ Yes (4x)    |
| 4 hours         | ~60,000 tokens   | ✓ Yes (2x)    |

*Token estimate: ~4 chars/token, ~125 words/minute speaking rate*

## Implementation Architecture

### 1. Template System

Templates define the structure and prompts for different meeting types:

```yaml
# templates/daily-standup.yaml
name: "Daily Standup"
category: "Engineering"
description: "Quick daily sync to share progress and blockers"
sections:
  - id: "summary"
    title: "Summary"
    prompt: "Summarize this standup in 2-3 sentences"
  
  - id: "accomplishments"
    title: "Yesterday's Accomplishments"
    prompt: "List what each person completed yesterday"
  
  - id: "plans"
    title: "Today's Plan"
    prompt: "List what each person is working on today"
  
  - id: "blockers"
    title: "Blockers"
    prompt: "List any obstacles or help needed"
  
  - id: "action_items"
    title: "Action Items"
    prompt: "Extract any tasks, deadlines, or commitments mentioned"
```

### 2. Note Generation Pipeline

```
Transcript → Chunking → Context Assembly → LLM Generation → Structured Output → Storage
```

1. **Transcript Buffer**: Accumulate transcript segments
2. **Chunking**: If transcript exceeds context window, chunk intelligently
3. **Context Assembly**: Build prompt with template + transcript
4. **LLM Generation**: Generate structured notes using local model
5. **Parsing**: Extract structured sections from LLM output
6. **Storage**: Save to database with references to source transcript

### 3. Generation Modes

- **Real-time**: Generate incremental notes every N minutes
- **On-demand**: User triggers note generation
- **Post-meeting**: Full meeting summary after session ends
- **Streaming**: Live note updates as meeting progresses

### 4. Prompt Engineering

System prompt structure:

```
You are an expert meeting note-taker. Create structured notes from the transcript below.

MEETING TYPE: {template_name}

INSTRUCTIONS:
{template_instructions}

FORMAT:
- Use clear, concise language
- Extract specific facts, numbers, and dates
- Identify action items with owners
- Note decisions made
- Flag open questions

TRANSCRIPT:
{transcript_text}

Generate notes following the template structure above.
```

## Configuration Updates

### New config/default.yaml options:

```yaml
generation:
  # Model selection
  model_provider: "llama_cpp"  # or "ollama"
  model_path: "~/.local/share/omarchy-notes/models/gemma-3-4b-it-Q4_K_M.gguf"
  
  # Context window (128K for modern models)
  n_ctx: 131072
  
  # Threading
  n_threads: 4
  n_gpu_layers: 0
  
  # Generation parameters
  temperature: 0.3  # Lower for more structured output
  max_tokens: 2000
  
  # Trigger settings
  auto_generate: true
  time_interval: 180    # Every 3 minutes
  silence_duration: 30  # After 30s silence
  
  # Template settings
  default_template: "general"
  templates_dir: "~/.config/omarchy-notes/templates"
  
  # Output format
  output_format: "markdown"  # or "json", "structured"
  include_source_refs: true  # Reference transcript timestamps

# New section for Ollama support
ollama:
  enabled: false
  host: "http://localhost:11434"
  model: "gemma3:4b"
```

## Storage Schema Updates

New fields for the `notes` table:

```sql
ALTER TABLE notes ADD COLUMN template_id TEXT;
ALTER TABLE notes ADD COLUMN format_version INTEGER DEFAULT 1;
ALTER TABLE notes ADD COLUMN sections TEXT;  -- JSON: {section_id: content}
ALTER TABLE notes ADD COLUMN source_segments TEXT;  -- JSON: [segment_ids]
```

## Installation Script Updates

Add model download options:

```bash
# Download recommended models
omarchy-notes download-model gemma-3-4b  # ~3.3GB
omarchy-notes download-model llama-3.2-3b  # ~2GB
omarchy-notes download-model phi-4-mini  # ~2.5GB
```

## Usage Examples

### CLI Usage

```bash
# Record with specific template
omarchy-notes record "Team Standup" --template daily-standup

# Generate notes on-demand during meeting
omarchy-notes generate-notes --session 1

# View notes
omarchy-notes show 1 --notes

# Export notes
omarchy-notes export 1 --format markdown --output notes.md
```

### GUI Usage

- Template selector dropdown before/during recording
- Live notes panel showing generated notes
- Editable notes with AI enhancement
- Export to Markdown, PDF, or copy to clipboard

## Performance Considerations

### Model Loading
- Lazy load model on first generation request
- Keep model in memory during active session
- Unload after N minutes of inactivity

### Context Management
- For 128K context with Gemma 3 4B: ~19GB RAM needed for full context
- Use 32K context for 4-6GB RAM systems
- Implement sliding window for very long meetings

### Generation Frequency
- Don't generate too frequently (CPU intensive)
- Batch transcript updates
- Use silence detection as primary trigger

## Comparison with Existing System

| Feature | Current | Proposed |
|---------|---------|----------|
| Model | Mistral 7B | Gemma 3 4B / Llama 3.2 3B |
| Context | 4K tokens | 128K tokens |
| Output | Simple text | Structured markdown |
| Templates | None | Multiple meeting types |
| Format | Plain text | Rich sections |
| References | None | Transcript timestamps |
| Size | ~4GB | ~2-3.5GB |

## Next Steps

1. **Implement template system** with YAML-based templates
2. **Add model manager** for downloading recommended models
3. **Update generation engine** to support structured output
4. **Add Ollama support** as alternative backend
5. **Create default templates** (General, Standup, Interview, etc.)
6. **Update GUI** with template selector and live notes view
