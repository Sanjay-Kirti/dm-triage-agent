"""
State management module for DM Triage Agent.
SQLite-based persistence for registrations, threads, pending approvals, digest, deduplication.
"""

import sqlite3
import config
from contextlib import contextmanager


@contextmanager
def get_connection(db_path=None):
    """Context manager for database connections."""
    path = db_path or config.DB_PATH
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path=None):
    """Initialize database schema with all 6 tables."""
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        
        # Table 1: registrations
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS registrations (
                role TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL
            )
        """)
        
        # Table 2: ig_threads
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ig_threads (
                igsid TEXT PRIMARY KEY,
                sender_name TEXT,
                last_msg TEXT,
                class TEXT,
                status TEXT
            )
        """)
        
        # Table 3: pending
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pending (
                kind TEXT PRIMARY KEY,
                igsid TEXT NOT NULL,
                reply_text TEXT NOT NULL
            )
        """)
        
        # Table 4: digest
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS digest (
                ts REAL NOT NULL,
                class TEXT,
                sender TEXT,
                summary TEXT
            )
        """)
        
        # Table 5: seen_messages
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS seen_messages (
                message_id TEXT PRIMARY KEY
            )
        """)
        
        # Table 6: meta
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)


# Registration functions
def set_registration(role, conversation_id, db_path=None):
    """Save or update a registration mapping role to conversation_id."""
    with get_connection(db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO registrations (role, conversation_id) VALUES (?, ?)",
            (role, conversation_id)
        )


def get_registration(role, db_path=None):
    """Get conversation_id for a registered role. Returns None if not found."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "SELECT conversation_id FROM registrations WHERE role = ?",
            (role,)
        )
        row = cursor.fetchone()
        return row["conversation_id"] if row else None


# Instagram thread functions
def upsert_thread(igsid, sender_name=None, last_msg=None, class_=None, status=None, db_path=None):
    """Insert or update an Instagram thread."""
    with get_connection(db_path) as conn:
        # Check if thread exists
        cursor = conn.execute("SELECT * FROM ig_threads WHERE igsid = ?", (igsid,))
        existing = cursor.fetchone()
        
        if existing:
            # Update only provided fields
            updates = []
            params = []
            if sender_name is not None:
                updates.append("sender_name = ?")
                params.append(sender_name)
            if last_msg is not None:
                updates.append("last_msg = ?")
                params.append(last_msg)
            if class_ is not None:
                updates.append("class = ?")
                params.append(class_)
            if status is not None:
                updates.append("status = ?")
                params.append(status)
            
            if updates:
                params.append(igsid)
                conn.execute(
                    f"UPDATE ig_threads SET {', '.join(updates)} WHERE igsid = ?",
                    params
                )
        else:
            # Insert new thread
            conn.execute(
                "INSERT INTO ig_threads (igsid, sender_name, last_msg, class, status) VALUES (?, ?, ?, ?, ?)",
                (igsid, sender_name, last_msg, class_, status)
            )


def get_thread(igsid, db_path=None):
    """Get thread data for an igsid. Returns dict or None."""
    with get_connection(db_path) as conn:
        cursor = conn.execute("SELECT * FROM ig_threads WHERE igsid = ?", (igsid,))
        row = cursor.fetchone()
        if row:
            return {
                "igsid": row["igsid"],
                "sender_name": row["sender_name"],
                "last_msg": row["last_msg"],
                "class": row["class"],
                "status": row["status"]
            }
        return None


# Pending approval functions
def set_pending(kind, igsid, reply_text, db_path=None):
    """Save a pending approval (hot_lead or customer)."""
    with get_connection(db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO pending (kind, igsid, reply_text) VALUES (?, ?, ?)",
            (kind, igsid, reply_text)
        )


def pop_pending(kind, db_path=None):
    """Retrieve and delete a pending approval. Returns dict or None."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "SELECT kind, igsid, reply_text FROM pending WHERE kind = ?",
            (kind,)
        )
        row = cursor.fetchone()
        if row:
            result = {
                "kind": row["kind"],
                "igsid": row["igsid"],
                "reply_text": row["reply_text"]
            }
            conn.execute("DELETE FROM pending WHERE kind = ?", (kind,))
            return result
        return None


# Digest functions
def add_digest_row(ts, class_, sender, summary, db_path=None):
    """Add a row to the digest table."""
    with get_connection(db_path) as conn:
        conn.execute(
            "INSERT INTO digest (ts, class, sender, summary) VALUES (?, ?, ?, ?)",
            (ts, class_, sender, summary)
        )


def fetch_digest_rows(db_path=None):
    """Fetch all digest rows ordered by timestamp. Returns list of dicts."""
    with get_connection(db_path) as conn:
        cursor = conn.execute("SELECT ts, class, sender, summary FROM digest ORDER BY ts")
        rows = cursor.fetchall()
        return [
            {
                "ts": row["ts"],
                "class": row["class"],
                "sender": row["sender"],
                "summary": row["summary"]
            }
            for row in rows
        ]


def clear_digest(db_path=None):
    """Clear all digest rows (used after sending digest email)."""
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM digest")


# Message deduplication functions
def is_seen(message_id, db_path=None):
    """Check if a message_id has been seen. Returns True if seen."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "SELECT 1 FROM seen_messages WHERE message_id = ?",
            (message_id,)
        )
        return cursor.fetchone() is not None


def mark_seen(message_id, db_path=None):
    """Mark a message_id as seen."""
    with get_connection(db_path) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO seen_messages (message_id) VALUES (?)",
            (message_id,)
        )


# Metadata functions
def get_meta(key, db_path=None):
    """Get metadata value for key. Returns None if not found."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "SELECT value FROM meta WHERE key = ?",
            (key,)
        )
        row = cursor.fetchone()
        return row["value"] if row else None


def set_meta(key, value, db_path=None):
    """Set metadata key-value pair."""
    with get_connection(db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
            (key, value)
        )


# Digest email message ID functions
def set_digest_email_message_id(message_id, db_path=None):
    """Save the inbound email message ID for digest reply."""
    set_meta("digest_email_message_id", message_id, db_path)


def get_digest_email_message_id(db_path=None):
    """Get the saved digest email message ID. Returns None if not found."""
    return get_meta("digest_email_message_id", db_path)


if __name__ == "__main__":
    """Test block: verify all state operations with a temporary database."""
    import tempfile
    import os
    import time
    
    # Create temporary database
    fd, test_db = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    
    print("=" * 80)
    print("STATE.PY TEST - Temporary Database")
    print("=" * 80)
    print(f"Test database: {test_db}")
    print()
    
    try:
        # Test 1: Initialize database
        print("Test 1: Initialize database schema")
        init_db(test_db)
        with get_connection(test_db) as conn:
            cursor = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
            tables = [row[0] for row in cursor.fetchall()]
        expected_tables = ["digest", "ig_threads", "meta", "pending", "registrations", "seen_messages"]
        assert tables == expected_tables, f"Expected {expected_tables}, got {tables}"
        print(f"✓ PASS - Created 6 tables: {', '.join(tables)}")
        print()
        
        # Test 2: Registration set/get
        print("Test 2: Registration set/get")
        set_registration("owner_telegram", "conv_12345", test_db)
        set_registration("team_discord", "conv_67890", test_db)
        conv_id = get_registration("owner_telegram", test_db)
        assert conv_id == "conv_12345", f"Expected 'conv_12345', got {conv_id}"
        missing = get_registration("nonexistent", test_db)
        assert missing is None, f"Expected None for missing role, got {missing}"
        print("✓ PASS - Registration set/get works correctly")
        print()
        
        # Test 3: Instagram thread upsert/get
        print("Test 3: Instagram thread upsert/get")
        upsert_thread("igsid_001", sender_name="alice", last_msg="Hello", class_="customer", status="new", db_path=test_db)
        thread = get_thread("igsid_001", test_db)
        assert thread["sender_name"] == "alice", f"Expected 'alice', got {thread['sender_name']}"
        assert thread["class"] == "customer", f"Expected 'customer', got {thread['class']}"
        
        # Update existing thread
        upsert_thread("igsid_001", last_msg="Updated", class_="hot_lead", db_path=test_db)
        thread = get_thread("igsid_001", test_db)
        assert thread["sender_name"] == "alice", f"Sender should not change"
        assert thread["last_msg"] == "Updated", f"Expected 'Updated', got {thread['last_msg']}"
        assert thread["class"] == "hot_lead", f"Expected 'hot_lead', got {thread['class']}"
        
        missing_thread = get_thread("igsid_999", test_db)
        assert missing_thread is None, f"Expected None for missing thread, got {missing_thread}"
        print("✓ PASS - Thread upsert/get works correctly")
        print()
        
        # Test 4: Pending set/pop
        print("Test 4: Pending set/pop")
        set_pending("hot_lead", "igsid_002", "Great collaboration!", test_db)
        pending = pop_pending("hot_lead", test_db)
        assert pending["igsid"] == "igsid_002", f"Expected 'igsid_002', got {pending['igsid']}"
        assert pending["reply_text"] == "Great collaboration!", f"Unexpected reply text"
        
        # After pop, should be None
        pending2 = pop_pending("hot_lead", test_db)
        assert pending2 is None, f"Expected None after pop, got {pending2}"
        print("✓ PASS - Pending set/pop works correctly")
        print()
        
        # Test 5: Digest insertion/retrieval
        print("Test 5: Digest insertion/retrieval")
        ts1 = time.time()
        add_digest_row(ts1, "spam", "spammer", "Spam message about prizes", test_db)
        add_digest_row(ts1 + 1, "fan", "fanboy", "Love your content!", test_db)
        
        rows = fetch_digest_rows(test_db)
        assert len(rows) == 2, f"Expected 2 rows, got {len(rows)}"
        assert rows[0]["sender"] == "spammer", f"Expected 'spammer', got {rows[0]['sender']}"
        assert rows[1]["sender"] == "fanboy", f"Expected 'fanboy', got {rows[1]['sender']}"
        print("✓ PASS - Digest insertion/retrieval works correctly")
        print()
        
        # Test 6: Seen messages deduplication
        print("Test 6: Seen messages deduplication")
        msg_id = "msg_abc123"
        assert not is_seen(msg_id, test_db), "Message should not be seen initially"
        mark_seen(msg_id, test_db)
        assert is_seen(msg_id, test_db), "Message should be seen after marking"
        
        # Marking again should be idempotent
        mark_seen(msg_id, test_db)
        assert is_seen(msg_id, test_db), "Message should still be seen"
        print("✓ PASS - Seen messages deduplication works correctly")
        print()
        
        # Test 7: Meta set/get
        print("Test 7: Meta set/get")
        set_meta("cursor", "12345", test_db)
        set_meta("last_digest", "2026-08-15", test_db)
        cursor = get_meta("cursor", test_db)
        assert cursor == "12345", f"Expected '12345', got {cursor}"
        missing_meta = get_meta("nonexistent", test_db)
        assert missing_meta is None, f"Expected None for missing key, got {missing_meta}"
        print("✓ PASS - Meta set/get works correctly")
        print()
        
        print("=" * 80)
        print("ALL TESTS PASSED")
        print("=" * 80)
        
    finally:
        # Clean up temporary database
        if os.path.exists(test_db):
            os.remove(test_db)
            print(f"\nCleaned up temporary database: {test_db}")
