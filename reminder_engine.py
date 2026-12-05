"""MoodBloom custom reminder engine — V6.

* Personal reminders are isolated by Telegram user ID; group reminders by chat ID.
* "Send reminder to a person": the recipient gets a LOUD (non-silent) message that
  clearly says WHO sent it. If the DM cannot be delivered and the reminder was created
  inside a group, the bot falls back to an @mention in that group.
* Recipients get Done / +10 min / Block-sender buttons.
* Repeat: once / daily / weekly.
* Quick commands: /remindme and /remindto (reply to someone in a group).
* Safe storage: the dispatcher never writes a stale copy of the database, so reminders
  created while it is sending are not lost.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Any

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, MessageEntity, Update, User
from telegram.ext import (
    Application, CallbackQueryHandler, CommandHandler,
    ContextTypes, MessageHandler, filters,
)

import config
import group_data

REMINDER_FILE = Path(config.DATA_FILE).parent / "reminders.json"
FLOW_KEY = "moodbloom_reminder_flow"
CHECK_INTERVAL_SECONDS = 20
MAX_PENDING_PERSON_REMINDERS = 15   # anti-spam: pending reminders one person may send to others
SNOOZE_MINUTES = 10

# Every conversational "waiting for input" key used anywhere in the bot (for a universal /cancel).
ALL_FLOW_KEYS = (
    FLOW_KEY, "awaiting_birthday_input", "awaiting_group_reminder_input", "awaiting_quiet_hours_input",
    "awaiting_reminder_input", "waiting_for_note", "waiting_for_reminder", "waiting_for_study_custom",
    "group_announcement_mode",
)


# ============================================================
# STORAGE
# ============================================================

def _now() -> datetime:
    return datetime.now(config.TIMEZONE)


def _load() -> dict[str, Any]:
    REMINDER_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not REMINDER_FILE.exists():
        return {"personal": {}, "groups": {}, "blocks": {}}
    try:
        data = json.loads(REMINDER_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Invalid reminder database")
    except (OSError, json.JSONDecodeError, ValueError):
        backup = REMINDER_FILE.with_suffix(".corrupt.json")
        try:
            if not backup.exists():
                REMINDER_FILE.replace(backup)
        except OSError:
            pass
        data = {}
    data.setdefault("personal", {})
    data.setdefault("groups", {})
    data.setdefault("blocks", {})
    return data


def _save(data: dict[str, Any]) -> None:
    REMINDER_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = REMINDER_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(REMINDER_FILE)


def _scope_key(scope: str, scope_id: int | str) -> str:
    return str(scope_id)


def _items(data: dict[str, Any], scope: str, scope_id: int | str) -> list[dict[str, Any]]:
    return data.setdefault(scope, {}).setdefault(_scope_key(scope, scope_id), [])


def _find(data: dict[str, Any], reminder_id: str):
    for scope in ("personal", "groups"):
        for scope_id, items in data.get(scope, {}).items():
            if isinstance(items, list):
                for item in items:
                    if item.get("id") == reminder_id:
                        return scope, scope_id, item
    return None


def _update_item(reminder_id: str, **fields) -> bool:
    """Reload the DB, change ONE reminder, save. No await in between => no lost updates."""
    data = _load()
    found = _find(data, reminder_id)
    if not found:
        return False
    found[2].update(fields)
    _save(data)
    return True


def is_blocked(recipient_id: int | str, sender_id: int | str, data: dict[str, Any] | None = None) -> bool:
    data = data or _load()
    return str(sender_id) in [str(x) for x in data.get("blocks", {}).get(str(recipient_id), [])]


def _set_block(recipient_id: int, sender_id: int, blocked: bool) -> None:
    data = _load()
    current = [str(x) for x in data["blocks"].get(str(recipient_id), [])]
    if blocked and str(sender_id) not in current:
        current.append(str(sender_id))
    if not blocked:
        current = [x for x in current if x != str(sender_id)]
    data["blocks"][str(recipient_id)] = current
    _save(data)


# ============================================================
# TIME PARSING
# ============================================================

def _parse_clock(text: str) -> time:
    value = text.strip().lower().replace(".", ":")
    match = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", value)
    if not match or (match.group(2) is None and match.group(3) is None):
        raise ValueError("clock")
    hour, minute, suffix = int(match.group(1)), int(match.group(2) or 0), match.group(3)
    if suffix:
        if not 1 <= hour <= 12:
            raise ValueError("clock")
        hour = hour % 12 + (12 if suffix == "pm" else 0)
    if hour > 23 or minute > 59:
        raise ValueError("clock")
    return time(hour, minute)


def _parse_relative(value: str) -> timedelta:
    match = re.fullmatch(r"(?:in|after)?\s*((?:\d+\s*[a-z]+\s*)+)", value.strip().lower())
    if not match:
        raise ValueError("relative")
    total = timedelta()
    for number, unit in re.findall(r"(\d+)\s*([a-z]+)", match.group(1)):
        n = int(number)
        if unit in ("d", "day", "days"):
            total += timedelta(days=n)
        elif unit in ("h", "hr", "hrs", "hour", "hours"):
            total += timedelta(hours=n)
        elif unit in ("m", "min", "mins", "minute", "minutes"):
            total += timedelta(minutes=n)
        else:
            raise ValueError("relative")
    if total <= timedelta(0) or total > timedelta(days=365):
        raise ValueError("relative")
    return total


def parse_due_datetime(raw: str) -> datetime:
    """Accept common date/time formats in the configured timezone.

    18:30 · 6:30pm · 6pm · tomorrow 09:15 · today 21:00 · in 30m · 2h30m · 1 day
    2026-12-31 18:30 · 31-12-2026 18:30 · 31 Dec 2026 18:30
    """
    value = raw.strip().lower()
    now = _now()
    formats = ("%Y-%m-%d %H:%M", "%d-%m-%Y %H:%M", "%d/%m/%Y %H:%M", "%d %b %Y %H:%M", "%d %B %Y %H:%M")
    due = None
    try:
        if value.startswith("tomorrow "):
            due = datetime.combine(now.date() + timedelta(days=1), _parse_clock(value[9:]), tzinfo=config.TIMEZONE)
        elif value.startswith("today "):
            due = datetime.combine(now.date(), _parse_clock(value[6:]), tzinfo=config.TIMEZONE)
        else:
            try:
                clock = _parse_clock(value)
                due = datetime.combine(now.date(), clock, tzinfo=config.TIMEZONE)
                if due <= now:
                    due += timedelta(days=1)
            except ValueError:
                due = None
            if due is None:
                try:
                    due = now + _parse_relative(value)
                except ValueError:
                    due = None
    except ValueError:
        raise ValueError("Date/time format samajh nahi aaya.")
    if due is None:
        for fmt in formats:
            try:
                due = datetime.strptime(raw.strip(), fmt).replace(tzinfo=config.TIMEZONE)
                break
            except ValueError:
                continue
    if due is None:
        raise ValueError("Date/time format samajh nahi aaya.")
    if due <= now + timedelta(seconds=3):
        raise ValueError("Time future mein hona chahiye. Thoda aage ka time do.")
    return due


def split_time_and_text(raw: str) -> tuple[datetime, str]:
    """'18:30 | Paani peena' or 'in 30m Break lo' -> (due, text)."""
    raw = raw.strip()
    if "|" in raw:
        left, right = raw.split("|", 1)
        return parse_due_datetime(left), right.strip()
    tokens = raw.split()
    for count in (4, 3, 2, 1):
        if len(tokens) > count:
            try:
                return parse_due_datetime(" ".join(tokens[:count])), " ".join(tokens[count:])
            except ValueError:
                continue
    raise ValueError("Time + message dono chahiye.")


def _parse_content(raw: str) -> tuple[str, str]:
    raw = raw.strip()
    if "|" in raw:
        title, message = raw.split("|", 1)
        title, message = title.strip(), message.strip()
        if title and message:
            return title[:100], message[:3500]
    if not raw:
        raise ValueError("Message blank hai.")
    return raw[:80], raw[:3500]


# ============================================================
# HELPERS
# ============================================================

def _u16(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def _markup(rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(rows)


def _btn(text: str, callback: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text, callback_data=callback)


def _display(user) -> str:
    return (getattr(user, "full_name", None) or getattr(user, "first_name", None)
            or getattr(user, "username", None) or "Someone")[:60]


def _sender_label(item: dict[str, Any]) -> str:
    name = item.get("creator_name") or "Someone"
    username = item.get("creator_username")
    return f"{name} (@{username})" if username else str(name)


def _menu(scope: str, admin: bool = True) -> InlineKeyboardMarkup:
    if scope == "groups":
        rows = []
        if admin:
            rows += [[_btn("➕ Reminder in this group", "rem2|new|group")],
                     [_btn("📋 This group's reminders", "rem2|list|group")]]
        rows += [[_btn("➕ Reminder for me", "rem2|new|self")],
                 [_btn("📨 Send reminder to a person", "rem2|new|person_group")],
                 [_btn("📋 My saved reminders", "rem2|list|personal")]]
    else:
        rows = [[_btn("➕ Reminder for me", "rem2|new|self")],
                [_btn("📨 Send reminder to a person", "rem2|new|person_personal")],
                [_btn("📋 My saved reminders", "rem2|list|personal")]]
        rows.append([_btn("🏠 Home", "home")])
    return _markup(rows)


async def _is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    chat, user = update.effective_chat, update.effective_user
    if not chat or chat.type not in ("group", "supergroup") or not user:
        return False
    if config.is_owner(user.id):
        return True
    try:
        admins = await context.bot.get_chat_administrators(chat.id)
        return any(member.user.id == user.id for member in admins)
    except Exception:
        return False


def _resolve_username(raw: str) -> int | None:
    """Resolve only usernames previously observed in a group (bots cannot look up arbitrary @usernames)."""
    username = raw.strip().lstrip("@").casefold()
    if not username:
        return None
    try:
        groups = group_data.load_groups()
    except Exception:
        return None
    for group in groups.values():
        members = group.get("members", {}) if isinstance(group, dict) else {}
        for uid, member in members.items():
            if isinstance(member, dict):
                saved = str(member.get("username") or "").lstrip("@").casefold()
                if saved and saved == username:
                    try:
                        return int(member.get("user_id") or uid)
                    except (TypeError, ValueError):
                        continue
    return None


async def _reach(bot, user_id: int) -> tuple[str | None, bool]:
    """(display name, can the bot DM this user?)"""
    try:
        chat = await bot.get_chat(user_id)
        name = " ".join(x for x in (getattr(chat, "first_name", None), getattr(chat, "last_name", None)) if x)
        return (name or getattr(chat, "username", None) or None), True
    except Exception:
        return None, False


def _pending_person_count(data: dict[str, Any], creator_id: int) -> int:
    total = 0
    for items in data.get("personal", {}).values():
        if isinstance(items, list):
            total += sum(1 for i in items if i.get("status") == "pending" and i.get("delivery") == "person"
                         and str(i.get("creator_id")) == str(creator_id) and str(i.get("recipient_id")) != str(creator_id))
    return total


def _after_command(message) -> str:
    parts = (message.text or "").split(None, 1)
    return parts[1].strip() if len(parts) > 1 else ""


def _due_label(due: datetime) -> str:
    return due.strftime("%d %b %Y, %I:%M %p") + " IST"


# ============================================================
# CREATING REMINDERS
# ============================================================

def create_reminder(*, scope: str, scope_id: str, delivery: str, target_id: int, creator, title: str, message: str,
                    due: datetime, recipient_id: int | None = None, recipient_name: str | None = None,
                    origin_chat_id: int | None = None) -> dict[str, Any]:
    reminder = {
        "id": uuid.uuid4().hex[:12],
        "scope": scope,
        "scope_id": str(scope_id),
        "delivery": delivery,
        "target_id": int(target_id),
        "recipient_id": recipient_id,
        "recipient_name": recipient_name,
        "creator_id": creator.id,
        "creator_name": _display(creator),
        "creator_username": getattr(creator, "username", None),
        "origin_chat_id": origin_chat_id,
        "title": title,
        "message": message,
        "due_at": due.isoformat(),
        "created_at": _now().isoformat(),
        "repeat": "once",
        "status": "pending",
    }
    data = _load()
    _items(data, scope, scope_id).append(reminder)
    _save(data)
    return reminder


def _saved_keyboard(reminder: dict[str, Any], scope: str) -> InlineKeyboardMarkup:
    rows = []
    if reminder.get("delivery") != "person":
        rows.append([_btn("🔁 Make daily", f"rem2|rep|{reminder['id']}|daily"),
                     _btn("🔁 Make weekly", f"rem2|rep|{reminder['id']}|weekly")])
    rows.append([_btn("📋 My reminders", "rem2|list|personal" if scope == "personal" else "rem2|list|group")])
    rows.append([_btn("⬅️ Reminder menu", f"rem2|menu|{'group' if scope == 'groups' else 'personal'}")])
    return _markup(rows)


def _saved_text(reminder: dict[str, Any], due: datetime, note: str = "") -> str:
    delivery = reminder["delivery"]
    if delivery == "self":
        target = "aapko (DM)"
    elif delivery == "group":
        target = "is group mein"
    else:
        target = f"{reminder.get('recipient_name') or reminder.get('recipient_id')} ko (aapke naam ke saath)"
    return (
        "✅ Reminder save ho gaya!\n\n"
        f"📌 {reminder['title']}\n"
        f"🕒 {_due_label(due)}\n"
        f"📨 Delivery: {target}\n"
        f"{note}\n"
        "Bot restart ke baad bhi ye reminder safe rahega."
    )


async def _quick_create(update: Update, context: ContextTypes.DEFAULT_TYPE, *, person: bool,
                        recipient=None, raw: str) -> None:
    message, user, chat = update.effective_message, update.effective_user, update.effective_chat
    try:
        due, text = split_time_and_text(raw)
        if not text:
            raise ValueError("Message blank hai.")
        title, body = _parse_content(text)
    except ValueError as error:
        hint = "/remindto <time> | <message>  (kisi ke message ko reply karke)" if person else "/remindme <time> | <message>"
        await message.reply_text(f"❗ {error}\n\nUsage: {hint}\nExamples: 18:30 | Paani peena • in 30m | Break lo • tomorrow 9am | Meeting")
        return

    in_group = chat.type in ("group", "supergroup")
    data = _load()
    if person and recipient is not None and recipient.id != user.id:
        if getattr(recipient, "is_bot", False):
            await message.reply_text("🤖 Bots ko reminder nahi bhej sakte.")
            return
        if _pending_person_count(data, user.id) >= MAX_PENDING_PERSON_REMINDERS:
            await message.reply_text(f"⚠️ Aapke {MAX_PENDING_PERSON_REMINDERS} reminders already pending hain. Kuch deliver hone do ya delete karo.")
            return
        name, reachable = await _reach(context.bot, recipient.id)
        if not reachable and not in_group:
            await message.reply_text("⚠️ Is user ne abhi bot ko /start nahi kiya, isliye DM nahi ja payega. Group mein reply karke /remindto use karo.")
            return
        reminder = create_reminder(scope="personal", scope_id=str(user.id), delivery="person", target_id=recipient.id, creator=user,
                                   title=title, message=body, due=due, recipient_id=recipient.id, recipient_name=_display(recipient),
                                   origin_chat_id=chat.id if in_group else None)
        note = "" if reachable else "ℹ️ User ne bot start nahi kiya — reminder is group mein @mention ke saath aayega.\n"
        await message.reply_text(_saved_text(reminder, due, note), reply_markup=_saved_keyboard(reminder, "personal"))
        return
    reminder = create_reminder(scope="personal", scope_id=str(user.id), delivery="self", target_id=user.id, creator=user,
                               title=title, message=body, due=due, recipient_id=user.id, recipient_name=_display(user),
                               origin_chat_id=chat.id if in_group else None)
    note = "" if not in_group else "ℹ️ Reminder aapko DM mein milega — pehle mujhe private mein /start kar lo.\n"
    await message.reply_text(_saved_text(reminder, due, note), reply_markup=_saved_keyboard(reminder, "personal"))


async def remindme_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    await _quick_create(update, context, person=False, raw=_after_command(update.effective_message))


async def remindto_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message or not update.effective_user:
        return
    raw = _after_command(message)
    recipient = message.reply_to_message.from_user if message.reply_to_message and message.reply_to_message.from_user else None
    if recipient is None and raw:
        first, _, rest = raw.partition(" ")
        rid = int(first) if re.fullmatch(r"\d{4,20}", first) else _resolve_username(first)
        if rid:
            class _Stub:  # minimal user-like object for ID based targets
                id = rid
                is_bot = False
                full_name = first.lstrip("@")
                first_name = first.lstrip("@")
                username = None
            recipient, raw = _Stub(), rest
    if recipient is None:
        await message.reply_text("📨 Kisi ke message ko reply karke likho:\n/remindto 18:30 | Paani peena\n\nYa: /remindto <user_id> 18:30 | message")
        return
    await _quick_create(update, context, person=True, recipient=recipient, raw=raw)


# ============================================================
# MENUS / LISTS
# ============================================================

def _list_keyboard(scope: str, scope_id: str, reminders: list[dict[str, Any]], page: int = 0) -> InlineKeyboardMarkup:
    page_size = 10
    total_pages = max(1, (len(reminders) + page_size - 1) // page_size)
    page = max(0, min(page, total_pages - 1))
    start = page * page_size
    rows = []
    for item in reminders[start:start + page_size]:
        try:
            due_label = datetime.fromisoformat(item.get("due_at", "")).strftime("%d %b, %I:%M %p")
        except (ValueError, TypeError):
            due_label = "time unavailable"
        icon = {"pending": "⏳", "sent": "✅", "failed": "⚠️"}.get(item.get("status"), "📌")
        repeat = {"daily": "🔁", "weekly": "🔁"}.get(item.get("repeat"), "")
        who = "→" + str(item.get("recipient_name") or "")[:8] if item.get("delivery") == "person" else ""
        label = f"🗑️ {icon}{repeat} {due_label} · {item.get('title', 'Reminder')[:16]}{who}"
        rows.append([_btn(label, f"rem2|del|{scope}|{scope_id}|{item.get('id', '')}")])
    kind = "group" if scope == "groups" else "personal"
    nav = []
    if page > 0:
        nav.append(_btn("⬅️ Previous", f"rem2|list|{kind}|{page - 1}"))
    if page < total_pages - 1:
        nav.append(_btn("Next ➡️", f"rem2|list|{kind}|{page + 1}"))
    if nav:
        rows.append(nav)
    rows.append([_btn("🔄 Refresh", f"rem2|list|{kind}|{page}")])
    rows.append([_btn("⬅️ Reminder menu", f"rem2|menu|{kind}")])
    return _markup(rows)


async def reminders_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_chat or not update.effective_user or not update.effective_message:
        return
    if update.effective_chat.type in ("group", "supergroup"):
        admin = await _is_admin(update, context)
        text = ("⏰ GROUP REMINDER STUDIO\n\nGroup reminders sirf is group mein save honge."
                if admin else "⏰ REMINDER STUDIO\n\nAap apne liye ya kisi person ke liye reminder bana sakte ho.")
        await update.effective_message.reply_text(
            text + "\n\n⚡ Quick: /remindme 18:30 | Paani peena\n📨 Kisi ko: unke message par reply karke /remindto in 30m | Call karna",
            reply_markup=_menu("groups", admin))
        return
    await update.effective_message.reply_text(
        "⏰ PERSONAL REMINDER STUDIO\n\nYahan save kiye reminders sirf aapke account mein dikhenge.\n\n"
        "⚡ Quick: /remindme in 30m | Break lo\n📨 Kisi ko bhejna ho to \"Send reminder to a person\" use karo.",
        reply_markup=_menu("personal"))


async def cancel_reminder_flow(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Universal /cancel: clears every pending 'waiting for input' flow in the bot."""
    cleared = False
    for key in ALL_FLOW_KEYS:
        if context.user_data.pop(key, None):
            cleared = True
    if update.effective_message:
        await update.effective_message.reply_text(
            "✅ Cancel ho gaya." if cleared else "Abhi koi setup chal nahi raha. Naya reminder: /reminders")


async def unblock_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, message = update.effective_user, update.effective_message
    if not user or not message:
        return
    data = _load()
    count = len(data["blocks"].get(str(user.id), []))
    data["blocks"][str(user.id)] = []
    _save(data)
    await message.reply_text(f"✅ {count} blocked sender(s) unblock ho gaye." if count else "Aapne kisi sender ko block nahi kiya hai.")


# ============================================================
# CALLBACKS
# ============================================================

async def _flow_prompt(message, delivery: str) -> None:
    if delivery == "person":
        await message.reply_text(
            "👤 Recipient chuno — in mein se koi ek bhejo:\n"
            "• Unka numeric Telegram user ID\n• @username (agar bot ne unhe group mein dekha ho)\n"
            "• Unka koi forwarded message\n\n"
            "💡 Group mein aasaan tareeka: unke message par reply karke /remindto.\n/cancel se ruk sakte ho.")
    else:
        await message.reply_text(
            "✍️ Reminder ka title aur message bhejo.\n\nFormat: Title | Message\nExample: Paani peena | Abhi ek glass paani pi lo\n\n/cancel se ruk sakte ho.")


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query:
        return
    data = (query.data or "").split("|")
    user, chat = update.effective_user, update.effective_chat
    action = data[1] if len(data) > 1 else ""

    # --- recipient buttons (answer with their own toast) ---
    if data[0] == "rem2" and action in ("done", "snooze", "block", "unblock"):
        return await _recipient_action(update, context, data)

    await query.answer()
    if query.data == "menu_reminder":
        await query.edit_message_text(
            "⏰ PERSONAL REMINDER STUDIO\n\nCustom date/time, recipient delivery, repeat and unlimited saved reminders.",
            reply_markup=_menu("personal"))
        return
    if len(data) == 3 and data[0] == "rem2" and action == "menu":
        scope = "groups" if data[2] == "group" else "personal"
        in_group = bool(chat and chat.type in ("group", "supergroup"))
        if scope == "groups" and not in_group:
            scope = "personal"
        admin = await _is_admin(update, context) if scope == "groups" else True
        title = "⏰ GROUP REMINDER STUDIO" if scope == "groups" else "⏰ PERSONAL REMINDER STUDIO"
        await query.edit_message_text(title + "\n\nCustom time, date, repeat, unlimited saved reminders.", reply_markup=_menu(scope, admin))
        return
    if len(data) == 3 and data[0] == "rem2" and action == "new":
        kind = data[2]
        in_group = bool(chat and chat.type in ("group", "supergroup"))
        if kind == "group":
            if not in_group or not await _is_admin(update, context):
                await query.edit_message_text("⛔ Group reminders sirf group admins bana sakte hain.")
                return
            scope, scope_id, delivery = "groups", str(chat.id), "group"
        elif kind == "self":
            scope, scope_id, delivery = "personal", str(user.id), "self"
        else:
            scope, scope_id, delivery = "personal", str(user.id), "person"
        context.user_data[FLOW_KEY] = {
            "scope": scope, "scope_id": scope_id, "delivery": delivery,
            "step": "target" if delivery == "person" else "content",
            "creator_id": user.id, "chat_id": str(chat.id),
            "origin_chat_id": chat.id if in_group else None,
        }
        await _flow_prompt(query.message, delivery)
        return
    if len(data) in (3, 4) and data[0] == "rem2" and action == "list":
        scope = "groups" if data[2] == "group" else "personal"
        in_group = bool(chat and chat.type in ("group", "supergroup"))
        if scope == "groups" and (not in_group or not await _is_admin(update, context)):
            await query.edit_message_text("⛔ Group reminders sirf admins manage kar sakte hain.")
            return
        try:
            page = int(data[3]) if len(data) == 4 else 0
        except (TypeError, ValueError):
            page = 0
        scope_id = str(chat.id if scope == "groups" else user.id)
        reminders = _items(_load(), scope, scope_id)
        if not reminders:
            await query.edit_message_text("📭 Is jagah par abhi koi saved reminder nahi hai.", reply_markup=_menu(scope, True))
            return
        pending = sum(1 for item in reminders if item.get("status") == "pending")
        text = (f"📋 Saved reminders: {len(reminders)}\n⏳ Pending: {pending}\n"
                "Delete karne ke liye reminder ke button par tap karo. 🔁 = repeating.")
        await query.edit_message_text(text, reply_markup=_list_keyboard(scope, scope_id, reminders, page))
        return
    if len(data) == 5 and data[0] == "rem2" and action == "del":
        _, _, scope, scope_id, reminder_id = data
        expected_id = str(chat.id if scope == "groups" else user.id)
        if scope_id != expected_id:
            await query.edit_message_text("Ye reminder tumhare current scope ka nahi hai.")
            return
        if scope == "groups" and not await _is_admin(update, context):
            await query.edit_message_text("⛔ Sirf group admins reminders delete kar sakte hain.")
            return
        db = _load()
        items = _items(db, scope, scope_id)
        before = len(items)
        items[:] = [item for item in items if item.get("id") != reminder_id]
        _save(db)
        await query.edit_message_text("✅ Reminder delete kar diya." if len(items) < before else "Reminder nahi mila.", reply_markup=_menu(scope, True))
        return
    if len(data) == 4 and data[0] == "rem2" and action == "rep":
        _, _, reminder_id, mode = data
        found = _find(_load(), reminder_id)
        if not found or str(found[2].get("creator_id")) != str(user.id):
            await query.answer("Ye reminder aapka nahi hai.", show_alert=True)
            return
        if mode not in ("daily", "weekly") or found[2].get("delivery") == "person":
            await query.answer("Is reminder par repeat available nahi.", show_alert=True)
            return
        _update_item(reminder_id, repeat=mode)
        await query.edit_message_text(f"🔁 Done! Ye reminder ab {mode} repeat hoga.\n\n📌 {found[2].get('title')}\n\nDelete karne ke liye /reminders → My saved reminders.",
                                      reply_markup=_menu("personal" if chat.type == "private" else "groups", True))
        return


async def _recipient_action(update: Update, context: ContextTypes.DEFAULT_TYPE, data: list[str]) -> None:
    query, user = update.callback_query, update.effective_user
    action = data[1]
    if action == "block" and len(data) >= 3:
        _set_block(user.id, int(data[2]), True)
        await query.answer("🚫 Sender block ho gaya. Wo aapko reminders nahi bhej payega.", show_alert=True)
        try:
            await query.edit_message_reply_markup(reply_markup=_markup([[_btn("↩️ Undo block", f"rem2|unblock|{data[2]}")]]))
        except Exception:
            pass
        return
    if action == "unblock" and len(data) >= 3:
        _set_block(user.id, int(data[2]), False)
        await query.answer("✅ Unblock ho gaya.")
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass
        return
    reminder_id = data[2] if len(data) > 2 else ""
    found = _find(_load(), reminder_id)
    if not found:
        await query.answer("Ye reminder ab available nahi hai.", show_alert=True)
        return
    item = found[2]
    if str(user.id) not in (str(item.get("recipient_id")), str(item.get("target_id")), str(item.get("creator_id"))):
        await query.answer("Ye reminder aapke liye nahi hai.", show_alert=True)
        return
    if action == "done":
        await query.answer("✅ Done!")
        try:
            await query.edit_message_reply_markup(reply_markup=None)
            await query.message.reply_text("✅ Marked as done. Shabash! 🌸")
        except Exception:
            pass
        return
    if action == "snooze":
        due = _now() + timedelta(minutes=SNOOZE_MINUTES)
        data_db = _load()
        copy = dict(item)
        copy.update({"id": uuid.uuid4().hex[:12], "scope": "personal", "scope_id": str(user.id), "target_id": user.id,
                     "recipient_id": user.id, "recipient_name": _display(user), "due_at": due.isoformat(), "status": "pending",
                     "repeat": "once", "snoozed": True, "delivery": "person" if item.get("delivery") == "person" else "self",
                     "origin_chat_id": None})
        _items(data_db, "personal", str(user.id)).append(copy)
        _save(data_db)
        await query.answer(f"⏰ {SNOOZE_MINUTES} minute baad phir yaad dilaunga.")
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass


# ============================================================
# TEXT FLOW
# ============================================================

def _forwarded_user(message):
    origin = getattr(message, "forward_origin", None)
    sender = getattr(origin, "sender_user", None) if origin else None
    return sender or getattr(message, "forward_from", None)


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message, user, chat = update.effective_message, update.effective_user, update.effective_chat
    if not message or not user or not chat:
        return
    flow = context.user_data.get(FLOW_KEY)
    if not isinstance(flow, dict):
        return
    # A flow only continues in the exact chat where it started.
    if str(chat.id) != str(flow.get("chat_id", chat.id)):
        return
    step = flow.get("step")
    text = (message.text or "").strip()

    if step == "target":
        forwarded = _forwarded_user(message)
        recipient_id, recipient_name = None, None
        if forwarded:
            recipient_id, recipient_name = forwarded.id, _display(forwarded)
        elif re.fullmatch(r"\d{4,20}", text):
            recipient_id = int(text)
        else:
            recipient_id = _resolve_username(text)
        if not recipient_id:
            await message.reply_text("❗ User resolve nahi hua. Numeric Telegram user ID, forwarded message ya (group mein dekha hua) @username bhejo.")
            return
        name, reachable = await _reach(context.bot, recipient_id)
        if not reachable and not flow.get("origin_chat_id"):
            await message.reply_text("⚠️ Is user ne abhi bot ko /start nahi kiya, isliye DM nahi ja payega. Group mein reply karke /remindto use karo, ya unhe bot start karne bolo.")
            return
        flow.update({"recipient_id": recipient_id, "recipient_name": recipient_name or name or str(recipient_id),
                     "reachable": reachable, "step": "content"})
        await message.reply_text("✍️ Ab reminder ka title aur message bhejo.\n\nFormat: Title | Message")
        return

    if not text:
        return
    if step == "content":
        try:
            title, body = _parse_content(text)
        except ValueError as error:
            await message.reply_text(str(error))
            return
        flow.update({"title": title, "message": body, "step": "time"})
        await message.reply_text(
            "🗓️ Reminder kab bhejna hai? (IST)\n\nExamples:\n• 18:30  •  6:30pm\n• in 30m  •  2h30m\n• tomorrow 09:15\n"
            "• today 21:00\n• 2026-12-31 18:30  •  31-12-2026 18:30")
        return

    if step == "time":
        try:
            due = parse_due_datetime(text)
        except ValueError:
            await message.reply_text("❗ Time samajh nahi aaya ya past mein hai. Try: 18:30 • 6pm • in 30m • tomorrow 09:15 • 31-12-2026 18:30")
            return
        delivery, scope, scope_id = flow["delivery"], flow["scope"], str(flow["scope_id"])
        data = _load()
        if delivery == "person":
            if _pending_person_count(data, user.id) >= MAX_PENDING_PERSON_REMINDERS:
                context.user_data.pop(FLOW_KEY, None)
                await message.reply_text(f"⚠️ Aapke {MAX_PENDING_PERSON_REMINDERS} reminders already pending hain. Kuch deliver hone do ya delete karo.")
                return
            target_id = int(flow["recipient_id"])
        else:
            target_id = int(scope_id) if delivery == "group" else user.id
        reminder = create_reminder(
            scope=scope, scope_id=scope_id, delivery=delivery, target_id=target_id, creator=user,
            title=flow["title"], message=flow["message"], due=due,
            recipient_id=flow.get("recipient_id") or (user.id if delivery == "self" else None),
            recipient_name=flow.get("recipient_name") or (_display(user) if delivery == "self" else None),
            origin_chat_id=flow.get("origin_chat_id"))
        context.user_data.pop(FLOW_KEY, None)
        note = ""
        if delivery == "person" and not flow.get("reachable", True):
            note = "ℹ️ User ne bot start nahi kiya — reminder is group mein @mention ke saath aayega.\n"
        elif delivery == "self" and flow.get("origin_chat_id"):
            note = "ℹ️ Reminder aapko DM mein milega — pehle mujhe private mein /start kar lo.\n"
        await message.reply_text(_saved_text(reminder, due, note), reply_markup=_saved_keyboard(reminder, scope))


# ============================================================
# DELIVERY
# ============================================================

def build_delivery_text(item: dict[str, Any], due: datetime) -> str:
    title = str(item.get("title") or "Reminder")
    body = str(item.get("message") or "")
    delivery = item.get("delivery")
    if delivery == "person":
        return (
            "🔔 REMINDER FOR YOU\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f"💌 From: {_sender_label(item)}\n"
            f"📌 {title}\n\n"
            f"{body}\n\n"
            f"🕒 Set for {due.strftime('%d %b, %I:%M %p')} IST\n"
            "🌸 MoodBloom"
        )
    if delivery == "group":
        return (
            "⏰ GROUP REMINDER\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f"📌 {title}\n\n{body}\n\n"
            f"📣 Set by {item.get('creator_name') or 'an admin'}\n🌸 MoodBloom"
        )
    return f"⏰ REMINDER\n━━━━━━━━━━━━━━━━━━━━\n\n📌 {title}\n\n{body}\n\n🌸 MoodBloom"


def _delivery_keyboard(item: dict[str, Any]) -> InlineKeyboardMarkup | None:
    if item.get("delivery") == "group":
        return None
    rows = [[_btn("✅ Done", f"rem2|done|{item['id']}"), _btn(f"⏰ +{SNOOZE_MINUTES} min", f"rem2|snooze|{item['id']}")]]
    if item.get("delivery") == "person" and item.get("creator_id") and str(item.get("creator_id")) != str(item.get("recipient_id")):
        rows.append([_btn("🚫 Block this sender", f"rem2|block|{item['creator_id']}")])
    return _markup(rows)


def _next_due(due: datetime, repeat: str, now: datetime) -> datetime:
    step = timedelta(days=7 if repeat == "weekly" else 1)
    due += step
    while due <= now:
        due += step
    return due


async def _group_fallback(bot, item: dict[str, Any], text: str) -> bool:
    """DM impossible -> @mention the recipient in the group where the reminder was created."""
    origin = item.get("origin_chat_id")
    recipient = item.get("recipient_id")
    if not origin or not recipient:
        return False
    name = str(item.get("recipient_name") or "Friend")
    prefix = "🔔 "
    entity = MessageEntity(type="text_mention", offset=_u16(prefix), length=_u16(name), user=User(id=int(recipient), first_name=name, is_bot=False))
    try:
        await bot.send_message(chat_id=int(origin), text=f"{prefix}{name}, aapke liye reminder hai!\n\n{text}",
                               entities=[entity], disable_notification=False)
        return True
    except Exception:
        return False


async def dispatch_due_reminders(context: ContextTypes.DEFAULT_TYPE) -> None:
    now = _now()
    snapshot = _load()
    due_items: list[dict[str, Any]] = []
    invalid: list[str] = []
    for scope in ("personal", "groups"):
        for reminders in snapshot.get(scope, {}).values():
            if not isinstance(reminders, list):
                continue
            for item in reminders:
                if item.get("status") != "pending":
                    continue
                try:
                    due = datetime.fromisoformat(item["due_at"])
                    if due.tzinfo is None:
                        due = due.replace(tzinfo=config.TIMEZONE)
                except (KeyError, TypeError, ValueError):
                    invalid.append(item.get("id", ""))
                    continue
                if due <= now:
                    due_items.append(dict(item))
    for reminder_id in invalid:
        _update_item(reminder_id, status="failed", error="invalid_due_at")

    for item in due_items:
        due = datetime.fromisoformat(item["due_at"])
        if due.tzinfo is None:
            due = due.replace(tzinfo=config.TIMEZONE)
        delivery = item.get("delivery")
        target = item.get("target_id")
        text = build_delivery_text(item, due)
        creator = item.get("creator_id")

        if delivery == "person" and item.get("recipient_id") and is_blocked(item["recipient_id"], creator):
            _update_item(item["id"], status="failed", error="blocked_by_recipient")
            await _notify_creator(context, item, f"⚠️ Reminder deliver nahi ho paya: {item.get('title')}\n\nRecipient ab aapke reminders receive nahi karna chahta.")
            continue

        delivered, via_group, error = False, False, ""
        try:
            # disable_notification=False => normal sound/vibration (a reminder is never silent).
            await context.bot.send_message(chat_id=int(target), text=text, reply_markup=_delivery_keyboard(item),
                                           disable_notification=False)
            delivered = True
        except Exception as exc:
            error = str(exc)[:300]
            if delivery == "person" and await _group_fallback(context.bot, item, text):
                delivered, via_group = True, True

        if delivered:
            repeat = item.get("repeat", "once")
            if repeat in ("daily", "weekly") and delivery != "person":
                _update_item(item["id"], due_at=_next_due(due, repeat, now).isoformat(), last_sent_at=now.isoformat(),
                             sent_count=int(item.get("sent_count", 0)) + 1)
            else:
                _update_item(item["id"], status="sent", sent_at=now.isoformat(), via_group=via_group)
            if delivery == "person" and not item.get("snoozed") and str(creator) != str(item.get("recipient_id")):
                where = " (group mein @mention ke saath)" if via_group else ""
                await _notify_creator(context, item, f"✅ Reminder deliver ho gaya{where}\n👤 {item.get('recipient_name') or item.get('recipient_id')}\n📌 {item.get('title')}", silent=True)
        else:
            _update_item(item["id"], status="failed", error=error)
            await _notify_creator(
                context, item,
                f"⚠️ Reminder deliver nahi ho paya: {item.get('title')}\n\n"
                "Agar recipient personal chat hai, us user ko pehle bot ka /start karna hoga. "
                "Group reminder ke liye bot ko group mein rehna chahiye.")


async def _notify_creator(context, item: dict[str, Any], text: str, silent: bool = False) -> None:
    creator = item.get("creator_id")
    if not creator:
        return
    try:
        await context.bot.send_message(chat_id=int(creator), text=text, disable_notification=silent)
    except Exception:
        pass


async def _job_error_handler(context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        await dispatch_due_reminders(context)
    except Exception as exc:
        print("MoodBloom reminder worker error:", exc)


# ============================================================
# REGISTRATION
# ============================================================

def register_handlers(application: Application) -> None:
    application.add_handler(CommandHandler("reminders", reminders_command))
    application.add_handler(CommandHandler("remindme", remindme_command))
    application.add_handler(CommandHandler("remindto", remindto_command))
    application.add_handler(CommandHandler("unblockreminders", unblock_command))
    application.add_handler(CommandHandler("cancel", cancel_reminder_flow))
    application.add_handler(CallbackQueryHandler(handle_callback, pattern=r"^rem2\|"))
    application.add_handler(CallbackQueryHandler(handle_callback, pattern=r"^menu_reminder$"))
    # group=-3 so this never competes with another text handler in the same group
    # (PTB runs only the first matching handler per group).
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text), group=-3)
    if application.job_queue is not None:
        for job in application.job_queue.get_jobs_by_name("moodbloom_custom_reminder_worker"):
            job.schedule_removal()
        application.job_queue.run_repeating(
            _job_error_handler,
            interval=CHECK_INTERVAL_SECONDS,
            first=5,
            name="moodbloom_custom_reminder_worker",
        )
    else:
        print("WARNING: JobQueue unavailable; install python-telegram-bot[job-queue]. Custom reminders won't auto-send.")
