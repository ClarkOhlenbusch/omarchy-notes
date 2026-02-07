"""Audio capture using PyAudio"""

import queue
import threading
from typing import Callable, Optional

import numpy as np
import pyaudio
from loguru import logger


class AudioCapture:
    """Captures audio from microphone (Phase 1: single source)"""

    def __init__(
        self,
        sample_rate: int = 48000,
        channels: int = 1,
        chunk_size: int = 4096,
        device_index: Optional[int] = None,
    ):
        self.sample_rate = sample_rate
        self.channels = channels
        self.chunk_size = chunk_size
        self.device_index = device_index

        self.audio = pyaudio.PyAudio()
        self.stream: Optional[pyaudio.Stream] = None
        self.audio_queue: queue.Queue = queue.Queue()
        self.is_recording = False
        self._capture_thread: Optional[threading.Thread] = None

    def list_devices(self) -> list:
        """List available audio devices"""
        devices = []
        for i in range(self.audio.get_device_count()):
            info = self.audio.get_device_info_by_index(i)
            devices.append(
                {
                    "index": i,
                    "name": info["name"],
                    "max_input_channels": info["maxInputChannels"],
                    "default_sample_rate": info["defaultSampleRate"],
                }
            )
        return devices

    def find_device_by_name(self, name_substring: str) -> Optional[int]:
        """Find device index by name substring"""
        devices = self.list_devices()
        for device in devices:
            if name_substring.lower() in device["name"].lower():
                if device["max_input_channels"] > 0:
                    return device["index"]
        return None

    def start(self, callback: Optional[Callable[[np.ndarray], None]] = None) -> None:
        """Start audio capture"""
        if self.is_recording:
            logger.warning("Already recording")
            return

        logger.info(f"Starting audio capture (device: {self.device_index})")

        try:
            self.stream = self.audio.open(
                format=pyaudio.paFloat32,
                channels=self.channels,
                rate=self.sample_rate,
                input=True,
                input_device_index=self.device_index,
                frames_per_buffer=self.chunk_size,
                stream_callback=self._audio_callback if callback is None else None,
            )

            self.is_recording = True

            if callback:
                self._capture_thread = threading.Thread(
                    target=self._capture_loop, args=(callback,), daemon=True
                )
                self._capture_thread.start()

            logger.info("Audio capture started")

        except Exception as e:
            logger.error(f"Failed to start audio capture: {e}")
            raise

    def _audio_callback(self, in_data, frame_count, time_info, status):
        """PyAudio callback for stream"""
        if status:
            logger.warning(f"Audio callback status: {status}")

        audio_data = np.frombuffer(in_data, dtype=np.float32)
        self.audio_queue.put(audio_data)

        return (None, pyaudio.paContinue)

    def _capture_loop(self, callback: Callable[[np.ndarray], None]) -> None:
        """Capture loop when using callback mode"""
        while self.is_recording:
            try:
                if self.stream:
                    audio_data = self.stream.read(self.chunk_size, exception_on_overflow=False)
                    audio_array = np.frombuffer(audio_data, dtype=np.float32)
                    callback(audio_array)
            except Exception as e:
                logger.error(f"Error in capture loop: {e}")
                break

    def read(self, timeout: Optional[float] = None) -> Optional[np.ndarray]:
        """Read audio chunk from queue"""
        try:
            return self.audio_queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def stop(self) -> None:
        """Stop audio capture"""
        if not self.is_recording:
            return

        logger.info("Stopping audio capture")
        self.is_recording = False

        if self._capture_thread:
            self._capture_thread.join(timeout=1.0)

        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
            self.stream = None

        # Clear queue
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                break

        logger.info("Audio capture stopped")

    def close(self) -> None:
        """Close audio resources"""
        self.stop()
        self.audio.terminate()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
