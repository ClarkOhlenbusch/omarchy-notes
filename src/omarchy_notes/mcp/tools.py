"""MCP tools for querying notes"""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from mcp.server import Server
from mcp.types import Tool, TextContent
from pydantic import BaseModel, Field

from omarchy_notes.core import get_config
from omarchy_notes.storage import Database
from omarchy_notes.storage.models import SessionStatus


class GetLiveTranscriptArgs(BaseModel):
    """Arguments for get_live_transcript tool"""

    limit: int = Field(default=50, description="Maximum number of recent segments to return")
    since_timestamp: Optional[float] = Field(
        default=None, description="Only return segments after this timestamp"
    )


class SearchMeetingsArgs(BaseModel):
    """Arguments for search_meetings tool"""

    query: str = Field(description="Search query (FTS5 syntax)")
    limit: int = Field(default=20, description="Maximum number of results")


class GetMeetingDetailsArgs(BaseModel):
    """Arguments for get_meeting_details tool"""

    session_id: int = Field(description="Session ID")


class GenerateMeetingNotesArgs(BaseModel):
    """Arguments for generate_meeting_notes tool"""

    session_id: int = Field(description="Session ID")
    note_type: str = Field(
        default="summary", description="Type of note (summary/action_items/key_points)"
    )


class ListSessionsArgs(BaseModel):
    """Arguments for list_sessions tool"""

    limit: int = Field(default=20, description="Maximum number of sessions")
    status: Optional[str] = Field(default=None, description="Filter by status")


class UpdateSessionArgs(BaseModel):
    """Arguments for update_session tool"""

    session_id: int = Field(description="Session ID")
    title: Optional[str] = Field(default=None, description="New title")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Metadata to merge")


def get_database() -> Database:
    """Get database instance"""
    config = get_config()
    db_path = config.get_data_dir() / "notes.db"
    db = Database(db_path)
    db.initialize()
    return db


def register_tools(server: Server):
    """Register all MCP tools"""

    @server.list_tools()
    async def list_tools() -> List[Tool]:
        """List available tools"""
        return [
            Tool(
                name="get_live_transcript",
                description="Get the live transcript of the currently active recording session",
                inputSchema=GetLiveTranscriptArgs.model_json_schema(),
            ),
            Tool(
                name="search_meetings",
                description="Search across all meeting transcripts and notes using full-text search",
                inputSchema=SearchMeetingsArgs.model_json_schema(),
            ),
            Tool(
                name="get_meeting_details",
                description="Get full details of a specific meeting session including transcripts and notes",
                inputSchema=GetMeetingDetailsArgs.model_json_schema(),
            ),
            Tool(
                name="generate_meeting_notes",
                description="Trigger note generation for a meeting (summary, action items, or key points)",
                inputSchema=GenerateMeetingNotesArgs.model_json_schema(),
            ),
            Tool(
                name="list_sessions",
                description="List recent meeting sessions with optional status filtering",
                inputSchema=ListSessionsArgs.model_json_schema(),
            ),
            Tool(
                name="update_session",
                description="Update session metadata (title, tags, etc.)",
                inputSchema=UpdateSessionArgs.model_json_schema(),
            ),
        ]

    @server.call_tool()
    async def call_tool(name: str, arguments: Dict[str, Any]) -> List[TextContent]:
        """Handle tool calls"""
        db = get_database()

        try:
            if name == "get_live_transcript":
                args = GetLiveTranscriptArgs(**arguments)
                session = db.get_active_session()

                if not session:
                    return [TextContent(type="text", text="No active recording session")]

                if args.since_timestamp is not None:
                    transcripts = db.get_transcripts(session.id, since_time=args.since_timestamp)
                else:
                    transcripts = db.get_latest_transcripts(session.id, count=args.limit)

                if not transcripts:
                    return [
                        TextContent(
                            type="text",
                            text=f"Active session: {session.title}\nNo transcripts yet.",
                        )
                    ]

                lines = [f"Active Session: {session.title}", f"Session ID: {session.id}", ""]
                for t in transcripts:
                    timestamp = datetime.fromtimestamp(t.start_time).strftime("%H:%M:%S")
                    lines.append(f"[{timestamp}] {t.text}")

                return [TextContent(type="text", text="\n".join(lines))]

            elif name == "search_meetings":
                args = SearchMeetingsArgs(**arguments)

                transcript_results = db.search_transcripts(args.query, limit=args.limit)
                note_results = db.search_notes(args.query, limit=args.limit)

                lines = [f"Search Results for: {args.query}", ""]

                if transcript_results:
                    lines.append(f"Transcript Matches ({len(transcript_results)}):")
                    lines.append("-" * 50)
                    for segment, rank in transcript_results[:10]:
                        session = db.get_session(segment.session_id)
                        timestamp = datetime.fromtimestamp(segment.start_time).strftime(
                            "%H:%M:%S"
                        )
                        lines.append(f"\nSession: {session.title} (ID: {session.id})")
                        lines.append(f"[{timestamp}] {segment.text}")

                if note_results:
                    lines.append(f"\n\nNote Matches ({len(note_results)}):")
                    lines.append("-" * 50)
                    for note, rank in note_results[:10]:
                        session = db.get_session(note.session_id)
                        lines.append(f"\nSession: {session.title} (ID: {session.id})")
                        lines.append(f"Type: {note.note_type.value}")
                        lines.append(note.content)

                if not transcript_results and not note_results:
                    lines.append("No results found")

                return [TextContent(type="text", text="\n".join(lines))]

            elif name == "get_meeting_details":
                args = GetMeetingDetailsArgs(**arguments)
                session = db.get_session(args.session_id)

                if not session:
                    return [TextContent(type="text", text=f"Session {args.session_id} not found")]

                lines = [
                    f"Session: {session.title}",
                    f"ID: {session.id}",
                    f"Status: {session.status.value}",
                    f"Started: {session.start_time}",
                ]

                if session.end_time:
                    lines.append(f"Ended: {session.end_time}")

                # Get transcripts
                transcripts = db.get_transcripts(args.session_id)
                lines.append(f"\nTranscripts ({len(transcripts)} segments):")
                lines.append("-" * 50)
                for t in transcripts:
                    timestamp = datetime.fromtimestamp(t.start_time).strftime("%H:%M:%S")
                    lines.append(f"[{timestamp}] {t.text}")

                # Get notes
                notes = db.get_notes(args.session_id)
                if notes:
                    lines.append(f"\nGenerated Notes ({len(notes)}):")
                    lines.append("-" * 50)
                    for note in notes:
                        lines.append(f"\n{note.note_type.value.upper()}:")
                        lines.append(note.content)

                return [TextContent(type="text", text="\n".join(lines))]

            elif name == "generate_meeting_notes":
                args = GenerateMeetingNotesArgs(**arguments)

                # This would trigger actual generation - for now just return a placeholder
                return [
                    TextContent(
                        type="text",
                        text=f"Note generation triggered for session {args.session_id} "
                        f"(type: {args.note_type}). This feature requires the llama.cpp model to be installed.",
                    )
                ]

            elif name == "list_sessions":
                args = ListSessionsArgs(**arguments)
                status_filter = SessionStatus(args.status) if args.status else None
                sessions = db.list_sessions(limit=args.limit, status=status_filter)

                if not sessions:
                    return [TextContent(type="text", text="No sessions found")]

                lines = ["Recent Sessions:", ""]
                for session in sessions:
                    duration = "Active"
                    if session.end_time:
                        delta = session.end_time - session.start_time
                        duration = str(delta).split(".")[0]

                    lines.append(
                        f"[{session.id}] {session.title} - {session.status.value} - {duration}"
                    )
                    lines.append(f"    Started: {session.start_time}")

                return [TextContent(type="text", text="\n".join(lines))]

            elif name == "update_session":
                args = UpdateSessionArgs(**arguments)
                db.update_session(args.session_id, title=args.title, metadata=args.metadata)

                return [
                    TextContent(
                        type="text", text=f"Session {args.session_id} updated successfully"
                    )
                ]

            else:
                return [TextContent(type="text", text=f"Unknown tool: {name}")]

        finally:
            db.close()
