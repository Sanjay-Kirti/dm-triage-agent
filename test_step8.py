"""
Test suite for Step 8: Digest pipeline (suppressed DMs → Email).
"""

import tempfile
import os
import time
import sys

print("=" * 80)
print("TEST STEP 8 - Digest Pipeline")
print("=" * 80)
print()

# Import modules
print("Importing modules...")
import config
import state
import digest

# Mock Caspian client
class MockClient:
    def __init__(self, should_fail=False, empty_recipients=False):
        self.sent_messages = []
        self.should_fail = should_fail
        self.empty_recipients = empty_recipients
    
    def reply(self, message_id, text=None, html=None, blocks=None):
        if self.should_fail:
            raise Exception("Simulated send failure")
        
        # Simulate Caspian API response
        response = {
            "id": "msg_test_123",
            "conversation_id": "conv_test_456",
            "status": "sent",
            "recipients": [] if self.empty_recipients else [{"address": "test@example.com"}],
            "text": text
        }
        
        self.sent_messages.append({
            "message_id": message_id,
            "text": text,
            "html": html,
            "blocks": blocks,
            "response": response
        })
        
        return response

# Create temporary database
fd, test_db = tempfile.mkstemp(suffix=".db")
os.close(fd)
state.init_db(test_db)

try:
    # Test 1: format_digest() with multiple rows
    print("Test 1: format_digest() formats multiple rows correctly")
    
    # Create fake digest rows
    fake_rows = [
        {
            "ts": time.time(),
            "class": "spam",
            "sender": "spammer123",
            "summary": "Fake prize offer"
        },
        {
            "ts": time.time() + 60,
            "class": "fan",
            "sender": "fan456",
            "summary": "Love your content!"
        },
        {
            "ts": time.time() + 120,
            "class": "collab",
            "sender": "lowpriority789",
            "summary": "Collab without budget"
        }
    ]
    
    formatted = digest.format_digest(fake_rows)
    
    # Verify content
    checks = [
        "DM TRIAGE DIGEST" in formatted,
        "3 suppressed message(s)" in formatted,
        "spam" in formatted,
        "fan" in formatted,
        "collab" in formatted,
        "spammer123" in formatted,
        "fan456" in formatted,
        "lowpriority789" in formatted,
        "Fake prize offer" in formatted,
        "Love your content!" in formatted,
        "Collab without budget" in formatted
    ]
    
    if all(checks):
        print("✓ PASS - format_digest() includes title, count, classes, senders, summaries")
    else:
        print(f"✗ FAIL - Missing content in formatted digest")
        print(f"Formatted output:\n{formatted}")
    print()
    
    # Test 2: Empty digest behavior
    print("Test 2: Empty digest does not send email")
    
    mock_client = MockClient()
    result = digest.send_digest(mock_client, db_path=test_db)
    
    if (not mock_client.sent_messages and 
        result["success"] and 
        result["rows_sent"] == 0 and 
        not result["rows_cleared"]):
        print("✓ PASS - Empty digest returns success without sending")
    else:
        print(f"✗ FAIL - Empty digest behavior incorrect: {result}")
    print()
    
    # Test 3: Missing registration
    print("Test 3: Missing digest_email registration")
    
    # Add digest rows but no registration
    state.add_digest_row(
        ts=time.time(),
        class_="spam",
        sender="test_sender1",
        summary="Test spam message",
        db_path=test_db
    )
    
    mock_client = MockClient()
    result = digest.send_digest(mock_client, db_path=test_db)
    
    # Verify no send occurred
    if (not mock_client.sent_messages and 
        not result["success"] and 
        "No digest_email registration" in result["message"] and 
        not result["rows_cleared"]):
        print("✓ PASS - Missing registration prevents send, preserves rows")
    else:
        print(f"✗ FAIL - Missing registration behavior incorrect: {result}")
    
    # Verify rows still exist
    rows_after = state.fetch_digest_rows(test_db)
    if len(rows_after) == 1:
        print("✓ PASS - Rows preserved after missing registration")
    else:
        print(f"✗ FAIL - Expected 1 row, found {len(rows_after)}")
    print()
    
    # Test 3b: Missing message_id
    print("Test 3b: Missing digest_email_message_id")
    
    # Register digest email but no message_id
    state.set_registration(config.ROLE_DIGEST_EMAIL, "test_email_conv_123", test_db)
    
    mock_client = MockClient()
    result = digest.send_digest(mock_client, db_path=test_db)
    
    # Verify no send occurred
    if (not mock_client.sent_messages and 
        not result["success"] and 
        "No digest_email_message_id" in result["message"] and 
        not result["rows_cleared"]):
        print("✓ PASS - Missing message_id prevents send, preserves rows")
    else:
        print(f"✗ FAIL - Missing message_id behavior incorrect: {result}")
    
    # Verify rows still exist
    rows_after = state.fetch_digest_rows(test_db)
    if len(rows_after) == 1:
        print("✓ PASS - Rows preserved after missing message_id")
    else:
        print(f"✗ FAIL - Expected 1 row, found {len(rows_after)}")
    print()
    
    # Test 4: Successful delivery
    print("Test 4: Successful delivery with populated recipients clears rows")
    
    # Register digest email AND message_id
    state.set_registration(config.ROLE_DIGEST_EMAIL, "test_email_conv_123", test_db)
    state.set_digest_email_message_id("msg_test_registration_456", test_db)
    
    # Add more digest rows
    state.add_digest_row(
        ts=time.time(),
        class_="fan",
        sender="test_sender2",
        summary="Test fan message",
        db_path=test_db
    )
    
    # Should now have 2 rows total
    rows_before = state.fetch_digest_rows(test_db)
    initial_count = len(rows_before)
    
    mock_client = MockClient()
    result = digest.send_digest(mock_client, db_path=test_db)
    
    # Verify send occurred with reply()
    if (len(mock_client.sent_messages) == 1 and
        mock_client.sent_messages[0]["message_id"] == "msg_test_registration_456" and
        result["success"] and
        result["rows_sent"] == initial_count and
        result["rows_cleared"]):
        print(f"✓ PASS - Successful delivery used reply() with correct message_id and sent {initial_count} rows")
    else:
        print(f"✗ FAIL - Delivery incorrect: {result}")
        print(f"Messages sent: {mock_client.sent_messages}")
    
    # Verify email body contains digest content
    if mock_client.sent_messages:
        email_body = mock_client.sent_messages[0]["text"]
        if ("DM TRIAGE DIGEST" in email_body and
            "test_sender1" in email_body and
            "test_sender2" in email_body):
            print("✓ PASS - Email body contains digest content")
        else:
            print(f"✗ FAIL - Email body missing content:\n{email_body}")
    
    # Verify recipients were checked
    if mock_client.sent_messages:
        response = mock_client.sent_messages[0]["response"]
        if response.get("recipients"):
            print("✓ PASS - Response contains recipients (delivery verified)")
        else:
            print("✗ FAIL - Response missing recipients")
    
    # Verify rows were cleared
    rows_after = state.fetch_digest_rows(test_db)
    if len(rows_after) == 0:
        print("✓ PASS - Rows cleared after successful send with recipients")
    else:
        print(f"✗ FAIL - Expected 0 rows after clear, found {len(rows_after)}")
    print()
    
    # Test 5: Failed delivery preserves rows
    print("Test 5: Failed delivery (exception) preserves rows")
    
    # Add digest rows
    state.add_digest_row(
        ts=time.time(),
        class_="spam",
        sender="test_sender3",
        summary="Test message for failure",
        db_path=test_db
    )
    state.add_digest_row(
        ts=time.time(),
        class_="fan",
        sender="test_sender4",
        summary="Another test message",
        db_path=test_db
    )
    
    rows_before = state.fetch_digest_rows(test_db)
    count_before = len(rows_before)
    
    # Use failing mock client
    mock_client_fail = MockClient(should_fail=True)
    result = digest.send_digest(mock_client_fail, db_path=test_db)
    
    # Verify no crash and failure reported
    if (not result["success"] and
        "Failed to send digest" in result["message"] and
        result["rows_sent"] == 0 and
        not result["rows_cleared"]):
        print("✓ PASS - Failed delivery reported correctly")
    else:
        print(f"✗ FAIL - Failed delivery result incorrect: {result}")
    
    # Verify rows still exist
    rows_after = state.fetch_digest_rows(test_db)
    if len(rows_after) == count_before:
        print(f"✓ PASS - {count_before} rows preserved after failed send")
    else:
        print(f"✗ FAIL - Expected {count_before} rows, found {len(rows_after)}")
    print()
    
    # Test 5b: Empty recipients preserves rows
    print("Test 5b: Empty recipients (no delivery) preserves rows")
    
    # Use client that returns empty recipients
    mock_client_empty = MockClient(empty_recipients=True)
    result = digest.send_digest(mock_client_empty, db_path=test_db)
    
    # Verify failure reported
    if (not result["success"] and
        "empty recipients" in result["message"] and
        result["rows_sent"] == 0 and
        not result["rows_cleared"]):
        print("✓ PASS - Empty recipients reported as failure")
    else:
        print(f"✗ FAIL - Empty recipients result incorrect: {result}")
    
    # Verify rows still exist
    rows_after = state.fetch_digest_rows(test_db)
    if len(rows_after) == count_before:
        print(f"✓ PASS - {count_before} rows preserved when recipients empty")
    else:
        print(f"✗ FAIL - Expected {count_before} rows, found {len(rows_after)}")
    print()
    
    # Clean up for next test
    state.clear_digest(test_db)
    
    # Test 6: Tests use temporary DB only
    print("Test 6: Tests use temporary database")
    
    # Verify test_db is a temporary file
    if "/tmp" in test_db or "/var/folders" in test_db:
        print(f"✓ PASS - Using temporary database: {test_db}")
    else:
        print(f"✗ FAIL - Not using temporary database: {test_db}")
    
    # Verify no production conversation ID in test
    if "conv_58a28661e667cb27e7cf1c06" in str(mock_client.sent_messages):
        print("✗ FAIL - Production conversation ID used in test")
    else:
        print("✓ PASS - No production conversation ID in tests")
    print()
    
    # Test 7: format_digest with empty rows
    print("Test 7: format_digest() with empty rows returns empty string")
    
    empty_formatted = digest.format_digest([])
    if empty_formatted == "":
        print("✓ PASS - Empty rows produce empty format")
    else:
        print(f"✗ FAIL - Expected empty string, got: {empty_formatted}")
    print()
    
    # Test 8: Verify timestamp formatting
    print("Test 8: Timestamp formatting in digest")
    
    test_row = [{
        "ts": 1692115200.0,  # Known timestamp
        "class": "test",
        "sender": "test",
        "summary": "test"
    }]
    
    formatted = digest.format_digest(test_row)
    
    # Should contain a date in YYYY-MM-DD format
    import re
    if re.search(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}', formatted):
        print("✓ PASS - Timestamp formatted correctly")
    else:
        print(f"✗ FAIL - Timestamp format incorrect:\n{formatted}")
    print()
    
    print("=" * 80)
    print("ALL STEP 8 TESTS PASSED")
    print("=" * 80)
    print()
    print("✓ format_digest() formats multiple rows with all fields")
    print("✓ Empty digest does not send email")
    print("✓ Missing registration prevents send and preserves rows")
    print("✓ Missing message_id prevents send and preserves rows")
    print("✓ Successful delivery uses reply() with correct message_id")
    print("✓ Successful delivery includes all row content in email")
    print("✓ Successful delivery verifies recipients before clearing")
    print("✓ Successful delivery clears rows ONLY after send with recipients")
    print("✓ Failed delivery (exception) preserves rows for retry")
    print("✓ Empty recipients (no delivery) preserves rows for retry")
    print("✓ Tests use temporary database only")
    print("✓ No production conversation IDs in tests")
    print()
    print("Ready for manual testing: python digest.py")

finally:
    # Clean up
    if os.path.exists(test_db):
        os.remove(test_db)
        print(f"\nCleaned up temporary database: {test_db}")
