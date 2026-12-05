# ============================================================
# MOODBLOOM — GROUP ENGINE
# ============================================================
# Group Features:
#   👋 Welcome
#   👋 Goodbye
#   🌸 Group Mood
#   🏆 Chat Rank (group_extras)
#   🕵️ Mystery Club (mystery_engine)
#   🎲 Group Fun
#   💬 Group Question
#   👑 Admin Controls
#   🛡️ Basic Group Utilities
#
# Removed intentionally:
#   ❌ /all
#   ❌ Mention-all system
#   ❌ Quiz
#   ❌ Quiz leaderboard
# ============================================================

from __future__ import annotations

import random
from typing import Any, Dict, Optional

from text_utils import escape_html

import mystery_engine
import welcome_engine

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)

from telegram.constants import ChatMemberStatus, ChatType

from telegram.ext import (
    ContextTypes,
    CommandHandler,
    CallbackQueryHandler,
)


# ============================================================
# CONSTANTS
# ============================================================

GROUP_CALLBACK_PREFIX = "mbg|"
GROUP_SETTINGS_KEY = "moodbloom_group_settings"


# ============================================================
# DEFAULT SETTINGS
# ============================================================

DEFAULT_GROUP_SETTINGS = {
    "welcome": True,
    "goodbye": True,
    "group_mood": True,
    "group_fun": True,
    "group_question": True,
}








# ============================================================
# GROUP MOODS
# ============================================================

GROUP_MOODS = {
    "happy": {
        "emoji": "😊",
        "name": "Happy",
        "text": "Aaj group ki vibe kaafi positive lag rahi hai! ✨",
    },
    "chill": {
        "emoji": "😌",
        "name": "Chill",
        "text": "Aaj bas chill mode on rakho. 🌿",
    },
    "chaotic": {
        "emoji": "😂",
        "name": "Chaotic",
        "text": "Lagta hai aaj group mein thodi masti hone wali hai. 😂",
    },
    "sleepy": {
        "emoji": "😴",
        "name": "Sleepy",
        "text": "Group ko shayad ek coffee ki zaroorat hai. ☕",
    },
    "excited": {
        "emoji": "🤩",
        "name": "Excited",
        "text": "Energy high hai! Aaj kuch interesting ho sakta hai. 🔥",
    },
    "peaceful": {
        "emoji": "🌿",
        "name": "Peaceful",
        "text": "Aaj group ki vibe soft aur peaceful hai. 🌸",
    },
}


# ============================================================
# GROUP STORIES
# ============================================================



# ============================================================
# GROUP MYSTERIES
# ============================================================



# ============================================================
# GROUP FUN
# ============================================================

GROUP_FUN = {
    "truth": [
        "Aapka sabse funny school memory kya hai? 😂",
        "Group mein sabse zyada kiski messages dekhte ho? 👀",
        "Aapka ek secret talent kya hai? 😎",
        "Aapne sabse funny excuse kab banaya tha? 😂",
        "Aapka current favourite song kaunsa hai? 🎵",
    ],
    "dare": [
        "Apna current mood sirf emojis mein batao. 😂",
        "Group mein kisi ko ek genuine compliment do. 💖",
        "Apna last-used emoji 3 baar bhejo. 😭",
        "5 seconds ke liye apna status 'MoodBloom 🌸' rakho. 😎",
        "Ek funny one-liner group mein bhejo. 😂",
    ],
    "would_you_rather": [
        "🌙 Would you rather: past mein jao ya future mein?",
        "🍕 Would you rather: lifetime free pizza ya lifetime free coffee?",
        "✈️ Would you rather: world tour ya dream house?",
        "📱 Would you rather: phone ke bina 1 month ya internet ke bina 1 month?",
        "🌊 Would you rather: beach vacation ya mountain vacation?",
    ],
    "challenge": [
        "🎯 Challenge: 3 different emojis bhejo jo aapka personality describe karein.",
        "😂 Challenge: ek funny nickname khud ke liye choose karo.",
        "🌸 Challenge: group mein kisi ek member ko appreciate karo.",
        "🎵 Challenge: apna favourite song ka naam bhejo.",
        "🔥 Challenge: bina 'haan' ya 'nahi' bole ek question ka answer do.",
    ],
}


# ============================================================
# GROUP QUESTIONS
# ============================================================

GROUP_QUESTIONS = [
    "💬 Agar aapko ek superpower mile, to kya choose karoge?",
    "💬 Aapke liye perfect weekend kaisa hota hai?",
    "💬 Ek jagah jahan aap zaroor travel karna chahte ho?",
    "💬 Aap morning person ho ya night owl? 🌙",
    "💬 Childhood ka favourite cartoon kaunsa tha? 📺",
    "💬 Agar ek din ke liye famous ho jao, to kya karoge? 😎",
    "💬 Aapka comfort food kya hai? 🍕",
    "💬 Kaunsi ek skill sabko seekhni chahiye?",
    "💬 Agar ₹1 crore mil jaaye, sabse pehle kya karoge? 💰",
    "💬 Aapka current favourite movie/series kaunsa hai? 🎬",
    "💬 Life mein ek cheez jo aap kabhi try karna chahte ho?",
    "💬 Group ki vibe ko ek word mein describe karo. 🌸",
]


# ============================================================
# IN-MEMORY GROUP STATE
# ============================================================

GROUP_STATE: Dict[int, Dict[str, Any]] = {}


def get_group_state(chat_id: int) -> Dict[str, Any]:
    if chat_id not in GROUP_STATE:
        GROUP_STATE[chat_id] = {
            "mood": None,
            "fun": None,
            "question": None,
        }

    return GROUP_STATE[chat_id]


# ============================================================
# SAFE HTML
# ============================================================

def safe(value: Any) -> str:
    return escape_html(value)


# ============================================================
# GROUP CHECK
# ============================================================

def is_group(update: Update) -> bool:
    chat = update.effective_chat

    if not chat:
        return False

    return chat.type in (
        ChatType.GROUP,
        ChatType.SUPERGROUP,
    )


# ============================================================
# ADMIN CHECK
# ============================================================

async def is_admin(
    update: Update,
    user_id: Optional[int] = None,
) -> bool:

    chat = update.effective_chat

    if not chat:
        return False

    if user_id is None and update.effective_user:
        user_id = update.effective_user.id

    if user_id is None:
        return False

    try:
        member = await chat.get_member(user_id)

        return member.status in (
            ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.OWNER,
        )

    except Exception:
        return False


# ============================================================
# SETTINGS
# ============================================================

def get_settings(
    context: ContextTypes.DEFAULT_TYPE,
) -> Dict[str, bool]:

    settings = context.chat_data.get(
        GROUP_SETTINGS_KEY
    )

    if not isinstance(settings, dict):
        settings = DEFAULT_GROUP_SETTINGS.copy()

        context.chat_data[
            GROUP_SETTINGS_KEY
        ] = settings

    # Add newly introduced settings safely
    for key, value in DEFAULT_GROUP_SETTINGS.items():
        if key not in settings:
            settings[key] = value

    return settings


def setting_enabled(
    context: ContextTypes.DEFAULT_TYPE,
    name: str,
) -> bool:

    settings = get_settings(context)

    return bool(
        settings.get(
            name,
            DEFAULT_GROUP_SETTINGS.get(name, True),
        )
    )


# ============================================================
# GROUP MENU
# ============================================================

def group_menu_keyboard() -> InlineKeyboardMarkup:
    def btn(text: str, data: str) -> InlineKeyboardButton:
        return InlineKeyboardButton(text, callback_data=data)

    return InlineKeyboardMarkup(
        [
            [
                btn("🌸 Group Mood", f"{GROUP_CALLBACK_PREFIX}mood"),
                btn("🏆 Chat Rank", "gr|rank|week"),
            ],
            [
                btn("🕵️ Mystery", "mb_mystery|hub"),
                btn("🌱 Garden", "garden|home"),
            ],
            [
                btn("🎲 Fun", f"{GROUP_CALLBACK_PREFIX}fun"),
                btn("💬 Question", f"{GROUP_CALLBACK_PREFIX}question"),
            ],
            [
                btn("👋 Welcome Studio", "group_welcome"),
                btn("👑 Admin", f"{GROUP_CALLBACK_PREFIX}admin"),
            ],
            [
                btn("📖 Group Help", "gr|help"),
            ],
        ]
    )


# ============================================================
# ADMIN MENU
# ============================================================

def admin_menu_keyboard(
    settings: Dict[str, bool],
) -> InlineKeyboardMarkup:

    def state(name: str) -> str:
        return "ON" if settings.get(name, True) else "OFF"

    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    f"👋 Welcome: {state('welcome')}",
                    callback_data=(
                        f"{GROUP_CALLBACK_PREFIX}toggle|welcome"
                    ),
                ),
            ],
            [
                InlineKeyboardButton(
                    f"👋 Goodbye: {state('goodbye')}",
                    callback_data=(
                        f"{GROUP_CALLBACK_PREFIX}toggle|goodbye"
                    ),
                ),
            ],
            [
                InlineKeyboardButton(
                    f"🌸 Group Mood: {state('group_mood')}",
                    callback_data=(
                        f"{GROUP_CALLBACK_PREFIX}toggle|group_mood"
                    ),
                ),
            ],
            [
                InlineKeyboardButton(
                    f"🎲 Fun: {state('group_fun')}",
                    callback_data=(
                        f"{GROUP_CALLBACK_PREFIX}toggle|group_fun"
                    ),
                ),
            ],
            [
                InlineKeyboardButton(
                    f"💬 Question: {state('group_question')}",
                    callback_data=(
                        f"{GROUP_CALLBACK_PREFIX}toggle|group_question"
                    ),
                ),
            ],
            [
                InlineKeyboardButton(
                    "🌸 Back",
                    callback_data=f"{GROUP_CALLBACK_PREFIX}menu",
                ),
            ],
        ]
    )


# ============================================================
# GROUP COMMAND
# ============================================================

async def group_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:

    if not is_group(update):
        await update.effective_message.reply_text(
            "🌸 Ye feature group ke liye hai."
        )
        return

    text = (
        "🌸 MoodBloom Group\n\n"
        "Group mein kya karna hai?"
    )

    await update.effective_message.reply_text(
        text,
        
        reply_markup=group_menu_keyboard(),
    )


# ============================================================
# GROUP MOOD
# ============================================================

async def show_group_mood(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:

    if not is_group(update):
        return

    if not setting_enabled(
        context,
        "group_mood",
    ):
        await answer_callback(
            update,
            "🌸 Group Mood disabled hai.",
        )
        return

    mood = random.choice(
        list(GROUP_MOODS.values())
    )

    chat_id = update.effective_chat.id

    state = get_group_state(chat_id)
    state["mood"] = mood["name"]

    text = (
        f"{mood['emoji']} "
        f"Group Mood: "
        f"{safe(mood['name'])}\n\n"
        f"{safe(mood['text'])}"
    )

    await edit_or_send_group(
        update,
        text,
        group_menu_keyboard(),
    )





# ============================================================
# GROUP FUN MENU
# ============================================================

def fun_keyboard() -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "🎭 Truth",
                    callback_data=(
                        f"{GROUP_CALLBACK_PREFIX}fun|truth"
                    ),
                ),
                InlineKeyboardButton(
                    "🔥 Dare",
                    callback_data=(
                        f"{GROUP_CALLBACK_PREFIX}fun|dare"
                    ),
                ),
            ],
            [
                InlineKeyboardButton(
                    "🤔 Would You Rather",
                    callback_data=(
                        f"{GROUP_CALLBACK_PREFIX}fun|would_you_rather"
                    ),
                ),
            ],
            [
                InlineKeyboardButton(
                    "🎯 Challenge",
                    callback_data=(
                        f"{GROUP_CALLBACK_PREFIX}fun|challenge"
                    ),
                ),
            ],
            [
                InlineKeyboardButton(
                    "🌸 Back",
                    callback_data=f"{GROUP_CALLBACK_PREFIX}menu",
                ),
            ],
        ]
    )


# ============================================================
# SHOW FUN MENU
# ============================================================

async def show_group_fun(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:

    if not is_group(update):
        return

    if not setting_enabled(
        context,
        "group_fun",
    ):
        await answer_callback(
            update,
            "🎲 Group Fun disabled hai.",
        )
        return

    text = (
        "🎲 Group Fun\n\n"
        "Kuch masti karte hain! 😄\n\n"
        "Ek option choose karo."
    )

    await edit_or_send_group(
        update,
        text,
        fun_keyboard(),
    )


# ============================================================
# PLAY FUN
# ============================================================

async def play_group_fun(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    fun_type: str,
) -> None:

    if not is_group(update):
        return

    if not setting_enabled(
        context,
        "group_fun",
    ):
        await answer_callback(
            update,
            "🎲 Group Fun disabled hai.",
        )
        return

    items = GROUP_FUN.get(fun_type)

    if not items:
        await answer_callback(
            update,
            "🎲 Fun option nahi mila."
        )
        return

    result = random.choice(items)

    chat_id = update.effective_chat.id

    state = get_group_state(chat_id)
    state["fun"] = fun_type

    labels = {
        "truth": "🎭 Truth",
        "dare": "🔥 Dare",
        "would_you_rather": "🤔 Would You Rather",
        "challenge": "🎯 Challenge",
    }

    title = labels.get(
        fun_type,
        "🎲 Fun",
    )

    text = (
        f"{title}\n\n"
        f"{safe(result)}\n\n"
        "👇 Next one ke liye button dabao."
    )

    await edit_or_send_group(
        update,
        text,
        fun_keyboard(),
    )


# ============================================================
# GROUP QUESTION
# ============================================================

def question_keyboard() -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "💬 Another Question",
                    callback_data=(
                        f"{GROUP_CALLBACK_PREFIX}question"
                    ),
                ),
            ],
            [
                InlineKeyboardButton(
                    "🌸 Back",
                    callback_data=f"{GROUP_CALLBACK_PREFIX}menu",
                ),
            ],
        ]
    )


async def show_group_question(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:

    if not is_group(update):
        return

    if not setting_enabled(
        context,
        "group_question",
    ):
        await answer_callback(
            update,
            "💬 Group Question disabled hai.",
        )
        return

    question = random.choice(
        GROUP_QUESTIONS
    )

    chat_id = update.effective_chat.id

    state = get_group_state(chat_id)
    state["question"] = question

    text = (
        "💬 Group Question\n\n"
        f"{safe(question)}\n\n"
        "Sab apna answer de sakte ho. 🌸"
    )

    await edit_or_send_group(
        update,
        text,
        question_keyboard(),
    )























# ============================================================
# ADMIN MENU
# ============================================================

async def show_admin_menu(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:

    if not is_group(update):
        return

    if not await is_admin(update):

        await answer_callback(
            update,
            "👑 Sirf group admins ye settings change kar sakte hain.",
        )

        return

    settings = dict(get_settings(context))
    chat_id = update.effective_chat.id

    # Welcome / goodbye live in persistent group data (shared with the Welcome Studio).
    settings["welcome"] = welcome_engine.get_flag_now(chat_id, "welcome")
    settings["goodbye"] = welcome_engine.get_flag_now(chat_id, "goodbye")

    text = (
        "👑 Group Admin\n\n"
        "Yahan se MoodBloom group features control kar sakte ho."
    )

    await edit_or_send_group(
        update,
        text,
        admin_menu_keyboard(settings),
    )


# ============================================================
# TOGGLE SETTING
# ============================================================

async def toggle_setting(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    setting: str,
) -> None:

    if not is_group(update):
        return

    if not await is_admin(update):

        await answer_callback(
            update,
            "👑 Sirf admins settings change kar sakte hain.",
        )

        return

    if setting in ("welcome", "goodbye"):
        chat = update.effective_chat
        current = welcome_engine.get_flag_now(chat.id, setting)
        welcome_engine.set_flag(chat.id, setting, not current, chat.title or "This Group")
        await answer_callback(update, "✅ Setting updated.")
        await show_admin_menu(update, context)
        return

    settings = get_settings(context)

    if setting not in DEFAULT_GROUP_SETTINGS:

        await answer_callback(
            update,
            "Invalid setting.",
        )

        return

    settings[setting] = not settings.get(
        setting,
        DEFAULT_GROUP_SETTINGS[setting],
    )

    context.chat_data[
        GROUP_SETTINGS_KEY
    ] = settings

    await answer_callback(
        update,
        "✅ Setting updated.",
    )

    await show_admin_menu(
        update,
        context,
    )








# ============================================================
# CALLBACK ANSWER
# ============================================================

async def answer_callback(
    update: Update,
    text: str,
) -> None:

    query = update.callback_query

    if query:

        try:
            await query.answer(
                text,
                show_alert=False,
            )
        except Exception:
            pass


# ============================================================
# EDIT OR SEND
# ============================================================

async def edit_or_send_group(
    update: Update,
    text: str,
    keyboard: InlineKeyboardMarkup,
) -> None:

    query = update.callback_query

    if query:

        try:
            await query.answer()
        except Exception:
            pass

        try:
            await query.edit_message_text(
                text,
                
                reply_markup=keyboard,
            )
            return
        except Exception:
            pass

    if update.effective_message:

        await update.effective_message.reply_text(
            text,
            
            reply_markup=keyboard,
        )


# ============================================================
# CALLBACK ROUTER
# ============================================================

async def handle_group_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:

    query = update.callback_query

    if not query:
        return

    data = query.data or ""

    if not data.startswith(
        GROUP_CALLBACK_PREFIX
    ):
        return

    payload = data[
        len(GROUP_CALLBACK_PREFIX):
    ]


    # --------------------------------------------------------
    # MENU
    # --------------------------------------------------------

    if payload == "menu":

        if not is_group(update):

            await query.answer(
                "🌸 Ye group feature hai."
            )

            return

        await query.answer()

        await query.edit_message_text(
            "🌸 MoodBloom Group\n\n"
            "Group mein kya karna hai?",
            
            reply_markup=group_menu_keyboard(),
        )

        return


    # --------------------------------------------------------
    # MOOD
    # --------------------------------------------------------

    if payload == "mood":

        await show_group_mood(
            update,
            context,
        )

        return


    # --------------------------------------------------------
    # MYSTERY (handled by mystery_engine; old buttons still work)
    # --------------------------------------------------------

    if payload in ("mystery", "newmystery", "clue", "hint", "solve") or payload.startswith("answer|"):
        await query.answer()
        await mystery_engine.mystery_command(update, context)
        return

    # --------------------------------------------------------
    # FUN MENU
    # --------------------------------------------------------

    if payload == "fun":

        await show_group_fun(
            update,
            context,
        )

        return


    # --------------------------------------------------------
    # FUN TYPE
    # --------------------------------------------------------

    if payload.startswith("fun|"):

        fun_type = payload.split(
            "|",
            1,
        )[1]

        await play_group_fun(
            update,
            context,
            fun_type,
        )

        return


    # --------------------------------------------------------
    # QUESTION
    # --------------------------------------------------------

    if payload == "question":

        await show_group_question(
            update,
            context,
        )

        return


    # --------------------------------------------------------
    # ADMIN
    # --------------------------------------------------------

    if payload == "admin":

        await show_admin_menu(
            update,
            context,
        )

        return


    # --------------------------------------------------------
    # TOGGLE
    # --------------------------------------------------------

    if payload.startswith("toggle|"):

        setting = payload.split(
            "|",
            1,
        )[1]

        await toggle_setting(
            update,
            context,
            setting,
        )

        return


    try:
        await query.answer()
    except Exception:
        pass


# ============================================================
# COMMAND ALIASES
# ============================================================

async def group_mood_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:

    if not is_group(update):

        await update.effective_message.reply_text(
            "🌸 Ye feature group ke liye hai."
        )

        return

    if not setting_enabled(
        context,
        "group_mood",
    ):

        await update.effective_message.reply_text(
            "🌸 Group Mood disabled hai."
        )

        return

    mood = random.choice(
        list(GROUP_MOODS.values())
    )

    chat_id = update.effective_chat.id

    get_group_state(chat_id)[
        "mood"
    ] = mood["name"]

    await update.effective_message.reply_text(
        f"{mood['emoji']} "
        f"Group Mood: "
        f"{safe(mood['name'])}\n\n"
        f"{safe(mood['text'])}",
        
    )




async def group_mystery_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if not is_group(update):
        await update.effective_message.reply_text(
            "🕵️ Ye group feature hai. Private chat mein /mystery use karo."
        )
        return

    await mystery_engine.mystery_command(update, context)


async def group_fun_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:

    if not is_group(update):

        await update.effective_message.reply_text(
            "🎲 Ye group feature hai."
        )

        return

    await show_group_fun(
        update,
        context,
    )


async def group_question_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:

    if not is_group(update):

        await update.effective_message.reply_text(
            "💬 Ye group feature hai."
        )

        return

    await show_group_question(
        update,
        context,
    )


# ============================================================
# REGISTER HANDLERS
# ============================================================

def register_group_handlers(application) -> None:
    """
    Register all MoodBloom group handlers.
    """

    # Main group menu
    application.add_handler(
        CommandHandler(
            "group",
            group_command,
        )
    )

    # Group features
    application.add_handler(
        CommandHandler(
            "groupmood",
            group_mood_command,
        )
    )

    application.add_handler(
        CommandHandler(
            "groupmystery",
            group_mystery_command,
        )
    )

    application.add_handler(
        CommandHandler(
            "groupfun",
            group_fun_command,
        )
    )

    application.add_handler(
        CommandHandler(
            "groupquestion",
            group_question_command,
        )
    )

    # Callback router
    application.add_handler(
        CallbackQueryHandler(
            handle_group_callback,
            pattern=r"^mbg\|",
        )
    )


# ============================================================
# PUBLIC API
# ============================================================

__all__ = [
    "GROUP_MOODS",
    "GROUP_FUN",
    "GROUP_QUESTIONS",
    "get_group_state",
    "get_settings",
    "setting_enabled",
    "is_admin",
    "is_group",
    "group_command",
    "group_mood_command",
    "group_mystery_command",
    "group_fun_command",
    "group_question_command",
    "handle_group_callback",
    "register_group_handlers",
]