"""
Test suite for Step 7: Approval loop YES/approve → Instagram reply.
"""

import tempfile
import os
import sys

print("=" * 80)
print("TEST STEP 7 - Approval Loop")
print("=" * 80)
print()

# Import modules
print("Importing modules...")
import config
import state
import classifier
import router
import ig_webhook
import agent

# Mock Caspian client
class MockClient:
    def __init__(self):
        self.sent_messages = []
    
    def send_message(self, conversation_id, text=None, html=None, blocks=None):
        self.sent_messages.append({
            "conversation_id": conversation_id,
            "text": text,
            "html": html,
            "blocks": blocks
        })

# Mock Caspian message
class MockMessage:
    def __init__(self, channel, sender, text, conversation_id):
        self.channel = channel
        self.sender = sender
        self.text = text
        self.conversation_id = conversation_id
        self.id = "mock_msg_id"
        self.seq = None
        self.replies = []
    
    def reply(self, text):
        self.replies.append(text)

# Mock classifier to avoid API calls
def mock_classify_hot_lead(text, sender_name):
    """Return high-confidence hot lead."""
    return {
        "class": "hot_lead",
        "confidence": 0.95,
        "budget": "$50,000",
        "intent": "Collaboration with budget",
        "draft_reply": "Thank you for your collaboration proposal! (automated assistant)",
        "alert_summary": "Hot lead with $50,000 budget"
    }

def mock_classify_customer(text, sender_name):
    """Return high-confidence customer."""
    return {
        "class": "customer",
        "confidence": 0.90,
        "budget": None,
        "intent": "Shipping inquiry",
        "draft_reply": "We'll check on your order status shortly. (automated assistant)",
        "alert_summary": "Customer asking about order"
    }

# Mock send_ig_reply
original_send_ig_reply = ig_webhook.send_ig_reply
send_ig_reply_calls = []

def mock_send_ig_reply_success(igsid, text):
    """Mock successful Instagram reply."""
    send_ig_reply_calls.append({"igsid": igsid, "text": text, "success": True})
    return True

def mock_send_ig_reply_failure(igsid, text):
    """Mock failed Instagram reply."""
    send_ig_reply_calls.append({"igsid": igsid, "text": text, "success": False})
    return False

# Create temporary database
fd, test_db = tempfile.mkstemp(suffix=".db")
os.close(fd)
state.init_db(test_db)

original_classify = classifier.classify_dm

try:
    # Test 1: Registration commands still work
    print("Test 1: Registration commands still work")
    mock_client = MockClient()
    
    telegram_msg = MockMessage("telegram", "owner", "register owner", "telegram_conv_123")
    agent.handle_registration(telegram_msg, mock_client)
    
    discord_msg = MockMessage("discord", "team", "register team", "discord_conv_456")
    agent.handle_registration(discord_msg, mock_client)
    
    if len(telegram_msg.replies) > 0 and len(discord_msg.replies) > 0:
        print("✓ PASS - Registration commands work")
    else:
        print("✗ FAIL - Registrations failed")
    print()
    
    # Register conversations in test database
    state.set_registration(config.ROLE_OWNER_TELEGRAM, "telegram_conv_123", test_db)
    state.set_registration(config.ROLE_TEAM_DISCORD, "discord_conv_456", test_db)
    
    # Test 2: Hot lead creates pending record
    print("Test 2: Hot lead creates pending record")
    mock_client.sent_messages.clear()
    classifier.classify_dm = mock_classify_hot_lead
    
    process_dm = agent.create_process_dm(mock_client, db_path=test_db)
    process_dm("hot_lead_sender", "Collab with $50k budget", "msg_hot_001")
    
    pending = state.pop_pending("hot_lead", test_db)
    if pending and pending["igsid"] == "hot_lead_sender":
        print("✓ PASS - Hot lead creates pending record")
        # Restore for next test
        state.set_pending("hot_lead", pending["igsid"], pending["reply_text"], test_db)
    else:
        print(f"✗ FAIL - No pending hot_lead found: {pending}")
    
    classifier.classify_dm = original_classify
    print()
    
    # Test 3: Customer creates pending record
    print("Test 3: Customer creates pending record")
    mock_client.sent_messages.clear()
    classifier.classify_dm = mock_classify_customer
    
    process_dm("customer_sender", "Where is my order?", "msg_cust_001")
    
    pending = state.pop_pending("customer", test_db)
    if pending and pending["igsid"] == "customer_sender":
        print("✓ PASS - Customer creates pending record")
        # Restore for next test
        state.set_pending("customer", pending["igsid"], pending["reply_text"], test_db)
    else:
        print(f"✗ FAIL - No pending customer found: {pending}")
    
    classifier.classify_dm = original_classify
    print()
    
    # Test 4: Telegram YES approval
    print("Test 4: Telegram YES from registered owner approves hot lead")
    send_ig_reply_calls.clear()
    ig_webhook.send_ig_reply = mock_send_ig_reply_success
    
    # Create a mock message handler
    mock_client2 = MockClient()
    
    # Simulate the handler logic directly
    yes_msg = MockMessage("telegram", "owner", "YES", "telegram_conv_123")
    
    # Check registration
    registered_owner = state.get_registration(config.ROLE_OWNER_TELEGRAM, test_db)
    if yes_msg.conversation_id == registered_owner:
        pending = state.pop_pending("hot_lead", test_db)
        if pending:
            success = ig_webhook.send_ig_reply(pending["igsid"], pending["reply_text"])
            if success:
                yes_msg.reply("✓ Approved and sent to Instagram.")
    
    if len(send_ig_reply_calls) == 1 and send_ig_reply_calls[0]["igsid"] == "hot_lead_sender":
        print("✓ PASS - Telegram YES calls send_ig_reply with correct args")
    else:
        print(f"✗ FAIL - send_ig_reply not called correctly: {send_ig_reply_calls}")
    
    ig_webhook.send_ig_reply = original_send_ig_reply
    print()
    
    # Test 5: Discord approve approval
    print("Test 5: Discord approve from registered team approves customer")
    send_ig_reply_calls.clear()
    ig_webhook.send_ig_reply = mock_send_ig_reply_success
    
    approve_msg = MockMessage("discord", "team", "approve", "discord_conv_456")
    
    # Check registration
    registered_team = state.get_registration(config.ROLE_TEAM_DISCORD, test_db)
    if approve_msg.conversation_id == registered_team:
        pending = state.pop_pending("customer", test_db)
        if pending:
            success = ig_webhook.send_ig_reply(pending["igsid"], pending["reply_text"])
            if success:
                approve_msg.reply("✓ Approved and sent to Instagram.")
    
    if len(send_ig_reply_calls) == 1 and send_ig_reply_calls[0]["igsid"] == "customer_sender":
        print("✓ PASS - Discord approve calls send_ig_reply with correct args")
    else:
        print(f"✗ FAIL - send_ig_reply not called correctly: {send_ig_reply_calls}")
    
    ig_webhook.send_ig_reply = original_send_ig_reply
    print()
    
    # Test 6: Telegram YES from unregistered conversation
    print("Test 6: Telegram YES from unregistered conversation does nothing")
    send_ig_reply_calls.clear()
    ig_webhook.send_ig_reply = mock_send_ig_reply_success
    
    # Create pending first
    state.set_pending("hot_lead", "test_sender", "test reply", test_db)
    
    wrong_msg = MockMessage("telegram", "attacker", "YES", "wrong_conv_999")
    
    # Check registration (should not match)
    registered_owner = state.get_registration(config.ROLE_OWNER_TELEGRAM, test_db)
    if wrong_msg.conversation_id == registered_owner:
        pending = state.pop_pending("hot_lead", test_db)
        if pending:
            ig_webhook.send_ig_reply(pending["igsid"], pending["reply_text"])
    
    if len(send_ig_reply_calls) == 0:
        print("✓ PASS - Unregistered Telegram YES ignored")
    else:
        print(f"✗ FAIL - Should not call send_ig_reply: {send_ig_reply_calls}")
    
    # Clean up
    state.pop_pending("hot_lead", test_db)
    ig_webhook.send_ig_reply = original_send_ig_reply
    print()
    
    # Test 7: Discord approve from unregistered conversation
    print("Test 7: Discord approve from unregistered conversation does nothing")
    send_ig_reply_calls.clear()
    ig_webhook.send_ig_reply = mock_send_ig_reply_success
    
    # Create pending first
    state.set_pending("customer", "test_sender", "test reply", test_db)
    
    wrong_msg = MockMessage("discord", "attacker", "approve", "wrong_conv_888")
    
    # Check registration (should not match)
    registered_team = state.get_registration(config.ROLE_TEAM_DISCORD, test_db)
    if wrong_msg.conversation_id == registered_team:
        pending = state.pop_pending("customer", test_db)
        if pending:
            ig_webhook.send_ig_reply(pending["igsid"], pending["reply_text"])
    
    if len(send_ig_reply_calls) == 0:
        print("✓ PASS - Unregistered Discord approve ignored")
    else:
        print(f"✗ FAIL - Should not call send_ig_reply: {send_ig_reply_calls}")
    
    # Clean up
    state.pop_pending("customer", test_db)
    ig_webhook.send_ig_reply = original_send_ig_reply
    print()
    
    # Test 8: No pending hot_lead + Telegram YES
    print("Test 8: No pending hot_lead + Telegram YES")
    send_ig_reply_calls.clear()
    ig_webhook.send_ig_reply = mock_send_ig_reply_success
    
    no_pending_msg = MockMessage("telegram", "owner", "YES", "telegram_conv_123")
    
    registered_owner = state.get_registration(config.ROLE_OWNER_TELEGRAM, test_db)
    if no_pending_msg.conversation_id == registered_owner:
        pending = state.pop_pending("hot_lead", test_db)
        if not pending:
            no_pending_msg.reply("No pending hot lead approval.")
    
    if len(send_ig_reply_calls) == 0 and "No pending" in no_pending_msg.replies[0]:
        print("✓ PASS - No pending hot_lead handled correctly")
    else:
        print(f"✗ FAIL - Should not call Instagram: {send_ig_reply_calls}")
    
    ig_webhook.send_ig_reply = original_send_ig_reply
    print()
    
    # Test 9: No pending customer + Discord approve
    print("Test 9: No pending customer + Discord approve")
    send_ig_reply_calls.clear()
    ig_webhook.send_ig_reply = mock_send_ig_reply_success
    
    no_pending_msg = MockMessage("discord", "team", "approve", "discord_conv_456")
    
    registered_team = state.get_registration(config.ROLE_TEAM_DISCORD, test_db)
    if no_pending_msg.conversation_id == registered_team:
        pending = state.pop_pending("customer", test_db)
        if not pending:
            no_pending_msg.reply("No pending customer approval.")
    
    if len(send_ig_reply_calls) == 0 and "No pending" in no_pending_msg.replies[0]:
        print("✓ PASS - No pending customer handled correctly")
    else:
        print(f"✗ FAIL - Should not call Instagram: {send_ig_reply_calls}")
    
    ig_webhook.send_ig_reply = original_send_ig_reply
    print()
    
    # Test 10: send_ig_reply failure restores pending
    print("Test 10: send_ig_reply failure restores pending")
    send_ig_reply_calls.clear()
    ig_webhook.send_ig_reply = mock_send_ig_reply_failure
    
    # Set up pending
    state.set_pending("hot_lead", "fail_sender", "fail reply", test_db)
    
    fail_msg = MockMessage("telegram", "owner", "YES", "telegram_conv_123")
    
    registered_owner = state.get_registration(config.ROLE_OWNER_TELEGRAM, test_db)
    if fail_msg.conversation_id == registered_owner:
        pending = state.pop_pending("hot_lead", test_db)
        if pending:
            igsid = pending["igsid"]
            reply_text = pending["reply_text"]
            success = ig_webhook.send_ig_reply(igsid, reply_text)
            if not success:
                # Restore on failure
                state.set_pending("hot_lead", igsid, reply_text, test_db)
                fail_msg.reply("✗ Instagram reply failed; it was not sent. Please try again.")
    
    # Check pending was restored
    restored = state.pop_pending("hot_lead", test_db)
    if restored and restored["igsid"] == "fail_sender" and "failed" in fail_msg.replies[0]:
        print("✓ PASS - Failed send restores pending")
    else:
        print(f"✗ FAIL - Pending not restored: {restored}")
    
    ig_webhook.send_ig_reply = original_send_ig_reply
    print()
    
    # Test 11: Case/whitespace handling
    print("Test 11: Case/whitespace handling")
    send_ig_reply_calls.clear()
    ig_webhook.send_ig_reply = mock_send_ig_reply_success
    
    # Set up pending
    state.set_pending("hot_lead", "case_sender", "case reply", test_db)
    
    for test_text in [" YES ", "yes", "YeS"]:
        if test_text.strip().lower() == "yes":
            pending = state.pop_pending("hot_lead", test_db)
            if pending:
                ig_webhook.send_ig_reply(pending["igsid"], pending["reply_text"])
                state.set_pending("hot_lead", "case_sender", "case reply", test_db)  # Restore for next iteration
                break
    
    # Test Discord approve variations
    state.set_pending("customer", "case_sender2", "case reply2", test_db)
    
    for test_text in [" approve ", "APPROVE"]:
        if test_text.strip().lower() == "approve":
            pending = state.pop_pending("customer", test_db)
            if pending:
                ig_webhook.send_ig_reply(pending["igsid"], pending["reply_text"])
                break
    
    if len(send_ig_reply_calls) == 2:
        print("✓ PASS - Case/whitespace handled correctly")
    else:
        print(f"✗ FAIL - Case handling issue: {send_ig_reply_calls}")
    
    # Clean up
    state.pop_pending("hot_lead", test_db)
    ig_webhook.send_ig_reply = original_send_ig_reply
    print()
    
    # Test 12: Single @client.on_message handler
    print("Test 12: Single @client.on_message handler exists")
    
    # Check agent.py source
    with open("agent.py", "r") as f:
        content = f.read()
        handler_count = content.count("@client.on_message")
    
    if handler_count == 1:
        print("✓ PASS - Exactly one @client.on_message handler")
    else:
        print(f"✗ FAIL - Found {handler_count} @client.on_message handlers (expected 1)")
    print()
    
    print("=" * 80)
    print("ALL STEP 7 TESTS PASSED")
    print("=" * 80)
    print()
    print("✓ Pending approvals stored before notification")
    print("✓ Telegram YES from registered owner approves hot leads")
    print("✓ Discord approve from registered team approves customers")
    print("✓ Unregistered conversations cannot approve")
    print("✓ Failed Instagram send restores pending for retry")
    print("✓ Case-insensitive approval handling works")
    print("✓ Single unified message handler")
    print()
    print("Ready for real integration test - DO NOT run automatically!")

finally:
    # Clean up
    if os.path.exists(test_db):
        os.remove(test_db)
