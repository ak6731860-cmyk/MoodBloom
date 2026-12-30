"""Fun pack — roast, compliment, kundli, truth/dare, would-you-rather, wanted poster,
certificate, quote card, thought/fun-fact, easter eggs, /askme and secret admirer.

All roasts are gentle and meant for friends. Anonymous messages have rate limits,
a Block button and a link filter, so they can't be used for harassment.
"""
from __future__ import annotations

import random
import re
import time as _time
import uuid

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import TelegramError
from telegram.ext import (
    Application, ApplicationHandlerStop, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters,
)

import cards
import common
import config
from common import JsonStore, header
from text_entities import EntityText

store = JsonStore("funpack.json")
for _k in ("wyr", "anon", "blocked", "dare_done"):
    store.data.setdefault(_k, {})

ROASTS = [
    "{b} itne slow hain ki 'loading…' bhi unse tez chalta hai 🐢",
    "{b} ka phone 100% charged rehta hai — kyunki reply dene ka time hi nahi milta 🔋",
    "{b} ki wake-up alarm bhi bolta hai: 'bhai, main thak gaya' ⏰",
    "{b} jab 'abhi aa raha hoon' bolte hain, matlab agle hafte 😂",
    "{b} itne cool hain ki AC bhi unse tips leta hai ❄️",
    "{b} ka sense of direction: Google Maps bhi 'ab aap khud dekh lo' bol deta hai 🗺️",
    "{b} ka dimaag 100 tabs khola rakhta hai, aur sab 'not responding' 💻",
    "{b} itne lazy hain ki sapne bhi 'kal dekhte hain' bolke aate hain 😴",
    "{b} ki selfies me camera bhi bolta hai: 'main to bas dekh raha hoon, ab aap jaano' 📸",
    "{b} ka WiFi password yaad rehta hai, par kal ka homework nahi 📶",
]
COMPLIMENTS = [
    "{b}, aapki smile se mood ka weather hamesha sunny ho jata hai ☀️",
    "{b}, aap jaise log duniya ko thoda aur achha bana dete hain 🌸",
    "{b}, aapki baatein dil ko sukoon deti hain 💖",
    "{b} ki energy bhari mehfil me bhi alag hi chamakti hai ✨",
    "{b}, aap bahut caring ho — ye sab notice karte hain 🤗",
    "{b} ka sense of humor top-class hai 😄",
    "{b}, aap par bharosa karna bahut aasaan hai 🫶",
    "{b} jahan hote hain, wahan vibes apne aap achhi ho jaati hain 🌈",
]
KUNDLI_WHEN = ["Agle 3 din me", "Is hafte ke end tak", "Kal subah", "Parso raat ko", "Mahine ke end tak", "Aaj shaam tak"]
KUNDLI_WHAT = [
    "aapko ek mazedaar surprise milega 🎁", "aap samosa khayenge 🥟", "koi purana dost message karega 📱",
    "aap ek bahut achha idea sochenge 💡", "chai ka kuch alag hi maza aayega ☕", "aapko free ka compliment milega 💐",
    "aap kisi ko hasa denge 😂", "aapka mood ekdum top hoga 🌈", "koi aapki taarif karega ✨", "aapko neend aur wifi dono milenge 😴📶",
]
KUNDLI_LUCKY = ["7", "11", "3", "21", "9", "5", "14"]
KUNDLI_COLOR = ["gulabi 🌸", "neela 💙", "peela 💛", "hara 💚", "jamuni 💜", "laal ❤️", "safed 🤍"]
TRUTHS = [
    "Aapka sabse embarrassing moment kaunsa tha?", "Aapne aakhri baar jhooth kab bola aur kyun?",
    "Aapka sabse bada darr kya hai?", "Is group me aap kis par sabse zyada bharosa karte ho?",
    "Aapki sabse ajeeb habit kya hai?", "Aapka pehla crush kaun tha (naam nahi, bas kaisa tha)?",
    "Aapne kabhi kisi ka gift re-gift kiya hai?", "Aapka sabse bada guilty pleasure kya hai?",
    "Last time kab roye the aur kyun?", "Agar ek din invisible ho jao to pehla kaam kya karoge?",
    "Aapki phone gallery ki sabse funny photo kaunsi hai?", "Aap kis cheez me sabse zyada paise waste karte ho?",
    "Aapka sabse weird sapna kya tha?", "Kisi dost ke baare me ek achhi baat batao.",
    "Aapko kis bachpan ki cheez ki sabse zyada yaad aati hai?",
]
DARES = [
    "Group me apni sabse purani selfie bhejo 📸", "Ek line ki shayari likho abhi 📝", "Agle 10 min tak sirf emojis me baat karo 😎",
    "Kisi purane dost ko 'hi' message karo 👋", "Apne favourite gaane ki 2 lines type karo 🎵", "Group ke kisi ek bande ko compliment do 💖",
    "Apni voice me 'Good Morning' ka voice note bhejo 🎤", "Apne naam se ek rhyming line banao", "Ek funny face ki selfie bhejo 🤪",
    "Apna favourite emoji aur uski wajah batao", "Ek riddle poochho jisko koi solve na kar sake 🧩", "Paani ka ek bada glass piyo aur 'done' likho 💧",
    "Apna current mood ek GIF/sticker me dikhao", "Agle message me sirf Hinglish ki jagah poori English bolo 😄", "Ek dost ko /hug bhejo 🤗",
]
WYR = [
    ("Hamesha subah jaldi uthna", "Hamesha raat bhar jaagna"), ("Chai", "Coffee"), ("Mountains", "Beach"),
    ("Past me ghoomna", "Future me ghoomna"), ("Sab kuch free ho par ghar chhota", "Ghar bada par sab kuch mehenga"),
    ("Udna seekh jao", "Invisible ho jao"), ("Hamesha sach bolna", "Hamesha ek ke badle do compliment dena"),
    ("Movie theatre", "Ghar par OTT"), ("Pizza", "Biryani"), ("Bina phone ek hafta", "Bina music ek hafta"),
    ("Raat ko party", "Din me picnic"), ("Pet billi", "Pet kutta"), ("Bahut paise par akela", "Kam paise par dher saare dost"),
    ("Hamesha thand", "Hamesha garmi"), ("Sapne me jeena", "Sach me jeena"),
]
THOUGHTS = [
    "Chhoti si muskurahat bhi kisi ka poora din bana sakti hai. 🌸", "Aaj ka din kal ki yaad ban jaayega — use khoobsurat banao. ✨",
    "Khud par bharosa rakho, rasta apne aap banega. 🌈", "Thak jao to ruko, haar mat maano. 💪",
    "Achhe dost woh hain jo bina bole samajh jaate hain. 🫶", "Har subah ek nayi kahani ka pehla panna hai. 📖",
    "Jo aaj mushkil lagta hai, kal ki taqat banega. 🔥", "Dusron ke saath kind raho — ye free hai par keemti hai. 💖",
    "Dheere chalna theek hai, bas rukna mat. 🐢", "Khush rehna ek decision hai, roz lena padta hai. ☀️",
    "Chhoti jeet bhi celebrate karo. 🎉", "Aapki zaroorat se zyada aap kaafi ho. 🌟",
]
FACTS = [
    "Shahad kabhi kharab nahi hota — mummies ke saath mile 3000 saal purane shahad bhi khane layak the! 🍯",
    "Octopus ke 3 dil hote hain. 🐙", "Kele me radioactive potassium hota hai — par bilkul safe! 🍌",
    "Insaan ki aankh 1 crore se zyada colours pehchaan sakti hai. 👁️", "Dolphins ek-dusre ko naam se bulate hain. 🐬",
    "Bijli ki kadak garam hoti hai — Sooraj ki surface se 5 guna! ⚡", "Cats apni zindagi ka 70% sote hain. 😺",
    "Venus par ek din uske saal se bada hota hai. 🪐", "Hathi kabhi kuch bhoolta nahi — ye sach hai! 🐘",
    "Aapka dil din bhar me ~1 lakh baar dhadakta hai. ❤️", "Pani ke andar sound hawa se 4 guna tez chalti hai. 🌊",
    "Strawberry asal me berry nahi hota, par kela hota hai! 🍓",
]
CRIMES = ["Saare samosas chura liye", "Subah 5 baje alarm band karke so gaye", "Group me 'okay' likhke gayab ho gaye",
          "Kal ka reply aaj tak nahi diya", "Sabka pizza ka last slice kha gaye", "WiFi ka password kisi ko nahi bataya",
          "Bina bataye mute karke so gaye", "Itni acting ki Oscar bhi darr gaya"]
BOUNTIES = ["1,00,000 coins", "50 samosas", "10,000 chai cups", "1 crore smiles", "5,000 hugs", "999 pizzas"]
CERT_TITLES = [
    ("Sabse Bada Bhukkad", "Khaane ke liye hamesha sabse pehle ready rehne ke liye."),
    ("King of Late Replies", "Message ka jawab dene me sabse patience rakhne ke liye."),
    ("Chai Champion", "Chai ke prati atoot vishwas aur samarpan ke liye."),
    ("Meme Master", "Sahi waqt par sahi meme bhejne ki kala ke liye."),
    ("Nind Ka Badshah", "Kahin bhi, kabhi bhi so jaane ki mahaan pratibha ke liye."),
    ("Group Ka Sunshine", "Mood ko hamesha bright rakhne ke liye."),
    ("Selfie Superstar", "Har angle se muskurane ke liye."),
]
EGGS = [
    (re.compile(r"\b(i love you|love you|luv u)\b.*\bbot\b|\bbot\b.*\b(i love you|love you)\b", re.I),
     ["🥰 Aww! Main bhi aapse bahut pyaar karta hoon!", "💖 Dil jeet liya aapne! Ye lo ek virtual hug 🤗"], 1.0, 120),
    (re.compile(r"\b(thank you|thanks|shukriya)\b.*\bbot\b|\bbot\b.*\b(thank you|thanks|shukriya)\b", re.I),
     ["😊 Koi baat nahi! Aapki khushi hi meri khushi.", "🌸 Hamesha haazir hoon!"], 1.0, 120),
    (re.compile(r"\b(good morning|gm|suprabhat)\b", re.I),
     ["🌅 Good morning! Aaj ka din aapke naam ✨", "☕ Subah ho gayi mamu! Chai pi lo 😄", "🌞 Rise & shine! Aaj kuch achha hoga."], 0.25, 1800),
    (re.compile(r"\b(good night|gn|shubh ratri)\b", re.I),
     ["🌙 Good night! Sapne me bhi muskurana 😴", "⭐ Sweet dreams! Kal milte hain."], 0.25, 1800),
    (re.compile(r"\bbot (so ja|sleep|so gaya)\b", re.I), ["😴 Zzz... nahi nahi, main to hamesha jaag raha hoon!"], 1.0, 300),
    (re.compile(r"\b(i am sad|main udaas|udaas hoon|feeling low)\b", re.I),
     ["🫂 Ye lo ek bada hug. Chaho to /mood me batao — main yahin hoon 💗"], 0.6, 900),
]
URL_RE = re.compile(r"(https?://|www\.|t\.me/|@\w{4,})", re.I)


# ------------------------------------------------------------------ small helpers

def _target_or_self(update: Update):
    return common.reply_target(update) or update.effective_user


async def _avatar(bot, uid):
    try:
        import welcome_engine
        return await welcome_engine._fetch_avatar(bot, uid)
    except Exception:
        return None


def _line(template: str, user, head: str = "") -> EntityText:
    """head + template with {b} replaced by a clickable mention of `user`."""
    et = EntityText()
    if head:
        et.add(head)
    for part in (p for p in re.split(r"(\{b\})", template) if p):
        if part == "{b}":
            et.mention(user)
        else:
            et.add(part)
    return et


async def _reply(update: Update, et: EntityText, markup=None) -> None:
    await update.effective_message.reply_text(et.text, entities=et.entities, reply_markup=markup)


# ------------------------------------------------------------------ text fun

async def roast_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    target = _target_or_self(update)
    if target.is_bot:
        return await update.effective_message.reply_text("🤖 Bot ko roast? Main to perfect hoon 😎")
    if common.on_cooldown(f"roast{update.effective_user.id}", 6):
        return
    common.remember(target)
    et = _line(random.choice(ROASTS), target, "🔥 ROAST TIME\n\n")
    et.add("\n\n(mazaak me, no hard feelings! 😄)")
    await _reply(update, et)


async def compliment_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    target = _target_or_self(update)
    if target.is_bot:
        return await update.effective_message.reply_text("🥹 Aww, thank you!")
    common.remember(target)
    et = _line(random.choice(COMPLIMENTS), target, "💐 COMPLIMENT\n\n")
    await _reply(update, et)
    try:
        import economy
        if target.id != update.effective_user.id and not common.on_cooldown(f"compl{update.effective_user.id}", 120):
            economy.add_coins(update.effective_user.id, 3, "compliment")
    except Exception:
        pass


async def kundli_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    target = _target_or_self(update)
    rng = random.Random(f"{target.id}-{common.today()}")
    et = EntityText().add("🔮 KUNDLI — ").mention(target).add(
        f"\n\n{rng.choice(KUNDLI_WHEN)} {rng.choice(KUNDLI_WHAT)}\n"
        f"🍀 Lucky number: {rng.choice(KUNDLI_LUCKY)}\n🎨 Lucky colour: {rng.choice(KUNDLI_COLOR)}\n"
        f"💫 Mood forecast: {rng.randint(60, 100)}%\n\n(Sirf mazaak! Roz naya bhavishya 😄)")
    await _reply(update, et)


async def thought_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    fact = common.command_name(update) in ("funfact", "fact")
    pool = FACTS if fact else THOUGHTS
    rng = random.Random(f"{common.today()}-{update.effective_chat.id}-{int(fact)}")
    await update.effective_message.reply_text(
        header("🧠" if fact else "💭", "FUN FACT" if fact else "THOUGHT OF THE DAY") + "\n" + rng.choice(pool))


# ------------------------------------------------------------------ truth or dare

def _tod_markup() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("🙊 Truth", callback_data="fn|t"),
                                  InlineKeyboardButton("😈 Dare", callback_data="fn|d")],
                                 [InlineKeyboardButton("🎲 Random", callback_data="fn|r")]])


async def tod_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    name = common.command_name(update)
    msg = update.effective_message
    if name in ("truth", "dare"):
        return await _tod_send(update, name[0])
    await msg.reply_text(header("🎭", "TRUTH OR DARE") + "\nChuno 👇", reply_markup=_tod_markup())


async def _tod_send(update: Update, kind: str) -> None:
    if kind == "r":
        kind = random.choice("td")
    target = common.reply_target(update) or update.effective_user
    et = EntityText().add("🙊 TRUTH → " if kind == "t" else "😈 DARE → ").mention(target)
    et.add("\n\n" + random.choice(TRUTHS if kind == "t" else DARES))
    await _reply(update, et, _tod_markup())


async def dareofday_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    rng = random.Random(f"dod-{common.today()}")
    await update.effective_message.reply_text(
        header("🎯", "DARE OF THE DAY") + f"\n{rng.choice(DARES)}\n\nKar lo to button dabao, +20 coins!",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✅ Maine kar liya", callback_data=f"fn|dd|{common.today()}")]]))


# ------------------------------------------------------------------ would you rather

def _wyr_text(q: tuple[str, str], votes: dict) -> str:
    a = sum(1 for v in votes.values() if v == 0)
    b = sum(1 for v in votes.values() if v == 1)
    total = max(a + b, 1)
    pa, pb = round(100 * a / total), round(100 * b / total)
    return (header("🤔", "WOULD YOU RATHER") +
            f"\n🅰️ {q[0]}\n{common.bar(a, total)} {pa}% ({a})\n\n🅱️ {q[1]}\n{common.bar(b, total)} {pb}% ({b})\n\n👥 {a + b} votes")


async def wyr_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = random.choice(WYR)
    sent = await update.effective_message.reply_text(
        _wyr_text(q, {}), reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("🅰️", callback_data="fn|w|0"), InlineKeyboardButton("🅱️", callback_data="fn|w|1")]]))
    store.data["wyr"][f"{sent.chat_id}:{sent.message_id}"] = {"q": list(q), "votes": {}, "t": _time.time()}
    if len(store.data["wyr"]) > 300:
        for k in sorted(store.data["wyr"], key=lambda k: store.data["wyr"][k]["t"])[:100]:
            store.data["wyr"].pop(k, None)
    store.touch()


# ------------------------------------------------------------------ images

async def wanted_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    target = _target_or_self(update)
    if target.is_bot or common.on_cooldown(f"img{update.effective_user.id}", 10):
        return
    avatar = await _avatar(context.bot, target.id)
    buf = await cards.render(cards.wanted, target.full_name, avatar, random.choice(BOUNTIES), random.choice(CRIMES))
    et = EntityText().add("🚨 WANTED: ").mention(target).add(" — bahut bada gunaah! 😂")
    if buf:
        await context.bot.send_photo(msg.chat_id, photo=buf, caption=et.text, caption_entities=et.entities,
                                     reply_to_message_id=msg.message_id)
    else:
        await _reply(update, et)


async def certificate_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    target = _target_or_self(update)
    if target.is_bot or common.on_cooldown(f"img{update.effective_user.id}", 10):
        return
    custom = common.command_args_text(update)
    title, body = random.choice(CERT_TITLES)
    if custom:
        title, body = custom[:40], f"{update.effective_user.first_name or 'Dost'} ki taraf se, dil se."
    buf = await cards.render(cards.certificate, target.full_name, title, body, "MoodBloom")
    et = EntityText().add("🏆 Certificate for ").mention(target).add(f": {title}")
    if buf:
        await context.bot.send_photo(msg.chat_id, photo=buf, caption=et.text, caption_entities=et.entities,
                                     reply_to_message_id=msg.message_id)
    else:
        await _reply(update, et)


async def quote_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    src = msg.reply_to_message
    text = (src.text or src.caption) if src else None
    if not src or not text or not src.from_user:
        return  # not a reply to text: let the classic /quote (random quote) handle it
    if common.on_cooldown(f"img{update.effective_user.id}", 8):
        raise ApplicationHandlerStop
    avatar = await _avatar(context.bot, src.from_user.id)
    buf = await cards.render(cards.quote_card, text, src.from_user.full_name, avatar,
                             random.choice(["violet", "rose", "aqua", "indigo", "gold"]))
    if buf:
        await context.bot.send_photo(msg.chat_id, photo=buf, reply_to_message_id=src.message_id)
    else:
        await msg.reply_text("Card abhi nahi ban paya, thodi der baad try karo.")
    raise ApplicationHandlerStop


# ------------------------------------------------------------------ anonymous: /askme, /admirer

ANON_DAILY_SEND, ANON_DAILY_INBOX, ANON_STATE_TTL = 8, 30, 600
for _k, _v in (("askoff", []), ("inbox", {}), ("blacklist", {}), ("reports", {})):
    store.data.setdefault(_k, _v)


def _anon_ok(sender_id: int, recipient_id: int, text: str) -> str | None:
    """Return an error string, or None when the message may be sent (and count it)."""
    if recipient_id == sender_id:
        return "Khud ko anonymous message nahi bhej sakte 😄"
    bl = store.data["blacklist"]
    if str(sender_id) in bl or str(recipient_id) in bl:
        return "Ye message deliver nahi ho sakta."
    if recipient_id in store.data["askoff"]:
        return "Ye user abhi anonymous messages nahi le raha."
    if str(sender_id) in store.data["blocked"].get(str(recipient_id), []):
        return "Ye message deliver nahi ho sakta."  # deliberately vague: sender must not learn they were blocked
    if len(text) < 2 or len(text) > 300:
        return "Message 2 se 300 akshar ke beech me likho."
    if URL_RE.search(text):
        return "Anonymous message me link ya @username allowed nahi hai."
    if common.on_cooldown(f"anon{sender_id}", 20):
        return "Thoda ruko, 20 second baad dobara bhejo."
    day = store.data["anon"].setdefault(str(sender_id), {})
    if day.get("d") != common.today():
        day.update(d=common.today(), n=0)
    if day["n"] >= ANON_DAILY_SEND:
        return f"Aaj ki anonymous limit ({ANON_DAILY_SEND}) poori ho gayi. Kal phir try karo."
    box = store.data["inbox"].setdefault(str(recipient_id), {})
    if box.get("d") != common.today():
        box.update(d=common.today(), n=0)
    if box["n"] >= ANON_DAILY_INBOX:
        return "Is user ko aaj bahut messages mil chuke hain. Kal try karo."
    day["n"] += 1
    box["n"] += 1
    store.touch()
    return None


def _refund_anon(sender_id: int, recipient_id: int) -> None:
    day = store.data["anon"].get(str(sender_id), {})
    box = store.data["inbox"].get(str(recipient_id), {})
    for d in (day, box):
        if d.get("n", 0) > 0:
            d["n"] -= 1
    store.touch()


def _token_info(token: str) -> dict | None:
    info = store.data.get("tokens", {}).get(token)
    if isinstance(info, int):   # tokens written by the first V7 build
        return {"s": info, "r": 0, "k": "ask", "q": ""}
    return info


async def _deliver_anon(context, sender_id: int, recipient_id: int, text: str, label: str, kind: str = "ask") -> bool:
    token = uuid.uuid4().hex[:8]
    tokens = store.data.setdefault("tokens", {})
    tokens[token] = {"s": sender_id, "r": recipient_id, "k": kind, "q": text[:160]}
    if len(tokens) > 3000:
        for k in list(tokens)[:800]:
            tokens.pop(k, None)
    store.touch()
    try:
        await context.bot.send_message(
            recipient_id, f"{label}\n\n{text}\n\n(Ye anonymous hai — bhejne wale ka naam koi nahi jaanta.)",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("↩️ Anonymous jawab do", callback_data=f"fn|rep|{token}"),
                InlineKeyboardButton("🚫 Block", callback_data=f"fn|blk|{token}"),
                InlineKeyboardButton("🚨 Report", callback_data=f"fn|rpt|{token}")]]))
        return True
    except TelegramError:
        tokens.pop(token, None)
        _refund_anon(sender_id, recipient_id)
        return False


def _usage_ask(context, user) -> str:
    link = common.deep_link(context.bot.username, f"ask_{user.id}")
    got = store.data["inbox"].get(str(user.id), {})
    today_n = got.get("n", 0) if got.get("d") == common.today() else 0
    off = user.id in store.data["askoff"]
    return (header("🙈", "ASK ME ANYTHING") +
            f"\n🔗 Aapka link:\n{link}\n\n"
            "Ise story/status/group me daalo. Log bina naam bataye sawal pooch sakenge — sawal yahin DM me aayenge, "
            "aur aap 'Anonymous jawab do' dabakar unhe reply bhi kar sakte ho.\n\n"
            f"📬 Aaj ke sawal: {today_n}\n"
            f"Status: {'OFF ❌ (/askme on se chalu karo)' if off else 'ON ✅ (/askme off se band karo)'}")


async def askme_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, msg = update.effective_user, update.effective_message
    if update.effective_chat.type != "private":
        link = common.deep_link(context.bot.username, f"ask_{user.id}")
        return await msg.reply_text(f"🙈 {user.first_name} ka Ask-Me link:\n{link}\nBina naam bataye sawal pucho!")
    arg = (context.args[0].lower() if context.args else "")
    if arg in ("on", "off"):
        lst = store.data["askoff"]
        if arg == "off" and user.id not in lst:
            lst.append(user.id)
        elif arg == "on" and user.id in lst:
            lst.remove(user.id)
        store.touch()
    await msg.reply_text(_usage_ask(context, user))


async def _find_user_id(who: str) -> int | None:
    who = who.strip()
    if who.lstrip("-").isdigit():
        return int(who)
    import database
    wanted = who.lstrip("@").lower()
    for rec in database.get_all_registered_users(active_only=True):
        if str(rec.get("username", "")).lower() == wanted:
            try:
                return int(rec["user_id"])
            except (KeyError, TypeError, ValueError):
                return None
    return None


async def admirer_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, user = update.effective_message, update.effective_user
    if update.effective_chat.type != "private":
        return await msg.reply_text("🤫 Secret admirer sirf mere DM me kaam karta hai (taaki raaz raaz rahe). Mujhe private me /admirer bhejo!")
    args = (context.args or [])
    if len(args) < 2:
        return await msg.reply_text(
            "💌 SECRET ADMIRER\n\nUse: /admirer @username aapka pyaara message\n"
            "Example: /admirer @rahul Tumhari smile bahut pyaari hai 😊\n\n"
            "• User ne mera bot start kiya hona chahiye\n• Link/@ allowed nahi, 300 akshar tak\n"
            "• Wo anonymous jawab de sakta hai, par aapka naam kabhi nahi dikhega")
    target_id = await _find_user_id(args[0])
    text = " ".join(args[1:]).strip()
    if not target_id:
        return await msg.reply_text("🔍 Ye user mujhe nahi mila. Usne bot /start nahi kiya hoga, ya username galat hai.")
    error = _anon_ok(user.id, target_id, text)
    if error:
        return await msg.reply_text(f"⚠️ {error}")
    ok = await _deliver_anon(context, user.id, target_id, text, "💌 Kisi secret admirer ne aapke liye ye bheja:", "adm")
    await msg.reply_text("✅ Aapka message anonymous pahunch gaya! 💖" if ok else
                         "❌ Message deliver nahi hua — shayad us user ne bot block kiya hai. Aapki limit wapas kar di gayi.")


def _state_fresh(context, key: str) -> bool:
    return bool(context.user_data.get(key)) and _time.time() - float(context.user_data.get(key + "_ts", 0)) < ANON_STATE_TTL


async def private_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Receives the question (after an /askme link) or an anonymous reply (after pressing the reply button)."""
    msg, user = update.effective_message, update.effective_user
    if not msg or update.effective_chat.type != "private" or not msg.text:
        return
    text = msg.text.strip()
    if context.user_data.get("rep_tok"):
        fresh = _state_fresh(context, "rep_tok")
        token = context.user_data.pop("rep_tok", None)
        context.user_data.pop("rep_tok_ts", None)
        info = _token_info(token) if fresh else None
        if not info:
            return await msg.reply_text("⌛ Ye jawab ka time khatam ho gaya. Dobara 'Anonymous jawab do' dabao.")
        if len(text) < 1 or len(text) > 300 or URL_RE.search(text):
            return await msg.reply_text("⚠️ Jawab 300 akshar tak, bina link/@ ke likho.")
        if common.on_cooldown(f"anonrep{user.id}", 8):
            return await msg.reply_text("Thoda ruko ⏳")
        who = "💌 Aapke secret admirer-wale message ka jawab aaya:" if info.get("k") == "adm" else "💬 Aapke anonymous sawal ka jawab aaya:"
        quote = f"\n\n❝ {info.get('q', '')[:120]} ❞" if info.get("q") else ""
        try:
            await context.bot.send_message(info["s"], f"{who}{quote}\n\n{text}")
            await msg.reply_text("✅ Aapka jawab anonymously bhej diya gaya!")
        except TelegramError:
            await msg.reply_text("❌ Deliver nahi hua — shayad bhejne wale ne bot block kar diya.")
        return
    if context.user_data.get("ask_to"):
        fresh = _state_fresh(context, "ask_to")
        target = context.user_data.pop("ask_to", None)
        context.user_data.pop("ask_to_ts", None)
        if not fresh:
            return  # stale: treat as an ordinary message (V6 handlers get it)
        error = _anon_ok(user.id, target, text)
        if error:
            return await msg.reply_text(f"⚠️ {error}")
        ok = await _deliver_anon(context, user.id, target, text, "🙈 Aapke liye ek anonymous sawal aaya hai:", "ask")
        more = InlineKeyboardMarkup([[InlineKeyboardButton("➕ Ek aur sawal", callback_data=f"fn|more|{target}")]])
        await msg.reply_text("✅ Aapka sawal anonymously bhej diya!" if ok else
                             "❌ Deliver nahi hua — us user ne bot block kiya hai ya abhi unavailable hai.",
                             reply_markup=more if ok else None)


# ------------------------------------------------------------------ deep links & callbacks

async def start_payload(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Handle /start payloads. Returns True when the normal welcome should be skipped."""
    args = context.args or []
    if not args:
        return False
    payload = args[0]
    msg = update.effective_message
    if payload.startswith("ref_") and payload[4:].isdigit():
        try:
            import economy
            await economy.handle_referral(update, context, int(payload[4:]))
        except Exception as exc:
            print("referral error:", exc)
        return False
    if payload.startswith("ask_") and payload[4:].isdigit():
        target = int(payload[4:])
        if target == update.effective_user.id:
            await msg.reply_text("😄 Ye aapka apna link hai! Isse dosto ko bhejo.")
            return True
        if target in store.data["askoff"]:
            await msg.reply_text("🙈 Ye user abhi anonymous sawal nahi le raha.")
            return True
        context.user_data["ask_to"], context.user_data["ask_to_ts"] = target, _time.time()
        await msg.reply_text(f"🙈 {common.name_of(target)} se anonymous sawal pooch rahe ho.\n"
                             "Ab apna sawal type karke bhejo (300 akshar tak, 10 minute me).")
        return True
    if payload.startswith("try_") or payload == "love":
        await msg.reply_text(
            "💞 MoodBloom me ye cheezein group me chalti hain!\n\nBot ko apne group me add karo, phir kisi ke message par "
            "reply karke /hug /heart /match /propose jaise commands likho.\n\nSaari list: /fun")
        return False
    return False


async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query, user = update.callback_query, update.effective_user
    parts = (query.data or "").split("|")
    action = parts[1] if len(parts) > 1 else ""
    if action in ("t", "d", "r"):
        kind = action
        await query.answer()
        target = user
        et = EntityText().add("🙊 TRUTH → " if kind == "t" else "😈 DARE → " if kind == "d" else "🎲 ").mention(target)
        if kind == "r":
            kind = random.choice("td")
            et = EntityText().add("🙊 TRUTH → " if kind == "t" else "😈 DARE → ").mention(target)
        et.add("\n\n" + random.choice(TRUTHS if kind == "t" else DARES))
        try:
            await query.edit_message_text(et.text, entities=et.entities, reply_markup=_tod_markup())
        except TelegramError:
            pass
    elif action == "w" and len(parts) > 2:
        key = f"{query.message.chat_id}:{query.message.message_id}"
        poll = store.data["wyr"].get(key)
        if not poll:
            return await query.answer("Ye poll purana ho gaya.", show_alert=True)
        poll["votes"][str(user.id)] = int(parts[2])
        store.touch()
        await query.answer("Vote saved ✅")
        try:
            await query.edit_message_text(_wyr_text(tuple(poll["q"]), poll["votes"]), reply_markup=query.message.reply_markup)
        except TelegramError:
            pass
    elif action == "dd" and len(parts) > 2:
        if parts[2] != common.today():
            return await query.answer("Ye dare purana ho gaya.", show_alert=True)
        done = store.data["dare_done"]
        if done.get(str(user.id)) == common.today():
            return await query.answer("Aaj ka reward pehle hi mil chuka hai 😄", show_alert=True)
        done[str(user.id)] = common.today()
        store.touch()
        try:
            import economy
            economy.add_coins(user.id, 20, "dare")
        except Exception:
            pass
        await query.answer("Shabaash! +20 coins 🎉", show_alert=True)
    elif action == "blk" and len(parts) > 2:
        info = _token_info(parts[2])
        if info and (not info.get("r") or info["r"] == user.id):
            lst = store.data["blocked"].setdefault(str(user.id), [])
            if str(info["s"]) not in lst:
                lst.append(str(info["s"]))
            store.touch()
            await query.answer("Sender block ho gaya 🚫", show_alert=True)
        else:
            await query.answer("Ye button purana ho gaya.", show_alert=True)
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except TelegramError:
            pass
    elif action == "rpt" and len(parts) > 2:
        info = _token_info(parts[2])
        if not info or (info.get("r") and info["r"] != user.id):
            return await query.answer("Ye button purana ho gaya.", show_alert=True)
        reports = store.data["reports"]
        if parts[2] in reports:
            return await query.answer("Ye report pehle hi owner ko bhej di gayi hai.", show_alert=True)
        if common.on_cooldown(f"anonrpt{user.id}", 30):
            return await query.answer("Thoda ruko, phir report karo.", show_alert=True)
        reports[parts[2]] = {"s": info["s"], "r": user.id, "k": info.get("k"), "q": info.get("q", ""), "t": common.today()}
        if len(reports) > 500:
            for k in list(reports)[:100]:
                reports.pop(k, None)
        lst = store.data["blocked"].setdefault(str(user.id), [])
        if str(info["s"]) not in lst:
            lst.append(str(info["s"]))   # reporter is auto-protected from this sender
        store.touch()
        text = ("🚨 ANONYMOUS REPORT\n\n"
                f"Type: {'/admirer' if info.get('k') == 'adm' else '/askme'}\n"
                f"Sender ID: {info['s']}\nReporter ID: {user.id}\nDate: {common.today()}\n\n"
                f"Message:\n{info.get('q', '')}")
        markup = InlineKeyboardMarkup([[
            InlineKeyboardButton("⛔ Blacklist sender", callback_data=f"fn|bl|{info['s']}"),
            InlineKeyboardButton("✅ Dismiss", callback_data="fn|dis")]])
        sent = 0
        for oid in config.OWNER_IDS:
            try:
                await context.bot.send_message(oid, text, reply_markup=markup)
                sent += 1
            except TelegramError:
                pass
        await query.answer("Report owner ko bhej di gayi, sender aapke liye block ho gaya ✅" if sent
                           else "Report save ho gayi, sender block ho gaya ✅", show_alert=True)
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except TelegramError:
            pass
    elif action == "bl" and len(parts) > 2 and parts[2].isdigit():
        if not config.is_owner(user.id):
            return await query.answer("Sirf owner.", show_alert=True)
        store.data["blacklist"][parts[2]] = {"d": common.today(), "by": user.id}
        store.touch()
        await query.answer("Sender blacklist ho gaya ⛔", show_alert=True)
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except TelegramError:
            pass
    elif action == "dis":
        if not config.is_owner(user.id):
            return await query.answer("Sirf owner.", show_alert=True)
        await query.answer("Dismissed")
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except TelegramError:
            pass
    elif action == "rep" and len(parts) > 2:
        info = _token_info(parts[2])
        if not info or (info.get("r") and info["r"] != user.id):
            return await query.answer("Ye button purana ho gaya.", show_alert=True)
        context.user_data["rep_tok"], context.user_data["rep_tok_ts"] = parts[2], _time.time()
        await query.answer()
        await query.message.reply_text("↩️ Ab apna jawab type karke bhejo (300 akshar tak, 10 minute me). "
                                       "Aapka jawab anonymously pahunchega.")
    elif action == "more" and len(parts) > 2 and parts[2].lstrip("-").isdigit():
        context.user_data["ask_to"], context.user_data["ask_to_ts"] = int(parts[2]), _time.time()
        await query.answer()
        await query.message.reply_text("➕ Apna agla sawal type karke bhejo (10 minute me):")
    else:
        await query.answer()


async def anonban_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Owner only: /anonban <id> [reason], /anonunban <id>, /anonbans."""
    user, msg = update.effective_user, update.effective_message
    if not user or not msg or not config.is_owner(user.id):
        return
    name = (msg.text or "").split()[0].lstrip("/").split("@")[0].lower()
    bl = store.data["blacklist"]
    if name == "anonbans":
        if not bl:
            return await msg.reply_text("Anonymous blacklist khaali hai.")
        rows = [f"• {uid} ({v.get('d', '')})" for uid, v in list(bl.items())[:60]]
        return await msg.reply_text(f"⛔ Anonymous blacklist ({len(bl)}):\n" + "\n".join(rows))
    if not context.args or not context.args[0].lstrip("-").isdigit():
        return await msg.reply_text(f"Use: /{name} <user_id>")
    uid = context.args[0].lstrip("-")
    if name == "anonban":
        bl[uid] = {"d": common.today(), "by": user.id}
        text = f"⛔ {uid} ab /askme aur /admirer use nahi kar sakta (aur message nahi le sakta)."
    else:
        text = f"✅ {uid} blacklist se hata diya." if bl.pop(uid, None) else "Ye ID blacklist me nahi thi."
    store.touch()
    await msg.reply_text(text)


# ------------------------------------------------------------------ easter eggs

async def easter_eggs(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    if not msg or not msg.text or msg.text.startswith("/") or (update.effective_user and update.effective_user.is_bot):
        return
    text = msg.text[:300]
    for pattern, replies, chance, cool in EGGS:
        if pattern.search(text):
            if random.random() > chance:
                return
            if common.on_cooldown(f"egg{update.effective_chat.id}{pattern.pattern[:12]}", cool):
                return
            await msg.reply_text(random.choice(replies))
            return


def register_handlers(application: Application) -> None:
    application.add_handler(CommandHandler("roast", roast_command))
    application.add_handler(CommandHandler("compliment", compliment_command))
    application.add_handler(CommandHandler(["kundli", "bhavishya"], kundli_command))
    application.add_handler(CommandHandler(["thought", "funfact", "fact"], thought_command))
    application.add_handler(CommandHandler(["tod", "truth", "dare"], tod_command))
    application.add_handler(CommandHandler("dareofday", dareofday_command))
    application.add_handler(CommandHandler(["wouldyou", "wyr", "thisorthat"], wyr_command))
    application.add_handler(CommandHandler("wanted", wanted_command))
    application.add_handler(CommandHandler("certificate", certificate_command))
    application.add_handler(CommandHandler("quote", quote_command, filters=filters.REPLY), group=-3)
    application.add_handler(CommandHandler("askme", askme_command))
    application.add_handler(CommandHandler(["admirer", "anon"], admirer_command))
    application.add_handler(CommandHandler(["anonban", "anonunban", "anonbans"], anonban_command))
    application.add_handler(CallbackQueryHandler(callback, pattern=r"^fn\|"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, private_text), group=41)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, easter_eggs, block=False), group=42)
