import os
from pathlib import Path
from dotenv import load_dotenv

# Ensure .env is found regardless of working directory
_env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(_env_path, override=True)

# ── Slack ───────────────────────────────────────────────────────────────────
SLACK_BOT_TOKEN: str = os.environ["SLACK_BOT_TOKEN"]
SLACK_APP_TOKEN: str = os.environ["SLACK_APP_TOKEN"]

# ── Claude ──────────────────────────────────────────────────────────────────
ANTHROPIC_API_KEY: str = os.environ["ANTHROPIC_API_KEY"]

# ── Outreach ────────────────────────────────────────────────────────────────
OUTREACH_API_KEY: str = os.getenv("OUTREACH_API_KEY", "")

# ── Salesforce ──────────────────────────────────────────────────────────────
SALESFORCE_ACCESS_TOKEN: str = os.getenv("SALESFORCE_ACCESS_TOKEN", "")
SALESFORCE_INSTANCE_URL: str = os.getenv("SALESFORCE_INSTANCE_URL", "")  # e.g. https://amplitude.my.salesforce.com
SALESFORCE_SDR_USER_ID: str = os.getenv("SALESFORCE_SDR_USER_ID", "005VH00000N7CbtYAF")  # Philip Nordblad

# ── Glean ───────────────────────────────────────────────────────────────────
GLEAN_API_KEY: str = os.getenv("GLEAN_API_KEY", "")
GLEAN_INSTANCE: str = os.getenv("GLEAN_INSTANCE", "amplitude")

# ── ZoomInfo ────────────────────────────────────────────────────────────────
ZOOMINFO_API_KEY: str = os.getenv("ZOOMINFO_API_KEY", "")

# ── Mutiny (stretch) ───────────────────────────────────────────────────────
MUTINY_API_KEY: str = os.getenv("MUTINY_API_KEY", "")

# ── Database (PostgreSQL for prod, SQLite for local) ──────────────────
DATABASE_URL: str = os.getenv("DATABASE_URL", "")  # postgres://... for prod

# ── Redis (optional — in-memory cache used when not set) ───────────────
REDIS_URL: str = os.getenv("REDIS_URL", "")

# ── Web layer ──────────────────────────────────────────────────────────
WEB_BASE_URL: str = os.getenv("WEB_BASE_URL", "http://localhost:8000")
WEB_PORT: int = int(os.getenv("WEB_PORT", "8000"))

# ── Bot behaviour ───────────────────────────────────────────────────────────
SDR_CHANNEL_ID: str = os.getenv("SDR_CHANNEL_ID", "")
DIGEST_HOUR: int = int(os.getenv("DIGEST_HOUR", "9"))
DB_PATH: str = os.getenv("DB_PATH", "sdr_bot.db")
