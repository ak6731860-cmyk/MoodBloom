"""Counts messages / photos / videos / GIFs / stickers etc. for /ownerstats.

Counting starts when this module is first run (Telegram gives no history).
Data is kept in memory and flushed to data/media_stats.json every 30 s,
on every /ownerstats view, and at shutdown.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

from telegram import Update
from telegram.ext import Application, ContextTypes, MessageHandler, filters

import config

STATS_FILE = Path(config.DATA_FILE).parent / "media_stats.json"
ROWS = [("💬 Total messages", "messages"), ("📝 Text", "text"), ("🖼️ Photos", "photo"),
        ("🎥 Videos", "video"), ("🎞️ GIFs", "gif"), ("🎭 Stickers", "sticker"),
        ("🎤 Voice", "voice"), ("🎵 Audio", "audio"), ("📎 Files", "document"),
        ("⭕ Video notes", "video_note"), ("⌨️ Commands", "commands")]


def _load() -> dict:
    try:
        data = json.loads(STATS_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("since", datetime.now().isoformat(timespec="seconds"))
            data.setdefault("total", {})
            data.setdefault("daily", {})
            data.setdefault("chats", {})
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"since": datetime.now().isoformat(timespec="seconds"), "total": {}, "daily": {}, "chats": {}}


_stats = _load()
_dirty = False


def flush() -> None:
    global _dirty
    if not _dirty:
        return
    cutoff = (datetime.now() - timedelta(days=60)).date().isoformat()
    for day in [d for d in _stats["daily"] if d < cutoff]:
        _stats["daily"].pop(day, None)
    STATS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(_stats, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(STATS_FILE)
    _dirty = False


def classify(message) -> str:
    for attr, kind in (("photo", "photo"), ("animation", "gif"), ("video", "video"),
                       ("sticker", "sticker"), ("voice", "voice"), ("audio", "audio"),
                       ("video_note", "video_note"), ("document", "document"), ("text", "text")):
        if getattr(message, attr, None):
            return kind
    return "other"


async def record(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    global _dirty
    message, chat, user = update.effective_message, update.effective_chat, update.effective_user
    if not message or not chat or (user and user.is_bot):
        return
    kind = classify(message)
    is_cmd = bool(message.text and message.text.startswith("/"))
    entry = _stats["chats"].setdefault(str(chat.id), {})
    entry["title"] = chat.title or entry.get("title", "")
    entry["type"] = chat.type
    day = _stats["daily"].setdefault(datetime.now().date().isoformat(), {})
    for bucket in (_stats["total"], day, entry):
        bucket["messages"] = bucket.get("messages", 0) + 1
        bucket[kind] = bucket.get(kind, 0) + 1
        if is_cmd:
            bucket["commands"] = bucket.get("commands", 0) + 1
    _dirty = True


def summary_text() -> str:
    flush()
    today = _stats["daily"].get(datetime.now().date().isoformat(), {})
    total = _stats["total"]
    lines = ["📸 MESSAGES & MEDIA (aaj → total)"]
    for label, key in ROWS:
        lines.append(f"• {label}: {int(today.get(key, 0)):,} → {int(total.get(key, 0)):,}")
    top = sorted(((cid, c) for cid, c in _stats["chats"].items() if c.get("type") in ("group", "supergroup")),
                 key=lambda x: x[1].get("messages", 0), reverse=True)[:5]
    if top:
        lines.append("")
        lines.append("🏆 Top groups")
        for i, (cid, c) in enumerate(top, 1):
            lines.append(f"{i}. {(c.get('title') or cid)[:28]} — {int(c.get('messages', 0)):,}")
    lines.append(f"\n🕒 Counting shuru: {str(_stats['since'])[:16].replace('T', ' ')}")
    return "\n".join(lines)


async def _flush_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    flush()


async def post_shutdown(application: Application) -> None:
    flush()


def register_handlers(application: Application) -> None:
    application.add_handler(
        MessageHandler(filters.ALL & ~filters.StatusUpdate.ALL, record, block=False), group=-90)
    if application.job_queue is not None:
        application.job_queue.run_repeating(_flush_job, interval=30, first=30, name="moodbloom_media_stats_flush")
