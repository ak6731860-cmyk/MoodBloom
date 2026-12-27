"""Batch 2 extras: group birthday countdown/cards, festival greetings, owner scheduled /cast, photo frame & sticker tools."""
from __future__ import annotations

import asyncio
import re
from datetime import datetime, timedelta, time as dtime

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

import birthdays
import cards
import cards2
import common
import config
import database
from common import JsonStore

store = JsonStore("extras2.json")
for _k, _v in (("bdaycards", {}), ("festivals_on", {}), ("custom_fest", {}), ("cast_jobs", {}), ("cast_seq", 0), ("fest_sent", {})):
    store.data.setdefault(_k, _v)

# ------------------------------------------------------------------ birthdays

def _name(rec: dict) -> str:
    return str(rec.get("name") or common.name_of(rec.get("user_id")) or "Friend")


async def countdown_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    if chat.type == "private":
        await update.effective_message.reply_text("🎂 Ye group command hai. Group me /countdown use karo.")
        return
    items = birthdays.get_group_upcoming_birthdays(chat.id, days=60)
    if not items:
        await update.effective_message.reply_text("🎂 Agle 60 din me koi birthday saved nahi hai.\nBirthday add karne ke liye bot ke DM me birthday set karein.")
        return
    lines = []
    for it in items[:10]:
        n = it["days_until"]
        when = "AAJ! 🎉" if n == 0 else "kal 🎈" if n == 1 else f"{n} din baad"
        lines.append(f"🎂 {_name(it)} — {when}")
    await update.effective_message.reply_text("⏳ BIRTHDAY COUNTDOWN\n━━━━━━━━━━━━━━━━━━━━\n\n" + "\n".join(lines))


async def _bday_card(bot, uid: int, name: str, chat_id: int) -> None:
    avatar = None
    try:
        import welcome_engine
        avatar = await welcome_engine._fetch_avatar(bot, uid)
    except Exception:
        pass
    buf = await cards.render(cards2.birthday_card, name, avatar, "HAPPY BIRTHDAY", "Aapka din bahut khaas ho!", "Cake kaato, party karo!")
    cap = f"🎂🎉 Happy Birthday {name}! 🎉🎂"
    if buf:
        await bot.send_photo(chat_id, photo=buf, caption=cap)
    else:
        await bot.send_message(chat_id, cap)


async def bdaycard_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    target = (msg.reply_to_message.from_user if msg.reply_to_message else None) or update.effective_user
    if common.on_cooldown(f"bdc{update.effective_user.id}", 20):
        return
    await _bday_card(context.bot, target.id, target.full_name, update.effective_chat.id)


async def bdaycards_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _toggle(update, context, "bdaycards", "🎂 Auto birthday cards (subah 8:30)")


async def festivals_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _toggle(update, context, "festivals_on", "🪔 Festival greetings (subah 8:00)")


async def _toggle(update: Update, context: ContextTypes.DEFAULT_TYPE, key: str, label: str) -> None:
    chat = update.effective_chat
    cid = str(chat.id)
    arg = (context.args[0].lower() if context.args else "")
    if arg not in ("on", "off"):
        on = store.data[key].get(cid, False)
        await update.effective_message.reply_text(f"{label}: {'ON ✅' if on else 'OFF ❌'}\nUse: /{common.command_name(update)} on|off  (sirf admin)")
        return
    if chat.type != "private" and not await common.is_admin(update, context):
        await update.effective_message.reply_text("🛡️ Ye sirf group admin kar sakta hai.")
        return
    store.data[key][cid] = arg == "on"
    store.touch()
    await update.effective_message.reply_text(f"{label}: {'ON ✅' if arg == 'on' else 'OFF ❌'}")


def _group_ids() -> list[int]:
    out = []
    for g in database.get_all_registered_groups(active_only=True):
        try:
            out.append(int(g.get("chat_id")))
        except (TypeError, ValueError):
            pass
    return out


async def bday_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    today = common.today()
    for cid in _group_ids():
        if not store.data["bdaycards"].get(str(cid)):
            continue
        for rec in birthdays.get_group_today_birthdays(cid):
            key = f"b{cid}:{rec.get('user_id')}"
            if store.data["fest_sent"].get(key) == today:
                continue
            store.data["fest_sent"][key] = today
            store.touch()
            try:
                await _bday_card(context.bot, int(rec["user_id"]), _name(rec), cid)
            except Exception as exc:
                print("bday card skipped:", cid, exc)
            await asyncio.sleep(0.2)


# ------------------------------------------------------------------ festivals (fixed-date only)

FIXED_FESTIVALS = {
    "01-01": "🎆 Happy New Year! Naya saal, nayi khushiyan ✨",
    "14-02": "💝 Happy Valentine's Day! Apno ko pyaar bhejo 💌",
    "08-03": "👩 Happy Women's Day! Har nari ko salaam 🌸",
    "26-01": "🇮🇳 Happy Republic Day! Jai Hind 🇮🇳",
    "15-08": "🇮🇳 Happy Independence Day! Jai Hind 🇮🇳",
    "05-09": "📚 Happy Teachers' Day! Apne guru ko yaad karo 🙏",
    "14-11": "🧸 Happy Children's Day! Bachpan zinda rakho 🎈",
    "25-12": "🎄 Merry Christmas! Khushiyan baanto 🎅",
    "31-12": "🥳 Happy New Year's Eve! Saal ka last din, maza karo 🎉",
}


def festival_today() -> str | None:
    key = common.now().strftime("%d-%m")
    return store.data["custom_fest"].get(key) or FIXED_FESTIVALS.get(key)


async def festival_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    text, today = festival_today(), common.today()
    if not text:
        return
    for cid in _group_ids():
        if not store.data["festivals_on"].get(str(cid)) or store.data["fest_sent"].get(f"f{cid}") == today:
            continue
        store.data["fest_sent"][f"f{cid}"] = today
        store.touch()
        try:
            await context.bot.send_message(cid, text)
        except Exception as exc:
            print("festival greeting skipped:", cid, exc)
        await asyncio.sleep(0.1)


async def festival_owner_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Owner: /festival list | add DD-MM text | del DD-MM  (Diwali/Holi/Eid wagairah ki dates khud add karo)."""
    if not config.is_owner(update.effective_user.id):
        return
    args = context.args or []
    reply = update.effective_message.reply_text
    if args[:1] == ["add"] and len(args) >= 3 and re.fullmatch(r"\d{2}-\d{2}", args[1]):
        store.data["custom_fest"][args[1]] = " ".join(args[2:])[:500]
        store.touch()
        await reply(f"✅ {args[1]} par greeting set ho gayi.")
    elif args[:1] == ["del"] and len(args) == 2:
        store.data["custom_fest"].pop(args[1], None)
        store.touch()
        await reply("🗑️ Hata diya.")
    else:
        mine = "\n".join(f"{k}: {v}" for k, v in sorted(store.data["custom_fest"].items())) or "(koi nahi)"
        await reply("🪔 FESTIVALS\n\nBuilt-in: " + ", ".join(sorted(FIXED_FESTIVALS)) + f"\n\nCustom:\n{mine}\n\n"
                    "Add: /festival add 14-03 Happy Holi! 🎨\nDelete: /festival del 14-03")


# ------------------------------------------------------------------ owner scheduled cast

TIME_RE = re.compile(r"^(?:(\d{1,2})-(\d{1,2})(?:-(\d{4}))?\s+)?(\d{1,2}):(\d{2})\s*(.*)$", re.S)


def parse_when(text: str, now: datetime) -> tuple[datetime, str] | None:
    m = TIME_RE.match(text.strip())
    if not m:
        return None
    dd, mm, yy, hh, mi, rest = m.groups()
    try:
        if dd:
            when = now.replace(year=int(yy) if yy else now.year, month=int(mm), day=int(dd), hour=int(hh), minute=int(mi), second=0, microsecond=0)
            if not yy and when <= now:
                when = when.replace(year=when.year + 1)
        else:
            when = now.replace(hour=int(hh), minute=int(mi), second=0, microsecond=0)
            if when <= now:
                when = when + timedelta(days=1)
    except ValueError:
        return None
    return when, rest.strip()


CASTAT_USAGE = ("⏰ SCHEDULED CAST\n\n/castat 21:30 Aapka message\n/castat 25-12 09:00 Merry Christmas!\n"
                "Ya kisi message ko reply karke: /castat 21:30\n\n(IST time. /castlist, /castdel <id>)")


async def castat_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    import owner_tools
    if not owner_tools.is_owner_update(update):
        return
    msg = update.effective_message
    if update.effective_chat.type != "private":
        await msg.reply_text("⏰ /castat sirf private chat me chalta hai.")
        return
    parsed = parse_when(common.command_args_text(update), common.now())
    if not parsed:
        await msg.reply_text(CASTAT_USAGE)
        return
    when, rest = parsed
    if msg.reply_to_message:
        pending = owner_tools.build_pending_from_message(msg)
    elif rest:
        pending = {"mode": "text", "text": rest, "label": "💬 Text", "snippet": rest[:160]}
    else:
        await msg.reply_text(CASTAT_USAGE)
        return
    store.data["cast_seq"] += 1
    jid = str(store.data["cast_seq"])
    store.data["cast_jobs"][jid] = {"at": when.strftime("%Y-%m-%d %H:%M"), "pending": pending, "owner": update.effective_user.id}
    store.touch()
    await msg.reply_text(f"✅ Cast #{jid} schedule ho gaya\n🕒 {when.strftime('%d %b %Y, %I:%M %p')} IST\n📦 {pending['label']}")


async def castlist_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not config.is_owner(update.effective_user.id):
        return
    jobs = store.data["cast_jobs"]
    if not jobs:
        await update.effective_message.reply_text("⏰ Koi scheduled cast nahi hai.")
        return
    await update.effective_message.reply_text("⏰ SCHEDULED CASTS\n\n" + "\n".join(
        f"#{j} — {v['at']} — {v['pending'].get('label', '')}" for j, v in sorted(jobs.items(), key=lambda kv: kv[1]["at"])))


async def castdel_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not config.is_owner(update.effective_user.id):
        return
    jid = (context.args[0].lstrip("#") if context.args else "")
    ok = store.data["cast_jobs"].pop(jid, None) is not None
    store.touch()
    await update.effective_message.reply_text("🗑️ Cancel kar diya." if ok else "❌ Is id ka cast nahi mila.")


async def cast_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    import owner_tools
    if owner_tools._RUNNING["active"]:
        return
    nowtxt = common.now().strftime("%Y-%m-%d %H:%M")
    due = [(j, v) for j, v in store.data["cast_jobs"].items() if v["at"] <= nowtxt]
    for jid, job in sorted(due, key=lambda kv: kv[1]["at"]):
        store.data["cast_jobs"].pop(jid, None)
        store.touch()
        owner_tools._RUNNING.update({"active": True, "stop": False})
        try:
            users, groups = owner_tools.recipients()
            stats = await owner_tools.run_cast(context.bot, job["owner"], None, job["pending"], users, groups)
            owner_tools._log_cast(job["pending"]["label"], stats)
            report = "⏰ Scheduled cast #" + jid + "\n\n" + owner_tools._report_text(job["pending"]["label"], stats)
        except Exception as exc:
            report = f"❌ Scheduled cast #{jid} fail hua: {exc}"
        finally:
            owner_tools._RUNNING.update({"active": False, "stop": False})
        try:
            await context.bot.send_message(job["owner"], report)
        except Exception:
            pass
        break  # one per tick; the next one goes on the next run


# ------------------------------------------------------------------ photo tools

async def _reply_photo_bytes(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bytes | None:
    src = update.effective_message.reply_to_message
    if not src or not src.photo:
        await update.effective_message.reply_text("🖼️ Kisi photo ko reply karke ye command use karo.")
        return None
    try:
        f = await context.bot.get_file(src.photo[-1].file_id)
        return bytes(await f.download_as_bytearray())
    except Exception:
        await update.effective_message.reply_text("⚠️ Photo download nahi ho payi. Dobara try karo.")
        return None


async def frame_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/frame [gold|rose|ocean|mint|night] [caption]  (reply to a photo)"""
    if common.on_cooldown(f"frame{update.effective_user.id}", 8):
        return
    args = context.args or []
    style = args[0].lower() if args and args[0].lower() in cards2.FRAMES else "rose"
    caption = " ".join(args[1:] if args and args[0].lower() in cards2.FRAMES else args)
    data = await _reply_photo_bytes(update, context)
    if data is None:
        return
    buf = await cards.render(cards2.framed_photo, data, style, caption)
    if buf:
        await update.effective_message.reply_photo(photo=buf, caption=f"🖼️ Frame: {style}  (styles: {', '.join(cards2.FRAMES)})")
    else:
        await update.effective_message.reply_text("⚠️ Frame nahi ban paya.")


async def stickerize_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if common.on_cooldown(f"stk{update.effective_user.id}", 8):
        return
    data = await _reply_photo_bytes(update, context)
    if data is None:
        return
    buf = await cards.render(cards2.sticker_webp, data)
    if buf:
        await update.effective_message.reply_sticker(sticker=buf)
    else:
        await update.effective_message.reply_text("⚠️ Sticker nahi ban paya.")


def register_handlers(application: Application) -> None:
    for names, fn in ((["countdown", "bdays"], countdown_command), ("bdaycard", bdaycard_command),
                      ("bdaycards", bdaycards_command), ("festivals", festivals_command),
                      ("festival", festival_owner_command), ("castat", castat_command),
                      ("castlist", castlist_command), ("castdel", castdel_command),
                      ("frame", frame_command), (["stickerize", "tosticker"], stickerize_command)):
        application.add_handler(CommandHandler(names, fn))
    jq = application.job_queue
    if jq is not None:
        jq.run_daily(festival_job, time=dtime(8, 0, tzinfo=config.TIMEZONE), name="moodbloom_festival")
        jq.run_daily(bday_job, time=dtime(8, 30, tzinfo=config.TIMEZONE), name="moodbloom_bdaycards")
        jq.run_repeating(cast_job, interval=30, first=40, name="moodbloom_castat")
