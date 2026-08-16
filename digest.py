"""
Digest module for DM Triage Agent.
Generates and sends email digests of suppressed Instagram DMs.
"""

import sys
from datetime import datetime
from caspian_sdk import CommClient
import config
import state


def format_digest(rows):
    """
    Format digest rows into an email body.
    
    Args:
        rows: List of dicts from state.fetch_digest_rows()
    
    Returns:
        str: Formatted email body
    """
    if not rows:
        return ""
    
    # Build email content
    lines = []
    lines.append("DM TRIAGE DIGEST")
    lines.append("=" * 60)
    lines.append(f"\n{len(rows)} suppressed message(s)\n")
    
    for i, row in enumerate(rows, 1):
        # Format timestamp
        ts = row["ts"]
        dt = datetime.fromtimestamp(ts)
        timestamp_str = dt.strftime("%Y-%m-%d %H:%M:%S")
        
        # Extract fields
        classification = row["class"] or "unknown"
        sender = row["sender"] or "unknown"
        summary = row["summary"] or "No summary"
        
        lines.append(f"{i}. [{timestamp_str}]")
        lines.append(f"   Classification: {classification}")
        lines.append(f"   Sender: {sender}")
        lines.append(f"   Summary: {summary}")
        lines.append("")
    
    lines.append("=" * 60)
    lines.append("\nEnd of digest")
    
    return "\n".join(lines)


def send_digest(client, db_path=None):
    """
    Send digest email via Caspian if rows exist and registration is present.
    
    Args:
        client: CommClient instance
        db_path: Optional database path (for testing)
    
    Returns:
        dict with keys:
            - success: bool
            - message: str description
            - rows_sent: int number of rows included
            - rows_cleared: bool whether rows were cleared
    """
    # Fetch digest rows
    rows = state.fetch_digest_rows(db_path=db_path)
    
    if not rows:
        print("[Digest] No digest rows to send")
        return {
            "success": True,
            "message": "No digest rows to send",
            "rows_sent": 0,
            "rows_cleared": False
        }
    
    print(f"[Digest] Found {len(rows)} digest row(s)")
    
    # Check for digest email registration
    digest_conv = state.get_registration(config.ROLE_DIGEST_EMAIL, db_path=db_path)
    
    if not digest_conv:
        print("[Digest] ⚠️  No digest_email registration found, cannot send digest")
        return {
            "success": False,
            "message": "No digest_email registration found",
            "rows_sent": 0,
            "rows_cleared": False
        }
    
    # Check for digest email message ID
    digest_message_id = state.get_digest_email_message_id(db_path=db_path)
    
    if not digest_message_id:
        print("[Digest] ⚠️  No digest_email_message_id found, cannot send digest")
        return {
            "success": False,
            "message": "No digest_email_message_id found - re-register digest email",
            "rows_sent": 0,
            "rows_cleared": False
        }
    
    print(f"[Digest] Sending to registered email conversation: {digest_conv}")
    print(f"[Digest] Using reply to message_id: {digest_message_id}")
    
    # Format digest
    email_body = format_digest(rows)
    
    # Send via Caspian using reply() instead of send_message()
    try:
        response = client.reply(digest_message_id, text=email_body)
        print(f"[Digest] API response: {response}")
        
        # Verify that recipients are populated (proof of delivery)
        recipients = response.get("recipients", [])
        
        if not recipients:
            print(f"[Digest] ⚠️  API returned empty recipients - email NOT delivered")
            return {
                "success": False,
                "message": "Email not delivered - empty recipients in response",
                "rows_sent": 0,
                "rows_cleared": False
            }
        
        print(f"[Digest] ✓ Email sent successfully to: {recipients}")
        
        # Clear rows ONLY after successful send with recipients
        state.clear_digest(db_path=db_path)
        print(f"[Digest] ✓ Cleared {len(rows)} digest row(s)")
        
        return {
            "success": True,
            "message": f"Digest sent with {len(rows)} message(s) to {len(recipients)} recipient(s)",
            "rows_sent": len(rows),
            "rows_cleared": True
        }
    
    except Exception as e:
        print(f"[Digest] ✗ Failed to send digest: {e}")
        import traceback
        traceback.print_exc()
        
        # Do NOT clear rows on failure
        return {
            "success": False,
            "message": f"Failed to send digest: {e}",
            "rows_sent": 0,
            "rows_cleared": False
        }


if __name__ == "__main__":
    """Manual execution path for sending digest."""
    print("\n" + "=" * 80)
    print("DM TRIAGE DIGEST - Manual Send")
    print("=" * 80)
    print()
    
    # Initialize database
    print("Initializing database...")
    state.init_db()
    print("✓ Database ready")
    
    # Check for digest rows
    rows = state.fetch_digest_rows()
    print(f"Found {len(rows)} digest row(s) in database")
    
    if len(rows) == 0:
        print("\nNo digest rows to send. Exiting.")
        sys.exit(0)
    
    # Check for registration
    digest_conv = state.get_registration(config.ROLE_DIGEST_EMAIL)
    if not digest_conv:
        print("\n⚠️  No digest_email registration found.")
        print("Please register an email conversation first:")
        print("  1. Send a message to the agent's email address")
        print("  2. Reply with: register digest")
        print("\nRows will remain in the database for later delivery.")
        sys.exit(1)
    
    print(f"\nDigest email registered to: {digest_conv}")
    
    # Create Caspian client
    print("\nConnecting to Caspian...")
    try:
        client = CommClient()
        print("✓ Connected")
    except Exception as e:
        print(f"✗ Failed to connect to Caspian: {e}")
        sys.exit(1)
    
    # Send digest
    print("\nSending digest...")
    result = send_digest(client)
    
    print("\n" + "=" * 80)
    print("RESULT")
    print("=" * 80)
    print(f"Success: {result['success']}")
    print(f"Message: {result['message']}")
    print(f"Rows sent: {result['rows_sent']}")
    print(f"Rows cleared: {result['rows_cleared']}")
    print("=" * 80)
    
    if result["success"]:
        print("\n✓ Digest sent successfully")
    else:
        print("\n✗ Digest send failed - rows preserved for retry")
