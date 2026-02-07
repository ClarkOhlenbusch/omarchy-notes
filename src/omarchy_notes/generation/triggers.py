"""Automatic note generation triggers"""

import threading
import time
from typing import Callable, Optional

from loguru import logger

from omarchy_notes.core.events import EventBus, EventType


class TimeTrigger:
    """Trigger generation at fixed time intervals"""

    def __init__(
        self, interval_seconds: int, callback: Callable[[], None], event_bus: EventBus
    ):
        self.interval = interval_seconds
        self.callback = callback
        self.event_bus = event_bus
        self.is_active = False
        self._thread: Optional[threading.Thread] = None
        self._last_trigger = 0.0

    def start(self) -> None:
        """Start time-based triggering"""
        if self.is_active:
            return

        self.is_active = True
        self._last_trigger = time.time()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        logger.info(f"Time trigger started (interval: {self.interval}s)")

    def _run(self) -> None:
        """Trigger loop"""
        while self.is_active:
            time.sleep(1)
            elapsed = time.time() - self._last_trigger

            if elapsed >= self.interval:
                logger.debug("Time trigger fired")
                try:
                    self.callback()
                except Exception as e:
                    logger.error(f"Error in trigger callback: {e}")
                self._last_trigger = time.time()

    def stop(self) -> None:
        """Stop triggering"""
        if not self.is_active:
            return

        self.is_active = False
        if self._thread:
            self._thread.join(timeout=2.0)
        logger.info("Time trigger stopped")


class SilenceTrigger:
    """Trigger generation after period of silence"""

    def __init__(
        self,
        silence_duration: int,
        callback: Callable[[], None],
        event_bus: EventBus,
    ):
        self.silence_duration = silence_duration
        self.callback = callback
        self.event_bus = event_bus
        self.is_active = False
        self._last_speech = 0.0
        self._silence_triggered = False

        # Subscribe to events
        self.event_bus.subscribe(EventType.TRANSCRIPT_ADDED, self._on_transcript)
        self.event_bus.subscribe(EventType.SILENCE_DETECTED, self._on_silence)

        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        """Start silence-based triggering"""
        if self.is_active:
            return

        self.is_active = True
        self._last_speech = time.time()
        self._silence_triggered = False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        logger.info(f"Silence trigger started (duration: {self.silence_duration}s)")

    def _on_transcript(self, event) -> None:
        """Handle transcript event (speech detected)"""
        if self.is_active:
            self._last_speech = time.time()
            self._silence_triggered = False

    def _on_silence(self, event) -> None:
        """Handle silence detection event"""
        # This would be triggered by VAD in the transcription engine
        pass

    def _run(self) -> None:
        """Monitor silence duration"""
        while self.is_active:
            time.sleep(1)
            silence_duration = time.time() - self._last_speech

            if (
                silence_duration >= self.silence_duration
                and not self._silence_triggered
            ):
                logger.debug("Silence trigger fired")
                try:
                    self.callback()
                    self._silence_triggered = True
                except Exception as e:
                    logger.error(f"Error in trigger callback: {e}")

    def stop(self) -> None:
        """Stop triggering"""
        if not self.is_active:
            return

        self.is_active = False
        if self._thread:
            self._thread.join(timeout=2.0)

        self.event_bus.unsubscribe(EventType.TRANSCRIPT_ADDED, self._on_transcript)
        self.event_bus.unsubscribe(EventType.SILENCE_DETECTED, self._on_silence)

        logger.info("Silence trigger stopped")


class TriggerManager:
    """Manage multiple generation triggers"""

    def __init__(self, event_bus: EventBus):
        self.event_bus = event_bus
        self.triggers = []

    def add_time_trigger(
        self, interval_seconds: int, callback: Callable[[], None]
    ) -> TimeTrigger:
        """Add a time-based trigger"""
        trigger = TimeTrigger(interval_seconds, callback, self.event_bus)
        self.triggers.append(trigger)
        return trigger

    def add_silence_trigger(
        self, silence_duration: int, callback: Callable[[], None]
    ) -> SilenceTrigger:
        """Add a silence-based trigger"""
        trigger = SilenceTrigger(silence_duration, callback, self.event_bus)
        self.triggers.append(trigger)
        return trigger

    def start_all(self) -> None:
        """Start all triggers"""
        for trigger in self.triggers:
            trigger.start()

    def stop_all(self) -> None:
        """Stop all triggers"""
        for trigger in self.triggers:
            trigger.stop()
