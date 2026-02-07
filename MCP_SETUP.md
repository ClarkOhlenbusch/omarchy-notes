# MCP Integration Setup

Connect Omarchy Notes to Claude Code and other AI agents via the Model Context Protocol (MCP).

## What is MCP?

MCP (Model Context Protocol) allows AI agents to access your note-taking data through a standardized interface. Once configured, you can ask Claude Code natural language questions about your recordings.

## Quick Setup

### For Claude Code

1. **Locate your MCP config file:**

```bash
# Claude Code config location
~/.config/claude/claude_desktop_config.json
```

2. **Add Omarchy Notes server:**

Edit the config file (or use Claude Code's settings UI):

```json
{
  "mcpServers": {
    "omarchy-notes": {
      "command": "python",
      "args": [
        "/home/clark/Work/Notes/omarchy-notes/mcp-server/run_server.py"
      ],
      "description": "Local AI note-taking with real-time transcription"
    }
  }
}
```

3. **Restart Claude Code**

4. **Test the connection:**

In Claude Code, try:
```
"List my recent meetings"
"Search my notes for authentication"
```

## Available Tools

Once connected, Claude Code can use these tools:

### 1. get_live_transcript
Get real-time transcript of active recording session.

**Example queries:**
- "What are we discussing right now?"
- "Show me the current meeting transcript"
- "What was just said in the meeting?"

### 2. search_meetings
Full-text search across all transcripts and notes.

**Example queries:**
- "Search my notes for database migration"
- "Find all mentions of the API redesign"
- "When did we discuss authentication?"

### 3. get_meeting_details
Get complete details of a specific session.

**Example queries:**
- "Show me session 5 in detail"
- "What was discussed in the team standup from yesterday?"
- "Get the full transcript for session 3"

### 4. list_sessions
List recent sessions with filtering.

**Example queries:**
- "List my last 10 meetings"
- "Show all active recording sessions"
- "What meetings did I record today?"

### 5. update_session
Update session metadata (title, tags).

**Example queries:**
- "Rename session 3 to 'Q1 Planning Meeting'"
- "Add tags to session 5"
- "Update the title of my latest recording"

### 6. generate_meeting_notes
Trigger note generation (requires LLM model).

**Example queries:**
- "Generate a summary for session 2"
- "Create action items for the last meeting"
- "Extract key points from session 4"

## Usage Examples

### Live Meeting Assistance

While recording a meeting in Omarchy Notes:

```
You: "What have we covered so far in this meeting?"
Claude: [Calls get_live_transcript, shows summary]

You: "What action items have been mentioned?"
Claude: [Analyzes transcript, lists action items]
```

### Historical Search

Finding information across all recordings:

```
You: "When did we discuss the database migration?"
Claude: [Calls search_meetings with "database migration"]

You: "What were the key decisions in that meeting?"
Claude: [Calls get_meeting_details with relevant session ID]
```

### Meeting Summaries

After recording:

```
You: "Summarize my last team meeting"
Claude: [Calls list_sessions, gets latest, shows transcript/notes]

You: "Generate action items for that meeting"
Claude: [Calls generate_meeting_notes if model available]
```

## Advanced Configuration

### Custom Server Location

If you installed elsewhere:

```json
{
  "mcpServers": {
    "omarchy-notes": {
      "command": "/usr/bin/python3",
      "args": ["/path/to/your/omarchy-notes/mcp-server/run_server.py"],
      "env": {
        "PYTHONPATH": "/path/to/your/omarchy-notes/src"
      }
    }
  }
}
```

### Multiple Environments

Development vs production:

```json
{
  "mcpServers": {
    "omarchy-notes-dev": {
      "command": "python",
      "args": ["/home/user/dev/omarchy-notes/mcp-server/run_server.py"]
    },
    "omarchy-notes-prod": {
      "command": "python",
      "args": ["/home/user/prod/omarchy-notes/mcp-server/run_server.py"]
    }
  }
}
```

### With Virtual Environment

```json
{
  "mcpServers": {
    "omarchy-notes": {
      "command": "/home/clark/Work/Notes/omarchy-notes/venv/bin/python",
      "args": ["/home/clark/Work/Notes/omarchy-notes/mcp-server/run_server.py"]
    }
  }
}
```

## Verification

### Check Server is Running

The MCP server starts automatically when Claude Code launches. To verify:

```bash
# Check if server process is running
ps aux | grep run_server.py
```

### Test Manually

Run the server directly to check for errors:

```bash
cd /home/clark/Work/Notes/omarchy-notes
python mcp-server/run_server.py
```

Should wait for input (stdio server). Press Ctrl+C to exit.

### Check Logs

Enable debug logging in Claude Code settings to see MCP communication:

```json
{
  "mcpServers": {
    "omarchy-notes": {
      "command": "python",
      "args": ["/home/clark/Work/Notes/omarchy-notes/mcp-server/run_server.py"],
      "logLevel": "debug"
    }
  }
}
```

## Troubleshooting

### Server Not Found

**Error:** "MCP server omarchy-notes not found"

**Solutions:**
1. Check path in config is correct
2. Ensure run_server.py is executable: `chmod +x mcp-server/run_server.py`
3. Test running manually: `python mcp-server/run_server.py`

### Import Errors

**Error:** "ModuleNotFoundError: No module named 'omarchy_notes'"

**Solutions:**
1. Install package: `pip install -e .`
2. Or add to PYTHONPATH in config:
```json
"env": {
  "PYTHONPATH": "/home/clark/Work/Notes/omarchy-notes/src"
}
```

### Database Not Found

**Error:** "Database not found"

**Solution:**
Record at least one session first:
```bash
omarchy-notes record "test"
# Speak briefly, then Ctrl+C
```

### No Results Returned

**Problem:** Server connects but returns no data

**Solutions:**
1. Verify database has data: `omarchy-notes list`
2. Check database path in config
3. Ensure database is initialized: run any CLI command first

## Integration with Other Agents

### For Custom MCP Clients

The server implements standard MCP protocol and can work with any MCP-compatible client:

```python
from mcp.client import Client

async def main():
    client = Client()
    await client.connect_stdio(
        command="python",
        args=["mcp-server/run_server.py"]
    )

    # List available tools
    tools = await client.list_tools()

    # Call a tool
    result = await client.call_tool(
        "search_meetings",
        {"query": "authentication", "limit": 10}
    )
```

### Server API

**Available Tools:**
- `get_live_transcript(limit, since_timestamp)`
- `search_meetings(query, limit)`
- `get_meeting_details(session_id)`
- `generate_meeting_notes(session_id, note_type)`
- `list_sessions(limit, status)`
- `update_session(session_id, title, metadata)`

See `src/omarchy_notes/mcp/tools.py` for full API specification.

## Security Considerations

### Local Only

The MCP server:
- Runs locally on your machine
- Only accessible via stdio (not network)
- Requires filesystem access to database
- No authentication needed (local process)

### Data Privacy

- All data stays on your machine
- No external API calls
- Transcription and generation are local
- Database is local SQLite file

### Access Control

Claude Code (or other MCP client) can:
- Read all session data
- Search transcripts
- Update session metadata
- Trigger note generation

It cannot:
- Delete sessions
- Modify transcripts
- Access files outside data directory

## Best Practices

1. **Start recording first**: Have some data before testing MCP
2. **Use descriptive titles**: Helps Claude Code understand context
3. **Tag sessions**: Use metadata for better organization
4. **Regular searches**: Build familiarity with what's searchable
5. **Live queries**: Ask Claude Code questions during meetings

## Next Steps

- Read [USAGE.md](USAGE.md) for CLI/GUI usage
- Try example queries in Claude Code
- Explore search syntax for better results
- Set up auto-generation for AI-powered notes

## Support

Having issues? Check:
1. Server path is correct in config
2. Database exists: `ls ~/.local/share/omarchy-notes/notes.db`
3. Package installed: `pip show omarchy-notes`
4. Run server manually to see errors
5. Check Claude Code logs for MCP errors
