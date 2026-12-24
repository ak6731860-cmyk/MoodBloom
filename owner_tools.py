"""MoodBloom owner toolkit.

Commands
  /id            – anyone: show user/chat/replied-user IDs
  /ownerstats    – owner: users, groups, activity, photo/video/message counters
  /cast          – owner: broadcast text / photo / video / GIF / any message
  /block /unblock /blocked – owner: ban users from the bot
  /maintenance   – owner: pause the bot for everybody else
  /getdb         – owner: receive a ZIP backup of all data files
  /ownerhelp     – owner: command list

Set OWNER_ID in .env (send /id to the bot to see your numeric ID).
"""
from __future__ import annotations

import asyncio
import io
import json
import re
import time as _time
import traceback
import uuid
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

from telegram import (
    BotCommand, BotCommandScopeChat, InlineKeyboardButton,
    InlineKeyboardMarkup, Update,
)
from telegram.error import BadRequest, Forbidden, RetryAfter, TelegramError
from telegram.ext import (
    Application, ApplicationHandlerStop, CallbackQueryHandler, CommandHandler,
    ContextTypes, MessageHandler, TypeHandler, filters,
)

import config
import database
from text_entities import EntityText

DATA_DIR = Path(config.DATA_FILE).parent
STATS_FILE = DATA_DIR / "owner_stats.json"
STATE_FILE = DATA_DIR / "owner_state.json"
STARTED_AT = datetime.now()
MEDIA_KINDS = ("text", "photo", "video", "gif", "sticker", "voice", "audio",
               "document", "video_note", "other")

# ------------------------------------------------------------------ storage


def _read(path: Path, default):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, type(default)) else default
    except (OSError, json.JSONDecodeError):
        return default


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


_stats = _read(STATS_FILE, {})
_stats.setdefault("since", datetime.now().isoformat(timespec="seconds"))
_stats.setdefault("total", {})
_stats.setdefault("daily", {})
_stats.setdefault("chats", {})
_stats_dirty = False

_state = _read(STATE_FILE, {})
_state.setdefault("blocked", [])
_state.setdefault("maintenance", False)


def _save_state() -> None:
    _write(STATE_FILE, _state)


def flush_stats() -> None:
    global _stats_dirty
    if _stats_dirty:
        cutoff = (datetime.now() - timedelta(days=60)).date().isoformat()
        for day in [d for d in _stats["daily"] if d < cutoff]:
            _stats["daily"].pop(day, None)
        _write(STATS_FILE, _stats)
        _stats_dirty = False


async def _flush_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    flush_stats()


async def post_shutdown(application: Application) -> None:
    flush_stats()


def is_owner(user_id) -> bool:
    return bool(user_id) and int(user_id) in config.OWNER_IDS


def _classify(message) -> str:
    if message.photo:
        return "photo"
    if message.animation:
        return "gif"
    if message.video:
        return "video"
    if message.sticker:
        return "sticker"
    if message.voice:
        return "voice"
    if message.audio:
        return "audio"
    if message.video_note:
        return "video_note"
    if message.document:
        return "document"
    if message.text:
        return "text"
    return "other"


# ------------------------------------------------------------------ handlers

async def gate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Runs first: drops blocked users, and everybody but owners in maintenance."""
    user = update.effective_user
    if not user or is_owner(user.id):
        return
    if user.id in _state["blocked"]:
        raise ApplicationHandlerStop
    if _state["maintenance"]:
        query = update.callback_query
        message = update.effective_message
        try:
            if query:
                await query.answer("🛠 Bot abhi maintenance me hai. Thodi der baad try karo.", show_alert=True)
            elif message and message.text and message.text.startswith("/"):
                await message.reply_text("🛠 MoodBloom abhi maintenance me hai. Thodi der baad wapas aao 🌸")
        except TelegramError:
            pass
        raise ApplicationHandlerStop


async def record_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    global _stats_dirty
    message = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if not message or not chat or (user and user.is_bot):
        return
    kind = _classify(message)
    is_cmd = bool(message.text and message.text.startswith("/"))
    day = datetime.now().date().isoformat()
    buckets = [_stats["total"], _stats["daily"].setdefault(day, {})]
    chat_entry = _stats["chats"].setdefault(str(chat.id), {})
    chat_entry["title"] = chat.title or chat.full_name or chat_entry.get("title", "")
    chat_entry["type"] = chat.type
    buckets.append(chat_entry)
    for bucket in buckets:
        bucket["messages"] = bucket.get("messages", 0) + 1
        bucket[kind] = bucket.get(kind, 0) + 1
        if is_cmd:
            bucket["commands"] = bucket.get("commands", 0) + 1
    _stats_dirty = True


def _recipients() -> tuple[list[int], list[int]]:
    users, groups = [], []
    for item in database.get_all_registered_users(active_only=True):
        try:
            users.append(int(item.get("user_id")))
        except (TypeError, ValueError):
            pass
    for item in database.get_all_registered_groups(active_only=True):
        try:
            groups.append(int(item.get("chat_id")))
        except (TypeError, ValueError):
            pass
    return users, groups


async def _owner_only(update: Update) -> bool:
    user = update.effective_user
    message = update.effective_message
    if user and is_owner(user.id):
        return True
    if message and not config.OWNER_IDS:
        await message.reply_text(
            "⚠️ OWNER_ID set nahi hai. .env me `OWNER_ID=<aapka numeric ID>` likho "
            "(ID dekhne ke liye /id) aur bot restart karo.")
    elif message:
        await message.reply_text("⛔ Ye command sirf bot owner ke liye hai.")
    return False


# ------------------------------------------------------------------ /id

async def id_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message, user, chat = update.effective_message, update.effective_user, update.effective_chat
    if not message or not user or not chat:
        return
    et = EntityText().add("🪪 ID INFO\n\n👤 Aap: ").mention(user)
    et.add("\n🆔 User ID: ").code(user.id)
    if user.username:
        et.add("\n🔗 Username: ").add(f"@{user.username}")
    et.add("\n\n💬 Chat: ").add(chat.title or "Private chat")
    et.add("\n🆔 Chat ID: ").code(chat.id)
    et.add(f"\n📂 Type: {chat.type}")
    reply = message.reply_to_message
    if reply and reply.from_user:
        et.add("\n\n↩️ Reply wala user: ").mention(reply.from_user)
        et.add("\n🆔 User ID: ").code(reply.from_user.id)
        if reply.from_user.username:
            et.add("\n🔗 Username: ").add(f"@{reply.from_user.username}")
    if reply and reply.forward_origin and getattr(reply.forward_origin, "sender_user", None):
        fu = reply.forward_origin.sender_user
        et.add("\n\n📨 Forward kiya hua user ID: ").code(fu.id)
    if is_owner(user.id):
        et.add("\n\n👑 Aap bot owner hain ✅")
    elif not config.OWNER_IDS:
        et.add("\n\nTip: owner banne ke liye .env me OWNER_ID=").code(user.id).add(" likho.")
    await message.reply_text(et.text, entities=et.entities)


# ------------------------------------------------------------------ /ownerstats

def _fmt(n) -> str:
    return f"{int(n or 0):,}"


def _parse_dt(value):
    try:
        return datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return None


def build_stats_text() -> str:
    now = datetime.now()
    today = now.date().isoformat()
    users_all = database.get_all_registered_users(active_only=False)
    groups_all = database.get_all_registered_groups(active_only=False)
    users_on = [u for u in users_all if u.get("active", True)]
    groups_on = [g for g in groups_all if g.get("active", True)]

    def seen_within(items, hours):
        limit = now - timedelta(hours=hours)
        return sum(1 for i in items if (_parse_dt(i.get("last_seen")) or datetime.min) >= limit)

    def joined_today(items):
        return sum(1 for i in items if str(i.get("registered_at", "")).startswith(today))

    total = _stats["total"]
    day = _stats["daily"].get(today, {})
    lines = [
        "📊 MOODBLOOM OWNER STATS",
        "",
        f"👤 Users: {_fmt(len(users_all))}  (active {_fmt(len(users_on))}, inactive {_fmt(len(users_all) - len(users_on))})",
        f"   🆕 Aaj naye: {_fmt(joined_today(users_all))}  |  🟢 24h: {_fmt(seen_within(users_on, 24))}  |  7d: {_fmt(seen_within(users_on, 168))}",
        f"👥 Groups: {_fmt(len(groups_all))}  (active {_fmt(len(groups_on))})",
        f"   🆕 Aaj naye: {_fmt(joined_today(groups_all))}  |  🟢 24h: {_fmt(seen_within(groups_on, 24))}  |  7d: {_fmt(seen_within(groups_on, 168))}",
        "",
        "💬 Messages / media (aaj → total)",
    ]
    rows = [("💬 Total messages", "messages"), ("📝 Text", "text"), ("🖼️ Photos", "photo"),
            ("🎥 Videos", "video"), ("🎞️ GIFs", "gif"), ("🎭 Stickers", "sticker"),
            ("🎤 Voice", "voice"), ("🎵 Audio", "audio"), ("📎 Documents", "document"),
            ("⭕ Video notes", "video_note"), ("⌨️ Commands", "commands")]
    for label, key in rows:
        lines.append(f"{label}: {_fmt(day.get(key))} → {_fmt(total.get(key))}")
    top = sorted(
        ((cid, c) for cid, c in _stats["chats"].items() if c.get("type") in ("group", "supergroup")),
        key=lambda x: x[1].get("messages", 0), reverse=True)[:5]
    if top:
        lines += ["", "🏆 Top groups (messages)"]
        for i, (cid, c) in enumerate(top, 1):
            lines.append(f"{i}. {(c.get('title') or cid)[:30]} — {_fmt(c.get('messages'))}")
    delta = now - STARTED_AT
    lines += [
        "",
        f"🚫 Blocked: {len(_state['blocked'])}  |  🛠 Maintenance: {'ON' if _state['maintenance'] else 'OFF'}",
        f"⏱ Uptime: {delta.days}d {delta.seconds // 3600}h {delta.seconds % 3600 // 60}m",
        f"📈 Media counting shuru: {str(_stats['since'])[:16].replace('T', ' ')}",
    ]
    return "\n".join(lines)


async def ownerstats_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _owner_only(update):
        return
    flush_stats()
    await update.effective_message.reply_text(build_stats_text())


# ------------------------------------------------------------------ /cast

_CAST_RE = re.compile(r"^/cast(?:@\w+)?\s*(users?|groups?|all)?\s*(.*)$", re.I | re.S)
CAST_HELP = (
    "📣 /cast kaise use karein\n\n"
    "1️⃣ Kisi bhi message (text / photo / video / GIF / sticker / file) par reply karke:\n"
    "   /cast  → users + groups dono\n"
    "   /cast users  → sirf users\n"
    "   /cast groups  → sirf groups\n\n"
    "2️⃣ Seedha text: /cast all Aap sabko Happy New Year! 🎉\n\n"
    "Bhejne se pehle preview aata hai, phir ✅ Send dabana hota hai."
)


async def cast_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _owner_only(update):
        return
    message = update.effective_message
    match = _CAST_RE.match(message.text or "")
    target = (match.group(1) or "all").lower().rstrip("s") if match else "all"
    text = (match.group(2) or "").strip() if match else ""
    reply = message.reply_to_message
    if not reply and not text:
        await message.reply_text(CAST_HELP)
        return
    users, groups = _recipients()
    ids = (users if target == "user" else groups if target == "group" else users + groups)
    if not ids:
        await message.reply_text("Koi registered recipient nahi mila.")
        return
    job = {"target": target, "ids": ids, "users": len(users) if target != "group" else 0,
           "groups": len(groups) if target != "user" else 0}
    if reply:
        job["from_chat"], job["message_id"] = reply.chat_id, reply.message_id
        await context.bot.copy_message(message.chat_id, reply.chat_id, reply.message_id)
    else:
        job["text"] = text
        await message.reply_text(text)
    token = uuid.uuid4().hex[:8]
    context.bot_data.setdefault("cast_pending", {})[token] = job
    label = {"user": "sirf users", "group": "sirf groups", "all": "users + groups"}[target]
    await message.reply_text(
        f"👆 Ye preview hai.\n\n📣 Target: {label}\n👤 Users: {job['users']}  |  👥 Groups: {job['groups']}\n"
        f"📬 Total chats: {len(ids)}\n\nBhej dun?",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton(f"✅ Send to {len(ids)}", callback_data=f"cast|go|{token}"),
            InlineKeyboardButton("❌ Cancel", callback_data=f"cast|no|{token}"),
        ]]))


async def cast_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query or not is_owner(query.from_user.id):
        if query:
            await query.answer("Sirf owner.", show_alert=True)
        return
    _, action, token = (query.data or "cast||").split("|", 2)
    pending = context.bot_data.setdefault("cast_pending", {})
    job = pending.pop(token, None)
    if not job:
        await query.answer("Ye cast expire ho chuka hai.", show_alert=True)
        return
    if action == "no":
        await query.answer("Cancel")
        await query.edit_message_text("❌ Cast cancel kar diya.")
        return
    if context.bot_data.get("cast_running"):
        await query.answer("Ek cast pehle se chal raha hai.", show_alert=True)
        pending[token] = job
        return
    await query.answer("Sending…")
    await query.edit_message_text(f"📤 Cast shuru… 0/{len(job['ids'])}")
    context.bot_data["cast_running"] = True
    context.application.create_task(_run_cast(context, query.message, job))


async def _send_one(bot, chat_id: int, job: dict) -> None:
    if "text" in job:
        await bot.send_message(chat_id, job["text"])
    else:
        await bot.copy_message(chat_id, job["from_chat"], job["message_id"])


async def _run_cast(context: ContextTypes.DEFAULT_TYPE, status_message, job: dict) -> None:
    sent = failed = removed = 0
    errors: list[str] = []
    total = len(job["ids"])
    try:
        for index, chat_id in enumerate(job["ids"], 1):
            try:
                try:
                    await _send_one(context.bot, chat_id, job)
                except RetryAfter as exc:
                    await asyncio.sleep(float(exc.retry_after) + 1)
                    await _send_one(context.bot, chat_id, job)
                sent += 1
            except (Forbidden, BadRequest) as exc:
                failed += 1
                text = str(exc).lower()
                if isinstance(exc, Forbidden) or "chat not found" in text:
                    removed += 1
                    try:
                        (database.deactivate_group if chat_id < 0 else database.deactivate_user)(chat_id)
                    except Exception:
                        pass
                if len(errors) < 5:
                    errors.append(f"{chat_id}: {str(exc)[:60]}")
            except Exception as exc:  # network etc.
                failed += 1
                if len(errors) < 5:
                    errors.append(f"{chat_id}: {str(exc)[:60]}")
            if index % 40 == 0:
                try:
                    await status_message.edit_text(f"📤 Cast chal raha hai… {index}/{total}")
                except TelegramError:
                    pass
            await asyncio.sleep(0.05)  # stay well below Telegram's ~30 msg/sec limit
        report = (f"✅ CAST COMPLETE\n\n📬 Total: {total}\n✔️ Sent: {sent}\n❌ Failed: {failed}\n"
                  f"🧹 Inactive (blocked/removed) mark kiye: {removed}")
        if errors:
            report += "\n\nSample errors:\n" + "\n".join(errors)
        try:
            await status_message.edit_text(report)
        except TelegramError:
            await context.bot.send_message(status_message.chat_id, report)
    finally:
        context.bot_data["cast_running"] = False


# ------------------------------------------------------------------ block / maintenance / backup

def _target_user_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    reply = update.effective_message.reply_to_message
    if context.args and context.args[0].lstrip("-").isdigit():
        return int(context.args[0])
    if reply and reply.from_user:
        return reply.from_user.id
    return None


async def block_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _owner_only(update):
        return
    cmd = (update.effective_message.text or "").split()[0].lstrip("/").split("@")[0].lower()
    uid = _target_user_id(update, context)
    if not uid:
        await update.effective_message.reply_text(f"Use: /{cmd} <user_id>  ya kisi ke message par reply karke /{cmd}")
        return
    if is_owner(uid):
        await update.effective_message.reply_text("Owner ko block nahi kar sakte 😄")
        return
    if cmd == "block":
        if uid not in _state["blocked"]:
            _state["blocked"].append(uid)
        text = f"🚫 {uid} block ho gaya. Ab bot uski koi cheez process nahi karega."
    else:
        _state["blocked"] = [x for x in _state["blocked"] if x != uid]
        text = f"✅ {uid} unblock ho gaya."
    _save_state()
    await update.effective_message.reply_text(text)


async def blocked_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _owner_only(update):
        return
    ids = _state["blocked"]
    await update.effective_message.reply_text(
        "🚫 Blocked users:\n" + "\n".join(map(str, ids)) if ids else "Koi blocked user nahi hai.")


async def maintenance_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _owner_only(update):
        return
    arg = (context.args[0].lower() if context.args else "")
    if arg in ("on", "off"):
        _state["maintenance"] = arg == "on"
        _save_state()
    await update.effective_message.reply_text(
        f"🛠 Maintenance: {'ON' if _state['maintenance'] else 'OFF'}\n\nUse: /maintenance on  |  /maintenance off")


async def getdb_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _owner_only(update):
        return
    if update.effective_chat.type != "private":
        await update.effective_message.reply_text("🔒 Backup sirf private chat me milega. Mujhe DM me /getdb bhejo.")
        return
    flush_stats()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(DATA_DIR.glob("*.json")):
            archive.write(path, path.name)
    buffer.seek(0)
    name = f"moodbloom_backup_{datetime.now():%Y%m%d_%H%M}.zip"
    await update.effective_message.reply_document(
        document=buffer, filename=name, caption="🗄️ MoodBloom data backup (sirf aapke liye, kisi ko forward mat karna).")


OWNER_HELP = (
    "👑 OWNER COMMANDS\n\n"
    "/ownerstats – users, groups, photo/video/message counts\n"
    "/cast – broadcast (reply karke ya text ke saath)\n"
    "/block, /unblock, /blocked – user ban management\n"
    "/maintenance on|off – bot ko pause karo\n"
    "/getdb – data ka ZIP backup (private chat)\n"
    "/addmedia <hug|kiss|gift|chocolate|surprise|heart> – sticker/GIF par reply karke social pool me add\n"
    "/id – IDs dekho"
)


async def ownerhelp_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if await _owner_only(update):
        await update.effective_message.reply_text(OWNER_HELP)


# ------------------------------------------------------------------ error alerts

_last_alert: dict[str, float] = {}


async def notify_owner_error(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a (throttled) crash alert to the owner(s)."""
    error = context.error
    if not error or not config.OWNER_IDS:
        return
    signature = f"{type(error).__name__}:{str(error)[:80]}"
    now = _time.time()
    if now - _last_alert.get(signature, 0) < 600:
        return
    _last_alert[signature] = now
    trace = "".join(traceback.format_exception(type(error), error, error.__traceback__))[-1500:]
    for owner_id in config.OWNER_IDS:
        try:
            await context.bot.send_message(owner_id, f"🚨 MoodBloom error\n\n{trace}")
        except TelegramError:
            pass


# ------------------------------------------------------------------ registration

def public_commands() -> list[BotCommand]:
    return [BotCommand("id", "Show your / chat ID"),
            BotCommand("dailymsgs", "Daily messages ON/OFF"),
            BotCommand("reminders", "Create & manage reminders"),
            BotCommand("hug", "Reply to someone: send a hug 🤗"),
            BotCommand("kiss", "Reply to someone: send a kiss 😘"),
            BotCommand("gift", "Reply to someone: send a gift 🎁"),
            BotCommand("chocolate", "Reply to someone: give chocolate 🍫"),
            BotCommand("surprise", "Reply to someone: surprise 🎉"),
            BotCommand("heart", "Reply to someone: send a heart ❤️")]


async def set_owner_command_menu(application: Application) -> None:
    owner_cmds = [BotCommand("ownerstats", "Bot statistics"), BotCommand("cast", "Broadcast message"),
                  BotCommand("block", "Block a user"), BotCommand("unblock", "Unblock a user"),
                  BotCommand("maintenance", "Maintenance mode"), BotCommand("getdb", "Data backup"),
                  BotCommand("ownerhelp", "Owner command list")]
    for owner_id in config.OWNER_IDS:
        try:
            await application.bot.set_my_commands(
                public_commands() + owner_cmds, scope=BotCommandScopeChat(owner_id))
        except TelegramError as exc:
            print("Owner command menu skipped:", exc)


def register_handlers(application: Application) -> None:
    # Block/maintenance gate must run before everything else.
    application.add_handler(TypeHandler(Update, gate), group=-20)
    application.add_handler(MessageHandler(filters.ALL & ~filters.StatusUpdate.ALL, record_message, block=False), group=-19)
    application.add_handler(CommandHandler("id", id_command))
    application.add_handler(CommandHandler("ownerstats", ownerstats_command))
    application.add_handler(CommandHandler("cast", cast_command))
    application.add_handler(CallbackQueryHandler(cast_callback, pattern=r"^cast\|"))
    application.add_handler(CommandHandler(["block", "unblock"], block_command))
    application.add_handler(CommandHandler("blocked", blocked_command))
    application.add_handler(CommandHandler("maintenance", maintenance_command))
    application.add_handler(CommandHandler("getdb", getdb_command))
    application.add_handler(CommandHandler("ownerhelp", ownerhelp_command))
    if application.job_queue is not None:
        application.job_queue.run_repeating(_flush_job, interval=30, first=30, name="moodbloom_owner_stats_flush")
