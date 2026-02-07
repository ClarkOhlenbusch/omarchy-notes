"""Transcription engine using faster-whisper"""

from collections import deque
from concurrent.futures import ThreadPoolExecutor
import re
from threading import Lock
from typing import Callable, Optional

import numpy as np
from loguru import logger

# Lazy import for faster-whisper (optional dependency)
WhisperModel = None


def _get_whisper_model():
    """Lazy load WhisperModel"""
    global WhisperModel
    if WhisperModel is None:
        try:
            from faster_whisper import WhisperModel as _WhisperModel
            WhisperModel = _WhisperModel
        except ImportError:
            raise ImportError(
                "faster-whisper is not installed. Install it with:\n"
                "  sudo pip install --break-system-packages faster-whisper"
            )
    return WhisperModel


class TranscriptionEngine:
    """Real-time transcription using faster-whisper"""

    def __init__(
        self,
        model_size: str = "medium.en",
        device: str = "cpu",
        compute_type: str = "int8",
        vad_enabled: bool = True,
        vad_threshold: float = 0.5,
        sample_rate: int = 48000,
        max_pending_tasks: int = 2,
        max_workers: int = 2,
    ):
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.vad_enabled = vad_enabled
        self.vad_threshold = vad_threshold
        self.sample_rate = sample_rate
        self.max_pending_tasks = max(1, max_pending_tasks)
        self.max_workers = max(1, max_workers)
        self._task_lock = Lock()
        self._inflight_tasks = 0
        self._dropped_tasks = 0
        self._coalesced_tasks = 0
        self._latest_queued_task = None

        logger.info(
            f"Loading Whisper model: {model_size} (device={device}, compute_type={compute_type})"
        )

        # Lazy load WhisperModel
        whisper_cls = _get_whisper_model()
        self.model = whisper_cls(
            model_size,
            device=device,
            compute_type=compute_type,
            download_root=None,  # Uses default cache location
        )

        self.executor = ThreadPoolExecutor(max_workers=self.max_workers)
        logger.info("Transcription engine initialized")

    def _submit_task(
        self,
        audio_data: np.ndarray,
        callback: Callable[[list[dict]], None],
        language: str,
        timestamp_offset: float,
    ) -> None:
        def _transcribe_and_callback():
            try:
                results = self.transcribe_audio(
                    audio_data,
                    language=language,
                    timestamp_offset=timestamp_offset,
                )
                if results:
                    callback(results)
            finally:
                pending_task = None
                with self._task_lock:
                    self._inflight_tasks = max(0, self._inflight_tasks - 1)
                    if (
                        self._latest_queued_task is not None
                        and self._inflight_tasks < self.max_pending_tasks
                    ):
                        pending_task = self._latest_queued_task
                        self._latest_queued_task = None
                        self._inflight_tasks += 1
                if pending_task is not None:
                    self._submit_task(*pending_task)

        self.executor.submit(_transcribe_and_callback)

    def transcribe_audio(
        self,
        audio_data: np.ndarray,
        language: str = "en",
        timestamp_offset: float = 0.0,
    ) -> list[dict]:
        """Transcribe audio data and return segments"""
        try:
            if len(audio_data) == 0:
                return []

            # Check if audio has sufficient energy (VAD)
            if self.vad_enabled:
                audio_energy = np.mean(np.abs(audio_data))
                if audio_energy < self.vad_threshold * 0.001:  # Adjusted threshold
                    logger.debug("Skipping silent audio segment")
                    return []

            # Convert to 16kHz mono if needed (Whisper expects 16kHz)
            if self.sample_rate != 16000:
                audio_data = self._resample(audio_data, self.sample_rate, 16000)

            # Ensure float32 in range [-1, 1]
            audio_data = audio_data.astype(np.float32)
            audio_data = np.clip(audio_data, -1.0, 1.0)

            # Transcribe
            segments, info = self.model.transcribe(
                audio_data,
                language=language,
                vad_filter=self.vad_enabled,
                vad_parameters=dict(threshold=self.vad_threshold) if self.vad_enabled else None,
                beam_size=1,
                best_of=1,
                condition_on_previous_text=False,
                temperature=0.0,
            )

            results = []
            for segment in segments:
                results.append(
                    {
                        "start": float(segment.start + timestamp_offset),
                        "end": float(segment.end + timestamp_offset),
                        "text": segment.text.strip(),
                        "confidence": (
                            segment.avg_logprob
                            if hasattr(segment, "avg_logprob")
                            else 0.0
                        ),
                    }
                )

            if results:
                logger.debug(f"Transcribed {len(results)} segments")

            return results

        except Exception as e:
            logger.error(f"Transcription error: {e}")
            return []

    def transcribe_async(
        self,
        audio_data: np.ndarray,
        callback: Callable[[list[dict]], None],
        language: str = "en",
        timestamp_offset: float = 0.0,
    ) -> bool:
        """Transcribe audio asynchronously with callback"""
        with self._task_lock:
            if self._inflight_tasks >= self.max_pending_tasks:
                # Coalesce overload to the most recent chunk so we do not stall
                # on stale audio when backgrounded or CPU-throttled.
                self._latest_queued_task = (
                    audio_data.copy(),
                    callback,
                    language,
                    timestamp_offset,
                )
                self._coalesced_tasks += 1
                if self._coalesced_tasks % 25 == 0:
                    logger.warning(
                        f"Coalesced {self._coalesced_tasks} transcription chunks due to backlog"
                    )
                return False
            self._inflight_tasks += 1
        self._submit_task(audio_data, callback, language, timestamp_offset)
        return True

    def _resample(self, audio: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
        """Simple resampling using linear interpolation"""
        if orig_sr == target_sr:
            return audio

        duration = len(audio) / orig_sr
        target_length = int(duration * target_sr)

        # Linear interpolation
        indices = np.linspace(0, len(audio) - 1, target_length)
        resampled = np.interp(indices, np.arange(len(audio)), audio)

        return resampled

    def close(self) -> None:
        """Clean up resources"""
        self.executor.shutdown(wait=True)
        if self._dropped_tasks:
            logger.warning(f"Dropped {self._dropped_tasks} transcription chunks in this session")
        if self._coalesced_tasks:
            logger.warning(f"Coalesced {self._coalesced_tasks} transcription chunks in this session")
        logger.info("Transcription engine closed")


class AudioBuffer:
    """Rolling buffer for low-latency transcription chunks."""

    def __init__(
        self,
        chunk_duration: float = 4.0,
        overlap_duration: float = 1.0,
        sample_rate: int = 48000,
        emit_interval: Optional[float] = None,
        min_chunk_duration: float = 1.0,
    ):
        if chunk_duration <= 0:
            raise ValueError("chunk_duration must be > 0")
        if overlap_duration < 0:
            raise ValueError("overlap_duration must be >= 0")
        if sample_rate <= 0:
            raise ValueError("sample_rate must be > 0")
        if min_chunk_duration <= 0:
            raise ValueError("min_chunk_duration must be > 0")

        self.chunk_duration = float(chunk_duration)
        self.overlap_duration = float(overlap_duration)
        self.sample_rate = sample_rate
        self.emit_interval = (
            float(emit_interval)
            if emit_interval is not None
            else max(0.2, self.chunk_duration - self.overlap_duration)
        )
        if self.emit_interval <= 0:
            raise ValueError("emit_interval must be > 0")
        self.min_chunk_duration = float(min_chunk_duration)

        self.chunk_samples = max(1, int(self.chunk_duration * sample_rate))
        self.overlap_samples = max(0, int(self.overlap_duration * sample_rate))
        self.emit_interval_samples = max(1, int(self.emit_interval * sample_rate))
        self.min_chunk_samples = max(
            1,
            min(self.chunk_samples, int(self.min_chunk_duration * sample_rate)),
        )
        self.max_buffer_samples = self.chunk_samples + self.overlap_samples

        self.buffer: np.ndarray = np.array([], dtype=np.float32)
        self.total_samples_seen = 0
        self.samples_since_emit = 0

    def add(self, audio_data: np.ndarray) -> Optional[tuple[np.ndarray, float]]:
        """Add audio data and return chunk if ready"""
        if len(audio_data) == 0:
            return None

        self.buffer = np.concatenate([self.buffer, audio_data])
        added_samples = len(audio_data)
        self.total_samples_seen += added_samples
        self.samples_since_emit += added_samples

        if len(self.buffer) < self.min_chunk_samples:
            self._trim_buffer()
            return None

        if self.samples_since_emit < self.emit_interval_samples:
            self._trim_buffer()
            return None

        chunk = self.buffer[-self.chunk_samples :].copy()
        timestamp = (self.total_samples_seen - len(chunk)) / self.sample_rate
        self.samples_since_emit = 0
        self._trim_buffer()
        return chunk, timestamp

    def _trim_buffer(self) -> None:
        if len(self.buffer) > self.max_buffer_samples:
            self.buffer = self.buffer[-self.max_buffer_samples :].copy()

    def flush(self) -> Optional[tuple[np.ndarray, float]]:
        """Flush remaining buffer"""
        if len(self.buffer) > 0:
            chunk = self.buffer.copy()
            timestamp = (self.total_samples_seen - len(chunk)) / self.sample_rate
            self.buffer = np.array([], dtype=np.float32)
            self.samples_since_emit = 0
            return chunk, timestamp
        return None

    def reset(self) -> None:
        """Reset buffer"""
        self.buffer = np.array([], dtype=np.float32)
        self.total_samples_seen = 0
        self.samples_since_emit = 0


class TranscriptDeduplicator:
    """Filters overlapping rolling-window transcript segments."""

    def __init__(
        self,
        rewind_seconds: float = 0.2,
        max_history: int = 512,
        duplicate_window_seconds: float = 8.0,
    ):
        self.rewind_seconds = max(0.0, float(rewind_seconds))
        self.max_history = max(1, int(max_history))
        self.duplicate_window_seconds = max(1.0, float(duplicate_window_seconds))
        self.last_committed_end = 0.0
        self._history = deque()
        self._history_set = set()
        self._recent_text = deque()

    def _remember(self, key: tuple[float, float, str]) -> None:
        self._history.append(key)
        self._history_set.add(key)
        if len(self._history) > self.max_history:
            evicted = self._history.popleft()
            self._history_set.discard(evicted)

    def _normalize_text(self, text: str) -> str:
        normalized = re.sub(r"\s+", " ", text.lower()).strip()
        normalized = re.sub(r"[^\w\s']", "", normalized)
        return re.sub(r"\s+", " ", normalized).strip()

    def _remember_text(self, end: float, normalized_text: str) -> None:
        self._recent_text.append((end, normalized_text))
        if len(self._recent_text) > self.max_history:
            self._recent_text.popleft()

    def _is_recent_duplicate(self, start: float, normalized_text: str) -> bool:
        if not normalized_text:
            return True

        for prev_end, prev_text in reversed(self._recent_text):
            if prev_end < start - self.duplicate_window_seconds:
                break
            if normalized_text == prev_text:
                return True
            if min(len(normalized_text), len(prev_text)) >= 12 and (
                normalized_text in prev_text or prev_text in normalized_text
            ):
                return True
        return False

    def filter_new(self, segments: list[dict]) -> list[dict]:
        fresh_segments = []
        ordered = sorted(
            segments,
            key=lambda segment: (
                float(segment.get("start", 0.0)),
                float(segment.get("end", 0.0)),
            ),
        )

        for segment in ordered:
            text = segment.get("text", "").strip()
            if not text:
                continue

            start = float(segment.get("start", 0.0))
            end = float(segment.get("end", start))

            if end <= self.last_committed_end - self.rewind_seconds:
                continue

            normalized_text = self._normalize_text(text)
            if not normalized_text:
                continue
            if self._is_recent_duplicate(start, normalized_text):
                continue

            key = (round(start, 2), round(end, 2), normalized_text)
            if key in self._history_set:
                continue

            normalized = segment.copy()
            normalized["start"] = start
            normalized["end"] = end
            normalized["text"] = " ".join(text.split())

            fresh_segments.append(normalized)
            self.last_committed_end = max(self.last_committed_end, end)
            self._remember(key)
            self._remember_text(end, normalized_text)

        return fresh_segments

    def reset(self) -> None:
        self.last_committed_end = 0.0
        self._history.clear()
        self._history_set.clear()
        self._recent_text.clear()
