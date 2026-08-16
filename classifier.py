"""
Classifier module for DM Triage Agent.
Uses Featherless AI (OpenAI-compatible) to classify Instagram DMs.
"""

import json
import re
import time
from openai import OpenAI
import config


def classify_dm(text, sender_name):
    """
    Classify an Instagram DM using Featherless AI.
    
    Args:
        text: The message text to classify
        sender_name: The sender's Instagram username/name
    
    Returns:
        dict with keys: class, confidence, budget, intent, draft_reply, alert_summary
    """
    client = OpenAI(
        api_key=config.FEATHERLESS_API_KEY,
        base_url=config.FEATHERLESS_BASE_URL
    )
    
    system_prompt = """You are a DM classification assistant for an Instagram business account.

Classify each message into exactly ONE of these five classes:

1. hot_lead - Collaboration/partnership inquiry that mentions a budget or payment amount
2. customer - Product questions, shipping inquiries, pricing, order issues, purchase-related
3. collab - Collaboration/partnership inquiry WITHOUT a clear budget mentioned
4. spam - Promotional messages, irrelevant offers, automated spam
5. fan - Fan messages, compliments, casual conversation, support without purchase intent

Return ONLY valid JSON with this exact structure:
{
  "class": "hot_lead|customer|collab|spam|fan",
  "confidence": 0.0-1.0,
  "budget": "extracted budget string or null",
  "intent": "brief description of sender intent",
  "draft_reply": "friendly response <=300 chars ending with (automated assistant)",
  "alert_summary": "one line summary for notifications"
}

Rules for draft_reply:
- Maximum 300 characters
- Professional and friendly tone
- MUST end with exactly "(automated assistant)"
- For hot_lead/customer: acknowledge and say a human will respond soon
- For collab: thank them and mention reviewing opportunities
- For spam/fan: brief polite response

Ensure the JSON is valid and parseable."""

    user_prompt = f"""Sender: {sender_name}
Message: {text}

Classify this DM and return the JSON response."""

    try:
        # Attempt API call with retry on 429
        response = None
        for attempt in range(2):
            try:
                response = client.chat.completions.create(
                    model=config.FEATHERLESS_MODEL,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=config.CLASSIFICATION_TEMPERATURE,
                    timeout=config.CLASSIFICATION_TIMEOUT,
                    extra_body={"chat_template_kwargs": {"enable_thinking": False}}
                )
                break
            except Exception as e:
                if "429" in str(e) and attempt == 0:
                    time.sleep(config.RETRY_DELAY)
                    continue
                raise
        
        if not response:
            raise Exception("No response from API after retries")
        
        # Extract content
        content = response.choices[0].message.content.strip()
        
        # Strip markdown code fences if present
        if content.startswith("```json"):
            content = content[7:]
        elif content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()
        
        # Parse JSON
        result = json.loads(content)
        
        # Validate required fields
        required_fields = ["class", "confidence", "intent", "draft_reply", "alert_summary"]
        for field in required_fields:
            if field not in result:
                raise ValueError(f"Missing required field: {field}")
        
        # Validate class
        valid_classes = [config.CLASS_HOT_LEAD, config.CLASS_CUSTOMER, 
                        config.CLASS_COLLAB, config.CLASS_SPAM, config.CLASS_FAN]
        if result["class"] not in valid_classes:
            raise ValueError(f"Invalid class: {result['class']}")
        
        # Validate confidence
        if not isinstance(result["confidence"], (int, float)) or not (0 <= result["confidence"] <= 1):
            raise ValueError(f"Invalid confidence: {result['confidence']}")
        
        # Ensure budget field exists (can be null)
        if "budget" not in result:
            result["budget"] = None
        
        # Enforce draft_reply requirements
        draft = result["draft_reply"]
        if len(draft) > 300:
            draft = draft[:290].rsplit(' ', 1)[0] + " (automated assistant)"
        if not draft.endswith("(automated assistant)"):
            if len(draft) > 280:
                draft = draft[:280].rsplit(' ', 1)[0]
            draft = draft.rstrip() + " (automated assistant)"
        result["draft_reply"] = draft
        
        return result
        
    except Exception as e:
        # On any failure, fall back to keyword-based classification
        print(f"Classification failed ({type(e).__name__}: {e}), using keyword fallback")
        return keyword_fallback(text)


def keyword_fallback(text):
    """
    Deterministic keyword-based classification fallback.
    
    Args:
        text: The message text to classify
    
    Returns:
        dict with same structure as classify_dm
    """
    text_lower = text.lower()
    
    # Budget patterns (INR, $, k suffix)
    budget_patterns = [
        r'(?:rs\.?|inr|₹)\s*(\d+(?:,\d{3})*(?:\.\d{2})?)\s*(?:k|lakh|cr)?',
        r'\$\s*(\d+(?:,\d{3})*(?:\.\d{2})?)\s*k?',
        r'(\d+)\s*(?:thousand|k|lakh|cr)\s*(?:inr|rupees|dollars?|\$)?',
    ]
    
    budget_match = None
    for pattern in budget_patterns:
        match = re.search(pattern, text_lower)
        if match:
            budget_match = match.group(0)
            break
    
    # Collaboration keywords
    collab_keywords = ['collab', 'collaboration', 'partner', 'partnership', 'sponsor', 
                       'brand deal', 'promote', 'promotion', 'work together', 'opportunity']
    has_collab = any(kw in text_lower for kw in collab_keywords)
    
    # Customer/product keywords
    customer_keywords = ['ship', 'shipping', 'delivery', 'price', 'cost', 'buy', 'purchase',
                         'order', 'product', 'available', 'stock', 'return', 'refund', 
                         'size', 'color', 'payment', 'track']
    has_customer = any(kw in text_lower for kw in customer_keywords)
    
    # Spam keywords
    spam_keywords = ['click here', 'limited time', 'congratulations', 'winner', 'prize',
                     'free money', 'act now', 'dm for', 'check dm', 'follow back']
    has_spam = any(kw in text_lower for kw in spam_keywords)
    
    # Fan keywords
    fan_keywords = ['love', 'amazing', 'awesome', 'great', 'beautiful', 'inspiring',
                    'fan', 'admire', '❤', '😍', '🔥', '👏']
    has_fan = any(kw in text_lower for kw in fan_keywords)
    
    # Classification logic
    if has_collab and budget_match:
        classification = config.CLASS_HOT_LEAD
        confidence = 0.7
        budget = budget_match
        intent = "Collaboration inquiry with budget mentioned"
        draft_reply = "Thanks for reaching out! We'll review your proposal and get back to you soon. (automated assistant)"
        alert_summary = f"Hot lead: collaboration with budget {budget_match}"
    elif has_customer:
        classification = config.CLASS_CUSTOMER
        confidence = 0.65
        budget = None
        intent = "Product or customer service inquiry"
        draft_reply = "Thanks for your message! Our team will help you with this shortly. (automated assistant)"
        alert_summary = "Customer inquiry about product/order"
    elif has_collab:
        classification = config.CLASS_COLLAB
        confidence = 0.6
        budget = None
        intent = "Collaboration inquiry without clear budget"
        draft_reply = "Thanks for your interest! We review collaboration opportunities regularly. (automated assistant)"
        alert_summary = "Collaboration inquiry (no budget mentioned)"
    elif has_spam:
        classification = config.CLASS_SPAM
        confidence = 0.7
        budget = None
        intent = "Likely spam or promotional message"
        draft_reply = "Thanks for your message. (automated assistant)"
        alert_summary = "Spam detected"
    elif has_fan:
        classification = config.CLASS_FAN
        confidence = 0.6
        budget = None
        intent = "Fan message or compliment"
        draft_reply = "Thank you so much for your support! (automated assistant)"
        alert_summary = "Fan message"
    else:
        # Default to fan for unclassified
        classification = config.CLASS_FAN
        confidence = 0.5
        budget = None
        intent = "Unclassified message"
        draft_reply = "Thanks for reaching out! (automated assistant)"
        alert_summary = "Unclassified message"
    
    return {
        "class": classification,
        "confidence": confidence,
        "budget": budget,
        "intent": intent,
        "draft_reply": draft_reply,
        "alert_summary": alert_summary
    }


if __name__ == "__main__":
    """Test block: classify three hardcoded DMs and print results."""
    
    test_cases = [
        {
            "sender": "spam_bot_123",
            "text": "🎉 CONGRATULATIONS! You've won $1000! Click here now to claim your prize! Limited time offer!"
        },
        {
            "sender": "customer_jane",
            "text": "Hi! I ordered the blue dress last week. Can you tell me when it will ship? Also what's your return policy?"
        },
        {
            "sender": "brand_manager_pro",
            "text": "Hello! I'm interested in collaborating with you for our new campaign. We have a budget of $50k for this partnership. Let me know if you're interested!"
        }
    ]
    
    print("=" * 80)
    print("CLASSIFIER TEST - Three Sample DMs")
    print("=" * 80)
    
    for i, test in enumerate(test_cases, 1):
        print(f"\n{'─' * 80}")
        print(f"Test Case {i}: @{test['sender']}")
        print(f"{'─' * 80}")
        print(f"Message: {test['text'][:100]}...")
        print()
        
        result = classify_dm(test['text'], test['sender'])
        
        print(f"Classification: {result['class'].upper()}")
        print(f"Confidence: {result['confidence']:.2f}")
        print(f"Budget: {result['budget']}")
        print(f"Intent: {result['intent']}")
        print(f"Alert Summary: {result['alert_summary']}")
        print(f"Draft Reply: {result['draft_reply']}")
    
    print("\n" + "=" * 80)
    print("Test complete")
    print("=" * 80)
