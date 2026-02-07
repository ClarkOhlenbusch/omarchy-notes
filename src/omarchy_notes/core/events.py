"""Event bus for component communication"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Dict, List, Optional


class EventType(str, Enum):
    """Event types"""

    SESSION_STARTED = "session_started"
    SESSION_PAUSED = "session_paused"
    SESSION_RESUMED = "session_resumed"
    SESSION_STOPPED = "session_stopped"
    TRANSCRIPT_ADDED = "transcript_added"
    NOTE_GENERATED = "note_generated"
    SILENCE_DETECTED = "silence_detected"
    AUDIO_LEVEL = "audio_level"


@dataclass
class Event:
    """Event data"""

    type: EventType
    timestamp: datetime
    data: Dict[str, Any]


class EventBus:
    """Simple event bus for pub/sub communication"""

    def __init__(self):
        self._subscribers: Dict[EventType, List[Callable[[Event], None]]] = {}

    def subscribe(self, event_type: EventType, handler: Callable[[Event], None]) -> None:
        """Subscribe to an event type"""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        self._subscribers[event_type].append(handler)

    def unsubscribe(self, event_type: EventType, handler: Callable[[Event], None]) -> None:
        """Unsubscribe from an event type"""
        if event_type in self._subscribers:
            self._subscribers[event_type].remove(handler)

    def publish(self, event: Event) -> None:
        """Publish an event to all subscribers"""
        if event.type in self._subscribers:
            for handler in self._subscribers[event.type]:
                try:
                    handler(event)
                except Exception as e:
                    from loguru import logger

                    logger.error(f"Error in event handler: {e}")

    def emit(self, event_type: EventType, data: Optional[Dict[str, Any]] = None) -> None:
        """Convenience method to emit an event"""
        event = Event(type=event_type, timestamp=datetime.now(), data=data or {})
        self.publish(event)
