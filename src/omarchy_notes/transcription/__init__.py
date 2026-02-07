"""Real-time transcription using Moonshine (default) or faster-whisper (legacy)."""

from typing import Any

from .engine import TranscriptionEngine as FasterWhisperEngine
from .moonshine_engine import MoonshineTranscriptionEngine

# Backward compatibility: old imports expect TranscriptionEngine to exist.
TranscriptionEngine = MoonshineTranscriptionEngine


def normalize_engine_name(engine: str | None) -> str:
    """Normalize engine name aliases to canonical values."""
    value = (engine or "moonshine").strip().lower()
    if value in {"faster_whisper", "faster-whisper", "whisper", "legacy"}:
        return "faster_whisper"
    return "moonshine"


def create_transcription_engine(
    *,
    engine: str | None,
    moonshine_model: str,
    model_size: str,
    device: str,
    compute_type: str,
    vad_enabled: bool,
    vad_threshold: float,
    sample_rate: int,
    max_pending_tasks: int,
    max_workers: int,
) -> tuple[Any, str]:
    """
    Build the configured transcription engine and return (engine_instance, engine_name).
    """
    engine_name = normalize_engine_name(engine)
    if engine_name == "faster_whisper":
        return (
            FasterWhisperEngine(
                model_size=model_size,
                device=device,
                compute_type=compute_type,
                vad_enabled=vad_enabled,
                vad_threshold=vad_threshold,
                sample_rate=sample_rate,
                max_pending_tasks=max_pending_tasks,
                max_workers=max_workers,
            ),
            engine_name,
        )

    return (
        MoonshineTranscriptionEngine(
            model_id=moonshine_model,
            device=device,
            vad_threshold=vad_threshold,
            max_pending_tasks=max_pending_tasks,
            max_workers=max_workers,
        ),
        engine_name,
    )


__all__ = [
    "MoonshineTranscriptionEngine",
    "FasterWhisperEngine",
    "TranscriptionEngine",
    "normalize_engine_name",
    "create_transcription_engine",
]
