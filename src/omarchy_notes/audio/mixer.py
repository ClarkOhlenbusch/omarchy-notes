"""Audio mixer for combining system audio and microphone"""

import queue
import threading
from typing import Callable, Optional

import numpy as np
import pyaudio
from loguru import logger


class DualSourceMixer:
    """Mix audio from system monitor and microphone"""

    def __init__(
        self,
        sample_rate: int = 48000,
        channels: int = 1,
        chunk_size: int = 4096,
        system_volume: float = 0.6,
        mic_volume: float = 0.8,
        system_device_index: Optional[int] = None,
        mic_device_index: Optional[int] = None,
        system_device_name: Optional[str] = None,
        mic_device_name: Optional[str] = None,
    ):
        self.sample_rate = sample_rate
        self.channels = channels
        self.chunk_size = chunk_size
        self.system_volume = system_volume
        self.mic_volume = mic_volume
        self.system_device_index = system_device_index
        self.mic_device_index = mic_device_index
        self.system_device_name = system_device_name
        self.mic_device_name = mic_device_name

        self.audio = pyaudio.PyAudio()
        self.system_stream: Optional[pyaudio.Stream] = None
        self.mic_stream: Optional[pyaudio.Stream] = None

        self.system_queue: queue.Queue = queue.Queue()
        self.mic_queue: queue.Queue = queue.Queue()
        self.output_queue: queue.Queue = queue.Queue()

        self.is_mixing = False
        self._system_thread: Optional[threading.Thread] = None
        self._mic_thread: Optional[threading.Thread] = None
        self._mixer_thread: Optional[threading.Thread] = None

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
                    "max_output_channels": info["maxOutputChannels"],
                    "default_sample_rate": info["defaultSampleRate"],
                }
            )
        return devices

    def find_monitor_device(self) -> Optional[int]:
        """Find system audio monitor device"""
        devices = self.list_devices()
        for device in devices:
            name_lower = device["name"].lower()
            if (
                device["max_input_channels"] > 0
                and (
                    "monitor" in name_lower
                    or "loopback" in name_lower
                    or "stereo mix" in name_lower
                    or "what u hear" in name_lower
                )
            ):
                return device["index"]
        return None

    def find_device_by_name(self, name_substring: str) -> Optional[int]:
        """Find input device index by name substring."""
        if not name_substring:
            return None
        needle = name_substring.lower()
        for device in self.list_devices():
            if device["max_input_channels"] <= 0:
                continue
            if needle in device["name"].lower():
                return device["index"]
        return None

    def start(self, callback: Optional[Callable[..., None]] = None) -> None:
        """Start dual-source mixing"""
        if self.is_mixing:
            logger.warning("Already mixing")
            return

        if self.system_device_index is None and self.system_device_name:
            self.system_device_index = self.find_device_by_name(self.system_device_name)
            if self.system_device_index is None:
                logger.warning(
                    f"Configured system device not found: {self.system_device_name!r}"
                )

        if self.mic_device_index is None and self.mic_device_name:
            self.mic_device_index = self.find_device_by_name(self.mic_device_name)
            if self.mic_device_index is None:
                logger.warning(f"Configured mic device not found: {self.mic_device_name!r}")

        # Auto-detect system monitor if not specified
        if self.system_device_index is None:
            self.system_device_index = self.find_monitor_device()
            if self.system_device_index is not None:
                logger.info(f"Auto-detected system monitor device: {self.system_device_index}")
            else:
                logger.warning("No system monitor device found, using mic only")

        logger.info(
            f"Starting dual-source mixer (system: {self.system_device_index}, "
            f"mic: {self.mic_device_index})"
        )

        try:
            # Open system audio stream if available
            if self.system_device_index is not None:
                try:
                    self.system_stream = self.audio.open(
                        format=pyaudio.paFloat32,
                        channels=self.channels,
                        rate=self.sample_rate,
                        input=True,
                        input_device_index=self.system_device_index,
                        frames_per_buffer=self.chunk_size,
                    )
                    logger.info("System audio stream opened")
                except Exception as e:
                    logger.warning(f"Failed to open system audio stream: {e}")
                    self.system_stream = None

            # Open microphone stream
            self.mic_stream = self.audio.open(
                format=pyaudio.paFloat32,
                channels=self.channels,
                rate=self.sample_rate,
                input=True,
                input_device_index=self.mic_device_index,
                frames_per_buffer=self.chunk_size,
            )
            logger.info("Microphone stream opened")

            self.is_mixing = True

            # Start capture threads
            if self.system_stream:
                self._system_thread = threading.Thread(
                    target=self._capture_system, daemon=True
                )
                self._system_thread.start()

            self._mic_thread = threading.Thread(target=self._capture_mic, daemon=True)
            self._mic_thread.start()

            # Start mixer thread
            self._mixer_thread = threading.Thread(
                target=self._mixer_loop, args=(callback,), daemon=True
            )
            self._mixer_thread.start()

            logger.info("Dual-source mixer started")

        except Exception as e:
            logger.error(f"Failed to start mixer: {e}")
            self.stop()
            raise

    def _capture_system(self) -> None:
        """Capture system audio"""
        while self.is_mixing and self.system_stream:
            try:
                audio_data = self.system_stream.read(
                    self.chunk_size, exception_on_overflow=False
                )
                audio_array = np.frombuffer(audio_data, dtype=np.float32)
                self.system_queue.put(audio_array)
            except Exception as e:
                logger.error(f"Error capturing system audio: {e}")
                break

    def _capture_mic(self) -> None:
        """Capture microphone audio"""
        while self.is_mixing and self.mic_stream:
            try:
                audio_data = self.mic_stream.read(self.chunk_size, exception_on_overflow=False)
                audio_array = np.frombuffer(audio_data, dtype=np.float32)
                self.mic_queue.put(audio_array)
            except Exception as e:
                logger.error(f"Error capturing mic audio: {e}")
                break

    def _mixer_loop(self, callback: Optional[Callable[..., None]]) -> None:
        """Mix audio from both sources"""
        while self.is_mixing:
            try:
                # Get audio from both sources (with timeout)
                system_audio = None
                mic_audio = None

                if self.system_stream:
                    try:
                        system_audio = self.system_queue.get(timeout=0.1)
                    except queue.Empty:
                        pass

                try:
                    mic_audio = self.mic_queue.get(timeout=0.1)
                except queue.Empty:
                    pass

                # Mix if we have at least one source
                if mic_audio is not None or system_audio is not None:
                    if system_audio is not None and mic_audio is not None:
                        # Both sources available - mix them
                        mixed = (
                            system_audio * self.system_volume + mic_audio * self.mic_volume
                        )
                        # Normalize to prevent clipping
                        mixed = np.clip(mixed, -1.0, 1.0)
                        source = "both"
                    elif mic_audio is not None:
                        # Mic only
                        mixed = mic_audio * self.mic_volume
                        source = "mic"
                    else:
                        # System only
                        mixed = system_audio * self.system_volume
                        source = "system"

                    if callback:
                        # Backward-compatible callback dispatch:
                        # newer handlers can accept (audio, source), older ones only (audio).
                        try:
                            callback(mixed, source)
                        except TypeError:
                            callback(mixed)
                    else:
                        self.output_queue.put(mixed)

            except Exception as e:
                logger.error(f"Error in mixer loop: {e}")

    def read(self, timeout: Optional[float] = None) -> Optional[np.ndarray]:
        """Read mixed audio chunk"""
        try:
            return self.output_queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def stop(self) -> None:
        """Stop mixing"""
        if not self.is_mixing:
            return

        logger.info("Stopping mixer")
        self.is_mixing = False

        # Wait for threads
        for thread in [self._system_thread, self._mic_thread, self._mixer_thread]:
            if thread and thread.is_alive():
                thread.join(timeout=1.0)

        # Close streams
        if self.system_stream:
            self.system_stream.stop_stream()
            self.system_stream.close()
            self.system_stream = None

        if self.mic_stream:
            self.mic_stream.stop_stream()
            self.mic_stream.close()
            self.mic_stream = None

        # Clear queues
        for q in [self.system_queue, self.mic_queue, self.output_queue]:
            while not q.empty():
                try:
                    q.get_nowait()
                except queue.Empty:
                    break

        logger.info("Mixer stopped")

    def close(self) -> None:
        """Close audio resources"""
        self.stop()
        self.audio.terminate()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
