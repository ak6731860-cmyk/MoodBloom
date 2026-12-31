"""New Year 2027 pack: /newyear wish card, /wrapped, /match2027, midnight wish."""
from __future__ import annotations

import datetime as _dt
import hashlib
import random
from collections import Counter

from telegram import Update
from telegram.error import TelegramError
from telegram.ext import Application, CommandHandler, ContextTypes

import cards
import cards2
import common
import config
import economy
from common import JsonStore

store = JsonStore("newyear.json")
store.data.setdefault("sent", False)
store.data.setdefault("rewarded", {})

YEAR_NEW, YEAR_OLD = 2027, 2026
PREDICTIONS = [
    "Is saal ek purani dosti phir se jud jayegi 🤝", "Chai aur chill dono bharpoor milenge ☕",
    "Ek bada surprise aapka intezaar kar raha hai 🎁", "Aapki mehnat ka phal is saal zaroor milega 🌱",
    "Ek naya dost aapki life badal dega 💫", "Aapka mood 2027 me sabse zyada 'happy' rahega 😄",
    "Ek yaadgaar trip ban sakti hai ✈️", "Neend poori hogi (shayad 😴)", "Paisa aayega, kharch bhi — balance rakhna 💸",
    "Aapki smile is saal viral hogi 😁", "Koi aapko secretly pasand karta hai 💌", "Naya talent khulega, shuru karne se mat darna 🎨",
]
WISHES = ["Nayi umeedein, naye sapne!", "Khushiyan aapke saath rahein!", "Har din ek naya mauka hai!", "Smile karte raho!"]


def _in_window() -> bool:
    return "2026-12-31" <= common.today() <= "2027-01-07"


async def _avatar(bot, uid):
    try:
        import welcome_engine
        return await welcome_engine._fetch_avatar(bot, uid)
    except Exception:
        return None


async def newyear_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    if not user or not msg or common.on_cooldown(f"ny{user.id}", 30):
        return
    target = common.reply_target(update)
    who = target if target and not target.is_bot else user
    common.remember(user)
    common.remember(who)
    name = who.full_name or who.first_name or "Dost"
    pred = random.choice(PREDICTIONS)
    avatar = await _avatar(context.bot, who.id)
    buf = await cards.render(cards2.birthday_card, name, avatar, f"HAPPY NEW YEAR {YEAR_NEW}", pred, random.choice(WISHES), "ny27")
    if who.id == user.id:
        cap = f"🎆 Happy New Year {YEAR_NEW}, {name}! 🎆\n🔮 {pred}\n\nDost ko wish bhejne ke liye uske message par reply karke /newyear likho!"
    else:
        cap = f"🎆 {user.first_name} ki taraf se {name} ko Happy New Year {YEAR_NEW}! 🎆\n🔮 {pred}"
    if buf:
        await msg.reply_photo(photo=buf, caption=cap)
    else:
        await msg.reply_text(cap)
    day = common.today()
    if _in_window() and store.data["rewarded"].get(str(user.id)) != day:
        store.data["rewarded"][str(user.id)] = day
        economy.add_coins(user.id, 20, "newyear")
        store.touch()
        await msg.reply_text("🎁 New Year bonus: +20 🪙 (roz ek baar)")


async def wrapped_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    if not user or not msg or common.on_cooldown(f"wr{user.id}", 40):
        return
    import analytics
    import database
    common.remember(user)
    hist = [e for e in database.get_user_history(user.id) if isinstance(e, dict) and str(e.get("date", "")).startswith(str(YEAR_OLD))]
    if not hist:
        return await msg.reply_text(f"📊 {YEAR_OLD} me aapka koi mood check-in nahi mila. Is saal se shuru karo — bot me /start dabao! 🌸")
    moods = Counter(e.get("mood", "?") for e in hist)
    fav = moods.most_common(1)[0][0].replace("_", " ").title()
    days = len({e["date"] for e in hist})
    try:
        best = analytics.best_streak(hist)
    except Exception:
        best = 0
    w = economy.wallet(user.id)
    name = user.full_name or user.first_name or "Dost"
    avatar = await _avatar(context.bot, user.id)
    buf = await cards.render(cards2.birthday_card, name, avatar, f"{len(hist)} MOODS",
                             f"Fav mood: {fav}  •  {days} din active  •  Best streak: {best}",
                             f"{YEAR_OLD} WRAPPED  •  {w['coins']:,} coins", "ny27")
    cap = (f"📊 {name} ka {YEAR_OLD} Wrapped\n🎭 {len(hist)} check-ins • {days} active din\n💖 Favourite: {fav}\n🔥 Best streak: {best} din\n\n"
           "Apna Wrapped dekhna hai? Bot me /wrapped likho!")
    if buf:
        await msg.reply_photo(photo=buf, caption=cap)
    else:
        await msg.reply_text(cap)


async def match2027_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    target = common.reply_target(update)
    if not user or not msg:
        return
    if not target or target.is_bot or target.id == user.id:
        return await msg.reply_text("💘 Dost ke message par reply karke /match2027 likho.")
    if common.on_cooldown(f"m27{user.id}", 20):
        return
    common.remember(user)
    common.remember(target)
    key = f"27-{min(user.id, target.id)}-{max(user.id, target.id)}"
    h = int(hashlib.sha256(key.encode()).hexdigest(), 16)
    pct = 55 + h % 46
    lines = ["2027 me aap dono ki trip pakki hai ✈️", "Is saal ek inside joke legendary banega 😂", "Ek dusre ke bure waqt me kaam aaoge 🤝",
             "Late-night baatein double hongi 🌙", "Party ka plan har mahine banega 🎉"]
    pred = lines[(h >> 8) % len(lines)]
    a, b = (user.first_name or "A")[:14], (target.first_name or "B")[:14]
    buf = await cards.render(cards2.birthday_card, f"{a} ❤ {b}", None, f"{pct}%", pred, f"DOSTI {YEAR_NEW} COMPATIBILITY", "ny27")
    cap = f"💞 {a} × {b} — {YEAR_NEW} compatibility: {pct}%\n🔮 {pred}"
    if buf:
        await msg.reply_photo(photo=buf, caption=cap)
    else:
        await msg.reply_text(cap)


# ------------------------------------------------------------------ midnight wish

async def broadcast_wish(bot) -> tuple[int, int]:
    """Send the New Year wish to all active users and groups. Returns (ok, failed)."""
    import database
    import scheduler
    text = (f"🎆 HAPPY NEW YEAR {YEAR_NEW}! 🎆\n\nNaya saal, nayi khushiyan! 🌸\n"
            "Aapke liye bot ki taraf se 🎁 +50 🪙 (aaj ke liye)\n\n"
            "✨ /newyear — apna wish card\n📊 /wrapped — aapka 2026 Wrapped\n💞 /match2027 — dost ke saath 2027 compatibility")
    ids = []
    for u in database.get_all_registered_users(active_only=True):
        try:
            ids.append(int(u.get("user_id")))
        except (TypeError, ValueError):
            pass
    try:
        ids += [int(g.get("chat_id")) for g in database.get_all_registered_groups() if g.get("chat_id")]
    except Exception:
        pass
    ok = bad = 0
    import asyncio
    for cid in dict.fromkeys(ids):
        try:
            await bot.send_message(cid, text)
            if cid > 0:
                economy.add_coins(cid, 50, "newyear_midnight")
            ok += 1
        except TelegramError:
            bad += 1
        except Exception:
            bad += 1
        await asyncio.sleep(0.05)
    return ok, bad


async def _midnight_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    if store.data["sent"]:
        return
    store.data["sent"] = True
    store.touch()
    ok, bad = await broadcast_wish(context.bot)
    for oid in config.OWNER_IDS:
        try:
            await context.bot.send_message(oid, f"🎆 New Year wish bheji: {ok} ok, {bad} failed.")
        except TelegramError:
            pass


async def newyearcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Owner: force-send the wish now (agar bot midnight par band tha)."""
    if not update.effective_user or not config.is_owner(update.effective_user.id):
        return
    if store.data["sent"] and "force" not in [a.lower() for a in (context.args or [])]:
        return await update.effective_message.reply_text("Wish pehle hi ja chuki hai. Dobara bhejni hai to /newyearcast force")
    store.data["sent"] = True
    store.touch()
    ok, bad = await broadcast_wish(context.bot)
    await update.effective_message.reply_text(f"🎆 Bheji: {ok} ok, {bad} failed.")


def register_handlers(application: Application) -> None:
    application.add_handler(CommandHandler(["newyear", "wish2027"], newyear_command))
    application.add_handler(CommandHandler("wrapped", wrapped_command))
    application.add_handler(CommandHandler("match2027", match2027_command))
    application.add_handler(CommandHandler("newyearcast", newyearcast_command))
    if application.job_queue:
        target = _dt.datetime(2027, 1, 1, 0, 0, 0, tzinfo=config.TIMEZONE)
        if common.now() < target and not store.data["sent"]:
            application.job_queue.run_once(_midnight_job, when=target, name="newyear_midnight")
