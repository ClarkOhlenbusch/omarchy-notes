"""Regression tests for runtime resilience and normalization behavior."""

import tempfile
from pathlib import Path

from omarchy_notes.generation.templates import TemplateManager
from omarchy_notes.transcription.engine import TranscriptDeduplicator
from omarchy_notes.transcription.moonshine_engine import MoonshineTranscriptionEngine


def test_template_manager_has_fallback_general():
    with tempfile.TemporaryDirectory() as tmpdir:
        manager = TemplateManager(Path(tmpdir))
        assert manager.get_template("general") is not None


def test_transcript_deduplicator_suppresses_recent_repeats():
    deduper = TranscriptDeduplicator(duplicate_window_seconds=8.0)
    segments = [
        {"start": 0.0, "end": 2.0, "text": "Hello team welcome", "confidence": 0.9},
        {"start": 1.2, "end": 3.0, "text": "Hello team welcome", "confidence": 0.9},
        {"start": 2.1, "end": 4.0, "text": "Hello team welcome everyone", "confidence": 0.9},
        {"start": 11.5, "end": 13.0, "text": "Hello team welcome", "confidence": 0.9},
    ]
    fresh = deduper.filter_new(segments)
    assert len(fresh) == 2
    assert fresh[0]["text"] == "Hello team welcome"
    assert fresh[1]["start"] == 11.5


def test_moonshine_noise_heuristic():
    assert MoonshineTranscriptionEngine._looks_like_noise_text("??????") is True
    assert MoonshineTranscriptionEngine._looks_like_noise_text("....") is True
    assert MoonshineTranscriptionEngine._looks_like_noise_text("hello world") is False
