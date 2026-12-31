"""MoodBloom Coins — wallet, daily check-in, shop, spin, flip, slots, referrals.

Commands
  /wallet (/coins /balance)   your coins, streak, items
  /checkin (/dailybonus)      daily bonus, grows with your streak
  /spin                       free daily lucky spin (extra spins cost coins)
  /flip <bet> [heads|tails]   coin flip
  /slots <bet>                real Telegram 🎰 slot machine
  /pay <amount>               (reply) give coins to a friend
  /shop  /bag (/inventory)    titles, card themes, streak freeze, lucky charm
  /toprich                    richest members
  /invite                     referral link (both of you get coins)
"""
from __future__ import annotations

import asyncio
import random
import time
from typing import Any

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import TelegramError
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

import config
import common
from common import JsonStore, header, LINE
from text_entities import EntityText

store = JsonStore("economy.json")
store.data.setdefault("users", {})

START_COINS = 100
MAX_BET = 500
MAX_FREEZES = 3
SPIN_EXTRA_COST = 50
REF_INVITER, REF_INVITEE = 100, 50

THEMES = {  # shop id -> character_system theme key
    "th_aqua": "aqua", "th_gold": "gold", "th_violet": "violet",
    "th_indigo": "indigo", "th_legend": "legend",
    "th_royal": "royal", "th_ny27": "ny27", "th_galaxy": "galaxy", "th_diamond": "diamond",
}
SHOP: dict[str, dict[str, Any]] = {
    # titles
    "t_chai": {"cat": "titles", "name": "☕ Chai Lover", "price": 500},
    "t_cutie": {"cat": "titles", "name": "🌸 Cutie Pie", "price": 700},
    "t_owl": {"cat": "titles", "name": "🦉 Night Owl", "price": 800},
    "t_king": {"cat": "titles", "name": "👑 Bloom King", "price": 1500},
    "t_heart": {"cat": "titles", "name": "💖 Heart Thief", "price": 2000},
    "t_legend": {"cat": "titles", "name": "🔥 Legend", "price": 3000},
    "t_boss": {"cat": "titles", "name": "😎 Group Boss", "price": 4000},
    # premium name badges (name ke saath dikhte hain)
    "b_vip": {"cat": "badges", "name": "💎 VIP Member", "price": 5000},
    "b_royal": {"cat": "badges", "name": "👸 Royal Elite", "price": 8000},
    "b_mythic": {"cat": "badges", "name": "🔱 Mythic Lord", "price": 15000},
    "b_god": {"cat": "badges", "name": "⚜️ Bloom Emperor", "price": 30000},
    # limited New Year 2027 (1 Jan - 7 Jan 2027 tak)
    "b_ny27": {"cat": "badges", "name": "🎆 New Year 2027 (Limited)", "price": 2027,
               "from": "2026-12-31", "until": "2027-01-07"},
    # card themes
    "th_aqua": {"cat": "themes", "name": "🌊 Aqua card", "price": 1000},
    "th_violet": {"cat": "themes", "name": "💜 Violet card", "price": 1500},
    "th_indigo": {"cat": "themes", "name": "🌌 Indigo card", "price": 1500},
    "th_gold": {"cat": "themes", "name": "🏆 Gold card", "price": 2500},
    "th_legend": {"cat": "themes", "name": "✨ Legend card", "price": 6000},
    "th_ny27": {"cat": "themes", "name": "🎇 New Year 2027 card (Limited)", "price": 3500,
                "from": "2026-12-31", "until": "2027-01-07"},
    "th_royal": {"cat": "themes", "name": "👑 Royal Crimson card (Premium)", "price": 10000},
    "th_galaxy": {"cat": "themes", "name": "🌠 Galaxy card (Premium)", "price": 15000},
    "th_diamond": {"cat": "themes", "name": "💠 Diamond card (Premium)", "price": 25000},
    # consumables
    "freeze": {"cat": "boosts", "name": "🧊 Streak Freeze", "price": 400, "consumable": True,
               "desc": "Ek din miss hone par check-in streak bacha leta hai (max 3)"},
    "lucky": {"cat": "boosts", "name": "🍀 Lucky Charm", "price": 300, "consumable": True,
              "desc": "Agle /spin me kam se kam 50 coins pakke"},
    "treat": {"cat": "boosts", "name": "🍖 Pet Treat", "price": 100, "consumable": True,
              "desc": "/pet ko special treat khilao"},
}
CATS = {"titles": "🏷️ Titles", "badges": "💎 Premium badges", "themes": "🎨 Card themes", "boosts": "⚡ Boosts"}
PROTECT_PLANS = {1: 199, 2: 249}   # din -> coins (isse zyada din nahi)
STEAL_COOLDOWN, STEAL_DAILY, VICTIM_DAILY, STEAL_MIN_VICTIM, STEAL_STAKE = 1800, 3, 2, 300, 150


def _available(item: dict) -> bool:
    d = common.today()
    return item.get("from", "0000") <= d <= item.get("until", "9999")


def _slot(item: dict) -> str:
    return "theme" if item["cat"] == "themes" else "title"


SPIN_PRIZES = [  # (weight, kind, value, label)
    (30, "coins", 10, "10 coins"), (25, "coins", 25, "25 coins"), (20, "coins", 50, "50 coins"),
    (10, "coins", 100, "100 coins 🎉"), (4, "coins", 250, "250 coins 🤩"), (5, "freeze", 1, "🧊 Streak Freeze"),
    (5, "xp", 20, "20 XP ✨"), (1, "coins", 1000, "💎 JACKPOT 1000 coins 💎"),
]
# Telegram 🎰 dice: values 1 / 22 / 43 / 64 are the three-of-a-kind outcomes (64 = 777)
SLOT_WINS = {64: (30, "7️⃣7️⃣7️⃣ JACKPOT"), 1: (10, "🍫🍫🍫 BAR"), 22: (10, "🍋🍋🍋"), 43: (10, "🍇🍇🍇")}


# ------------------------------------------------------------------ wallet API

def wallet(uid) -> dict[str, Any]:
    users = store.data["users"]
    w = users.get(str(uid))
    if w is None:
        w = {"coins": START_COINS, "earned": START_COINS, "spent": 0, "streak": 0, "best_streak": 0,
             "last_checkin": None, "freezes": 0, "inv": {}, "equip": {}, "last_spin": None,
             "invites": 0, "invited_by": None, "wins": 0, "jackpots": 0, "night_checkins": 0, "early_checkins": 0}
        users[str(uid)] = w
        store.touch()
    return w


def add_coins(uid, amount: int, reason: str = "") -> int:
    w = wallet(uid)
    w["coins"] = max(0, int(w["coins"]) + int(amount))
    if amount > 0:
        w["earned"] = int(w.get("earned", 0)) + int(amount)
    store.touch()
    return w["coins"]


def spend(uid, amount: int) -> bool:
    w = wallet(uid)
    if amount < 0 or w["coins"] < amount:
        return False
    w["coins"] -= amount
    w["spent"] = int(w.get("spent", 0)) + amount
    store.touch()
    return True


def add_xp(uid, amount: int, source: str) -> None:
    try:
        import xp_system
        xp_system.add_xp(uid, amount, source)
    except Exception as exc:  # XP is a bonus, never block coins on it
        print("economy: xp grant skipped:", exc)


def equipped_title(uid) -> str | None:
    item = wallet(uid).get("equip", {}).get("title")
    return SHOP[item]["name"] if item in SHOP else None


def card_theme(uid) -> str | None:
    item = wallet(uid).get("equip", {}).get("theme")
    return THEMES.get(item)


def richest(limit: int = 10) -> list[tuple[str, int]]:
    rows = [(uid, int(w.get("coins", 0))) for uid, w in store.data["users"].items()]
    return sorted(rows, key=lambda r: r[1], reverse=True)[:limit]


# ------------------------------------------------------------------ UI helpers

def _kb(rows: list[list[tuple[str, str]]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton(t, callback_data=d) for t, d in row] for row in rows])


def _wallet_markup() -> InlineKeyboardMarkup:
    return _kb([[("🛍️ Shop", "ec|shop"), ("🎒 Bag", "ec|bag")], [("📅 Check-in", "ec|checkin"), ("🎰 Spin", "ec|spin")]])


async def _send(update: Update, et: EntityText, markup: InlineKeyboardMarkup | None = None) -> None:
    query = update.callback_query
    if query:
        try:
            await query.edit_message_text(et.text, entities=et.entities, reply_markup=markup)
            return
        except TelegramError:
            pass
    msg = update.effective_message
    if msg:
        await msg.reply_text(et.text, entities=et.entities, reply_markup=markup)


def wallet_text(user) -> EntityText:
    w = wallet(user.id)
    streak = _live_streak(w)
    et = EntityText().add(header("👛", "MOODBLOOM WALLET")).add("👤 ").mention(user)
    if protected_left(user.id):
        et.add(f"\n🛡️ Protected ({_fmt_left(protected_left(user.id))})")
    title = equipped_title(user.id)
    if title:
        et.add(f"\n🏷️ {title}")
    et.add(f"\n\n🪙 Coins: {w['coins']:,}\n🔥 Check-in streak: {streak} din (best {w.get('best_streak', 0)})"
           f"\n🧊 Streak freezes: {w.get('freezes', 0)}/{MAX_FREEZES}\n👥 Invites: {w.get('invites', 0)}")
    et.add(f"\n\n{LINE}\n/checkin • /spin • /flip • /slots • /shop • /invite")
    return et


def _live_streak(w: dict) -> int:
    last = w.get("last_checkin")
    if last in (common.today(), common.yesterday()):
        return int(w.get("streak", 0))
    return 0


# ------------------------------------------------------------------ commands

async def wallet_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user:
        return
    common.remember(user)
    await _send(update, wallet_text(user), _wallet_markup())


async def checkin_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    common.remember(user)
    w = wallet(user.id)
    today, yday = common.today(), common.yesterday()
    if w.get("last_checkin") == today:
        et = EntityText().add("✅ Aaj ka check-in ho chuka hai!\n").add(
            f"🔥 Streak: {w['streak']} din\n⏰ Kal phir aana, bonus badhega.")
        return await _send(update, et, _wallet_markup())
    note = ""
    if w.get("last_checkin") == yday:
        w["streak"] += 1
    elif w.get("last_checkin") and w.get("freezes", 0) > 0 and w.get("last_checkin") == (
            common.now().date() - common.timedelta(days=2)).isoformat():
        w["freezes"] -= 1
        w["streak"] += 1
        note = "\n🧊 Streak Freeze use hua — streak bach gayi!"
    else:
        w["streak"] = 1
    w["best_streak"] = max(w.get("best_streak", 0), w["streak"])
    w["last_checkin"] = today
    hour = common.now().hour
    if 0 <= hour < 5:
        w["night_checkins"] = w.get("night_checkins", 0) + 1
    elif 5 <= hour < 8:
        w["early_checkins"] = w.get("early_checkins", 0) + 1
    reward = 30 + min(w["streak"], 10) * 10
    bonus = ""
    if w["streak"] % 7 == 0:
        reward += 100
        bonus = "\n🎉 7-din streak bonus: +100 coins!"
    add_coins(user.id, reward, "checkin")
    add_xp(user.id, 10, "daily_checkin")
    try:
        import pet
        pet.on_checkin(user.id)
    except Exception:
        pass
    et = EntityText().add(header("📅", "DAILY CHECK-IN")).mention(user)
    et.add(f", aaj ka bonus mil gaya!\n\n🪙 +{reward} coins\n🔥 Streak: {w['streak']} din{bonus}{note}\n"
           f"👛 Balance: {w['coins']:,}")
    store.touch()
    await _send(update, et, _wallet_markup())
    await _announce_badges(update, context, user)


async def checkin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await checkin_action(update, context)


def _roll_spin(lucky: bool) -> tuple[str, int, str]:
    pool = SPIN_PRIZES
    if lucky:
        pool = [p for p in SPIN_PRIZES if not (p[1] == "coins" and p[2] < 50)]
    weights = [p[0] for p in pool]
    _, kind, value, label = random.choices(pool, weights=weights, k=1)[0]
    return kind, value, label


async def spin_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    common.remember(user)
    w = wallet(user.id)
    free = w.get("last_spin") != common.today()
    if not free and not spend(user.id, SPIN_EXTRA_COST):
        et = EntityText().add(f"🎰 Aaj ka free spin ho gaya. Extra spin ke liye {SPIN_EXTRA_COST} coins chahiye "
                              f"(aapke paas {w['coins']}). Kal phir free milega!")
        return await _send(update, et, _wallet_markup())
    if free:
        w["last_spin"] = common.today()
    lucky = w["inv"].get("lucky", 0) > 0
    if lucky:
        w["inv"]["lucky"] -= 1
    kind, value, label = _roll_spin(lucky)
    if kind == "coins":
        add_coins(user.id, value, "spin")
        if value >= 1000:
            w["jackpots"] = w.get("jackpots", 0) + 1
    elif kind == "freeze":
        if w.get("freezes", 0) < MAX_FREEZES:
            w["freezes"] += 1
        else:
            add_coins(user.id, 75, "spin")
            label += " (full tha, 75 coins mile)"
    elif kind == "xp":
        add_xp(user.id, value, "lucky_spin")
    store.touch()
    et = EntityText().add(header("🎡", "LUCKY SPIN")).mention(user)
    et.add(f" ghoomaya... 🎡\n\n🎁 Prize: {label}\n👛 Balance: {w['coins']:,}")
    if lucky:
        et.add("\n🍀 Lucky Charm use hua")
    await _send(update, et, _kb([[("🎰 Phir spin", "ec|spin"), ("👛 Wallet", "ec|wallet")]]))
    await _announce_badges(update, context, user)


async def spin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await spin_action(update, context)


REELS = ["🍫", "🍇", "🍋", "7️⃣"]   # Telegram slot dice: 2 bits per reel -> BAR, grapes, lemon, seven
BROKE_HINT = "\n💡 Coins kam hain? /checkin aur /spin roz free hain!"


def _reels(value: int) -> list[str]:
    v = max(0, min(63, int(value) - 1))
    return [REELS[v & 3], REELS[(v >> 2) & 3], REELS[(v >> 4) & 3]]


def _gamble_markup(kind: str, bet: int, pick: str = "") -> InlineKeyboardMarkup:
    again = f"ec|{kind}|{bet}|{pick}" if pick else f"ec|{kind}|{bet}"
    row = [(f"🔁 Phir {bet}", again)]
    if bet * 2 <= MAX_BET:
        row.append((f"⏫ Double {bet * 2}", f"ec|{kind}|{bet * 2}|{pick}" if pick else f"ec|{kind}|{bet * 2}"))
    rows = [row]
    if kind == "fl":
        other = "tails" if pick == "heads" else "heads"
        rows.append([(f"🔄 {other.title()} chuno", f"ec|fl|{bet}|{other}")])
    return _kb(rows)


def _valid_bet(bet) -> bool:
    return isinstance(bet, int) and 10 <= bet <= MAX_BET


async def _play_flip(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user, bet: int, pick: str,
                     reply_to: int | None = None) -> None:
    w = wallet(user.id)
    if not spend(user.id, bet):
        await context.bot.send_message(chat_id, f"❌ Itne coins nahi hain. Balance: {w['coins']:,}{BROKE_HINT}",
                                       reply_to_message_id=reply_to, allow_sending_without_reply=True)
        return
    result = random.choice(["heads", "tails"])
    won = result == pick and random.random() < 0.96  # small house edge
    et = EntityText().add("🪙 ").mention(user).add(f" ne {bet} coins par {pick} chuna...\n\n")
    if won:
        add_coins(user.id, bet * 2, "flip")
        w["wins"] = w.get("wins", 0) + 1
        et.add(f"✅ {result.upper()}! Aap jeet gaye: +{bet} coins 🎉")
    else:
        shown = result if result != pick else ("tails" if pick == "heads" else "heads")
        et.add(f"❌ {shown.upper()}. Haar gaye: -{bet} coins 😅")
    et.add(f"\n👛 Balance: {w['coins']:,}")
    if w["coins"] < 10:
        et.add(BROKE_HINT)
    store.touch()
    await context.bot.send_message(chat_id, et.text, entities=et.entities, reply_markup=_gamble_markup("fl", bet, pick),
                                   reply_to_message_id=reply_to, allow_sending_without_reply=True)


async def flip_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    if not user or not msg:
        return
    common.remember(user)
    if common.on_cooldown(f"flip{user.id}", 3):
        return
    args = [a.lower() for a in (context.args or [])]
    bet = common.parse_amount(args[0]) if args else None
    if not _valid_bet(bet):
        await msg.reply_text(f"🪙 Use: /flip <bet> [heads|tails]\nBet 10 se {MAX_BET} coins ke beech. Example: /flip 50 heads")
        return
    pick = "tails" if len(args) > 1 and args[1] in ("t", "tail", "tails") else "heads"
    async with common.user_lock(user.id):
        await _play_flip(context, msg.chat_id, user, bet, pick, msg.message_id)
    await _announce_badges(update, context, user)


async def _play_slots(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user, bet: int,
                      reply_to: int | None = None) -> bool:
    """One spin. Coins are settled BEFORE the animation delay, so a crash can never eat a bet."""
    lock = common.user_lock(user.id)
    if lock.locked():
        return False  # previous spin still animating
    async with lock:
        w = wallet(user.id)
        if not spend(user.id, bet):
            await context.bot.send_message(chat_id, f"❌ Itne coins nahi hain. Balance: {w['coins']:,}{BROKE_HINT}",
                                           reply_to_message_id=reply_to, allow_sending_without_reply=True)
            return True
        try:
            dice = await context.bot.send_dice(chat_id, emoji="🎰", reply_to_message_id=reply_to,
                                               allow_sending_without_reply=True)
            value = dice.dice.value
        except Exception:
            add_coins(user.id, bet, "refund")
            await context.bot.send_message(chat_id, "🎰 Slot machine abhi available nahi hai, coins wapas kar diye.")
            return True
        mult, label = SLOT_WINS.get(value, (0, ""))
        if mult:
            add_coins(user.id, bet * mult, "slots")
            w["wins"] = w.get("wins", 0) + 1
            if mult >= 30:
                w["jackpots"] = w.get("jackpots", 0) + 1
        store.touch()
        reels = _reels(value)
        et = EntityText().add("🎰 ").mention(user).add(f"\n{' | '.join(reels)}\n")
        if mult:
            et.add(f"{label}\n🎉 {mult}x! +{bet * (mult - 1)} coins")
        elif reels.count("7️⃣") == 2:
            et.add(f"Bas ek 7 se chuk gaye! 😮 -{bet} coins")
        else:
            et.add(f"Kismat saath nahi di. -{bet} coins 😅")
        et.add(f"\n👛 Balance: {w['coins']:,}")
        if w["coins"] < 10:
            et.add(BROKE_HINT)
        await asyncio.sleep(2.6)  # let the animation finish before revealing the result
        try:
            await context.bot.send_message(chat_id, et.text, entities=et.entities,
                                           reply_markup=_gamble_markup("sl", bet))
        except Exception as exc:
            print("slots result send failed:", exc)
    return True


async def slots_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    if not user or not msg:
        return
    common.remember(user)
    if common.on_cooldown(f"slots{user.id}", 4):
        return
    bet = common.parse_amount((context.args or [""])[0]) if context.args else None
    if not _valid_bet(bet):
        await msg.reply_text(f"🎰 Use: /slots <bet>\nBet 10 se {MAX_BET} coins. Jackpot 777 = 30x!\n"
                             "Teen same symbol = 10x. Example: /slots 50")
        return
    await _play_slots(context, msg.chat_id, user, bet, msg.message_id)
    await _announce_badges(update, context, user)


async def pay_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    if not user or not msg:
        return
    target = common.reply_target(update)
    amount = common.parse_amount(" ".join(context.args or []))
    if not target or not amount:
        await msg.reply_text("💸 Kisi ke message par reply karke likho: /pay 50")
        return
    if target.is_bot or target.id == user.id:
        await msg.reply_text("😄 Ye nahi ho sakta. Kisi dost ko coins do!")
        return
    if amount < 1 or amount > 10000 or common.on_cooldown(f"pay{user.id}", 5):
        return
    if not spend(user.id, amount):
        await msg.reply_text(f"❌ Itne coins nahi hain. Balance: {wallet(user.id)['coins']:,}")
        return
    add_coins(target.id, amount, "pay")
    common.remember(user)
    common.remember(target)
    et = EntityText().add("💸 ").mention(user).add(f" ne ").mention(target).add(f" ko {amount:,} coins diye! 🪙")
    await msg.reply_text(et.text, entities=et.entities)


async def toprich_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    rows = richest(10)
    medals = ["🥇", "🥈", "🥉"] + ["▫️"] * 7
    lines = [header("💰", "RICHEST MEMBERS")]
    for i, (uid, coins) in enumerate(rows):
        lines.append(f"{medals[i]} {common.name_of(uid)} — {coins:,} 🪙")
    if not rows:
        lines.append("Abhi koi data nahi. /checkin se shuru karo!")
    await update.effective_message.reply_text("\n".join(lines))


# ------------------------------------------------------------------ shop / bag

def _shop_text(cat: str | None, uid) -> str:
    w = wallet(uid)
    if not cat:
        return header("🛍️", "MOODBLOOM SHOP") + f"\n🪙 Aapke coins: {w['coins']:,}\n\nCategory chuno 👇"
    lines = [header("🛍️", CATS[cat]), f"🪙 Aapke coins: {w['coins']:,}\n"]
    for item_id, item in SHOP.items():
        if item["cat"] != cat or not _available(item):
            continue
        owned = w["inv"].get(item_id, 0)
        tag = f" ✅ (hai)" if owned and not item.get("consumable") else (f" ×{owned}" if owned else "")
        lines.append(f"{item['name']} — {item['price']} 🪙{tag}")
        if item.get("desc"):
            lines.append(f"   {item['desc']}")
    return "\n".join(lines)


def _shop_markup(cat: str | None) -> InlineKeyboardMarkup:
    if not cat:
        return _kb([[(label, f"ec|cat|{key}")] for key, label in CATS.items()] + [[("🛡️ Protection", "ec|prot")], [("👛 Wallet", "ec|wallet")]])
    rows = [[(f"Buy {item['name']} ({item['price']})", f"ec|buy|{item_id}")]
            for item_id, item in SHOP.items() if item["cat"] == cat and _available(item)]
    return _kb(rows + [[("⬅️ Back", "ec|shop")]])


async def shop_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    common.remember(update.effective_user)
    await _send(update, EntityText().add(_shop_text(None, update.effective_user.id)), _shop_markup(None))


def _bag_text_markup(uid) -> tuple[str, InlineKeyboardMarkup]:
    w = wallet(uid)
    lines = [header("🎒", "YOUR BAG")]
    rows: list[list[tuple[str, str]]] = []
    equip = w.get("equip", {})
    for item_id, qty in w["inv"].items():
        item = SHOP.get(item_id)
        if not item or not qty:
            continue
        if item.get("consumable"):
            lines.append(f"{item['name']} ×{qty}")
        else:
            on = equip.get(_slot(item)) == item_id
            lines.append(f"{item['name']}{' ✅ equipped' if on else ''}")
            rows.append([(("❎ Remove " if on else "✨ Equip ") + item["name"], f"ec|{'un' if on else 'eq'}|{item_id}")])
    if len(lines) == 1:
        lines.append("Bag khaali hai. /shop se kuch kharido!")
    rows.append([("🛍️ Shop", "ec|shop"), ("👛 Wallet", "ec|wallet")])
    return "\n".join(lines), _kb(rows)


async def bag_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text, markup = _bag_text_markup(update.effective_user.id)
    await _send(update, EntityText().add(text), markup)


async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    if not query or not user:
        return
    common.remember(user)
    parts = (query.data or "").split("|")
    action = parts[1] if len(parts) > 1 else ""
    arg = parts[2] if len(parts) > 2 else ""
    if action == "wallet":
        await query.answer()
        return await _send(update, wallet_text(user), _wallet_markup())
    if action == "shop":
        await query.answer()
        return await _send(update, EntityText().add(_shop_text(None, user.id)), _shop_markup(None))
    if action == "cat" and arg in CATS:
        await query.answer()
        return await _send(update, EntityText().add(_shop_text(arg, user.id)), _shop_markup(arg))
    if action == "prot":
        await query.answer()
        return await _send(update, EntityText().add(_prot_text(user.id)), _prot_markup())
    if action == "pbuy":
        await _buy_protection(query, user, int(arg) if arg.isdigit() else 0)
        return await _send(update, EntityText().add(_prot_text(user.id)), _prot_markup())
    if action == "bag":
        await query.answer()
        text, markup = _bag_text_markup(user.id)
        return await _send(update, EntityText().add(text), markup)
    if action == "checkin":
        await query.answer()
        return await checkin_action(update, context)
    if action == "spin":
        await query.answer()
        return await spin_action(update, context)
    if action in ("sl", "fl"):
        bet = int(arg) if arg.isdigit() else 0
        if not _valid_bet(bet):
            return await query.answer("Ye bet valid nahi hai.", show_alert=True)
        if common.on_cooldown(f"{action}{user.id}", 3):
            return await query.answer("Thoda ruko ⏳")
        chat_id = query.message.chat_id if query.message else user.id
        await query.answer()
        if action == "sl":
            await _play_slots(context, chat_id, user, bet)
        else:
            pick = parts[3] if len(parts) > 3 and parts[3] in ("heads", "tails") else "heads"
            async with common.user_lock(user.id):
                await _play_flip(context, chat_id, user, bet, pick)
        return await _announce_badges(update, context, user)
    if action == "buy" and arg in SHOP:
        item, w = SHOP[arg], wallet(user.id)
        if not _available(item):
            return await query.answer("Ye limited item abhi available nahi hai.", show_alert=True)
        if not item.get("consumable") and w["inv"].get(arg):
            return await query.answer("Ye pehle se aapke paas hai ✅", show_alert=True)
        if arg == "freeze" and w.get("freezes", 0) >= MAX_FREEZES:
            return await query.answer(f"Max {MAX_FREEZES} freezes hi rakh sakte ho.", show_alert=True)
        if not spend(user.id, item["price"]):
            return await query.answer(f"Coins kam hain! Aapke paas {w['coins']}.", show_alert=True)
        if arg == "freeze":
            w["freezes"] += 1
        else:
            w["inv"][arg] = w["inv"].get(arg, 0) + 1
        w["equip"][_slot(item)] = arg
        store.touch()
        await query.answer(f"Mil gaya: {item['name']} 🎉", show_alert=True)
        return await _send(update, EntityText().add(_shop_text(item["cat"], user.id)), _shop_markup(item["cat"]))
    if action in ("eq", "un") and arg in SHOP:
        w, item = wallet(user.id), SHOP[arg]
        slot = _slot(item)
        if action == "eq" and w["inv"].get(arg):
            w["equip"][slot] = arg
        elif action == "un":
            w["equip"].pop(slot, None)
        store.touch()
        await query.answer("Done ✅")
        text, markup = _bag_text_markup(user.id)
        return await _send(update, EntityText().add(text), markup)
    await query.answer()


# ------------------------------------------------------------------ protect / steal

def protected_left(uid) -> int:
    """Seconds of protection left (0 = unprotected)."""
    return max(0, int(wallet(uid).get("prot_until", 0) - time.time()))


def _fmt_left(sec: int) -> str:
    h, m = sec // 3600, sec % 3600 // 60
    return f"{h}h {m}m" if h else f"{m}m"


def _prot_text(uid) -> str:
    w, left = wallet(uid), protected_left(uid)
    status = f"🟢 Active — {_fmt_left(left)} baaki" if left else "🔴 Off — koi bhi aapke coins loot sakta hai!"
    return (header("🛡️", "PROTECTION") + f"\n🪙 Aapke coins: {w['coins']:,}\nStatus: {status}\n\n"
            "Protection ke dauran koi /steal nahi kar sakta.\n"
            f"• 1 din — {PROTECT_PLANS[1]} 🪙\n• 2 din — {PROTECT_PLANS[2]} 🪙\n"
            "Max 2 din. Khatam hone ke baad dobara kharidna padega.")


def _prot_markup() -> InlineKeyboardMarkup:
    return _kb([[(f"🛡️ 1 din ({PROTECT_PLANS[1]})", "ec|pbuy|1"), (f"🛡️ 2 din ({PROTECT_PLANS[2]})", "ec|pbuy|2")],
                [("🛍️ Shop", "ec|shop"), ("👛 Wallet", "ec|wallet")]])


async def protect_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _send(update, EntityText().add(_prot_text(update.effective_user.id)), _prot_markup())


async def _buy_protection(query, user, days: int) -> None:
    if days not in PROTECT_PLANS:
        return await query.answer()
    async with common.user_lock(user.id):
        left = protected_left(user.id)
        if left:
            return await query.answer(f"Protection abhi active hai ({_fmt_left(left)} baaki). Khatam hone ke baad lena.",
                                      show_alert=True)
        if not spend(user.id, PROTECT_PLANS[days]):
            return await query.answer(f"Coins kam hain! Chahiye {PROTECT_PLANS[days]}.", show_alert=True)
        wallet(user.id)["prot_until"] = time.time() + days * 86400
        store.touch()
    await query.answer(f"🛡️ {days} din ki protection on!", show_alert=True)


def _day_counter(w: dict, key: str) -> int:
    day = w.get(key + "_d")
    if day != common.today():
        w[key + "_d"], w[key + "_n"] = common.today(), 0
    return w[key + "_n"]


async def steal_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    if not user or not msg:
        return
    target = common.reply_target(update)
    if not target:
        return await msg.reply_text("🥷 Jisse chori karni hai uske message par reply karke /steal likho.")
    if target.is_bot or target.id == user.id:
        return await msg.reply_text("😄 Ye nahi ho sakta.")
    common.remember(user)
    common.remember(target)
    async with common.user_lock(user.id):
        t, v = wallet(user.id), wallet(target.id)
        if protected_left(target.id):
            return await msg.reply_text("🛡️ Ye user protected hai! Chori nahi ho sakti.")
        if t["coins"] < STEAL_STAKE:
            return await msg.reply_text(f"🥷 Chori ke liye kam se kam {STEAL_STAKE} 🪙 chahiye (pakde gaye to jurmana lagta hai).")
        if v["coins"] < STEAL_MIN_VICTIM:
            return await msg.reply_text("😅 Is bechare ke paas loot-ne layak coins nahi hain.")
        if _day_counter(t, "st") >= STEAL_DAILY:
            return await msg.reply_text(f"🥷 Aaj ki {STEAL_DAILY} chori ho chuki. Kal aana!")
        if _day_counter(v, "vic") >= VICTIM_DAILY:
            return await msg.reply_text("😌 Ise aaj kaafi loot liya gaya, ab chhod do.")
        if common.on_cooldown(f"steal{user.id}", STEAL_COOLDOWN):
            return await msg.reply_text("⏳ Police nazar rakhe hai — 30 minute baad dobara try karo.")
        t["st_n"] += 1
        if random.random() < 0.45:
            amount = min(2000, max(30, int(v["coins"] * random.uniform(0.08, 0.15))))
            amount = min(amount, v["coins"])
            v["coins"] -= amount
            v["vic_n"] += 1
            add_coins(user.id, amount, "steal")
            try:
                import economy2
                bonus = economy2.claim_bounty(user.id, target.id)
            except Exception:
                bonus = 0
            if bonus:
                amount += bonus
            store.touch()
            et = EntityText().add("🥷 ").mention(user).add(f" ne ").mention(target).add(f" ke {amount:,} 🪙 chura liye!")
            note = f"🚨 {user.first_name or 'Kisi'} ne aapke {amount:,} 🪙 chura liye! /protect se bachao."
            try:
                await context.bot.send_message(target.id, note)
            except TelegramError:
                pass
        else:
            fine = min(STEAL_STAKE, t["coins"])
            t["coins"] -= fine
            add_coins(target.id, fine, "steal_fine")
            store.touch()
            et = EntityText().add("🚔 ").mention(user).add(f" pakda gaya! ").mention(target).add(f" ko {fine} 🪙 jurmana mila.")
        await msg.reply_text(et.text, entities=et.entities)


# ------------------------------------------------------------------ referrals

async def invite_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    if not user or not msg:
        return
    link = common.deep_link(context.bot.username, f"ref_{user.id}")
    w = wallet(user.id)
    await msg.reply_text(
        header("👥", "INVITE & EARN") +
        f"\nApne dost ko ye link bhejo:\n{link}\n\n"
        f"Jab wo bot start karega: aapko +{REF_INVITER} 🪙 aur dost ko +{REF_INVITEE} 🪙!\n"
        f"👥 Ab tak invites: {w.get('invites', 0)}")


async def handle_referral(update: Update, context: ContextTypes.DEFAULT_TYPE, inviter_id: int) -> None:
    """Called from /start ref_<id>. Rewards only genuinely new users, once."""
    user = update.effective_user
    if not user or user.is_bot or inviter_id == user.id:
        return
    try:
        import database
        from datetime import datetime
        reg = database.get_registered_user(user.id) or {}
        stamp = datetime.strptime(reg.get("registered_at", ""), "%Y-%m-%d %H:%M:%S")
        if (datetime.now() - stamp).total_seconds() > 180:
            return  # existing user — no farming
    except Exception:
        return
    w = wallet(user.id)
    if w.get("invited_by"):
        return
    w["invited_by"] = inviter_id
    add_coins(user.id, REF_INVITEE, "referral")
    inviter = wallet(inviter_id)
    inviter["invites"] = inviter.get("invites", 0) + 1
    if "2026-12-31" <= common.today() <= "2027-01-07":
        inviter["ny_inv"] = inviter.get("ny_inv", 0) + 1
    add_coins(inviter_id, REF_INVITER, "referral")
    store.touch()
    try:
        await context.bot.send_message(
            inviter_id, f"🎉 {user.first_name or 'Aapka dost'} aapke link se aaya! +{REF_INVITER} 🪙 mil gaye.")
    except TelegramError:
        pass
    if update.effective_message:
        await update.effective_message.reply_text(f"🎁 Welcome bonus: +{REF_INVITEE} 🪙 aapke wallet me!")


# ------------------------------------------------------------------ badge announce hook

async def _announce_badges(update: Update, context: ContextTypes.DEFAULT_TYPE, user) -> None:
    try:
        import badges
        await badges.announce_new(context, update.effective_chat.id, user)
    except Exception as exc:
        print("economy: badge check skipped:", exc)


def register_handlers(application: Application) -> None:
    application.add_handler(CommandHandler(["wallet", "coins", "balance"], wallet_command))
    application.add_handler(CommandHandler(["checkin", "dailybonus"], checkin_command))
    application.add_handler(CommandHandler("spin", spin_command))
    application.add_handler(CommandHandler("flip", flip_command))
    application.add_handler(CommandHandler("slots", slots_command))
    application.add_handler(CommandHandler("pay", pay_command))
    application.add_handler(CommandHandler(["protect", "shield"], protect_command))
    application.add_handler(CommandHandler(["steal", "loot"], steal_command))
    application.add_handler(CommandHandler("shop", shop_command))
    application.add_handler(CommandHandler(["bag", "inventory"], bag_command))
    application.add_handler(CommandHandler("toprich", toprich_command))
    application.add_handler(CommandHandler("invite", invite_command))
    application.add_handler(CallbackQueryHandler(callback, pattern=r"^ec\|"))
