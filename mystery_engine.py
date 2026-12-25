"""MoodBloom Mystery Club — polished V6 engine.

* Hub with detective rank, solved count, points and streak.
* 87 cases split into Easy / Medium / Hard.
* Full answer text is shown in the message; buttons are clean A/B/C letters.
* Two tries per case + one hint (removes a wrong option).
* Points / XP are awarded once per case (no farming); leaderboard of top detectives.
* Group mode: anyone can answer, wrong tries are private toasts, first correct answer wins.

Callback compatibility (the daily scheduler uses `mb_mystery|open|<index>`):
    mb_mystery|start|new|hub|top|noop
    mb_mystery|diff|<easy|medium|hard>
    mb_mystery|menu|<page>        mb_mystery|open|<index>
    mb_mystery|ans|<index>|<original option>
    mb_mystery|hint|<index>       mb_mystery|giveup|<index>
    mb_mystery|answer|<index>|<pos>   (legacy buttons from old messages)
"""
from __future__ import annotations

import json
import random
from datetime import date
from pathlib import Path
from threading import RLock
from typing import Any

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import BadRequest

from mystery_data import MYSTERIES

MYSTERIES_PER_PAGE = 8
MAX_TRIES = 2
PROGRESS_FILE = Path(__file__).resolve().parent / "data" / "mystery_progress.json"
_LOCK = RLock()

LETTERS = ["Ⓐ", "Ⓑ", "Ⓒ", "Ⓓ", "Ⓔ"]
NUMBERS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣"]
DIFFICULTY = {
    "easy": ("🟢", "Easy", 3),
    "medium": ("🟡", "Medium", 5),
    "hard": ("🔴", "Hard", 8),
}
RANKS = [
    (0, "🔍 Rookie"),
    (3, "🕵️ Junior Detective"),
    (8, "🧠 Sharp Investigator"),
    (15, "🎩 Senior Detective"),
    (30, "👑 Master Detective"),
    (60, "🌟 Legendary Sleuth"),
]
HEAD = "━━━━━━━━━━━━━━━━━━━━"


# ============================================================
# BACKWARD-COMPATIBLE HELPERS (kept for old callers / tests)
# ============================================================

def mask_answer_text(text):
    clean = str(text).strip()
    if not clean:
        return "••••••"
    if len(clean) <= 12:
        return clean[:1] + "..."
    if len(clean) <= 18:
        return clean[: max(2, min(8, len(clean) // 2))] + "..."
    return clean[:18] + "..."


def build_mystery_choices(answers):
    choices = []
    for entry in answers:
        if isinstance(entry, dict):
            label, correct = entry.get("label"), entry.get("correct", False)
        else:
            label, correct = entry
        choices.append({"full": label, "display": mask_answer_text(label), "correct": bool(correct)})
    return choices


# ============================================================
# CASE HELPERS
# ============================================================

def case_difficulty(index: int) -> str:
    case = MYSTERIES[index]
    level = str(case.get("difficulty") or "").lower()
    if level in DIFFICULTY:
        return level
    return "medium" if len(case.get("clues", [])) >= 4 else "easy"


def difficulty_counts() -> dict[str, int]:
    counts = {key: 0 for key in DIFFICULTY}
    for index in range(len(MYSTERIES)):
        counts[case_difficulty(index)] += 1
    return counts


def correct_index(index: int) -> int:
    for position, (_, is_correct) in enumerate(MYSTERIES[index]["answers"]):
        if is_correct:
            return position
    return 0


def rank_for(solved: int) -> str:
    title = RANKS[0][1]
    for minimum, name in RANKS:
        if solved >= minimum:
            title = name
    return title


def next_rank_info(solved: int) -> str:
    for minimum, name in RANKS:
        if minimum > solved:
            return f"{minimum - solved} more case(s) → {name}"
    return "Top rank reached 🌟"


def _bar(done: int, total: int, width: int = 12) -> str:
    filled = int(width * done / total) if total else 0
    return "█" * filled + "░" * (width - filled)


def _safe_index(value: Any) -> int | None:
    try:
        index = int(value)
    except (TypeError, ValueError):
        return None
    return index if 0 <= index < len(MYSTERIES) else None


# ============================================================
# PROGRESS STORAGE
# ============================================================

def _load() -> dict[str, Any]:
    try:
        data = json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("users"), dict):
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"users": {}}


def _save(data: dict[str, Any]) -> None:
    PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = PROGRESS_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    temp.replace(PROGRESS_FILE)


def _blank(name: str = "Detective") -> dict[str, Any]:
    return {"name": name, "solved": [], "points": 0, "streak": 0, "best_streak": 0, "failed": 0, "last": None}


def get_progress(user_id: int) -> dict[str, Any]:
    with _LOCK:
        user = _load()["users"].get(str(user_id))
    merged = _blank()
    if isinstance(user, dict):
        merged.update(user)
    return merged


def record_result(user_id: int, name: str, index: int, solved: bool, tries: int, hint_used: bool) -> dict[str, Any]:
    """Store a finished case. Points are only awarded the first time a case is solved."""
    with _LOCK:
        data = _load()
        user = data["users"].setdefault(str(user_id), _blank(name))
        for key, value in _blank(name).items():
            user.setdefault(key, value)
        user["name"] = name or user.get("name", "Detective")
        user["last"] = date.today().isoformat()
        awarded, first_time = 0, False
        if solved:
            first_time = index not in user["solved"]
            user["streak"] += 1
            user["best_streak"] = max(user["best_streak"], user["streak"])
            if first_time:
                base = DIFFICULTY[case_difficulty(index)][2]
                awarded = base if tries <= 1 else max(1, (base + 1) // 2)
                if hint_used:
                    awarded = max(1, awarded - 1)
                user["solved"].append(index)
                user["points"] += awarded
        else:
            user["streak"] = 0
            user["failed"] += 1
        _save(data)
        snapshot = dict(user)
    if awarded:
        try:  # shared XP system (best effort)
            import xp_system
            xp_system.add_xp(user_id, awarded, "mystery")
        except Exception as exc:
            print("Mystery XP warning:", exc)
    return {"awarded": awarded, "first_time": first_time, "progress": snapshot}


def leaderboard(limit: int = 5) -> list[dict[str, Any]]:
    with _LOCK:
        users = list(_load()["users"].values())
    users = [u for u in users if isinstance(u, dict) and u.get("solved")]
    users.sort(key=lambda u: (-int(u.get("points", 0)), -len(u.get("solved", []))))
    return users[:limit]


# ============================================================
# TEXT + KEYBOARDS
# ============================================================

def _btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text, callback_data=data)


def _is_private(update) -> bool:
    chat = update.effective_chat
    return not chat or chat.type == "private"


def _home_button(update) -> InlineKeyboardButton:
    return _btn("🏠 Home", "home") if _is_private(update) else _btn("👥 Group", "menu_group")


def hub_text(user_id: int) -> str:
    progress = get_progress(user_id)
    solved = len(progress["solved"])
    total = len(MYSTERIES)
    counts = difficulty_counts()
    return (
        "🕵️ MOODBLOOM MYSTERY CLUB\n"
        f"{HEAD}\n\n"
        f"📁 {total} cases  •  🟢 {counts['easy']}  🟡 {counts['medium']}  🔴 {counts['hard']}\n\n"
        f"🏅 Rank: {rank_for(solved)}\n"
        f"🔎 Solved: {solved}/{total}  [{_bar(solved, total)}]\n"
        f"⭐ Points: {progress['points']}   🔥 Streak: {progress['streak']}   🏆 Best: {progress['best_streak']}\n"
        f"🎯 Next: {next_rank_info(solved)}\n\n"
        "Clues padho aur sabse sahi explanation chuno.\n"
        f"Har case par {MAX_TRIES} tries aur 1 hint milta hai. Points sirf pehli baar solve karne par."
    )


def hub_keyboard(update) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [_btn("🎲 Random Case", "mb_mystery|new")],
        [_btn("🟢 Easy", "mb_mystery|diff|easy"), _btn("🟡 Medium", "mb_mystery|diff|medium"), _btn("🔴 Hard", "mb_mystery|diff|hard")],
        [_btn("📚 Browse Cases", "mb_mystery|menu|0"), _btn("🏆 Top Detectives", "mb_mystery|top")],
        [_home_button(update)],
    ])


def case_text(index: int, wrong: set[int] | None = None, banner: str | None = None) -> str:
    case = MYSTERIES[index]
    wrong = wrong or set()
    emoji, label, points = DIFFICULTY[case_difficulty(index)]
    clues = "\n".join(f"{NUMBERS[i] if i < len(NUMBERS) else '▫️'} {clue}" for i, clue in enumerate(case["clues"]))
    options = []
    for position, (answer, _) in enumerate(case["answers"]):
        mark = "✖️" if position in wrong else LETTERS[position]
        options.append(f"{mark} {answer}")
    parts = [
        f"🕵️ CASE #{index + 1} • {case['title']}",
        f"{emoji} {label}  •  ⭐ up to {points} pts  •  🔎 {len(case['clues'])} clues",
        HEAD,
        "",
        "🔎 CLUES",
        clues,
        "",
        "❓ Kya hua tha? Sabse sahi explanation chuno:",
        "",
        "\n\n".join(options),
    ]
    if banner:
        parts += ["", banner]
    return "\n".join(parts)


def case_keyboard(index: int, order: list[int], wrong: set[int], hint_used: bool, group: bool) -> InlineKeyboardMarkup:
    row = [_btn(LETTERS[pos], f"mb_mystery|ans|{index}|{pos}") for pos in order if pos not in wrong]
    rows = [row]
    if not group:
        extra = []
        if not hint_used and len(row) > 2:
            extra.append(_btn("💡 Hint", f"mb_mystery|hint|{index}"))
        extra.append(_btn("🏳️ Give up", f"mb_mystery|giveup|{index}"))
        rows.append(extra)
    rows.append([_btn("🎲 New Case", "mb_mystery|new"), _btn("🕵️ Hub", "mb_mystery|hub")])
    return InlineKeyboardMarkup(rows)


def solved_text(index: int, result: dict[str, Any], tries: int, solver: str | None = None) -> str:
    case = MYSTERIES[index]
    progress = result["progress"]
    solved = len(progress["solved"])
    if result["first_time"]:
        reward = f"⭐ +{result['awarded']} points" + (" (first try!)" if tries <= 1 else " (second try)")
    else:
        reward = "ℹ️ Ye case pehle solve ho chuka hai — nayi points nahi."
    who = f"🏆 Solved by {solver}\n" if solver else ""
    return (
        f"🕵️ CASE #{index + 1} • {case['title']}\n"
        f"{HEAD}\n\n"
        "✨ CASE SOLVED! ✨\n"
        f"{who}\n"
        f"🔎 SOLUTION\n{case['answers'][correct_index(index)][0]}\n\n"
        f"{reward}\n"
        f"🔥 Streak: {progress['streak']}   🔎 Solved: {solved}/{len(MYSTERIES)}\n"
        f"🏅 {rank_for(solved)}"
    )


def failed_text(index: int, chosen: int | None = None) -> str:
    case = MYSTERIES[index]
    picked = f"🫵 Tumhara option:\n{case['answers'][chosen][0]}\n\n" if chosen is not None else ""
    return (
        f"🕵️ CASE #{index + 1} • {case['title']}\n"
        f"{HEAD}\n\n"
        "🔒 CASE CLOSED\n\n"
        f"{picked}"
        f"✅ SAHI JAWAB\n{case['answers'][correct_index(index)][0]}\n\n"
        "💡 Tip: har clue ko option ke saath ek-ek karke match karo."
    )


def after_keyboard(index: int, retry: bool = True) -> InlineKeyboardMarkup:
    rows = []
    if retry:
        rows.append([_btn("🔁 Try this case again", f"mb_mystery|open|{index}")])
    rows.append([_btn("➡️ Next Case", "mb_mystery|new"), _btn("🕵️ Hub", "mb_mystery|hub")])
    return InlineKeyboardMarkup(rows)


# ============================================================
# MESSAGE HELPERS
# ============================================================

async def _edit_or_send(update, text: str, keyboard: InlineKeyboardMarkup) -> None:
    query = update.callback_query
    if query:
        try:
            await query.edit_message_text(text, reply_markup=keyboard)
            return
        except BadRequest as exc:
            if "not modified" in str(exc).lower():
                return
        except Exception:
            pass
        if query.message:
            await query.message.reply_text(text, reply_markup=keyboard)
        return
    if update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=keyboard)


def _name(update) -> str:
    user = update.effective_user
    return (getattr(user, "full_name", None) or getattr(user, "first_name", None) or "Detective")[:40]


# ============================================================
# FLOW
# ============================================================

def pick_case(user_id: int, difficulty: str | None = None, avoid: int | None = None) -> int:
    solved = set(get_progress(user_id)["solved"])
    pool = [i for i in range(len(MYSTERIES)) if difficulty is None or case_difficulty(i) == difficulty]
    fresh = [i for i in pool if i not in solved and i != avoid]
    return random.choice(fresh or [i for i in pool if i != avoid] or pool)


def _state(context) -> dict[int, dict[str, Any]]:
    states = context.user_data.setdefault("mb_mystery_state", {})
    if len(states) > 6:
        for key in list(states)[:-3]:
            states.pop(key, None)
    return states


def _fresh_state(index: int) -> dict[str, Any]:
    return {"order": list(range(len(MYSTERIES[index]["answers"]))), "wrong": [], "tries": 0, "hint": False}


async def show_hub(update, context) -> None:
    user = update.effective_user
    await _edit_or_send(update, hub_text(user.id if user else 0), hub_keyboard(update))


async def open_case(update, context, index: int) -> None:
    group = not _is_private(update)
    order = list(range(len(MYSTERIES[index]["answers"])))
    random.shuffle(order)
    if not group:
        state = _fresh_state(index)
        state["order"] = order
        _state(context)[index] = state
    await _edit_or_send(update, case_text(index), case_keyboard(index, order, set(), False, group))


async def mystery_command(update, context) -> None:
    if not MYSTERIES:
        if update.effective_message:
            await update.effective_message.reply_text("Abhi koi mystery available nahi hai.")
        return
    await show_hub(update, context)


async def _show_menu(update, page: int = 0) -> None:
    user = update.effective_user
    solved = set(get_progress(user.id)["solved"]) if user else set()
    pages = max(1, (len(MYSTERIES) + MYSTERIES_PER_PAGE - 1) // MYSTERIES_PER_PAGE)
    page = max(0, min(page, pages - 1))
    start = page * MYSTERIES_PER_PAGE
    rows = []
    for index in range(start, min(len(MYSTERIES), start + MYSTERIES_PER_PAGE)):
        done = "✅" if index in solved else DIFFICULTY[case_difficulty(index)][0]
        rows.append([_btn(f"{done} #{index + 1} {MYSTERIES[index]['title']}"[:60], f"mb_mystery|open|{index}")])
    nav = []
    if page > 0:
        nav.append(_btn("⬅️ Prev", f"mb_mystery|menu|{page - 1}"))
    nav.append(_btn(f"{page + 1}/{pages}", "mb_mystery|noop"))
    if page < pages - 1:
        nav.append(_btn("Next ➡️", f"mb_mystery|menu|{page + 1}"))
    rows.append(nav)
    rows.append([_btn("🕵️ Hub", "mb_mystery|hub")])
    text = (
        "📚 CASE FILES\n"
        f"{HEAD}\n\n"
        "✅ solved  •  🟢 easy  🟡 medium  🔴 hard\n"
        f"Solved: {len(solved)}/{len(MYSTERIES)}"
    )
    await _edit_or_send(update, text, InlineKeyboardMarkup(rows))


async def _show_top(update) -> None:
    board = leaderboard(5)
    medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]
    if not board:
        body = "Abhi tak kisi ne case solve nahi kiya. Pehle detective bano! 🕵️"
    else:
        body = "\n".join(
            f"{medals[i]} {u.get('name', 'Detective')} — ⭐ {u.get('points', 0)}  •  🔎 {len(u.get('solved', []))}  •  {rank_for(len(u.get('solved', [])))}"
            for i, u in enumerate(board)
        )
    await _edit_or_send(update, f"🏆 TOP DETECTIVES\n{HEAD}\n\n{body}", InlineKeyboardMarkup([[_btn("🕵️ Hub", "mb_mystery|hub")]]))


async def _answer(update, context, index: int, chosen: int) -> None:
    query = update.callback_query
    user = update.effective_user
    group = not _is_private(update)
    case = MYSTERIES[index]
    if chosen < 0 or chosen >= len(case["answers"]):
        await query.answer("Option expire ho gaya.", show_alert=True)
        return
    is_correct = bool(case["answers"][chosen][1])

    if group:
        tries_map = context.chat_data.setdefault("mb_mystery_tries", {})
        if len(tries_map) > 300:
            tries_map.clear()
        key = f"{query.message.message_id}:{user.id}"
        used = int(tries_map.get(key, 0))
        if used >= MAX_TRIES:
            await query.answer("Aapke tries khatam. Dusre members try karenge! 😄", show_alert=True)
            return
        if not is_correct:
            tries_map[key] = used + 1
            left = MAX_TRIES - used - 1
            await query.answer("❌ Ye nahi hai." + (f" {left} try baaki." if left else " Aapke tries khatam."), show_alert=True)
            return
        await query.answer("🎉 Sahi jawab!")
        result = record_result(user.id, _name(update), index, True, used + 1, False)
        await _edit_or_send(update, solved_text(index, result, used + 1, solver=_name(update)), after_keyboard(index, retry=False))
        return

    states = _state(context)
    state = states.get(index) or _fresh_state(index)
    states[index] = state
    if chosen in state["wrong"]:
        await query.answer("Ye option pehle hi hata diya gaya hai.")
        return
    state["tries"] += 1
    if is_correct:
        await query.answer("🎉 Case solved!")
        result = record_result(user.id, _name(update), index, True, state["tries"], state["hint"])
        states.pop(index, None)
        await _edit_or_send(update, solved_text(index, result, state["tries"]), after_keyboard(index, retry=False))
        return
    state["wrong"].append(chosen)
    remaining = [p for p in range(len(case["answers"])) if p not in state["wrong"]]
    if state["tries"] >= MAX_TRIES or len(remaining) <= 1:
        await query.answer("❌ Galat. Case close ho gaya.")
        record_result(user.id, _name(update), index, False, state["tries"], state["hint"])
        states.pop(index, None)
        await _edit_or_send(update, failed_text(index, chosen), after_keyboard(index))
        return
    await query.answer("❌ Galat! Ek aur try.")
    banner = f"❌ Ye option clues se match nahi hua. {MAX_TRIES - state['tries']} try baaki."
    await _edit_or_send(update, case_text(index, set(state["wrong"]), banner),
                        case_keyboard(index, state["order"], set(state["wrong"]), state["hint"], False))


async def _hint(update, context, index: int) -> None:
    query = update.callback_query
    if not _is_private(update):
        await query.answer("Hints sirf private chat mein milte hain.", show_alert=True)
        return
    case = MYSTERIES[index]
    states = _state(context)
    state = states.get(index) or _fresh_state(index)
    states[index] = state
    if state["hint"]:
        await query.answer("Is case ka hint use ho chuka hai.", show_alert=True)
        return
    right = correct_index(index)
    candidates = [p for p in range(len(case["answers"])) if p != right and p not in state["wrong"]]
    if len(candidates) < 2:
        await query.answer("Ab hint ki zarurat nahi — bas 2 option bache hain!", show_alert=True)
        return
    state["wrong"].append(random.choice(candidates))
    state["hint"] = True
    await query.answer("💡 Ek galat option hata diya.")
    await _edit_or_send(update, case_text(index, set(state["wrong"]), "💡 Hint used: ek galat option hata diya gaya. (−1 point)"),
                        case_keyboard(index, state["order"], set(state["wrong"]), True, False))


async def _giveup(update, context, index: int) -> None:
    query = update.callback_query
    if not _is_private(update):
        await query.answer()
        return
    user = update.effective_user
    state = _state(context).pop(index, None)
    await query.answer("Case reveal kar raha hu.")
    record_result(user.id, _name(update), index, False, state["tries"] if state else 0, bool(state and state["hint"]))
    await _edit_or_send(update, failed_text(index), after_keyboard(index))


async def handle_mystery_callback(update, context) -> None:
    query = update.callback_query
    if not query:
        return
    parts = (query.data or "").split("|")
    if len(parts) < 2 or parts[0] != "mb_mystery" or not MYSTERIES:
        await query.answer("Mystery expire ho gayi. /mystery se dobara kholo.", show_alert=True)
        return
    action = parts[1]
    user = update.effective_user

    if action == "noop":
        await query.answer()
        return
    if action == "hub":
        await query.answer()
        return await show_hub(update, context)
    if action in ("start", "new"):
        await query.answer()
        return await open_case(update, context, pick_case(user.id))
    if action == "diff" and len(parts) > 2 and parts[2] in DIFFICULTY:
        await query.answer()
        return await open_case(update, context, pick_case(user.id, parts[2]))
    if action == "top":
        await query.answer()
        return await _show_top(update)
    if action == "menu":
        await query.answer()
        try:
            page = int(parts[2])
        except (IndexError, ValueError):
            page = 0
        return await _show_menu(update, page)

    index = _safe_index(parts[2]) if len(parts) > 2 else None
    if index is None:
        await query.answer("Case available nahi hai.", show_alert=True)
        return
    if action == "open":
        await query.answer()
        return await open_case(update, context, index)
    if action == "ans" and len(parts) > 3:
        try:
            chosen = int(parts[3])
        except ValueError:
            await query.answer("Option expire ho gaya.", show_alert=True)
            return
        return await _answer(update, context, index, chosen)
    if action == "hint":
        return await _hint(update, context, index)
    if action == "giveup":
        return await _giveup(update, context, index)
    if action == "answer":  # legacy button from an old message: reopen that case cleanly
        await query.answer("Ye purani mystery thi — case naye format mein khol raha hu.")
        return await open_case(update, context, index)
    await query.answer("Mystery expire ho gayi. /mystery se dobara kholo.", show_alert=True)


def register_mystery_handlers(application):
    # bot.py registers the shared command + callback handlers to avoid duplicate routing.
    return application
