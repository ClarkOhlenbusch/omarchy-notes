"""Data models for storage"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class SessionStatus(str, Enum):
    """Recording session status"""

    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"


class Session(BaseModel):
    """Recording session model"""

    id: Optional[int] = None
    title: str
    start_time: datetime
    end_time: Optional[datetime] = None
    status: SessionStatus = SessionStatus.ACTIVE
    metadata: dict = Field(default_factory=dict)


class TranscriptSegment(BaseModel):
    """Transcript segment model"""

    id: Optional[int] = None
    session_id: int
    start_time: float
    end_time: float
    text: str
    confidence: float
    speaker: Optional[str] = None


class NoteType(str, Enum):
    """Type of generated note"""

    SUMMARY = "summary"
    ACTION_ITEMS = "action_items"
    KEY_POINTS = "key_points"
    CUSTOM = "custom"


class Note(BaseModel):
    """Generated note model"""

    id: Optional[int] = None
    session_id: int
    note_type: NoteType
    content: str
    generated_at: datetime
    prompt_template: Optional[str] = None
    metadata: dict = Field(default_factory=dict)
