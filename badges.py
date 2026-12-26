"""Badges: earned automatically from what you do (hugs, hearts, streaks, coins, couples, games, pets).

/badges       – your badges + progress to the locked ones
Badges and your equipped shop title are printed on the Character ID card.
"""
from __future__ import annotations

from typing import Callable

from telegram import Update
from telegram.error import TelegramError
from telegram.ext import Application, CommandHandler, ContextTypes

import common
from common import JsonStore, header

store = JsonStore("badges.json")
store.data.setdefault("earned", {})
BADGE_COIN_REWARD = 50


def _social(uid, which: str, action: str | None = None) -> int:
    try:
        import social_actions
        totals = social_actions.user_totals(uid, which)
        return int(totals.get(action, 0)) if action else sum(int(v) for v in totals.values())
    except Exception:
        return 0


def _wallet(uid, key: str) -> int:
    try:
        import economy
        return int(economy.wallet(uid).get(key, 0))
    except Exception:
        return 0


def _couple(uid) -> int:
    try:
        import couples
        return 1 if couples.partner_of(uid, "couple") else 0
    except Exception:
        return 0


def _bffs(uid) -> int:
    try:
        import couples
        return len(couples.partners_of(uid, "bff"))
    except Exception:
        return 0


def _friend_streak(uid) -> int:
    try:
        import social_actions
        return social_actions.best_friend_streak(uid)
    except Exception:
        return 0


def _games(uid, key: str) -> int:
    try:
        import games
        return int(games.stat(uid, key))
    except Exception:
        return 0


def _pet(uid) -> int:
    try:
        import pet
        return pet.pet_level(uid)
    except Exception:
        return 0


# id: (emoji, name, description, progress_fn, target)
BADGES: dict[str, tuple[str, str, str, Callable[[int], int], int]] = {
    "hug_master": ("🤗", "Hug Master", "25 hugs do", lambda u: _social(u, "given", "hug"), 25),
    "heart_collector": ("💖", "Heart Collector", "25 hearts receive karo", lambda u: _social(u, "received", "heart"), 25),
    "kiss_star": ("😘", "Kiss Star", "15 kisses receive karo", lambda u: _social(u, "received", "kiss"), 15),
    "gift_giver": ("🎁", "Gift Giver", "20 gifts do", lambda u: _social(u, "given", "gift"), 20),
    "sweet_tooth": ("🍫", "Sweet Tooth", "20 chocolates do/lo", lambda u: _social(u, "given", "chocolate") + _social(u, "received", "chocolate"), 20),
    "teddy_fan": ("🧸", "Teddy Fan", "10 teddies do", lambda u: _social(u, "given", "teddy"), 10),
    "generous": ("💝", "Generous Soul", "100 cheezein do", lambda u: _social(u, "given"), 100),
    "beloved": ("🌟", "Beloved", "100 cheezein receive karo", lambda u: _social(u, "received"), 100),
    "couple": ("💞", "In Love", "Couple bano (/propose)", _couple, 1),
    "bff": ("🫶", "Best Friend", "Ek BFF banao (/bff)", _bffs, 1),
    "friend_streak": ("🔥", "Streak Pair", "Dost ke saath 7 din ki streak", _friend_streak, 7),
    "streak7": ("📅", "Regular", "7 din ka check-in streak", lambda u: _wallet(u, "best_streak"), 7),
    "streak30": ("🏅", "Devoted", "30 din ka check-in streak", lambda u: _wallet(u, "best_streak"), 30),
    "night_owl": ("🦉", "Night Owl", "Raat 12-5 baje 5 baar check-in", lambda u: _wallet(u, "night_checkins"), 5),
    "early_bird": ("🐦", "Early Bird", "Subah 5-8 baje 5 baar check-in", lambda u: _wallet(u, "early_checkins"), 5),
    "rich": ("💰", "Rich", "Kul 5000 coins kamao", lambda u: _wallet(u, "earned"), 5000),
    "lucky": ("🍀", "Lucky", "Jackpot jeeto", lambda u: _wallet(u, "jackpots"), 1),
    "gambler": ("🎲", "Gambler", "20 coin games jeeto", lambda u: _wallet(u, "wins"), 20),
    "inviter": ("👥", "Inviter", "3 dosto ko invite karo", lambda u: _wallet(u, "invites"), 3),
    "word_wizard": ("🔤", "Word Wizard", "5 Wordle jeeto", lambda u: _games(u, "wordle_wins"), 5),
    "pet_parent": ("🐾", "Pet Parent", "Pet ko level 3 tak pahunchao", _pet, 3),
}


def earned(uid) -> list[str]:
    return list(store.data["earned"].get(str(uid), []))


def evaluate(uid) -> list[str]:
    return [bid for bid, (_e, _n, _d, fn, target) in BADGES.items() if fn(uid) >= target]


def check_new(uid) -> list[str]:
    have = store.data["earned"].setdefault(str(uid), [])
    fresh = [b for b in evaluate(uid) if b not in have]
    if fresh:
        have.extend(fresh)
        store.touch()
    return fresh


async def announce_new(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user) -> None:
    fresh = check_new(user.id)
    if not fresh:
        return
    try:
        import economy
        economy.add_coins(user.id, BADGE_COIN_REWARD * len(fresh), "badge")
    except Exception:
        pass
    from text_entities import EntityText
    et = EntityText().add("🏅 NEW BADGE!  ").mention(user).add("\n")
    for bid in fresh:
        emoji, name, desc, _fn, _t = BADGES[bid]
        et.add(f"{emoji} {name} — {desc}\n")
    et.add(f"🪙 +{BADGE_COIN_REWARD * len(fresh)} coins bonus")
    try:
        await context.bot.send_message(chat_id, et.text, entities=et.entities)
    except TelegramError:
        pass


def tagline(uid) -> str | None:
    """Footer text for the Character ID card (plain text: card fonts have no emoji)."""
    parts = []
    try:
        import economy
        title = economy.equipped_title(uid)
        if title:
            parts.append(common_plain(title))
    except Exception:
        pass
    for bid in earned(uid)[-3:][::-1]:
        parts.append(BADGES[bid][1])
    return "   ·   ".join(p.upper() for p in parts) if parts else None


def common_plain(text: str) -> str:
    from cards import _strip_emoji
    return " ".join(_strip_emoji(text).split())


def install_card_hooks() -> None:
    import character_system
    try:
        import economy
        character_system.CARD_HOOKS["theme"] = economy.card_theme
    except Exception:
        pass
    character_system.CARD_HOOKS["tagline"] = tagline


async def badges_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    if not user or not msg:
        return
    common.remember(user)
    check_new(user.id)
    have = set(earned(user.id))
    lines = [header("🏅", "YOUR BADGES"), f"Mile hue: {len(have)}/{len(BADGES)}\n"]
    for bid, (emoji, name, desc, fn, target) in BADGES.items():
        if bid in have:
            lines.append(f"{emoji} {name} ✅")
    lines.append("\n🔒 Baaki (progress)")
    for bid, (emoji, name, desc, fn, target) in BADGES.items():
        if bid not in have:
            cur = min(fn(user.id), target)
            lines.append(f"{emoji} {name}: {cur}/{target} — {desc}")
    await msg.reply_text("\n".join(lines))


def register_handlers(application: Application) -> None:
    install_card_hooks()
    application.add_handler(CommandHandler("badges", badges_command))
