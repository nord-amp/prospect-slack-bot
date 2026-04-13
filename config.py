import os
from dotenv import load_dotenv

load_dotenv()

SLACK_BOT_TOKEN: str = os.environ["SLACK_BOT_TOKEN"]
SLACK_APP_TOKEN: str = os.environ["SLACK_APP_TOKEN"]
ANTHROPIC_API_KEY: str = os.environ["ANTHROPIC_API_KEY"]

OUTREACH_API_KEY: str = os.getenv("OUTREACH_API_KEY", "")
SIXSENSE_API_KEY: str = os.getenv("SIXSENSE_API_KEY", "")

SDR_CHANNEL_ID: str = os.getenv("SDR_CHANNEL_ID", "")
DIGEST_HOUR: int = int(os.getenv("DIGEST_HOUR", "9"))
DB_PATH: str = os.getenv("DB_PATH", "nudges.db")
