"""Per-user / per-group switches for automatic daily messages.

Fixes the "I turned everything off but morning/afternoon/night still arrive"
problem: every scheduled wish now checks these switches before sending.
Private chats are controlled by the user, groups by group admins.
"""
from __future__ import annotations

import json
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application, CallbackQueryHandler, CommandHandler, ContextTypes,
)

import config

PREFS_FILE = Path(config.DATA_FILE).parent / "daily_prefs.json"

KINDS = {
    "morning": "🌅 Good Morning",
    "afternoon": "🌤️ Good Afternoon",
    "night": "🌙 Good Night",
    "mystery": "🕵️ Daily Mystery",
}


def _load() -> dict:
    try:
        data = json.loads(PREFS_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("users", {})
            data.setdefault("groups", {})
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"users": {}, "groups": {}}


def _save(data: dict) -> None:
    PREFS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = PREFS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(PREFS_FILE)


def _entry(data: dict, chat_id, is_group: bool) -> dict:
    bucket = data["groups" if is_group else "users"]
    return bucket.setdefault(str(chat_id), {})


def is_enabled(kind: str, chat_id, is_group: bool = False) -> bool:
    """True when `kind` may be sent to this chat. Default: enabled."""
    data = _load()
    entry = data["groups" if is_group else "users"].get(str(chat_id), {})
    if entry.get("all_off"):
        return False
    if entry.get(kind) is False:
        return False
    if not is_group:
        # Respect the older /notifications switches too.
        try:
            import notifications
            if not notifications.notifications_enabled(chat_id):
                return False
            if kind == "morning" and not notifications.notification_type_enabled(chat_id, "morning"):
                return False
        except Exception:
            pass
    return True


def set_kind(chat_id, is_group: bool, kind: str, value: bool) -> None:
    data = _load()
    entry = _entry(data, chat_id, is_group)
    entry[kind] = bool(value)
    if value:
        entry["all_off"] = False
    _save(data)


def set_all(chat_id, is_group: bool, off: bool) -> None:
    data = _load()
    entry = _entry(data, chat_id, is_group)
    entry["all_off"] = bool(off)
    for kind in KINDS:
        entry[kind] = not off
    _save(data)
    if not is_group:
        # Also switch off the older notification system and /remind daily jobs.
        try:
            import notifications
            notifications.set_notifications_enabled(chat_id, not off)
        except Exception as exc:
            print("daily_prefs: notifications sync failed:", exc)
        try:
            import database
            if off:
                database.disable_user_reminder(chat_id)
        except Exception as exc:
            print("daily_prefs: reminder sync failed:", exc)


# ---------------------------------------------------------------- UI

def _state(chat_id, is_group: bool, kind: str) -> bool:
    return is_enabled(kind, chat_id, is_group)


def _keyboard(chat_id, is_group: bool) -> InlineKeyboardMarkup:
    rows = []
    for kind, label in KINDS.items():
        on = _state(chat_id, is_group, kind)
        rows.append([InlineKeyboardButton(
            f"{label}  {'🟢 ON' if on else '🔴 OFF'}", callback_data=f"dp|t|{kind}")])
    rows.append([
        InlineKeyboardButton("🔕 Sab OFF", callback_data="dp|all|off"),
        InlineKeyboardButton("🔔 Sab ON", callback_data="dp|all|on"),
    ])
    if not is_group:
        rows.append([InlineKeyboardButton("⬅️ Back", callback_data="v4_notifications")])
    return InlineKeyboardMarkup(rows)


def _text(is_group: bool) -> str:
    where = "is group" if is_group else "aapke"
    return (
        "🔔 DAILY MESSAGES\n\n"
        f"Yahan se {where} automatic wishes ON/OFF karo.\n"
        "Button dabate hi setting turant save hoti hai."
    )


async def _allowed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    chat = update.effective_chat
    user = update.effective_user
    if not chat or not user:
        return False
    if chat.type == "private":
        return True
    if user.id in config.OWNER_IDS:
        return True
    try:
        admins = await context.bot.get_chat_administrators(chat.id)
        return any(a.user.id == user.id for a in admins)
    except Exception:
        return False


def _target(update: Update):
    chat = update.effective_chat
    is_group = chat.type in ("group", "supergroup")
    return (chat.id if is_group else update.effective_user.id), is_group


async def command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    if not msg:
        return
    if not await _allowed(update, context):
        await msg.reply_text("⛔ Group ki daily messages sirf admins badal sakte hain.")
        return
    cmd = (msg.text or "").split()[0].lstrip("/").split("@")[0].lower()
    chat_id, is_group = _target(update)
    if cmd == "dailyoff":
        set_all(chat_id, is_group, True)
        await msg.reply_text("🔕 Saare daily messages OFF ho gaye.", reply_markup=_keyboard(chat_id, is_group))
        return
    if cmd == "dailyon":
        set_all(chat_id, is_group, False)
        await msg.reply_text("🔔 Saare daily messages ON ho gaye.", reply_markup=_keyboard(chat_id, is_group))
        return
    await msg.reply_text(_text(is_group), reply_markup=_keyboard(chat_id, is_group))


async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query:
        return
    if not await _allowed(update, context):
        await query.answer("Sirf admins.", show_alert=True)
        return
    parts = (query.data or "").split("|")
    chat_id, is_group = _target(update)
    if len(parts) == 3 and parts[1] == "t" and parts[2] in KINDS:
        kind = parts[2]
        set_kind(chat_id, is_group, kind, not _state(chat_id, is_group, kind))
    elif len(parts) == 3 and parts[1] == "all" and parts[2] in ("on", "off"):
        set_all(chat_id, is_group, parts[2] == "off")
    elif len(parts) == 2 and parts[1] == "menu":
        pass
    await query.answer("Saved ✅")
    try:
        await query.edit_message_text(_text(is_group), reply_markup=_keyboard(chat_id, is_group))
    except Exception:
        pass  # message not modified


def register_handlers(application: Application) -> None:
    application.add_handler(CommandHandler(
        ["dailymsgs", "wishes", "dailyoff", "dailyon"], command))
    application.add_handler(CallbackQueryHandler(callback, pattern=r"^dp\|"))
