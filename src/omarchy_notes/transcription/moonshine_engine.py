"""Moonshine transcription engine - Ultra-fast local ASR"""

from collections import deque
from concurrent.futures import ThreadPoolExecutor
import re
from threading import Lock
from typing import Callable, Optional

import numpy as np
import torch
from loguru import logger

# Moonshine is available through transformers
try:
    from transformers import MoonshineForConditionalGeneration, AutoProcessor
    MOONSHINE_AVAILABLE = True
except ImportError:
    MOONSHINE_AVAILABLE = False


class MoonshineTranscriptionEngine:
    """
    Real-time transcription using Moonshine Tiny.
    
    Moonshine is 27M parameters (17x smaller than Whisper small),
    runs 10-17x faster on CPU, and is built specifically for 
    real-time/live transcription on edge devices.
    
    Model: UsefulSensors/moonshine-tiny (~110MB)
    """

    def __init__(
        self,
        model_id: str = "UsefulSensors/moonshine-tiny",
        device: str = "auto",
        sample_rate: int = 16000,
        vad_threshold: float = 0.5,
        max_pending_tasks: int = 3,
        max_workers: int = 2,
    ):
        """
        Initialize Moonshine transcription engine.
        
        Args:
            model_id: HuggingFace model ID (default: moonshine-tiny)
            device: "auto", "cpu", or "cuda"
            sample_rate: Audio sample rate (Moonshine expects 16kHz)
            vad_threshold: Silence threshold for skipping near-silent chunks
            max_pending_tasks: Max concurrent transcription tasks
            max_workers: Thread pool size
        """
        if not MOONSHINE_AVAILABLE:
            raise RuntimeError(
                "transformers>=4.45.0 required for Moonshine. "
                "Install with: pip install transformers>=4.45.0"
            )
        
        self.model_id = model_id
        self.sample_rate = sample_rate
        self.vad_threshold = max(0.0, float(vad_threshold))
        self.max_pending_tasks = max(1, max_pending_tasks)
        self.max_workers = max(1, max_workers)
        self.silence_energy_threshold = max(
            0.0005, min(0.01, self.vad_threshold * 0.003)
        )
        
        # Thread safety
        self._task_lock = Lock()
        self._inflight_tasks = 0
        self._dropped_tasks = 0
        self._coalesced_tasks = 0
        self._latest_queued_task = None
        
        # Audio buffer for resampling
        self._resample_buffer = deque(maxlen=1024)
        
        # Determine device
        if device == "auto":
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        else:
            self.device = device
        
        logger.info(f"Loading Moonshine model: {model_id}")
        logger.info(f"Device: {self.device}")
        
        # Load model and processor
        self.processor = AutoProcessor.from_pretrained(model_id)
        self.model = MoonshineForConditionalGeneration.from_pretrained(model_id)
        self.model.to(self.device)
        self.model.eval()  # Inference mode
        
        # Thread pool for async transcription
        self.executor = ThreadPoolExecutor(max_workers=self.max_workers)
        
        logger.info("Moonshine transcription engine initialized")
        logger.info(f"Model size: ~27M parameters (~110MB)")

    @staticmethod
    def _normalize_text(text: str) -> str:
        return re.sub(r"\s+", " ", (text or "").strip())

    @staticmethod
    def _looks_like_noise_text(text: str) -> bool:
        cleaned = text.strip()
        if not cleaned:
            return True

        compact = cleaned.replace(" ", "")
        if len(compact) < 2:
            return True

        letters = sum(ch.isalpha() for ch in compact)
        alnum = sum(ch.isalnum() for ch in compact)
        punctuation_like = sum(not ch.isalnum() for ch in compact)

        if alnum == 0:
            return True
        if letters == 0 and len(compact) >= 3:
            return True
        if len(set(compact)) <= 2 and len(compact) >= 5:
            return True
        if punctuation_like / max(1, len(compact)) > 0.65 and letters < 3:
            return True
        return False

    def _resample_audio(self, audio_data: np.ndarray, source_rate: int) -> np.ndarray:
        """
        Resample audio to 16kHz (Moonshine's expected sample rate).
        
        Args:
            audio_data: Audio samples
            source_rate: Original sample rate
            
        Returns:
            Resampled audio at 16kHz
        """
        if source_rate == self.sample_rate:
            return audio_data
        
        # Simple linear resampling
        from math import gcd
        
        # Calculate resampling ratio
        common = gcd(source_rate, self.sample_rate)
        up = self.sample_rate // common
        down = source_rate // common
        
        # Upsample
        upsampled = np.repeat(audio_data, up)
        
        # Downsample with simple averaging
        n_samples = len(upsampled) // down
        downsampled = np.mean(upsampled[:n_samples * down].reshape(n_samples, down), axis=1)
        
        return downsampled.astype(np.float32)

    def transcribe_audio(
        self,
        audio_data: np.ndarray,
        language: str = "en",
        timestamp_offset: float = 0.0,
        source_sample_rate: int = 16000,
    ) -> list[dict]:
        """
        Transcribe audio data to text segments.
        
        Args:
            audio_data: Audio samples as numpy array
            language: Language code (Moonshine is English-only for now)
            timestamp_offset: Starting timestamp for this segment
            source_sample_rate: Sample rate of input audio
            
        Returns:
            List of transcription segments with timestamps
        """
        try:
            if len(audio_data) == 0:
                return []

            # Skip near-silent chunks to avoid gibberish hallucinations.
            energy = float(np.mean(np.abs(audio_data)))
            if energy < self.silence_energy_threshold:
                return []

            # Resample to 16kHz if needed
            if source_sample_rate != self.sample_rate:
                audio_data = self._resample_audio(audio_data, source_sample_rate)

            # Process
            inputs = self.processor(
                audio_data,
                return_tensors="pt",
                sampling_rate=self.sample_rate
            )

            if hasattr(inputs, "to"):
                inputs = inputs.to(self.device)

            # Transformers versions differ: some expose `input_values`, others `input_features`.
            model_inputs = {}
            if "input_values" in inputs:
                model_inputs["input_values"] = inputs["input_values"]
            elif "input_features" in inputs:
                model_inputs["input_features"] = inputs["input_features"]
            else:
                raise RuntimeError(
                    f"Moonshine processor returned unsupported keys: {list(inputs.keys())}"
                )
            if "attention_mask" in inputs:
                model_inputs["attention_mask"] = inputs["attention_mask"]
            
            # Calculate max length to prevent hallucination loops
            # Moonshine expects max 6.5 tokens per second
            audio_duration = len(audio_data) / self.sample_rate
            max_new_tokens = int(audio_duration * 6.5) + 10  # Buffer
            max_new_tokens = max(10, min(max_new_tokens, 448))  # Clamp between 10 and 448
            
            # Generate
            with torch.no_grad():
                generated_ids = self.model.generate(
                    **model_inputs,
                    max_new_tokens=max_new_tokens,
                    do_sample=False,  # Greedy decoding for speed
                )
            
            # Decode
            text = self.processor.batch_decode(
                generated_ids,
                skip_special_tokens=True,
            )[0]
            text = self._normalize_text(text)
            
            if self._looks_like_noise_text(text):
                return []
            
            # Create segment
            segment = {
                "start": timestamp_offset,
                "end": timestamp_offset + audio_duration,
                "text": text,
                "confidence": 0.85,  # Moonshine doesn't provide confidence scores
            }
            
            return [segment]
            
        except Exception as e:
            logger.exception(f"Transcription error ({type(e).__name__}): {e!r}")
            return []

    def transcribe_async(
        self,
        audio_data: np.ndarray,
        callback: Callable[[list[dict]], None],
        language: str = "en",
        timestamp_offset: float = 0.0,
        source_sample_rate: int = 16000,
    ) -> None:
        """
        Transcribe audio asynchronously with backpressure handling.
        
        Args:
            audio_data: Audio samples
            callback: Function to call with results
            language: Language code
            timestamp_offset: Starting timestamp
            source_sample_rate: Sample rate of input audio
        """
        with self._task_lock:
            if self._inflight_tasks >= self.max_pending_tasks:
                # Backpressure: drop oldest queued task
                self._dropped_tasks += 1
                if self._latest_queued_task is not None:
                    self._coalesced_tasks += 1
                    # Combine audio with queued task (simple append)
                    old_audio, old_callback, old_offset = self._latest_queued_task
                    audio_data = np.concatenate([old_audio, audio_data])
                    timestamp_offset = old_offset
                    callback = old_callback  # Use latest callback
                
                if self._dropped_tasks % 10 == 1:
                    logger.warning(
                        f"Transcription backpressure: dropped {self._dropped_tasks} tasks, "
                        f"coalesced {self._coalesced_tasks}"
                    )
                
                self._latest_queued_task = (audio_data, callback, timestamp_offset)
                return
            
            self._inflight_tasks += 1
        
        def _transcribe_and_callback():
            try:
                results = self.transcribe_audio(
                    audio_data,
                    language=language,
                    timestamp_offset=timestamp_offset,
                    source_sample_rate=source_sample_rate,
                )
                if results:
                    callback(results)
            finally:
                with self._task_lock:
                    self._inflight_tasks = max(0, self._inflight_tasks - 1)
                    # Check if there's a queued task to process
                    if self._latest_queued_task is not None:
                        queued_audio, queued_callback, queued_offset = self._latest_queued_task
                        self._latest_queued_task = None
                        # Submit the queued task
                        self.executor.submit(_process_queued, queued_audio, queued_callback, queued_offset)
        
        def _process_queued(queued_audio, queued_callback, queued_offset):
            """Process a queued task"""
            try:
                results = self.transcribe_audio(
                    queued_audio,
                    language=language,
                    timestamp_offset=queued_offset,
                    source_sample_rate=source_sample_rate,
                )
                if results:
                    queued_callback(results)
            finally:
                with self._task_lock:
                    self._inflight_tasks = max(0, self._inflight_tasks - 1)
        
        self.executor.submit(_transcribe_and_callback)

    def close(self) -> None:
        """Clean up resources"""
        logger.info("Shutting down Moonshine engine")
        self.executor.shutdown(wait=True)
        
        # Free model memory
        del self.model
        del self.processor
        
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        
        logger.info("Moonshine engine shut down")

    def get_stats(self) -> dict:
        """Get engine statistics"""
        return {
            "dropped_tasks": self._dropped_tasks,
            "coalesced_tasks": self._coalesced_tasks,
            "inflight_tasks": self._inflight_tasks,
            "model": self.model_id,
            "device": self.device,
        }
