"""Session management"""

from datetime import datetime
from typing import Optional

from loguru import logger

from omarchy_notes.storage import Database
from omarchy_notes.storage.models import Session, SessionStatus

from .events import EventBus, EventType


class SessionManager:
    """Manages recording sessions"""

    def __init__(self, db: Database, event_bus: EventBus):
        self.db = db
        self.event_bus = event_bus
        self.current_session: Optional[Session] = None
        self._session_start_time: Optional[float] = None

    def start_session(self, title: str, metadata: Optional[dict] = None) -> Session:
        """Start a new recording session"""
        if self.current_session and self.current_session.status == SessionStatus.ACTIVE:
            raise RuntimeError("A session is already active")

        self.current_session = self.db.create_session(title, metadata)
        self._session_start_time = self.current_session.start_time.timestamp()

        logger.info(f"Started session: {title} (ID: {self.current_session.id})")
        self.event_bus.emit(
            EventType.SESSION_STARTED, {"session_id": self.current_session.id, "title": title}
        )

        return self.current_session

    def pause_session(self) -> None:
        """Pause the current session"""
        if not self.current_session or self.current_session.status != SessionStatus.ACTIVE:
            raise RuntimeError("No active session to pause")

        self.db.update_session_status(self.current_session.id, SessionStatus.PAUSED)
        self.current_session.status = SessionStatus.PAUSED

        logger.info(f"Paused session {self.current_session.id}")
        self.event_bus.emit(
            EventType.SESSION_PAUSED, {"session_id": self.current_session.id}
        )

    def resume_session(self) -> None:
        """Resume a paused session"""
        if not self.current_session or self.current_session.status != SessionStatus.PAUSED:
            raise RuntimeError("No paused session to resume")

        self.db.update_session_status(self.current_session.id, SessionStatus.ACTIVE)
        self.current_session.status = SessionStatus.ACTIVE

        logger.info(f"Resumed session {self.current_session.id}")
        self.event_bus.emit(
            EventType.SESSION_RESUMED, {"session_id": self.current_session.id}
        )

    def stop_session(self) -> Session:
        """Stop the current session"""
        if not self.current_session:
            raise RuntimeError("No session to stop")

        end_time = datetime.now()
        self.db.update_session_status(
            self.current_session.id, SessionStatus.COMPLETED, end_time
        )
        self.current_session.status = SessionStatus.COMPLETED
        self.current_session.end_time = end_time

        logger.info(f"Stopped session {self.current_session.id}")
        self.event_bus.emit(
            EventType.SESSION_STOPPED,
            {"session_id": self.current_session.id, "end_time": end_time},
        )

        session = self.current_session
        self.current_session = None
        self._session_start_time = None

        return session

    def get_current_session(self) -> Optional[Session]:
        """Get the current active session"""
        return self.current_session

    def get_session_elapsed_time(self) -> float:
        """Get elapsed time for current session in seconds"""
        if self._session_start_time is None:
            return 0.0
        return datetime.now().timestamp() - self._session_start_time

    def update_session_metadata(self, metadata: dict) -> None:
        """Update current session metadata"""
        if not self.current_session:
            raise RuntimeError("No active session")

        self.db.update_session(self.current_session.id, metadata=metadata)
        self.current_session.metadata.update(metadata)
