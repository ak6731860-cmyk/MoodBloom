import os
from dotenv import load_dotenv
from zoneinfo import ZoneInfo

from text_utils import bold

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN missing in .env")

TIMEZONE = ZoneInfo("Asia/Kolkata")


def _parse_owner_ids(raw):
    ids = set()
    for part in str(raw or "").replace(";", ",").split(","):
        part = part.strip()
        if part.lstrip("-").isdigit():
            ids.add(int(part))
    return ids


# Owner(s) of the bot. Put your numeric Telegram ID in .env:
# OWNER_ID=123456789        (several owners: OWNER_ID=111,222)
# Send /id to the bot to find your ID.
OWNER_IDS = _parse_owner_ids(os.getenv("OWNER_ID") or os.getenv("OWNER_IDS"))

DATA_FILE = "data/history.json"

BOT_NAME = "MoodBloom"

VERSION = "4.3 Character Identity Edition"



# Welcome / Goodbye defaults
DEFAULT_WELCOME_MESSAGE = (
    f"🌸 {bold('Welcome to MoodBloom!')}\n\n"
    "👋 Hey {name}!\n"
    f"Welcome to {bold('{group}')} 💖\n\n"
    "💭 Share moods\n"
    "📊 Group insights\n"
    "🏆 Leaderboard\n"
    "🎮 Fun games\n\n"
    "🌈 Let's keep this space positive!"
)

DEFAULT_GOODBYE_MESSAGE = (
    f"👋 {bold('Goodbye, {name}!')}\n\n"
    "🌸 Take care and keep blooming.\n"
    "— MoodBloom • {group}"
)

# Scheduler times (hours, minutes) — IST
MORNING_WISH_HOUR = 8
DAILY_GOALS_HOUR = 8
DAILY_REWARDS_HOUR = 8
BIRTHDAY_HOUR = 8
DAILY_MAINTENANCE_HOUR = 0
AUTO_BACKUP_HOUR = 3
