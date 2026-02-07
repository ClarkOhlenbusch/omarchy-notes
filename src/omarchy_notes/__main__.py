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
from omarchy_notes.generation import RECOMMENDED_MODELS
from omarchy_notes.storage import Database
from omarchy_notes.storage.models import SessionStatus
from omarchy_notes.transcription import create_transcription_engine
from omarchy_notes.transcription.engine import AudioBuffer, TranscriptDeduplicator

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
        get_config(config_path=Path(config), force_reload=True)
    else:
        get_config()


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

    # Initialize transcription engine
    transcription, transcription_engine_name = create_transcription_engine(
        engine=config.transcription.engine,
        moonshine_model=config.transcription.moonshine_model,
        model_size=config.transcription.model,
        device=config.transcription.device,
        compute_type=config.transcription.compute_type,
        vad_enabled=config.transcription.vad_enabled,
        vad_threshold=config.transcription.vad_threshold,
        sample_rate=config.audio.sample_rate,
        max_pending_tasks=config.transcription.max_pending_tasks,
        max_workers=config.transcription.max_workers,
    )
    if transcription_engine_name == "moonshine":
        console.print(f"[dim]Using Moonshine: {config.transcription.moonshine_model}[/dim]")
    else:
        console.print(f"[dim]Using faster-whisper: {config.transcription.model}[/dim]")

    # Audio buffer for chunking
    buffer = AudioBuffer(
        chunk_duration=config.transcription.chunk_duration,
        overlap_duration=config.transcription.overlap_duration,
        sample_rate=config.audio.sample_rate,
        emit_interval=config.transcription.emit_interval,
        min_chunk_duration=config.transcription.min_chunk_duration,
    )
    deduplicator = TranscriptDeduplicator()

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

        for segment in deduplicator.filter_new(segments):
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
                        # Pass sample rate for Moonshine resampling
                        if transcription_engine_name == "moonshine":
                            transcription.transcribe_async(
                                chunk,
                                on_transcript,
                                timestamp_offset=timestamp,
                                source_sample_rate=config.audio.sample_rate,
                            )
                        else:
                            transcription.transcribe_async(
                                chunk,
                                on_transcript,
                                timestamp_offset=timestamp,
                            )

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
            # Pass sample rate for Moonshine resampling
            if transcription_engine_name == "moonshine":
                segments = transcription.transcribe_audio(chunk, timestamp_offset=timestamp, source_sample_rate=config.audio.sample_rate)
            else:
                segments = transcription.transcribe_audio(chunk, timestamp_offset=timestamp)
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


@cli.group()
def models():
    """Manage local LLM models"""
    pass


@models.command("list")
def list_models():
    """List available and downloaded models"""
    from omarchy_notes.generation import ModelManager

    manager = ModelManager()

    # Downloaded models
    downloaded = manager.list_downloaded_models()
    console.print("\n[bold green]Downloaded Models:[/bold green]")
    if downloaded:
        table = Table()
        table.add_column("Model", style="green")
        table.add_column("Size", style="blue")
        table.add_column("Path", style="dim")
        for m in downloaded:
            table.add_row(m["name"], f"{m['size_mb']:.0f} MB", m["path"])
        console.print(table)
    else:
        console.print("  [dim]No models downloaded yet[/dim]")

    # Available models
    console.print("\n[bold yellow]Available Models:[/bold yellow]")
    table = Table()
    table.add_column("ID", style="cyan")
    table.add_column("Name", style="white")
    table.add_column("Size", style="blue")
    table.add_column("Context", style="magenta")
    table.add_column("Recommended", style="green")

    for model_id, info in RECOMMENDED_MODELS.items():
        is_downloaded = manager.is_model_downloaded(model_id)
        downloaded_marker = "[green]✓[/green] " if is_downloaded else ""
        table.add_row(
            model_id,
            f"{downloaded_marker}{info['name']}",
            f"~{info['size_gb']} GB",
            f"{info['context_window']:,} tokens",
            "★" if info.get("recommended") else "",
        )

    console.print(table)
    console.print("\n[dim]Use 'omarchy-notes models download <id>' to download a model[/dim]")


@models.command("download")
@click.argument("model_id")
@click.option("--quant", default="Q4_K_M", help="Quantization type")
def download_model(model_id, quant):
    """Download a model"""
    from omarchy_notes.generation import ModelManager

    manager = ModelManager()

    if manager.is_model_downloaded(model_id, quant):
        console.print(f"[green]Model {model_id} ({quant}) is already downloaded[/green]")
        return

    info = manager.get_model_info(model_id)
    if not info:
        console.print(f"[red]Unknown model: {model_id}[/red]")
        console.print(f"[dim]Available: {', '.join(RECOMMENDED_MODELS.keys())}[/dim]")
        return

    console.print(f"[yellow]Downloading {info['name']} ({quant})...[/yellow]")
    console.print(f"[dim]Size: ~{info['size_gb']} GB[/dim]")
    console.print(f"[dim]Context window: {info['context_window']:,} tokens[/dim]")

    def progress(downloaded, total):
        if total > 0:
            pct = (downloaded / total) * 100
            console.print(f"Progress: {pct:.1f}%", end="\r")

    try:
        path = manager.download_model(model_id, quant, progress_callback=progress)
        console.print(f"\n[green]Download complete: {path}[/green]")
    except Exception as e:
        console.print(f"\n[red]Download failed: {e}[/red]")


@models.command("recommend")
def recommend_model():
    """Show recommended model for your system"""
    from omarchy_notes.generation import ModelManager

    manager = ModelManager()
    recommended = manager.recommend_model()
    info = RECOMMENDED_MODELS[recommended]

    console.print("\n[bold]Recommended Model for Your System:[/bold]")
    console.print(f"  ID: [cyan]{recommended}[/cyan]")
    console.print(f"  Name: {info['name']}")
    console.print(f"  Size: ~{info['size_gb']} GB")
    console.print(f"  Context: {info['context_window']:,} tokens")
    console.print(f"\n[dim]Download with: omarchy-notes models download {recommended}[/dim]")


@cli.group()
def templates():
    """Manage note templates"""
    pass


@templates.command("list")
def list_templates():
    """List available note templates"""
    from omarchy_notes.generation import TemplateManager

    manager = TemplateManager()
    available = manager.list_templates()

    console.print("\n[bold]Available Templates:[/bold]\n")

    table = Table()
    table.add_column("ID", style="cyan")
    table.add_column("Name", style="green")
    table.add_column("Category", style="blue")
    table.add_column("Description", style="white")

    for template_id, template in sorted(available.items()):
        table.add_row(template_id, template.name, template.category, template.description)

    console.print(table)


@templates.command("show")
@click.argument("template_id")
def show_template(template_id):
    """Show template details"""
    from omarchy_notes.generation import TemplateManager

    manager = TemplateManager()
    template = manager.get_template(template_id)

    if not template:
        console.print(f"[red]Template not found: {template_id}[/red]")
        console.print(f"[dim]Available: {', '.join(manager.get_template_ids())}[/dim]")
        return

    console.print(f"\n[bold]{template.name}[/bold]")
    console.print(f"Category: {template.category}")
    console.print(f"Description: {template.description}\n")

    console.print("[bold]Sections:[/bold]")
    for section in template.sections:
        required = "[red]*[/red]" if section.required else ""
        console.print(f"  • {section.title}{required}")
        console.print(f"    [dim]{section.prompt[:60]}...[/dim]")


@cli.command()
@click.argument("session_id", type=int)
@click.option("--template", default="general", help="Template to use")
@click.option("--output", "-o", help="Output file (default: print to stdout)")
def generate_notes(session_id, template, output):
    """Generate notes for a session"""
    config = get_config()

    # Import here to avoid loading heavy dependencies unnecessarily
    from omarchy_notes.generation import NoteGeneratorV2, TemplateManager, ModelManager

    # Check model availability
    model_path = Path(config.generation.model_path).expanduser()
    if not model_path.exists():
        # Try to find any downloaded model
        manager = ModelManager()
        downloaded = manager.list_downloaded_models()
        if downloaded:
            model_path = Path(downloaded[0]["path"])
            console.print(f"[yellow]Using available model: {model_path.name}[/yellow]")
        else:
            console.print("[red]No model found. Download one with:[/red]")
            console.print("  omarchy-notes models download gemma-3-4b")
            return

    # Initialize database
    db_path = config.get_data_dir() / "notes.db"
    db = Database(db_path)
    db.initialize()

    # Get session
    session = db.get_session(session_id)
    if not session:
        console.print(f"[red]Session {session_id} not found[/red]")
        return

    # Get transcripts
    transcripts = db.get_transcripts(session_id)
    if not transcripts:
        console.print(f"[red]No transcripts found for session {session_id}[/red]")
        return

    transcript_text = "\n".join([t.text for t in transcripts])

    # Check template
    template_mgr = TemplateManager()
    if not template_mgr.get_template(template):
        console.print(f"[red]Template not found: {template}[/red]")
        return

    console.print(f"[yellow]Generating notes for session {session_id}...[/yellow]")
    console.print(f"[dim]Template: {template}[/dim]")
    console.print(f"[dim]Transcript length: {len(transcript_text)} chars[/dim]")

    try:
        # Initialize generator
        generator = NoteGeneratorV2(
            model_path=str(model_path),
            n_ctx=config.generation.n_ctx,
            n_threads=config.generation.n_threads,
            temperature=config.generation.temperature,
            max_tokens=config.generation.max_tokens,
        )

        # Generate notes
        result = generator.generate_notes(
            transcript=transcript_text,
            template_id=template,
            meeting_title=session.title,
        )

        notes_text = result["markdown"]

        # Save to file or print
        if output:
            with open(output, "w") as f:
                f.write(notes_text)
            console.print(f"[green]Notes saved to: {output}[/green]")
        else:
            console.print("\n" + "=" * 60)
            console.print(notes_text)
            console.print("=" * 60)

        # Save to database
        from omarchy_notes.storage.models import Note, NoteType
        from datetime import datetime

        note = Note(
            session_id=session_id,
            note_type=NoteType.CUSTOM,
            content=notes_text,
            generated_at=datetime.now(),
            metadata=result["metadata"],
        )
        db.create_note(note)
        console.print("[dim]Notes saved to database[/dim]")

        generator.close()

    except Exception as e:
        console.print(f"[red]Generation failed: {e}[/red]")
        logger.exception("Note generation error")

    db.close()


def main():
    """Main entry point"""
    cli()


if __name__ == "__main__":
    main()
