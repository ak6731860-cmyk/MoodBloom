"""Group & solo games.

/wordle      Wordle: 6 tries, guess by sending a 5-letter word (group plays together)
/guessnum    guess a number 1-100 in 7 tries
/wordchain   word chain: each word must start with the last letter of the previous one
/endgame     stop the running game in this chat
Rewards are paid in MoodBloom coins.
"""
from __future__ import annotations

import random
import time as _time
from datetime import datetime

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

import common
from common import JsonStore, header
from text_entities import EntityText
from wordlist import WORDS

store = JsonStore("games.json")
store.data.setdefault("stats", {})
GAMES: dict[int, dict] = {}   # chat_id -> running game (in memory; games are short-lived)
IDLE_LIMIT = 15 * 60


def stat(uid, key: str) -> int:
    return int(store.data["stats"].get(str(uid), {}).get(key, 0))


def _bump(uid, key: str, n: int = 1) -> None:
    entry = store.data["stats"].setdefault(str(uid), {})
    entry[key] = int(entry.get(key, 0)) + n
    store.touch()


def _coins(uid, n: int, reason: str) -> None:
    try:
        import economy
        economy.add_coins(uid, n, reason)
    except Exception:
        pass


def _live(chat_id: int) -> dict | None:
    game = GAMES.get(chat_id)
    if game and _time.time() - game["t"] > IDLE_LIMIT:
        GAMES.pop(chat_id, None)
        return None
    return game


# ------------------------------------------------------------------ wordle

def _score(guess: str, answer: str) -> str:
    out = ["⬛"] * 5
    left = {}
    for i, (g, a) in enumerate(zip(guess, answer)):
        if g == a:
            out[i] = "🟩"
        else:
            left[a] = left.get(a, 0) + 1
    for i, g in enumerate(guess):
        if out[i] == "⬛" and left.get(g, 0) > 0:
            out[i] = "🟨"
            left[g] -= 1
    return "".join(out)


def _board(game: dict) -> str:
    rows = [f"{_score(g, game['answer'])}  {g.upper()}" for g in game["guesses"]]
    rows += ["⬜⬜⬜⬜⬜"] * (6 - len(rows))
    return "\n".join(rows)


async def wordle_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, chat = update.effective_message, update.effective_chat
    if _live(chat.id):
        return await msg.reply_text("🎮 Is chat me ek game pehle se chal raha hai. /endgame se rok sakte ho.")
    answer = random.choice(WORDS)
    GAMES[chat.id] = {"type": "wordle", "answer": answer, "guesses": [], "t": _time.time(), "players": set()}
    await msg.reply_text(
        header("🔤", "WORDLE") + "\n5 letters ka English shabd guess karo — 6 tries!\n"
        "🟩 sahi jagah  🟨 shabd me hai par galat jagah  ⬛ shabd me nahi\n\n"
        "Bas 5 letter ka word type karke bhejo.\n\n" + _board(GAMES[chat.id]))


async def _wordle_guess(update: Update, context: ContextTypes.DEFAULT_TYPE, game: dict, guess: str) -> None:
    user, msg = update.effective_user, update.effective_message
    if guess in game["guesses"]:
        return await msg.reply_text("♻️ Ye word pehle try ho chuka hai.")
    game["guesses"].append(guess)
    game["players"].add(user.id)
    game["t"] = _time.time()
    common.remember(user)
    if guess == game["answer"]:
        tries = len(game["guesses"])
        reward = 20 + (7 - tries) * 15
        _coins(user.id, reward, "wordle")
        for uid in game["players"] - {user.id}:
            _coins(uid, 10, "wordle")
        _bump(user.id, "wordle_wins")
        GAMES.pop(msg.chat_id, None)
        et = EntityText().add("🎉 ").mention(user).add(f" ne {tries} tries me sahi guess kiya: {guess.upper()}!\n\n{_board(game)}\n\n🪙 +{reward} coins (baaki players ko +10)")
        await msg.reply_text(et.text, entities=et.entities)
        try:
            import badges
            await badges.announce_new(context, msg.chat_id, user)
        except Exception:
            pass
        return
    if len(game["guesses"]) >= 6:
        GAMES.pop(msg.chat_id, None)
        return await msg.reply_text(f"😅 Game over! Sahi word tha: {game['answer'].upper()}\n\n{_board(game)}")
    await msg.reply_text(f"{_board(game)}\n\nTries left: {6 - len(game['guesses'])}")


# ------------------------------------------------------------------ guess the number

async def guessnum_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, chat = update.effective_message, update.effective_chat
    if _live(chat.id):
        return await msg.reply_text("🎮 Is chat me ek game pehle se chal raha hai. /endgame se rok sakte ho.")
    GAMES[chat.id] = {"type": "num", "answer": random.randint(1, 100), "left": 7, "t": _time.time(), "players": set()}
    await msg.reply_text(header("🔢", "GUESS THE NUMBER") + "\nMaine 1 se 100 ke beech ek number socha hai.\n7 tries — bas number likhke bhejo!")


async def _num_guess(update: Update, game: dict, number: int) -> None:
    user, msg = update.effective_user, update.effective_message
    game["left"] -= 1
    game["t"] = _time.time()
    game["players"].add(user.id)
    common.remember(user)
    if number == game["answer"]:
        reward = 15 + game["left"] * 10
        _coins(user.id, reward, "guessnum")
        _bump(user.id, "num_wins")
        GAMES.pop(msg.chat_id, None)
        et = EntityText().add("🎉 ").mention(user).add(f" ne sahi number pakda: {number}!\n🪙 +{reward} coins")
        return await msg.reply_text(et.text, entities=et.entities)
    if game["left"] <= 0:
        GAMES.pop(msg.chat_id, None)
        return await msg.reply_text(f"😅 Tries khatam! Number tha {game['answer']}.")
    hint = "⬆️ Bada number socho" if number < game["answer"] else "⬇️ Chhota number socho"
    await msg.reply_text(f"{hint}  (tries left: {game['left']})")


# ------------------------------------------------------------------ word chain

async def wordchain_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, chat = update.effective_message, update.effective_chat
    if _live(chat.id):
        return await msg.reply_text("🎮 Is chat me ek game pehle se chal raha hai. /endgame se rok sakte ho.")
    first = random.choice(WORDS)
    GAMES[chat.id] = {"type": "chain", "last": first, "used": {first}, "scores": {}, "turn_user": None, "t": _time.time(), "players": set()}
    await msg.reply_text(
        header("🔗", "WORD CHAIN") + f"\nRule: pichhle shabd ke aakhri letter se naya English shabd shuru karo (3+ letters, repeat nahi).\n"
        f"Ek hi banda lagatar do baar nahi bol sakta.\n\nShuruat: {first.upper()}  → agla shabd '{first[-1].upper()}' se!\n\n/endgame se khatam karo.")


async def _chain_word(update: Update, game: dict, word: str) -> None:
    user, msg = update.effective_user, update.effective_message
    if word[0] != game["last"][-1] or word in game["used"] or len(word) < 3 or user.id == game["turn_user"]:
        return  # ignore normal chatting silently; only react to valid moves
    game["used"].add(word)
    game["last"], game["turn_user"], game["t"] = word, user.id, _time.time()
    game["scores"][user.id] = game["scores"].get(user.id, 0) + 1
    game["players"].add(user.id)
    common.remember(user)
    try:
        await msg.set_reaction("👍")
    except Exception:
        await msg.reply_text(f"✅ Agla letter: {word[-1].upper()}")


def _end_summary(game: dict) -> str:
    if game["type"] == "chain":
        ranking = sorted(game["scores"].items(), key=lambda kv: kv[1], reverse=True)
        lines = [header("🏁", "WORD CHAIN KHATAM"), f"Kul shabd: {len(game['used']) - 1}\n"]
        for i, (uid, n) in enumerate(ranking[:5]):
            lines.append(f"{['🥇', '🥈', '🥉', '▫️', '▫️'][i]} {common.name_of(uid)} — {n} shabd")
        return "\n".join(lines)
    return "🛑 Game band kar diya gaya."


async def endgame_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, chat = update.effective_message, update.effective_chat
    game = _live(chat.id)
    if not game:
        return await msg.reply_text("Abhi koi game nahi chal raha.")
    GAMES.pop(chat.id, None)
    if game["type"] == "chain":
        for uid, n in game["scores"].items():
            _coins(uid, min(n * 3, 60), "wordchain")
        await msg.reply_text(_end_summary(game) + "\n\n🪙 Har shabd ke 3 coins (max 60) mil gaye!")
    elif game["type"] == "wordle":
        await msg.reply_text(f"🛑 Game band. Sahi word tha: {game['answer'].upper()}")
    else:
        await msg.reply_text(f"🛑 Game band. Number tha {game['answer']}.")


# ------------------------------------------------------------------ plain-text router

async def game_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, chat, user = update.effective_message, update.effective_chat, update.effective_user
    if not msg or not msg.text or not chat or not user or user.is_bot:
        return
    game = _live(chat.id)
    if not game:
        return
    text = msg.text.strip().lower()
    if game["type"] == "wordle" and len(text) == 5 and text.isalpha() and text.isascii():
        await _wordle_guess(update, context, game, text)
    elif game["type"] == "num" and text.isdigit() and 1 <= int(text) <= 100:
        await _num_guess(update, game, int(text))
    elif game["type"] == "chain" and text.isalpha() and text.isascii() and " " not in text:
        await _chain_word(update, game, text)


def register_handlers(application: Application) -> None:
    application.add_handler(CommandHandler("wordle", wordle_command))
    application.add_handler(CommandHandler(["guessnum", "guessnumber"], guessnum_command))
    application.add_handler(CommandHandler("wordchain", wordchain_command))
    application.add_handler(CommandHandler(["endgame", "stopgame"], endgame_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, game_text, block=False), group=43)
