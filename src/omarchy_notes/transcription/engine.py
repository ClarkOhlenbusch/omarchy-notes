"""Transcription engine using faster-whisper"""

import io
import wave
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Optional

import numpy as np
from faster_whisper import WhisperModel
from loguru import logger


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
    ):
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.vad_enabled = vad_enabled
        self.vad_threshold = vad_threshold
        self.sample_rate = sample_rate

        logger.info(
            f"Loading Whisper model: {model_size} (device={device}, compute_type={compute_type})"
        )

        self.model = WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
            download_root=None,  # Uses default cache location
        )

        self.executor = ThreadPoolExecutor(max_workers=2)
        logger.info("Transcription engine initialized")

    def transcribe_audio(
        self, audio_data: np.ndarray, language: str = "en"
    ) -> list[dict]:
        """Transcribe audio data and return segments"""
        try:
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
            )

            results = []
            for segment in segments:
                results.append(
                    {
                        "start": segment.start,
                        "end": segment.end,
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
    ) -> None:
        """Transcribe audio asynchronously with callback"""

        def _transcribe_and_callback():
            results = self.transcribe_audio(audio_data, language)
            if results:
                callback(results)

        self.executor.submit(_transcribe_and_callback)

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
        logger.info("Transcription engine closed")


class AudioBuffer:
    """Buffer for accumulating audio chunks with overlap"""

    def __init__(
        self,
        chunk_duration: int = 10,
        overlap_duration: int = 2,
        sample_rate: int = 48000,
    ):
        self.chunk_duration = chunk_duration
        self.overlap_duration = overlap_duration
        self.sample_rate = sample_rate

        self.chunk_samples = chunk_duration * sample_rate
        self.overlap_samples = overlap_duration * sample_rate

        self.buffer: np.ndarray = np.array([], dtype=np.float32)
        self.total_samples_processed = 0

    def add(self, audio_data: np.ndarray) -> Optional[tuple[np.ndarray, float]]:
        """Add audio data and return chunk if ready"""
        self.buffer = np.concatenate([self.buffer, audio_data])

        if len(self.buffer) >= self.chunk_samples:
            # Extract chunk
            chunk = self.buffer[: self.chunk_samples]

            # Calculate timestamp
            timestamp = self.total_samples_processed / self.sample_rate

            # Keep overlap for next chunk
            self.buffer = self.buffer[self.chunk_samples - self.overlap_samples :]
            self.total_samples_processed += self.chunk_samples - self.overlap_samples

            return chunk, timestamp

        return None

    def flush(self) -> Optional[tuple[np.ndarray, float]]:
        """Flush remaining buffer"""
        if len(self.buffer) > 0:
            chunk = self.buffer.copy()
            timestamp = self.total_samples_processed / self.sample_rate
            self.buffer = np.array([], dtype=np.float32)
            return chunk, timestamp
        return None

    def reset(self) -> None:
        """Reset buffer"""
        self.buffer = np.array([], dtype=np.float32)
        self.total_samples_processed = 0
