"""Command usage statistics (owner only): /usage [days]

Counts, per day: every /command, every button prefix, and unique active users.
Shows what people really use — and which menu commands nobody touches.
"""
from __future__ import annotations

from datetime import timedelta

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, TypeHandler

import common
import config
from common import JsonStore

store = JsonStore("usage.json")
store.data.setdefault("days", {})
KEEP_DAYS = 45
MAX_USERS_PER_DAY = 20000


def _day() -> dict:
    today = common.today()
    days = store.data["days"]
    day = days.get(today)
    if day is None:
        day = days[today] = {"cmd": {}, "cb": {}, "users": [], "chats": {"private": 0, "group": 0}}
        for old in sorted(days)[:-KEEP_DAYS]:
            days.pop(old, None)
    return day


async def observe(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Cheap passive counter (never raises, never blocks other handlers)."""
    try:
        msg, q, user = update.effective_message, update.callback_query, update.effective_user
        if user is None or user.is_bot:
            return
        name = kind = None
        if q is not None and q.data:
            name, kind = q.data.split("|")[0][:24], "cb"
        elif msg is not None and msg.text and msg.text.startswith("/"):
            name, kind = msg.text.split()[0][1:].split("@")[0].lower()[:32], "cmd"
        if not name:
            return
        day = _day()
        day[kind][name] = day[kind].get(name, 0) + 1
        if kind == "cmd":
            chat = update.effective_chat
            day["chats"]["private" if chat and chat.type == "private" else "group"] += 1
        if user.id not in day["users"] and len(day["users"]) < MAX_USERS_PER_DAY:
            day["users"].append(user.id)
        store.touch()
    except Exception:
        pass


def _window(days: int) -> list[dict]:
    today = common.now()
    keys = [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(days)]
    return [store.data["days"][k] for k in keys if k in store.data["days"]]


def _menu_names() -> set[str]:
    try:
        import bot
        return {c for c, _ in bot.PRIVATE_COMMANDS} | {c for c, _ in bot.GROUP_COMMANDS}
    except Exception:
        return set()


def report(days: int) -> str:
    win = _window(days)
    if not win:
        return "📊 Abhi koi usage data nahi hai. Bot chalne do, kuch ghante baad dekho."
    cmd, cb, users = {}, {}, set()
    private = group = 0
    for d in win:
        for k, v in d["cmd"].items():
            cmd[k] = cmd.get(k, 0) + v
        for k, v in d["cb"].items():
            cb[k] = cb.get(k, 0) + v
        users.update(d["users"])
        private += d["chats"]["private"]
        group += d["chats"]["group"]
    top = sorted(cmd.items(), key=lambda kv: -kv[1])
    lines = [f"📊 USAGE — pichhle {days} din ({len(win)} din ka data)", "━━━━━━━━━━━━━━━━━━━━",
             f"👥 Active users: {len(users)}   📨 Commands: {sum(cmd.values())} (private {private} • group {group})", "",
             "🔥 TOP COMMANDS"]
    lines += [f"{i}. /{k} — {v}" for i, (k, v) in enumerate(top[:15], 1)] or ["(koi nahi)"]
    unused = sorted(n for n in _menu_names() if n not in cmd)
    if unused:
        lines += ["", f"💤 MENU ME HAIN PAR KISI NE NAHI CHALAYE ({len(unused)})", ", ".join("/" + n for n in unused)]
    topcb = sorted(cb.items(), key=lambda kv: -kv[1])[:8]
    if topcb:
        lines += ["", "🔘 TOP BUTTONS", ", ".join(f"{k} ({v})" for k, v in topcb)]
    lines += ["", "Zyada din ke liye: /usage 30"]
    return "\n".join(lines)[:4000]


async def usage_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user or not config.is_owner(user.id):
        return
    try:
        days = max(1, min(KEEP_DAYS, int(context.args[0]))) if context.args else 7
    except ValueError:
        days = 7
    await update.effective_message.reply_text(report(days))


def register_handlers(application: Application) -> None:
    application.add_handler(TypeHandler(Update, observe, block=False), group=-95)
    application.add_handler(CommandHandler("usage", usage_command))
