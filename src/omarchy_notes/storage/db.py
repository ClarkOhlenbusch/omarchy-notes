"""Database operations with async SQLite"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

from loguru import logger

from .models import Note, Session, SessionStatus, TranscriptSegment
from .schema import SCHEMA_VERSION, get_init_queries


class Database:
    """SQLite database with FTS5 for transcripts and notes"""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: Optional[sqlite3.Connection] = None

    def connect(self) -> sqlite3.Connection:
        """Get or create database connection"""
        if self._conn is None:
            self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA foreign_keys = ON")
        return self._conn

    def initialize(self) -> None:
        """Initialize database schema"""
        conn = self.connect()
        cursor = conn.cursor()

        # Check current schema version
        try:
            cursor.execute("SELECT version FROM schema_version ORDER BY version DESC LIMIT 1")
            row = cursor.fetchone()
            current_version = row[0] if row else 0
        except sqlite3.OperationalError:
            current_version = 0

        if current_version < SCHEMA_VERSION:
            logger.info(f"Initializing database schema (version {SCHEMA_VERSION})")
            for query in get_init_queries():
                cursor.execute(query)

            # Update schema version
            cursor.execute(
                "INSERT OR REPLACE INTO schema_version (version) VALUES (?)", (SCHEMA_VERSION,)
            )
            conn.commit()
            logger.info("Database initialized successfully")

    def close(self) -> None:
        """Close database connection"""
        if self._conn:
            self._conn.close()
            self._conn = None

    # Session operations

    def create_session(self, title: str, metadata: Optional[dict] = None) -> Session:
        """Create a new recording session"""
        conn = self.connect()
        cursor = conn.cursor()

        now = datetime.now()
        metadata_json = json.dumps(metadata or {})

        cursor.execute(
            """
            INSERT INTO sessions (title, start_time, status, metadata)
            VALUES (?, ?, ?, ?)
            """,
            (title, now, SessionStatus.ACTIVE.value, metadata_json),
        )
        conn.commit()

        session_id = cursor.lastrowid
        return Session(
            id=session_id,
            title=title,
            start_time=now,
            status=SessionStatus.ACTIVE,
            metadata=metadata or {},
        )

    def get_session(self, session_id: int) -> Optional[Session]:
        """Get session by ID"""
        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM sessions WHERE id = ?", (session_id,))
        row = cursor.fetchone()

        if row:
            return Session(
                id=row["id"],
                title=row["title"],
                start_time=datetime.fromisoformat(row["start_time"]),
                end_time=(
                    datetime.fromisoformat(row["end_time"]) if row["end_time"] else None
                ),
                status=SessionStatus(row["status"]),
                metadata=json.loads(row["metadata"]),
            )
        return None

    def update_session_status(
        self, session_id: int, status: SessionStatus, end_time: Optional[datetime] = None
    ) -> None:
        """Update session status"""
        conn = self.connect()
        cursor = conn.cursor()

        if end_time:
            cursor.execute(
                "UPDATE sessions SET status = ?, end_time = ? WHERE id = ?",
                (status.value, end_time, session_id),
            )
        else:
            cursor.execute(
                "UPDATE sessions SET status = ? WHERE id = ?", (status.value, session_id)
            )
        conn.commit()

    def update_session(
        self, session_id: int, title: Optional[str] = None, metadata: Optional[dict] = None
    ) -> None:
        """Update session metadata"""
        conn = self.connect()
        cursor = conn.cursor()

        if title:
            cursor.execute("UPDATE sessions SET title = ? WHERE id = ?", (title, session_id))

        if metadata is not None:
            cursor.execute(
                "UPDATE sessions SET metadata = ? WHERE id = ?",
                (json.dumps(metadata), session_id),
            )

        conn.commit()

    def list_sessions(
        self, limit: int = 50, offset: int = 0, status: Optional[SessionStatus] = None
    ) -> List[Session]:
        """List sessions with optional filtering"""
        conn = self.connect()
        cursor = conn.cursor()

        query = "SELECT * FROM sessions"
        params = []

        if status:
            query += " WHERE status = ?"
            params.append(status.value)

        query += " ORDER BY start_time DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        cursor.execute(query, params)
        rows = cursor.fetchall()

        return [
            Session(
                id=row["id"],
                title=row["title"],
                start_time=datetime.fromisoformat(row["start_time"]),
                end_time=(
                    datetime.fromisoformat(row["end_time"]) if row["end_time"] else None
                ),
                status=SessionStatus(row["status"]),
                metadata=json.loads(row["metadata"]),
            )
            for row in rows
        ]

    def get_active_session(self) -> Optional[Session]:
        """Get the currently active session"""
        sessions = self.list_sessions(limit=1, status=SessionStatus.ACTIVE)
        return sessions[0] if sessions else None

    # Transcript operations

    def add_transcript(
        self,
        session_id: int,
        start_time: float,
        end_time: float,
        text: str,
        confidence: float,
        speaker: Optional[str] = None,
    ) -> TranscriptSegment:
        """Add a transcript segment"""
        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO transcripts (session_id, start_time, end_time, text, confidence, speaker)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (session_id, start_time, end_time, text, confidence, speaker),
        )
        conn.commit()

        segment_id = cursor.lastrowid
        return TranscriptSegment(
            id=segment_id,
            session_id=session_id,
            start_time=start_time,
            end_time=end_time,
            text=text,
            confidence=confidence,
            speaker=speaker,
        )

    def get_transcripts(
        self,
        session_id: int,
        limit: Optional[int] = None,
        since_time: Optional[float] = None,
    ) -> List[TranscriptSegment]:
        """Get transcripts for a session"""
        conn = self.connect()
        cursor = conn.cursor()

        query = "SELECT * FROM transcripts WHERE session_id = ?"
        params = [session_id]

        if since_time is not None:
            query += " AND start_time >= ?"
            params.append(since_time)

        query += " ORDER BY start_time ASC"

        if limit:
            query += " LIMIT ?"
            params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()

        return [
            TranscriptSegment(
                id=row["id"],
                session_id=row["session_id"],
                start_time=row["start_time"],
                end_time=row["end_time"],
                text=row["text"],
                confidence=row["confidence"],
                speaker=row["speaker"],
            )
            for row in rows
        ]

    def get_latest_transcripts(
        self, session_id: int, count: int = 10
    ) -> List[TranscriptSegment]:
        """Get the most recent transcripts"""
        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT * FROM transcripts
            WHERE session_id = ?
            ORDER BY start_time DESC
            LIMIT ?
            """,
            (session_id, count),
        )
        rows = cursor.fetchall()

        # Return in chronological order
        return [
            TranscriptSegment(
                id=row["id"],
                session_id=row["session_id"],
                start_time=row["start_time"],
                end_time=row["end_time"],
                text=row["text"],
                confidence=row["confidence"],
                speaker=row["speaker"],
            )
            for row in reversed(rows)
        ]

    # Note operations

    def add_note(
        self,
        session_id: int,
        note_type: str,
        content: str,
        prompt_template: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> Note:
        """Add a generated note"""
        conn = self.connect()
        cursor = conn.cursor()

        now = datetime.now()
        metadata_json = json.dumps(metadata or {})

        cursor.execute(
            """
            INSERT INTO notes (session_id, note_type, content, generated_at, prompt_template, metadata)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (session_id, note_type, content, now, prompt_template, metadata_json),
        )
        conn.commit()

        from .models import NoteType

        note_id = cursor.lastrowid
        return Note(
            id=note_id,
            session_id=session_id,
            note_type=NoteType(note_type),
            content=content,
            generated_at=now,
            prompt_template=prompt_template,
            metadata=metadata or {},
        )

    def get_notes(self, session_id: int, note_type: Optional[str] = None) -> List[Note]:
        """Get notes for a session"""
        conn = self.connect()
        cursor = conn.cursor()

        query = "SELECT * FROM notes WHERE session_id = ?"
        params = [session_id]

        if note_type:
            query += " AND note_type = ?"
            params.append(note_type)

        query += " ORDER BY generated_at ASC"

        cursor.execute(query, params)
        rows = cursor.fetchall()

        from .models import NoteType

        return [
            Note(
                id=row["id"],
                session_id=row["session_id"],
                note_type=NoteType(row["note_type"]),
                content=row["content"],
                generated_at=datetime.fromisoformat(row["generated_at"]),
                prompt_template=row["prompt_template"],
                metadata=json.loads(row["metadata"]),
            )
            for row in rows
        ]

    def get_latest_note(self, session_id: int, note_type: Optional[str] = None) -> Optional[Note]:
        """Get the latest note for a session, optionally filtered by note type."""
        conn = self.connect()
        cursor = conn.cursor()

        query = "SELECT * FROM notes WHERE session_id = ?"
        params = [session_id]

        if note_type:
            query += " AND note_type = ?"
            params.append(note_type)

        query += " ORDER BY generated_at DESC, id DESC LIMIT 1"
        cursor.execute(query, params)
        row = cursor.fetchone()
        if not row:
            return None

        from .models import NoteType

        return Note(
            id=row["id"],
            session_id=row["session_id"],
            note_type=NoteType(row["note_type"]),
            content=row["content"],
            generated_at=datetime.fromisoformat(row["generated_at"]),
            prompt_template=row["prompt_template"],
            metadata=json.loads(row["metadata"]),
        )

    def update_note(
        self,
        note_id: int,
        content: str,
        prompt_template: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> int:
        """Update a note safely by writing a replacement revision.

        Returns:
            The new note ID for the replacement revision.
        """
        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM notes WHERE id = ?", (note_id,))
        row = cursor.fetchone()
        if not row:
            raise ValueError(f"Note {note_id} not found")

        new_prompt_template = (
            prompt_template if prompt_template is not None else row["prompt_template"]
        )
        if metadata is None:
            metadata_json = row["metadata"]
        else:
            metadata_json = json.dumps(metadata)

        now = datetime.now()
        cursor.execute(
            """
            INSERT INTO notes (session_id, note_type, content, generated_at, prompt_template, metadata)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                row["session_id"],
                row["note_type"],
                content,
                now,
                new_prompt_template,
                metadata_json,
            ),
        )
        new_note_id = cursor.lastrowid
        cursor.execute("DELETE FROM notes WHERE id = ?", (note_id,))

        conn.commit()
        return new_note_id

    # Full-text search

    def search_transcripts(
        self, query: str, limit: int = 50
    ) -> List[Tuple[TranscriptSegment, float]]:
        """Search transcripts using FTS5"""
        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT t.*, rank
            FROM transcripts_fts
            JOIN transcripts t ON transcripts_fts.rowid = t.id
            WHERE transcripts_fts MATCH ?
            ORDER BY rank
            LIMIT ?
            """,
            (query, limit),
        )
        rows = cursor.fetchall()

        return [
            (
                TranscriptSegment(
                    id=row["id"],
                    session_id=row["session_id"],
                    start_time=row["start_time"],
                    end_time=row["end_time"],
                    text=row["text"],
                    confidence=row["confidence"],
                    speaker=row["speaker"],
                ),
                row["rank"],
            )
            for row in rows
        ]

    def search_notes(self, query: str, limit: int = 50) -> List[Tuple[Note, float]]:
        """Search notes using FTS5"""
        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT n.*, rank
            FROM notes_fts
            JOIN notes n ON notes_fts.rowid = n.id
            WHERE notes_fts MATCH ?
            ORDER BY rank
            LIMIT ?
            """,
            (query, limit),
        )
        rows = cursor.fetchall()

        from .models import NoteType

        return [
            (
                Note(
                    id=row["id"],
                    session_id=row["session_id"],
                    note_type=NoteType(row["note_type"]),
                    content=row["content"],
                    generated_at=datetime.fromisoformat(row["generated_at"]),
                    prompt_template=row["prompt_template"],
                    metadata=json.loads(row["metadata"]),
                ),
                row["rank"],
            )
            for row in rows
        ]
