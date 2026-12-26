"""Couples, Best Friends and compatibility cards.

/propose (reply)  ask someone to be your couple     /breakup   end it (with a joke)
/bff (reply)      become best friends (max 5)       /unbff (reply)
/couple           your couple card                  /bffs      your best friends
/match (reply)    compatibility card for any two people
Anniversaries (30/50/100/200/300 days, every year) are announced automatically at 9 AM IST.
"""
from __future__ import annotations

import hashlib
import time as _time
import uuid
from datetime import date, datetime, time as dtime

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import TelegramError
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

import cards
import common
import config
from common import JsonStore, header
from text_entities import EntityText

store = JsonStore("couples.json")
store.data.setdefault("pairs", {})
store.data.setdefault("cool", {})
PENDING: dict[str, dict] = {}
PENDING_TTL = 15 * 60
MAX_BFF = 5
MILESTONES = (30, 50, 100, 150, 200, 250, 300)
ACCEPT_REWARD, MILESTONE_REWARD = 50, 100


# ------------------------------------------------------------------ data helpers

def _key(a: int, b: int) -> str:
    return f"{min(a, b)}:{max(a, b)}"


def pairs_of(uid, kind: str | None = None) -> list[dict]:
    out = []
    for pair in store.data["pairs"].values():
        if uid in (pair["a"], pair["b"]) and (kind is None or pair["type"] == kind):
            out.append(pair)
    return out


def partners_of(uid, kind: str) -> list[int]:
    return [p["b"] if p["a"] == uid else p["a"] for p in pairs_of(uid, kind)]


def partner_of(uid, kind: str = "couple") -> int | None:
    found = partners_of(uid, kind)
    return found[0] if found else None


def love_percent(a: int, b: int) -> int:
    """Stable 'destiny' score for a pair (same every time)."""
    h = int(hashlib.sha256(f"{min(a, b)}-{max(a, b)}".encode()).hexdigest()[:8], 16)
    return 55 + h % 46  # 55..100


def _days(pair: dict) -> int:
    return (common.now().date() - date.fromisoformat(pair["since"])).days


async def _avatar(bot, uid) -> bytes | None:
    try:
        import welcome_engine
        return await welcome_engine._fetch_avatar(bot, uid)
    except Exception:
        return None


def _markup(rows: list[list[tuple[str, str]]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton(t, callback_data=d) for t, d in row] for row in rows])


async def _send_card(bot, chat_id: int, buf, et: EntityText, markup=None, reply_to=None) -> None:
    try:
        if buf is not None:
            await bot.send_photo(chat_id, photo=buf, caption=et.text, caption_entities=et.entities,
                                 reply_markup=markup, reply_to_message_id=reply_to, allow_sending_without_reply=True)
            return
    except TelegramError as exc:
        print("couples: photo send failed:", exc)
    await bot.send_message(chat_id, et.text, entities=et.entities, reply_markup=markup,
                           reply_to_message_id=reply_to, allow_sending_without_reply=True)


# ------------------------------------------------------------------ propose / accept

async def request_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, user = update.effective_message, update.effective_user
    if not msg or not user:
        return
    kind = "bff" if common.command_name(update) == "bff" else "couple"
    target = common.reply_target(update)
    if not target:
        await msg.reply_text(f"{'🫶' if kind == 'bff' else '💞'} Jise bolna hai uske message par reply karke /{'bff' if kind == 'bff' else 'propose'} likho.")
        return
    if target.is_bot or target.id == user.id:
        await msg.reply_text("😄 Ye kaam kisi aur insaan ke saath karo!" if target.id != user.id else "🥺 Khud se? Pehle khud se pyaar karo, phir kisi aur se (/heart)!")
        return
    common.remember(user)
    common.remember(target)
    if _key(user.id, target.id) in store.data["pairs"]:
        await msg.reply_text("💫 Aap dono pehle se hi ek-dusre se jude ho!")
        return
    if kind == "couple":
        until = float(store.data["cool"].get(str(user.id), 0))
        if until > _time.time():
            await msg.reply_text("💔 Abhi breakup ke baad thoda time lo (24 ghante), phir naya propose karna.")
            return
        for uid, who in ((user.id, "Aap"), (target.id, "Wo")):
            if partner_of(uid):
                await msg.reply_text(f"💍 {who} pehle se committed ho! Pehle /breakup karna padega 😅")
                return
    elif any(len(partners_of(uid, "bff")) >= MAX_BFF for uid in (user.id, target.id)):
        await msg.reply_text(f"🫶 Ek insaan ke max {MAX_BFF} BFFs ho sakte hain.")
        return
    now_t = _time.time()
    for pid in [p for p, v in PENDING.items() if v["exp"] < now_t]:
        PENDING.pop(pid, None)
    if any(v["from"] == user.id and v["to"] == target.id and v["kind"] == kind for v in PENDING.values()):
        await msg.reply_text("⏳ Request pehle se bheji hui hai, jawab ka intezaar karo.")
        return
    pid = uuid.uuid4().hex[:8]
    PENDING[pid] = {"from": user.id, "to": target.id, "kind": kind, "chat": msg.chat_id,
                    "exp": now_t + PENDING_TTL, "from_user": user, "to_user": target}
    et = EntityText().add("💌 " if kind == "couple" else "🫶 ").mention(target)
    if kind == "couple":
        et.add(", ").mention(user).add(" aapko apna couple banana chahta/chahti hai! 💞\n\nKya aap ye propose accept karte ho?")
    else:
        et.add(", ").mention(user).add(" aapse Best Friend banna chahta/chahti hai! 🫶\n\nKya aap BFF banoge?")
    await msg.reply_text(et.text, entities=et.entities, reply_markup=_markup(
        [[("✅ Accept", f"cp|y|{pid}"), ("❌ Decline", f"cp|n|{pid}")]]))


async def answer_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query, user = update.callback_query, update.effective_user
    parts = (query.data or "").split("|")
    if len(parts) < 3:
        return await query.answer()
    action, pid = parts[1], parts[2]
    if action in ("bx",):
        return await _breakup_callback(update, context, pid)
    req = PENDING.get(pid)
    if not req or req["exp"] < _time.time():
        PENDING.pop(pid, None)
        await query.answer("Ye request expire ho gayi.", show_alert=True)
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except TelegramError:
            pass
        return
    if user.id != req["to"]:
        if action == "n" and user.id == req["from"]:
            PENDING.pop(pid, None)
            await query.answer("Request wapas le li.")
            await query.edit_message_text("↩️ Request cancel kar di gayi.")
            return
        return await query.answer("Ye button sirf jise request gayi hai wahi dabaa sakta hai.", show_alert=True)
    PENDING.pop(pid, None)
    a, b, kind = req["from_user"], req["to_user"], req["kind"]
    if action == "n":
        et = EntityText().add("💔 ").mention(b).add(" ne request decline kar di. Koi baat nahi, dosti bani rahe! 🌸")
        await query.answer("Declined")
        await query.edit_message_text(et.text, entities=et.entities)
        return
    # re-validate (state may have changed while the request was open)
    if _key(a.id, b.id) in store.data["pairs"] or (kind == "couple" and (partner_of(a.id) or partner_of(b.id))):
        await query.answer("Ab ye possible nahi hai.", show_alert=True)
        return await query.edit_message_text("⚠️ Situation badal gayi, request cancel.")
    store.data["pairs"][_key(a.id, b.id)] = {
        "type": kind, "a": a.id, "b": b.id, "since": common.today(), "chat": req["chat"], "done": []}
    store.touch()
    try:
        import economy
        economy.add_coins(a.id, ACCEPT_REWARD, "couple")
        economy.add_coins(b.id, ACCEPT_REWARD, "couple")
    except Exception:
        pass
    await query.answer("Congratulations! 🎉")
    et = EntityText().add("🎉💞 " if kind == "couple" else "🎉🫶 ").mention(a).add(" aur ").mention(b)
    et.add(" ab " + ("couple hain! Bahut bahut mubarak! 💍\n" if kind == "couple" else "Best Friends hain! 🫶\n"))
    et.add(f"🪙 Dono ko +{ACCEPT_REWARD} coins gift\n\n/couple se apna card dekho • /match se compatibility")
    await query.edit_message_text(et.text, entities=et.entities)
    try:
        import badges
        for u in (a, b):
            await badges.announce_new(context, req["chat"], u)
    except Exception:
        pass


# ------------------------------------------------------------------ cards

async def couple_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, user = update.effective_message, update.effective_user
    if not msg or not user:
        return
    subject = common.reply_target(update) or user
    mine = pairs_of(subject.id, "couple")
    if not mine:
        who = "Aap abhi single ho" if subject.id == user.id else "Ye abhi single hain"
        await msg.reply_text(f"💫 {who}! Kisi ke message par reply karke /propose bhejo 💌")
        return
    pair = mine[0]
    me, other = (pair["a"], pair["b"]) if pair["a"] == subject.id else (pair["b"], pair["a"])
    days = _days(pair)
    pct = love_percent(me, other)
    nxt = next((m for m in MILESTONES if m > days), None) or ((days // 365 + 1) * 365)
    since = date.fromisoformat(pair["since"])
    lines = [f"Since {since.strftime('%d %b %Y')}", f"Next milestone: {nxt} din ({nxt - days} baaki)"]
    avs = [await _avatar(context.bot, me), await _avatar(context.bot, other)]
    buf = await cards.render(cards.pair_card, "Couple", common.name_of(me), common.name_of(other), avs[0], avs[1],
                             f"{pct}%", f"Together {days} din", lines, "rose")
    et = EntityText().add(header("💞", "COUPLE CARD")).add(f"{common.name_of(me)} 💗 {common.name_of(other)}\n"
                                                           f"📆 {days} din saath • 💘 Love {pct}%")
    await _send_card(context.bot, msg.chat_id, buf, et, reply_to=msg.message_id)


async def bffs_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    rows = pairs_of(user.id, "bff")
    lines = [header("🫶", "YOUR BEST FRIENDS")]
    for pair in rows:
        other = pair["b"] if pair["a"] == user.id else pair["a"]
        lines.append(f"🫶 {common.name_of(other)} — {_days(pair)} din")
    if not rows:
        lines.append("Abhi koi BFF nahi. Kisi ke message par reply karke /bff bhejo!")
    await msg.reply_text("\n".join(lines))


async def unbff_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    target = common.reply_target(update)
    pair = store.data["pairs"].get(_key(user.id, target.id)) if target else None
    if not pair or pair["type"] != "bff":
        await msg.reply_text("Jis BFF ko hataana hai uske message par reply karke /unbff likho.")
        return
    store.data["pairs"].pop(_key(user.id, target.id))
    store.touch()
    await msg.reply_text("🌧️ BFF link khatam. Dosti ka rishta dil se rehta hai 🌸")


async def match_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, user = update.effective_message, update.effective_user
    target = common.reply_target(update)
    if not msg or not user:
        return
    if not target or target.is_bot or target.id == user.id:
        await msg.reply_text("💘 Kisi dost ke message par reply karke /match likho.")
        return
    if common.on_cooldown(f"match{user.id}", 8):
        return
    common.remember(user)
    common.remember(target)
    pct = 40 + int(hashlib.sha256(f"m{min(user.id, target.id)}-{max(user.id, target.id)}".encode()).hexdigest()[:6], 16) % 41
    notes = []
    try:
        import social_actions
        streak = max((b for o, c, b in social_actions.friend_streaks(user.id) if o == target.id), default=0)
        if streak:
            pct += min(15, streak * 2)
            notes.append(f"Friend streak best: {streak} din")
    except Exception:
        pass
    try:
        import analytics
        import database

        def fav(uid):
            return analytics.favorite_mood(database.get_user_history(uid))
        fa, fb = fav(user.id), fav(target.id)
        if fa and fa == fb:
            pct += 5
            notes.append(f"Dono ka favourite mood: {fa}")
    except Exception:
        pass
    if _key(user.id, target.id) in store.data["pairs"]:
        pct += 5
        notes.append("Already connected!")
    pct = min(100, pct)
    verdict = ("Made for each other!" if pct >= 90 else "Bahut pyaara bond!" if pct >= 75
               else "Dosti pakki hai" if pct >= 55 else "Thoda time aur, pyaar badhega")
    avs = [await _avatar(context.bot, user.id), await _avatar(context.bot, target.id)]
    buf = await cards.render(cards.pair_card, "Match", user.full_name, target.full_name, avs[0], avs[1],
                             f"{pct}%", verdict, notes[:2] or ["Zyada /hug-/heart bhejo, score badhega"], "violet")
    et = EntityText().add("💘 ").mention(user).add(" × ").mention(target).add(f"\nCompatibility: {pct}% — {verdict}")
    markup = InlineKeyboardMarkup([[InlineKeyboardButton("💘 Mera bhi banao", url=common.deep_link(context.bot.username, "try_match"))]])
    await _send_card(context.bot, msg.chat_id, buf, et, markup, msg.message_id)


# ------------------------------------------------------------------ breakup

async def breakup_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    pair = (pairs_of(user.id, "couple") or [None])[0]
    if not pair:
        await msg.reply_text("😅 Aap to already single ho! Breakup kisse karoge?")
        return
    other = pair["b"] if pair["a"] == user.id else pair["a"]
    pid = uuid.uuid4().hex[:8]
    PENDING[pid] = {"bx": user.id, "other": other, "exp": _time.time() + 300}
    await msg.reply_text(
        f"💔 Sach me {common.name_of(other)} se breakup karna hai?\n{_days(pair)} din ka saath hai...",
        reply_markup=_markup([[("💔 Haan, breakup", f"cp|bx|{pid}y"), ("💞 Nahi, rehne do", f"cp|bx|{pid}n")]]))


async def _breakup_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, token: str) -> None:
    query, user = update.callback_query, update.effective_user
    pid, answer = token[:-1], token[-1:]
    req = PENDING.get(pid)
    if not req or user.id != req.get("bx"):
        return await query.answer("Ye sirf breakup karne wala dabaa sakta hai.", show_alert=True)
    PENDING.pop(pid, None)
    if answer != "y":
        await query.answer("Phew 😮‍💨")
        return await query.edit_message_text("💞 Breakup cancel! Pyaar jeet gaya.")
    store.data["pairs"].pop(_key(user.id, req["other"]), None)
    store.data["cool"][str(user.id)] = _time.time() + 24 * 3600
    store.touch()
    await query.answer("Done")
    jokes = ["Ab dono single ho. Chai pe milo, dukh baant lo ☕", "Heart toota, par WiFi nahi toota 📶",
             "Single life: 100 din se kam nahi, par ice-cream unlimited 🍦", "Ab chocolate khud hi khani padegi 🍫"]
    import random
    await query.edit_message_text(f"💔 Breakup ho gaya.\n\n{random.choice(jokes)}")


# ------------------------------------------------------------------ anniversaries

async def anniversary_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    for pair in list(store.data["pairs"].values()):
        try:
            days = _days(pair)
            hit = days in MILESTONES or (days > 0 and days % 365 == 0)
            tag = f"d{days}"
            if not hit or tag in pair.setdefault("done", []):
                continue
            pair["done"].append(tag)
            store.touch()
            years = days // 365
            when = f"{years} saal" if days % 365 == 0 else f"{days} din"
            kind = "couple" if pair["type"] == "couple" else "BFF"
            et = EntityText().add(f"🎉 {'💞' if pair['type'] == 'couple' else '🫶'} ANNIVERSARY!\n")
            et.add(f"{common.name_of(pair['a'])} & {common.name_of(pair['b'])} ko {kind} bane {when} ho gaye! 🥳")
            try:
                import economy
                for uid in (pair["a"], pair["b"]):
                    economy.add_coins(uid, MILESTONE_REWARD, "anniversary")
                et.add(f"\n🪙 Dono ko +{MILESTONE_REWARD} coins")
            except Exception:
                pass
            sent = False
            if pair.get("chat", 0) < 0:
                try:
                    await context.bot.send_message(pair["chat"], et.text, entities=et.entities)
                    sent = True
                except TelegramError:
                    pass
            if not sent:
                for uid in (pair["a"], pair["b"]):
                    try:
                        await context.bot.send_message(uid, et.text, entities=et.entities)
                    except TelegramError:
                        pass
        except Exception as exc:
            print("couples: anniversary error:", exc)


def register_handlers(application: Application) -> None:
    application.add_handler(CommandHandler(["propose", "bff"], request_command))
    application.add_handler(CommandHandler("couple", couple_command))
    application.add_handler(CommandHandler("bffs", bffs_command))
    application.add_handler(CommandHandler("unbff", unbff_command))
    application.add_handler(CommandHandler("match", match_command))
    application.add_handler(CommandHandler("breakup", breakup_command))
    application.add_handler(CallbackQueryHandler(answer_callback, pattern=r"^cp\|"))
    if application.job_queue is not None:
        application.job_queue.run_daily(anniversary_job, time=dtime(9, 0, tzinfo=config.TIMEZONE),
                                        name="moodbloom_anniversaries")
