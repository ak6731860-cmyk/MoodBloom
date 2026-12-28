"""Shared helpers for the MoodBloom V7 feature modules.

* JsonStore  – tiny in-memory JSON database with atomic, debounced saves
               (no more rewriting a big file on every message).
* helpers    – cooldowns, name cache, admin check, progress bars, IST time.
"""
from __future__ import annotations

import json
import time as _time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

from telegram import Update, User
from telegram.error import TelegramError
from telegram.ext import Application, ContextTypes

import config

DATA_DIR = Path(config.DATA_FILE).parent
LINE = "━━━━━━━━━━━━━━━━━━━━"


# ------------------------------------------------------------------ storage

_STORES: list["JsonStore"] = []


class JsonStore:
    """dict-like JSON file. Mutate `.data`, then call `.touch()`."""

    def __init__(self, filename: str, default: Callable[[], dict] = dict) -> None:
        self.path = DATA_DIR / filename
        self.data: dict = self._load(default)
        self.dirty = False
        _STORES.append(self)

    def _load(self, default: Callable[[], dict]) -> dict:
        try:
            obj = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(obj, dict):
                return obj
        except (OSError, json.JSONDecodeError):
            pass
        return default()

    def touch(self) -> None:
        self.dirty = True

    def flush(self) -> None:
        if not self.dirty:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)
        self.dirty = False


EXTRA_FLUSHERS: list = []   # plain callables (database.flush, v4_data.flush, ...) registered by bot.py


def flush_all() -> None:
    for store in _STORES:
        try:
            store.flush()
        except OSError as exc:
            print("Store flush failed:", store.path.name, exc)
    for fn in EXTRA_FLUSHERS:
        try:
            fn()
        except Exception as exc:
            print("Flush failed:", getattr(fn, "__module__", "?"), exc)


async def _flush_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    flush_all()


async def post_shutdown(application: Application) -> None:
    flush_all()
    try:
        import media_stats
        media_stats.flush()
    except Exception:
        pass


def register_flush(application: Application) -> None:
    if application.job_queue is not None:
        application.job_queue.run_repeating(_flush_job, interval=10, first=10, name="moodbloom_store_flush")


# ------------------------------------------------------------------ time

def now() -> datetime:
    return datetime.now(config.TIMEZONE)


def today() -> str:
    return now().date().isoformat()


def yesterday() -> str:
    return (now().date() - timedelta(days=1)).isoformat()


def week_key() -> str:
    iso = now().isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def month_key() -> str:
    return now().strftime("%Y-%m")


# ------------------------------------------------------------------ names

_names = JsonStore("names.json")


def remember(user: User | None) -> None:
    if not user or user.is_bot:
        return
    name = (user.full_name or user.first_name or "User").strip() or "User"
    entry = _names.data.get(str(user.id))
    if entry != name:
        _names.data[str(user.id)] = name
        _names.touch()


def name_of(user_id) -> str:
    return _names.data.get(str(user_id)) or f"User {user_id}"


# ------------------------------------------------------------------ misc helpers

_cooldowns: dict[str, float] = {}


def on_cooldown(key: str, seconds: float) -> bool:
    """True if `key` was used less than `seconds` ago (and records this use otherwise)."""
    t = _time.time()
    if t - _cooldowns.get(key, 0) < seconds:
        return True
    _cooldowns[key] = t
    if len(_cooldowns) > 5000:
        for k in [k for k, v in _cooldowns.items() if t - v > 3600]:
            _cooldowns.pop(k, None)
    return False


def bar(value: float, maximum: float, width: int = 10, full: str = "█", empty: str = "░") -> str:
    maximum = max(maximum, 1)
    filled = max(0, min(width, int(round(width * value / maximum))))
    return full * filled + empty * (width - filled)


def header(icon: str, title: str) -> str:
    return f"{icon} {title}\n{LINE}\n"


def is_group_chat(update: Update) -> bool:
    chat = update.effective_chat
    return bool(chat and chat.type in ("group", "supergroup"))


async def is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user, chat = update.effective_user, update.effective_chat
    if not user or not chat:
        return False
    if config.is_owner(user.id) or chat.type == "private":
        return True
    try:
        member = await context.bot.get_chat_member(chat.id, user.id)
        return member.status in ("administrator", "creator")
    except TelegramError:
        return False


def reply_target(update: Update) -> User | None:
    msg = update.effective_message
    if msg and msg.reply_to_message and msg.reply_to_message.from_user:
        return msg.reply_to_message.from_user
    return None


def command_name(update: Update) -> str:
    text = (update.effective_message.text or "") if update.effective_message else ""
    return text.split()[0].lstrip("/").split("@")[0].lower() if text else ""


def command_args_text(update: Update) -> str:
    """Everything after the command, newlines kept."""
    text = (update.effective_message.text or "") if update.effective_message else ""
    parts = text.split(None, 1)
    return parts[1].strip() if len(parts) > 1 else ""


def parse_amount(text: str, default: int | None = None) -> int | None:
    token = (text or "").strip().split()[0] if (text or "").strip() else ""
    token = token.lower().replace(",", "")
    mult = 1
    if token.endswith("k"):
        mult, token = 1000, token[:-1]
    return int(token) * mult if token.isdigit() else default


def deep_link(bot_username: str, payload: str) -> str:
    return f"https://t.me/{bot_username}?start={payload}"


# ------------------------------------------------------------------ load protection

import asyncio as _asyncio
import time as _time

_locks: dict[int, "_asyncio.Lock"] = {}


def user_lock(user_id: int) -> "_asyncio.Lock":
    """One lock per user: money commands use it so two quick taps can never double-spend."""
    lock = _locks.get(user_id)
    if lock is None:
        if len(_locks) > 5000:
            for uid in [u for u, l in _locks.items() if not l.locked()][:2500]:
                _locks.pop(uid, None)
        lock = _locks[user_id] = _asyncio.Lock()
    return lock


_hits: dict[int, list[float]] = {}
_muted: dict[int, float] = {}
FLOOD_LIMIT, FLOOD_WINDOW, FLOOD_MUTE = 12, 10.0, 30.0   # >12 updates in 10 s -> ignored for 30 s


def flooding(user_id: int) -> bool:
    """True when this user is sending updates far faster than a human can (spam/abuse guard)."""
    t = _time.monotonic()
    until = _muted.get(user_id)
    if until:
        if t < until:
            return True
        _muted.pop(user_id, None)
    hits = [x for x in _hits.get(user_id, ()) if t - x < FLOOD_WINDOW]
    hits.append(t)
    _hits[user_id] = hits
    if len(hits) > FLOOD_LIMIT:
        _muted[user_id] = t + FLOOD_MUTE
        _hits.pop(user_id, None)
        return True
    if len(_hits) > 20000:  # keep memory bounded
        for uid in [u for u, h in _hits.items() if not h or t - h[-1] > FLOOD_WINDOW][:10000]:
            _hits.pop(uid, None)
    return False
