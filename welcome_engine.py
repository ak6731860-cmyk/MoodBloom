"""MoodBloom welcome / goodbye engine.

* Greets every new member with a message AND their premium Character Card.
* Says goodbye (with a farewell card) when someone leaves or is removed.
* Works from service messages *and* chat_member updates, with de-duplication,
  so a member is never greeted twice.
* Admin studio: /welcome panel, /setwelcome, /setgoodbye, /resetwelcome.

Placeholders usable in custom texts: {name} {mention} {group} {count} {username}
"""
from __future__ import annotations

import asyncio
import re
import time
from io import BytesIO
from typing import Any

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, MessageEntity, Update
from telegram.error import BadRequest, TelegramError
from telegram.ext import (
    CallbackQueryHandler,
    ChatMemberHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import character_system
import config
import group_data

CAPTION_LIMIT = 1024
MAX_CARDS_PER_EVENT = 4
DEDUPE_SECONDS = 45

DEFAULT_WELCOME = (
    "🌸 Welcome to {group}, {mention}! 🌸\n\n"
    "💫 Aap hamare member #{count} ho — yahan sab ek family ki tarah hain.\n"
    "🪪 Neeche aapka MoodBloom Character Card hai. Jitna kind aur active rahoge, utna rank badhega!\n\n"
    "💡 Shuru karo: /mood  •  /character  •  /grouphelp"
)
DEFAULT_GOODBYE = (
    "🍂 {name} ne {group} chhod diya.\n\n"
    "🌷 Saath bitaye pal ke liye shukriya. Jab man kare wapas aa jaana — darwaza hamesha khula hai.\n"
    "🪪 Ye raha aapka MoodBloom Character Card, safar ki yaadgaar."
)
DEFAULT_REMOVED = (
    "🍂 {name} ab {group} ka hissa nahi hain.\n\n"
    "🌷 Unke saath bitaye pal ke liye shukriya. Ye raha unka MoodBloom Character Card."
)

_SEEN: dict[tuple, float] = {}
_RENDER_GATE = asyncio.Semaphore(2)


# ============================================================
# SETTINGS (persisted through group_data)
# ============================================================

def get_flags(groups: dict, chat_id: int) -> dict[str, Any]:
    settings = group_data.get_group_settings(groups, chat_id)
    return {
        "welcome": bool(settings.get("welcome_enabled", True)),
        "goodbye": bool(settings.get("goodbye_enabled", True)),
        "card": bool(settings.get("card_enabled", True)),
        "welcome_text": settings.get("welcome_message"),
        "goodbye_text": settings.get("goodbye_message"),
    }


def set_flag(chat_id: int, name: str, value: bool, group_name: str = "This Group") -> dict[str, Any]:
    key = {"welcome": "welcome_enabled", "goodbye": "goodbye_enabled", "card": "card_enabled"}[name]
    groups = group_data.load_groups()
    group_data.update_group_setting(groups, chat_id, key, bool(value), group_name)
    group_data.save_groups(groups)
    return get_flags(groups, chat_id)


def get_flag_now(chat_id: int, name: str) -> bool:
    return bool(get_flags(group_data.load_groups(), chat_id)[name])


# ============================================================
# TEMPLATES
# ============================================================

def _u16(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


_TOKEN = re.compile(r"\{(name|mention|group|count|username)\}")


def render_template(template: str, user, group_name: str, count: int | None) -> tuple[str, list[MessageEntity]]:
    """Fill placeholders. {mention} becomes a clickable text_mention (offsets in UTF-16 units)."""
    display = (getattr(user, "full_name", None) or getattr(user, "first_name", None) or getattr(user, "username", None) or "Friend")
    username = f"@{user.username}" if getattr(user, "username", None) else display
    values = {"name": display, "mention": display, "group": group_name or "our group",
              "count": str(count) if count else "—", "username": username}
    out: list[str] = []
    entities: list[MessageEntity] = []
    cursor = 0
    length = 0
    for match in _TOKEN.finditer(template):
        chunk = template[cursor:match.start()]
        out.append(chunk)
        length += _u16(chunk)
        token = match.group(1)
        value = values[token]
        if token == "mention" and getattr(user, "id", None):
            entities.append(MessageEntity(type="text_mention", offset=length, length=_u16(value), user=user))
        out.append(value)
        length += _u16(value)
        cursor = match.end()
    out.append(template[cursor:])
    text = "".join(out)

    if _u16(text) > CAPTION_LIMIT:  # Telegram caption limit; drop entities past the cut
        text = text[: CAPTION_LIMIT - 1].rstrip() + "…"
        limit = _u16(text)
        entities = [e for e in entities if e.offset + e.length <= limit]
    return text, entities


def build_welcome(user, group_name: str, count: int | None, custom: str | None = None):
    return render_template(custom or DEFAULT_WELCOME, user, group_name, count)


def build_goodbye(user, group_name: str, custom: str | None = None, removed: bool = False):
    default = DEFAULT_REMOVED if removed else DEFAULT_GOODBYE
    return render_template(custom or default, user, group_name, None)


# ============================================================
# CARD + SENDING
# ============================================================

async def _fetch_avatar(bot, user_id: int) -> bytes | None:
    try:
        photos = await bot.get_user_profile_photos(user_id, limit=1)
        if not photos or not photos.total_count:
            return None
        sizes = photos.photos[0]
        chosen = sizes[1] if len(sizes) > 1 else sizes[0]
        file = await bot.get_file(chosen.file_id)
        return bytes(await file.download_as_bytearray())
    except Exception:
        return None


async def render_member_card(bot, user, mode: str, group_name: str, member_no: int | None = None) -> bytes | None:
    """Render a welcome/goodbye card off the event loop. Returns PNG bytes or None."""
    try:
        avatar = await _fetch_avatar(bot, user.id)
        display = getattr(user, "full_name", None) or getattr(user, "first_name", None) or "Member"
        async with _RENDER_GATE:
            buffer: BytesIO = await asyncio.to_thread(
                character_system.render_card, user.id, display, avatar, mode, group_name, member_no
            )
        return buffer.getvalue()
    except Exception as exc:
        print("Welcome card render error:", exc)
        return None


async def send_greeting(bot, chat_id: int, text: str, entities: list[MessageEntity], card: bytes | None) -> None:
    """Photo+caption when a card exists; plain text otherwise (also the fallback on any photo error)."""
    if card:
        try:
            await bot.send_photo(chat_id=chat_id, photo=BytesIO(card), caption=text, caption_entities=entities or None)
            return
        except TelegramError as exc:
            print("Welcome photo send error:", exc)
    try:
        await bot.send_message(chat_id=chat_id, text=text, entities=entities or None)
    except TelegramError:
        try:
            await bot.send_message(chat_id=chat_id, text=text)
        except TelegramError as exc:
            print("Welcome text send error:", exc)


def _is_duplicate(chat_id: int, user_id: int, kind: str) -> bool:
    now = time.time()
    for key in [k for k, t in _SEEN.items() if now - t > DEDUPE_SECONDS * 4]:
        _SEEN.pop(key, None)
    key = (chat_id, user_id, kind)
    if key in _SEEN and now - _SEEN[key] < DEDUPE_SECONDS:
        return True
    _SEEN[key] = now
    return False


async def _member_count(bot, chat_id: int) -> int | None:
    try:
        return int(await bot.get_chat_member_count(chat_id))
    except Exception:
        return None


async def process_joins(bot, chat, users: list) -> None:
    chat_id = chat.id
    groups = group_data.load_groups()
    group_name = chat.title or "our group"
    group = group_data.get_group(groups, chat_id, group_name)
    flags = get_flags(groups, chat_id)

    fresh = []
    for user in users:
        if getattr(user, "is_bot", False) or _is_duplicate(chat_id, user.id, "join"):
            continue
        group_data.add_member(groups, chat_id, user.id, user.username, user.first_name, group.get("name", group_name))
        fresh.append(user)
    group_data.save_groups(groups)

    if not fresh or not flags["welcome"]:
        return
    count = await _member_count(bot, chat_id)

    for index, user in enumerate(fresh):
        member_no = (count - (len(fresh) - 1 - index)) if count else None
        text, entities = build_welcome(user, group_name, member_no, flags["welcome_text"])
        card = None
        if flags["card"] and index < MAX_CARDS_PER_EVENT:
            card = await render_member_card(bot, user, "welcome", group_name, member_no)
        await send_greeting(bot, chat_id, text, entities, card)


async def process_leave(bot, chat, user, removed: bool = False) -> None:
    chat_id = chat.id
    if getattr(user, "is_bot", False) or _is_duplicate(chat_id, user.id, "leave"):
        return
    groups = group_data.load_groups()
    group_name = chat.title or "our group"
    flags = get_flags(groups, chat_id)
    try:
        if hasattr(group_data, "remove_member"):
            group_data.remove_member(groups, chat_id, user.id)
            group_data.save_groups(groups)
    except Exception as exc:
        print("Goodbye member cleanup error:", exc)
    if not flags["goodbye"]:
        return
    text, entities = build_goodbye(user, group_name, flags["goodbye_text"], removed=removed)
    card = await render_member_card(bot, user, "goodbye", group_name) if flags["card"] else None
    await send_greeting(bot, chat_id, text, entities, card)


# ============================================================
# TELEGRAM EVENT HANDLERS
# ============================================================

async def handle_join_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    chat = update.effective_chat
    if not message or not chat or chat.type == "private" or not message.new_chat_members:
        return
    await process_joins(context.bot, chat, list(message.new_chat_members))


async def handle_leave_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    chat = update.effective_chat
    if not message or not chat or chat.type == "private" or not message.left_chat_member:
        return
    member = message.left_chat_member
    actor = message.from_user
    removed = bool(actor and actor.id != member.id)
    await process_leave(context.bot, chat, member, removed=removed)


_IN = ("member", "administrator", "creator")


def _is_in(member) -> bool:
    status = getattr(member, "status", "")
    return status in _IN or (status == "restricted" and bool(getattr(member, "is_member", False)))


async def handle_chat_member_update(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Needs the bot to be an admin; harmless otherwise. De-duplicated with the service-message path."""
    event = update.chat_member
    chat = update.effective_chat
    if not event or not chat or chat.type == "private":
        return
    was_in, now_in = _is_in(event.old_chat_member), _is_in(event.new_chat_member)
    user = event.new_chat_member.user
    if not was_in and now_in:
        await process_joins(context.bot, chat, [user])
    elif was_in and not now_in:
        actor = event.from_user
        await process_leave(context.bot, chat, user, removed=bool(actor and actor.id != user.id))


# ============================================================
# ADMIN STUDIO
# ============================================================

async def _is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user, chat = update.effective_user, update.effective_chat
    if not user or not chat:
        return False
    if config.is_owner(user.id):
        return True
    try:
        member = await context.bot.get_chat_member(chat.id, user.id)
        return member.status in ("administrator", "creator")
    except TelegramError:
        return False


def _onoff(value: bool) -> str:
    return "ON ✅" if value else "OFF ❌"


def panel_text(flags: dict[str, Any]) -> str:
    def _state(custom):
        return f"custom ✏️ — “{custom[:48]}{'…' if len(custom) > 48 else ''}”" if custom else "default ✨"
    return (
        "👋 WELCOME & GOODBYE STUDIO\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👋 Welcome message: {_onoff(flags['welcome'])}\n"
        f"🍂 Goodbye message: {_onoff(flags['goodbye'])}\n"
        f"🪪 Character card: {_onoff(flags['card'])}\n\n"
        f"📝 Welcome text: {_state(flags['welcome_text'])}\n"
        f"📝 Goodbye text: {_state(flags['goodbye_text'])}\n\n"
        "Placeholders: {name} {mention} {group} {count}\n"
        "Set: /setwelcome <text>  •  /setgoodbye <text>\n"
        "Reset: /resetwelcome"
    )


def panel_keyboard(flags: dict[str, Any]) -> InlineKeyboardMarkup:
    def b(text, data):
        return InlineKeyboardButton(text, callback_data=data)
    return InlineKeyboardMarkup([
        [b(f"👋 Welcome: {'ON' if flags['welcome'] else 'OFF'}", "wlc|toggle|welcome"),
         b(f"🍂 Goodbye: {'ON' if flags['goodbye'] else 'OFF'}", "wlc|toggle|goodbye")],
        [b(f"🪪 Card: {'ON' if flags['card'] else 'OFF'}", "wlc|toggle|card")],
        [b("👁️ Preview Welcome", "wlc|preview|welcome"), b("👁️ Preview Goodbye", "wlc|preview|goodbye")],
        [b("♻️ Reset Texts", "wlc|reset")],
        [b("🛡️ Admin", "group_admin"), b("👥 Group", "menu_group")],
    ])


async def show_panel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    if not chat or chat.type == "private":
        target = update.effective_message
        if target:
            await target.reply_text("👋 Welcome Studio sirf group mein kaam karta hai. Mujhe group mein add karke /welcome use karo.")
        return
    if not await _is_admin(update, context):
        if update.callback_query:
            await update.callback_query.answer("🛡️ Sirf group admins ke liye.", show_alert=True)
        elif update.effective_message:
            await update.effective_message.reply_text("🛡️ Ye feature sirf group admins ke liye hai.")
        return
    flags = get_flags(group_data.load_groups(), chat.id)
    text, markup = panel_text(flags), panel_keyboard(flags)
    query = update.callback_query
    if query:
        try:
            await query.edit_message_text(text, reply_markup=markup)
        except BadRequest as exc:
            if "not modified" not in str(exc).lower():
                raise
    else:
        await update.effective_message.reply_text(text, reply_markup=markup)


async def send_preview(update: Update, context: ContextTypes.DEFAULT_TYPE, kind: str) -> None:
    chat, user = update.effective_chat, update.effective_user
    groups = group_data.load_groups()
    flags = get_flags(groups, chat.id)
    group_name = chat.title or "our group"
    if kind == "welcome":
        count = await _member_count(context.bot, chat.id)
        text, entities = build_welcome(user, group_name, count, flags["welcome_text"])
        card = await render_member_card(context.bot, user, "welcome", group_name, count) if flags["card"] else None
    else:
        text, entities = build_goodbye(user, group_name, flags["goodbye_text"])
        card = await render_member_card(context.bot, user, "goodbye", group_name) if flags["card"] else None
    await send_greeting(context.bot, chat.id, text, entities, card)


async def welcome_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await show_panel(update, context)


async def wlc_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    chat = update.effective_chat
    parts = (query.data or "").split("|")
    if not chat or chat.type == "private" or not await _is_admin(update, context):
        await query.answer("🛡️ Sirf group admins ke liye.", show_alert=True)
        return
    action = parts[1] if len(parts) > 1 else ""
    if action == "toggle" and len(parts) > 2 and parts[2] in ("welcome", "goodbye", "card"):
        current = get_flag_now(chat.id, parts[2])
        set_flag(chat.id, parts[2], not current, chat.title or "This Group")
        await query.answer(f"{parts[2].title()} {'ON' if not current else 'OFF'}")
    elif action == "preview" and len(parts) > 2 and parts[2] in ("welcome", "goodbye"):
        await query.answer("Preview bana raha hu…")
        await send_preview(update, context, parts[2])
        return
    elif action == "reset":
        groups = group_data.load_groups()
        group_data.reset_custom_messages(groups, chat.id, chat.title or "This Group")
        group_data.save_groups(groups)
        await query.answer("Texts default par reset ho gaye.")
    else:
        await query.answer()
    await show_panel(update, context)


def _command_body(message) -> str:
    raw = (message.text or "")
    parts = raw.split(None, 1)
    return parts[1].strip() if len(parts) > 1 else ""


async def _set_text(update: Update, context: ContextTypes.DEFAULT_TYPE, kind: str) -> None:
    message, chat = update.effective_message, update.effective_chat
    if not message or not chat or chat.type == "private":
        if message:
            await message.reply_text("Ye command sirf group mein chalta hai.")
        return
    if not await _is_admin(update, context):
        await message.reply_text("🛡️ Ye feature sirf group admins ke liye hai.")
        return
    body = _command_body(message)
    if not body:
        await message.reply_text(
            f"Usage: /set{kind} <text>\n\nPlaceholders: {{name}} {{mention}} {{group}} {{count}}\n\n"
            f"Example:\n/set{kind} Hey {{mention}}, welcome to {{group}}! 🎉")
        return
    if len(body) > 700:
        await message.reply_text("⚠️ Text bahut lamba hai (max 700 characters).")
        return
    groups = group_data.load_groups()
    if kind == "welcome":
        group_data.set_custom_welcome_message(groups, chat.id, body, chat.title or "This Group")
    else:
        group_data.set_custom_goodbye_message(groups, chat.id, body, chat.title or "This Group")
    group_data.save_groups(groups)
    await message.reply_text(f"✅ Custom {kind} text save ho gaya. Preview: /welcome → 👁️ Preview")


async def setwelcome_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _set_text(update, context, "welcome")


async def setgoodbye_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _set_text(update, context, "goodbye")


async def resetwelcome_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message, chat = update.effective_message, update.effective_chat
    if not message or not chat or chat.type == "private":
        return
    if not await _is_admin(update, context):
        await message.reply_text("🛡️ Ye feature sirf group admins ke liye hai.")
        return
    groups = group_data.load_groups()
    group_data.reset_custom_messages(groups, chat.id, chat.title or "This Group")
    group_data.save_groups(groups)
    await message.reply_text("♻️ Welcome aur goodbye text default par reset ho gaye.")


# ============================================================
# REGISTRATION
# ============================================================

def register_welcome_handlers(application) -> None:
    application.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, handle_join_message), group=0)
    application.add_handler(MessageHandler(filters.StatusUpdate.LEFT_CHAT_MEMBER, handle_leave_message), group=0)
    application.add_handler(ChatMemberHandler(handle_chat_member_update, ChatMemberHandler.CHAT_MEMBER))
    application.add_handler(CommandHandler("welcome", welcome_command))
    application.add_handler(CommandHandler("setwelcome", setwelcome_command))
    application.add_handler(CommandHandler("setgoodbye", setgoodbye_command))
    application.add_handler(CommandHandler("resetwelcome", resetwelcome_command))
    application.add_handler(CallbackQueryHandler(wlc_callback, pattern=r"^wlc\|"))
