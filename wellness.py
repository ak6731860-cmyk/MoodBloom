"""Batch 2 wellness pack: weekly report card, mood help (/calm), habit tracker, mood weather, personas."""
from __future__ import annotations

import asyncio
import random
from datetime import datetime, timedelta, time as dtime

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as KB, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

import cards
import cards2
import common
import config
import database
import moods
from common import JsonStore

store = JsonStore("wellness.json")
for _k in ("persona", "habits", "weekly_off", "weekly_sent"):
    store.data.setdefault(_k, {} if _k != "weekly_off" else [])

# ------------------------------------------------------------------ personas

PERSONAS = {
    "didi": ("👩 Pyaari Didi", "Beta, ", " 💕 Khayal rakhna apna."),
    "bhai": ("😎 Funny Bhai", "Bhai sun, ", " 😂 Chill maar, sab set ho jayega!"),
    "teacher": ("👩‍🏫 Strict Teacher", "Dhyan se: ", " 📚 Ab apna kaam karo, shabash!"),
    "default": ("🌸 MoodBloom (normal)", "", ""),
}


def persona_of(uid: int) -> str:
    key = store.data["persona"].get(str(uid), "default")
    return key if key in PERSONAS else "default"


def say(uid: int, text: str) -> str:
    _, pre, post = PERSONAS[persona_of(uid)]
    if not pre and not post:
        return text
    return f"{pre}{text[:1].lower() + text[1:] if pre else text}{post}"


async def persona_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    uid = update.effective_user.id
    rows = [[B(("✅ " if persona_of(uid) == k else "") + v[0], callback_data=f"wl|ps|{k}")] for k, v in PERSONAS.items()]
    await update.effective_message.reply_text(
        "🎭 BOT PERSONA\n━━━━━━━━━━━━━━━━━━━━\n\nBot aapse kis andaaz me baat kare? "
        "(Ye /calm, /weekly, /habit jaise messages me dikhega.)", reply_markup=KB(rows))


# ------------------------------------------------------------------ weekly report

def week_data(uid: int, today: datetime | None = None) -> dict:
    today = today or common.now()
    hist = database.get_user_history(uid)
    per_day: dict[str, list[int]] = {}
    for e in hist:
        if isinstance(e, dict) and e.get("date"):
            per_day.setdefault(e["date"], []).append(moods.get_mood_score(e.get("mood")))
    days, scored = [], []
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        vals = per_day.get(day.strftime("%Y-%m-%d"))
        avg = sum(vals) / len(vals) if vals else None
        days.append((day.strftime("%a"), avg, day.strftime("%Y-%m-%d")))
        if avg is not None:
            scored.append((avg, day.strftime("%A")))
    streak, cursor = 0, today
    if cursor.strftime("%Y-%m-%d") not in per_day:
        cursor -= timedelta(days=1)
    while cursor.strftime("%Y-%m-%d") in per_day:
        streak += 1
        cursor -= timedelta(days=1)
    week = None
    try:
        import social_actions
        week = social_actions.stats.data["week"].get(common.week_key(), {})
    except Exception:
        pass
    return {
        "days": [(a, b) for a, b, _ in days],
        "entries": sum(1 for d in days if d[1] is not None),
        "avg": (sum(s for s, _ in scored) / len(scored)) if scored else None,
        "best": max(scored)[1] if scored else None,
        "streak": streak,
        "given": int((week or {}).get("given", {}).get(str(uid), 0)),
        "received": int((week or {}).get("received", {}).get(str(uid), 0)),
    }


def _weekly_stats(w: dict) -> list[str]:
    avg = f"{w['avg']:.1f}/5" if w["avg"] is not None else "-"
    return [f"Check-in days: {w['entries']}/7   Avg mood: {avg}",
            f"Best day: {w['best'] or '-'}   Streak: {w['streak']} din",
            f"Hugs/gifts diye: {w['given']}   mile: {w['received']}"]


def _caption(uid: int, w: dict) -> str:
    if not w["entries"]:
        return say(uid, "Is hafte aapne mood check-in nahi kiya. Aaj se shuru karein? 🌱")
    avg = w["avg"] or 0
    tone = "Kamaal ka hafta raha! 🌟" if avg >= 4 else "Theek-thaak hafta raha 🌿" if avg >= 3 else "Thoda mushkil hafta tha, par aap strong ho 💪"
    return say(uid, f"{tone}\n\n📅 Check-in: {w['entries']}/7 din\n⭐ Average mood: {avg:.1f}/5\n"
                    f"🔥 Streak: {w['streak']} din\n🏆 Best day: {w['best']}")


async def _send_weekly(bot, chat_id: int, user) -> bool:
    uid = user.id
    w = week_data(uid)
    avatar = None
    try:
        import welcome_engine
        avatar = await welcome_engine._fetch_avatar(bot, uid)
    except Exception:
        pass
    buf = await cards.render(cards2.weekly_card, user.full_name, avatar, w["days"], _weekly_stats(w))
    cap = _caption(uid, w)
    if buf:
        await bot.send_photo(chat_id, photo=buf, caption=cap[:1000])
    else:
        await bot.send_message(chat_id, cap)
    return True


async def weekly_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if common.on_cooldown(f"weekly{update.effective_user.id}", 20):
        return
    await _send_weekly(context.bot, update.effective_chat.id, update.effective_user)


async def weeklyreport_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    uid, arg = update.effective_user.id, (context.args[0].lower() if context.args else "")
    off = store.data["weekly_off"]
    if arg == "off" and uid not in off:
        off.append(uid)
    elif arg == "on" and uid in off:
        off.remove(uid)
    elif arg not in ("on", "off"):
        await update.effective_message.reply_text(
            f"📊 Sunday weekly report: {'OFF ❌' if uid in off else 'ON ✅'}\nUse: /weeklyreport on  ya  /weeklyreport off")
        return
    store.touch()
    await update.effective_message.reply_text(f"📊 Weekly report ab {'OFF ❌' if uid in off else 'ON ✅'} hai.")


async def weekly_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    if common.now().weekday() != 6:  # Sunday only
        return
    wk, sent = common.week_key(), store.data["weekly_sent"]
    for item in database.get_all_registered_users(active_only=True):
        try:
            uid = int(item.get("user_id"))
        except (TypeError, ValueError):
            continue
        if uid in store.data["weekly_off"] or sent.get(str(uid)) == wk or uid < 0:
            continue
        if not week_data(uid)["entries"]:
            continue
        sent[str(uid)] = wk
        store.touch()
        try:
            from types import SimpleNamespace
            user = SimpleNamespace(id=uid, full_name=common.name_of(uid))
            await _send_weekly(context.bot, uid, user)
        except Exception as exc:
            print("weekly report skipped:", uid, exc)
        await asyncio.sleep(0.08)


# ------------------------------------------------------------------ mood help

BREATH = ["🌬️ Saans andar lo... 1 2 3 4", "⏸️ Roko... 1 2 3 4", "💨 Dheere se bahar... 1 2 3 4", "⏸️ Roko... 1 2 3 4"]
QUOTES = [
    "Har toofan ke baad suraj zaroor nikalta hai ☀️",
    "Aaj mushkil hai, par aap isse zyada mazboot ho 💪",
    "Chhote kadam bhi aage hi le jaate hain 🌱",
    "Gir kar uthna hi asli jeet hai 🌈",
    "Aap jaise ho, waise hi kaafi ho 💖",
    "Ye waqt bhi guzar jayega, bas khud ka saath mat chhodna 🫶",
]
CHALLENGES = [
    "💧 Abhi ek glass paani piyo.", "🚶 5 minute bahar ya balcony me tahal aao.",
    "📞 Kisi apne ko ek pyaara message bhejo.", "✍️ 3 cheezein likho jinke liye aap shukraguzar ho.",
    "🎵 Apna favourite gaana poore volume me suno.", "🧘 2 minute aankhein band karke bas saans ginte raho.",
    "🌅 Khidki khol kar 1 minute aasman dekho.",
]
SHAYARI = {
    "sad": ["Dil udaas hai to kya hua, raat ke baad subah hoti hai,\nHar dard ki ek hadd hoti hai, har chot ki dawa hoti hai 🌙",
            "Aansu bhi kehte hain kabhi, ‘ab thoda halka ho ja’,\nBarish ke baad hi to dhoop sundar lagti hai 🌦️"],
    "angry": ["Gussa ek chingari hai, use hawa mat do,\nShaant mann hi sabse badi jeet hai 🕊️"],
    "tired": ["Thak gaye ho to rukna, haarna nahi,\nManzil wahi hai, bas saans lena zaroori hai 🌿"],
    "happy": ["Muskurahat teri aisi hi bani rahe,\nKhushiyon ki baarish yun hi hoti rahe ☀️"],
    "loved": ["Pyaar wo nahi jo kehne se mile,\nPyaar wo hai jo mehsoos ho jaye 💞"],
    "okay": ["Na zyada khushi, na zyada gham,\nSukoon bhi apne aap me ek dolat hai 🌼"],
}
PLAYLISTS = {
    "sad": ["Agar Tum Saath Ho", "Channa Mereya", "Tum Hi Ho", "Kabira", "Phir Bhi Tumko Chaahunga"],
    "angry": ["Zinda", "Sultan (title track)", "Brothers Anthem", "Kar Har Maidaan Fateh", "Malhari"],
    "tired": ["Kun Faya Kun", "Iktara", "Raabta (soft)", "Ilahi", "Kho Gaye Hum Kahan"],
    "happy": ["Badtameez Dil", "Ghungroo", "London Thumakda", "Gallan Goodiyaan", "Kala Chashma"],
    "loved": ["Tum Se Hi", "Raabta", "Pehla Nasha", "Lag Ja Gale", "Tere Bina"],
    "okay": ["Ae Dil Hai Mushkil", "Tum Mile", "Safarnama", "Yeh Jawaani Hai Deewani", "Dil Dhadakne Do"],
}


def _mood_key(uid: int, given: str | None = None) -> str:
    if given:
        return moods.normalize_mood(given) or "okay"
    hist = database.get_user_history(uid)
    last = moods.normalize_mood(hist[-1].get("mood")) if hist and isinstance(hist[-1], dict) else None
    return last or "okay"


def help_markup() -> KB:
    return KB([[B("🌬️ Breathing", callback_data="wl|hp|breathe"), B("💬 Quote", callback_data="wl|hp|quote")],
               [B("🎯 Mini challenge", callback_data="wl|hp|chal"), B("📜 Shayari", callback_data="wl|hp|shayari")],
               [B("🎵 Playlist", callback_data="wl|hp|playlist")]])


def with_help(markup, mood_key: str):
    """Append a 'need help?' row under the mood result when the mood is low."""
    try:
        if moods.get_mood_category(mood_key) != "low":
            return markup
        rows = [list(r) for r in (markup.inline_keyboard if markup else [])]
        rows.insert(0, [B("🫶 Thoda sahara chahiye?", callback_data="wl|hp|menu")])
        return KB(rows)
    except Exception:
        return markup


async def calm_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    uid = update.effective_user.id
    await update.effective_message.reply_text(
        say(uid, "Main yahin hoon. Kya chahiye?") + "\n\n(Ye koi medical help nahi hai. Agar bahut zyada pareshan ho to "
        "kisi apne ya professional se zaroor baat karein.)", reply_markup=help_markup())


async def shayari_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    key = _mood_key(update.effective_user.id, context.args[0] if context.args else None)
    await update.effective_message.reply_text("📜 " + random.choice(SHAYARI.get(key, SHAYARI["okay"])))


async def playlist_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    key = _mood_key(update.effective_user.id, context.args[0] if context.args else None)
    songs = PLAYLISTS.get(key, PLAYLISTS["okay"])
    await update.effective_message.reply_text(
        f"🎵 MOOD PLAYLIST ({key})\n━━━━━━━━━━━━━━━━━━━━\n\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(songs, 1))
        + "\n\nYouTube/Spotify par search karke suno 🎧")


async def _breathe(message) -> None:
    try:
        for rnd in range(2):
            for step in BREATH:
                await message.edit_text(f"🧘 BREATHING  (round {rnd + 1}/2)\n━━━━━━━━━━━━━━━━━━━━\n\n{step}")
                await asyncio.sleep(4)
        await message.edit_text("✅ Ho gaya. Ab kaisa lag raha hai? 🌸")
    except Exception:
        pass


# ------------------------------------------------------------------ habits

GOAL_WATER, GOAL_SLEEP = 8, 7


def _habit_day(uid: int, day: str | None = None) -> dict:
    return store.data["habits"].setdefault(str(uid), {}).setdefault(day or common.today(), {"water": 0, "sleep": 0, "ex": False})


def _habit_streak(uid: int) -> int:
    days, n, cur = store.data["habits"].get(str(uid), {}), 0, common.now()
    if not _done(days.get(cur.strftime("%Y-%m-%d"), {})):
        cur -= timedelta(days=1)
    while _done(days.get(cur.strftime("%Y-%m-%d"), {})):
        n += 1
        cur -= timedelta(days=1)
    return n


def _done(d: dict) -> bool:
    return d.get("water", 0) >= GOAL_WATER and d.get("sleep", 0) >= GOAL_SLEEP and bool(d.get("ex"))


def habit_text(uid: int) -> str:
    d = _habit_day(uid)
    return (f"✅ HABIT TRACKER\n━━━━━━━━━━━━━━━━━━━━\n\n"
            f"💧 Paani: {d['water']}/{GOAL_WATER} glass\n{common.bar(d['water'], GOAL_WATER)}\n\n"
            f"😴 Neend: {d['sleep'] or '-'} ghante (goal {GOAL_SLEEP}+)\n"
            f"🏃 Exercise: {'Done ✅' if d['ex'] else 'Baaki ⬜'}\n\n"
            f"🔥 Perfect-day streak: {_habit_streak(uid)} din\n"
            "Teeno goal poore karo: +20 coins 🪙")


def habit_markup() -> KB:
    return KB([[B("💧 +1 glass", callback_data="wl|h|water"), B("🏃 Exercise done", callback_data="wl|h|ex")],
               [B(f"😴 {h}h", callback_data=f"wl|h|sleep|{h}") for h in (5, 6, 7, 8, 9)],
               [B("↩️ Undo paani", callback_data="wl|h|unwater")]])


async def habit_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    uid = update.effective_user.id
    await update.effective_message.reply_text(habit_text(uid), reply_markup=habit_markup())


def _habit_apply(uid: int, parts: list[str]) -> str | None:
    """Mutates today's habits. Returns a bonus note when the day just became perfect."""
    d = _habit_day(uid)
    was = _done(d)
    kind = parts[0]
    if kind == "water":
        d["water"] = min(20, d["water"] + 1)
    elif kind == "unwater":
        d["water"] = max(0, d["water"] - 1)
    elif kind == "ex":
        d["ex"] = not d["ex"]
    elif kind == "sleep" and len(parts) > 1 and parts[1].isdigit():
        d["sleep"] = max(0, min(14, int(parts[1])))
    store.touch()
    # prune old days (keep 60)
    days = store.data["habits"][str(uid)]
    for old in sorted(days)[:-60]:
        days.pop(old, None)
    if _done(d) and not was and not d.get("paid"):
        d["paid"] = True
        try:
            import economy
            economy.wallet(uid)["coins"] += 20
            economy.store.touch()
        except Exception:
            pass
        return "🎉 Perfect day! +20 coins 🪙"
    return None


# ------------------------------------------------------------------ mood weather (groups)

def _weather(avg: float) -> tuple[str, str]:
    if avg >= 4.2:
        return "☀️", "Dhoop khili hui"
    if avg >= 3.5:
        return "🌤️", "Halka saaf mausam"
    if avg >= 2.8:
        return "⛅", "Badal chhaye hue"
    if avg >= 2.2:
        return "🌧️", "Halki baarish"
    return "⛈️", "Toofani mausam"


async def moodweather_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    if chat.type == "private":
        await update.effective_message.reply_text("🌦️ Ye group command hai. Group me /moodweather use karo.")
        return
    cutoff = (common.now() - timedelta(days=7)).strftime("%Y-%m-%d")
    entries = [e for e in database.get_group_mood_history(chat.id) if isinstance(e, dict) and e.get("date", "") >= cutoff]
    if len(entries) < 3:
        await update.effective_message.reply_text("🌦️ Abhi mausam batane ke liye data kam hai. Group me kuch log mood share karein!")
        return
    scores = [moods.get_mood_score(e.get("mood")) for e in entries]
    avg = sum(scores) / len(scores)
    icon, label = _weather(avg)
    counts: dict[str, int] = {}
    for e in entries:
        k = moods.normalize_mood(e.get("mood")) or "okay"
        counts[k] = counts.get(k, 0) + 1
    rows = []
    for k, n in sorted(counts.items(), key=lambda kv: -kv[1])[:4]:
        rows.append(f"{moods.get_mood_emoji(k)} {moods.get_mood_name(k)} {common.bar(n, len(entries), 8)} {round(100 * n / len(entries))}%")
    await update.effective_message.reply_text(
        f"{icon} GROUP MOOD WEATHER\n━━━━━━━━━━━━━━━━━━━━\n\n{label}!\n"
        f"📊 Average mood: {avg:.1f}/5  ({len(entries)} entries, 7 din)\n\n" + "\n".join(rows))


# ------------------------------------------------------------------ callbacks / register

async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    parts = (q.data or "").split("|")[1:]
    uid = update.effective_user.id
    if not parts:
        return
    if parts[0] == "ps" and len(parts) > 1 and parts[1] in PERSONAS:
        store.data["persona"][str(uid)] = parts[1]
        store.touch()
        await q.answer("Persona set ✅")
        rows = [[B(("✅ " if persona_of(uid) == k else "") + v[0], callback_data=f"wl|ps|{k}")] for k, v in PERSONAS.items()]
        try:
            await q.edit_message_text(say(uid, "Done! Ab main isi andaaz me baat karunga/karungi."), reply_markup=KB(rows))
        except Exception:
            pass
    elif parts[0] == "h":
        note = _habit_apply(uid, parts[1:])
        await q.answer(note or "Saved ✅", show_alert=bool(note))
        try:
            await q.edit_message_text(habit_text(uid), reply_markup=habit_markup())
        except Exception:
            pass
    elif parts[0] == "hp" and len(parts) > 1:
        what, key = parts[1], _mood_key(uid)
        await q.answer()
        msg = q.message
        if what == "menu":
            await msg.reply_text(say(uid, "Main yahin hoon. Kya chahiye?"), reply_markup=help_markup())
        elif what == "quote":
            await msg.reply_text("💬 " + say(uid, random.choice(QUOTES)))
        elif what == "chal":
            await msg.reply_text("🎯 MINI CHALLENGE\n\n" + random.choice(CHALLENGES))
        elif what == "shayari":
            await msg.reply_text("📜 " + random.choice(SHAYARI.get(key, SHAYARI["okay"])))
        elif what == "playlist":
            await msg.reply_text("🎵 " + ", ".join(PLAYLISTS.get(key, PLAYLISTS["okay"])[:5]))
        elif what == "breathe":
            if common.on_cooldown(f"breathe{uid}", 40):
                return
            sent = await msg.reply_text("🧘 Shuru karte hain...")
            context.application.create_task(_breathe(sent))


def register_handlers(application: Application) -> None:
    application.add_handler(CommandHandler("weekly", weekly_command))
    application.add_handler(CommandHandler("weeklyreport", weeklyreport_command))
    application.add_handler(CommandHandler(["calm", "breathe", "moodhelp"], calm_command))
    application.add_handler(CommandHandler("shayari", shayari_command))
    application.add_handler(CommandHandler("playlist", playlist_command))
    application.add_handler(CommandHandler(["habit", "habits"], habit_command))
    application.add_handler(CommandHandler("moodweather", moodweather_command))
    application.add_handler(CommandHandler("persona", persona_command))
    application.add_handler(CallbackQueryHandler(callback, pattern=r"^wl\|"))
    if application.job_queue is not None:
        application.job_queue.run_daily(weekly_job, time=dtime(20, 0, tzinfo=config.TIMEZONE), name="moodbloom_weekly")
