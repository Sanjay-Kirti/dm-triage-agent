"""
Configuration module for DM Triage Agent.
Loads environment variables and defines project constants.
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Caspian Configuration
CASPIAN_API_KEY = os.getenv("CASPIAN_API_KEY")
CASPIAN_BASE_URL = os.getenv("CASPIAN_BASE_URL", "https://api.trycaspianai.com/v1")

# Instagram Configuration
IG_ACCESS_TOKEN = os.getenv("IG_ACCESS_TOKEN")
IG_VERIFY_TOKEN = os.getenv("IG_VERIFY_TOKEN")
MY_IG_ID = os.getenv("MY_IG_ID")
IG_API_VERSION = "v26.0"

# Instagram API Limits
IG_TEXT_MAX_BYTES = 1000
IG_TEXT_TRUNCATE_BYTES = 900

# Featherless AI Configuration
FEATHERLESS_API_KEY = os.getenv("FEATHERLESS_API_KEY")
FEATHERLESS_BASE_URL = "https://api.featherless.ai/v1"
FEATHERLESS_MODEL = "Qwen/Qwen3-8B"  # Small model <16B params

# Bot Tokens (optional, depending on connection method)
DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# Database
DB_PATH = "dm_triage.db"

# Flask Webhook Server
WEBHOOK_PORT = 5000

# Classification Settings
CLASSIFICATION_TIMEOUT = 8  # seconds
CLASSIFICATION_TEMPERATURE = 0.2
RETRY_DELAY = 2  # seconds for 429 retry
CONFIDENCE_THRESHOLD = 0.7  # minimum confidence for telegram/discord routing

# Registration Roles
ROLE_OWNER_TELEGRAM = "owner_telegram"
ROLE_TEAM_DISCORD = "team_discord"
ROLE_DIGEST_EMAIL = "digest_email"

# Classification Types
CLASS_HOT_LEAD = "hot_lead"
CLASS_CUSTOMER = "customer"
CLASS_COLLAB = "collab"
CLASS_SPAM = "spam"
CLASS_FAN = "fan"


if __name__ == "__main__":
    """Test block: verify all configuration values load correctly."""
    print("Configuration loaded:")
    print(f"  CASPIAN_BASE_URL: {CASPIAN_BASE_URL}")
    print(f"  CASPIAN_API_KEY: {'✓ set' if CASPIAN_API_KEY else '✗ missing'}")
    print(f"  IG_ACCESS_TOKEN: {'✓ set' if IG_ACCESS_TOKEN else '✗ missing'}")
    print(f"  IG_VERIFY_TOKEN: {'✓ set' if IG_VERIFY_TOKEN else '✗ missing'}")
    print(f"  MY_IG_ID: {MY_IG_ID or '✗ missing'}")
    print(f"  IG_API_VERSION: {IG_API_VERSION}")
    print(f"  FEATHERLESS_API_KEY: {'✓ set' if FEATHERLESS_API_KEY else '✗ missing'}")
    print(f"  FEATHERLESS_BASE_URL: {FEATHERLESS_BASE_URL}")
    print(f"  FEATHERLESS_MODEL: {FEATHERLESS_MODEL}")
    print(f"  DB_PATH: {DB_PATH}")
    print(f"  WEBHOOK_PORT: {WEBHOOK_PORT}")
