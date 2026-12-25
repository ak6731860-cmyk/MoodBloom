"""Cute social commands — reply to someone and use:

  /hug /kiss /heart /gift /chocolate /surprise /teddy /rose /cake /coffee
  /pat /cuddle /highfive /tickle /slap /punch      (slap/punch = friendly mazaak)

The bot posts "<you> ne <them> ko ... diya" (real mentions) plus a sticker/GIF.

Media sources, first one that works wins:
  1. Owner-curated pool   – owner replies to a sticker/GIF with  /addmedia <action>
  2. Online GIF API       – for actions that have one (SOCIAL_GIF_API=off disables)
  3. Telegram animated-emoji stickers
  4. Text only (a command never fails because media is unavailable)
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import time as _time
from datetime import datetime
from pathlib import Path

import httpx
from telegram import Update, User
from telegram.error import TelegramError
from telegram.ext import Application, CommandHandler, ContextTypes

import config
from text_entities import EntityText

DATA_DIR = Path(config.DATA_FILE).parent
POOL_FILE = DATA_DIR / "social_media.json"
STATS_FILE = DATA_DIR / "social_stats.json"
GIF_API = os.getenv("SOCIAL_GIF_API", "nekos").lower()
ANIMATED_SET = os.getenv("SOCIAL_STICKER_SET", "AnimatedEmojies")
COOLDOWN_SECONDS = 4

ALIASES = {"chocklate": "chocolate", "choco": "chocolate", "surprize": "surprise",
           "hearts": "heart", "love": "heart", "teddybear": "teddy", "flower": "rose",
           "headpat": "pat", "hi5": "highfive", "chai": "coffee"}

# {a} = giver, {b} = receiver.  "unit" is used in the running counter line.
ACTIONS: dict[str, dict] = {
    "hug": {
        "emoji": "🤗", "banner": "🤗💞🤗💞🤗", "api": "hug", "unit": "hugs", "desc": "Pyaari si jhappi 🤗",
        "texts": ["{a} ne {b} ko pyaari si jhappi di! 💞",
                  "{a} ne {b} ko kaske hug kiya. Ab sab theek hai 🌸",
                  "{b}, {a} ki taraf se ek warm hug! ☁️"],
        "self": "🥺 {a}, khud ko hug? Aao, MoodBloom hug de deta hai!",
        "bot": "🥰 Aww {a}! Thank you, ye lo meri taraf se bhi ek jhappi!",
    },
    "kiss": {
        "emoji": "😘", "banner": "😘💋😘💋😘", "api": "kiss", "unit": "kisses", "desc": "Sweet si kiss 😘",
        "texts": ["{a} ne {b} ko ek sweet si kiss di! 💋",
                  "{a} ne {b} ko pyaar se kiss kiya 🌹",
                  "{b}, {a} ne aapko flying kiss bheji hai! ✨"],
        "self": "😳 {a}, khud ko kiss? Chalo, MoodBloom ki taraf se ek flying kiss! 😘",
        "bot": "😳 Aww {a}! Itna pyaar… ye lo ek flying kiss wapas! 😘",
    },
    "heart": {  # special: random heart colour + love meter, see _heart_extras
        "emoji": "❤️", "banner": "💖💗💓💞💓💗💖", "api": "cuddle", "unit": "hearts", "desc": "Dil + Love meter ❤️",
        "texts": ["{a} ne {b} ko apna dil de diya!",
                  "{a} ne {b} ko dher saara pyaar bheja!",
                  "{b}, {a} ki taraf se ek pyaara sa dil!"],
        "self": "💗 {a}, khud se pyaar karna achhi baat hai! MoodBloom ki taraf se bhi ek heart ❤️",
        "bot": "🥰 Aww {a}, meri taraf se bhi dher saara pyaar! ❤️",
    },
    "gift": {
        "emoji": "🎁", "banner": "🎁✨🎀✨🎁", "api": None, "unit": "gifts", "desc": "Surprise gift 🎁",
        "texts": ["{a} ne {b} ko ek pyaara sa gift diya! ✨",
                  "{b}, {a} aapke liye ek surprise gift laaye hain! 🎁",
                  "{a} ne {b} ko gift thama diya. Khol ke dekho! 😍"],
        "self": "🎁 {a}, khud ko gift? Koi baat nahi, ye lo MoodBloom ki taraf se! 💝",
        "bot": "🥹 Aww {a}, mere liye gift? Thank you! Ye lo badle me ek gift 🎁",
    },
    "chocolate": {
        "emoji": "🍫", "banner": "🍫🍬🍫🍬🍫", "api": None, "unit": "chocolates", "desc": "Meethi chocolate 🍫",
        "texts": ["{a} ne {b} ko ek meethi si chocolate di! 😋",
                  "{b}, {a} ki taraf se chocolate! Muh meetha karo 🍬",
                  "{a} ne {b} ko chocolate di. Smile please! 😊"],
        "self": "🍫 {a}, khud hi kha rahe ho? Chalo, MoodBloom bhi ek chocolate deta hai! 😋",
        "bot": "🍫 Thank you {a}! Meethi chocolate ke badle meri taraf se bhi ek 😋",
    },
    "surprise": {
        "emoji": "🎉", "banner": "🎉🎊🎈🎊🎉", "api": None, "unit": "surprises", "desc": "Big surprise 🎉",
        "texts": ["{a} ne {b} ko surprise de diya! 😲✨",
                  "Surprise! {a} ne {b} ke liye kuch special plan kiya hai 🎈",
                  "😱 {b}, {a} ne aapko big surprise diya!"],
        "self": "🎉 {a}, khud ko surprise? Chalo MoodBloom ki taraf se surprise! 🎈",
        "bot": "😲 Surprise mere liye? Thank you {a}! Badle me aapke liye bhi ek surprise 🎉",
    },
    "teddy": {
        "emoji": "🧸", "banner": "🧸🤎🧸🤎🧸", "api": None, "unit": "teddies", "desc": "Cute teddy bear 🧸",
        "texts": ["{a} ne {b} ko ek cute si teddy bear gift ki! 🧸",
                  "{b}, {a} ne aapke liye soft-soft teddy bheji hai! 🧸💕",
                  "{a} ne {b} ko teddy thama di — ab akelapan nahi rahega 🤎"],
        "self": "🧸 {a}, khud ko teddy? Koi baat nahi, ye lo MoodBloom ki taraf se ek pyaari teddy!",
        "bot": "🥹 Mere liye teddy? {a}, aap bahut sweet ho! Badle me meri taraf se bhi ek 🧸",
    },
    "rose": {
        "emoji": "🌹", "banner": "🌹🌷🌹🌷🌹", "api": None, "unit": "roses", "desc": "Gulab ka phool 🌹",
        "texts": ["{a} ne {b} ko ek khoobsurat gulab diya! 🌹",
                  "{b}, {a} ki taraf se ek rose — dil se! 🌹✨",
                  "{a} ne {b} ke liye phoolon ka guldasta bheja 💐"],
        "self": "🌹 {a}, khud ko rose? Aap isi layak ho! MoodBloom ki taraf se ek gulab 💐",
        "bot": "🌹 Aww {a}, thank you! Ye lo badle me ek rose 💐",
    },
    "cake": {
        "emoji": "🎂", "banner": "🎂🕯️🎂🕯️🎂", "api": None, "unit": "cakes", "desc": "Cake slice 🎂",
        "texts": ["{a} ne {b} ko ek yummy cake diya! 🎂",
                  "{b}, {a} ne aapke liye cake kaat diya — party time! 🥳",
                  "{a} ne {b} ko cake ka sabse bada slice diya 🍰"],
        "self": "🎂 {a}, akele cake? Chalo MoodBloom bhi share karta hai! 🍰",
        "bot": "🎂 Cake mere liye? Thank you {a}! Aaiye saath me khate hain 🍰",
    },
    "coffee": {
        "emoji": "☕", "banner": "☕🍪☕🍪☕", "api": None, "unit": "coffees", "desc": "Chai / coffee ☕",
        "texts": ["{a} ne {b} ko garma-garam coffee pilayi! ☕",
                  "{b}, {a} ki taraf se ek chai-coffee break! ☕🍪",
                  "{a} ne {b} ke liye special chai bana di 🫖"],
        "self": "☕ {a}, khud ke liye coffee? Thodi si break zaroori hai! MoodBloom bhi saath hai ☕",
        "bot": "☕ Thank you {a}! Chai pe charcha karte hain 🍪",
    },
    "pat": {
        "emoji": "🫶", "banner": "🫶✨🫶✨🫶", "api": "pat", "unit": "pats", "desc": "Sir par pyaar se pat 🫶",
        "texts": ["{a} ne {b} ke sir par pyaar se pat kiya 🫶",
                  "{b}, {a} ne aapko good-job wala headpat diya! ✨",
                  "{a} ne {b} ko pat-pat kiya. Sab theek ho jayega 🌸"],
        "self": "🫶 {a}, khud ko pat? Aao MoodBloom pat kar deta hai. Aap bahut achha kar rahe ho!",
        "bot": "🥹 Aww {a}, pat-pat! Thank you!",
    },
    "cuddle": {
        "emoji": "🥰", "banner": "🥰💕🥰💕🥰", "api": "cuddle", "unit": "cuddles", "desc": "Cozy cuddle 🥰",
        "texts": ["{a} ne {b} ko kasa ke cuddle kiya 🥰",
                  "{a} aur {b} ab cozy cuddle mode me hain 🛋️💕",
                  "{b}, {a} ki taraf se ek warm cuddle ☁️"],
        "self": "🥰 {a}, khud ko cuddle? Aao MoodBloom ke saath cuddle karo!",
        "bot": "🥰 Aww {a}! Cuddle accepted 💕",
    },
    "highfive": {
        "emoji": "🙌", "banner": "🙌🎉🙌🎉🙌", "api": "highfive", "unit": "high-fives", "desc": "High five 🙌",
        "texts": ["{a} ne {b} ko zordaar high five diya! 🙌",
                  "{a} aur {b} — high five! Kya baat hai! ✋✨",
                  "🙌 {b}, {a} ne aapko high five maara!"],
        "self": "🙌 {a}, khud se high five? Chalo MoodBloom ke saath! ✋",
        "bot": "🙌 High five {a}! ✋✨",
    },
    "tickle": {
        "emoji": "🤭", "banner": "🤭😂🤭😂🤭", "api": "tickle", "unit": "tickles", "desc": "Gudgudi 🤭",
        "texts": ["{a} ne {b} ko gudgudi kar di! 😂",
                  "{b}, {a} ne aapko tickle kar diya — hasi nahi rukegi 🤭",
                  "{a} ne {b} ko gudgudi karke hasa diya 😆"],
        "self": "🤭 {a}, khud ko gudgudi? Kaam nahi karti! MoodBloom kar deta hai 😆",
        "bot": "😂 Hahaha {a}, ruko! Gudgudi ho rahi hai!",
    },
    "slap": {
        "emoji": "👋", "banner": "👋💥👋💥👋", "api": "slap", "unit": "slaps", "desc": "Mazaak wala thappad 👋",
        "texts": ["👋 {a} ne {b} ko halka sa thappad maara! (mazaak me 😄)",
                  "💥 Chat! {a} ne {b} ko funny slap diya 😂",
                  "{a} ne {b} ko pyaar se thappad jad diya — dost log hain 😅"],
        "self": "😅 {a}, khud ko slap? Arre aise nahi! Ye lo MoodBloom ki taraf se ek teddy 🧸",
        "bot": "🥺 Mujhe kyun, {a}? Main to bas pyaar baantta hoon! Ye lo teddy 🧸",
    },
    "punch": {
        "emoji": "👊", "banner": "👊💥👊💥👊", "api": "punch", "unit": "punches", "desc": "Friendly punch 👊",
        "texts": ["👊 {a} ne {b} ko friendly punch maara! (mazaak me 😄)",
                  "💥 Dhishoom! {a} ne {b} ko funny punch diya 😂",
                  "{a} ne {b} ko dost wala halka punch maara 😎"],
        "self": "😅 {a}, khud ko punch? Rehne do! Ye lo MoodBloom ki taraf se hug 🤗",
        "bot": "🥺 Mujhe punch? {a}, main to dost hoon! Ye lo hug 🤗",
    },
}

HEARTS = [("❤️", "laal"), ("🧡", "orange"), ("💛", "peela"), ("💚", "hara"),
          ("💙", "neela"), ("💜", "jamuni"), ("🩷", "gulabi"), ("🤍", "safed")]

_last_use: dict[int, float] = {}
_sticker_cache: dict[str, list[str]] | None = None
_stats_cache: dict | None = None


def command_menu() -> list[tuple[str, str]]:
    """(command, description) pairs for Telegram's command menu."""
    return [(name, spec["desc"][:60]) for name, spec in ACTIONS.items()] + [("fun", "All fun commands")]


def help_text() -> str:
    lines = ["💞 FUN COMMANDS", "Kisi ke message par reply karke likho:", ""]
    lines += [f"/{name} — {spec['desc']}" for name, spec in ACTIONS.items()]
    lines += ["", "Bina reply ke command doge to bot yaad dila dega 😊"]
    return "\n".join(lines)


# ------------------------------------------------------------------ storage

def _read(path: Path, default):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, type(default)) else default
    except (OSError, json.JSONDecodeError):
        return default


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def _bump_received(user_id: int, action: str) -> int:
    global _stats_cache
    if _stats_cache is None:
        _stats_cache = _read(STATS_FILE, {})
    entry = _stats_cache.setdefault(str(user_id), {})
    entry[action] = int(entry.get(action, 0)) + 1
    _write(STATS_FILE, _stats_cache)
    return entry[action]


# ------------------------------------------------------------------ media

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


async def _gif_url(endpoint: str | None) -> str | None:
    if not endpoint or GIF_API in ("off", "none", "0", ""):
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
    spec = ACTIONS[action]
    pool = _read(POOL_FILE, {}).get(action) or []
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


# ------------------------------------------------------------------ text

def _add_template(et: EntityText, template: str, giver: User, receiver: User | None) -> None:
    for part in (p for p in re.split(r"(\{a\}|\{b\})", template) if p):
        if part == "{a}":
            et.mention(giver)
        elif part == "{b}" and receiver is not None:
            et.mention(receiver)
        else:
            et.add(part)


def _love_percent(a: int, b: int) -> int:
    seed = f"{min(a, b)}-{max(a, b)}-{datetime.now().date().isoformat()}"
    return int(hashlib.sha256(seed.encode()).hexdigest()[:8], 16) % 101


def _love_tier(percent: int) -> str:
    if percent >= 90:
        return "Made for each other! 💍"
    if percent >= 70:
        return "Bahut pyaara bond! 💞"
    if percent >= 40:
        return "Dosti pakki hai 🤝"
    return "Thoda aur time do, pyaar badhega 🌱"


def build_message(action: str, giver: User, receiver: User, count: int | None = None) -> EntityText:
    spec = ACTIONS[action]
    et = EntityText().add(spec["banner"] + "\n")
    if action == "heart":
        heart, colour = random.choice(HEARTS)
        et.add(f"{heart} ")
        _add_template(et, random.choice(spec["texts"]), giver, receiver)
        et.add(f" ({colour} dil)")
        percent = _love_percent(giver.id, receiver.id)
        filled = round(percent / 10)
        et.add(f"\n\n💘 Pyaar meter: {'❤️' * filled}{'🤍' * (10 - filled)} {percent}%")
        et.add(f"\n✨ {_love_tier(percent)}")
    else:
        _add_template(et, random.choice(spec["texts"]), giver, receiver)
    if count:
        et.add("\n\n📊 ").mention(receiver).add(f" ko ab tak kul {count} {spec['unit']} mil chuke hain")
    return et


def _special_message(action: str, key: str, giver: User) -> EntityText:
    spec = ACTIONS[action]
    et = EntityText().add(spec["banner"] + "\n")
    _add_template(et, spec[key], giver, None)
    return et


# ------------------------------------------------------------------ commands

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
        await message.reply_text(
            f"{spec['emoji']} Jisko dena hai uske message par reply karke /{action} likho.\n\n"
            "Saari fun commands: /fun")
        return
    now = _time.time()
    if now - _last_use.get(sender.id, 0) < COOLDOWN_SECONDS:
        return
    _last_use[sender.id] = now

    target = target_msg.from_user
    bot_user = context.bot.bot
    reply_to = message.message_id
    if target.is_bot and target.id != bot_user.id:
        await message.reply_text("🤖 Dusre bots ko ye sab nahi chahiye, kisi insaan ko do 😄")
        return
    if target.id == sender.id:
        et = _special_message(action, "self", sender)
    elif target.id == bot_user.id:
        et = _special_message(action, "bot", sender)
    else:
        try:
            count = _bump_received(target.id, action)
        except OSError:
            count = None
        et = build_message(action, sender, target, count)
        reply_to = target_msg.message_id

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


async def fun_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message:
        await update.effective_message.reply_text(help_text())


async def addmedia_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message, user = update.effective_message, update.effective_user
    if not message or not user:
        return
    if not config.is_owner(user.id):
        await message.reply_text("⛔ Ye command sirf bot owner ke liye hai.")
        return
    cmd = (message.text or "").split()[0].lstrip("/").split("@")[0].lower()
    arg = context.args[0].lower() if context.args else ""
    action = ALIASES.get(arg, arg)
    if action not in ACTIONS:
        await message.reply_text(
            "Use: sticker/GIF par reply karke /addmedia <action>\n"
            "Actions: " + ", ".join(ACTIONS) + "\nSaaf karne ke liye: /clearmedia <action>")
        return
    pool = _read(POOL_FILE, {})
    if cmd == "clearmedia":
        pool.pop(action, None)
        _write(POOL_FILE, pool)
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
    _write(POOL_FILE, pool)
    await message.reply_text(f"✅ {action} me add ho gaya. Is action ke ab {len(entries)} media hain.")


def register_handlers(application: Application) -> None:
    application.add_handler(CommandHandler(list(ACTIONS) + list(ALIASES), action_command))
    application.add_handler(CommandHandler(["fun", "socialhelp"], fun_command))
    application.add_handler(CommandHandler(["addmedia", "clearmedia"], addmedia_command))
