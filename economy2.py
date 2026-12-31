"""Coin sinks & info: /co (kisi ke coins), /bounty, /lottery, invite contest board."""
from __future__ import annotations

import datetime as _dt
import random

from telegram import Update
from telegram.error import TelegramError
from telegram.ext import Application, CommandHandler, ContextTypes

import common
import config
import economy
from common import JsonStore, header
from text_entities import EntityText

store = JsonStore("economy2.json")
for _k, _v in (("bounty", {}), ("lottery", {"pot": 0, "tickets": {}, "chats": [], "last": ""}), ("prize_done", False)):
    store.data.setdefault(_k, _v)

BOUNTY_MIN, BOUNTY_MAX, BOUNTY_FEE = 200, 5000, 0.10
TICKET_PRICE, MAX_TICKETS, LOTTERY_CUT = 100, 10, 0.10
DRAW_HOUR = 21


# ------------------------------------------------------------------ /co

async def co_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    if not user or not msg:
        return
    target = common.reply_target(update)
    if target and target.is_bot:
        return await msg.reply_text("🤖 Bots ke paas coins nahi hote 😄")
    who = target or user
    common.remember(user)
    common.remember(who)
    w = economy.wallet(who.id)
    et = EntityText().add("💰 ").mention(who).add(f" ke paas {w['coins']:,} 🪙 hain")
    if economy.protected_left(who.id):
        et.add(f"\n🛡️ Protected ({economy._fmt_left(economy.protected_left(who.id))})")
    bounty = sum(b["amt"] for b in store.data["bounty"].get(str(who.id), []))
    if bounty:
        et.add(f"\n🎯 Sir par inaam: {bounty:,} 🪙")
    await msg.reply_text(et.text, entities=et.entities)


# ------------------------------------------------------------------ /bounty

def claim_bounty(thief_id: int, victim_id: int) -> int:
    """Called after a successful /steal: pays out every bounty on the victim."""
    entries = store.data["bounty"].pop(str(victim_id), [])
    total = sum(b["amt"] for b in entries if b.get("by") != thief_id)
    refund = sum(b["amt"] for b in entries if b.get("by") == thief_id)  # apne hi bounty ka inaam nahi milta
    for b in entries:
        if b.get("by") == thief_id:
            economy.add_coins(b["by"], b["amt"], "bounty_refund")
    store.touch()
    if total:
        economy.add_coins(thief_id, total, "bounty")
    return total


async def bounty_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    if not user or not msg:
        return
    target = common.reply_target(update)
    amount = common.parse_amount(" ".join(context.args or []))
    if not target or not amount:
        rows = sorted(((uid, sum(b["amt"] for b in lst)) for uid, lst in store.data["bounty"].items() if lst),
                      key=lambda r: r[1], reverse=True)[:8]
        lines = [header("🎯", "BOUNTY BOARD")]
        lines += [f"🎯 {common.name_of(uid)} — {amt:,} 🪙" for uid, amt in rows] or ["Abhi kisi ke sir par inaam nahi."]
        lines.append(f"\nInaam rakhne ke liye reply karke likho: /bounty {BOUNTY_MIN}\n"
                     "Jo is user se /steal me coins chura le, use ye inaam bhi mil jaata hai.")
        return await msg.reply_text("\n".join(lines))
    if target.is_bot or target.id == user.id:
        return await msg.reply_text("😄 Ye nahi ho sakta.")
    if amount < BOUNTY_MIN or amount > BOUNTY_MAX:
        return await msg.reply_text(f"Inaam {BOUNTY_MIN} se {BOUNTY_MAX} 🪙 ke beech rakho.")
    if common.on_cooldown(f"bounty{user.id}", 20):
        return
    fee = int(amount * BOUNTY_FEE)
    async with common.user_lock(user.id):
        if not economy.spend(user.id, amount + fee):
            return await msg.reply_text(f"❌ Itne coins nahi. Chahiye {amount + fee:,} ({BOUNTY_FEE:.0%} fee ke saath).")
        store.data["bounty"].setdefault(str(target.id), []).append({"amt": amount, "by": user.id, "d": common.today()})
        store.touch()
    common.remember(user)
    common.remember(target)
    et = EntityText().add("🎯 ").mention(user).add(f" ne ").mention(target).add(f" ke sir par {amount:,} 🪙 ka inaam rakha!")
    await msg.reply_text(et.text, entities=et.entities)


# ------------------------------------------------------------------ /lottery

def _lot() -> dict:
    return store.data["lottery"]


def _my_tickets(uid) -> int:
    return int(_lot()["tickets"].get(str(uid), 0))


async def lottery_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    if not user or not msg:
        return
    lot = _lot()
    chat = update.effective_chat
    if chat and chat.id not in lot["chats"]:
        lot["chats"] = (lot["chats"] + [chat.id])[-40:]
        store.touch()
    args = context.args or []
    if args and args[0].lower() in ("buy", "kharido"):
        n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 1
        n = max(1, min(n, MAX_TICKETS))
        async with common.user_lock(user.id):
            n = min(n, MAX_TICKETS - _my_tickets(user.id))
            if n <= 0:
                return await msg.reply_text(f"🎟️ Aap max {MAX_TICKETS} tickets le chuke ho.")
            if not economy.spend(user.id, n * TICKET_PRICE):
                return await msg.reply_text(f"❌ Coins kam hain. Ticket {TICKET_PRICE} 🪙 ka hai.")
            lot["tickets"][str(user.id)] = _my_tickets(user.id) + n
            lot["pot"] += n * TICKET_PRICE
            store.touch()
        common.remember(user)
        return await msg.reply_text(f"🎟️ {n} ticket mil gaye! Aapke total: {_my_tickets(user.id)} | Pot: {lot['pot']:,} 🪙")
    total = sum(lot["tickets"].values())
    await msg.reply_text(
        header("🎰", "DAILY LOTTERY") +
        f"\n💰 Pot: {lot['pot']:,} 🪙\n🎟️ Total tickets: {total}\n🙋 Aapke tickets: {_my_tickets(user.id)}\n\n"
        f"Ticket: {TICKET_PRICE} 🪙 (max {MAX_TICKETS})\nKharidne ke liye: /lottery buy 3\n"
        f"Draw roz raat {DRAW_HOUR}:00 baje. Jeetne wale ko pot ka {100 - int(LOTTERY_CUT * 100)}%.")


async def run_draw(bot) -> str:
    lot = _lot()
    entries = [(int(u), n) for u, n in lot["tickets"].items() if n > 0]
    if not entries:
        return "no tickets"
    pool = [u for u, n in entries for _ in range(n)]
    winner = random.choice(pool)
    prize = int(lot["pot"] * (1 - LOTTERY_CUT))
    economy.add_coins(winner, prize, "lottery")
    text = (f"🎰 LOTTERY RESULT\n🏆 Winner: {common.name_of(winner)}\n💰 Inaam: {prize:,} 🪙\n"
            f"🎟️ Total tickets: {len(pool)}\n\nAgla draw kal! /lottery buy")
    chats = list(lot["chats"])
    lot.update(pot=0, tickets={}, last=common.today())
    store.touch()
    for cid in chats + [winner]:
        try:
            await bot.send_message(cid, text if cid != winner else f"🎉 Aap lottery jeet gaye! +{prize:,} 🪙")
        except TelegramError:
            pass
    return "ok"


async def _draw_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    if _lot().get("last") != common.today():
        await run_draw(context.bot)


async def lotterydraw_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_user and config.is_owner(update.effective_user.id):
        await update.effective_message.reply_text("Draw: " + await run_draw(context.bot))


# ------------------------------------------------------------------ invite contest

PRIZES = [10000, 5000, 2500]


def _ny_board(limit=10):
    rows = [(uid, int(w.get("ny_inv", 0))) for uid, w in economy.store.data["users"].items() if w.get("ny_inv")]
    return sorted(rows, key=lambda r: r[1], reverse=True)[:limit]


async def inviteboard_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    rows = _ny_board()
    medals = ["🥇", "🥈", "🥉"] + ["▫️"] * 7
    lines = [header("🏆", "NEW YEAR INVITE CONTEST"),
             "31 Dec – 7 Jan: sabse zyada dost laane wale ko inaam!",
             f"🥇 {PRIZES[0]:,}  🥈 {PRIZES[1]:,}  🥉 {PRIZES[2]:,} 🪙\n"]
    lines += [f"{medals[i]} {common.name_of(u)} — {n} invites" for i, (u, n) in enumerate(rows)] or ["Abhi koi invite nahi. /invite se link lo!"]
    await update.effective_message.reply_text("\n".join(lines))


async def inviteprize_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    if not user or not config.is_owner(user.id):
        return
    if store.data["prize_done"]:
        return await msg.reply_text("Inaam pehle hi baant diye gaye.")
    rows = _ny_board(3)
    for (uid, n), prize in zip(rows, PRIZES):
        economy.add_coins(uid, prize, "invite_contest")
        try:
            await context.bot.send_message(int(uid), f"🏆 Invite contest me aapko +{prize:,} 🪙 mile! ({n} invites)")
        except TelegramError:
            pass
    store.data["prize_done"] = True
    store.touch()
    await msg.reply_text("✅ Inaam baant diye: " + ", ".join(f"{common.name_of(u)} (+{p:,})" for (u, _), p in zip(rows, PRIZES)))


def register_handlers(application: Application) -> None:
    application.add_handler(CommandHandler(["co", "coins_of"], co_command))
    application.add_handler(CommandHandler("bounty", bounty_command))
    application.add_handler(CommandHandler("lottery", lottery_command))
    application.add_handler(CommandHandler("lotterydraw", lotterydraw_command))
    application.add_handler(CommandHandler("inviteboard", inviteboard_command))
    application.add_handler(CommandHandler("inviteprize", inviteprize_command))
    if application.job_queue:
        application.job_queue.run_daily(_draw_job, time=_dt.time(DRAW_HOUR, 0, tzinfo=config.TIMEZONE), name="lottery_draw")
