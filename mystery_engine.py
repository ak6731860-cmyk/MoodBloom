"""MoodBloom Mystery Club v2 — "Case Files".

Real detective-style cases (see case_files.py): a story, 4 suspects with statements, and clues that
open up step by step. Accuse the culprit; wrong accusations clear a suspect for everybody.

Private chat : you have 2 accusations per case.
Group chat   : everyone has 1 accusation per case; the FIRST correct detective wins the reward.

Public API used elsewhere: MYSTERIES, mystery_command, handle_mystery_callback, register_mystery_handlers,
daily_index(), daily_teaser().
"""
from __future__ import annotations

import time as _time

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import TelegramError
from telegram.ext import ContextTypes

import common
from case_files import CASES, LEVELS
from common import JsonStore

store = JsonStore("mystery2.json")
for _k, _v in (("users", {}), ("live", {}), ("daily", {})):
    store.data.setdefault(_k, _v)

MYSTERIES = [{"title": c["title"], "clues": c["clues"][:2]} for c in CASES]   # kept for older callers
HEAD = "━━━━━━━━━━━━━━━━━━━━"
NUM = ["1️⃣", "2️⃣", "3️⃣", "4️⃣"]
START_CLUES = 2
CLUE_COST = {3: 0, 4: 10, 5: 20}          # coins charged to whoever opens clue N
MAX_TRIES_PRIVATE, MAX_TRIES_GROUP = 2, 1
PER_PAGE = 6
RANKS = [(0, "🔍 Rookie"), (60, "🕵️ Constable"), (200, "🧠 Inspector"), (450, "🎩 Detective"),
         (900, "👑 Chief Inspector"), (1800, "🌟 Sherlock")]


# ------------------------------------------------------------------ progress

def _u(uid: int, name: str | None = None) -> dict:
    rec = store.data["users"].setdefault(str(uid), {"name": name or "Detective", "points": 0, "solved": [],
                                                     "streak": 0, "last_daily": "", "best_streak": 0})
    if name:
        rec["name"] = name
    return rec


def rank_for(points: int) -> str:
    return [label for need, label in RANKS if points >= need][-1]


def next_rank(points: int) -> str:
    for need, label in RANKS:
        if points < need:
            return f"{label} ke liye {need - points} points aur"
    return "Aap sabse upar ho 👑"


def daily_index() -> int:
    return (common.now().date().toordinal() - 1) % len(CASES)


def _level(i: int) -> tuple[str, str, int]:
    return LEVELS[CASES[i]["level"]]


# ------------------------------------------------------------------ text builders

def _short(text: str, limit: int, sentences: int = 2) -> str:
    """Compact display: keep up to `sentences` sentences, never beyond `limit` chars."""
    import re
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    out = ""
    for p in parts[:sentences]:
        if out and len(out) + len(p) + 1 > limit:
            break
        out = f"{out} {p}".strip()
    if len(out) > limit:
        out = out[:limit].rsplit(" ", 1)[0].rstrip(",;:- ") + "…"
    return out


def case_text(i: int, clues: int, cleared: list[int], banner: str | None = None) -> str:
    c = CASES[i]
    icon, label, _ = _level(i)
    lines = [f"🕵️ CASE #{i + 1}: {c['title']}", f"{icon} {label}", HEAD]
    if banner:
        lines += [banner, ""]
    lines += [f"📖 {_short(c['story'], 170)}", "", "👥 SUSPECTS"]
    for j, (name, role, said) in enumerate(c["suspects"]):
        mark = "❌ " if j in cleared else ""
        lines.append(f"{NUM[j]} {mark}{name} ({role}): \"{_short(said, 75, 1)}\"")
    lines += ["", f"🔎 CLUES ({clues}/{len(c['clues'])})"]
    lines += [f"{n}. {t}" for n, t in enumerate(c["clues"][:clues], 1)]
    lines += [HEAD, "Kaun hai gunehgaar? 👇"]
    return "\n".join(lines)


def solved_text(i: int, winner: str, points: int, coins: int, clues: int) -> str:
    c = CASES[i]
    return (f"🕵️ CASE #{i + 1}: {c['title']} — SOLVED ✅\n{HEAD}\n"
            f"🏆 {winner} ne gunehgaar pakad liya: {c['suspects'][c['culprit']][0]}!\n"
            f"⭐ +{points} points   🪙 +{coins} coins   (clues khule: {clues})\n\n"
            f"🧩 KAISE PAKDA:\n{_short(c['solution'], 260, 3)}")


def failed_text(i: int) -> str:
    c = CASES[i]
    return (f"🕵️ CASE #{i + 1}: {c['title']} — UNSOLVED ❌\n{HEAD}\n"
            f"Asli gunehgaar tha: {c['suspects'][c['culprit']][0]}\n\n🧩 KAISE PAKDA JA SAKTA THA:\n{_short(c['solution'], 260, 3)}")


def hub_text(uid: int) -> str:
    rec = _u(uid)
    done = len(rec["solved"])
    return (f"🕵️ MYSTERY CLUB\n{HEAD}\n"
            f"{rank_for(rec['points'])} • ⭐ {rec['points']} points\n"
            f"📁 Cases solved: {done}/{len(CASES)}   🔥 Daily streak: {rec['streak']}\n"
            f"🎯 {next_rank(rec['points'])}\n\n"
            "Har case me kahani, 4 suspects aur clues hote hain. Clues se pata lagao ki kiska bayan jhootha hai!\n"
            "• Kam clues me solve = zyada points\n• Group me sabse pehle sahi pakadne wale ko inaam")


def hub_keyboard(group: bool) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton("🎲 Naya case", callback_data="mb_mystery|new"),
             InlineKeyboardButton("📅 Aaj ka case", callback_data="mb_mystery|daily")],
            [InlineKeyboardButton("📁 Saare cases", callback_data="mb_mystery|menu|0"),
             InlineKeyboardButton("🏆 Top detectives", callback_data="mb_mystery|top")]]
    if not group:
        rows.append([InlineKeyboardButton("🏠 Home", callback_data="home")])
    return InlineKeyboardMarkup(rows)


def case_keyboard(i: int, clues: int, cleared: list[int], group: bool) -> InlineKeyboardMarkup:
    c = CASES[i]
    accuse = [InlineKeyboardButton(f"{NUM[j]} {c['suspects'][j][0].split()[0]}", callback_data=f"mb_mystery|acc|{i}|{j}")
              for j in range(len(c["suspects"])) if j not in cleared]
    rows = [accuse[k:k + 2] for k in range(0, len(accuse), 2)]
    nxt = clues + 1
    if nxt <= len(c["clues"]):
        cost = CLUE_COST.get(nxt, 0)
        rows.append([InlineKeyboardButton(f"🔎 Clue {nxt}" + (f" ({cost} 🪙)" if cost else " (free)"),
                                          callback_data=f"mb_mystery|clue|{i}")])
    tail = [InlineKeyboardButton("🎲 Naya case", callback_data="mb_mystery|new")]
    if not group:
        tail.append(InlineKeyboardButton("🏳️ Hal batao", callback_data=f"mb_mystery|give|{i}"))
    rows.append(tail)
    return InlineKeyboardMarkup(rows)


def after_keyboard(group: bool) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton("🎲 Agla case", callback_data="mb_mystery|new"),
             InlineKeyboardButton("🏆 Top", callback_data="mb_mystery|top")]]
    return InlineKeyboardMarkup(rows)


def daily_teaser() -> tuple[str, int]:
    i = daily_index()
    c = CASES[i]
    icon, label, _ = _level(i)
    text = (f"🕵️ AAJ KA MYSTERY\n{HEAD}\n🔎 {c['title']}  {icon} {label}\n\n📖 {_short(c['story'], 120, 1)}\n\n"
            "👥 4 suspects, ek jhootha bayan. Case kholo aur gunehgaar pakdo! +bonus coins 🪙")
    return text, i


# ------------------------------------------------------------------ live state (survives restarts)

def _key(chat_id: int, msg_id: int) -> str:
    return f"{chat_id}:{msg_id}"


def _live(chat_id: int, msg_id: int, i: int | None = None) -> dict | None:
    live = store.data["live"]
    st = live.get(_key(chat_id, msg_id))
    if st is None and i is not None:
        st = live[_key(chat_id, msg_id)] = {"case": i, "clues": START_CLUES, "cleared": [], "tries": {}, "done": False,
                                            "t": _time.time()}
        if len(live) > 300:
            for k in sorted(live, key=lambda k: live[k].get("t", 0))[:100]:
                live.pop(k, None)
        store.touch()
    return st


def pick_case(uid: int) -> int:
    solved = set(_u(uid)["solved"])
    fresh = [i for i in range(len(CASES)) if i not in solved]
    import random
    return random.choice(fresh or list(range(len(CASES))))


# ------------------------------------------------------------------ actions

async def _present(update: Update, text: str, markup: InlineKeyboardMarkup, group: bool, new_message: bool) -> object | None:
    q = update.callback_query
    msg = q.message if q else update.effective_message
    if new_message or not q:
        return await msg.reply_text(text, reply_markup=markup)
    try:
        await msg.edit_text(text, reply_markup=markup)
        return msg
    except TelegramError:
        return msg


async def show_hub(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    group = update.effective_chat.type != "private"
    await _present(update, hub_text(update.effective_user.id), hub_keyboard(group), group, new_message=not update.callback_query)


async def open_case(update: Update, context: ContextTypes.DEFAULT_TYPE, i: int) -> None:
    if not 0 <= i < len(CASES):
        return
    group = update.effective_chat.type != "private"
    text = case_text(i, START_CLUES, [])
    sent = await _present(update, text, case_keyboard(i, START_CLUES, [], group), group, new_message=group)
    if sent is not None:
        _live(sent.chat_id, sent.message_id, i)


async def mystery_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    common.remember(update.effective_user)
    arg = (context.args[0].lower() if context.args else "")
    if arg in ("daily", "aaj"):
        return await open_case(update, context, daily_index())
    if arg in ("new", "start"):
        return await open_case(update, context, pick_case(update.effective_user.id))
    await show_hub(update, context)


async def _show_menu(update: Update, page: int) -> None:
    uid = update.effective_user.id
    solved = set(_u(uid)["solved"])
    pages = max(1, -(-len(CASES) // PER_PAGE))
    page = max(0, min(page, pages - 1))
    rows = []
    for i in range(page * PER_PAGE, min(len(CASES), (page + 1) * PER_PAGE)):
        icon = _level(i)[0]
        rows.append([InlineKeyboardButton(f"{'✅' if i in solved else icon} #{i + 1} {CASES[i]['title']}",
                                          callback_data=f"mb_mystery|open|{i}")])
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("⬅️", callback_data=f"mb_mystery|menu|{page - 1}"))
    nav.append(InlineKeyboardButton(f"{page + 1}/{pages}", callback_data="mb_mystery|noop"))
    if page < pages - 1:
        nav.append(InlineKeyboardButton("➡️", callback_data=f"mb_mystery|menu|{page + 1}"))
    rows += [nav, [InlineKeyboardButton("↩️ Mystery Club", callback_data="mb_mystery|hub")]]
    group = update.effective_chat.type != "private"
    await _present(update, f"📁 CASE FILES\n{HEAD}\n🟢 easy  🟡 medium  🔴 hard   ✅ solved", InlineKeyboardMarkup(rows), group, False)


async def _show_top(update: Update) -> None:
    ranked = sorted(store.data["users"].values(), key=lambda r: r["points"], reverse=True)[:10]
    lines = [f"🏆 TOP DETECTIVES\n{HEAD}"]
    for n, r in enumerate(ranked, 1):
        if r["points"] <= 0:
            break
        medal = {1: "🥇", 2: "🥈", 3: "🥉"}.get(n, f"{n}.")
        lines.append(f"{medal} {str(r['name'])[:20]} — ⭐ {r['points']} • {len(r['solved'])} cases • {rank_for(r['points'])}")
    if len(lines) == 1:
        lines.append("Abhi koi detective nahi. Pehla case solve karo!")
    group = update.effective_chat.type != "private"
    await _present(update, "\n".join(lines), InlineKeyboardMarkup([[InlineKeyboardButton("↩️ Mystery Club", callback_data="mb_mystery|hub")]]), group, False)


def _points_for(i: int, clues: int) -> int:
    return max(10, _level(i)[2] - 8 * (clues - START_CLUES))


async def _accuse(update: Update, context: ContextTypes.DEFAULT_TYPE, i: int, j: int) -> None:
    q, user = update.callback_query, update.effective_user
    group = update.effective_chat.type != "private"
    st = _live(q.message.chat_id, q.message.message_id, i)
    c = CASES[i]
    if st["done"]:
        return await q.answer("Ye case ho chuka hai. Naya case kholo 🎲", show_alert=True)
    if j in st["cleared"] or not 0 <= j < len(c["suspects"]):
        return await q.answer("Is suspect ko pehle hi clear kiya ja chuka hai.", show_alert=True)
    limit = MAX_TRIES_GROUP if group else MAX_TRIES_PRIVATE
    used = st["tries"].get(str(user.id), 0)
    if used >= limit:
        return await q.answer("Aapke accusations khatam ho gaye. Doosre detectives ko try karne do 🕵️" if group
                              else "Accusations khatam!", show_alert=True)
    st["tries"][str(user.id)] = used + 1
    store.touch()
    name = user.first_name or "Detective"
    if j == c["culprit"]:
        st["done"] = True
        pts = _points_for(i, st["clues"])
        coins = pts // 2
        rec = _u(user.id, name)
        first_time = i not in rec["solved"]
        if first_time:
            rec["solved"].append(i)
            rec["points"] += pts
        else:
            pts, coins = pts // 4, coins // 4          # replaying a solved case pays a little only
            rec["points"] += pts
        bonus = ""
        if i == daily_index() and common.today() not in rec.get("daily_done", []):
            rec.setdefault("daily_done", []).append(common.today())
            rec["daily_done"] = rec["daily_done"][-5:]
            rec["streak"] = rec["streak"] + 1 if rec.get("last_daily") == common.yesterday() else 1
            rec["best_streak"] = max(rec.get("best_streak", 0), rec["streak"])
            rec["last_daily"] = common.today()
            coins += 20
            bonus = f"\n📅 Daily case bonus +20 🪙  (streak {rec['streak']} 🔥)"
        try:
            import economy
            economy.add_coins(user.id, coins, "mystery")
        except Exception:
            pass
        store.touch()
        await q.answer("Sahi pakda! 🎉")
        try:
            await q.message.edit_text(solved_text(i, name, pts, coins, st["clues"]) + bonus, reply_markup=after_keyboard(group))
        except TelegramError:
            pass
        try:
            import badges
            await badges.announce_new(context, q.message.chat_id, user)
        except Exception:
            pass
        return
    # wrong accusation
    st["cleared"].append(j)
    left = len(c["suspects"]) - len(st["cleared"])
    if not group and st["tries"][str(user.id)] >= MAX_TRIES_PRIVATE:
        st["done"] = True
        store.touch()
        await q.answer("Galat! Accusations khatam.", show_alert=True)
        try:
            await q.message.edit_text(failed_text(i), reply_markup=after_keyboard(group))
        except TelegramError:
            pass
        return
    await q.answer(f"❌ {c['suspects'][j][0]} gunehgaar nahi nikla!", show_alert=True)
    banner = f"❌ {name} ne {c['suspects'][j][0]} par ilzaam lagaya — galat nikla!"
    try:
        await q.message.edit_text(case_text(i, st["clues"], st["cleared"], banner), reply_markup=case_keyboard(i, st["clues"], st["cleared"], group))
    except TelegramError:
        pass


async def _clue(update: Update, context: ContextTypes.DEFAULT_TYPE, i: int) -> None:
    q, user = update.callback_query, update.effective_user
    group = update.effective_chat.type != "private"
    st = _live(q.message.chat_id, q.message.message_id, i)
    c = CASES[i]
    if st["done"]:
        return await q.answer("Ye case ho chuka hai.", show_alert=True)
    if st["clues"] >= len(c["clues"]):
        return await q.answer("Saare clues khul chuke hain.", show_alert=True)
    nxt = st["clues"] + 1
    cost = CLUE_COST.get(nxt, 0)
    if cost:
        try:
            import economy
            if not economy.spend(user.id, cost):
                return await q.answer(f"Is clue ke liye {cost} coins chahiye. /checkin aur /spin se coins kamao!", show_alert=True)
        except Exception:
            pass
    st["clues"] = nxt
    store.touch()
    await q.answer(f"Clue {nxt} khul gaya 🔎")
    try:
        await q.message.edit_text(case_text(i, nxt, st["cleared"], f"🔎 {user.first_name} ne clue {nxt} khola"),
                                  reply_markup=case_keyboard(i, nxt, st["cleared"], group))
    except TelegramError:
        pass


async def _give_up(update: Update, context: ContextTypes.DEFAULT_TYPE, i: int) -> None:
    q = update.callback_query
    st = _live(q.message.chat_id, q.message.message_id, i)
    if update.effective_chat.type != "private":
        return await q.answer("Group me give-up nahi hota.", show_alert=True)
    st["done"] = True
    store.touch()
    await q.answer()
    try:
        await q.message.edit_text(failed_text(i), reply_markup=after_keyboard(False))
    except TelegramError:
        pass


# ------------------------------------------------------------------ router

async def handle_mystery_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not q:
        return
    parts = (q.data or "").split("|")
    action = parts[1] if len(parts) > 1 else ""
    user = update.effective_user
    common.remember(user)
    _u(user.id, user.first_name or "Detective")

    def num(k: int) -> int | None:
        try:
            v = int(parts[k])
            return v if 0 <= v < 1000 else None
        except (IndexError, ValueError):
            return None

    if action == "noop":
        return await q.answer()
    if action == "hub":
        await q.answer()
        return await show_hub(update, context)
    if action == "top":
        await q.answer()
        return await _show_top(update)
    if action == "menu":
        await q.answer()
        return await _show_menu(update, num(2) or 0)
    if action in ("new", "start"):
        await q.answer()
        return await open_case(update, context, pick_case(user.id))
    if action == "daily":
        await q.answer()
        return await open_case(update, context, daily_index())
    i = num(2)
    if i is None or i >= len(CASES):
        return await q.answer("Ye purani mystery thi. /mystery se naya case kholo 🕵️", show_alert=True)
    if action == "open":
        await q.answer()
        return await open_case(update, context, i)
    if action == "acc":
        j = num(3)
        return await _accuse(update, context, i, j if j is not None else -1)
    if action == "clue":
        return await _clue(update, context, i)
    if action == "give":
        return await _give_up(update, context, i)
    await q.answer("Ye purani mystery thi. /mystery se naya case kholo 🕵️", show_alert=True)


def register_mystery_handlers(application):
    # bot.py registers the shared command + callback handlers to avoid duplicate routing.
    return application
