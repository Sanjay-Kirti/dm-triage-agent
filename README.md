# 🧠 DM Triage Agent

### Give your Instagram inbox an AI-powered operations team.

**Caspian Buildathon 2026 Submission**

> Your AI agent can think.  
> **DM Triage Agent gives it hands.**

Instagram DMs are messy.

A $50,000 brand collaboration can arrive right next to a customer asking about shipping, a fan saying hello, and a spam message promising a fake prize.

Humans shouldn't have to manually sort through all of that.

**DM Triage Agent watches the inbox, understands what each message means, decides where it belongs, and takes the next action — across Telegram, Discord, and Email through Caspian.**

---

## ⚡ The Idea

```text
                         INSTAGRAM
                            │
                            ▼
                     ┌──────────────┐
                     │  DM TRIAGE   │
                     │     AGENT    │
                     └──────┬───────┘
                            │
                     AI CLASSIFICATION
                            │
              ┌─────────────┼─────────────┐
              ▼             ▼             ▼
         🔥 HOT LEAD    📦 CUSTOMER    💬 LOW PRIORITY
              │             │             │
              ▼             ▼             ▼
          TELEGRAM       DISCORD         EMAIL
              │             │             │
              ▼             ▼             ▼
        HUMAN APPROVAL   TEAM ACTION     DIGEST
              │
              ▼
        INSTAGRAM REPLY

The important part isn't just classification.

The agent acts.

 What Problem Does It Solve?

For creators, small businesses, agencies, and brands, an Instagram inbox can contain:

💰 High-value leads
📦 Customer support requests
🤝 Collaboration proposals
❤️ Fan messages
🚨 Spam and noise

Treating every message equally is inefficient.

Treating every message with an automatic AI reply is risky.

DM Triage Agent takes the middle ground:

AI handles the triage. Humans handle the decisions that matter.

 Give the Agent Hands

DM Triage Agent uses Caspian SDK as its communication layer.

Instead of building completely separate business logic for every communication channel, the agent has one routing flow and can reach humans through:

Message	AI Decision	Action
💰 High-value collaboration	hot_lead	Telegram → Human approval
📦 Customer question	customer	Discord → Team
🤝 Collaboration without budget	collab	Digest / appropriate routing
❤️ Fan message	fan	Email Digest
🚨 Spam	spam	Email Digest

Instagram is connected directly through Meta's Graph API/Webhooks.

Caspian provides the agent's hands for Telegram, Discord, and Email.

 The Killer Demo
1. A $50,000 collaboration arrives

Instagram receives:

"Hi! We'd like to collaborate on a campaign. Our budget is $50,000."

The agent:

Instagram
    ↓
AI Classification
    ↓
hot_lead (0.95 confidence)
    ↓
Telegram

The owner receives:

🔥 HOT LEAD ALERT

Collaboration inquiry with budget of $50,000

Reply YES to approve this response:

"Thank you for your collaboration proposal.
We'll review it and get back to you soon."

The human replies:

YES

The agent verifies that the approval came from the registered owner.

Then:

Telegram
    ↓
Human approval
    ↓
Instagram Graph API
    ↓
Original Instagram user

The customer receives the approved response.

No copy-pasting.
No switching between dashboards.
No AI sending an unapproved high-value response.

The agent did the work. The human kept control.

2. A Customer Needs Help

Instagram receives:

"Hello, I ordered a blue dress last week. When will it ship?"

The agent recognizes:

customer

and routes the inquiry to the team's Discord channel.

The team gets the context and can handle the customer request without constantly monitoring Instagram.

3. Fans Don't Need to Become Noise

Instagram receives:

"Hey! Love your content, just wanted to say hi. Keep it up!"

The agent recognizes:

fan

Instead of interrupting a human, the message is suppressed into a digest.

Running:

python digest.py

produces an email digest such as:

DM TRIAGE DIGEST

1 suppressed message(s)

Classification: fan
Sender: 1094059663059054
Summary: Fan message received

End of digest

The important messages interrupt you.

The unimportant ones don't.

How The Agent Thinks

DMs are classified into five categories:

🔥 hot_lead

High-value collaboration or partnership opportunities, especially when a budget is mentioned.

📦 customer

Product questions, shipping, pricing, returns, orders, etc.

🤝 collab

Collaboration inquiries without enough information to qualify as a hot lead.

🚨 spam

Promotional spam, fake offers, irrelevant messages, and obvious noise.

❤️ fan

Compliments, casual messages, and low-priority engagement.

The classifier uses Featherless AI with a keyword-based fallback so the system can continue operating when the inference API is unavailable.

Human-in-the-Loop by Design

A major design decision:

The AI is allowed to recommend an action. It is not automatically trusted with every action.

For high-value leads:

DM
 ↓
AI
 ↓
Hot Lead
 ↓
Telegram
 ↓
Human says YES
 ↓
Instagram response

The system also verifies that the approval comes from the registered owner conversation.

This prevents another user from accidentally approving an action.

 Built For Failure, Not Just The Happy Path

The agent includes several safeguards:

Echo filtering

The agent ignores its own Instagram replies so it doesn't create an infinite response loop.

Deduplication

Webhook message IDs are tracked so retries from Meta don't process the same DM multiple times.

Pending approval persistence

The pending hot lead is saved before the Telegram notification is sent.

If Instagram delivery fails, the approval remains recoverable.

Authorization

Only the registered Telegram owner can approve a high-value response.

Digest delivery verification

Digest messages are only cleared after the email response confirms valid recipients.

UTF-8 safe truncation

Instagram responses are limited by byte length without breaking Unicode characters.

🌐 Architecture
                  ┌─────────────────────┐
                  │   Instagram User    │
                  └──────────┬──────────┘
                             │
                             ▼
                  ┌─────────────────────┐
                  │   Meta Webhook      │
                  │   /webhook          │
                  └──────────┬──────────┘
                             │
                             ▼
                  ┌─────────────────────┐
                  │   DM Triage Agent   │
                  │                     │
                  │  Featherless AI     │
                  │  Classification     │
                  └──────────┬──────────┘
                             │
                       Smart Router
                             │
              ┌──────────────┼──────────────┐
              │              │              │
              ▼              ▼              ▼
        ┌──────────┐   ┌──────────┐   ┌──────────┐
        │ Telegram │   │ Discord  │   │  Email   │
        │  Caspian │   │  Caspian  │   │  Caspian  │
        └────┬─────┘   └────┬─────┘   └────┬─────┘
             │              │              │
             ▼              ▼              ▼
        Human Approval     Team          Digest
             │
             ▼
        Meta Graph API
             │
             ▼
      Instagram Response

 Why Caspian?

The hackathon asks for an agent that can reach people.

That's exactly where Caspian fits.

The core agent doesn't need separate business logic for:

Telegram
Discord
Email

Instead, the routing layer works with Caspian conversations and registrations.

                  ONE AGENT
                     │
              ┌──────┴──────┐
              │ Caspian SDK │
              └──────┬──────┘
                     │
        ┌────────────┼────────────┐
        ▼            ▼            ▼
     Telegram      Discord       Email

Instagram remains directly connected through Meta's Graph API because Instagram is not currently used as a live Caspian channel in this implementation.

The result is a practical hybrid:

Meta handles Instagram. Caspian gives the agent its communication hands.

🛠️ Tech Stack
Python 3.12+
Caspian SDK — multi-channel agent communication
Featherless AI — LLM inference
Flask — webhook server
Meta Instagram Graph API — Instagram messaging
SQLite — state and persistence
ngrok — local webhook tunneling
🧪 Real End-to-End Testing

This project was not built around mocked screenshots or fake API responses.

The core flows were tested with real connected services.

Verified:
✅ Instagram webhook verification
✅ Real Instagram DM reception
✅ AI classification
✅ Hot lead detection
✅ Telegram notification
✅ Telegram owner approval
✅ Instagram Graph API response
✅ Discord routing
✅ Fan classification
✅ Digest persistence
✅ Caspian email delivery
✅ Email recipient verification
✅ Webhook deduplication
✅ Echo filtering
✅ Pending approval recovery
Example

A real Instagram DM:

Hi, we'd like to collaborate on a campaign.
Our budget is $50,000.

became:

hot_lead
confidence: 0.95

Then:

Instagram
    ↓
Caspian Telegram
    ↓
YES
    ↓
Instagram Graph API
    ↓
Customer

This is the core promise of the project: the agent actually reaches people.

🚀 Setup
1. Install dependencies
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
2. Configure environment
cp .env.example .env

Add your credentials:

CASPIAN_API_KEY
CASPIAN_BASE_URL
IG_ACCESS_TOKEN
IG_VERIFY_TOKEN
MY_IG_ID
FEATHERLESS_API_KEY
TELEGRAM_BOT_TOKEN
DISCORD_BOT_TOKEN
3. Start the webhook tunnel
ngrok http 5000

Use the generated HTTPS URL as the Meta webhook callback.

4. Start the agent
python agent.py

The agent will:

Initialize SQLite state
Connect to Caspian
Start the Flask webhook server
Receive Instagram events
Classify incoming DMs
Route them through Caspian
Handle human approvals
Send approved responses back to Instagram
📬 Channel Registration

The agent supports registration so routing destinations can be configured without hardcoding individual users.

Telegram

Send:

register owner
Discord

Send:

register team
Email

Send:

register digest

Registrations are persisted locally in SQLite.

📁 Project Structure
dm-triage-agent/
│
├── agent.py                    # Main agent orchestrator
├── classifier.py               # AI classification
├── router.py                   # Classification → channel routing
├── state.py                    # SQLite persistence
├── ig_webhook.py               # Instagram webhook + Graph API
├── digest.py                   # Email digest generation
├── config.py                   # Configuration
│
├── test_digest_registration.py # Email registration tests
├── test_step6b.py              # Classification/routing tests
├── test_step7.py               # Approval flow tests
├── test_step8.py               # Email/digest tests
│
├── .env.example                # Environment template
├── .gitignore
├── requirements.txt
└── README.md
💡 What Makes This Different?

Most AI agents stop at:

"Here is my answer."

DM Triage Agent asks:

"Who should receive this, what should happen next, and can I actually make that happen?"

A $50,000 lead shouldn't disappear into an inbox.

A shipping question shouldn't require someone to monitor Instagram all day.

A fan saying "love your content" shouldn't interrupt a founder.

The agent decides which messages deserve attention — and then uses real communication channels to make that happen.

🏁 Built For The Caspian Buildathon

This project was built for the Caspian Buildathon 2026.

The requirement

Build an AI agent that uses Caspian SDK and can run across at least two supported channels.

Our implementation
               DM TRIAGE AGENT
                      │
                      ▼
                 AI Decision
                      │
          ┌───────────┼───────────┐
          ▼           ▼           ▼
       Telegram     Discord      Email
        Caspian     Caspian      Caspian

One agent. One routing system. Multiple communication channels. Real actions.

🦾 The Goal

AI shouldn't just sit in a chat window waiting for you.

It should be able to:

understand → decide → reach → act

That's what DM Triage Agent is built to demonstrate.

License

Hackathon project — Caspian Buildathon 2026