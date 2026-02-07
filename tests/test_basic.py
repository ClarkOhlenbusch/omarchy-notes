"""Basic tests for omarchy-notes"""

import tempfile
from pathlib import Path

import pytest
import yaml

from omarchy_notes.core.config import Config, get_config
from omarchy_notes.storage import Database
from omarchy_notes.storage.models import SessionStatus


def test_config_defaults():
    """Test default configuration"""
    config = Config()
    assert config.audio.sample_rate == 48000
    assert config.transcription.model == "small.en"
    assert config.transcription.max_pending_tasks == 3
    assert config.transcription.emit_interval == 1.2
    assert config.generation.auto_generate is True


def test_config_load_generation_preferred_model_id():
    """Config loader accepts installer-written preferred_model_id."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = Path(tmpdir) / "config.yaml"
        config_data = {
            "generation": {
                "preferred_model_id": "lfm2-2.6b-transcript",
                "unknown_future_field": "ignored",
            }
        }

        with open(config_path, "w") as f:
            yaml.safe_dump(config_data, f)

        config = Config.load(config_path=config_path)
        assert config.generation.preferred_model_id == "lfm2-2.6b-transcript"


def test_get_config_uses_explicit_config_path():
    """Global config loader should honor explicit config paths."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = Path(tmpdir) / "config.yaml"
        with open(config_path, "w") as f:
            yaml.safe_dump({"application": {"log_level": "DEBUG"}}, f)

        config = get_config(config_path=config_path, force_reload=True)
        assert config.application.log_level == "DEBUG"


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

        # Test note lifecycle helpers
        note = db.add_note(
            session_id=session.id,
            note_type="custom",
            content="Initial notes",
        )
        latest = db.get_latest_note(session.id, note_type="custom")
        assert latest is not None
        assert latest.id == note.id
        assert latest.content == "Initial notes"

        updated_id = db.update_note(note.id, "Edited notes")
        assert updated_id is not None
        latest = db.get_latest_note(session.id, note_type="custom")
        assert latest is not None
        assert latest.id == updated_id
        assert latest.content == "Edited notes"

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
