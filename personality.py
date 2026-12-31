"""/personality — 5 sawal, phir 'tum kaunsa character ho' card (story me share karne layak)."""
from __future__ import annotations

from collections import Counter

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

import cards
import cards2
import common
import economy

CHARS = {
    "fox": ("🦊 SHARARATI FOX", "Tez dimaag, masti ka baadshah", "rose"),
    "cat": ("🐱 COOL CAT", "Apni duniya, apne rules", "indigo"),
    "lion": ("🦁 LEADER LION", "Born leader, sabki awaaz", "gold"),
    "panda": ("🐼 CHILL PANDA", "Tension free, bas vibe", "aqua"),
    "unicorn": ("🦄 DREAMY UNICORN", "Sapno aur rang ki duniya", "violet"),
    "wolf": ("🐺 LOYAL WOLF", "Dosti ke liye kuch bhi", "legend"),
}
QUESTIONS = [
    ("Weekend par aap kya karoge?", [("Dosto ke saath bahar masti", "fox"), ("Ghar me akele chill", "cat"),
                                      ("Kuch plan organize karna", "lion"), ("Bas so jaana 😴", "panda")]),
    ("Aapki sabse badi taakat?", [("Imagination", "unicorn"), ("Wafadari", "wolf"), ("Leadership", "lion"), ("Hasi-mazaak", "fox")]),
    ("Group chat me aap kaun ho?", [("Memes bhejne wala", "fox"), ("Chup, par sab padhta", "cat"), ("Admin type", "lion"), ("Voice note wala", "wolf")]),
    ("Pasandida time?", [("Raat 2 baje 🌙", "unicorn"), ("Subah ki chai ☕", "panda"), ("Shaam ko dosto ke saath", "wolf"), ("Jab sab free ho", "cat")]),
    ("Life ka motto?", [("Jo hoga dekha jayega", "panda"), ("Sapne bade rakho", "unicorn"), ("Aage badho, lead karo", "lion"), ("Apne logon ke saath raho", "wolf")]),
]


def _markup(uid: int, q: int) -> InlineKeyboardMarkup:
    opts = QUESTIONS[q][1]
    return InlineKeyboardMarkup([[InlineKeyboardButton(t, callback_data=f"pq|{uid}|{q}|{i}")] for i, (t, _) in enumerate(opts)])


async def personality_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    if not user or not msg:
        return
    context.user_data["pq"] = []
    await msg.reply_text(f"🎭 Tum kaunsa character ho? (1/{len(QUESTIONS)})\n\n{QUESTIONS[0][0]}", reply_markup=_markup(user.id, 0))


async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q, user = update.callback_query, update.effective_user
    parts = (q.data or "").split("|")
    if len(parts) != 4 or not all(p.lstrip("-").isdigit() for p in parts[1:]):
        return await q.answer()
    owner, idx, opt = int(parts[1]), int(parts[2]), int(parts[3])
    if user.id != owner:
        return await q.answer("Ye quiz kisi aur ka hai — apna /personality chalao 😄", show_alert=True)
    answers = context.user_data.setdefault("pq", [])
    if idx != len(answers) or idx >= len(QUESTIONS) or opt >= len(QUESTIONS[idx][1]):
        return await q.answer("Ye sawal purana hai. /personality se dobara shuru karo.", show_alert=True)
    answers.append(QUESTIONS[idx][1][opt][1])
    await q.answer()
    if len(answers) < len(QUESTIONS):
        n = len(answers)
        return await q.edit_message_text(f"🎭 Tum kaunsa character ho? ({n + 1}/{len(QUESTIONS)})\n\n{QUESTIONS[n][0]}",
                                         reply_markup=_markup(user.id, n))
    key = Counter(answers).most_common(1)[0][0]
    context.user_data["pq"] = []
    title, trait, theme = CHARS[key]
    common.remember(user)
    name = user.full_name or user.first_name or "Dost"
    avatar = None
    try:
        import welcome_engine
        avatar = await welcome_engine._fetch_avatar(context.bot, user.id)
    except Exception:
        pass
    plain = title.split(" ", 1)[1] if " " in title else title
    buf = await cards.render(cards2.birthday_card, name, avatar, plain, trait, "Tum kaunsa character ho? Bot me /personality", theme)
    cap = f"🎭 {name} = {title}\n{trait}\n\nDost ko tag karo aur pucho unka character kya hai! 👉 /personality"
    try:
        await q.message.delete()
    except Exception:
        pass
    if buf:
        await context.bot.send_photo(q.message.chat_id, photo=buf, caption=cap)
    else:
        await context.bot.send_message(q.message.chat_id, cap)
    day = common.today()
    w = economy.wallet(user.id)
    if w.get("pq_day") != day:
        w["pq_day"] = day
        economy.add_coins(user.id, 15, "personality")
        await context.bot.send_message(q.message.chat_id, "🎁 +15 🪙 (roz ek baar)")


def register_handlers(application: Application) -> None:
    application.add_handler(CommandHandler(["personality", "character"], personality_command))
    application.add_handler(CallbackQueryHandler(callback, pattern=r"^pq\|"))
