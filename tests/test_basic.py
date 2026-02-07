"""Basic tests for omarchy-notes"""

import tempfile
from pathlib import Path

import pytest

from omarchy_notes.core.config import Config
from omarchy_notes.storage import Database
from omarchy_notes.storage.models import SessionStatus


def test_config_defaults():
    """Test default configuration"""
    config = Config()
    assert config.audio.sample_rate == 48000
    assert config.transcription.model == "medium.en"
    assert config.generation.auto_generate is True


def test_database_initialization():
    """Test database creation"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        db = Database(db_path)
        db.initialize()

        assert db_path.exists()

        # Test session creation
        session = db.create_session("Test Session")
        assert session.id is not None
        assert session.title == "Test Session"
        assert session.status == SessionStatus.ACTIVE

        # Test transcript addition
        transcript = db.add_transcript(
            session_id=session.id,
            start_time=0.0,
            end_time=5.0,
            text="Hello world",
            confidence=0.95,
        )
        assert transcript.id is not None
        assert transcript.text == "Hello world"

        # Test retrieval
        transcripts = db.get_transcripts(session.id)
        assert len(transcripts) == 1
        assert transcripts[0].text == "Hello world"

        db.close()


def test_fts_search():
    """Test full-text search"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        db = Database(db_path)
        db.initialize()

        # Create session with transcripts
        session = db.create_session("Test Meeting")
        db.add_transcript(
            session_id=session.id,
            start_time=0.0,
            end_time=5.0,
            text="We need to refactor the authentication system",
            confidence=0.95,
        )
        db.add_transcript(
            session_id=session.id,
            start_time=5.0,
            end_time=10.0,
            text="The database migration is scheduled for next week",
            confidence=0.90,
        )

        # Search
        results = db.search_transcripts("authentication")
        assert len(results) == 1
        assert "authentication" in results[0][0].text

        results = db.search_transcripts("database")
        assert len(results) == 1
        assert "database" in results[0][0].text

        results = db.search_transcripts("authentication OR database")
        assert len(results) == 2

        db.close()


def test_session_lifecycle():
    """Test session status transitions"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        db = Database(db_path)
        db.initialize()

        # Create session
        session = db.create_session("Test Session")
        assert session.status == SessionStatus.ACTIVE

        # Pause
        db.update_session_status(session.id, SessionStatus.PAUSED)
        session = db.get_session(session.id)
        assert session.status == SessionStatus.PAUSED

        # Complete
        from datetime import datetime

        end_time = datetime.now()
        db.update_session_status(session.id, SessionStatus.COMPLETED, end_time)
        session = db.get_session(session.id)
        assert session.status == SessionStatus.COMPLETED
        assert session.end_time is not None

        db.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
