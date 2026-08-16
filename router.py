"""
Router module for DM Triage Agent.
Pure function that decides target channel based on classification.
"""

import config


def route(classification):
    """
    Route a classification to the appropriate target channel.
    
    Args:
        classification: dict with keys: class, confidence, budget, intent, 
                        draft_reply, alert_summary
    
    Returns:
        dict with keys:
            - target: "telegram" | "discord" | "digest"
            - text: message text for the target
            - card: optional structured data (for future use)
    """
    class_ = classification["class"]
    confidence = classification["confidence"]
    budget = classification.get("budget")
    alert_summary = classification["alert_summary"]
    draft_reply = classification["draft_reply"]
    
    # Define confidence threshold (add to config if not present)
    confidence_threshold = getattr(config, "CONFIDENCE_THRESHOLD", 0.7)
    
    # Rule 1: hot_lead OR (collab AND budget), AND high confidence -> telegram
    if confidence >= confidence_threshold:
        if class_ == config.CLASS_HOT_LEAD:
            return {
                "target": "telegram",
                "text": f"🔥 HOT LEAD ALERT\n\n{alert_summary}\n\nReply YES to approve this response:\n\n{draft_reply}",
                "card": {
                    "type": "hot_lead",
                    "budget": budget,
                    "summary": alert_summary,
                    "draft": draft_reply
                }
            }
        elif class_ == config.CLASS_COLLAB and budget:
            return {
                "target": "telegram",
                "text": f"🔥 HOT LEAD ALERT\n\n{alert_summary}\n\nReply YES to approve this response:\n\n{draft_reply}",
                "card": {
                    "type": "collab_with_budget",
                    "budget": budget,
                    "summary": alert_summary,
                    "draft": draft_reply
                }
            }
    
    # Rule 2: customer AND high confidence -> discord
    if class_ == config.CLASS_CUSTOMER and confidence >= confidence_threshold:
        return {
            "target": "discord",
            "text": f"📦 CUSTOMER INQUIRY\n\n{alert_summary}\n\nDraft reply:\n{draft_reply}\n\nReply 'approve' to send this to Instagram.",
            "card": {
                "type": "customer",
                "summary": alert_summary,
                "draft": draft_reply
            }
        }
    
    # Rule 3: Everything else -> digest
    return {
        "target": "digest",
        "text": alert_summary,
        "card": {
            "type": "digest",
            "class": class_,
            "summary": alert_summary
        }
    }


if __name__ == "__main__":
    """Test block: verify routing logic for all branches."""
    
    print("=" * 80)
    print("ROUTER.PY TEST - Routing Decision Logic")
    print("=" * 80)
    print()
    
    test_cases = [
        {
            "name": "High-confidence hot_lead",
            "classification": {
                "class": config.CLASS_HOT_LEAD,
                "confidence": 0.95,
                "budget": "$50k",
                "intent": "Collaboration with budget",
                "draft_reply": "Thanks for reaching out! (automated assistant)",
                "alert_summary": "Hot lead with $50k budget"
            },
            "expected_target": "telegram"
        },
        {
            "name": "High-confidence collab with budget",
            "classification": {
                "class": config.CLASS_COLLAB,
                "confidence": 0.85,
                "budget": "INR 5 lakh",
                "intent": "Partnership inquiry",
                "draft_reply": "We appreciate your interest! (automated assistant)",
                "alert_summary": "Collab inquiry with INR 5 lakh budget"
            },
            "expected_target": "telegram"
        },
        {
            "name": "High-confidence customer",
            "classification": {
                "class": config.CLASS_CUSTOMER,
                "confidence": 0.90,
                "budget": None,
                "intent": "Shipping question",
                "draft_reply": "Your order will ship soon! (automated assistant)",
                "alert_summary": "Customer asking about shipping"
            },
            "expected_target": "discord"
        },
        {
            "name": "Low-confidence hot_lead",
            "classification": {
                "class": config.CLASS_HOT_LEAD,
                "confidence": 0.55,
                "budget": "$10k",
                "intent": "Maybe collaboration",
                "draft_reply": "Thanks for your message! (automated assistant)",
                "alert_summary": "Possible hot lead with $10k"
            },
            "expected_target": "digest"
        },
        {
            "name": "Collab without budget",
            "classification": {
                "class": config.CLASS_COLLAB,
                "confidence": 0.80,
                "budget": None,
                "intent": "General collaboration",
                "draft_reply": "Thanks for your interest! (automated assistant)",
                "alert_summary": "Collaboration inquiry without budget"
            },
            "expected_target": "digest"
        },
        {
            "name": "Spam message",
            "classification": {
                "class": config.CLASS_SPAM,
                "confidence": 0.95,
                "budget": None,
                "intent": "Promotional spam",
                "draft_reply": "Thanks for your message. (automated assistant)",
                "alert_summary": "Spam detected"
            },
            "expected_target": "digest"
        },
        {
            "name": "Fan message",
            "classification": {
                "class": config.CLASS_FAN,
                "confidence": 0.85,
                "budget": None,
                "intent": "Compliment",
                "draft_reply": "Thank you for your support! (automated assistant)",
                "alert_summary": "Fan message received"
            },
            "expected_target": "digest"
        }
    ]
    
    passed = 0
    failed = 0
    
    for i, test in enumerate(test_cases, 1):
        print(f"Test {i}: {test['name']}")
        print(f"  Classification: {test['classification']['class']} (confidence: {test['classification']['confidence']})")
        
        result = route(test["classification"])
        actual_target = result["target"]
        expected_target = test["expected_target"]
        
        if actual_target == expected_target:
            print(f"  ✓ PASS - Routed to {actual_target}")
            passed += 1
        else:
            print(f"  ✗ FAIL - Expected {expected_target}, got {actual_target}")
            failed += 1
        
        print(f"  Message preview: {result['text'][:80]}...")
        print()
    
    print("=" * 80)
    print(f"RESULTS: {passed} passed, {failed} failed")
    if failed == 0:
        print("ALL TESTS PASSED")
    print("=" * 80)
