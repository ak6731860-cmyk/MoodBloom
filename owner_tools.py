"""MoodBloom owner tools.

Owner-only control centre:

    /myid, /id       -> anyone: show numeric Telegram IDs (needed to set OWNER_ID)
    /owner           -> owner panel (stats, cast help, groups, users, backup, health)
    /ownerstats      -> quick statistics
    /cast            -> broadcast any message / photo / video / file to users + groups
    /groups, /users  -> registered groups / users
    /backup          -> zip of the data folder, sent in chat
    /health          -> uptime, versions, jobs, data size, API latency
    /ban /unban /banned -> block / unblock a user from the bot
    /leavegroup      -> make the bot leave a group

Everything here is gated by config.is_owner(); a normal user never gets owner data.
"""
from __future__ import annotations

import asyncio
import io
import json
import platform
import sys
import time
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import BadRequest, Forbidden, RetryAfter, TelegramError
from telegram.ext import (
    ApplicationHandlerStop,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    TypeHandler,
    filters,
)

import config
import database

START_TIME = time.time()
DATA_DIR = Path(config.DATA_FILE).parent
STATE_FILE = DATA_DIR / "owner_state.json"

PAGE_SIZE_GROUPS = 6
PAGE_SIZE_USERS = 8
SEND_DELAY = 0.06          # seconds between broadcast sends (Telegram allows ~30/s)
PROGRESS_EVERY = 25
MAX_CAST_LOG = 20

# Pending casts / running casts live in memory only (never pickled with chat data).
_PENDING: dict[int, dict[str, Any]] = {}
_RUNNING: dict[str, Any] = {"active": False, "stop": False}
_BANNED_CACHE: set[int] | None = None


# ============================================================
# SMALL HELPERS
# ============================================================

def _btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text, callback_data=data)


def _kb(rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(rows)


def _now_text() -> str:
    return datetime.now(config.TIMEZONE).strftime("%d %b %Y, %I:%M %p")


def _human_duration(seconds: float) -> str:
    seconds = int(max(0, seconds))
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours or days:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    if not days:
        parts.append(f"{secs}s")
    return " ".join(parts)


def _human_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def _clip(text: str, limit: int = 4000) -> str:
    return text if len(text) <= limit else text[: limit - 20].rstrip() + "\n…(trimmed)"


def _safe_name(user) -> str:
    if not user:
        return "Unknown"
    return (getattr(user, "full_name", None) or getattr(user, "first_name", None)
            or getattr(user, "username", None) or str(getattr(user, "id", "?")))


def _md_escape(text: Any) -> str:
    try:
        from telegram.helpers import escape_markdown
        return escape_markdown(str(text), version=1)
    except Exception:
        return str(text).replace("_", "\\_").replace("*", "\\*").replace("`", "\\`").replace("[", "\\[")


def is_owner_update(update: Update) -> bool:
    user = update.effective_user
    return bool(user and config.is_owner(user.id))


async def _deny(update: Update) -> None:
    """Polite refusal. Stay silent in groups so owner commands do not spam chats."""
    chat = update.effective_chat
    message = update.effective_message
    query = update.callback_query
    if query:
        try:
            await query.answer("🔒 Owner only.", show_alert=True)
        except Exception:
            pass
        return
    if not message or not chat or chat.type != "private":
        return
    if not config.OWNER_IDS:
        await message.reply_text(
            "🔒 Owner abhi set nahi hai.\n\n"
            "1) /myid bhejke apna numeric ID lo\n"
            "2) .env mein OWNER_ID=<apna id> likho\n"
            "3) bot restart karo"
        )
    else:
        await message.reply_text("🔒 Ye command sirf bot owner ke liye hai.")


# ============================================================
# PERSISTENT OWNER STATE (bans + cast log)
# ============================================================

def _load_state() -> dict[str, Any]:
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("banned", {})
            data.setdefault("cast_log", [])
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"banned": {}, "cast_log": []}


def _save_state(state: dict[str, Any]) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = STATE_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(STATE_FILE)


def banned_ids(refresh: bool = False) -> set[int]:
    global _BANNED_CACHE
    if _BANNED_CACHE is None or refresh:
        ids = set()
        for key in _load_state().get("banned", {}):
            try:
                ids.add(int(key))
            except (TypeError, ValueError):
                continue
        _BANNED_CACHE = ids
    return _BANNED_CACHE


def ban_user(user_id: int, reason: str = "") -> None:
    state = _load_state()
    state["banned"][str(int(user_id))] = {"at": _now_text(), "reason": reason[:120]}
    _save_state(state)
    banned_ids(refresh=True)


def unban_user(user_id: int) -> bool:
    state = _load_state()
    existed = state["banned"].pop(str(int(user_id)), None) is not None
    _save_state(state)
    banned_ids(refresh=True)
    return existed


async def ban_gate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """First handler in the pipeline: banned users are ignored everywhere."""
    user = update.effective_user
    if not user or config.is_owner(user.id):
        return
    if user.id in banned_ids():
        query = update.callback_query
        if query:
            try:
                await query.answer("🚫 Aap is bot ko use nahi kar sakte.", show_alert=True)
            except Exception:
                pass
        raise ApplicationHandlerStop


# ============================================================
# /myid  /id  (everyone)
# ============================================================

async def myid_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat
    if not message or not user:
        return
    lines = [
        "🆔 *MOODBLOOM ID CARD*",
        "",
        f"👤 {_md_escape(_safe_name(user))}",
        f"🔢 Your user ID: `{user.id}`",
    ]
    if user.username:
        lines.append(f"🔗 Username: @{_md_escape(user.username)}")
    if chat and chat.type != "private":
        lines.append(f"💬 Chat ID: `{chat.id}`")
    replied = message.reply_to_message
    if replied and replied.from_user:
        target = replied.from_user
        lines += ["", f"🎯 Replied user: {_md_escape(_safe_name(target))}", f"🔢 Their ID: `{target.id}`"]
    if config.is_owner(user.id):
        lines += ["", "👑 Aap bot owner ho. /owner se panel kholo."]
    elif not config.OWNER_IDS:
        lines += ["", "ℹ️ Owner set karne ke liye ye ID `.env` ke `OWNER_ID` mein daalo."]
    await message.reply_text("\n".join(lines), parse_mode="Markdown")


# ============================================================
# STATISTICS
# ============================================================

def _parse_dt(value: Any) -> datetime | None:
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(value)[:19], fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(str(value)).replace(tzinfo=None)
    except ValueError:
        return None


def _all_users(active_only: bool = False) -> list[dict[str, Any]]:
    try:
        return list(database.get_all_registered_users(active_only=active_only))
    except Exception:
        return []


def _all_groups(active_only: bool = False) -> list[dict[str, Any]]:
    try:
        return list(database.get_all_registered_groups(active_only=active_only))
    except Exception:
        return []


def _group_analytics_map() -> dict[str, dict[str, Any]]:
    try:
        import v4_data
        groups = v4_data.load_v4_data().get("groups", {})
        return groups if isinstance(groups, dict) else {}
    except Exception:
        return {}


def collect_stats() -> dict[str, Any]:
    now = datetime.now()
    today = now.date()
    week_ago = now - timedelta(days=7)

    users_all = _all_users(active_only=False)
    users_active = [u for u in users_all if u.get("active", True)]
    groups_all = _all_groups(active_only=False)
    groups_active = [g for g in groups_all if g.get("active", True)]

    def _count(items, key, test):
        total = 0
        for item in items:
            moment = _parse_dt(item.get(key))
            if moment and test(moment):
                total += 1
        return total

    analytics = _group_analytics_map()
    members_tracked = 0
    messages_total = 0
    messages_today = 0
    try:
        import group_analytics
        today_key = group_analytics.today_key()
    except Exception:
        today_key = today.isoformat()
    for group in analytics.values():
        members = group.get("members", {}) if isinstance(group, dict) else {}
        if not isinstance(members, dict):
            continue
        members_tracked += len(members)
        for member in members.values():
            if not isinstance(member, dict):
                continue
            try:
                messages_total += int(member.get("messages", 0) or 0)
                daily = member.get("daily", {})
                if isinstance(daily, dict):
                    messages_today += int(daily.get(today_key, 0) or 0)
            except (TypeError, ValueError):
                continue

    checkins = 0
    try:
        data = database.load_data()
        for key, value in data.items():
            if key.startswith(("user_registry_", "group_registry_", "group_")):
                continue
            if isinstance(value, list):
                checkins += sum(1 for row in value if isinstance(row, dict) and row.get("mood"))
            elif isinstance(value, dict) and isinstance(value.get("history"), list):
                checkins += sum(1 for row in value["history"] if isinstance(row, dict) and row.get("mood"))
    except Exception:
        pass

    reminders_pending = reminders_sent = 0
    try:
        import reminder_engine
        db = reminder_engine._load()
        for scope in ("personal", "groups"):
            for items in db.get(scope, {}).values():
                if isinstance(items, list):
                    for item in items:
                        status = item.get("status")
                        reminders_pending += status == "pending"
                        reminders_sent += status == "sent"
    except Exception:
        pass

    characters = 0
    try:
        import character_system
        characters = len(character_system._load())
    except Exception:
        pass

    return {
        "users_total": len(users_all),
        "users_active": len(users_active),
        "users_blocked_or_inactive": len(users_all) - len(users_active),
        "users_new_today": _count(users_all, "registered_at", lambda d: d.date() == today),
        "users_new_week": _count(users_all, "registered_at", lambda d: d >= week_ago),
        "users_seen_today": _count(users_all, "last_seen", lambda d: d.date() == today),
        "groups_total": len(groups_all),
        "groups_active": len(groups_active),
        "groups_seen_today": _count(groups_all, "last_seen", lambda d: d.date() == today),
        "members_tracked": members_tracked,
        "messages_total": messages_total,
        "messages_today": messages_today,
        "checkins": checkins,
        "reminders_pending": reminders_pending,
        "reminders_sent": reminders_sent,
        "characters": characters,
        "banned": len(banned_ids()),
        "uptime": _human_duration(time.time() - START_TIME),
    }


def _media_summary() -> str:
    try:
        import media_stats
        return media_stats.summary_text()
    except Exception as error:
        return f"📸 Media stats unavailable: {error}"


def build_stats_text(stats: dict[str, Any]) -> str:
    return (
        "📊 MOODBLOOM OWNER STATS\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "👥 USERS\n"
        f"• Active: {stats['users_active']:,}  (total {stats['users_total']:,})\n"
        f"• New today: {stats['users_new_today']:,}  •  this week: {stats['users_new_week']:,}\n"
        f"• Seen today: {stats['users_seen_today']:,}\n"
        f"• Blocked/inactive: {stats['users_blocked_or_inactive']:,}\n\n"
        "🏘️ GROUPS\n"
        f"• Active: {stats['groups_active']:,}  (total {stats['groups_total']:,})\n"
        f"• Seen today: {stats['groups_seen_today']:,}\n"
        f"• Members tracked: {stats['members_tracked']:,}\n\n"
        "💬 ACTIVITY\n"
        f"• Group messages today: {stats['messages_today']:,}\n"
        f"• Group messages tracked: {stats['messages_total']:,}\n"
        f"• Mood check-ins: {stats['checkins']:,}\n"
        f"• Character profiles: {stats['characters']:,}\n\n"
        f"{_media_summary()}\n\n"
        "⏰ REMINDERS\n"
        f"• Pending: {stats['reminders_pending']:,}  •  Sent: {stats['reminders_sent']:,}\n\n"
        f"🚫 Banned users: {stats['banned']:,}\n"
        f"🟢 Uptime: {stats['uptime']}\n"
        f"🕒 {_now_text()}"
    )


# ============================================================
# PANEL
# ============================================================

def _panel_keyboard() -> InlineKeyboardMarkup:
    return _kb([
        [_btn("📊 Stats", "owner_stats"), _btn("📣 Cast Guide", "owner_castinfo")],
        [_btn("🏘️ Groups", "owner_groups|0"), _btn("👥 Users", "owner_users|0")],
        [_btn("💾 Backup", "owner_backup"), _btn("🩺 Health", "owner_health")],
        [_btn("🚫 Banned", "owner_banned"), _btn("🧾 Cast Log", "owner_castlog")],
        [_btn("🔄 Refresh", "owner_panel")],
    ])


def _back_keyboard() -> InlineKeyboardMarkup:
    return _kb([[_btn("👑 Owner Panel", "owner_panel")]])


def _panel_text() -> str:
    stats = collect_stats()
    return (
        "👑 MOODBLOOM OWNER PANEL\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👥 Users: {stats['users_active']:,} active\n"
        f"🏘️ Groups: {stats['groups_active']:,} active\n"
        f"💬 Messages today: {stats['messages_today']:,}\n"
        f"🟢 Uptime: {stats['uptime']}\n\n"
        "Quick commands:\n"
        "• /cast — broadcast (reply to any message)\n"
        "• /ownerstats — full statistics\n"
        "• /groups  /users — registered chats\n"
        "• /ban /unban — user control\n"
        "• /backup  /health — maintenance"
    )


async def _show(update: Update, text: str, keyboard: InlineKeyboardMarkup | None = None) -> None:
    text = _clip(text)
    query = update.callback_query
    if query:
        try:
            await query.edit_message_text(text, reply_markup=keyboard)
            return
        except BadRequest as exc:
            if "not modified" in str(exc).lower():
                return
        except Exception:
            pass
        if query.message:
            await query.message.reply_text(text, reply_markup=keyboard)
        return
    if update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=keyboard)


async def owner_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner_update(update):
        return await _deny(update)
    await _show(update, _panel_text(), _panel_keyboard())


async def ownerstats_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner_update(update):
        return await _deny(update)
    await _show(update, build_stats_text(collect_stats()), _kb([
        [_btn("🔄 Refresh", "owner_stats"), _btn("👑 Panel", "owner_panel")],
    ]))


# ============================================================
# GROUPS / USERS
# ============================================================

def _page(items: list, page: int, size: int) -> tuple[list, int, int]:
    pages = max(1, (len(items) + size - 1) // size)
    page = max(0, min(page, pages - 1))
    return items[page * size:(page + 1) * size], page, pages


def _nav(prefix: str, page: int, pages: int) -> list[InlineKeyboardButton]:
    row = []
    if page > 0:
        row.append(_btn("⬅️ Prev", f"{prefix}|{page - 1}"))
    row.append(_btn(f"{page + 1}/{pages}", "owner_noop"))
    if page < pages - 1:
        row.append(_btn("Next ➡️", f"{prefix}|{page + 1}"))
    return row


def build_groups_text(page: int) -> tuple[str, int, int]:
    groups = sorted(_all_groups(), key=lambda g: str(g.get("last_seen", "")), reverse=True)
    analytics = _group_analytics_map()
    chunk, page, pages = _page(groups, page, PAGE_SIZE_GROUPS)
    lines = [f"🏘️ GROUPS ({len(groups)} active)", "━━━━━━━━━━━━━━━━━━━━", ""]
    if not chunk:
        lines.append("Abhi koi active group registered nahi hai.")
    for index, group in enumerate(chunk, start=page * PAGE_SIZE_GROUPS + 1):
        chat_id = str(group.get("chat_id", "?"))
        info = analytics.get(chat_id, {}) if isinstance(analytics.get(chat_id, {}), dict) else {}
        members = info.get("members", {}) if isinstance(info.get("members", {}), dict) else {}
        total_messages = sum(int(m.get("messages", 0) or 0) for m in members.values() if isinstance(m, dict))
        username = f" @{group['username']}" if group.get("username") else ""
        lines += [
            f"{index}. {group.get('title') or 'Untitled'}{username}",
            f"   🆔 {chat_id}",
            f"   👥 {len(members)} tracked • 💬 {total_messages:,} msgs",
            f"   🕒 Last seen: {group.get('last_seen', '—')}",
            "",
        ]
    lines.append("Leave: /leavegroup <chat_id>")
    return "\n".join(lines), page, pages


def build_users_text(page: int) -> tuple[str, int, int]:
    users = sorted(_all_users(), key=lambda u: str(u.get("last_seen", "")), reverse=True)
    chunk, page, pages = _page(users, page, PAGE_SIZE_USERS)
    lines = [f"👥 USERS ({len(users)} active)", "━━━━━━━━━━━━━━━━━━━━", ""]
    if not chunk:
        lines.append("Abhi koi active user registered nahi hai.")
    for index, user in enumerate(chunk, start=page * PAGE_SIZE_USERS + 1):
        username = f" @{user['username']}" if user.get("username") else ""
        lines.append(f"{index}. {user.get('first_name') or 'User'}{username}")
        lines.append(f"   🆔 {user.get('user_id', '?')} • 🕒 {user.get('last_seen', '—')}")
    return "\n".join(lines), page, pages


async def groups_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner_update(update):
        return await _deny(update)
    await _send_groups(update, 0)


async def users_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner_update(update):
        return await _deny(update)
    await _send_users(update, 0)


async def _send_groups(update: Update, page: int) -> None:
    text, page, pages = build_groups_text(page)
    await _show(update, text, _kb([_nav("owner_groups", page, pages), [_btn("👑 Owner Panel", "owner_panel")]]))


async def _send_users(update: Update, page: int) -> None:
    text, page, pages = build_users_text(page)
    await _show(update, text, _kb([_nav("owner_users", page, pages), [_btn("👑 Owner Panel", "owner_panel")]]))


async def leavegroup_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner_update(update):
        return await _deny(update)
    message = update.effective_message
    if not context.args or not context.args[0].lstrip("-").isdigit():
        await message.reply_text("Usage: /leavegroup <chat_id>\n\nChat IDs /groups mein dikhte hain.")
        return
    chat_id = int(context.args[0])
    try:
        await context.bot.leave_chat(chat_id)
        database.deactivate_group(chat_id)
        await message.reply_text(f"✅ Group {chat_id} chhod diya aur registry se inactive kar diya.")
    except TelegramError as exc:
        await message.reply_text(f"⚠️ Group chhod nahi paya: {exc}")


# ============================================================
# BAN / UNBAN
# ============================================================

def _target_user_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int | None:
    message = update.effective_message
    if message and message.reply_to_message and message.reply_to_message.from_user:
        return message.reply_to_message.from_user.id
    if context.args and context.args[0].lstrip("-").isdigit():
        return int(context.args[0])
    return None


async def ban_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner_update(update):
        return await _deny(update)
    message = update.effective_message
    target = _target_user_id(update, context)
    if target is None:
        await message.reply_text("Usage: /ban <user_id> [reason]  ya kisi message ko reply karke /ban")
        return
    if config.is_owner(target):
        await message.reply_text("👑 Owner ko ban nahi kiya ja sakta.")
        return
    reason = " ".join(context.args[1:]) if context.args and context.args[0].lstrip("-").isdigit() else " ".join(context.args or [])
    ban_user(target, reason)
    await message.reply_text(f"🚫 User {target} ban ho gaya. Ab bot uske messages/buttons ignore karega.")


async def unban_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner_update(update):
        return await _deny(update)
    message = update.effective_message
    target = _target_user_id(update, context)
    if target is None:
        await message.reply_text("Usage: /unban <user_id>  ya kisi message ko reply karke /unban")
        return
    await message.reply_text(f"✅ User {target} unban ho gaya." if unban_user(target) else f"ℹ️ User {target} banned list mein nahi tha.")


def _banned_text() -> str:
    banned = _load_state().get("banned", {})
    if not banned:
        return "🚫 BANNED USERS\n\nKoi banned user nahi hai."
    lines = ["🚫 BANNED USERS", "━━━━━━━━━━━━━━━━━━━━", ""]
    for user_id, info in list(banned.items())[:40]:
        reason = f" — {info.get('reason')}" if info.get("reason") else ""
        lines.append(f"• {user_id} ({info.get('at', '—')}){reason}")
    lines += ["", "Unban: /unban <user_id>"]
    return "\n".join(lines)


async def banned_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner_update(update):
        return await _deny(update)
    await _show(update, _banned_text(), _back_keyboard())


# ============================================================
# BACKUP / HEALTH
# ============================================================

def build_backup_zip() -> tuple[io.BytesIO, int]:
    buffer = io.BytesIO()
    count = 0
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        if DATA_DIR.exists():
            for path in sorted(DATA_DIR.rglob("*")):
                if not path.is_file() or path.suffix in (".tmp", ".pkl"):
                    continue
                if "backups" in path.relative_to(DATA_DIR).parts:
                    continue
                archive.write(path, arcname=str(path.relative_to(DATA_DIR)))
                count += 1
    buffer.seek(0)
    buffer.name = f"moodbloom_backup_{datetime.now(config.TIMEZONE).strftime('%Y%m%d_%H%M%S')}.zip"
    return buffer, count


async def _send_backup(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    if not chat:
        return
    try:
        import common
        common.flush_all()  # databases live in memory; write them out so the backup is current
    except Exception:
        pass
    archive, count = await asyncio.to_thread(build_backup_zip)
    size = len(archive.getbuffer())
    if size > 49 * 1024 * 1024:
        await context.bot.send_message(chat.id, f"⚠️ Backup {_human_size(size)} hai — Telegram limit (50 MB) se bada. Server se data/ folder copy karo.")
        return
    await context.bot.send_document(
        chat.id,
        document=archive,
        filename=archive.name,
        caption=f"💾 MoodBloom backup\n📁 {count} files • {_human_size(size)}\n🕒 {_now_text()}\n\n⚠️ Isme user data hai — safe rakho.",
    )


async def backup_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner_update(update):
        return await _deny(update)
    if update.effective_chat and update.effective_chat.type != "private":
        await update.effective_message.reply_text("💾 Backup sirf private chat mein bheja jata hai. Mujhe DM mein /backup bhejo.")
        return
    await _send_backup(update, context)


def _folder_size(path: Path) -> int:
    total = 0
    try:
        for item in path.rglob("*"):
            if item.is_file():
                total += item.stat().st_size
    except OSError:
        pass
    return total


async def build_health_text(context: ContextTypes.DEFAULT_TYPE) -> str:
    started = time.perf_counter()
    latency = "n/a"
    try:
        await context.bot.get_me()
        latency = f"{(time.perf_counter() - started) * 1000:.0f} ms"
    except Exception:
        latency = "failed"
    try:
        import telegram
        ptb_version = getattr(telegram, "__version__", "?")
    except Exception:
        ptb_version = "?"
    jobs = 0
    try:
        jobs = len(context.application.job_queue.jobs()) if context.application.job_queue else 0
    except Exception:
        pass
    history_size = 0
    try:
        history_size = Path(config.DATA_FILE).stat().st_size
    except OSError:
        pass
    pending = 0
    try:
        import reminder_engine
        db = reminder_engine._load()
        pending = sum(1 for scope in ("personal", "groups") for items in db.get(scope, {}).values()
                      if isinstance(items, list) for item in items if item.get("status") == "pending")
    except Exception:
        pass
    return (
        "🩺 BOT HEALTH\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🟢 Uptime: {_human_duration(time.time() - START_TIME)}\n"
        f"📡 Telegram API: {latency}\n"
        f"🐍 Python {platform.python_version()} • PTB {ptb_version}\n"
        f"💻 {platform.system()} {platform.release()}\n"
        f"🏷️ Version: {config.VERSION}\n\n"
        f"🗂️ Data folder: {_human_size(_folder_size(DATA_DIR))}\n"
        f"📄 history.json: {_human_size(history_size)}\n"
        f"⏱️ Scheduled jobs: {jobs}\n"
        f"⏰ Pending reminders: {pending}\n"
        f"🚫 Banned users: {len(banned_ids())}\n"
        f"🕒 {_now_text()}"
    )


async def health_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner_update(update):
        return await _deny(update)
    await _show(update, await build_health_text(context), _kb([[_btn("🔄 Refresh", "owner_health"), _btn("👑 Panel", "owner_panel")]]))


# ============================================================
# /cast  —  broadcast text, photo, video, file, voice, sticker ...
# ============================================================

CAST_USAGE = (
    "📣 CAST GUIDE\n"
    "━━━━━━━━━━━━━━━━━━━━\n\n"
    "Kisi bhi message ko sabko bhejne ke 3 tareeke:\n\n"
    "1️⃣ Text: /cast Aap sabko Happy New Year! 🎉\n"
    "2️⃣ Reply: kisi bhi message (photo, video, GIF, file, voice, sticker, poll) ko reply karke /cast\n"
    "3️⃣ Media + caption: photo/video bhejo aur caption mein /cast Aapka text likho\n\n"
    "Phir preview aayega — Users / Groups / Everyone choose karo. "
    "Pehle 🧪 Test se apne aap ko bhejke dekh sakte ho.\n"
    "Bhejte waqt 🛑 Stop button se beech mein rok bhi sakte ho."
)

_MEDIA_KINDS = (
    ("photo", "🖼️ Photo", "send_photo"),
    ("video", "🎬 Video", "send_video"),
    ("animation", "🎞️ GIF", "send_animation"),
    ("document", "📎 File", "send_document"),
    ("audio", "🎵 Audio", "send_audio"),
    ("voice", "🎙️ Voice", "send_voice"),
    ("video_note", "⭕ Video note", "send_video_note"),
    ("sticker", "😊 Sticker", "send_sticker"),
)


def _describe_message(message) -> str:
    if getattr(message, "poll", None):
        return "📊 Poll"
    for attr, label, _ in _MEDIA_KINDS:
        if getattr(message, attr, None):
            return label + (" + caption" if getattr(message, "caption", None) else "")
    if getattr(message, "text", None):
        return "💬 Text"
    return "📨 Message"


def _preview_snippet(message) -> str:
    text = getattr(message, "text", None) or getattr(message, "caption", None) or ""
    text = " ".join(str(text).split())
    return (text[:160] + "…") if len(text) > 160 else text


def _strip_command(text: str) -> str:
    """Remove the leading /cast[@bot] token while preserving the owner's newlines."""
    text = text or ""
    if not text.startswith("/"):
        return text.strip()
    parts = text.split(None, 1)
    return parts[1].strip() if len(parts) > 1 else ""


def _media_from_message(message):
    for attr, label, method in _MEDIA_KINDS:
        value = getattr(message, attr, None)
        if value:
            if attr == "photo":
                file_id = value[-1].file_id
            else:
                file_id = value.file_id
            return attr, file_id, label, method
    return None


def build_pending_from_message(message) -> dict[str, Any] | None:
    """Turn the owner's /cast message into a broadcast job description."""
    replied = getattr(message, "reply_to_message", None)
    raw = getattr(message, "text", None) or getattr(message, "caption", None) or ""
    extra = _strip_command(raw)

    if replied is not None:
        return {
            "mode": "copy",
            "from_chat_id": replied.chat.id,
            "message_id": replied.message_id,
            "label": _describe_message(replied),
            "snippet": _preview_snippet(replied),
        }

    media = _media_from_message(message)
    if media:
        attr, file_id, label, method = media
        return {
            "mode": "media",
            "kind": attr,
            "method": method,
            "file_id": file_id,
            "caption": extra or None,
            "label": label + (" + caption" if extra else ""),
            "snippet": extra[:160],
        }

    if extra:
        return {"mode": "text", "text": extra, "label": "💬 Text", "snippet": (extra[:160] + "…") if len(extra) > 160 else extra}
    return None


def recipients() -> tuple[list[int], list[int]]:
    users, groups = [], []
    for item in _all_users(active_only=True):
        try:
            users.append(int(item.get("user_id")))
        except (TypeError, ValueError):
            continue
    for item in _all_groups(active_only=True):
        try:
            groups.append(int(item.get("chat_id")))
        except (TypeError, ValueError):
            continue
    return list(dict.fromkeys(users)), list(dict.fromkeys(groups))


def _cast_keyboard(users: int, groups: int, pin: bool) -> InlineKeyboardMarkup:
    return _kb([
        [_btn(f"👥 Users ({users})", "owner_cast_users"), _btn(f"🏘️ Groups ({groups})", "owner_cast_groups")],
        [_btn(f"🌍 Everyone ({users + groups})", "owner_cast_confirm")],
        [_btn("🧪 Test: send to me", "owner_cast_test"), _btn(f"📌 Pin in groups: {'ON' if pin else 'OFF'}", "owner_cast_pin")],
        [_btn("❌ Cancel", "owner_cast_cancel")],
    ])


def _cast_preview_text(pending: dict[str, Any], users: int, groups: int) -> str:
    snippet = f"\n📝 {pending['snippet']}" if pending.get("snippet") else ""
    return (
        "📣 BROADCAST PREVIEW\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📦 Type: {pending['label']}{snippet}\n\n"
        f"👥 Users: {users:,}\n"
        f"🏘️ Groups: {groups:,}\n\n"
        "Kahan bhejna hai? (Bhejne ke baad undo nahi hota.)"
    )


async def cast_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner_update(update):
        return await _deny(update)
    message = update.effective_message
    if not message:
        return
    if update.effective_chat and update.effective_chat.type != "private":
        await message.reply_text("📣 /cast sirf private chat mein chalta hai. Mujhe DM mein use karo.")
        return
    pending = build_pending_from_message(message)
    if not pending:
        await message.reply_text(CAST_USAGE)
        return
    users, groups = recipients()
    pending["pin"] = False
    _PENDING[update.effective_user.id] = pending
    await message.reply_text(_cast_preview_text(pending, len(users), len(groups)), reply_markup=_cast_keyboard(len(users), len(groups), False))


async def _send_one(bot, chat_id: int, pending: dict[str, Any]):
    """Send the pending cast to one chat. Returns the sent Message."""
    mode = pending["mode"]
    if mode == "copy":
        return await bot.copy_message(chat_id=chat_id, from_chat_id=pending["from_chat_id"], message_id=pending["message_id"])
    if mode == "media":
        method = getattr(bot, pending["method"])
        kwargs = {pending["kind"]: pending["file_id"]}
        if pending.get("caption") and pending["kind"] not in ("sticker", "video_note"):
            kwargs["caption"] = pending["caption"][:1024]
        return await method(chat_id=chat_id, **kwargs)
    return await bot.send_message(chat_id=chat_id, text=pending["text"])


async def _send_with_retry(bot, chat_id: int, pending: dict[str, Any]):
    try:
        return await _send_one(bot, chat_id, pending)
    except RetryAfter as exc:
        await asyncio.sleep(float(getattr(exc, "retry_after", 1)) + 1)
        return await _send_one(bot, chat_id, pending)


def _progress_text(label: str, done: int, total: int, sent: int, blocked: int, failed: int) -> str:
    width = 16
    filled = int(width * done / total) if total else width
    bar = "█" * filled + "░" * (width - filled)
    return (
        "📣 BROADCAST RUNNING\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📦 {label}\n"
        f"[{bar}] {done}/{total}\n\n"
        f"✅ Sent: {sent}\n🚫 Blocked/removed: {blocked}\n⚠️ Failed: {failed}"
    )


async def run_cast(bot, owner_chat_id: int, status_message, pending: dict[str, Any], users: list[int], groups: list[int]) -> dict[str, Any]:
    """Deliver a cast sequentially with throttling, retry, progress and a stop switch."""
    targets = [(chat_id, "user") for chat_id in users] + [(chat_id, "group") for chat_id in groups]
    total = len(targets)
    stats = {"sent_users": 0, "sent_groups": 0, "blocked": 0, "failed": 0, "pinned": 0, "stopped": False, "errors": {}}
    started = time.time()
    last_edit = 0.0
    keyboard = _kb([[_btn("🛑 Stop", "owner_cast_stop")]])

    for index, (chat_id, kind) in enumerate(targets, start=1):
        if _RUNNING["stop"]:
            stats["stopped"] = True
            break
        try:
            sent = await _send_with_retry(bot, chat_id, pending)
            stats["sent_users" if kind == "user" else "sent_groups"] += 1
            if kind == "group" and pending.get("pin") and sent is not None:
                try:
                    await bot.pin_chat_message(chat_id, sent.message_id, disable_notification=True)
                    stats["pinned"] += 1
                except TelegramError:
                    pass
        except Forbidden:
            stats["blocked"] += 1
        except TelegramError as exc:
            text = str(exc).lower()
            if "chat not found" in text or "kicked" in text or "deactivated" in text or "blocked" in text:
                stats["blocked"] += 1
            else:
                stats["failed"] += 1
                key = str(exc)[:60]
                stats["errors"][key] = stats["errors"].get(key, 0) + 1
        except Exception as exc:  # never let one bad chat abort the whole broadcast
            stats["failed"] += 1
            key = type(exc).__name__
            stats["errors"][key] = stats["errors"].get(key, 0) + 1

        now = time.time()
        if status_message is not None and (index % PROGRESS_EVERY == 0 or now - last_edit > 5) and index < total:
            last_edit = now
            try:
                await status_message.edit_text(
                    _progress_text(pending["label"], index, total, stats["sent_users"] + stats["sent_groups"], stats["blocked"], stats["failed"]),
                    reply_markup=keyboard,
                )
            except Exception:
                pass
        await asyncio.sleep(SEND_DELAY)

    stats["total"] = total
    stats["seconds"] = time.time() - started
    return stats


def _report_text(label: str, stats: dict[str, Any]) -> str:
    sent = stats["sent_users"] + stats["sent_groups"]
    lines = [
        "🛑 BROADCAST STOPPED" if stats.get("stopped") else "✅ BROADCAST COMPLETE",
        "━━━━━━━━━━━━━━━━━━━━",
        "",
        f"📦 {label}",
        f"✅ Delivered: {sent} / {stats['total']}",
        f"   👥 Users: {stats['sent_users']}  •  🏘️ Groups: {stats['sent_groups']}",
        f"🚫 Blocked/removed: {stats['blocked']}",
        f"⚠️ Failed: {stats['failed']}",
    ]
    if stats.get("pinned"):
        lines.append(f"📌 Pinned in {stats['pinned']} groups")
    if stats.get("errors"):
        lines.append("")
        lines.append("Top errors:")
        for reason, count in sorted(stats["errors"].items(), key=lambda kv: -kv[1])[:3]:
            lines.append(f"• {reason} ×{count}")
    lines += ["", f"⏱️ {_human_duration(stats['seconds'])}"]
    return "\n".join(lines)


def _log_cast(label: str, stats: dict[str, Any]) -> None:
    try:
        state = _load_state()
        state["cast_log"].append({
            "at": _now_text(),
            "label": label,
            "delivered": stats["sent_users"] + stats["sent_groups"],
            "users": stats["sent_users"],
            "groups": stats["sent_groups"],
            "blocked": stats["blocked"],
            "failed": stats["failed"],
            "stopped": bool(stats.get("stopped")),
        })
        state["cast_log"] = state["cast_log"][-MAX_CAST_LOG:]
        _save_state(state)
    except Exception as exc:
        print("Owner cast log warning:", exc)


async def _start_cast(update: Update, context: ContextTypes.DEFAULT_TYPE, scope: str) -> None:
    query = update.callback_query
    owner_id = update.effective_user.id
    pending = _PENDING.get(owner_id)
    if not pending:
        await query.answer("Ye cast expire ho gaya. /cast dobara bhejo.", show_alert=True)
        return
    if _RUNNING["active"]:
        await query.answer("Ek broadcast already chal raha hai.", show_alert=True)
        return
    users, groups = recipients()
    if scope == "users":
        groups = []
    elif scope == "groups":
        users = []
    if not users and not groups:
        await query.answer("Is selection mein koi recipient nahi hai.", show_alert=True)
        return
    await query.answer("Broadcast shuru ho raha hai…")
    _PENDING.pop(owner_id, None)
    _RUNNING.update({"active": True, "stop": False})
    status = query.message
    try:
        await status.edit_text(_progress_text(pending["label"], 0, len(users) + len(groups), 0, 0, 0), reply_markup=_kb([[_btn("🛑 Stop", "owner_cast_stop")]]))
    except Exception:
        pass

    async def _job():
        try:
            stats = await run_cast(context.bot, owner_id, status, pending, users, groups)
            _log_cast(pending["label"], stats)
            report = _report_text(pending["label"], stats)
        except Exception as exc:  # pragma: no cover - defensive
            report = f"❌ Broadcast error: {exc}"
        finally:
            _RUNNING.update({"active": False, "stop": False})
        try:
            await status.edit_text(report, reply_markup=_back_keyboard())
        except Exception:
            try:
                await context.bot.send_message(owner_id, report)
            except Exception:
                pass

    try:
        context.application.create_task(_job())
    except Exception:
        asyncio.create_task(_job())


async def _cast_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, action: str) -> bool:
    """Handle the owner_cast_* callbacks. Returns True when handled."""
    query = update.callback_query
    owner_id = update.effective_user.id
    if action == "owner_cast_cancel":
        _PENDING.pop(owner_id, None)
        await query.answer("Cancelled")
        await _show(update, "❌ Broadcast cancel ho gaya.", _back_keyboard())
        return True
    if action == "owner_cast_stop":
        _RUNNING["stop"] = True
        await query.answer("Rok raha hu…")
        return True
    if action in ("owner_cast_confirm", "owner_cast_users", "owner_cast_groups"):
        scope = {"owner_cast_confirm": "all", "owner_cast_users": "users", "owner_cast_groups": "groups"}[action]
        await _start_cast(update, context, scope)
        return True
    pending = _PENDING.get(owner_id)
    if action in ("owner_cast_pin", "owner_cast_test"):
        if not pending:
            await query.answer("Ye cast expire ho gaya. /cast dobara bhejo.", show_alert=True)
            return True
        if action == "owner_cast_pin":
            pending["pin"] = not pending.get("pin")
            users, groups = recipients()
            await query.answer("Pin ON" if pending["pin"] else "Pin OFF")
            await _show(update, _cast_preview_text(pending, len(users), len(groups)), _cast_keyboard(len(users), len(groups), pending["pin"]))
            return True
        try:
            await _send_with_retry(context.bot, owner_id, pending)
            await query.answer("🧪 Test message aapko bhej diya.", show_alert=False)
        except TelegramError as exc:
            await query.answer(f"Test fail: {exc}"[:190], show_alert=True)
        return True
    return False


# ============================================================
# CALLBACK ROUTER
# ============================================================

async def owner_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query:
        return
    if not is_owner_update(update):
        return await _deny(update)
    data = query.data or ""
    action = data.split("|", 1)[0]

    if action.startswith("owner_cast_"):
        if await _cast_callback(update, context, action):
            return
    await query.answer()

    if action == "owner_noop":
        return
    if action == "owner_panel":
        return await _show(update, _panel_text(), _panel_keyboard())
    if action == "owner_stats":
        return await _show(update, build_stats_text(collect_stats()), _kb([[_btn("🔄 Refresh", "owner_stats"), _btn("👑 Panel", "owner_panel")]]))
    if action == "owner_castinfo":
        return await _show(update, CAST_USAGE, _back_keyboard())
    if action == "owner_castlog":
        log = _load_state().get("cast_log", [])
        if not log:
            text = "🧾 CAST LOG\n\nAbhi tak koi broadcast nahi hua."
        else:
            lines = ["🧾 CAST LOG (latest first)", "━━━━━━━━━━━━━━━━━━━━", ""]
            for row in reversed(log[-10:]):
                stop = " 🛑" if row.get("stopped") else ""
                lines.append(f"• {row['at']}{stop}\n  {row['label']} → ✅{row['delivered']} (👥{row['users']} 🏘️{row['groups']}) 🚫{row['blocked']} ⚠️{row['failed']}")
            text = "\n".join(lines)
        return await _show(update, text, _back_keyboard())
    if action in ("owner_groups", "owner_users"):
        try:
            page = int(data.split("|")[1])
        except (IndexError, ValueError):
            page = 0
        return await (_send_groups(update, page) if action == "owner_groups" else _send_users(update, page))
    if action == "owner_backup":
        if update.effective_chat and update.effective_chat.type != "private":
            return
        return await _send_backup(update, context)
    if action == "owner_health":
        return await _show(update, await build_health_text(context), _kb([[_btn("🔄 Refresh", "owner_health"), _btn("👑 Panel", "owner_panel")]]))
    if action == "owner_banned":
        return await _show(update, _banned_text(), _back_keyboard())


# ============================================================
# REGISTRATION
# ============================================================

def register_owner_handlers(application) -> None:
    """Register owner commands + callbacks and the ban gate."""
    application.add_handler(TypeHandler(Update, ban_gate), group=-100)

    application.add_handler(CommandHandler(["myid", "id"], myid_command))
    application.add_handler(CommandHandler(["owner", "panel"], owner_command))
    application.add_handler(CommandHandler("ownerstats", ownerstats_command))
    application.add_handler(CommandHandler("cast", cast_command))
    application.add_handler(MessageHandler(filters.CaptionRegex(r"^/cast(?:@\w+)?(?:\s|$)") & ~filters.COMMAND, cast_command))
    application.add_handler(CommandHandler("groups", groups_command))
    application.add_handler(CommandHandler("users", users_command))
    application.add_handler(CommandHandler("leavegroup", leavegroup_command))
    application.add_handler(CommandHandler("backup", backup_command))
    application.add_handler(CommandHandler("health", health_command))
    application.add_handler(CommandHandler("ban", ban_command))
    application.add_handler(CommandHandler("unban", unban_command))
    application.add_handler(CommandHandler("banned", banned_command))
    application.add_handler(CallbackQueryHandler(owner_callback, pattern=r"^owner_"))


OWNER_COMMANDS = [
    ("owner", "Owner panel"),
    ("ownerstats", "Users, groups & activity stats"),
    ("cast", "Broadcast a message to everyone"),
    ("groups", "List registered groups"),
    ("users", "List registered users"),
    ("backup", "Send data backup zip"),
    ("health", "Bot health & uptime"),
    ("ban", "Ban a user from the bot"),
    ("unban", "Unban a user"),
    ("banned", "Show banned users"),
    ("leavegroup", "Leave a group by chat ID"),
    ("myid", "Show your Telegram ID"),
]
