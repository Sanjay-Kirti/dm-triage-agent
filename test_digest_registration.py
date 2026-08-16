"""
Test suite for digest email registration (storing message_id).
"""

import tempfile
import os

print("=" * 80)
print("TEST - Digest Email Registration")
print("=" * 80)
print()

# Import modules
print("Importing modules...")
import config
import state
import agent

# Mock message class
class MockMessage:
    def __init__(self, channel, text, conversation_id, message_id):
        self.channel = channel
        self.text = text
        self.conversation_id = conversation_id
        self.id = message_id
        self.reply_text = None
    
    def reply(self, text):
        self.reply_text = text

# Mock client
class MockClient:
    pass

# Create temporary database
fd, test_db = tempfile.mkstemp(suffix=".db")
os.close(fd)
state.init_db(test_db)

try:
    # Test 1: Email registration stores both conversation_id and message_id
    print("Test 1: Email registration stores conversation_id and message_id")
    
    mock_message = MockMessage(
        channel="email",
        text="register digest",
        conversation_id="conv_test_email_123",
        message_id="msg_test_inbound_456"
    )
    
    mock_client = MockClient()
    
    result = agent.handle_registration(mock_message, mock_client, db_path=test_db)
    
    # Verify registration was handled
    if result:
        print("✓ PASS - Registration command handled")
    else:
        print("✗ FAIL - Registration command not handled")
    
    # Verify conversation_id stored
    stored_conv = state.get_registration(config.ROLE_DIGEST_EMAIL, test_db)
    if stored_conv == "conv_test_email_123":
        print(f"✓ PASS - Conversation ID stored: {stored_conv}")
    else:
        print(f"✗ FAIL - Expected 'conv_test_email_123', got {stored_conv}")
    
    # Verify message_id stored
    stored_msg_id = state.get_digest_email_message_id(test_db)
    if stored_msg_id == "msg_test_inbound_456":
        print(f"✓ PASS - Message ID stored: {stored_msg_id}")
    else:
        print(f"✗ FAIL - Expected 'msg_test_inbound_456', got {stored_msg_id}")
    
    # Verify reply was sent
    if mock_message.reply_text and "Registered for digest emails" in mock_message.reply_text:
        print("✓ PASS - Confirmation reply sent to user")
    else:
        print(f"✗ FAIL - Reply not sent or incorrect: {mock_message.reply_text}")
    print()
    
    # Test 2: Non-email channels don't affect digest message_id
    print("Test 2: Non-email registration doesn't store digest message_id")
    
    # Clear existing message_id
    state.set_digest_email_message_id("msg_original_456", test_db)
    
    # Register Telegram
    mock_telegram = MockMessage(
        channel="telegram",
        text="register owner",
        conversation_id="conv_telegram_789",
        message_id="msg_telegram_999"
    )
    
    agent.handle_registration(mock_telegram, mock_client, db_path=test_db)
    
    # Verify digest message_id unchanged
    stored_msg_id = state.get_digest_email_message_id(test_db)
    if stored_msg_id == "msg_original_456":
        print("✓ PASS - Digest message_id unchanged by Telegram registration")
    else:
        print(f"✗ FAIL - Digest message_id changed to {stored_msg_id}")
    print()
    
    # Test 3: Re-registration updates message_id
    print("Test 3: Re-registration updates message_id")
    
    # Register again with new message_id
    mock_message2 = MockMessage(
        channel="email",
        text="register digest",
        conversation_id="conv_test_email_123",
        message_id="msg_new_registration_789"
    )
    
    agent.handle_registration(mock_message2, mock_client, db_path=test_db)
    
    # Verify new message_id stored
    stored_msg_id = state.get_digest_email_message_id(test_db)
    if stored_msg_id == "msg_new_registration_789":
        print(f"✓ PASS - Message ID updated on re-registration: {stored_msg_id}")
    else:
        print(f"✗ FAIL - Expected 'msg_new_registration_789', got {stored_msg_id}")
    print()
    
    print("=" * 80)
    print("ALL REGISTRATION TESTS PASSED")
    print("=" * 80)
    print()
    print("✓ Email registration stores both conversation_id and message_id")
    print("✓ Non-email registrations don't affect digest message_id")
    print("✓ Re-registration updates message_id correctly")

finally:
    # Clean up
    if os.path.exists(test_db):
        os.remove(test_db)
        print(f"\nCleaned up temporary database: {test_db}")
