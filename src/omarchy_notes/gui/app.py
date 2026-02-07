"""Main GTK4 application"""

import sys
import time
from datetime import datetime
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, GLib, Gtk
from loguru import logger

from omarchy_notes.audio import AudioCapture
from omarchy_notes.audio.mixer import DualSourceMixer
from omarchy_notes.core import get_config
from omarchy_notes.core.events import EventBus, EventType
from omarchy_notes.core.session import SessionManager
from omarchy_notes.storage import Database
from omarchy_notes.storage.models import SessionStatus
from omarchy_notes.transcription import TranscriptionEngine
from omarchy_notes.transcription.engine import AudioBuffer


class NotesApp(Adw.Application):
    """Main application class"""

    def __init__(self):
        super().__init__(application_id="dev.omarchy.notes")
        self.window = None
        self.config = get_config()

        # Initialize components
        db_path = self.config.get_data_dir() / "notes.db"
        self.db = Database(db_path)
        self.db.initialize()

        self.event_bus = EventBus()
        self.session_manager = SessionManager(self.db, self.event_bus)

        # Audio and transcription
        self.audio_capture = None
        self.mixer = None
        self.transcription = None
        self.audio_buffer = None

        # Recording state
        self.is_recording = False
        self.recording_start_time = None

    def do_activate(self):
        """Application activation"""
        if not self.window:
            self.window = MainWindow(application=self, app_instance=self)
        self.window.present()

    def start_recording(self, title: str) -> None:
        """Start a recording session"""
        if self.is_recording:
            logger.warning("Already recording")
            return

        try:
            # Create session
            self.session_manager.start_session(title)
            self.recording_start_time = time.time()

            # Initialize transcription engine
            self.transcription = TranscriptionEngine(
                model_size=self.config.transcription.model,
                device=self.config.transcription.device,
                compute_type=self.config.transcription.compute_type,
                vad_enabled=self.config.transcription.vad_enabled,
                sample_rate=self.config.audio.sample_rate,
            )

            # Initialize audio buffer
            self.audio_buffer = AudioBuffer(
                chunk_duration=self.config.transcription.chunk_duration,
                overlap_duration=self.config.transcription.overlap_duration,
                sample_rate=self.config.audio.sample_rate,
            )

            # Start audio capture (try dual-source, fallback to single)
            try:
                self.mixer = DualSourceMixer(
                    sample_rate=self.config.audio.sample_rate,
                    channels=self.config.audio.channels,
                    chunk_size=self.config.audio.chunk_size,
                    system_volume=self.config.audio.system_volume,
                    mic_volume=self.config.audio.mic_volume,
                )
                self.mixer.start(callback=self._on_audio_data)
                logger.info("Started dual-source audio capture")
            except Exception as e:
                logger.warning(f"Dual-source failed, using single mic: {e}")
                self.audio_capture = AudioCapture(
                    sample_rate=self.config.audio.sample_rate,
                    channels=self.config.audio.channels,
                    chunk_size=self.config.audio.chunk_size,
                )
                self.audio_capture.start(callback=self._on_audio_data)

            self.is_recording = True
            logger.info("Recording started")

        except Exception as e:
            logger.error(f"Failed to start recording: {e}")
            raise

    def _on_audio_data(self, audio_data):
        """Handle incoming audio data"""
        if not self.is_recording or not self.audio_buffer:
            return

        result = self.audio_buffer.add(audio_data)
        if result:
            chunk, timestamp = result
            # Transcribe asynchronously
            self.transcription.transcribe_async(chunk, self._on_transcription)

    def _on_transcription(self, segments):
        """Handle transcription results"""
        session = self.session_manager.get_current_session()
        if not session:
            return

        for segment in segments:
            # Save to database
            transcript = self.db.add_transcript(
                session_id=session.id,
                start_time=segment["start"],
                end_time=segment["end"],
                text=segment["text"],
                confidence=segment["confidence"],
            )

            # Emit event
            self.event_bus.emit(
                EventType.TRANSCRIPT_ADDED,
                {"session_id": session.id, "text": segment["text"]},
            )

            # Update UI on main thread
            GLib.idle_add(
                self.window.on_transcript_added,
                segment["start"],
                segment["text"],
            )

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
        if not self.is_recording:
            return

        self.is_recording = False

        # Flush audio buffer
        if self.audio_buffer:
            result = self.audio_buffer.flush()
            if result:
                chunk, timestamp = result
                segments = self.transcription.transcribe_audio(chunk)
                self._on_transcription(segments)

        # Stop audio capture
        if self.mixer:
            self.mixer.stop()
            self.mixer = None
        elif self.audio_capture:
            self.audio_capture.stop()
            self.audio_capture = None

        # Stop transcription
        if self.transcription:
            self.transcription.close()
            self.transcription = None

        # Complete session
        self.session_manager.stop_session()
        self.recording_start_time = None

        logger.info("Recording stopped")


class MainWindow(Adw.ApplicationWindow):
    """Main application window"""

    def __init__(self, application, app_instance):
        super().__init__(application=application, title="Omarchy Notes")
        self.app = app_instance

        self.set_default_size(1200, 800)

        # Create header bar
        header = Adw.HeaderBar()

        # Recording controls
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

        # Timer label
        self.timer_label = Gtk.Label(label="00:00:00")
        self.timer_label.add_css_class("title-2")

        # Add controls to header
        header.pack_start(self.record_button)
        header.pack_start(self.pause_button)
        header.pack_start(self.stop_button)
        header.pack_end(self.timer_label)

        # Create main content
        content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        # Paned view for transcript and notes
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        paned.set_vexpand(True)

        # Transcript view (left)
        transcript_scroll = Gtk.ScrolledWindow()
        transcript_scroll.set_hexpand(True)
        self.transcript_view = Gtk.TextView()
        self.transcript_view.set_editable(False)
        self.transcript_view.set_wrap_mode(Gtk.WrapMode.WORD)
        self.transcript_view.set_margin_start(10)
        self.transcript_view.set_margin_end(10)
        self.transcript_view.set_margin_top(10)
        self.transcript_view.set_margin_bottom(10)
        transcript_scroll.set_child(self.transcript_view)

        # Notes view (right)
        notes_scroll = Gtk.ScrolledWindow()
        notes_scroll.set_hexpand(True)
        self.notes_view = Gtk.TextView()
        self.notes_view.set_editable(False)
        self.notes_view.set_wrap_mode(Gtk.WrapMode.WORD)
        self.notes_view.set_margin_start(10)
        self.notes_view.set_margin_end(10)
        self.notes_view.set_margin_top(10)
        self.notes_view.set_margin_bottom(10)
        notes_scroll.set_child(self.notes_view)

        # Add to paned
        paned.set_start_child(transcript_scroll)
        paned.set_end_child(notes_scroll)
        paned.set_position(600)

        content_box.append(paned)

        # Set window content
        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        main_box.append(header)
        main_box.append(content_box)

        self.set_content(main_box)

        # Timer update
        self.timer_active = False
        GLib.timeout_add(1000, self.update_timer)

    def on_record_clicked(self, button):
        """Handle record button click"""
        dialog = Gtk.Dialog(title="Start Recording", transient_for=self, modal=True)
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Start", Gtk.ResponseType.OK)

        content = dialog.get_content_area()
        content.set_margin_start(20)
        content.set_margin_end(20)
        content.set_margin_top(20)
        content.set_margin_bottom(20)

        label = Gtk.Label(label="Session Title:")
        label.set_halign(Gtk.Align.START)
        content.append(label)

        entry = Gtk.Entry()
        entry.set_text(f"Recording {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        content.append(entry)

        dialog.connect("response", self.on_record_dialog_response, entry)
        dialog.present()

    def on_record_dialog_response(self, dialog, response, entry):
        """Handle record dialog response"""
        if response == Gtk.ResponseType.OK:
            title = entry.get_text()
            if title:
                self.app.start_recording(title)
                self.record_button.set_sensitive(False)
                self.pause_button.set_sensitive(True)
                self.stop_button.set_sensitive(True)
                self.timer_active = True

                # Clear views
                self.transcript_view.get_buffer().set_text("")
                self.notes_view.get_buffer().set_text("Notes will appear here...\n")

        dialog.close()

    def on_pause_clicked(self, button):
        """Handle pause button click"""
        if self.app.is_recording:
            self.app.pause_recording()
            button.set_label("Resume")
            self.timer_active = False
        else:
            self.app.resume_recording()
            button.set_label("Pause")
            self.timer_active = True

    def on_stop_clicked(self, button):
        """Handle stop button click"""
        self.app.stop_recording()
        self.record_button.set_sensitive(True)
        self.pause_button.set_sensitive(False)
        self.stop_button.set_sensitive(False)
        self.pause_button.set_label("Pause")
        self.timer_active = False

    def on_transcript_added(self, timestamp, text):
        """Handle new transcript segment"""
        buffer = self.transcript_view.get_buffer()
        end_iter = buffer.get_end_iter()

        time_str = time.strftime("%H:%M:%S", time.gmtime(timestamp))
        buffer.insert(end_iter, f"[{time_str}] {text}\n")

        # Auto-scroll
        mark = buffer.get_insert()
        self.transcript_view.scroll_to_mark(mark, 0.0, False, 0.0, 0.0)

    def update_timer(self):
        """Update timer display"""
        if self.timer_active and self.app.recording_start_time:
            elapsed = time.time() - self.app.recording_start_time
            time_str = time.strftime("%H:%M:%S", time.gmtime(elapsed))
            self.timer_label.set_text(time_str)

        return True


def main():
    """Launch GUI application"""
    app = NotesApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
