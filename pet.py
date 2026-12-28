"""Virtual pet. /pet — adopt, feed, play, let it sleep. Your daily /checkin cheers it up.

Stats go from 0-100 and drift over real time (hunger falls ~3/hour, happiness ~2/hour).
A neglected pet only gets sad — it never dies.
"""
from __future__ import annotations

import random
import time as _time

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import TelegramError
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

import common
from common import JsonStore, header

store = JsonStore("pets.json")
store.data.setdefault("pets", {})
KINDS = {"cat": "🐱", "dog": "🐶", "dragon": "🐲", "panda": "🐼", "bunny": "🐰", "fox": "🦊"}
FEED_CD, PLAY_CD, SLEEP_CD = 2 * 3600, 30 * 60, 4 * 3600


def _clamp(v: float) -> int:
    return max(0, min(100, int(v)))


def _tick(p: dict) -> dict:
    hours = max(0.0, (_time.time() - p["t"]) / 3600)
    if hours > 0:
        p["hunger"] = _clamp(p["hunger"] - 3 * hours)
        p["happy"] = _clamp(p["happy"] - (2 if p["hunger"] > 0 else 4) * hours)
        p["energy"] = _clamp(p["energy"] + 4 * hours)
        p["t"] = _time.time()
        store.touch()
    return p


def get(uid) -> dict | None:
    p = store.data["pets"].get(str(uid))
    return _tick(p) if p else None


def pet_level(uid) -> int:
    p = store.data["pets"].get(str(uid))
    return 1 + int(p["xp"]) // 50 if p else 0


def on_checkin(uid) -> None:
    p = get(uid)
    if p:
        p["happy"] = _clamp(p["happy"] + 15)
        store.touch()


def _mood(p: dict) -> tuple[str, str]:
    low = min(p["hunger"], p["happy"], p["energy"])
    if p["hunger"] < 20:
        return "😭", "Bhookh lagi hai!"
    if p["energy"] < 20:
        return "😴", "Neend aa rahi hai..."
    if p["happy"] < 25:
        return "😢", "Udaas hai, thoda khelo!"
    if low > 70:
        return "🤩", "Bahut khush!"
    return "🙂", "Theek-thaak"


def _stage(level: int) -> str:
    return "🥚 Baby" if level < 3 else "🌱 Teen" if level < 6 else "💪 Adult" if level < 10 else "👑 Legend"


def _text(uid) -> str:
    p = get(uid)
    emoji = KINDS[p["kind"]]
    face, status = _mood(p)
    level = 1 + p["xp"] // 50
    gift_ready = p.get("gift_day") != common.today()
    return (f"{header(emoji, p['name'].upper())}\n{face} {status}\n⭐ Level {level} • {_stage(level)}  (XP {p['xp'] % 50}/50)\n"
            f"🎁 Daily gift: {'taiyaar! 🎉' if gift_ready else 'le liya ✅'}\n\n"
            f"🍖 Pet: {common.bar(p['hunger'], 100)} {p['hunger']}%\n"
            f"💖 Khushi: {common.bar(p['happy'], 100)} {p['happy']}%\n"
            f"⚡ Energy: {common.bar(p['energy'], 100)} {p['energy']}%\n\n"
            f"Rename: /petname <naam>")


def _markup(uid) -> InlineKeyboardMarkup:
    b = lambda t, a: InlineKeyboardButton(t, callback_data=f"pt|{a}|{uid}")  # noqa: E731  (buttons belong to this owner)
    return InlineKeyboardMarkup([
        [b("🍖 Feed", "feed"), b("🎾 Play", "play")],
        [b("😴 Sleep", "sleep"), b("🦴 Treat (bag)", "treat")],
        [b("🎁 Daily gift", "gift"), b("🔄 Refresh", "show")]])


def _adopt_markup(uid) -> InlineKeyboardMarkup:
    items = list(KINDS.items())
    rows = [[InlineKeyboardButton(f"{e} {k.title()}", callback_data=f"pt|adopt|{uid}|{k}") for k, e in items[i:i + 3]] for i in range(0, 6, 3)]
    return InlineKeyboardMarkup(rows)


async def pet_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    if not user or not msg:
        return
    common.remember(user)
    if not get(user.id):
        return await msg.reply_text(header("🐾", "ADOPT A PET") + "\nApna pet chuno! Use khilao, khelo aur roz /checkin karke khush rakho.",
                                    reply_markup=_adopt_markup(user.id))
    await msg.reply_text(_text(user.id), reply_markup=_markup(user.id))


async def petname_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    p = get(update.effective_user.id)
    name = common.command_args_text(update)[:16].strip()
    if not p:
        return await update.effective_message.reply_text("Pehle /pet se ek pet adopt karo!")
    if not name:
        return await update.effective_message.reply_text("Use: /petname Bholu")
    p["name"] = name
    store.touch()
    await update.effective_message.reply_text(f"✅ Aapke pet ka naam ab {name} hai!")


PLAY_LINES = ["Pet ne gend pakad li! 🎾", "Pet ne ek mast trick dikhayi! ✨", "Pet khushi se uchhal pada! 🤸", "Aap dono ne bahut maze kiye! 😄"]
FEED_LINES = ["Yummy! 🍖", "Pet ne chat-pat khatam kar diya! 😋", "Pet ne dum hilaya! 🥰"]


def _level(p: dict) -> int:
    return 1 + int(p["xp"]) // 50


def _gain(uid, p: dict, xp: int) -> str:
    """Add XP; returns a level-up line (with a coin reward) when a new level is reached."""
    before = _level(p)
    p["xp"] += xp
    after = _level(p)
    if after > before:
        try:
            import economy
            economy.add_coins(uid, 20, "pet_level")
        except Exception:
            pass
        return f"\n\n🎉 LEVEL UP! Level {after} • {_stage(after)} (+20 coins 🪙)"
    return ""


async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query, user = update.callback_query, update.effective_user
    parts = (query.data or "").split("|")
    action = parts[1] if len(parts) > 1 else "show"
    owner = int(parts[2]) if len(parts) > 2 and parts[2].lstrip("-").isdigit() else None
    if owner is not None and owner != user.id:
        return await query.answer("Ye kisi aur ka pet hai 🐾 Apna adopt karne ke liye /pet likho.", show_alert=True)
    if action == "adopt" and len(parts) > 3 and parts[3] in KINDS:
        if get(user.id):
            return await query.answer("Aapka pet pehle se hai!", show_alert=True)
        kind = parts[3]
        store.data["pets"][str(user.id)] = {"kind": kind, "name": kind.title(), "hunger": 80, "happy": 80, "energy": 80,
                                             "xp": 0, "t": _time.time(), "cd": {}}
        store.touch()
        await query.answer("Congratulations! 🎉")
        return await query.edit_message_text(_text(user.id), reply_markup=_markup(user.id))
    p = get(user.id)
    if not p:
        return await query.answer("Pehle /pet se adopt karo.", show_alert=True)
    cd, now_t, note = p.setdefault("cd", {}), _time.time(), ""
    if action == "feed":
        if now_t - cd.get("feed", 0) < FEED_CD:
            mins = int((FEED_CD - (now_t - cd["feed"])) // 60) + 1
            return await query.answer(f"Abhi pet ka pet bhara hai. {mins} min baad.", show_alert=True)
        cd["feed"] = now_t
        p["hunger"], p["happy"] = _clamp(p["hunger"] + 35), _clamp(p["happy"] + 5)
        note = random.choice(FEED_LINES) + _gain(user.id, p, 3)
    elif action == "treat":
        import economy
        w = economy.wallet(user.id)
        if w["inv"].get("treat", 0) < 1:
            return await query.answer("Bag me treat nahi hai. /shop se lo (30 coins).", show_alert=True)
        w["inv"]["treat"] -= 1
        economy.store.touch()
        p["hunger"], p["happy"] = _clamp(p["hunger"] + 50), _clamp(p["happy"] + 20)
        note = "Special treat! 🦴" + _gain(user.id, p, 8)
    elif action == "play":
        if p["energy"] < 20:
            return await query.answer("Pet thaka hai, pehle sulao 😴", show_alert=True)
        if now_t - cd.get("play", 0) < PLAY_CD:
            mins = int((PLAY_CD - (now_t - cd["play"])) // 60) + 1
            return await query.answer(f"Pet ko thoda aaram do. {mins} min baad khelna 🎾", show_alert=True)
        cd["play"] = now_t
        p["energy"], p["happy"] = _clamp(p["energy"] - 20), _clamp(p["happy"] + 25)
        note = random.choice(PLAY_LINES) + _gain(user.id, p, 6)
    elif action == "sleep":
        if now_t - cd.get("sleep", 0) < SLEEP_CD:
            return await query.answer("Abhi neend nahi aa rahi 😄", show_alert=True)
        cd["sleep"] = now_t
        p["energy"] = _clamp(p["energy"] + 55)
        note = "Zzz... fresh! 😴"
    elif action == "gift":
        if p.get("gift_day") == common.today():
            return await query.answer("Aaj ka gift pehle hi le liya. Kal phir aana 🎁", show_alert=True)
        if p["happy"] < 50:
            return await query.answer("Pet udaas hai, gift tab milega jab wo khush ho. Thoda khelo 🎾", show_alert=True)
        coins = random.randint(10, 30) + 2 * _level(p)
        p["gift_day"] = common.today()
        try:
            import economy
            economy.add_coins(user.id, coins, "pet_gift")
        except Exception:
            coins = 0
        note = f"🎁 {p['name']} aapke liye {coins} coins dhoondh laya! 🪙"
    store.touch()
    await query.answer("Done ✅" if note else "Refreshed")
    try:
        await query.edit_message_text(_text(user.id) + (f"\n\n{note}" if note else ""), reply_markup=_markup(user.id))
    except TelegramError:
        pass
    if note:
        try:
            import badges
            await badges.announce_new(context, update.effective_chat.id, user)
        except Exception:
            pass


async def toppets_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    ranked = sorted(store.data["pets"].items(), key=lambda kv: kv[1].get("xp", 0), reverse=True)[:10]
    if not ranked:
        return await update.effective_message.reply_text("🐾 Abhi kisi ne pet adopt nahi kiya. /pet se shuru karo!")
    lines = [header("🏆", "TOP PETS"), ""]
    for i, (uid, p) in enumerate(ranked, 1):
        lines.append(f"{i}. {KINDS.get(p['kind'], '🐾')} {p['name']} ({common.name_of(uid)}) — Level {_level(p)}")
    await update.effective_message.reply_text("\n".join(lines))


def register_handlers(application: Application) -> None:
    application.add_handler(CommandHandler("pet", pet_command))
    application.add_handler(CommandHandler("petname", petname_command))
    application.add_handler(CommandHandler("toppets", toppets_command))
    application.add_handler(CallbackQueryHandler(callback, pattern=r"^pt\|"))
