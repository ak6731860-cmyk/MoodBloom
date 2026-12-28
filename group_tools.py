"""Group tools: anti-spam + warns, auto-reply rules, giveaways, gift drops, monthly quest,
weekly love challenge.

Admin commands
  /antispam on|off   flood protection        /linkfilter on|off   delete links from non-admins
  /warn /unwarn      (reply)                 /warns               (reply) show warns
  /warnlimit <n>     warns before 1h mute    /addreply word | reply   /delreply word   /replies
  /giveaway <prize> <10m|2h>                 prize may be "500 coins" (taken from your wallet)
  /drops on|off      random coin gift drops  /setquest <n>        monthly message goal
Everyone: /quest  /challenge
Muting/deleting needs the bot to be a group admin; without it the bot just warns.
"""
from __future__ import annotations

import random
import re
import time as _time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta

from telegram import ChatPermissions, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import TelegramError
from telegram.ext import (
    Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters,
)

import common
import config
from common import JsonStore, header
from text_entities import EntityText

store = JsonStore("group_tools.json")
store.data.setdefault("chats", {})
store.data.setdefault("giveaways", {})
URL_RE = re.compile(r"(https?://|www\.|t\.me/|[a-z0-9-]+\.(com|in|net|org|me|io|xyz|ly)\b)", re.I)
_flood: dict[tuple[int, int], deque] = defaultdict(lambda: deque(maxlen=8))
_admin_cache: dict[tuple[int, int], tuple[float, bool]] = {}
_drops: dict[str, dict] = {}
QUEST_DEFAULT, CHALLENGE_GOAL = 1000, 25


def chat_cfg(chat_id: int) -> dict:
    return store.data["chats"].setdefault(str(chat_id), {
        "antispam": False, "links": False, "warn_limit": 3, "warns": {}, "replies": {}, "drops": False,
        "drop_log": {"d": "", "n": 0, "t": 0}, "last_msg": 0,
        "quest": {"goal": QUEST_DEFAULT, "month": "", "count": 0, "people": [], "done": False},
        "challenge": {"week": "", "count": 0, "people": {}, "done": False}})


async def _is_admin_id(context, chat_id: int, user_id: int) -> bool:
    if config.is_owner(user_id):
        return True
    cached = _admin_cache.get((chat_id, user_id))
    if cached and _time.time() - cached[0] < 300:
        return cached[1]
    try:
        member = await context.bot.get_chat_member(chat_id, user_id)
        ok = member.status in ("administrator", "creator")
    except TelegramError:
        ok = False
    _admin_cache[(chat_id, user_id)] = (_time.time(), ok)
    return ok


async def _admin_only(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    chat = update.effective_chat
    if chat.type == "private":
        await update.effective_message.reply_text("👥 Ye command sirf group me chalta hai.")
        return False
    if not await _is_admin_id(context, chat.id, update.effective_user.id):
        await update.effective_message.reply_text("⛔ Ye command sirf group admins ke liye hai.")
        return False
    return True


def _toggle_arg(context) -> bool | None:
    arg = (context.args[0].lower() if context.args else "")
    return True if arg in ("on", "yes", "1") else False if arg in ("off", "no", "0") else None


# ------------------------------------------------------------------ moderation

async def antispam_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _admin_only(update, context):
        return
    key = "links" if common.command_name(update) == "linkfilter" else "antispam"
    cfg = chat_cfg(update.effective_chat.id)
    value = _toggle_arg(context)
    if value is not None:
        cfg[key] = value
        store.touch()
    label = "Link filter" if key == "links" else "Anti-spam (flood)"
    await update.effective_message.reply_text(
        f"🛡️ {label}: {'ON ✅' if cfg[key] else 'OFF ❌'}\nUse: /{common.command_name(update)} on|off\n"
        "Note: delete/mute ke liye bot ko group admin banana zaroori hai.")


async def warnlimit_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _admin_only(update, context):
        return
    cfg = chat_cfg(update.effective_chat.id)
    n = common.parse_amount((context.args or [""])[0]) if context.args else None
    if n and 2 <= n <= 10:
        cfg["warn_limit"] = n
        store.touch()
    await update.effective_message.reply_text(f"⚠️ Warn limit: {cfg['warn_limit']} (usse zyada par 1 ghante ka mute). Change: /warnlimit 3")


async def _give_warn(context, chat, user, reason: str) -> str:
    cfg = chat_cfg(chat.id)
    warns = cfg["warns"]
    warns[str(user.id)] = int(warns.get(str(user.id), 0)) + 1
    count = warns[str(user.id)]
    store.touch()
    if count >= cfg["warn_limit"]:
        warns[str(user.id)] = 0
        try:
            await context.bot.restrict_chat_member(
                chat.id, user.id, permissions=ChatPermissions(can_send_messages=False),
                until_date=datetime.now() + timedelta(hours=1))
            return f"🔇 {count}/{cfg['warn_limit']} warns — 1 ghante ke liye mute ({reason})."
        except TelegramError:
            return f"⚠️ {count}/{cfg['warn_limit']} warns ({reason}). Mute ke liye bot ko admin banao."
    return f"⚠️ Warn {count}/{cfg['warn_limit']} — {reason}."


async def warn_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    if not await _admin_only(update, context):
        return
    cmd = common.command_name(update)
    target = common.reply_target(update)
    if not target or target.is_bot:
        return await msg.reply_text(f"Kisi member ke message par reply karke /{cmd} likho.")
    chat = update.effective_chat
    cfg = chat_cfg(chat.id)
    if cmd == "warns":
        n = cfg["warns"].get(str(target.id), 0)
        et = EntityText().mention(target).add(f" ke warns: {n}/{cfg['warn_limit']}")
        return await msg.reply_text(et.text, entities=et.entities)
    if await _is_admin_id(context, chat.id, target.id):
        return await msg.reply_text("😅 Admin ko warn nahi kar sakte.")
    if cmd == "unwarn":
        cfg["warns"][str(target.id)] = max(0, cfg["warns"].get(str(target.id), 0) - 1)
        store.touch()
        et = EntityText().add("✅ ").mention(target).add(f" ka 1 warn hata diya (ab {cfg['warns'][str(target.id)]}).")
        return await msg.reply_text(et.text, entities=et.entities)
    reason = common.command_args_text(update)[:80] or "rules todne ke liye"
    text = await _give_warn(context, chat, target, reason)
    et = EntityText().mention(target).add(f"\n{text}")
    await msg.reply_text(et.text, entities=et.entities)


async def reply_rules_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    if not await _admin_only(update, context):
        return
    cfg = chat_cfg(update.effective_chat.id)
    cmd = common.command_name(update)
    body = common.command_args_text(update)
    if cmd == "replies":
        rules = cfg["replies"]
        return await msg.reply_text(header("💬", "AUTO-REPLIES") + ("\n" + "\n".join(f"• {k} → {v[:40]}" for k, v in rules.items()) if rules else "\nKoi rule nahi.\nAdd: /addreply price | 50 rupees only"))
    if cmd == "addreply":
        if "|" not in body:
            return await msg.reply_text("Use: /addreply keyword | jawab")
        key, answer = (x.strip() for x in body.split("|", 1))
        if not key or not answer or len(key) > 30 or len(answer) > 400:
            return await msg.reply_text("Keyword 30 aur jawab 400 akshar tak ho.")
        if len(cfg["replies"]) >= 30 and key.lower() not in cfg["replies"]:
            return await msg.reply_text("Max 30 rules allowed.")
        cfg["replies"][key.lower()] = answer
        store.touch()
        return await msg.reply_text(f"✅ Jab koi '{key}' likhega, bot ye jawab dega.")
    if cfg["replies"].pop(body.lower(), None) is not None:
        store.touch()
        return await msg.reply_text("🗑️ Rule hata diya.")
    await msg.reply_text("Ye keyword rules me nahi mila. /replies dekho.")


async def observer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Runs on every group message (never blocks other handlers)."""
    msg, chat, user = update.effective_message, update.effective_chat, update.effective_user
    if not msg or not chat or not user or user.is_bot or chat.type not in ("group", "supergroup"):
        return
    cfg = chat_cfg(chat.id)
    cfg["last_msg"] = _time.time()
    store.touch()
    _count_quest(context, chat.id, user)
    text = msg.text or msg.caption or ""
    if cfg["antispam"] or cfg["links"]:
        if not await _is_admin_id(context, chat.id, user.id):
            reason = None
            if cfg["links"] and URL_RE.search(text):
                reason = "link allowed nahi hai"
            elif cfg["antispam"]:
                dq = _flood[(chat.id, user.id)]
                dq.append(_time.time())
                if len(dq) >= 6 and dq[-1] - dq[-6] < 8:
                    dq.clear()
                    reason = "bahut tez messages (flood)"
            if reason:
                try:
                    await msg.delete()
                except TelegramError:
                    pass
                warn_text = await _give_warn(context, chat, user, reason)
                et = EntityText().mention(user).add(f"\n{warn_text}")
                await context.bot.send_message(chat.id, et.text, entities=et.entities)
                return
    if msg.text and cfg["replies"]:
        lowered = msg.text.lower()
        for key, answer in cfg["replies"].items():
            if re.search(rf"(?<!\w){re.escape(key)}(?!\w)", lowered) and not common.on_cooldown(f"ar{chat.id}{key}", 30):
                await msg.reply_text(answer)
                break


# ------------------------------------------------------------------ giveaways

def _parse_duration(token: str) -> int | None:
    m = re.fullmatch(r"(\d+)([mh])", token.lower())
    if not m:
        return None
    n = int(m.group(1)) * (60 if m.group(2) == "m" else 3600)
    return n if 60 <= n <= 7 * 24 * 3600 else None


def _gw_markup(gid: str, n: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton(f"🎉 Join ({n})", callback_data=f"gw|j|{gid}")]])


async def giveaway_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, user, chat = update.effective_message, update.effective_user, update.effective_chat
    if not await _admin_only(update, context):
        return
    args = context.args or []
    seconds = _parse_duration(args[-1]) if args else None
    prize = " ".join(args[:-1]).strip()
    if not seconds or not prize:
        return await msg.reply_text("🎁 Use: /giveaway <prize> <time>\nExample: /giveaway 500 coins 10m\nExample: /giveaway Pizza treat 2h")
    coins = 0
    m = re.fullmatch(r"(\d+)\s*coins?", prize.lower())
    if m:
        coins = int(m.group(1))
        import economy
        if coins < 10 or not economy.spend(user.id, coins):
            return await msg.reply_text("❌ Coin prize ke liye aapke wallet me itne coins hone chahiye (min 10).")
    gid = uuid.uuid4().hex[:8]
    end = _time.time() + seconds
    sent = await msg.reply_text(
        f"🎁 GIVEAWAY!\n{common.LINE}\n🏆 Prize: {prize}\n⏰ Ends in: {seconds // 60} min\n👑 Host: {user.full_name}\n\nJoin karne ke liye button dabao 👇",
        reply_markup=_gw_markup(gid, 0))
    store.data["giveaways"][gid] = {"chat": chat.id, "msg": sent.message_id, "prize": prize, "coins": coins,
                                    "host": user.id, "end": end, "people": [], "done": False}
    store.touch()


async def giveaway_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query, user = update.callback_query, update.effective_user
    gid = (query.data or "").split("|")[-1]
    gw = store.data["giveaways"].get(gid)
    if not gw or gw["done"]:
        return await query.answer("Giveaway khatam ho chuka hai.", show_alert=True)
    if user.id in gw["people"]:
        return await query.answer("Aap pehle se joined ho ✅")
    gw["people"].append(user.id)
    common.remember(user)
    store.touch()
    await query.answer("Joined! All the best 🍀")
    try:
        await query.edit_message_reply_markup(reply_markup=_gw_markup(gid, len(gw["people"])))
    except TelegramError:
        pass


async def giveaway_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    for gid, gw in list(store.data["giveaways"].items()):
        if gw["done"] and _time.time() - gw["end"] > 86400:
            store.data["giveaways"].pop(gid, None)
            store.touch()
            continue
        if gw["done"] or gw["end"] > _time.time():
            continue
        gw["done"] = True
        store.touch()
        try:
            if gw["people"]:
                winner = random.choice(gw["people"])
                if gw["coins"]:
                    import economy
                    economy.add_coins(winner, gw["coins"], "giveaway")
                text = f"🎉 GIVEAWAY KHATAM!\n🏆 Prize: {gw['prize']}\n🥳 Winner: {common.name_of(winner)}\n👥 {len(gw['people'])} log joined\n\nMubarak ho!"
                try:
                    member = await context.bot.get_chat_member(gw["chat"], winner)
                    et = EntityText().add("🎉 GIVEAWAY KHATAM!\n🏆 Prize: " + gw["prize"] + "\n🥳 Winner: ").mention(member.user).add(
                        f"\n👥 {len(gw['people'])} log joined\n\nMubarak ho!")
                    await context.bot.send_message(gw["chat"], et.text, entities=et.entities, reply_to_message_id=gw["msg"],
                                                   allow_sending_without_reply=True)
                except TelegramError:
                    await context.bot.send_message(gw["chat"], text)
            else:
                if gw["coins"]:
                    import economy
                    economy.add_coins(gw["host"], gw["coins"], "giveaway_refund")
                await context.bot.send_message(gw["chat"], "😔 Giveaway me koi join nahi hua" + (", coins host ko wapas kar diye." if gw["coins"] else "."))
            await context.bot.edit_message_reply_markup(gw["chat"], gw["msg"], reply_markup=None)
        except TelegramError as exc:
            print("giveaway end error:", exc)


# ------------------------------------------------------------------ gift drops

async def drops_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _admin_only(update, context):
        return
    cfg = chat_cfg(update.effective_chat.id)
    value = _toggle_arg(context)
    if value is not None:
        cfg["drops"] = value
        store.touch()
    await update.effective_message.reply_text(f"🎁 Random gift drops: {'ON ✅' if cfg['drops'] else 'OFF ❌'}\nUse: /drops on|off")


async def drop_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    now_t = _time.time()
    for chat_id_s, cfg in list(store.data["chats"].items()):
        chat_id = int(chat_id_s)
        log = cfg["drop_log"]
        if log["d"] != common.today():
            log.update(d=common.today(), n=0)
        if (not cfg.get("drops", False) or log["n"] >= 3 or now_t - cfg.get("last_msg", 0) > 600
                or now_t - log["t"] < 3 * 3600 or random.random() > 0.3):
            continue
        did = uuid.uuid4().hex[:8]
        coins = random.choice([50, 75, 100, 150])
        try:
            sent = await context.bot.send_message(
                chat_id, f"🎁 GIFT DROP!\nEk surprise gift gira hai — sabse pehle button dabane wale ko {coins} 🪙 milenge!",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🎁 Claim", callback_data=f"gd|{did}")]]))
        except TelegramError:
            continue
        log["n"] += 1
        log["t"] = now_t
        _drops[did] = {"coins": coins, "chat": chat_id, "msg": sent.message_id, "exp": now_t + 300, "done": False}
        store.touch()
    for did in [d for d, v in _drops.items() if v["exp"] < now_t - 600]:
        _drops.pop(did, None)


async def drop_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query, user = update.callback_query, update.effective_user
    did = (query.data or "").split("|")[-1]
    drop = _drops.get(did)
    if not drop or drop["done"] or drop["exp"] < _time.time():
        try:
            await query.answer("Ye gift ab nahi raha 😅", show_alert=True)
            if drop and not drop["done"]:
                drop["done"] = True
                await query.edit_message_text("🎁 Gift drop expire ho gaya.")
        except TelegramError:
            pass
        return
    drop["done"] = True
    common.remember(user)
    try:
        import economy
        economy.add_coins(user.id, drop["coins"], "drop")
    except Exception:
        pass
    await query.answer(f"+{drop['coins']} coins!", show_alert=True)
    et = EntityText().add("🎁 Gift drop claimed by ").mention(user).add(f"! 🎉 +{drop['coins']} 🪙")
    try:
        await query.edit_message_text(et.text, entities=et.entities)
    except TelegramError:
        pass


# ------------------------------------------------------------------ quest & challenge

def _count_quest(context, chat_id: int, user) -> None:
    q = chat_cfg(chat_id)["quest"]
    if q["month"] != common.month_key():
        q.update(month=common.month_key(), count=0, people=[], done=False)
    q["count"] += 1
    if user.id not in q["people"] and len(q["people"]) < 300:
        q["people"].append(user.id)
    if q["count"] >= q["goal"] and not q["done"]:
        q["done"] = True
        context.application.create_task(_quest_done(context, chat_id, q["goal"], list(q["people"])))


async def _quest_done(context, chat_id: int, goal: int, people: list[int]) -> None:
    try:
        import economy
        for uid in people:
            economy.add_coins(uid, 50, "quest")
        await context.bot.send_message(chat_id, f"🏆 GROUP QUEST COMPLETE!\n{goal:,} messages ka goal poora hua!\n🪙 {len(people)} active members ko +50 coins!")
    except TelegramError:
        pass


def on_social(chat_id: int, giver: int, receiver: int, action: str) -> None:
    """Called by social_actions for every /hug, /heart ... (weekly love challenge)."""
    if chat_id >= 0:
        return
    ch = chat_cfg(chat_id)["challenge"]
    if ch["week"] != common.week_key():
        ch.update(week=common.week_key(), count=0, people={}, done=False)
    ch["count"] += 1
    ch["people"][str(giver)] = ch["people"].get(str(giver), 0) + 1
    store.touch()


async def quest_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, chat = update.effective_message, update.effective_chat
    if chat.type == "private":
        return await msg.reply_text("👥 Quest group ke liye hota hai.")
    q = chat_cfg(chat.id)["quest"]
    if q["month"] != common.month_key():
        q.update(month=common.month_key(), count=0, people=[], done=False)
    cmd = common.command_name(update)
    if cmd == "setquest":
        if not await _admin_only(update, context):
            return
        n = common.parse_amount((context.args or [""])[0]) if context.args else None
        if n and 100 <= n <= 1_000_000:
            q["goal"], q["done"] = n, q["count"] >= n
            store.touch()
    pct = min(100, int(100 * q["count"] / max(q["goal"], 1)))
    await msg.reply_text(
        header("🏔️", "MONTHLY GROUP QUEST") + f"\nGoal: is mahine {q['goal']:,} messages\n{common.bar(q['count'], q['goal'], 12)} {pct}%\n"
        f"💬 {q['count']:,}/{q['goal']:,}  •  👥 {len(q['people'])} members\n\nPoora hone par sab active members ko +50 🪙!"
        + ("\n✅ Is mahine ka quest complete!" if q["done"] else "") + "\n(Admin: /setquest 2000)")


async def challenge_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, chat = update.effective_message, update.effective_chat
    if chat.type == "private":
        return await msg.reply_text("👥 Challenge group ke liye hota hai.")
    ch = chat_cfg(chat.id)["challenge"]
    if ch["week"] != common.week_key():
        ch.update(week=common.week_key(), count=0, people={}, done=False)
    if ch["count"] >= CHALLENGE_GOAL and not ch["done"]:
        ch["done"] = True
        import economy
        for uid in ch["people"]:
            economy.add_coins(int(uid), 40, "challenge")
        store.touch()
        await msg.reply_text(f"🎉 WEEKLY CHALLENGE COMPLETE! {len(ch['people'])} contributors ko +40 🪙!")
    top = sorted(ch["people"].items(), key=lambda kv: kv[1], reverse=True)[:3]
    lines = [header("💞", "WEEKLY LOVE CHALLENGE"),
             f"Is hafte group milke {CHALLENGE_GOAL} baar /hug /heart /kiss jaisi cheezein bheje!\n",
             f"{common.bar(ch['count'], CHALLENGE_GOAL, 12)} {ch['count']}/{CHALLENGE_GOAL}"]
    lines += [f"{['🥇', '🥈', '🥉'][i]} {common.name_of(uid)} — {n}" for i, (uid, n) in enumerate(top)]
    lines.append("\nPoora hone par sabko +40 🪙 (jisne contribute kiya)")
    await msg.reply_text("\n".join(lines))


def register_handlers(application: Application) -> None:
    application.add_handler(CommandHandler(["antispam", "linkfilter"], antispam_command))
    application.add_handler(CommandHandler("warnlimit", warnlimit_command))
    application.add_handler(CommandHandler(["warn", "unwarn", "warns"], warn_command))
    application.add_handler(CommandHandler(["addreply", "delreply", "replies"], reply_rules_command))
    application.add_handler(CommandHandler("giveaway", giveaway_command))
    application.add_handler(CommandHandler("drops", drops_command))
    application.add_handler(CommandHandler(["quest", "setquest"], quest_command))
    application.add_handler(CommandHandler("challenge", challenge_command))
    application.add_handler(CallbackQueryHandler(giveaway_callback, pattern=r"^gw\|"))
    application.add_handler(CallbackQueryHandler(drop_callback, pattern=r"^gd\|"))
    application.add_handler(MessageHandler(filters.ChatType.GROUPS & ~filters.COMMAND & ~filters.StatusUpdate.ALL,
                                           observer, block=False), group=-89)
    if application.job_queue is not None:
        application.job_queue.run_repeating(giveaway_job, interval=30, first=45, name="moodbloom_giveaways")
        application.job_queue.run_repeating(drop_job, interval=300, first=120, name="moodbloom_drops")
