"""Tests for low-latency transcription buffering and deduplication."""

import numpy as np

from omarchy_notes.transcription.engine import AudioBuffer, TranscriptDeduplicator


def test_audio_buffer_emits_before_context_window_is_full():
    """Buffer should emit quickly once min duration and interval are reached."""
    buffer = AudioBuffer(
        chunk_duration=3.0,
        overlap_duration=1.0,
        sample_rate=10,
        emit_interval=0.5,
        min_chunk_duration=1.0,
    )

    assert buffer.add(np.ones(5, dtype=np.float32)) is None

    first_emit = buffer.add(np.ones(5, dtype=np.float32))
    assert first_emit is not None
    first_chunk, first_timestamp = first_emit
    assert len(first_chunk) == 10
    assert first_timestamp == 0.0


def test_audio_buffer_slides_forward_after_context_window_fills():
    """After warmup, emitted chunks should move forward in time."""
    buffer = AudioBuffer(
        chunk_duration=2.0,
        overlap_duration=1.0,
        sample_rate=10,
        emit_interval=1.0,
        min_chunk_duration=1.0,
    )

    _, t0 = buffer.add(np.ones(10, dtype=np.float32))
    _, t1 = buffer.add(np.ones(10, dtype=np.float32))
    _, t2 = buffer.add(np.ones(10, dtype=np.float32))

    assert t0 == 0.0
    assert t1 == 0.0
    assert t2 == 1.0


def test_transcript_deduplicator_filters_overlapping_segments():
    """Deduplicator should keep only newly committed transcript segments."""
    deduper = TranscriptDeduplicator(rewind_seconds=0.1)

    first = deduper.filter_new(
        [
            {"start": 0.0, "end": 1.0, "text": "hello"},
            {"start": 1.0, "end": 2.0, "text": "world"},
        ]
    )
    assert len(first) == 2

    second = deduper.filter_new(
        [
            {"start": 0.0, "end": 1.0, "text": "hello"},
            {"start": 1.0, "end": 2.0, "text": "world"},
            {"start": 2.0, "end": 2.6, "text": "again"},
        ]
    )
    assert [segment["text"] for segment in second] == ["again"]
