"""MoodBloom group extras: /chatrank, /grouphelp and /mycharacter.

All output is plain text (no parse_mode) so odd member names can never break a message.
"""
from __future__ import annotations

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import BadRequest
from telegram.ext import CallbackQueryHandler, CommandHandler, ContextTypes

import group_analytics

PERIODS = (("today", "Today"), ("week", "Week"), ("month", "Month"), ("all", "All time"))
PERIOD_LABELS = {"today": "Today", "week": "This week", "month": "This month", "all": "All time"}
HEAD = "━━━━━━━━━━━━━━━━━━━━"

GROUP_HELP = (
    "📖 MOODBLOOM GROUP GUIDE\n"
    f"{HEAD}\n\n"
    "🌸 EVERYONE\n"
    "• /group — group dashboard\n"
    "• /chatrank — who is most active (today / week / month / all)\n"
    "• /groupmood • /groupfun • /groupquestion\n"
    "• /mystery — Mystery Club (first correct answer wins)\n"
    "• /garden — shared group garden\n"
    "• /character — your Character ID card\n"
    "• /remindme 18:30 | text — reminder for yourself\n"
    "• /remindto 18:30 | text — reply to someone to remind them\n"
    "• /myid — show Telegram IDs\n\n"
    "💞 FUN (kisi ke message par reply karke)\n"
    "• /hug /kiss /heart /gift /chocolate /surprise /teddy\n"
    "• /rose /cake /coffee /pat /cuddle /highfive /tickle\n"
    "• /slap /punch (mazaak) • /fun — poori list\n\n"
    "🛡️ ADMINS\n"
    "• /welcome — Welcome & Goodbye Studio (card on/off, previews)\n"
    "• /setwelcome • /setgoodbye • /resetwelcome\n"
    "• /reminders — group reminders\n"
    "• /groupbirthday — group birthdays\n"
    "• /gardenon • /gardenoff\n"
    "• /dailymsgs — morning/afternoon/night messages ON/OFF\n\n"
    "💡 Tip: make MoodBloom an admin so join/leave cards always work."
)
try:
    import menu_v7
    GROUP_HELP = GROUP_HELP.replace("🛡️ ADMINS\n", menu_v7.GROUP_GUIDE_V7 + "🛡️ ADMINS\n", 1)
except Exception:
    pass


def _btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text, callback_data=data)


def _is_group(update: Update) -> bool:
    chat = update.effective_chat
    return bool(chat and chat.type in ("group", "supergroup"))


def _name(member: dict) -> str:
    return str(member.get("first_name") or (f"@{member['username']}" if member.get("username") else None)
               or f"Member {member.get('user_id')}")


def _bar(value: int, top: int, width: int = 10) -> str:
    filled = max(1 if value else 0, int(width * value / top)) if top else 0
    return "▰" * filled + "▱" * (width - filled)


def rank_text(chat_id: int, period: str, viewer_id: int | None = None, limit: int = 10) -> str:
    period = period if period in PERIOD_LABELS else "week"
    members = [m for m in group_analytics.get_top_members(chat_id, limit=limit, period=period) if m.get("messages", 0) > 0]
    lines = [f"🏆 CHAT RANK — {PERIOD_LABELS[period]}", HEAD, ""]
    if not members:
        lines.append("Is period mein abhi koi activity record nahi hui. Baat-cheet shuru karo! 💬")
    else:
        medals = ["🥇", "🥈", "🥉"]
        top = members[0]["messages"]
        total = sum(m["messages"] for m in members)
        for index, member in enumerate(members, start=1):
            badge = medals[index - 1] if index <= 3 else f"{index}."
            share = member["messages"] * 100 / total if total else 0
            lines.append(f"{badge} {_name(member)}")
            lines.append(f"    {_bar(member['messages'], top)}  💬 {member['messages']:,} • {share:.0f}%")
    if viewer_id is not None:
        mine = group_analytics.get_member_rank(chat_id, viewer_id, period)
        lines.append("")
        if mine.get("rank"):
            lines.append(f"👤 Aapki rank: #{mine['rank']} of {mine['total_members']} • 💬 {mine['messages']:,}")
        else:
            lines.append("👤 Aap abhi is period ke ranking mein nahi ho — kuch likho aur aa jao! ✨")
    lines += ["", "Ranking MoodBloom ke record kiye gaye messages par based hai."]
    return "\n".join(lines)


def rank_keyboard(period: str) -> InlineKeyboardMarkup:
    row = [_btn(("• " if key == period else "") + label, f"gr|rank|{key}") for key, label in PERIODS]
    return InlineKeyboardMarkup([
        row[:2], row[2:],
        [_btn("🔄 Refresh", f"gr|rank|{period}"), _btn("👥 Group", "menu_group")],
    ])


async def _respond(update: Update, text: str, keyboard: InlineKeyboardMarkup | None) -> None:
    query = update.callback_query
    if query:
        try:
            await query.edit_message_text(text, reply_markup=keyboard)
            return
        except BadRequest as exc:
            if "not modified" in str(exc).lower():
                return
        if query.message:
            await query.message.reply_text(text, reply_markup=keyboard)
        return
    if update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=keyboard)


async def chatrank_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_group(update):
        if update.effective_message:
            await update.effective_message.reply_text("🏆 Chat Rank group feature hai. Mujhe group mein add karke /chatrank use karo.")
        return
    period = (context.args[0].lower() if context.args else "week")
    period = {"daily": "today", "weekly": "week", "monthly": "month", "alltime": "all"}.get(period, period)
    if period not in PERIOD_LABELS:
        period = "week"
    user = update.effective_user
    await _respond(update, rank_text(update.effective_chat.id, period, user.id if user else None), rank_keyboard(period))


async def grouphelp_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _respond(update, GROUP_HELP, InlineKeyboardMarkup([[_btn("🏆 Chat Rank", "gr|rank|week"), _btn("👥 Group", "menu_group")]]))


async def gr_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    parts = (query.data or "").split("|")
    await query.answer()
    if len(parts) >= 2 and parts[1] == "help":
        return await grouphelp_command(update, context)
    if len(parts) >= 3 and parts[1] == "rank":
        if not _is_group(update):
            await query.answer("Ye group feature hai.", show_alert=True)
            return
        period = parts[2] if parts[2] in PERIOD_LABELS else "week"
        user = update.effective_user
        return await _respond(update, rank_text(update.effective_chat.id, period, user.id if user else None), rank_keyboard(period))


async def mycharacter_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Private mood-based reflection card (the Character ID image is /character)."""
    message, user, chat = update.effective_message, update.effective_user, update.effective_chat
    if not message or not user:
        return
    if chat and chat.type != "private":
        await message.reply_text("🔒 Mood character card private hai. Mujhe DM mein /mycharacter bhejo. Character ID card ke liye /character use karo.")
        return
    import character_card
    card = character_card.build_character_card(user.id)
    text = character_card.format_card(card, user.first_name or "Bloom")
    try:
        await message.reply_text(text, parse_mode="Markdown")
    except BadRequest:
        await message.reply_text(text.replace("*", "").replace("_", ""))


def register_group_extras(application) -> None:
    application.add_handler(CommandHandler(["chatrank", "rank"], chatrank_command))
    application.add_handler(CommandHandler("grouphelp", grouphelp_command))
    application.add_handler(CommandHandler("mycharacter", mycharacter_command))
    application.add_handler(CallbackQueryHandler(gr_callback, pattern=r"^gr\|"))
