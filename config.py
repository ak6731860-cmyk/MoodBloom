import os
from dotenv import load_dotenv
from zoneinfo import ZoneInfo

from text_utils import bold

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN missing in .env")

TIMEZONE = ZoneInfo("Asia/Kolkata")


# ------------------------------------------------------------
# OWNER ACCESS
# ------------------------------------------------------------
# Put your own numeric Telegram user ID in .env:
#   OWNER_ID=123456789
# More than one owner/co-owner is allowed:
#   OWNER_IDS=123456789,987654321
# Send /myid to the bot if you do not know your numeric ID.

def _parse_owner_ids(*raw_values):
    found = []
    for raw in raw_values:
        for part in str(raw or "").replace(";", ",").replace(" ", ",").split(","):
            part = part.strip()
            if part.lstrip("-").isdigit() and int(part) > 0:
                value = int(part)
                if value not in found:
                    found.append(value)
    return found


_OWNER_LIST = _parse_owner_ids(os.getenv("OWNER_ID"), os.getenv("OWNER_IDS"))

# Primary owner (0 means "not configured").
OWNER_ID = _OWNER_LIST[0] if _OWNER_LIST else 0
OWNER_IDS = frozenset(_OWNER_LIST)


def is_owner(user_id):
    """True only for IDs listed in OWNER_ID / OWNER_IDS."""
    try:
        return int(user_id) in OWNER_IDS
    except (TypeError, ValueError):
        return False

DATA_FILE = "data/history.json"

BOT_NAME = "MoodBloom"

VERSION = "6.0 Owner Control + Premium Character Edition"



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
