"""Owner controls: feature on/off switch, maintenance mode, /reports log (no code change needed)."""
from __future__ import annotations

from telegram import Update
from telegram.ext import Application, ApplicationHandlerStop, CommandHandler, ContextTypes, TypeHandler

import config
import common
from common import JsonStore

store = JsonStore("controls.json")
store.data.setdefault("off", [])
store.data.setdefault("maint", {"on": False, "msg": ""})

# Ye commands kabhi band nahi hote
PROTECTED = {"start", "help", "feature", "features", "maintenance", "owner", "health", "backup", "cast", "myid", "id",
             "ban", "unban", "banned", "usage", "reports", "anonban", "anonunban", "anonbans"}
# Feature band karne par in button-prefixes ko bhi band karte hain
CB_PREFIX = {"pet": "pt", "mystery": "mb_mystery", "askme": "fn", "admirer": "fn", "shop": "ec", "wallet": "ec",
             "spin": "ec", "slots": "ec", "flip": "ec", "wordle": "gw", "couple": "cp"}
DEFAULT_MAINT = "🛠️ MoodBloom abhi maintenance me hai. Thodi der baad dobara try karo 🌸"


def _owner(update: Update) -> bool:
    return bool(update.effective_user and config.is_owner(update.effective_user.id))


async def guard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if user is None or config.is_owner(user.id):
        return
    q, msg = update.callback_query, update.effective_message
    cmd = None
    if q is None and msg is not None and msg.text and msg.text.startswith("/"):
        cmd = msg.text.split()[0][1:].split("@")[0].lower()
    blocked_reason = None
    if store.data["maint"]["on"]:
        blocked_reason = store.data["maint"]["msg"] or DEFAULT_MAINT
    elif cmd and cmd in store.data["off"] and cmd not in PROTECTED:
        blocked_reason = "🛠️ Ye feature abhi kuch der ke liye band hai. Jaldi wapas aayega!"
    elif q is not None and q.data:
        prefix = q.data.split("|")[0]
        if any(f in store.data["off"] and CB_PREFIX.get(f) == prefix for f in CB_PREFIX):
            blocked_reason = "🛠️ Ye feature abhi band hai."
    if not blocked_reason:
        return
    try:
        if q is not None:
            await q.answer(blocked_reason[:190], show_alert=True)
        elif cmd and not common.on_cooldown(f"maint{user.id}", 60):   # spam na ho: 1 reply/minute
            await msg.reply_text(blocked_reason)
    except Exception:
        pass
    raise ApplicationHandlerStop


async def feature_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _owner(update):
        return
    msg, args = update.effective_message, [a.lower().lstrip("/") for a in (context.args or [])]
    off = store.data["off"]
    if len(args) < 2 or args[0] not in ("on", "off"):
        return await msg.reply_text("Use: /feature off steal\n/feature on steal\n/features (list)")
    name = args[1]
    if name in PROTECTED:
        return await msg.reply_text("Ye command band nahi ho sakta.")
    if args[0] == "off":
        if name not in off:
            off.append(name)
        text = f"⛔ /{name} band kar diya."
    else:
        if name in off:
            off.remove(name)
        text = f"✅ /{name} wapas on."
    store.touch()
    await msg.reply_text(text)


async def features_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _owner(update):
        return
    off = store.data["off"]
    m = store.data["maint"]
    await update.effective_message.reply_text(
        "⛔ Band commands: " + (", ".join("/" + c for c in off) if off else "koi nahi") +
        f"\n🛠️ Maintenance: {'ON' if m['on'] else 'OFF'}")


async def maintenance_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _owner(update):
        return
    args = context.args or []
    m = store.data["maint"]
    if not args or args[0].lower() not in ("on", "off"):
        return await update.effective_message.reply_text(
            f"Maintenance abhi {'ON' if m['on'] else 'OFF'}.\n/maintenance on [message]\n/maintenance off")
    m["on"] = args[0].lower() == "on"
    m["msg"] = " ".join(args[1:])[:300] if m["on"] else ""
    store.touch()
    await update.effective_message.reply_text("🛠️ Maintenance ON — users ko message dikhega." if m["on"] else "✅ Maintenance OFF.")


async def reports_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _owner(update):
        return
    import fun_pack
    reports = fun_pack.store.data.get("reports", {})
    if not reports:
        return await update.effective_message.reply_text("Koi report nahi hai.")
    banned = fun_pack.store.data.get("blacklist", {})
    lines = [f"🚨 REPORTS (latest {min(15, len(reports))} / {len(reports)})"]
    for tok, r in list(reports.items())[-15:][::-1]:
        flag = " ⛔" if str(r["s"]) in banned else ""
        lines.append(f"\n• {r.get('t', '')} | {'admirer' if r.get('k') == 'adm' else 'askme'}\n"
                     f"  sender {r['s']}{flag} → reporter {r['r']}\n  \"{r.get('q', '')[:80]}\"")
    lines.append("\nBan: /anonban <sender_id>")
    await update.effective_message.reply_text("\n".join(lines)[:4000])


def register_handlers(application: Application) -> None:
    application.add_handler(TypeHandler(Update, guard), group=-97)
    application.add_handler(CommandHandler("feature", feature_command))
    application.add_handler(CommandHandler("features", features_command))
    application.add_handler(CommandHandler("maintenance", maintenance_command))
    application.add_handler(CommandHandler("reports", reports_command))
