"""
Instagram webhook module for DM Triage Agent.
Handles Meta webhook verification and Instagram DM events via Graph API.
"""

import json
import threading
import requests
from flask import Flask, request, jsonify
import config
import state


# Global process_dm callback
_process_callback = None


def set_process_callback(callback):
    """
    Register a callback to process incoming DMs.
    
    Args:
        callback: function(sender_igsid, text, message_id) -> None
    """
    global _process_callback
    _process_callback = callback


def truncate_utf8(text, max_bytes):
    """
    Truncate text to fit within max_bytes when UTF-8 encoded.
    Preserves valid UTF-8 by truncating at character boundaries.
    
    Args:
        text: String to truncate
        max_bytes: Maximum UTF-8 byte length
    
    Returns:
        Truncated string that encodes to <= max_bytes
    """
    if not text:
        return text
    
    encoded = text.encode("utf-8")
    if len(encoded) <= max_bytes:
        return text
    
    # Truncate at byte boundary and decode, ignoring incomplete characters
    truncated = encoded[:max_bytes]
    
    # Decode with error handling to avoid broken UTF-8
    # Try progressively shorter lengths to find valid UTF-8 boundary
    for i in range(len(truncated), max(0, len(truncated) - 4), -1):
        try:
            return truncated[:i].decode("utf-8")
        except UnicodeDecodeError:
            continue
    
    # Fallback: return empty if we can't decode anything
    return ""


def send_ig_reply(igsid, text):
    """
    Send a reply to an Instagram user via Graph API.
    
    Args:
        igsid: Instagram-scoped ID of the recipient
        text: Message text to send
    
    Returns:
        bool: True if successful, False otherwise
    """
    # Truncate to 900 bytes UTF-8
    truncated_text = truncate_utf8(text, config.IG_TEXT_TRUNCATE_BYTES)
    
    url = f"https://graph.instagram.com/{config.IG_API_VERSION}/me/messages"
    headers = {
        "Authorization": f"Bearer {config.IG_ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }
    payload = {
        "recipient": {"id": igsid},
        "message": {"text": truncated_text}
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        
        # Log response (without token)
        if response.ok:
            print(f"[IG API] ✓ Sent reply to {igsid}: {response.json()}")
            return True
        else:
            print(f"[IG API] ✗ Failed to send reply: HTTP {response.status_code} - {response.text}")
            return False
    
    except requests.RequestException as e:
        print(f"[IG API] ✗ Request error: {e}")
        return False


def process_webhook_event(sender_igsid, text, message_id):
    """
    Process a webhook event in a background thread.
    Handles deduplication and callback invocation.
    
    Args:
        sender_igsid: Instagram-scoped sender ID
        text: Message text
        message_id: Message ID for deduplication
    """
    try:
        # Check if already seen
        if state.is_seen(message_id):
            print(f"[Webhook] Ignoring duplicate message: {message_id}")
            return
        
        # Mark as seen
        state.mark_seen(message_id)
        
        # Call registered callback
        if _process_callback:
            _process_callback(sender_igsid, text, message_id)
        else:
            print(f"[Webhook] ⚠️  No process callback registered, dropping message from {sender_igsid}")
    
    except Exception as e:
        print(f"[Webhook] ✗ Error processing event: {e}")
        import traceback
        traceback.print_exc()


def create_app():
    """Create and configure Flask app for Instagram webhooks."""
    app = Flask(__name__)
    
    @app.route("/webhook", methods=["GET"])
    def verify_webhook():
        """Handle Meta webhook verification."""
        mode = request.args.get("hub.mode")
        token = request.args.get("hub.verify_token")
        challenge = request.args.get("hub.challenge")
        
        if mode == "subscribe" and token == config.IG_VERIFY_TOKEN:
            print("[Webhook] ✓ Verification successful")
            return challenge, 200, {"Content-Type": "text/plain"}
        else:
            print("[Webhook] ✗ Verification failed")
            return "Forbidden", 403
    
    @app.route("/webhook", methods=["POST"])
    def handle_webhook():
        """Handle Instagram webhook events."""
        try:
            data = request.get_json()
            
            if not data:
                return "OK", 200
            
            # Parse Instagram messaging events
            entries = data.get("entry", [])
            
            for entry in entries:
                messaging_events = entry.get("messaging", [])
                
                for event in messaging_events:
                    # Extract sender
                    sender = event.get("sender", {})
                    sender_id = sender.get("id")
                    
                    # Extract message
                    message = event.get("message", {})
                    message_id = message.get("mid")
                    message_text = message.get("text")
                    is_echo = message.get("is_echo", False)
                    
                    # Filter: skip if no text
                    if not message_text:
                        continue
                    
                    # Filter: skip echoes
                    if is_echo or sender_id == config.MY_IG_ID:
                        print(f"[Webhook] Ignoring echo from {sender_id}")
                        continue
                    
                    # Filter: skip if missing required fields
                    if not sender_id or not message_id:
                        print(f"[Webhook] Skipping malformed event (missing sender/message_id)")
                        continue
                    
                    print(f"[Webhook] Received DM from {sender_id}: {message_text[:50]}...")
                    
                    # Process in background thread
                    thread = threading.Thread(
                        target=process_webhook_event,
                        args=(sender_id, message_text, message_id),
                        daemon=True
                    )
                    thread.start()
            
            return "OK", 200
        
        except Exception as e:
            print(f"[Webhook] ✗ Error handling webhook: {e}")
            import traceback
            traceback.print_exc()
            # Still return 200 to avoid Meta retries on our errors
            return "OK", 200
    
    return app


if __name__ == "__main__":
    """Test block: verify webhook behavior without real API calls."""
    import tempfile
    import os
    
    print("=" * 80)
    print("IG_WEBHOOK.PY TEST")
    print("=" * 80)
    print()
    
    # Create temporary database for testing
    fd, test_db = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    
    # Initialize test database
    state.init_db(test_db)
    
    try:
        # Test 1: UTF-8 truncation
        print("Test 1: UTF-8 truncation")
        
        # Test simple ASCII
        short_text = "Hello world"
        truncated = truncate_utf8(short_text, 900)
        assert truncated == short_text, "Short text should not be truncated"
        
        # Test long ASCII
        long_text = "A" * 1000
        truncated = truncate_utf8(long_text, 900)
        assert len(truncated.encode("utf-8")) <= 900, f"Truncated to {len(truncated.encode('utf-8'))} bytes"
        assert len(truncated) == 900, "ASCII should truncate to 900 chars"
        
        # Test UTF-8 multibyte characters
        emoji_text = "🔥" * 300  # Each emoji is 4 bytes
        truncated = truncate_utf8(emoji_text, 900)
        byte_len = len(truncated.encode("utf-8"))
        assert byte_len <= 900, f"Emoji text truncated to {byte_len} bytes (expected <=900)"
        assert byte_len >= 896, f"Should truncate near boundary, got {byte_len}"
        # Verify it's valid UTF-8
        assert truncated.encode("utf-8").decode("utf-8") == truncated, "Should be valid UTF-8"
        
        # Test mixed content
        mixed = "Hello 你好 🔥" * 100
        truncated = truncate_utf8(mixed, 900)
        byte_len = len(truncated.encode("utf-8"))
        assert byte_len <= 900, f"Mixed text truncated to {byte_len} bytes"
        assert truncated.encode("utf-8").decode("utf-8") == truncated, "Should be valid UTF-8"
        
        print("✓ PASS - UTF-8 truncation works correctly")
        print()
        
        # Test 2: Flask test client - GET verification
        print("Test 2: GET /webhook verification")
        app = create_app()
        app.config["TESTING"] = True
        client = app.test_client()
        
        # Valid verification
        response = client.get(
            "/webhook",
            query_string={
                "hub.mode": "subscribe",
                "hub.verify_token": config.IG_VERIFY_TOKEN,
                "hub.challenge": "test_challenge_123"
            }
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        assert response.data.decode() == "test_challenge_123", "Should echo challenge"
        
        # Invalid token
        response = client.get(
            "/webhook",
            query_string={
                "hub.mode": "subscribe",
                "hub.verify_token": "wrong_token",
                "hub.challenge": "test_challenge_456"
            }
        )
        assert response.status_code == 403, f"Expected 403 for wrong token, got {response.status_code}"
        
        print("✓ PASS - Webhook verification works correctly")
        print()
        
        # Test 3: POST webhook - echo filtering
        print("Test 3: POST /webhook - echo filtering")
        
        # Track callback invocations
        callback_invoked = []
        
        def test_callback(sender_igsid, text, message_id):
            callback_invoked.append({"sender": sender_igsid, "text": text, "msg_id": message_id})
        
        set_process_callback(test_callback)
        
        # Test echo message (is_echo=true)
        echo_payload = {
            "entry": [{
                "messaging": [{
                    "sender": {"id": "user_123"},
                    "message": {
                        "mid": "msg_echo_1",
                        "text": "Echo test",
                        "is_echo": True
                    }
                }]
            }]
        }
        response = client.post("/webhook", json=echo_payload)
        assert response.status_code == 200
        
        # Test echo from own account
        own_echo_payload = {
            "entry": [{
                "messaging": [{
                    "sender": {"id": config.MY_IG_ID},
                    "message": {
                        "mid": "msg_echo_2",
                        "text": "Own echo test"
                    }
                }]
            }]
        }
        response = client.post("/webhook", json=own_echo_payload)
        assert response.status_code == 200
        
        # Give background threads time to process
        import time
        time.sleep(0.2)
        
        assert len(callback_invoked) == 0, "Echo messages should not invoke callback"
        
        print("✓ PASS - Echo filtering works correctly")
        print()
        
        # Test 4: Valid message processing
        print("Test 4: POST /webhook - valid message")
        
        # Use a unique message_id that hasn't been seen
        import uuid
        unique_msg_id = f"msg_valid_{uuid.uuid4().hex[:8]}"
        
        valid_payload = {
            "entry": [{
                "messaging": [{
                    "sender": {"id": "user_456"},
                    "message": {
                        "mid": unique_msg_id,
                        "text": "Hello, I want to collaborate!"
                    }
                }]
            }]
        }
        response = client.post("/webhook", json=valid_payload)
        assert response.status_code == 200
        
        # Give background thread time to process
        time.sleep(0.2)
        
        assert len(callback_invoked) == 1, f"Expected 1 callback, got {len(callback_invoked)}"
        assert callback_invoked[0]["sender"] == "user_456"
        assert callback_invoked[0]["text"] == "Hello, I want to collaborate!"
        assert callback_invoked[0]["msg_id"] == unique_msg_id
        
        # Test deduplication: send same message again
        callback_invoked.clear()
        response = client.post("/webhook", json=valid_payload)
        assert response.status_code == 200
        time.sleep(0.2)
        
        assert len(callback_invoked) == 0, f"Duplicate message should not invoke callback, got {len(callback_invoked)}"
        
        print("✓ PASS - Valid message processing and deduplication work correctly")
        print()
        
        # Test 5: state.py deduplication primitives
        print("Test 5: Deduplication primitives")
        
        # Test with test database explicitly
        assert not state.is_seen("msg_test_new", test_db), "New message should not be seen"
        state.mark_seen("msg_test_new", test_db)
        assert state.is_seen("msg_test_new", test_db), "Message should now be seen"
        
        # Test idempotency
        state.mark_seen("msg_test_new", test_db)
        assert state.is_seen("msg_test_new", test_db), "Marking twice should be idempotent"
        
        print("✓ PASS - Deduplication primitives work correctly")
        print()
        
        # Test 6: Malformed POST handling
        print("Test 6: Malformed POST handling")
        
        # Empty payload
        response = client.post("/webhook", json={})
        assert response.status_code == 200, "Should return 200 even for empty payload"
        
        # Missing text
        no_text_payload = {
            "entry": [{
                "messaging": [{
                    "sender": {"id": "user_999"},
                    "message": {
                        "mid": "msg_no_text"
                    }
                }]
            }]
        }
        response = client.post("/webhook", json=no_text_payload)
        assert response.status_code == 200, "Should return 200 for missing text"
        
        # Malformed structure
        response = client.post("/webhook", json={"invalid": "structure"})
        assert response.status_code == 200, "Should return 200 for malformed data"
        
        print("✓ PASS - Malformed POST handling works correctly")
        print()
        
        print("=" * 80)
        print("ALL TESTS PASSED")
        print("=" * 80)
    
    finally:
        # Clean up temporary database
        if os.path.exists(test_db):
            os.remove(test_db)
            print(f"\nCleaned up temporary database: {test_db}")
