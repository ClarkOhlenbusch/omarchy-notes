"""SQLite database schema with FTS5"""

# Schema version for migrations
SCHEMA_VERSION = 1

CREATE_SESSIONS_TABLE = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'active',
    metadata TEXT DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

CREATE_TRANSCRIPTS_TABLE = """
CREATE TABLE IF NOT EXISTS transcripts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL,
    start_time REAL NOT NULL,
    end_time REAL NOT NULL,
    text TEXT NOT NULL,
    confidence REAL NOT NULL,
    speaker TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
);
"""

CREATE_NOTES_TABLE = """
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL,
    note_type TEXT NOT NULL,
    content TEXT NOT NULL,
    generated_at TIMESTAMP NOT NULL,
    prompt_template TEXT,
    metadata TEXT DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
);
"""

# FTS5 virtual tables for full-text search
CREATE_TRANSCRIPTS_FTS = """
CREATE VIRTUAL TABLE IF NOT EXISTS transcripts_fts USING fts5(
    text,
    speaker,
    content=transcripts,
    content_rowid=id
);
"""

CREATE_NOTES_FTS = """
CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5(
    content,
    note_type,
    content=notes,
    content_rowid=id
);
"""

# Triggers to keep FTS tables in sync
CREATE_TRANSCRIPTS_FTS_TRIGGERS = [
    """
    CREATE TRIGGER IF NOT EXISTS transcripts_ai AFTER INSERT ON transcripts BEGIN
        INSERT INTO transcripts_fts(rowid, text, speaker)
        VALUES (new.id, new.text, new.speaker);
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS transcripts_ad AFTER DELETE ON transcripts BEGIN
        DELETE FROM transcripts_fts WHERE rowid = old.id;
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS transcripts_au AFTER UPDATE ON transcripts BEGIN
        UPDATE transcripts_fts SET text = new.text, speaker = new.speaker
        WHERE rowid = new.id;
    END;
    """,
]

CREATE_NOTES_FTS_TRIGGERS = [
    """
    CREATE TRIGGER IF NOT EXISTS notes_ai AFTER INSERT ON notes BEGIN
        INSERT INTO notes_fts(rowid, content, note_type)
        VALUES (new.id, new.content, new.note_type);
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS notes_ad AFTER DELETE ON notes BEGIN
        DELETE FROM notes_fts WHERE rowid = old.id;
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS notes_au AFTER UPDATE ON notes BEGIN
        UPDATE notes_fts SET content = new.content, note_type = new.note_type
        WHERE rowid = new.id;
    END;
    """,
]

# Indexes for common queries
CREATE_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_sessions_status ON sessions(status);",
    "CREATE INDEX IF NOT EXISTS idx_sessions_start_time ON sessions(start_time DESC);",
    "CREATE INDEX IF NOT EXISTS idx_transcripts_session ON transcripts(session_id);",
    "CREATE INDEX IF NOT EXISTS idx_transcripts_time ON transcripts(session_id, start_time);",
    "CREATE INDEX IF NOT EXISTS idx_notes_session ON notes(session_id);",
    "CREATE INDEX IF NOT EXISTS idx_notes_type ON notes(session_id, note_type);",
]

# Schema metadata table
CREATE_SCHEMA_VERSION_TABLE = """
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


def get_init_queries():
    """Get all queries to initialize the database"""
    queries = [
        CREATE_SCHEMA_VERSION_TABLE,
        CREATE_SESSIONS_TABLE,
        CREATE_TRANSCRIPTS_TABLE,
        CREATE_NOTES_TABLE,
        CREATE_TRANSCRIPTS_FTS,
        CREATE_NOTES_FTS,
    ]
    queries.extend(CREATE_TRANSCRIPTS_FTS_TRIGGERS)
    queries.extend(CREATE_NOTES_FTS_TRIGGERS)
    queries.extend(CREATE_INDEXES)
    return queries
