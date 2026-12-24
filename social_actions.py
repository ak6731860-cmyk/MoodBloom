"""Cute social commands: /hug /kiss /gift /chocolate /surprise /heart.

Reply to someone's message with the command. The bot posts
"<you> ne <them> ko ... diya" (with real @mentions) plus a cute sticker/GIF.

Media sources, tried in this order (first one that works wins):
  1. Owner-curated pool   – owner replies to any sticker/GIF with  /addmedia <action>
  2. Online GIF API       – hug / kiss / heart only (set SOCIAL_GIF_API=off to disable)
  3. Telegram's official animated-emoji stickers
  4. Text only (the command never fails just because media is unavailable)
"""
from __future__ import annotations

import json
import os
import random
import time as _time
from pathlib import Path

import httpx
from telegram import Update, User
from telegram.error import TelegramError
from telegram.ext import Application, CommandHandler, ContextTypes

import config
from text_entities import EntityText

POOL_FILE = Path(config.DATA_FILE).parent / "social_media.json"
GIF_API = os.getenv("SOCIAL_GIF_API", "nekos").lower()
ANIMATED_SET = os.getenv("SOCIAL_STICKER_SET", "AnimatedEmojies")
COOLDOWN_SECONDS = 4

ALIASES = {"chocklate": "chocolate", "choco": "chocolate", "surprize": "surprise",
           "hearts": "heart", "love": "heart"}

# {a} = giver, {b} = receiver
ACTIONS = {
    "hug": {
        "emoji": "🤗", "api": "hug",
        "texts": ["🤗 {a} ne {b} ko pyaari si jhappi di! 💞",
                  "🫂 {a} ne {b} ko kaske hug kiya. Ab sab theek hai 🌸",
                  "🤗 {b}, {a} ki taraf se ek warm hug! ☁️"],
        "self": "🥺 {a}, khud ko hug? Aao, MoodBloom hug de deta hai!",
        "bot": "🥰 Aww {a}! Thank you, ye lo meri taraf se bhi ek jhappi!",
    },
    "kiss": {
        "emoji": "😘", "api": "kiss",
        "texts": ["😘 {a} ne {b} ko ek sweet si kiss di! 💋",
                  "💋 {a} ne {b} ko pyaar se kiss kiya 🌹",
                  "😚 {b}, {a} ne aapko flying kiss bheji hai! ✨"],
        "self": "😳 {a}, khud ko kiss? Chalo, MoodBloom ki taraf se ek flying kiss! 😘",
        "bot": "😳 Aww {a}! Itna pyaar… ye lo ek flying kiss wapas! 😘",
    },
    "gift": {
        "emoji": "🎁", "api": None,
        "texts": ["🎁 {a} ne {b} ko ek pyaara sa gift diya! ✨",
                  "🎀 {b}, {a} aapke liye ek surprise gift laaye hain! 🎁",
                  "🎁 {a} ne {b} ko gift thama diya. Khol ke dekho! 😍"],
        "self": "🎁 {a}, khud ko gift? Koi baat nahi, ye lo MoodBloom ki taraf se! 💝",
        "bot": "🥹 Aww {a}, mere liye gift? Thank you! Ye lo badle me ek gift 🎁",
    },
    "chocolate": {
        "emoji": "🍫", "api": None,
        "texts": ["🍫 {a} ne {b} ko ek meethi si chocolate di! 😋",
                  "🍫 {b}, {a} ki taraf se chocolate! Muh meetha karo 🍬",
                  "🍫 {a} ne {b} ko chocolate di. Smile please! 😊"],
        "self": "🍫 {a}, khud hi kha rahe ho? Chalo, MoodBloom bhi ek chocolate deta hai! 😋",
        "bot": "🍫 Thank you {a}! Meethi chocolate ke badle meri taraf se bhi ek 😋",
    },
    "surprise": {
        "emoji": "🎉", "api": None,
        "texts": ["🎉 {a} ne {b} ko surprise de diya! 😲✨",
                  "🎊 Surprise! {a} ne {b} ke liye kuch special plan kiya hai 🎈",
                  "😱 {b}, {a} ne aapko big surprise diya! 🎉"],
        "self": "🎉 {a}, khud ko surprise? Chalo MoodBloom ki taraf se surprise! 🎈",
        "bot": "😲 Surprise mere liye? Thank you {a}! Badle me aapke liye bhi ek surprise 🎉",
    },
    "heart": {
        "emoji": "❤️", "api": "cuddle",
        "texts": ["❤️ {a} ne {b} ko apna dil de diya! 💖",
                  "💖 {a} ne {b} ko dher saara pyaar bheja! 💞",
                  "💝 {b}, {a} ki taraf se ek pyaara sa heart! ❤️"],
        "self": "💗 {a}, khud se pyaar karna achhi baat hai! MoodBloom ki taraf se bhi ek heart ❤️",
        "bot": "🥰 Aww {a}, meri taraf se bhi dher saara pyaar! ❤️",
    },
}
USAGE = ("💞 Kisi ke message par reply karke likho:\n"
         "/hug  /kiss  /gift  /chocolate  /surprise  /heart")

_last_use: dict[int, float] = {}
_sticker_cache: dict[str, list[str]] | None = None


# ------------------------------------------------------------------ media pool

def _load_pool() -> dict:
    try:
        data = json.loads(POOL_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_pool(pool: dict) -> None:
    POOL_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = POOL_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(pool, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(POOL_FILE)


def _norm_emoji(value: str) -> str:
    return (value or "").replace("\ufe0f", "")


async def _animated_stickers(bot) -> dict[str, list[str]]:
    global _sticker_cache
    if _sticker_cache is not None:
        return _sticker_cache
    cache: dict[str, list[str]] = {}
    try:
        sticker_set = await bot.get_sticker_set(ANIMATED_SET)
        for sticker in sticker_set.stickers:
            cache.setdefault(_norm_emoji(sticker.emoji), []).append(sticker.file_id)
    except TelegramError as exc:
        print("Social actions: animated emoji set unavailable:", exc)
    _sticker_cache = cache
    return cache


async def _gif_url(endpoint: str) -> str | None:
    if GIF_API in ("off", "none", "0", "") or not endpoint:
        return None
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            response = await client.get(f"https://nekos.best/api/v2/{endpoint}")
            response.raise_for_status()
            return response.json()["results"][0]["url"]
    except Exception as exc:
        print("Social actions: GIF API skipped:", exc)
        return None


async def _pick_media(bot, action: str) -> tuple[str, str] | None:
    """Return ("animation"|"sticker", file_id_or_url) or None."""
    spec = ACTIONS[action]
    pool = _load_pool().get(action) or []
    if pool:
        item = random.choice(pool)
        return item["type"], item["file_id"]
    url = await _gif_url(spec["api"])
    if url:
        return "animation", url
    stickers = (await _animated_stickers(bot)).get(_norm_emoji(spec["emoji"]))
    if stickers:
        return "sticker", random.choice(stickers)
    return None


# ------------------------------------------------------------------ commands

def _compose(template: str, giver: User, receiver: User | None) -> EntityText:
    et = EntityText()
    for part in _split(template):
        if part == "{a}":
            et.mention(giver)
        elif part == "{b}" and receiver is not None:
            et.mention(receiver)
        else:
            et.add(part)
    return et


def _split(template: str) -> list[str]:
    import re
    return [p for p in re.split(r"(\{a\}|\{b\})", template) if p]


async def action_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message, sender = update.effective_message, update.effective_user
    if not message or not sender:
        return
    raw = (message.text or "").split()[0].lstrip("/").split("@")[0].lower()
    action = ALIASES.get(raw, raw)
    spec = ACTIONS.get(action)
    if not spec:
        return
    target_msg = message.reply_to_message
    if not target_msg or not target_msg.from_user:
        await message.reply_text(f"{spec['emoji']} Pehle jisko dena hai uske message par reply karo, phir /{action} likho.\n\n{USAGE}")
        return
    now = _time.time()
    if now - _last_use.get(sender.id, 0) < COOLDOWN_SECONDS:
        return
    _last_use[sender.id] = now

    target = target_msg.from_user
    bot_user = context.bot.bot
    if target.is_bot and target.id != bot_user.id:
        await message.reply_text("🤖 Dusre bots ko ye sab nahi chahiye, kisi insaan ko do 😄")
        return
    if target.id == sender.id:
        et = _compose(spec["self"], sender, None)
    elif target.id == bot_user.id:
        et = _compose(spec["bot"], sender, None)
    else:
        et = _compose(random.choice(spec["texts"]), sender, target)

    reply_to = target_msg.message_id if target.id not in (sender.id, bot_user.id) else message.message_id
    media = await _pick_media(context.bot, action)
    try:
        if media and media[0] == "animation":
            try:
                await context.bot.send_animation(
                    message.chat_id, media[1], caption=et.text, caption_entities=et.entities,
                    reply_to_message_id=reply_to, allow_sending_without_reply=True)
                return
            except TelegramError as exc:
                print("Social actions: GIF send failed, falling back:", exc)
                stickers = (await _animated_stickers(context.bot)).get(_norm_emoji(spec["emoji"]))
                media = ("sticker", random.choice(stickers)) if stickers else None
        if media and media[0] == "sticker":
            try:
                sent = await context.bot.send_sticker(
                    message.chat_id, media[1], reply_to_message_id=reply_to,
                    allow_sending_without_reply=True)
                await context.bot.send_message(
                    message.chat_id, et.text, entities=et.entities,
                    reply_to_message_id=sent.message_id, allow_sending_without_reply=True)
                return
            except TelegramError as exc:
                print("Social actions: sticker send failed, text only:", exc)
        await context.bot.send_message(
            message.chat_id, et.text, entities=et.entities,
            reply_to_message_id=reply_to, allow_sending_without_reply=True)
    except TelegramError as exc:
        print("Social actions error:", exc)


async def addmedia_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    import owner_tools
    message, user = update.effective_message, update.effective_user
    if not message or not user or not owner_tools.is_owner(user.id):
        if message:
            await message.reply_text("⛔ Ye command sirf bot owner ke liye hai.")
        return
    cmd = (message.text or "").split()[0].lstrip("/").split("@")[0].lower()
    action = ALIASES.get((context.args[0].lower() if context.args else ""), (context.args[0].lower() if context.args else ""))
    if action not in ACTIONS:
        await message.reply_text("Use: sticker/GIF par reply karke /addmedia <hug|kiss|gift|chocolate|surprise|heart>\n"
                                 "Saaf karne ke liye: /clearmedia <action>")
        return
    pool = _load_pool()
    if cmd == "clearmedia":
        pool.pop(action, None)
        _save_pool(pool)
        await message.reply_text(f"🧹 {action} ka media pool khaali kar diya.")
        return
    source = message.reply_to_message
    item = None
    if source and source.sticker:
        item = {"type": "sticker", "file_id": source.sticker.file_id}
    elif source and source.animation:
        item = {"type": "animation", "file_id": source.animation.file_id}
    if not item:
        await message.reply_text("Kisi sticker ya GIF par reply karke ye command do.")
        return
    entries = pool.setdefault(action, [])
    if all(e["file_id"] != item["file_id"] for e in entries):
        entries.append(item)
    _save_pool(pool)
    await message.reply_text(f"✅ {action} me add ho gaya. Ab is action ke {len(entries)} media hain.")


def register_handlers(application: Application) -> None:
    names = list(ACTIONS) + list(ALIASES)
    application.add_handler(CommandHandler(names, action_command))
    application.add_handler(CommandHandler(["addmedia", "clearmedia"], addmedia_command))
