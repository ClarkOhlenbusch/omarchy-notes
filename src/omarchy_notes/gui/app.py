"""Main GTK4 application with workspace navigator, live transcript, notes, and agent terminal."""

import os
import pty
import re
import signal
import subprocess
import sys
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gdk, GLib, Gtk
from loguru import logger

from omarchy_notes.audio import AudioCapture
from omarchy_notes.audio.mixer import DualSourceMixer
from omarchy_notes.core import get_config
from omarchy_notes.core.events import EventBus, EventType
from omarchy_notes.core.session import SessionManager
from omarchy_notes.generation import ModelManager, NoteGeneratorV2
from omarchy_notes.storage import Database
from omarchy_notes.storage.models import Session, SessionStatus
from omarchy_notes.transcription import create_transcription_engine
from omarchy_notes.transcription.engine import AudioBuffer, TranscriptDeduplicator

AI_BLOCK_START = "<!-- AI_NOTES_START -->"
AI_BLOCK_END = "<!-- AI_NOTES_END -->"
ANSI_ESCAPE_RE = re.compile(r"\x1B\[[0-?]*[ -/]*[@-~]")


class NotesApp(Adw.Application):
    """Main application class"""

    def __init__(self):
        super().__init__(application_id="dev.omarchy.notes")
        self.window = None
        self.config = get_config()

        db_path = self.config.get_data_dir() / "notes.db"
        self.db = Database(db_path)
        self.db.initialize()

        self.event_bus = EventBus()
        self.session_manager = SessionManager(self.db, self.event_bus)

        # Audio and transcription
        self.audio_capture = None
        self.mixer = None
        self.transcription = None
        self.transcription_engine_name = "moonshine"
        self.audio_buffer = None
        self.transcript_deduper = None

        # Recording state
        self.is_recording = False
        self.recording_start_time = None

        # Note generation state
        self.note_generator: Optional[NoteGeneratorV2] = None
        self.generation_disabled = False
        self.generation_executor = ThreadPoolExecutor(max_workers=1)
        self.generation_in_progress = False
        self.last_generation_time = 0.0
        self.last_generation_transcript_count = 0

        # User note context cache (session_id -> user-authored note text)
        self._user_note_cache: dict[int, str] = {}
        self._user_note_cache_lock = threading.Lock()

    def do_activate(self):
        """Application activation"""
        if not self.window:
            self.window = MainWindow(application=self, app_instance=self)
        self.window.present()

    def do_shutdown(self):
        """Application shutdown cleanup"""
        try:
            if self.is_recording:
                self.stop_recording()
        except Exception as exc:
            logger.warning(f"Error while stopping recording on shutdown: {exc}")

        if self.note_generator:
            try:
                self.note_generator.close()
            except Exception as exc:
                logger.warning(f"Error closing note generator: {exc}")
            self.note_generator = None

        self.generation_executor.shutdown(wait=False)
        if self.window:
            self.window.terminate_agent_process()
        self.db.close()
        super().do_shutdown()

    # -------------------- Recording + Transcription --------------------

    def start_recording(self, title: str) -> None:
        """Start a recording session"""
        if self.is_recording:
            logger.warning("Already recording")
            return

        try:
            session = self.session_manager.start_session(title)
            self.recording_start_time = time.time()

            self.transcription, self.transcription_engine_name = create_transcription_engine(
                engine=self.config.transcription.engine,
                moonshine_model=self.config.transcription.moonshine_model,
                model_size=self.config.transcription.model,
                device=self.config.transcription.device,
                compute_type=self.config.transcription.compute_type,
                vad_enabled=self.config.transcription.vad_enabled,
                vad_threshold=self.config.transcription.vad_threshold,
                sample_rate=self.config.audio.sample_rate,
                max_pending_tasks=self.config.transcription.max_pending_tasks,
                max_workers=self.config.transcription.max_workers,
            )
            logger.info(f"Using transcription engine: {self.transcription_engine_name}")

            self.audio_buffer = AudioBuffer(
                chunk_duration=self.config.transcription.chunk_duration,
                overlap_duration=self.config.transcription.overlap_duration,
                sample_rate=self.config.audio.sample_rate,
                emit_interval=self.config.transcription.emit_interval,
                min_chunk_duration=self.config.transcription.min_chunk_duration,
            )
            self.transcript_deduper = TranscriptDeduplicator()
            self.last_generation_transcript_count = 0

            try:
                self.mixer = DualSourceMixer(
                    sample_rate=self.config.audio.sample_rate,
                    channels=self.config.audio.channels,
                    chunk_size=self.config.audio.chunk_size,
                    system_volume=self.config.audio.system_volume,
                    mic_volume=self.config.audio.mic_volume,
                    system_device_name=self.config.audio.system_device_name,
                    mic_device_name=self.config.audio.mic_device_name,
                )
                self.mixer.start(callback=self._on_audio_data)
                logger.info("Started dual-source audio capture")
            except Exception as exc:
                logger.warning(f"Dual-source failed, using single mic: {exc}")
                self.audio_capture = AudioCapture(
                    sample_rate=self.config.audio.sample_rate,
                    channels=self.config.audio.channels,
                    chunk_size=self.config.audio.chunk_size,
                )
                self.audio_capture.start(callback=lambda data: self._on_audio_data(data, "mic"))

            self.is_recording = True
            GLib.idle_add(self.window.on_session_started, session.id)
            logger.info("Recording started")

        except Exception as exc:
            logger.error(f"Failed to start recording: {exc}")
            raise

    def _on_audio_data(self, audio_data, source: str = "mic"):
        """Handle incoming audio data"""
        if not self.is_recording or not self.audio_buffer or not self.transcription:
            return

        result = self.audio_buffer.add(audio_data)
        if result:
            chunk, timestamp = result
            if self.transcription_engine_name == "moonshine":
                self.transcription.transcribe_async(
                    chunk,
                    callback=lambda segments, src=source: self._on_transcription(segments, src),
                    timestamp_offset=timestamp,
                    source_sample_rate=self.config.audio.sample_rate,
                )
            else:
                self.transcription.transcribe_async(
                    chunk,
                    callback=lambda segments, src=source: self._on_transcription(segments, src),
                    timestamp_offset=timestamp,
                )

    def _on_transcription(self, segments: list[dict], source: str = "mic"):
        """Handle transcription results"""
        session = self.session_manager.get_current_session()
        if not session:
            return

        deduper = self.transcript_deduper or TranscriptDeduplicator()
        self.transcript_deduper = deduper

        fresh_segments = deduper.filter_new(segments)
        if not fresh_segments:
            return

        for segment in fresh_segments:
            self.db.add_transcript(
                session_id=session.id,
                start_time=segment["start"],
                end_time=segment["end"],
                text=segment["text"],
                confidence=segment["confidence"],
                speaker=source,
            )

            self.event_bus.emit(
                EventType.TRANSCRIPT_ADDED,
                {
                    "session_id": session.id,
                    "text": segment["text"],
                    "speaker": source,
                },
            )

            GLib.idle_add(
                self.window.on_transcript_added,
                session.id,
                segment["start"],
                segment["text"],
                source,
            )

        self.last_generation_transcript_count += len(fresh_segments)
        self._maybe_generate_notes(session.id)

    def pause_recording(self) -> None:
        """Pause the current recording"""
        if not self.is_recording:
            return

        self.is_recording = False
        self.session_manager.pause_session()
        logger.info("Recording paused")

    def resume_recording(self) -> None:
        """Resume a paused recording"""
        if self.is_recording:
            return

        self.is_recording = True
        self.session_manager.resume_session()
        logger.info("Recording resumed")

    def stop_recording(self) -> None:
        """Stop the current recording"""
        if not self.session_manager.get_current_session():
            return

        self.is_recording = False

        if self.audio_buffer and self.transcription:
            result = self.audio_buffer.flush()
            if result:
                chunk, timestamp = result
                if self.transcription_engine_name == "moonshine":
                    segments = self.transcription.transcribe_audio(
                        chunk,
                        timestamp_offset=timestamp,
                        source_sample_rate=self.config.audio.sample_rate,
                    )
                else:
                    segments = self.transcription.transcribe_audio(
                        chunk,
                        timestamp_offset=timestamp,
                    )
                self._on_transcription(segments, "both" if self.mixer else "mic")

        if self.mixer:
            self.mixer.stop()
            self.mixer = None
        elif self.audio_capture:
            self.audio_capture.stop()
            self.audio_capture = None

        if self.transcription:
            self.transcription.close()
            self.transcription = None
            self.transcription_engine_name = "moonshine"

        self.transcript_deduper = None

        self.session_manager.stop_session()
        self.recording_start_time = None
        GLib.idle_add(self.window.on_recording_stopped)
        logger.info("Recording stopped")

    # -------------------- Note generation --------------------

    def _resolve_generation_model_path(self) -> Optional[Path]:
        configured = Path(self.config.generation.model_path).expanduser()
        if configured.exists():
            return configured

        manager = ModelManager(self.config.get_data_dir() / "models")
        downloaded = manager.list_downloaded_models()
        if downloaded:
            fallback = Path(downloaded[0]["path"]).expanduser()
            if fallback.exists():
                logger.warning(
                    "Configured generation model missing; using downloaded fallback model: "
                    f"{fallback.name}"
                )
                return fallback
        return None

    def _ensure_note_generator(self) -> bool:
        if self.generation_disabled:
            return False
        if self.note_generator is not None:
            return True

        try:
            model_path = self._resolve_generation_model_path()
            if model_path is None:
                self.generation_disabled = True
                logger.warning(
                    "Note generation disabled: no GGUF model found. "
                    "Download one with: omarchy-notes models download lfm2-2.6b-transcript"
                )
                return False

            templates_dir = Path(self.config.generation.templates_dir).expanduser()
            self.note_generator = NoteGeneratorV2(
                model_path=str(model_path),
                n_ctx=self.config.generation.n_ctx,
                n_threads=self.config.generation.n_threads,
                n_gpu_layers=self.config.generation.n_gpu_layers,
                temperature=self.config.generation.temperature,
                max_tokens=self.config.generation.max_tokens,
                templates_dir=templates_dir,
            )
            if not self.note_generator.is_available():
                self.generation_disabled = True
                self.note_generator = None
                logger.warning(
                    "Note generation disabled: model file not found at "
                    f"{model_path}. Download a GGUF model and update generation.model_path."
                )
                return False
            return True
        except Exception as exc:
            self.generation_disabled = True
            self.note_generator = None
            message = str(exc)
            if "llama-cpp-python" in message:
                logger.warning(
                    "Note generation disabled: llama-cpp-python not installed. "
                    "Install with: python -m pip install --break-system-packages llama-cpp-python"
                )
            else:
                logger.warning(f"Note generation disabled: {exc}")
            return False

    def _maybe_generate_notes(self, session_id: int) -> None:
        if not self.config.generation.auto_generate:
            return
        if self.generation_in_progress:
            return
        if self.last_generation_transcript_count < 3:
            return

        elapsed = time.time() - self.last_generation_time
        if elapsed < self.config.generation.time_interval:
            return

        if not self._ensure_note_generator():
            return

        self.generation_in_progress = True
        self.last_generation_time = time.time()
        self.last_generation_transcript_count = 0
        self.generation_executor.submit(self._generate_notes_task, session_id)

    def _generate_notes_task(self, session_id: int) -> None:
        try:
            session = self.db.get_session(session_id)
            if not session or not self.note_generator:
                return

            transcripts = self.db.get_transcripts(session_id)
            if len(transcripts) < 3:
                return

            transcript_text = "\n".join([t.text for t in transcripts if t.text.strip()])
            if not transcript_text.strip():
                return

            with self._user_note_cache_lock:
                user_memos = self._user_note_cache.get(session_id, "")

            result = self.note_generator.generate_notes(
                transcript=transcript_text,
                template_id=self.config.generation.default_template,
                user_memos=user_memos,
                meeting_title=session.title,
            )

            markdown = result["markdown"]
            self.db.add_note(
                session_id=session_id,
                note_type="summary",
                content=markdown,
                prompt_template=result.get("template_id"),
                metadata=result.get("metadata", {}),
            )

            self.event_bus.emit(
                EventType.NOTE_GENERATED,
                {"session_id": session_id, "template": result.get("template_id", "general")},
            )
            GLib.idle_add(self.window.on_generated_note, session_id, markdown)

        except Exception as exc:
            logger.warning(f"Auto-generation failed: {exc}")
        finally:
            self.generation_in_progress = False

    def generate_now(self, session_id: int) -> None:
        """Manual generation trigger from UI."""
        if self.generation_in_progress:
            return
        if not self._ensure_note_generator():
            return

        self.generation_in_progress = True
        self.generation_executor.submit(self._generate_notes_task, session_id)

    # -------------------- Session/note context helpers --------------------

    def list_all_sessions(self, limit: int = 500) -> list[Session]:
        return self.db.list_sessions(limit=limit)

    @staticmethod
    def split_session_title(title: str) -> tuple[str, str]:
        if "/" in title:
            folder, name = title.split("/", 1)
            return folder.strip() or "Inbox", name.strip() or title.strip()
        return "Inbox", title.strip()

    def get_sessions_in_folder(self, folder: str) -> list[Session]:
        sessions = self.list_all_sessions(limit=1000)
        matched = []
        for session in sessions:
            session_folder, _ = self.split_session_title(session.title)
            if session_folder == folder:
                matched.append(session)
        return matched

    def get_preferred_note(self, session_id: int):
        custom = self.db.get_latest_note(session_id, note_type="custom")
        if custom:
            return custom
        return self.db.get_latest_note(session_id)

    def get_preferred_note_text(self, session_id: int) -> str:
        note = self.get_preferred_note(session_id)
        return note.content if note else ""

    def set_user_note_cache(self, session_id: int, content: str) -> None:
        with self._user_note_cache_lock:
            self._user_note_cache[session_id] = content

    def build_session_context(self, session_id: int) -> str:
        session = self.db.get_session(session_id)
        if not session:
            return "No session selected."

        note_text = self.get_preferred_note_text(session_id).strip() or "(No notes yet)"
        transcripts = self.db.get_transcripts(session_id)

        lines = [
            f"# Session Context",
            f"Session ID: {session.id}",
            f"Title: {session.title}",
            f"Status: {session.status.value}",
            f"Started: {session.start_time}",
            "",
            "## Notes",
            note_text,
            "",
            "## Transcript",
        ]

        if not transcripts:
            lines.append("(No transcript segments)")
        else:
            for seg in transcripts:
                speaker = seg.speaker or "mic"
                ts = time.strftime("%H:%M:%S", time.gmtime(seg.start_time))
                lines.append(f"[{ts}] ({speaker}) {seg.text}")

        context = "\n".join(lines)
        if len(context) > 120000:
            context = context[-120000:]
        return context

    def build_folder_context(self, folder: str) -> str:
        sessions = self.get_sessions_in_folder(folder)
        lines = [f"# Folder Context", f"Folder: {folder}", ""]

        if not sessions:
            lines.append("(No sessions in this folder)")
            return "\n".join(lines)

        for session in sessions:
            note_text = self.get_preferred_note_text(session.id).strip()
            lines.append(f"## Session: {session.title} (ID: {session.id})")
            if note_text:
                lines.append(note_text)
            else:
                lines.append("(No notes)")

            recent = self.db.get_latest_transcripts(session.id, count=25)
            if recent:
                lines.append("Transcript excerpt:")
                for seg in recent:
                    speaker = seg.speaker or "mic"
                    ts = time.strftime("%H:%M:%S", time.gmtime(seg.start_time))
                    lines.append(f"- [{ts}] ({speaker}) {seg.text}")
            lines.append("")

        context = "\n".join(lines)
        if len(context) > 150000:
            context = context[-150000:]
        return context

    def build_scope_context(self, scope_type: str, scope_value: str) -> str:
        if scope_type == "session":
            return self.build_session_context(int(scope_value))
        if scope_type == "folder":
            return self.build_folder_context(scope_value)
        return "No active scope selected."


class MainWindow(Adw.ApplicationWindow):
    """Main workspace window."""

    def __init__(self, application, app_instance: NotesApp):
        super().__init__(application=application, title="Omarchy Notes")
        self.app = app_instance

        # Scope state
        self.selected_scope_type: Optional[str] = None
        self.selected_scope_value: Optional[str] = None
        self.selected_session_id: Optional[int] = None

        # Notes editor state
        self.current_custom_note_id: Optional[int] = None
        self._suspend_note_events = False
        self._note_save_source_id: Optional[int] = None

        # Timer state
        self.timer_active = False

        # Agent terminal state
        self.agent_process: Optional[subprocess.Popen] = None
        self.agent_master_fd: Optional[int] = None
        self.agent_reader_thread: Optional[threading.Thread] = None

        # Context files for CLI agents
        self.context_dir = self.app.config.get_data_dir() / "agent_context"
        self.context_dir.mkdir(parents=True, exist_ok=True)
        self.session_context_file = self.context_dir / "active_session.md"
        self.scope_context_file = self.context_dir / "active_scope.md"

        self.set_default_size(1680, 980)
        self._apply_styles()
        self._build_layout()

        GLib.timeout_add(1000, self.update_timer)
        self.refresh_explorer()

    # -------------------- UI construction --------------------

    def _apply_styles(self) -> None:
        css = """
        window {
            background: @window_bg_color;
            color: @window_fg_color;
        }
        .sidebar {
            background: alpha(@window_fg_color, 0.04);
            border-right: 1px solid alpha(@window_fg_color, 0.12);
            padding: 12px;
        }
        .right-panel {
            background: alpha(@window_fg_color, 0.04);
            border-left: 1px solid alpha(@window_fg_color, 0.12);
            padding: 12px;
        }
        .panel-card {
            background: @view_bg_color;
            color: @view_fg_color;
            border-radius: 12px;
            border: 1px solid alpha(@window_fg_color, 0.14);
            padding: 10px;
        }
        .section-title {
            font-weight: 700;
            color: @window_fg_color;
        }
        .scope-title {
            font-size: 20px;
            font-weight: 700;
            color: @window_fg_color;
        }
        .bubble-mic {
            background: alpha(@accent_bg_color, 0.20);
            border: 1px solid alpha(@accent_bg_color, 0.45);
            border-radius: 12px;
            padding: 8px;
        }
        .bubble-system {
            background: alpha(@window_fg_color, 0.06);
            border: 1px solid alpha(@window_fg_color, 0.18);
            border-radius: 12px;
            padding: 8px;
        }
        .bubble-both {
            background: alpha(@accent_bg_color, 0.12);
            border: 1px solid alpha(@accent_bg_color, 0.30);
            border-radius: 12px;
            padding: 8px;
        }
        .bubble-mic label, .bubble-system label, .bubble-both label {
            color: @window_fg_color;
        }
        .terminal-view {
            background: #111821;
            color: #d6e2f2;
            font-family: Monospace;
            border-radius: 10px;
            border: 1px solid #243447;
            padding: 10px;
        }
        .navigator-header {
            font-weight: 700;
            color: alpha(@window_fg_color, 0.88);
            padding-top: 8px;
        }
        .dim-label {
            color: alpha(@window_fg_color, 0.65);
        }
        textview.notes-editor {
            background: @view_bg_color;
            color: @view_fg_color;
            border: 1px solid alpha(@window_fg_color, 0.18);
            border-radius: 10px;
        }
        textview.notes-editor text {
            color: @view_fg_color;
            background: @view_bg_color;
        }
        entry, searchentry {
            color: @view_fg_color;
            background: @view_bg_color;
            border: 1px solid alpha(@window_fg_color, 0.2);
            border-radius: 8px;
        }
        """
        provider = Gtk.CssProvider()
        provider.load_from_data(css.encode())
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    def _build_layout(self) -> None:
        root = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        root.set_wide_handle(True)

        left_panel = self._build_left_panel()
        center_right = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        center_right.set_wide_handle(True)

        center_panel = self._build_center_panel()
        right_panel = self._build_right_panel()

        center_right.set_start_child(center_panel)
        center_right.set_end_child(right_panel)
        center_right.set_position(1120)

        root.set_start_child(left_panel)
        root.set_end_child(center_right)
        root.set_position(300)

        self.set_content(root)

    def _build_left_panel(self) -> Gtk.Widget:
        wrapper = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        wrapper.add_css_class("sidebar")

        title = Gtk.Label(label="Notes Workspace")
        title.set_xalign(0)
        title.add_css_class("section-title")
        wrapper.append(title)

        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_placeholder_text("Filter sessions or folders")
        self.search_entry.connect("search-changed", self.on_search_changed)
        wrapper.append(self.search_entry)

        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)
        scroll.set_hexpand(True)
        scroll.add_css_class("panel-card")

        self.navigator_list = Gtk.ListBox()
        self.navigator_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.navigator_list.connect("row-selected", self.on_scope_selected)
        scroll.set_child(self.navigator_list)

        wrapper.append(scroll)
        return wrapper

    def _build_center_panel(self) -> Gtk.Widget:
        center = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        center.set_margin_start(12)
        center.set_margin_end(12)
        center.set_margin_top(12)
        center.set_margin_bottom(12)

        self.scope_title = Gtk.Label(label="Select a note scope on the left")
        self.scope_title.set_xalign(0)
        self.scope_title.add_css_class("scope-title")
        center.append(self.scope_title)

        notes_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        notes_card.add_css_class("panel-card")
        notes_card.set_vexpand(True)

        notes_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        notes_title = Gtk.Label(label="Collaborative Notes")
        notes_title.set_xalign(0)
        notes_title.set_hexpand(True)
        notes_title.add_css_class("section-title")
        notes_header.append(notes_title)

        self.generate_button = Gtk.Button(label="Generate Now")
        self.generate_button.connect("clicked", self.on_generate_now_clicked)
        notes_header.append(self.generate_button)

        notes_card.append(notes_header)

        self.notes_scroll = Gtk.ScrolledWindow()
        self.notes_scroll.set_hexpand(True)
        self.notes_scroll.set_vexpand(True)

        self.notes_view = Gtk.TextView()
        self.notes_view.add_css_class("notes-editor")
        self.notes_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.notes_view.set_monospace(False)
        self.notes_view.set_editable(False)
        self.notes_view.set_top_margin(10)
        self.notes_view.set_bottom_margin(10)
        self.notes_view.set_left_margin(10)
        self.notes_view.set_right_margin(10)

        self.notes_buffer = self.notes_view.get_buffer()
        self.notes_buffer.connect("changed", self.on_notes_buffer_changed)

        self.notes_scroll.set_child(self.notes_view)
        notes_card.append(self.notes_scroll)
        center.append(notes_card)

        transcript_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        transcript_card.add_css_class("panel-card")

        transcript_title = Gtk.Label(label="Live Transcript")
        transcript_title.set_xalign(0)
        transcript_title.add_css_class("section-title")
        transcript_card.append(transcript_title)

        self.transcript_scroll = Gtk.ScrolledWindow()
        self.transcript_scroll.set_min_content_height(250)
        self.transcript_scroll.set_vexpand(False)

        self.transcript_list = Gtk.ListBox()
        self.transcript_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.transcript_scroll.set_child(self.transcript_list)

        transcript_card.append(self.transcript_scroll)
        center.append(transcript_card)

        controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        controls.set_halign(Gtk.Align.CENTER)
        controls.set_margin_top(4)
        controls.set_margin_bottom(4)

        self.record_button = Gtk.Button(label="Record")
        self.record_button.add_css_class("suggested-action")
        self.record_button.connect("clicked", self.on_record_clicked)

        self.pause_button = Gtk.Button(label="Pause")
        self.pause_button.set_sensitive(False)
        self.pause_button.connect("clicked", self.on_pause_clicked)

        self.stop_button = Gtk.Button(label="Stop")
        self.stop_button.add_css_class("destructive-action")
        self.stop_button.set_sensitive(False)
        self.stop_button.connect("clicked", self.on_stop_clicked)

        self.timer_label = Gtk.Label(label="00:00:00")
        self.timer_label.add_css_class("section-title")

        controls.append(self.record_button)
        controls.append(self.pause_button)
        controls.append(self.stop_button)
        controls.append(self.timer_label)
        center.append(controls)

        return center

    def _build_right_panel(self) -> Gtk.Widget:
        wrapper = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        wrapper.add_css_class("right-panel")

        title = Gtk.Label(label="Agent Terminal")
        title.set_xalign(0)
        title.add_css_class("section-title")
        wrapper.append(title)

        self.context_label = Gtk.Label(label="Context file: (not set)")
        self.context_label.set_xalign(0)
        self.context_label.set_wrap(True)
        wrapper.append(self.context_label)

        cmd_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.command_entry = Gtk.Entry()
        self.command_entry.set_hexpand(True)
        self.command_entry.set_placeholder_text("Run CLI agent command, e.g. codex or claude")
        self.command_entry.set_text("codex")

        run_btn = Gtk.Button(label="Run")
        run_btn.connect("clicked", self.on_run_command_clicked)

        interrupt_btn = Gtk.Button(label="Interrupt")
        interrupt_btn.connect("clicked", self.on_interrupt_command_clicked)

        cmd_row.append(self.command_entry)
        cmd_row.append(run_btn)
        cmd_row.append(interrupt_btn)
        wrapper.append(cmd_row)

        terminal_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        terminal_card.add_css_class("panel-card")
        terminal_card.set_vexpand(True)

        terminal_scroll = Gtk.ScrolledWindow()
        terminal_scroll.set_vexpand(True)

        self.terminal_view = Gtk.TextView()
        self.terminal_view.set_editable(False)
        self.terminal_view.set_monospace(True)
        self.terminal_view.add_css_class("terminal-view")
        self.terminal_buffer = self.terminal_view.get_buffer()

        terminal_scroll.set_child(self.terminal_view)
        terminal_card.append(terminal_scroll)

        input_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.stdin_entry = Gtk.Entry()
        self.stdin_entry.set_hexpand(True)
        self.stdin_entry.set_placeholder_text("Send input to running command")
        self.stdin_entry.connect("activate", self.on_send_input_clicked)

        send_btn = Gtk.Button(label="Send")
        send_btn.connect("clicked", self.on_send_input_clicked)

        input_row.append(self.stdin_entry)
        input_row.append(send_btn)
        terminal_card.append(input_row)

        wrapper.append(terminal_card)
        return wrapper

    # -------------------- Explorer and scope handling --------------------

    def refresh_explorer(self, select_scope: Optional[tuple[str, str]] = None) -> None:
        query = self.search_entry.get_text().strip().lower() if hasattr(self, "search_entry") else ""
        sessions = self.app.list_all_sessions(limit=800)

        groups: dict[str, list[Session]] = defaultdict(list)
        for session in sessions:
            folder, _ = self.app.split_session_title(session.title)
            if query and query not in session.title.lower() and query not in folder.lower():
                continue
            groups[folder].append(session)

        self._clear_listbox(self.navigator_list)

        for folder in sorted(groups.keys()):
            self._add_nav_header(folder)
            self._add_scope_row(
                label=f"[Folder] {folder}",
                subtitle=f"{len(groups[folder])} session(s)",
                scope_type="folder",
                scope_value=folder,
            )

            for session in groups[folder]:
                _, short_name = self.app.split_session_title(session.title)
                stamp = session.start_time.strftime("%Y-%m-%d %H:%M")
                self._add_scope_row(
                    label=short_name,
                    subtitle=f"{stamp} | {session.status.value}",
                    scope_type="session",
                    scope_value=str(session.id),
                    indent=18,
                )

        # Reselect scope after refresh
        target_scope = select_scope
        if target_scope is None and self.selected_scope_type and self.selected_scope_value:
            target_scope = (self.selected_scope_type, self.selected_scope_value)

        if target_scope:
            self._select_scope_row(target_scope[0], target_scope[1])

    def _clear_listbox(self, listbox: Gtk.ListBox) -> None:
        child = listbox.get_first_child()
        while child is not None:
            next_child = child.get_next_sibling()
            listbox.remove(child)
            child = next_child

    def _add_nav_header(self, text: str) -> None:
        row = Gtk.ListBoxRow()
        row.set_selectable(False)
        row.set_activatable(False)

        label = Gtk.Label(label=text)
        label.set_xalign(0)
        label.add_css_class("navigator-header")

        container = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        container.set_margin_top(8)
        container.set_margin_bottom(2)
        container.append(label)

        row.set_child(container)
        self.navigator_list.append(row)

    def _add_scope_row(
        self,
        label: str,
        subtitle: str,
        scope_type: str,
        scope_value: str,
        indent: int = 0,
    ) -> None:
        row = Gtk.ListBoxRow()
        row.scope_type = scope_type
        row.scope_value = scope_value

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        outer.set_margin_start(indent)
        outer.set_margin_top(4)
        outer.set_margin_bottom(4)

        line1 = Gtk.Label(label=label)
        line1.set_xalign(0)
        line2 = Gtk.Label(label=subtitle)
        line2.set_xalign(0)
        line2.add_css_class("dim-label")

        outer.append(line1)
        outer.append(line2)
        row.set_child(outer)

        self.navigator_list.append(row)

    def _select_scope_row(self, scope_type: str, scope_value: str) -> None:
        row = self.navigator_list.get_first_child()
        while row:
            if (
                getattr(row, "scope_type", None) == scope_type
                and getattr(row, "scope_value", None) == scope_value
            ):
                self.navigator_list.select_row(row)
                return
            row = row.get_next_sibling()

    def on_search_changed(self, _entry) -> None:
        self.refresh_explorer()

    def on_scope_selected(self, _listbox, row) -> None:
        if not row:
            return

        scope_type = getattr(row, "scope_type", None)
        scope_value = getattr(row, "scope_value", None)
        if not scope_type or not scope_value:
            return

        self.selected_scope_type = scope_type
        self.selected_scope_value = scope_value

        if scope_type == "session":
            self._load_session_scope(int(scope_value))
        elif scope_type == "folder":
            self._load_folder_scope(scope_value)

        self.refresh_agent_context_files()

    def _load_session_scope(self, session_id: int) -> None:
        session = self.app.db.get_session(session_id)
        if not session:
            return

        self.selected_session_id = session_id
        self.scope_title.set_text(f"{session.title}")

        custom_note = self.app.db.get_latest_note(session_id, note_type="custom")
        preferred_note = custom_note or self.app.get_preferred_note(session_id)

        note_text = preferred_note.content if preferred_note else ""
        self.current_custom_note_id = custom_note.id if custom_note else None

        self._set_notes_text(note_text)
        self.notes_view.set_editable(True)

        # Load transcript history for session
        self._clear_listbox(self.transcript_list)
        transcripts = self.app.db.get_transcripts(session_id)
        for seg in transcripts:
            self._append_transcript_bubble(
                timestamp=seg.start_time,
                text=seg.text,
                speaker=seg.speaker or "mic",
                session_label=None,
            )

        user_memos = self._extract_user_memos(note_text)
        self.app.set_user_note_cache(session_id, user_memos)

    def _load_folder_scope(self, folder: str) -> None:
        self.selected_session_id = None
        self.current_custom_note_id = None
        self.notes_view.set_editable(False)
        self.scope_title.set_text(f"{folder} (folder scope)")

        sessions = self.app.get_sessions_in_folder(folder)
        lines = [f"# Folder: {folder}", "", "This view is read-only. Select a session to edit notes.", ""]
        if not sessions:
            lines.append("No sessions in this folder.")
        else:
            for session in sessions:
                note_text = self.app.get_preferred_note_text(session.id).strip() or "(No notes yet)"
                lines.append(f"## {session.title} (ID: {session.id})")
                lines.append(note_text)
                lines.append("")

        self._set_notes_text("\n".join(lines))

        self._clear_listbox(self.transcript_list)
        for session in sessions:
            recent = self.app.db.get_latest_transcripts(session.id, count=15)
            for seg in recent:
                _, short_name = self.app.split_session_title(session.title)
                self._append_transcript_bubble(
                    timestamp=seg.start_time,
                    text=seg.text,
                    speaker=seg.speaker or "mic",
                    session_label=short_name,
                )

    # -------------------- Notes editing --------------------

    def _set_notes_text(self, text: str) -> None:
        self._suspend_note_events = True
        self.notes_buffer.set_text(text)
        self._suspend_note_events = False

    def on_notes_buffer_changed(self, _buffer) -> None:
        if self._suspend_note_events:
            return
        if not self.selected_session_id:
            return
        if not self.notes_view.get_editable():
            return

        if self._note_save_source_id is not None:
            GLib.source_remove(self._note_save_source_id)

        self._note_save_source_id = GLib.timeout_add(900, self._save_note_debounced)

    def _save_note_debounced(self) -> bool:
        self._note_save_source_id = None
        self.save_current_note()
        return False

    def save_current_note(self) -> None:
        if not self.selected_session_id:
            return

        start_iter, end_iter = self.notes_buffer.get_bounds()
        content = self.notes_buffer.get_text(start_iter, end_iter, False)

        if self.current_custom_note_id:
            self.current_custom_note_id = self.app.db.update_note(self.current_custom_note_id, content)
        else:
            existing = self.app.db.get_latest_note(self.selected_session_id, note_type="custom")
            if existing:
                self.current_custom_note_id = existing.id
                self.current_custom_note_id = self.app.db.update_note(existing.id, content)
            else:
                created = self.app.db.add_note(
                    session_id=self.selected_session_id,
                    note_type="custom",
                    content=content,
                    prompt_template="manual",
                    metadata={"source": "user"},
                )
                self.current_custom_note_id = created.id

        self.app.set_user_note_cache(self.selected_session_id, self._extract_user_memos(content))
        self.refresh_agent_context_files()

    def on_generate_now_clicked(self, _button) -> None:
        if not self.selected_session_id:
            self._append_terminal_text("No session selected for generation.\n")
            return
        self.save_current_note()
        self.app.generate_now(self.selected_session_id)

    def on_generated_note(self, session_id: int, markdown: str) -> None:
        """Receive new AI-generated notes and merge into editable document."""
        if self.selected_session_id != session_id:
            return

        start_iter, end_iter = self.notes_buffer.get_bounds()
        current = self.notes_buffer.get_text(start_iter, end_iter, False)
        merged = self._merge_ai_section(current, markdown)
        self._set_notes_text(merged)
        self.save_current_note()

    def _merge_ai_section(self, current_text: str, generated_markdown: str) -> str:
        block = f"{AI_BLOCK_START}\n{generated_markdown}\n{AI_BLOCK_END}"

        if AI_BLOCK_START in current_text and AI_BLOCK_END in current_text:
            pattern = re.compile(
                re.escape(AI_BLOCK_START) + r".*?" + re.escape(AI_BLOCK_END),
                re.DOTALL,
            )
            return pattern.sub(block, current_text, count=1)

        current = current_text.strip()
        if not current:
            return "\n".join(
                [
                    "# Meeting Notes",
                    "",
                    "## My Notes",
                    "",
                    "",
                    "## AI Notes",
                    block,
                    "",
                ]
            )

        return current_text.rstrip() + "\n\n## AI Notes\n" + block + "\n"

    def _extract_user_memos(self, content: str) -> str:
        if AI_BLOCK_START in content and AI_BLOCK_END in content:
            pattern = re.compile(
                re.escape(AI_BLOCK_START) + r".*?" + re.escape(AI_BLOCK_END),
                re.DOTALL,
            )
            content = pattern.sub("", content)
        return content.strip()

    # -------------------- Transcript rendering --------------------

    def on_transcript_added(self, session_id: int, timestamp: float, text: str, speaker: str) -> None:
        include_row = False
        session_label = None

        if self.selected_scope_type == "session" and self.selected_scope_value == str(session_id):
            include_row = True
        elif self.selected_scope_type == "folder" and self.selected_scope_value:
            session = self.app.db.get_session(session_id)
            if session:
                folder, short_name = self.app.split_session_title(session.title)
                if folder == self.selected_scope_value:
                    include_row = True
                    session_label = short_name

        if include_row:
            self._append_transcript_bubble(timestamp, text, speaker, session_label)

        self.refresh_agent_context_files()

    def _append_transcript_bubble(
        self,
        timestamp: float,
        text: str,
        speaker: str,
        session_label: Optional[str],
    ) -> None:
        row = Gtk.ListBoxRow()
        row.set_selectable(False)
        row.set_activatable(False)

        speaker_key = (speaker or "mic").lower()
        if speaker_key not in {"mic", "system", "both"}:
            speaker_key = "mic"

        outer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        if speaker_key == "mic":
            outer.set_halign(Gtk.Align.END)
        elif speaker_key == "system":
            outer.set_halign(Gtk.Align.START)
        else:
            outer.set_halign(Gtk.Align.CENTER)

        bubble = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        bubble.set_size_request(560, -1)
        bubble.add_css_class(f"bubble-{speaker_key}")

        text_label = Gtk.Label(label=text)
        text_label.set_wrap(True)
        text_label.set_xalign(0)

        time_str = time.strftime("%H:%M:%S", time.gmtime(timestamp))
        meta_parts = [time_str, speaker_key]
        if session_label:
            meta_parts.append(session_label)
        meta_label = Gtk.Label(label=" | ".join(meta_parts))
        meta_label.set_xalign(0)
        meta_label.add_css_class("dim-label")

        bubble.append(text_label)
        bubble.append(meta_label)
        outer.append(bubble)
        row.set_child(outer)

        self.transcript_list.append(row)
        self._scroll_transcript_to_end()

    def _scroll_transcript_to_end(self) -> None:
        adjustment = self.transcript_scroll.get_vadjustment()

        def _do_scroll():
            adjustment.set_value(max(0.0, adjustment.get_upper() - adjustment.get_page_size()))
            return False

        GLib.idle_add(_do_scroll)

    # -------------------- Recording controls --------------------

    def on_record_clicked(self, _button) -> None:
        dialog = Gtk.Dialog(title="Start Recording", transient_for=self, modal=True)
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Start", Gtk.ResponseType.OK)

        content = dialog.get_content_area()
        content.set_margin_start(18)
        content.set_margin_end(18)
        content.set_margin_top(18)
        content.set_margin_bottom(18)

        label = Gtk.Label(label="Session title (use folder/name for grouping):")
        label.set_xalign(0)
        content.append(label)

        default_title = f"Inbox/Recording {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        if self.selected_scope_type == "session" and self.selected_scope_value:
            selected = self.app.db.get_session(int(self.selected_scope_value))
            if selected:
                default_title = selected.title
        elif self.selected_scope_type == "folder" and self.selected_scope_value:
            default_title = f"{self.selected_scope_value}/Recording {datetime.now().strftime('%Y-%m-%d %H:%M')}"

        entry = Gtk.Entry()
        entry.set_text(default_title)
        content.append(entry)

        dialog.connect("response", self.on_record_dialog_response, entry)
        dialog.present()

    def on_record_dialog_response(self, dialog, response, entry) -> None:
        if response == Gtk.ResponseType.OK:
            title = entry.get_text().strip()
            if title:
                self.app.start_recording(title)
        dialog.close()

    def on_session_started(self, session_id: int) -> None:
        self.record_button.set_sensitive(False)
        self.pause_button.set_sensitive(True)
        self.stop_button.set_sensitive(True)
        self.pause_button.set_label("Pause")
        self.timer_active = True

        self.refresh_explorer(select_scope=("session", str(session_id)))

    def on_pause_clicked(self, button) -> None:
        if self.app.is_recording:
            self.app.pause_recording()
            button.set_label("Resume")
            self.timer_active = False
        else:
            self.app.resume_recording()
            button.set_label("Pause")
            self.timer_active = True

    def on_stop_clicked(self, _button) -> None:
        self.app.stop_recording()

    def on_recording_stopped(self) -> None:
        self.record_button.set_sensitive(True)
        self.pause_button.set_sensitive(False)
        self.stop_button.set_sensitive(False)
        self.pause_button.set_label("Pause")
        self.timer_active = False
        self.refresh_explorer()

    def update_timer(self) -> bool:
        if self.timer_active and self.app.recording_start_time:
            elapsed = time.time() - self.app.recording_start_time
            self.timer_label.set_text(time.strftime("%H:%M:%S", time.gmtime(elapsed)))
        return True

    # -------------------- Agent terminal --------------------

    def refresh_agent_context_files(self) -> None:
        active_scope_type = self.selected_scope_type
        active_scope_value = self.selected_scope_value

        if not active_scope_type or not active_scope_value:
            current = self.app.session_manager.get_current_session()
            if current:
                active_scope_type = "session"
                active_scope_value = str(current.id)
            else:
                self.session_context_file.write_text("No active session.\n")
                self.scope_context_file.write_text("No selected scope.\n")
                self.context_label.set_text(f"Context: {self.scope_context_file}")
                return

        session_context = "No active session.\n"
        current_session = self.app.session_manager.get_current_session()
        if current_session:
            session_context = self.app.build_session_context(current_session.id)
        elif active_scope_type == "session":
            session_context = self.app.build_session_context(int(active_scope_value))

        scope_context = self.app.build_scope_context(active_scope_type, active_scope_value)

        self.session_context_file.write_text(session_context)
        self.scope_context_file.write_text(scope_context)

        self.context_label.set_text(
            f"Scope context: {self.scope_context_file} | Session context: {self.session_context_file}"
        )

    def on_run_command_clicked(self, _button) -> None:
        cmd = self.command_entry.get_text().strip()
        if not cmd:
            return

        if self.agent_process and self.agent_process.poll() is None:
            self._append_terminal_text("A command is already running. Interrupt it first.\n")
            return

        self.refresh_agent_context_files()
        self._start_agent_command(cmd)

    def _start_agent_command(self, cmd: str) -> None:
        env = os.environ.copy()
        env["OMARCHY_SCOPE_CONTEXT_FILE"] = str(self.scope_context_file)
        env["OMARCHY_SESSION_CONTEXT_FILE"] = str(self.session_context_file)
        env["OMARCHY_ACTIVE_SCOPE_TYPE"] = self.selected_scope_type or "session"
        env["OMARCHY_ACTIVE_SCOPE_VALUE"] = self.selected_scope_value or ""

        master_fd, slave_fd = pty.openpty()

        self._append_terminal_text(f"$ {cmd}\n")
        self.agent_process = subprocess.Popen(
            cmd,
            shell=True,
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
            cwd=str(Path.home()),
            env=env,
            close_fds=True,
            start_new_session=True,
        )

        os.close(slave_fd)
        self.agent_master_fd = master_fd

        self.agent_reader_thread = threading.Thread(target=self._read_agent_output_loop, daemon=True)
        self.agent_reader_thread.start()

        lower_cmd = cmd.lower()
        if "codex" in lower_cmd or "claude" in lower_cmd:
            hint = (
                "Context available via environment variables:\n"
                f"  OMARCHY_SCOPE_CONTEXT_FILE={self.scope_context_file}\n"
                f"  OMARCHY_SESSION_CONTEXT_FILE={self.session_context_file}\n"
            )
            self._send_to_agent_stdin(hint, append_newline=True)

    def _read_agent_output_loop(self) -> None:
        if self.agent_master_fd is None:
            return

        try:
            while True:
                try:
                    chunk = os.read(self.agent_master_fd, 4096)
                except OSError:
                    break

                if not chunk:
                    break

                text = ANSI_ESCAPE_RE.sub("", chunk.decode(errors="replace"))
                GLib.idle_add(self._append_terminal_text, text)
        finally:
            if self.agent_process:
                try:
                    code = self.agent_process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    code = self.agent_process.poll()
                GLib.idle_add(self._append_terminal_text, f"\n[process exited with {code}]\n")

            if self.agent_master_fd is not None:
                try:
                    os.close(self.agent_master_fd)
                except OSError:
                    pass
                self.agent_master_fd = None

    def on_send_input_clicked(self, *_args) -> None:
        text = self.stdin_entry.get_text()
        if not text:
            return
        self.stdin_entry.set_text("")
        self._send_to_agent_stdin(text, append_newline=True)

    def _send_to_agent_stdin(self, text: str, append_newline: bool = False) -> None:
        if self.agent_master_fd is None:
            self._append_terminal_text("No running command to send input to.\n")
            return

        payload = text + ("\n" if append_newline else "")
        try:
            os.write(self.agent_master_fd, payload.encode())
        except OSError as exc:
            self._append_terminal_text(f"Failed to send input: {exc}\n")

    def on_interrupt_command_clicked(self, _button) -> None:
        if not self.agent_process or self.agent_process.poll() is not None:
            self._append_terminal_text("No running command.\n")
            return

        try:
            os.killpg(self.agent_process.pid, signal.SIGINT)
            self._append_terminal_text("^C\n")
        except OSError as exc:
            self._append_terminal_text(f"Interrupt failed: {exc}\n")

    def terminate_agent_process(self) -> None:
        """Terminate running terminal command when app exits."""
        if not self.agent_process or self.agent_process.poll() is not None:
            return
        try:
            os.killpg(self.agent_process.pid, signal.SIGTERM)
        except OSError:
            pass

    def _append_terminal_text(self, text: str) -> bool:
        end_iter = self.terminal_buffer.get_end_iter()
        self.terminal_buffer.insert(end_iter, text)
        end_iter = self.terminal_buffer.get_end_iter()
        self.terminal_view.scroll_to_iter(end_iter, 0.0, False, 0.0, 0.0)
        return False


def main():
    """Launch GUI application"""
    app = NotesApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
