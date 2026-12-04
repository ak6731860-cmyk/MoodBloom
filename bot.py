import asyncio
import logging
import os
import random
from html import escape

from dotenv import load_dotenv
from telegram import (
    BotCommand,
    BotCommandScopeChat,
    BotCommandScopeDefault,
    CopyTextButton,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)
from telegram.constants import ParseMode
from telegram.error import BadRequest
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    TypeHandler,
    filters,
)

import users
from broadcast import run_broadcast

from names import CATEGORIES, NAME_DESIGNS, NICKNAMES, get_category
from vaults import VAULTS, generate_usernames
from styles import (
    COLLECTION_ORDER,
    DESIGNS_PER_PAGE,
    SYMBOL_SECTIONS,
    collection_label,
    generate_collection,
    generate_designs,
    get_design_page,
    get_royal_designs,
    get_symbol_pack,
    get_symbol_section,
    page_count,
)

logging.basicConfig(
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

HTML = ParseMode.HTML
MAX_NAME_LENGTH = 32


def admin_ids() -> set[int]:
    """Telegram user ids allowed to broadcast (ADMIN_IDS=1,2 in .env)."""
    ids = set()
    for part in os.getenv("ADMIN_IDS", "").replace(";", ",").split(","):
        part = part.strip()
        if part.lstrip("-").isdigit():
            ids.add(int(part))
    return ids


def is_admin(update: Update) -> bool:
    user = update.effective_user
    return bool(user) and user.id in admin_ids()
DESIGN_TOTAL = (len(generate_designs("Bloomora")) // 100) * 100
DIVIDER = "✦ ─────── ❖ ─────── ✦"

MENU_TEXT = (
    "✦ <b>𝓑𝓵𝓸𝓸𝓶𝓸𝓻𝓪</b> ✦  <b>Name Studio</b>\n"
    f"{DIVIDER}\n"
    "<i>The most exclusive place to dress your name.</i>\n\n"
    f"🎨 <b>Stylish Studio</b> · {len(COLLECTION_ORDER)} collections, "
    f"{DESIGN_TOTAL}+ designs\n"
    f"💎 <b>Name Boutique</b> · {len(NICKNAMES)} premium names in "
    f"{len(CATEGORIES)} sections\n"
    "👑 <b>Royal Frames</b> · 12 crowned looks\n"
    f"🌸 <b>Symbol Vault</b> · {len(get_symbol_pack().split())}+ symbols & emoji, "
    "one tap each\n"
    "😊 Kaomoji · 🧸 Cute Combos · 💬 Bio Lines · ➖ Dividers · 🆔 Usernames\n\n"
    "Pick a door below 👇"
)


# ----------------------------------------------------------------------------
# Keyboards
# ----------------------------------------------------------------------------


def home_button() -> list[InlineKeyboardButton]:
    return [InlineKeyboardButton("🏠 Main menu", callback_data="menu:home")]


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("🎨 𝐒𝐭𝐲𝐥𝐢𝐬𝐡 𝐒𝐭𝐮𝐝𝐢𝐨", callback_data="menu:studio")],
            [InlineKeyboardButton("💎 𝐍𝐚𝐦𝐞 𝐁𝐨𝐮𝐭𝐢𝐪𝐮𝐞", callback_data="menu:boutique")],
            [
                InlineKeyboardButton("👑 Royal Frames", callback_data="menu:royal"),
                InlineKeyboardButton("🌸 Symbol Vault", callback_data="menu:symbols"),
            ],
            [
                InlineKeyboardButton("😊 Kaomoji", callback_data="vt:kao:0"),
                InlineKeyboardButton("🧸 Cute Combos", callback_data="vt:cute:0"),
            ],
            [
                InlineKeyboardButton("💬 Bio Lines", callback_data="vt:bio:0"),
                InlineKeyboardButton("➖ Dividers", callback_data="vt:div:0"),
            ],
            [
                InlineKeyboardButton("🆔 Usernames", callback_data="menu:username"),
                InlineKeyboardButton("🎲 Surprise Me", callback_data="menu:random"),
            ],
            [
                InlineKeyboardButton("📖 Help", callback_data="menu:help"),
                InlineKeyboardButton("✨ About", callback_data="menu:about"),
            ],
        ]
    )


def copy_button(label: str, text: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(label, copy_text=CopyTextButton(text=text))


def pair_rows(buttons: list[InlineKeyboardButton]) -> list[list[InlineKeyboardButton]]:
    return [buttons[index : index + 2] for index in range(0, len(buttons), 2)]


# Telegram adds a copy icon inside every copy button, so long labels get cut
# off on phones. When an item is long we also print it in full in the message.
LONG_LABEL = 20


def full_text_list(items: list[str], first_number: int = 1) -> str:
    if not any(len(item) > LONG_LABEL for item in items):
        return ""
    lines = [
        f"<b>{number}.</b> {escape(item)}"
        for number, item in enumerate(items, first_number)
    ]
    return "\n\n" + "\n".join(lines)


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------


async def edit(query, text: str, markup: InlineKeyboardMarkup) -> None:
    try:
        await query.edit_message_text(
            text, reply_markup=markup, parse_mode=HTML
        )
    except BadRequest as error:
        if "not modified" not in str(error).lower():
            raise


def current_name(context: ContextTypes.DEFAULT_TYPE) -> str | None:
    return context.user_data.get("name")


# ----------------------------------------------------------------------------
# Screens
# ----------------------------------------------------------------------------


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop("awaiting_name", None)
    if update.message:
        await update.message.reply_text(
            MENU_TEXT, reply_markup=main_menu(), parse_mode=HTML
        )


async def show_name_prompt(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    *,
    royal: bool = False,
    username: bool = False,
) -> None:
    if username:
        context.user_data["awaiting_name"] = "username"
        text = (
            "🆔 <b>Username Ideas</b>\n"
            f"{DIVIDER}\n"
            "Send me a name (English letters) and I'll build 30 clean handle "
            "ideas for it."
        )
    elif royal:
        context.user_data["awaiting_name"] = "royal"
        text = (
            "👑 <b>Royal Frames</b>\n"
            f"{DIVIDER}\n"
            "Send me a name and I'll crown it in 12 different royal designs."
        )
    else:
        context.user_data["awaiting_name"] = "studio"
        text = (
            "🎨 <b>Stylish Studio</b>\n"
            f"{DIVIDER}\n"
            "Send me any name (up to 32 characters) and I'll open "
            f"{len(COLLECTION_ORDER)} collections of designs for it."
        )
    query = update.callback_query
    if query:
        await query.answer()
        await query.message.reply_text(text, parse_mode=HTML)


async def show_collections(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Section picker for the current name."""
    name = current_name(context)
    query = update.callback_query
    if not name:
        if query:
            await query.answer("Send a name first.", show_alert=True)
        return

    buttons = [
        InlineKeyboardButton(collection_label(key), callback_data=f"sec:{key}:0")
        for key in COLLECTION_ORDER
    ]
    rows = pair_rows(buttons)
    rows.append(
        [
            InlineKeyboardButton("👑 Royal Frames", callback_data="royal:current"),
            InlineKeyboardButton("💎 Name Boutique", callback_data="menu:boutique"),
        ]
    )
    rows.append(home_button())
    text = (
        "🎨 <b>Collections</b>\n"
        f"{DIVIDER}\n"
        f"Your name: <code>{escape(name)}</code>\n\n"
        "Every collection uses a different font for every design. "
        "Choose one 👇"
    )
    markup = InlineKeyboardMarkup(rows)
    if query:
        await query.answer()
        await edit(query, text, markup)
    elif update.message:
        await update.message.reply_text(text, reply_markup=markup, parse_mode=HTML)


async def show_section_page(
    update: Update, context: ContextTypes.DEFAULT_TYPE, key: str, page: int
) -> None:
    query = update.callback_query
    name = current_name(context)
    if not query:
        return
    if not name or key not in COLLECTION_ORDER:
        await query.answer("Send a name first.", show_alert=True)
        return

    designs = generate_collection(name, key)
    pages = page_count(len(designs))
    page = min(max(page, 0), pages - 1)
    rows = [
        [copy_button(design, design)]
        for design in get_design_page(designs, page)
    ]

    navigation = []
    if page > 0:
        navigation.append(
            InlineKeyboardButton("«", callback_data=f"sec:{key}:0")
        )
        navigation.append(
            InlineKeyboardButton("‹ Prev", callback_data=f"sec:{key}:{page - 1}")
        )
    navigation.append(
        InlineKeyboardButton(f"· {page + 1}/{pages} ·", callback_data="noop")
    )
    if page + 1 < pages:
        navigation.append(
            InlineKeyboardButton("Next ›", callback_data=f"sec:{key}:{page + 1}")
        )
        navigation.append(
            InlineKeyboardButton("»", callback_data=f"sec:{key}:{pages - 1}")
        )
    rows.append(navigation)

    # Quick hop to the neighbouring collections.
    position = COLLECTION_ORDER.index(key)
    hops = []
    if position > 0:
        previous_key = COLLECTION_ORDER[position - 1]
        hops.append(
            InlineKeyboardButton(
                f"« {collection_label(previous_key)}",
                callback_data=f"sec:{previous_key}:0",
            )
        )
    if position + 1 < len(COLLECTION_ORDER):
        next_key = COLLECTION_ORDER[position + 1]
        hops.append(
            InlineKeyboardButton(
                f"{collection_label(next_key)} »",
                callback_data=f"sec:{next_key}:0",
            )
        )
    if hops:
        rows.append(hops)
    rows.append(
        [
            InlineKeyboardButton("🎨 Collections", callback_data="col:home"),
            InlineKeyboardButton("🏠 Menu", callback_data="menu:home"),
        ]
    )

    text = (
        f"<b>{collection_label(key)}</b> · <code>{escape(name)}</code>\n"
        f"{DIVIDER}\n"
        f"<i>{len(designs)} designs · tap a button to copy it</i>"
        + full_text_list(
            get_design_page(designs, page), page * DESIGNS_PER_PAGE + 1
        )
    )
    await query.answer()
    await edit(query, text, InlineKeyboardMarkup(rows))


async def send_royal(
    message, name: str
) -> None:
    designs = get_royal_designs(name)
    rows = [[copy_button(design, design)] for design in designs]
    rows.append(
        [
            InlineKeyboardButton("🎨 More collections", callback_data="col:home"),
            InlineKeyboardButton("🏠 Menu", callback_data="menu:home"),
        ]
    )
    await message.reply_text(
        "👑 <b>Royal Frames</b> · "
        f"<code>{escape(name)}</code>\n{DIVIDER}\n"
        "<i>12 crowned designs · tap a button to copy it</i>"
        + full_text_list(designs),
        reply_markup=InlineKeyboardMarkup(rows),
        parse_mode=HTML,
    )


async def handle_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return
    mode = context.user_data.pop("awaiting_name", None) or "studio"

    name = update.message.text.strip()
    if not name or len(name) > MAX_NAME_LENGTH:
        context.user_data["awaiting_name"] = mode
        await update.message.reply_text(
            "Please send a name between 1 and 32 characters."
        )
        return

    context.user_data["name"] = name
    if mode == "username":
        handles = generate_usernames(name)
        if not handles:
            context.user_data["awaiting_name"] = mode
            await update.message.reply_text(
                "Please use English letters or numbers so I can make handles."
            )
            return
        rows = [[copy_button(handle, handle)] for handle in handles[:8]]
        rows.append(
            [InlineKeyboardButton(f"➕ All {len(handles)} ideas", callback_data="un:0")]
        )
        rows.append(home_button())
        await update.message.reply_text(
            f"🆔 <b>Username ideas</b> · <code>{escape(name)}</code>\n{DIVIDER}\n"
            "<i>Tap one to copy only that one.</i>",
            reply_markup=InlineKeyboardMarkup(rows),
            parse_mode=HTML,
        )
        return
    if mode == "royal":
        await send_royal(update.message, name)
        return
    await show_collections(update, context)


# --- Name Boutique ----------------------------------------------------------


async def show_boutique_home(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    query = update.callback_query
    if not query:
        return
    buttons = [
        InlineKeyboardButton(title, callback_data=f"bq:{index}")
        for index, (_key, title, _tagline, _theme, _names) in enumerate(CATEGORIES)
    ]
    rows = pair_rows(buttons)
    rows.append(
        [
            InlineKeyboardButton("🎲 Surprise Me", callback_data="menu:random"),
            InlineKeyboardButton("🎨 Style my name", callback_data="menu:studio"),
        ]
    )
    rows.append(home_button())
    await query.answer()
    await edit(
        query,
        "💎 <b>Premium Name Boutique</b>\n"
        f"{DIVIDER}\n"
        f"<i>{len(NICKNAMES)} hand-picked names in {len(CATEGORIES)} sections. "
        "Every single name wears its own font and frame.</i>\n\n"
        "Choose a section 👇",
        InlineKeyboardMarkup(rows),
    )


async def show_boutique_category(
    update: Update, context: ContextTypes.DEFAULT_TYPE, index: int
) -> None:
    query = update.callback_query
    if not query:
        return
    if not 0 <= index < len(CATEGORIES):
        await query.answer("That section is not available.", show_alert=True)
        return

    _key, title, tagline, entries = get_category(index)
    rows = [[copy_button(design, design)] for _name, design in entries]

    navigation = [
        InlineKeyboardButton(
            "‹ Prev", callback_data=f"bq:{(index - 1) % len(CATEGORIES)}"
        ),
        InlineKeyboardButton(
            f"· {index + 1}/{len(CATEGORIES)} ·", callback_data="noop"
        ),
        InlineKeyboardButton(
            "Next ›", callback_data=f"bq:{(index + 1) % len(CATEGORIES)}"
        ),
    ]
    rows.append(navigation)
    rows.append(
        [
            InlineKeyboardButton("💎 All sections", callback_data="menu:boutique"),
            InlineKeyboardButton("🎲 Surprise", callback_data="menu:random"),
        ]
    )
    rows.append(home_button())
    await query.answer()
    await edit(
        query,
        f"<b>{escape(title)}</b>\n"
        f"{DIVIDER}\n"
        f"<i>{escape(tagline)}</i>\n\n"
        "Tap a name to copy it — each one has its own look ✨"
        + full_text_list([design for _name, design in entries]),
        InlineKeyboardMarkup(rows),
    )


async def show_random_name(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    query = update.callback_query
    if not query:
        return
    _key, name, design = random.choice(NAME_DESIGNS)
    context.user_data["suggested_nickname"] = name
    await query.answer()
    await edit(
        query,
        "🎲 <b>Your signature name</b>\n"
        f"{DIVIDER}\n"
        f"<code>{escape(design)}</code>\n\n"
        f"<i>Plain:</i> <code>{escape(name)}</code>",
        InlineKeyboardMarkup(
            [
                [copy_button(design, design)],
                [copy_button(f"📋 {name}", name)],
                [
                    InlineKeyboardButton("🎲 Another", callback_data="menu:random"),
                    InlineKeyboardButton(
                        "🎨 Style this name", callback_data="rnd:style"
                    ),
                ],
                [
                    InlineKeyboardButton(
                        "💎 Name Boutique", callback_data="menu:boutique"
                    ),
                ],
                home_button(),
            ]
        ),
    )


# --- Symbol Vault -----------------------------------------------------------


SYMBOLS_PER_PAGE = 32
SYMBOLS_PER_ROW = 4
LIST_ITEMS_PER_PAGE = 8


async def show_symbol_home(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    query = update.callback_query
    if not query:
        return
    buttons = [
        InlineKeyboardButton(title, callback_data=f"sym:{index}:0")
        for index, (title, _symbols) in enumerate(SYMBOL_SECTIONS)
    ]
    rows = pair_rows(buttons)
    rows.append(home_button())
    total = len(get_symbol_pack().split())
    await query.answer()
    await edit(
        query,
        "🌸 <b>Symbol Vault</b>\n"
        f"{DIVIDER}\n"
        f"<i>{total}+ symbols, emoji and ornaments in "
        f"{len(SYMBOL_SECTIONS)} sections. Every symbol is its own button: "
        "tap one and only that one is copied.</i>\n\n"
        "Choose a section 👇",
        InlineKeyboardMarkup(rows),
    )


async def show_symbol_section(
    update: Update, context: ContextTypes.DEFAULT_TYPE, index: int, page: int = 0
) -> None:
    query = update.callback_query
    if not query:
        return
    if not 0 <= index < len(SYMBOL_SECTIONS):
        await query.answer("That section is not available.", show_alert=True)
        return
    title, symbols = get_symbol_section(index)
    pages = page_count(len(symbols), SYMBOLS_PER_PAGE)
    page = min(max(page, 0), pages - 1)
    chunk = symbols[page * SYMBOLS_PER_PAGE : (page + 1) * SYMBOLS_PER_PAGE]

    buttons = [copy_button(symbol, symbol) for symbol in chunk]
    rows = [
        buttons[start : start + SYMBOLS_PER_ROW]
        for start in range(0, len(buttons), SYMBOLS_PER_ROW)
    ]
    if pages > 1:
        navigation = []
        if page > 0:
            navigation.append(
                InlineKeyboardButton("‹ Prev", callback_data=f"sym:{index}:{page - 1}")
            )
        navigation.append(
            InlineKeyboardButton(f"· {page + 1}/{pages} ·", callback_data="noop")
        )
        if page + 1 < pages:
            navigation.append(
                InlineKeyboardButton("Next ›", callback_data=f"sym:{index}:{page + 1}")
            )
        rows.append(navigation)
    total_sections = len(SYMBOL_SECTIONS)
    rows.append(
        [
            InlineKeyboardButton(
                "« Prev", callback_data=f"sym:{(index - 1) % total_sections}:0"
            ),
            InlineKeyboardButton("🌸 Sections", callback_data="menu:symbols"),
            InlineKeyboardButton(
                "Next »", callback_data=f"sym:{(index + 1) % total_sections}:0"
            ),
        ]
    )
    rows.append(home_button())
    await query.answer()
    await edit(
        query,
        f"<b>{escape(title)}</b> · {len(symbols)} symbols\n"
        f"{DIVIDER}\n"
        "<i>Tap a symbol — only that symbol is copied.</i>",
        InlineKeyboardMarkup(rows),
    )


# --- List vaults: kaomoji, bio lines, dividers, usernames -------------------


async def _show_item_list(
    query,
    *,
    title: str,
    tagline: str,
    items: list[str],
    page: int,
    page_callback: str,
    extra_rows: list[list[InlineKeyboardButton]] | None = None,
) -> None:
    pages = page_count(len(items), LIST_ITEMS_PER_PAGE)
    page = min(max(page, 0), pages - 1)
    chunk = items[page * LIST_ITEMS_PER_PAGE : (page + 1) * LIST_ITEMS_PER_PAGE]
    rows = [[copy_button(item, item)] for item in chunk]
    if pages > 1:
        navigation = []
        if page > 0:
            navigation.append(
                InlineKeyboardButton("«", callback_data=f"{page_callback}:0")
            )
            navigation.append(
                InlineKeyboardButton("‹ Prev", callback_data=f"{page_callback}:{page - 1}")
            )
        navigation.append(
            InlineKeyboardButton(f"· {page + 1}/{pages} ·", callback_data="noop")
        )
        if page + 1 < pages:
            navigation.append(
                InlineKeyboardButton("Next ›", callback_data=f"{page_callback}:{page + 1}")
            )
            navigation.append(
                InlineKeyboardButton("»", callback_data=f"{page_callback}:{pages - 1}")
            )
        rows.append(navigation)
    rows.extend(extra_rows or [])
    rows.append(home_button())
    await query.answer()
    await edit(
        query,
        f"<b>{escape(title)}</b>\n{DIVIDER}\n"
        f"<i>{escape(tagline)} · {len(items)} to choose from. "
        "Tap one to copy only that one.</i>"
        + full_text_list(chunk, page * LIST_ITEMS_PER_PAGE + 1),
        InlineKeyboardMarkup(rows),
    )


async def show_vault(
    update: Update, context: ContextTypes.DEFAULT_TYPE, key: str, page: int
) -> None:
    query = update.callback_query
    if not query:
        return
    if key not in VAULTS:
        await query.answer("That section is not available.", show_alert=True)
        return
    title, tagline, items = VAULTS[key]
    await _show_item_list(
        query,
        title=title,
        tagline=tagline,
        items=items,
        page=page,
        page_callback=f"vt:{key}",
        extra_rows=[
            [
                InlineKeyboardButton("🌸 Symbols", callback_data="menu:symbols"),
                InlineKeyboardButton("🎨 Studio", callback_data="menu:studio"),
            ]
        ],
    )


async def show_usernames(
    update: Update, context: ContextTypes.DEFAULT_TYPE, page: int
) -> None:
    query = update.callback_query
    if not query:
        return
    name = current_name(context)
    handles = generate_usernames(name) if name else []
    if not handles:
        await query.answer(
            "Send a name with English letters or numbers first.", show_alert=True
        )
        return
    await _show_item_list(
        query,
        title=f"🆔 Username ideas · {name}",
        tagline="Clean handles for Instagram, Telegram and more",
        items=handles,
        page=page,
        page_callback="un",
        extra_rows=[
            [InlineKeyboardButton("✏️ Another name", callback_data="menu:username")]
        ],
    )


# --- Help / About -----------------------------------------------------------


HELP_TEXT = (
    "📖 <b>How to use Bloomora</b>\n"
    f"{DIVIDER}\n"
    "1️⃣ <b>Stylish Studio</b> — send your name, pick a collection, tap a "
    "design to copy it.\n"
    "2️⃣ <b>Name Boutique</b> — browse premium names by section; every "
    "name is one button.\n"
    "3️⃣ <b>Royal Frames</b> — your name crowned in 12 designs.\n"
    "4️⃣ <b>Symbol Vault</b> — every symbol is its own button; tap one and "
    "only that one is copied.\n"
    "5️⃣ <b>Kaomoji · Cute Combos · Bio Lines · Dividers</b> — one tap, one copy.\n"
    "6️⃣ <b>Usernames</b> — clean handle ideas from your name.\n"
    "7️⃣ <b>Surprise Me</b> — a random signature name.\n\n"
    "<b>Commands</b>\n"
    "/start — open the main menu\n"
    "/help — this guide\n"
    "/about — about Bloomora\n\n"
    "<i>Some Unicode styles may look slightly different on different "
    "devices.</i>"
)

ABOUT_TEXT = (
    "✨ <b>About 𝓑𝓵𝓸𝓸𝓶𝓸𝓻𝓪</b>\n"
    f"{DIVIDER}\n"
    "Bloomora is a luxury name studio: premium names, royal frames, "
    "hundreds of font designs and a vault of symbols — all one tap away.\n\n"
    "Crafted with 🖤 and ✦"
)


async def show_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    await edit(query, HELP_TEXT, InlineKeyboardMarkup([home_button()]))


async def show_about(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    await edit(query, ABOUT_TEXT, InlineKeyboardMarkup([home_button()]))


async def help_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    if update.message:
        await update.message.reply_text(
            HELP_TEXT,
            reply_markup=InlineKeyboardMarkup([home_button()]),
            parse_mode=HTML,
        )


async def about_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    if update.message:
        await update.message.reply_text(
            ABOUT_TEXT,
            reply_markup=InlineKeyboardMarkup([home_button()]),
            parse_mode=HTML,
        )


# ----------------------------------------------------------------------------
# Users, admin tools and broadcast
# ----------------------------------------------------------------------------


async def track_user(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Remember everyone who talks to the bot privately."""
    user = update.effective_user
    chat = update.effective_chat
    if user and chat and chat.type == "private" and not user.is_bot:
        users.add_user(user.id, user.first_name, user.username)


async def my_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message and update.effective_user:
        await update.message.reply_text(
            f"Your Telegram ID: <code>{update.effective_user.id}</code>",
            parse_mode=HTML,
        )


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    if not is_admin(update):
        await update.message.reply_text(
            "🔒 /stats is only for the bot admin.\n"
            "Admins: send /myid, put the number in ADMIN_IDS in .env, "
            "then restart the bot."
        )
        return
    active, total = users.counts()
    await update.message.reply_text(
        "📊 <b>Bloomora stats</b>\n"
        f"Active users: <b>{active}</b>\n"
        f"Blocked / left: <b>{total - active}</b>\n"
        f"Total ever: <b>{total}</b>",
        parse_mode=HTML,
    )


BROADCAST_HELP = (
    "📣 <b>Broadcast</b>\n"
    f"{DIVIDER}\n"
    "<b>Photo / video / file / sticker / any post:</b>\n"
    "1. Send it to this bot (add a caption if you like).\n"
    "2. Reply to that message with <code>/broadcast</code>\n\n"
    "<b>Plain text:</b>\n"
    "<code>/broadcast Your update here</code>\n\n"
    "You will get a preview and a confirm button before anything is sent."
)


async def broadcast_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    message = update.message
    if not message:
        return
    if not is_admin(update):
        await message.reply_text("🔒 /broadcast is only for the bot admin.")
        return

    source = message.reply_to_message
    text = " ".join(context.args).strip() if context.args else ""
    if source is not None:
        pending = {"kind": "copy", "chat_id": source.chat_id, "message_id": source.message_id}
    elif text:
        pending = {"kind": "text", "text": message.text.split(None, 1)[1]}
    else:
        await message.reply_text(BROADCAST_HELP, parse_mode=HTML)
        return

    active, _total = users.counts()
    if active == 0:
        await message.reply_text("No users yet — nobody has started the bot.")
        return

    context.user_data["pending_broadcast"] = pending
    await message.reply_text("👇 <b>Preview</b> — this is what users will receive:", parse_mode=HTML)
    if pending["kind"] == "copy":
        await context.bot.copy_message(
            chat_id=message.chat_id,
            from_chat_id=pending["chat_id"],
            message_id=pending["message_id"],
        )
    else:
        await message.reply_text(pending["text"])
    await message.reply_text(
        f"Send this to <b>{active}</b> users?",
        reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(f"✅ Send to {active}", callback_data="bc:send"),
                    InlineKeyboardButton("✖️ Cancel", callback_data="bc:cancel"),
                ]
            ]
        ),
        parse_mode=HTML,
    )


async def broadcast_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    query = update.callback_query
    if not is_admin(update):
        await query.answer("Admins only.", show_alert=True)
        return

    pending = context.user_data.pop("pending_broadcast", None)
    if query.data == "bc:cancel" or not pending:
        await query.answer("Cancelled." if pending else "Nothing to send.")
        await query.edit_message_text("✖️ Broadcast cancelled.")
        return

    user_ids = users.active_user_ids()
    admin_chat = query.message.chat_id
    await query.answer("Sending…")
    await query.edit_message_text(f"📤 Sending to {len(user_ids)} users…")
    context.application.create_task(
        _deliver(context, pending, user_ids, admin_chat)
    )


async def _deliver(
    context: ContextTypes.DEFAULT_TYPE,
    pending: dict,
    user_ids: list[int],
    admin_chat: int,
) -> None:
    bot = context.bot

    async def send_one(user_id: int):
        if pending["kind"] == "copy":
            return await bot.copy_message(
                chat_id=user_id,
                from_chat_id=pending["chat_id"],
                message_id=pending["message_id"],
            )
        return await bot.send_message(chat_id=user_id, text=pending["text"])

    async def progress(done: int, total: int) -> None:
        await bot.send_message(admin_chat, f"📤 {done}/{total} processed…")

    try:
        result = await run_broadcast(user_ids, send_one, on_progress=progress)
    except Exception:
        logger.exception("Broadcast crashed")
        await bot.send_message(admin_chat, "❌ Broadcast stopped because of an error.")
        return

    for user_id in result.blocked:
        users.deactivate_user(user_id)
    await bot.send_message(
        admin_chat,
        "✅ <b>Broadcast finished</b>\n"
        f"Delivered: <b>{result.sent}</b>\n"
        f"Blocked / left (removed): <b>{len(result.blocked)}</b>\n"
        f"Failed: <b>{len(result.failed)}</b>",
        parse_mode=HTML,
    )


# ----------------------------------------------------------------------------
# Router
# ----------------------------------------------------------------------------


async def handle_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    query = update.callback_query
    if not query or not query.data:
        return
    data = query.data

    if data.startswith("bc:"):
        await broadcast_callback(update, context)
    elif data == "noop":
        await query.answer()
    elif data.startswith("sec:"):
        try:
            _, key, page = data.split(":")
            await show_section_page(update, context, key, int(page))
        except ValueError:
            await query.answer("That page is not available.", show_alert=True)
    elif data.startswith("bq:"):
        try:
            await show_boutique_category(update, context, int(data[3:]))
        except ValueError:
            await query.answer("That section is not available.", show_alert=True)
    elif data.startswith("sym:"):
        try:
            _, index, page = data.split(":")
            await show_symbol_section(update, context, int(index), int(page))
        except ValueError:
            await query.answer("That section is not available.", show_alert=True)
    elif data.startswith("vt:"):
        try:
            _, key, page = data.split(":")
            await show_vault(update, context, key, int(page))
        except ValueError:
            await query.answer("That page is not available.", show_alert=True)
    elif data.startswith("un:"):
        try:
            await show_usernames(update, context, int(data[3:]))
        except ValueError:
            await query.answer("That page is not available.", show_alert=True)
    elif data == "menu:username":
        await show_name_prompt(update, context, username=True)
    elif data == "col:home":
        await show_collections(update, context)
    elif data == "royal:current":
        name = current_name(context)
        if not name:
            await query.answer("Send a name first.", show_alert=True)
        else:
            await query.answer()
            await send_royal(query.message, name)
    elif data == "menu:studio":
        await show_name_prompt(update, context)
    elif data == "menu:royal":
        await show_name_prompt(update, context, royal=True)
    elif data == "menu:boutique":
        await show_boutique_home(update, context)
    elif data == "menu:symbols":
        await show_symbol_home(update, context)
    elif data == "menu:random":
        await show_random_name(update, context)
    elif data == "rnd:style":
        nickname = context.user_data.get("suggested_nickname")
        if not nickname:
            await query.answer("Generate a name idea first.", show_alert=True)
            return
        context.user_data["name"] = nickname
        await show_collections(update, context)
    elif data == "menu:help":
        await show_help(update, context)
    elif data == "menu:about":
        await show_about(update, context)
    elif data == "menu:home":
        context.user_data.pop("awaiting_name", None)
        await query.answer()
        await edit(query, MENU_TEXT, main_menu())
    else:
        await query.answer("This option is not available.", show_alert=True)


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error("Unhandled error", exc_info=context.error)


PUBLIC_COMMANDS = [
    BotCommand("start", "Open the Bloomora menu"),
    BotCommand("help", "How to use the bot"),
    BotCommand("about", "About Bloomora"),
    BotCommand("myid", "Show your Telegram ID"),
]
ADMIN_COMMANDS = PUBLIC_COMMANDS + [
    BotCommand("stats", "Users count (admin)"),
    BotCommand("broadcast", "Send a post to all users (admin)"),
]


async def register_commands(application: Application) -> None:
    """Publish the command menu so BotFather's /setcommands is not needed."""
    try:
        await application.bot.set_my_commands(
            PUBLIC_COMMANDS, scope=BotCommandScopeDefault()
        )
        for admin_id in admin_ids():
            await application.bot.set_my_commands(
                ADMIN_COMMANDS, scope=BotCommandScopeChat(chat_id=admin_id)
            )
    except Exception:
        logger.exception("Could not set the command menu")


def main() -> None:
    load_dotenv()
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN is missing. Add your BotFather token to a local "
            ".env file; never share it in chat or commit it."
        )

    users.init_db()
    if not admin_ids():
        logger.warning("ADMIN_IDS is empty - /broadcast is disabled until you set it.")

    application = (
        Application.builder().token(token).post_init(register_commands).build()
    )
    # group -1 runs before everything else and records every private user.
    application.add_handler(TypeHandler(Update, track_user), group=-1)
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("about", about_command))
    application.add_handler(CommandHandler("myid", my_id))
    application.add_handler(CommandHandler("stats", stats))
    application.add_handler(CommandHandler("broadcast", broadcast_command))
    application.add_handler(CallbackQueryHandler(handle_callback))
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_name)
    )
    application.add_error_handler(on_error)
    logger.info("Bloomora is starting.")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
