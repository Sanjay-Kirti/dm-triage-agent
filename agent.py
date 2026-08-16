"""
Main agent orchestrator for DM Triage Agent.
Connects Caspian channels and handles registration commands.
Wires Instagram webhook to classification and routing.
"""

import sys
import time
import threading
from caspian_sdk import CommClient
import config
import state
import classifier
import router
import ig_webhook


def setup_channels(client):
    """
    Connect Caspian channels and return connection status.
    
    Returns:
        dict with connection status for each channel
    """
    print("\n" + "=" * 80)
    print("CASPIAN CHANNEL SETUP")
    print("=" * 80)
    
    # Check available channels
    print("\nQuerying available channels...")
    channels = client.channels()
    channel_names = [ch.get("name") or ch.get("channel") for ch in channels]
    print(f"Live channels: {', '.join(channel_names)}")
    
    if "instagram" in [c.lower() for c in channel_names]:
        print("⚠️  WARNING: Instagram appears in channels list but is NOT supported")
    else:
        print("✓ Confirmed: Instagram is absent (expected)")
    
    connections = {}
    
    # Connect Email
    print("\n1. Connecting Email...")
    try:
        result = client.connect_email(username="dmtriage")
        email_address = result.get("email") or result.get("address") or "dmtriage@..."
        print(f"   ✓ Email connected: {email_address}")
        connections["email"] = {"status": "connected", "address": email_address}
    except Exception as e:
        print(f"   ✗ Email connection failed: {e}")
        connections["email"] = {"status": "failed", "error": str(e)}
    
    # Connect Telegram
    print("\n2. Connecting Telegram...")
    try:
        result = client.connect_telegram(bot_token=config.TELEGRAM_BOT_TOKEN)
        bot_username = result.get("username") or result.get("bot_username") or "unknown"
        print(f"   ✓ Telegram connected: @{bot_username}")
        connections["telegram"] = {"status": "connected", "username": bot_username}
    except Exception as e:
        print(f"   ✗ Telegram connection failed: {e}")
        connections["telegram"] = {"status": "failed", "error": str(e)}
    
    # Connect Discord (shared bot)
    print("\n3. Connecting Discord (shared bot)...")
    try:
        result = client.install_discord(display_name="DM Triage")
        if "authorize_url" in result:
            print(f"   ⚠️  Discord requires authorization:")
            print(f"   → {result['authorize_url']}")
            print(f"   Please open this URL to complete Discord setup.")
            connections["discord"] = {"status": "pending_auth", "authorize_url": result["authorize_url"]}
        else:
            print(f"   ✓ Discord connected")
            connections["discord"] = {"status": "connected"}
    except Exception as e:
        print(f"   ✗ Discord connection failed: {e}")
        connections["discord"] = {"status": "failed", "error": str(e)}
    
    print("\n" + "=" * 80)
    
    # Count successful connections
    active = [k for k, v in connections.items() if v["status"] in ["connected", "pending_auth"]]
    if active:
        print(f"🤝 Hands connected: {', '.join([c.title() for c in active])}")
    else:
        print("⚠️  No channels successfully connected")
    
    print("=" * 80 + "\n")
    
    return connections


def handle_registration(message, client, db_path=None):
    """
    Handle registration commands from Caspian messages.
    
    Args:
        message: Caspian message object
        client: CommClient instance
        db_path: Optional database path for testing
    
    Returns:
        True if registration was handled, False otherwise
    """
    text = (message.text or "").strip().lower()
    channel = message.channel.lower()
    conversation_id = message.conversation_id
    
    # Telegram: "register owner"
    if channel == "telegram" and text == "register owner":
        state.set_registration(config.ROLE_OWNER_TELEGRAM, conversation_id, db_path=db_path)
        message.reply("✓ Registered as owner. Hot leads will be sent here.")
        print(f"   → Registered {conversation_id} as owner_telegram")
        return True
    
    # Discord: "register team"
    if channel == "discord" and text == "register team":
        state.set_registration(config.ROLE_TEAM_DISCORD, conversation_id, db_path=db_path)
        message.reply("✓ Registered as team channel. Customer inquiries will be sent here.")
        print(f"   → Registered {conversation_id} as team_discord")
        return True
    
    # Email: "register digest"
    if channel == "email" and text == "register digest":
        state.set_registration(config.ROLE_DIGEST_EMAIL, conversation_id, db_path=db_path)
        # Save the inbound message ID for future digest replies
        state.set_digest_email_message_id(message.id, db_path=db_path)
        message.reply("✓ Registered for digest emails. Spam/fan messages will be summarized here.")
        print(f"   → Registered {conversation_id} as digest_email, message_id={message.id}")
        return True
    
    return False


def create_process_dm(client, db_path=None):
    """
    Create the process_dm callback with access to the Caspian client.
    
    Args:
        client: CommClient instance
        db_path: Optional database path for testing (defaults to config.DB_PATH)
    
    Returns:
        process_dm function
    """
    def process_dm(sender_igsid, text, message_id):
        """
        Process an Instagram DM: classify, route, and notify.
        
        Args:
            sender_igsid: Instagram-scoped sender ID
            text: Message text
            message_id: Message ID
        """
        try:
            print(f"[process_dm] Processing DM from {sender_igsid}: {text[:50]}...")
            
            # Update Instagram thread state
            state.upsert_thread(
                igsid=sender_igsid,
                sender_name=sender_igsid,  # Use IGSID as name for now
                last_msg=text,
                status="processing",
                db_path=db_path
            )
            
            # Classify the message
            print(f"[process_dm] Classifying message...")
            classification = classifier.classify_dm(text, sender_igsid)
            
            print(f"[process_dm] Classification: {classification['class']} (confidence: {classification['confidence']:.2f})")
            
            # Update thread with classification
            state.upsert_thread(
                igsid=sender_igsid,
                class_=classification["class"],
                status="classified",
                db_path=db_path
            )
            
            # Route the classification
            print(f"[process_dm] Routing...")
            route_result = router.route(classification)
            target = route_result["target"]
            message_text = route_result["text"]
            
            print(f"[process_dm] Routed to: {target}")
            
            # Handle routing targets
            if target == "telegram":
                # Save pending approval BEFORE sending notification
                print(f"[process_dm] Saving pending hot_lead approval")
                state.set_pending(
                    kind="hot_lead",
                    igsid=sender_igsid,
                    reply_text=classification["draft_reply"],
                    db_path=db_path
                )
                
                # Look up Telegram registration
                telegram_conv = state.get_registration(config.ROLE_OWNER_TELEGRAM, db_path=db_path)
                
                if telegram_conv:
                    print(f"[process_dm] Sending to Telegram conversation: {telegram_conv}")
                    try:
                        client.send_message(telegram_conv, text=message_text)
                        print(f"[process_dm] ✓ Sent to Telegram")
                        state.upsert_thread(igsid=sender_igsid, status="notified_telegram", db_path=db_path)
                    except Exception as e:
                        print(f"[process_dm] ✗ Failed to send to Telegram: {e}")
                        state.upsert_thread(igsid=sender_igsid, status="telegram_error", db_path=db_path)
                else:
                    print(f"[process_dm] ⚠️  No Telegram registration found, cannot send hot lead alert")
                    state.upsert_thread(igsid=sender_igsid, status="no_telegram_reg", db_path=db_path)
            
            elif target == "discord":
                # Save pending approval BEFORE sending notification
                print(f"[process_dm] Saving pending customer approval")
                state.set_pending(
                    kind="customer",
                    igsid=sender_igsid,
                    reply_text=classification["draft_reply"],
                    db_path=db_path
                )
                
                # Look up Discord registration
                discord_conv = state.get_registration(config.ROLE_TEAM_DISCORD, db_path=db_path)
                
                if discord_conv:
                    print(f"[process_dm] Sending to Discord conversation: {discord_conv}")
                    try:
                        client.send_message(discord_conv, text=message_text)
                        print(f"[process_dm] ✓ Sent to Discord")
                        state.upsert_thread(igsid=sender_igsid, status="notified_discord", db_path=db_path)
                    except Exception as e:
                        print(f"[process_dm] ✗ Failed to send to Discord: {e}")
                        state.upsert_thread(igsid=sender_igsid, status="discord_error", db_path=db_path)
                else:
                    print(f"[process_dm] ⚠️  No Discord registration found, cannot send customer inquiry")
                    state.upsert_thread(igsid=sender_igsid, status="no_discord_reg", db_path=db_path)
            
            elif target == "digest":
                # Persist to digest table
                print(f"[process_dm] Adding to digest")
                ts = time.time()
                state.add_digest_row(
                    ts=ts,
                    class_=classification["class"],
                    sender=sender_igsid,
                    summary=classification["alert_summary"],
                    db_path=db_path
                )
                print(f"[process_dm] ✓ Added to digest")
                state.upsert_thread(igsid=sender_igsid, status="digested", db_path=db_path)
            
            else:
                print(f"[process_dm] ⚠️  Unknown target: {target}")
                state.upsert_thread(igsid=sender_igsid, status="unknown_target", db_path=db_path)
        
        except Exception as e:
            print(f"[process_dm] ✗ Error processing DM: {e}")
            import traceback
            traceback.print_exc()
            
            # Try to update thread status
            try:
                state.upsert_thread(igsid=sender_igsid, status="error", db_path=db_path)
            except:
                pass
    
    return process_dm


def main():
    """Main agent entry point."""
    print("\n" + "=" * 80)
    print("DM TRIAGE AGENT - Starting")
    print("=" * 80)
    
    # Initialize database
    print("Initializing database...")
    state.init_db()
    print("✓ Database ready")
    
    # Create Caspian client
    print(f"Connecting to Caspian at {config.CASPIAN_BASE_URL}...")
    client = CommClient()
    print("✓ Caspian client created")
    
    # Setup channels
    connections = setup_channels(client)
    
    # Check if any channel is active
    active_count = sum(1 for v in connections.values() if v["status"] in ["connected", "pending_auth"])
    if active_count == 0:
        print("❌ No channels connected. Cannot proceed.")
        sys.exit(1)
    
    # Create and register process_dm callback for Instagram webhook
    print("\nWiring Instagram webhook to classification...")
    process_dm = create_process_dm(client)
    ig_webhook.set_process_callback(process_dm)
    print("✓ Instagram webhook callback registered")
    
    # Start Flask webhook server in daemon thread
    print(f"\nStarting Instagram webhook server on port {config.WEBHOOK_PORT}...")
    flask_app = ig_webhook.create_app()
    
    def run_flask():
        """Run Flask in a background thread."""
        flask_app.run(
            host="0.0.0.0",
            port=config.WEBHOOK_PORT,
            debug=False,
            use_reloader=False
        )
    
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()
    print(f"✓ Flask webhook server started (daemon thread)")
    
    # Register message handler
    @client.on_message
    def handle_message(message):
        """Handle all inbound Caspian messages: registrations and approvals."""
        # Log every message
        channel = message.channel
        sender = message.sender or "unknown"
        text = (message.text or "").strip()
        msg_id = message.id
        conversation_id = message.conversation_id
        
        print(f"[{channel}] {sender}: {text}")
        
        # Persist sequence cursor if available
        if hasattr(message, "seq") and message.seq is not None:
            state.set_meta("caspian_seq", str(message.seq))
        
        # Handle registration commands
        if handle_registration(message, client):
            return
        
        # Handle Telegram "YES" approval
        if channel.lower() == "telegram" and text.lower() == "yes":
            # Check if this is the registered owner conversation
            registered_owner = state.get_registration(config.ROLE_OWNER_TELEGRAM)
            
            if conversation_id == registered_owner:
                print(f"[Approval] Telegram YES from registered owner")
                
                # Pop the pending hot_lead
                pending = state.pop_pending("hot_lead")
                
                if not pending:
                    message.reply("No pending hot lead approval.")
                    print(f"[Approval] No pending hot_lead found")
                    return
                
                # Extract pending details
                igsid = pending["igsid"]
                reply_text = pending["reply_text"]
                
                print(f"[Approval] Attempting to send Instagram reply to {igsid}")
                
                # Attempt to send Instagram reply
                success = ig_webhook.send_ig_reply(igsid, reply_text)
                
                if success:
                    message.reply("✓ Approved and sent to Instagram.")
                    print(f"[Approval] ✓ Instagram reply sent successfully")
                    state.upsert_thread(igsid=igsid, status="replied")
                else:
                    # Restore pending on failure
                    print(f"[Approval] ✗ Instagram reply failed, restoring pending")
                    state.set_pending("hot_lead", igsid, reply_text)
                    message.reply("✗ Instagram reply failed; it was not sent. Please try again.")
                    state.upsert_thread(igsid=igsid, status="reply_failed")
            else:
                print(f"[Approval] Telegram YES from unregistered conversation, ignoring")
            return
        
        # Handle Discord "approve" approval
        if channel.lower() == "discord" and text.lower() == "approve":
            # Check if this is the registered team conversation
            registered_team = state.get_registration(config.ROLE_TEAM_DISCORD)
            
            if conversation_id == registered_team:
                print(f"[Approval] Discord approve from registered team")
                
                # Pop the pending customer
                pending = state.pop_pending("customer")
                
                if not pending:
                    message.reply("No pending customer approval.")
                    print(f"[Approval] No pending customer found")
                    return
                
                # Extract pending details
                igsid = pending["igsid"]
                reply_text = pending["reply_text"]
                
                print(f"[Approval] Attempting to send Instagram reply to {igsid}")
                
                # Attempt to send Instagram reply
                success = ig_webhook.send_ig_reply(igsid, reply_text)
                
                if success:
                    message.reply("✓ Approved and sent to Instagram.")
                    print(f"[Approval] ✓ Instagram reply sent successfully")
                    state.upsert_thread(igsid=igsid, status="replied")
                else:
                    # Restore pending on failure
                    print(f"[Approval] ✗ Instagram reply failed, restoring pending")
                    state.set_pending("customer", igsid, reply_text)
                    message.reply("✗ Instagram reply failed; it was not sent. Please try again.")
                    state.upsert_thread(igsid=igsid, status="reply_failed")
            else:
                print(f"[Approval] Discord approve from unregistered conversation, ignoring")
            return
        
        # Check if this is from a registered channel
        is_registered = False
        for role in [config.ROLE_OWNER_TELEGRAM, config.ROLE_TEAM_DISCORD, config.ROLE_DIGEST_EMAIL]:
            if state.get_registration(role) == conversation_id:
                is_registered = True
                break
        
        # If from a registered channel and not a registration/approval command, provide help
        if is_registered:
            if text and text not in ["", "help"]:
                message.reply(
                    "Available commands:\n"
                    "- 'register owner' (Telegram) - Register for hot lead alerts\n"
                    "- 'register team' (Discord) - Register for customer inquiries\n"
                    "- 'register digest' (Email) - Register for digest emails\n"
                    "- 'YES' (Telegram) - Approve pending hot lead\n"
                    "- 'approve' (Discord) - Approve pending customer inquiry"
                )
    
    # Get stored sequence cursor if available
    stored_seq = state.get_meta("caspian_seq")
    from_seq = int(stored_seq) if stored_seq else None
    
    if from_seq:
        print(f"\nResuming from sequence: {from_seq}")
    else:
        print("\nStarting fresh (no stored sequence)")
    
    print("\n" + "=" * 80)
    print("AGENT LISTENING")
    print("=" * 80)
    print("Instagram webhook: http://localhost:{}/webhook".format(config.WEBHOOK_PORT))
    print("Caspian: Waiting for messages...")
    print("Send registration commands to configure alert targets.")
    print("Press Ctrl+C to stop.")
    print("=" * 80 + "\n")
    
    # Start listening (blocking)
    try:
        client.listen(from_seq=from_seq)
    except KeyboardInterrupt:
        print("\n\n" + "=" * 80)
        print("Agent stopped by user")
        print("=" * 80)
        sys.exit(0)
    except Exception as e:
        print(f"\n\n❌ Agent error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
