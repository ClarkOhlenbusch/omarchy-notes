"""CLI entry point for omarchy-notes"""

import sys
import time
from datetime import datetime
from pathlib import Path

import click
from loguru import logger
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from omarchy_notes.audio import AudioCapture
from omarchy_notes.core import get_config
from omarchy_notes.storage import Database
from omarchy_notes.storage.models import SessionStatus
from omarchy_notes.transcription import TranscriptionEngine
from omarchy_notes.transcription.engine import AudioBuffer

console = Console()


def setup_logging(log_level: str = "INFO"):
    """Configure logging"""
    logger.remove()
    logger.add(
        sys.stderr,
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>",
        level=log_level,
    )


@click.group()
@click.option("--config", type=click.Path(), help="Path to config file")
@click.option("--log-level", default="INFO", help="Logging level")
def cli(config, log_level):
    """Omarchy Notes - Local AI Note-Taking Application"""
    setup_logging(log_level)

    # Load config
    if config:
        cfg = get_config()
        cfg.load(Path(config))


@cli.command()
@click.argument("title")
@click.option("--device", type=int, help="Audio device index")
@click.option("--list-devices", is_flag=True, help="List available audio devices")
def record(title, device, list_devices):
    """Start recording a new session"""
    config = get_config()

    # Initialize database
    db_path = config.get_data_dir() / "notes.db"
    db = Database(db_path)
    db.initialize()

    # List devices if requested
    audio = AudioCapture(
        sample_rate=config.audio.sample_rate,
        channels=config.audio.channels,
        chunk_size=config.audio.chunk_size,
    )

    if list_devices:
        console.print("\n[bold]Available Audio Devices:[/bold]")
        devices = audio.list_devices()
        for dev in devices:
            if dev["max_input_channels"] > 0:
                console.print(
                    f"  [{dev['index']}] {dev['name']} "
                    f"({dev['max_input_channels']} channels, {dev['default_sample_rate']} Hz)"
                )
        return

    # Create session
    session = db.create_session(title)
    console.print(f"\n[green]Started session:[/green] {title} (ID: {session.id})")

    # Initialize transcription
    transcription = TranscriptionEngine(
        model_size=config.transcription.model,
        device=config.transcription.device,
        compute_type=config.transcription.compute_type,
        vad_enabled=config.transcription.vad_enabled,
        vad_threshold=config.transcription.vad_threshold,
        sample_rate=config.audio.sample_rate,
    )

    # Audio buffer for chunking
    buffer = AudioBuffer(
        chunk_duration=config.transcription.chunk_duration,
        overlap_duration=config.transcription.overlap_duration,
        sample_rate=config.audio.sample_rate,
    )

    # Track transcript for display
    transcript_lines = []
    last_update = time.time()

    def create_display():
        """Create rich display"""
        table = Table.grid(padding=(0, 1))
        table.add_column(style="cyan", justify="right", width=10)
        table.add_column(style="white")

        for line in transcript_lines[-15:]:  # Show last 15 lines
            timestamp, text = line
            table.add_row(f"[{timestamp}]", text)

        elapsed = time.time() - session.start_time.timestamp()
        duration_str = time.strftime("%H:%M:%S", time.gmtime(elapsed))

        return Panel(
            table,
            title=f"[bold]{title}[/bold]",
            subtitle=f"Recording: {duration_str} | Press Ctrl+C to stop",
            border_style="green",
        )

    def on_transcript(segments):
        """Handle transcription results"""
        nonlocal last_update

        for segment in segments:
            # Save to database
            db.add_transcript(
                session_id=session.id,
                start_time=segment["start"],
                end_time=segment["end"],
                text=segment["text"],
                confidence=segment["confidence"],
            )

            # Add to display
            timestamp = time.strftime("%H:%M:%S", time.gmtime(segment["start"]))
            transcript_lines.append((timestamp, segment["text"]))

        last_update = time.time()

    try:
        # Start audio capture
        audio_capture = AudioCapture(
            sample_rate=config.audio.sample_rate,
            channels=config.audio.channels,
            chunk_size=config.audio.chunk_size,
            device_index=device,
        )

        console.print("[yellow]Initializing audio capture...[/yellow]")
        audio_capture.start()

        console.print("[green]Recording started. Speak into your microphone.[/green]\n")

        # Live display
        with Live(create_display(), refresh_per_second=2, console=console) as live:
            while True:
                # Read audio
                audio_data = audio_capture.read(timeout=0.1)
                if audio_data is not None:
                    # Add to buffer
                    result = buffer.add(audio_data)
                    if result:
                        chunk, timestamp = result
                        # Transcribe asynchronously
                        transcription.transcribe_async(chunk, on_transcript)

                # Update display
                live.update(create_display())

                # Small sleep to prevent CPU spinning
                time.sleep(0.05)

    except KeyboardInterrupt:
        console.print("\n\n[yellow]Stopping recording...[/yellow]")

        # Flush remaining audio
        result = buffer.flush()
        if result:
            chunk, timestamp = result
            segments = transcription.transcribe_audio(chunk)
            on_transcript(segments)

        # Stop capture
        audio_capture.stop()
        audio_capture.close()

        # Update session
        db.update_session_status(session.id, SessionStatus.COMPLETED, datetime.now())

        # Show summary
        transcripts = db.get_transcripts(session.id)
        total_text = " ".join([t.text for t in transcripts])

        console.print(f"\n[green]Session completed![/green]")
        console.print(f"  ID: {session.id}")
        console.print(f"  Duration: {len(transcripts)} segments")
        console.print(f"  Total words: {len(total_text.split())}")

    finally:
        transcription.close()
        db.close()


@cli.command()
@click.option("--limit", default=10, help="Number of sessions to list")
@click.option("--status", help="Filter by status (active/paused/completed)")
def list(limit, status):
    """List recording sessions"""
    config = get_config()
    db_path = config.get_data_dir() / "notes.db"
    db = Database(db_path)
    db.initialize()

    status_filter = SessionStatus(status) if status else None
    sessions = db.list_sessions(limit=limit, status=status_filter)

    if not sessions:
        console.print("[yellow]No sessions found[/yellow]")
        return

    table = Table(title="Recording Sessions")
    table.add_column("ID", style="cyan")
    table.add_column("Title", style="green")
    table.add_column("Start Time", style="blue")
    table.add_column("Duration", style="magenta")
    table.add_column("Status", style="yellow")

    for session in sessions:
        duration = "N/A"
        if session.end_time:
            delta = session.end_time - session.start_time
            duration = str(delta).split(".")[0]

        table.add_row(
            str(session.id),
            session.title,
            session.start_time.strftime("%Y-%m-%d %H:%M:%S"),
            duration,
            session.status.value,
        )

    console.print(table)
    db.close()


@cli.command()
@click.argument("session_id", type=int)
def show(session_id):
    """Show session details"""
    config = get_config()
    db_path = config.get_data_dir() / "notes.db"
    db = Database(db_path)
    db.initialize()

    session = db.get_session(session_id)
    if not session:
        console.print(f"[red]Session {session_id} not found[/red]")
        return

    # Show session info
    console.print(f"\n[bold]Session {session.id}: {session.title}[/bold]")
    console.print(f"Status: {session.status.value}")
    console.print(f"Started: {session.start_time}")
    if session.end_time:
        console.print(f"Ended: {session.end_time}")

    # Show transcripts
    transcripts = db.get_transcripts(session_id)
    console.print(f"\n[bold]Transcript ({len(transcripts)} segments):[/bold]\n")

    for t in transcripts:
        timestamp = time.strftime("%H:%M:%S", time.gmtime(t.start_time))
        console.print(f"[cyan][{timestamp}][/cyan] {t.text}")

    db.close()


@cli.command()
@click.argument("query")
@click.option("--limit", default=20, help="Maximum results")
def search(query, limit):
    """Search transcripts and notes"""
    config = get_config()
    db_path = config.get_data_dir() / "notes.db"
    db = Database(db_path)
    db.initialize()

    console.print(f"\n[bold]Searching for:[/bold] {query}\n")

    # Search transcripts
    transcript_results = db.search_transcripts(query, limit=limit)
    if transcript_results:
        console.print(f"[green]Found {len(transcript_results)} transcript matches:[/green]\n")
        for segment, rank in transcript_results[:5]:
            session = db.get_session(segment.session_id)
            timestamp = time.strftime("%H:%M:%S", time.gmtime(segment.start_time))
            console.print(f"[cyan]Session {session.id} - {session.title}[/cyan]")
            console.print(f"[dim][{timestamp}][/dim] {segment.text}\n")

    # Search notes
    note_results = db.search_notes(query, limit=limit)
    if note_results:
        console.print(f"[green]Found {len(note_results)} note matches:[/green]\n")
        for note, rank in note_results[:5]:
            session = db.get_session(note.session_id)
            console.print(f"[cyan]Session {session.id} - {session.title}[/cyan]")
            console.print(f"[dim]{note.note_type.value}[/dim]")
            console.print(f"{note.content}\n")

    if not transcript_results and not note_results:
        console.print("[yellow]No results found[/yellow]")

    db.close()


def main():
    """Main entry point"""
    cli()


if __name__ == "__main__":
    main()
