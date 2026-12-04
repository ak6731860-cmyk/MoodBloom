"""Copy-ready vaults: symbols, kaomoji, bio lines, dividers, usernames.

Every item is meant to live on its own Telegram button, so tapping a button
copies exactly that one item and nothing else.
"""

import re

# ----------------------------------------------------------------------------
# Symbol vault (each token below becomes its own button)
# ----------------------------------------------------------------------------

SYMBOL_SECTIONS: list[tuple[str, list[str]]] = [
    (
        "✦ Stars & Sparkle",
        "✧ ✦ ✩ ✪ ✫ ✬ ✭ ✮ ✯ ✰ ★ ☆ ⚝ ⭒ ⭑ ⟡ ⟢ ⟣ ⋆ ✴ ✵ ✶ ✷ ✸ ✹ ❂ ✺ ✻ ✼ "
        "⁎ ⁑ ∗ ꕤ ⛤ ⛦ ✨ 🌟 💫 ⭐ 🌠 ✺ ⍟ ⊛ ⍣ ⁕".split(),
    ),
    (
        "♡ Hearts & Love",
        "♡ ♥ ღ ❥ ❣ ❦ ❧ დ ꨄ ෆ ♡⃝ ❤️ 🧡 💛 💚 💙 💜 🖤 🤍 🤎 💖 💗 💓 💞 💝 💘 💕 "
        "💌 🫶 🩷 🩵 🩶 ❤️‍🔥 ❤️‍🩹 💔 ♡̷ ❥̷ ❤ ♥️ 🫀 💟 ❣️".split(),
    ),
    (
        "👑 Royal & Power",
        "♛ ♕ ♔ ♚ ♜ ♞ ♝ ♟ 👑 🏰 ⚜ ⚜️ 🛡️ ⚔ 🗡️ 🦁 🦅 🏛️ 🔱 ♖ ♗ ♘ ♙ ♦ ♢ ♠ ♣ "
        "♤ ♧ 💍 🎖️ 🏆 🪙 💰 👸 🤴 🫅 🏯 🗿 ⚖️".split(),
    ),
    (
        "🌸 Floral Garden",
        "❀ ✿ ❁ ❃ ❋ ✾ ✽ ⚘ ❊ ❉ ✤ ✥ 🌸 🌺 🌹 🌷 🪷 🪻 🌼 🌻 💐 🥀 🌿 🍃 🍀 🌱 "
        "🍂 🍁 🌾 🪴 🌵 ☘ ❦ ✣ ✢ ❈ 💮 🏵️ 🪹".split(),
    ),
    (
        "🌙 Celestial Sky",
        "☾ ☽ ☼ ☀ ☁ ☂ ☄ ☇ ☈ ☯ 🌑 🌒 🌓 🌔 🌕 🌖 🌗 🌘 🌙 🌚 🌛 🌜 🪐 🌌 ☄️ ⚡ ❄ "
        "❅ ❆ 🌈 ☃ ⛄ 🌞 🌝 🌟 🔭 🛰️ 🌍 🌎 🌏 ⛅ 🌤️".split(),
    ),
    (
        "🖤 Dark & Gothic",
        "⛧ ⛥ ☠ ☣ ☢ ⚰ ⚱ ⛓ † ‡ ☩ ✞ ✟ 🦇 🕸️ 🕷️ 🕯️ 🗝️ 🔮 🧿 🪦 🐈‍⬛ 🐺 🦂 🐍 💀 "
        "👁️ ⚖ 𖤐 𖤍 ☬ ⚚ 🩸 🥀 🌑 ⛓️ 🔪 🕳️ 👻 🎃 🧛 🧟".split(),
    ),
    (
        "〖 Brackets & Frames",
        "༺ ༻ ꧁ ꧂ 『 』 「 」 【 】 〔 〕 〈 〉 《 》 〘 〙 〚 〛 ⟦ ⟧ ⟨ ⟩ ⟪ ⟫ ❨ ❩ ❪ ❫ "
        "❴ ❵ ❲ ❳ ⦅ ⦆ ◤ ◥ ◣ ◢ ╰ ╯ ╭ ╮ ꒰ ꒱ ❮ ❯ ❰ ❱ ⌈ ⌉ ⌊ ⌋ ⸢ ⸣ ⸤ ⸥".split(),
    ),
    (
        "💎 Luxe & Shapes",
        "◈ ◆ ◇ ❖ ⟐ ⬖ ⬗ ⬘ ⬙ ⬥ ⬦ ⬧ ⬨ ◊ ⌘ ✠ ✢ ✣ ❈ ❇ ✱ ✲ ✳ ☬ ☸ ☘ 💎 🔹 "
        "💠 🔷 🔶 🔸 ⬢ ⬡ ⎔ ⏣ ⌬ ◬ ◭ ◮ ⟁ ▲ △ ▽ ▼ ◀ ▶ ◁ ▷".split(),
    ),
    (
        "🈶 Eastern & Mystic",
        "亗 ࿐ 彡 乂 么 々 〆 ツ シ メ 卍 ༒ ༄ ꕥ ۞ ۩ ᭄ 𓂀 𓆩 𓆪 𓃠 𓅓 ॐ 🪔 🕌 ⛩️ 🏯 "
        "🗼 龍 龙 魂 愛 夢 風 雪 月 華 影 ☯️ 🀄 🎴 🏮 🎎 🪭".split(),
    ),
    (
        "🎶 Music & Party",
        "♩ ♪ ♫ ♬ ♭ ♮ ♯ 🎵 🎶 🎧 🎤 🎼 🪩 🎭 🎨 🎬 ✈️ 🚀 🛸 🏝️ 🌃 🌉 🎹 🎸 🎷 🎺 "
        "🎻 🥁 🪘 📻 🎙️ 🎚️ 🎛️ 🪗 🎊 🎉 🎈 🪅".split(),
    ),
    (
        "🦋 Spirit Animals",
        "🦋 🦢 🕊️ 🦚 🦜 🦉 🦊 🐉 🐅 🦄 🪽 🐈 🐆 🦌 🐘 🦈 🐬 🐋 🪼 🐝 🐞 🐎 🐺 🦅 🦁 "
        "🐯 🐻 🐼 🦋 🐾 🐲 🦖 🦎 🐍 🦩 🦭 🐙 🪸".split(),
    ),
    (
        "🥂 Glam Emoji Mix",
        "🪄 🎀 🧸 🍓 🍒 🍷 🥂 🍾 💄 👗 👠 👜 🛍️ 💋 🪞 🕰️ 🧬 🏵️ 🎗️ 🪬 💅 👒 👑 "
        "🧣 🧤 🕶️ 👓 💼 🧳 ⌚ 💎 🪭 🧴 🫧 🪮".split(),
    ),
    (
        "➤ Arrows & Pointers",
        "➤ ➢ ➣ ➳ ➵ ➸ ➼ ➽ ➾ → ⇒ ⇨ ⟶ ⟹ ↬ ↝ ↠ ↣ ↪ ⤷ ⤶ ➜ ➝ ➞ ➟ ➠ ➡ ⬅ ⬆ ⬇ "
        "↗ ↘ ↖ ↙ ⇢ ⇾ ⟿ ⤳ ⥤ ⇝ » « ‹ › ≫ ≪ ⮕ ⬈ ⬊ ➺ ➻ ➷ ➴".split(),
    ),
    (
        "━ Lines & Dots",
        "─ ━ ═ ┈ ┉ ╌ ╍ ┄ ┅ ┆ ┇ │ ┃ ║ ╎ ╏ ┊ ┋ ▬ ▭ ▮ ▯ ⎯ ⎼ ⎻ ‥ … ⋯ ⋮ ⋰ ⋱ "
        "᛫ ᛬ ᛭ ꞏ · ∙ • ‣ ◦ ⁃ ⁌ ⁍ ∘ ○ ● ◯ ⚬ ⚫ ⚪ ◉ ◎ ⦿".split(),
    ),
    (
        "▣ Boxes & Corners",
        "┌ ┐ └ ┘ ├ ┤ ┬ ┴ ┼ ╔ ╗ ╚ ╝ ╠ ╣ ╦ ╩ ╬ ▀ ▄ █ ▌ ▐ ░ ▒ ▓ ◧ ◨ ◩ ◪ ◫ "
        "▢ ▣ ▤ ▥ ▦ ▧ ▨ ▩ ◰ ◱ ◲ ◳ ⌜ ⌝ ⌞ ⌟".split(),
    ),
    (
        "✓ Marks & Signs",
        "✓ ✔ ✅ ☑ ☒ ✗ ✘ ✖ ❌ ❎ ✕ ❗ ❕ ❓ ❔ ‼ ⁉ ⚠ 🚫 ⛔ ⚛ ☮ ☪ ✡ ☸ ✝ ⚕ ♾ ♻ "
        "⚓ ⚙ ⚒ ✂ ✉ ☎ ✎ ✐ ✑ ✒ ✍ 🖋️ 📌 📍 🔔 🔒 🔑".split(),
    ),
    (
        "₹ Money & Business",
        "$ € £ ¥ ₹ ₿ ¢ ₩ ₽ ₺ ฿ ₴ ₦ ₱ ₫ ₪ ₡ ₨ ₮ ₲ ₵ 💰 💵 💴 💶 💷 💸 💳 🏦 "
        "🏧 📈 📉 💹 💼 🧾 🪙 🏅 🥇 🥈 🥉 🏆 🤝 📊".split(),
    ),
    (
        "🌊 Nature & Weather",
        "🌊 🌋 🏔️ 🗻 🏝️ 🏜️ 🌅 🌄 🌇 🌆 🌃 🌁 ⛅ ⛈️ 🌩️ 🌪️ 🌫️ 🌈 ☔ ☂️ ⚡ 🔥 💧 💦 "
        "❄️ ☃️ 🌬️ 🌀 🪨 🍄 🌵 🌴 🌳 🌲 🌱 🪵 🏞️ 🌌".split(),
    ),
    (
        "🍓 Food & Sweet",
        "🍓 🍒 🍑 🍉 🍇 🍊 🍋 🍍 🥭 🍎 🍏 🥝 🫐 🍰 🧁 🍩 🍪 🍫 🍬 🍭 🍯 ☕ 🍵 🧋 "
        "🥤 🍷 🍸 🍹 🥂 🍾 🍕 🍔 🍟 🌮 🍣 🍦 🍨 🥐 🍮".split(),
    ),
    (
        "⚽ Sports & Games",
        "⚽ 🏀 🏈 ⚾ 🎾 🏐 🏉 🎱 🏓 🏸 🥊 🥋 ⛳ 🎯 🎮 🕹️ 🎲 ♟️ 🧩 🎰 🏹 🛹 🎳 🏏 "
        "🏑 🏒 🥍 🎿 🏂 🏇 🏋️ 🧗 🚴 🏊 🤿 🪁".split(),
    ),
    (
        "🚀 Travel & Tech",
        "✈️ 🚀 🛸 🚁 🚗 🏎️ 🏍️ 🚲 ⛵ 🚢 🚂 🗺️ 🧭 🏕️ 🎒 📷 📸 🎥 📱 💻 ⌨️ 🖥️ 🎧 "
        "🔋 💡 🔭 🔬 🧪 🛰️ 🤖 👾 🧠 ⚙️ 🔮 📡 🪫".split(),
    ),
    (
        "😍 Faces & Vibes",
        "😍 🥰 😘 😎 🤩 🥳 😇 😈 🤭 🥺 😏 😌 😴 🤫 🫠 🥹 😮‍💨 🙃 😜 🤪 😋 🤗 🫡 "
        "💅 🙌 👀 🫶 🤞 ✌️ 🤟 🤘 💪 👏 🤌 🫰 🫦 🤌 🦾".split(),
    ),
    (
        "♈ Zodiac & Planets",
        "♈ ♉ ♊ ♋ ♌ ♍ ♎ ♏ ♐ ♑ ♒ ♓ ⛎ ☿ ♀ ♂ ♁ ♃ ♄ ♅ ♆ ♇ ⚳ ⚴ ⚵ ⚶ ⚷ ⚸ "
        "☊ ☋ ☌ ☍ ꩜ 🔯 🕉️ ☸️ ✡️ 🪬".split(),
    ),
    (
        "№ Numbers & Letters",
        "⁰ ¹ ² ³ ⁴ ⁵ ⁶ ⁷ ⁸ ⁹ ₀ ₁ ₂ ₃ ₄ ₅ ₆ ₇ ₈ ₉ ℗ © ® ™ ℠ № ℅ ℮ ℧ Ω ℏ ℘ "
        "℞ ℟ ℣ ℥ ⅁ ⅂ ⅃ ⅄ ∞ ∴ ∵ ≈ ≠ ± ∑ ∏ √ ∫ ∂ π".split(),
    ),
    (
        "✿ Kawaii Marks",
        "˖ ࣪ ⊹ ˚ ₊ ⁺ ⋆ ｡ ﾟ ･ ᵔ ᴗ ᴥ ʚ ɞ ᐢ ᐟ ₍ ₎ ᕱ ᵕ ⸝ ⸜ ˶ ˃ ˂ ͈ ᷇ ෆ ପ ଓ "
        "𓂃 𓈒 𓏸 ꒦ ꒷ ︶ ‿ ⁀ ᨒ ᯓ ♪ ꕀ ꪜ ᰔ".split(),
    ),
]


def get_symbol_section(index: int) -> tuple[str, list[str]]:
    title, symbols = SYMBOL_SECTIONS[index]
    return title, list(dict.fromkeys(symbols))


def get_symbol_pack() -> str:
    seen = dict.fromkeys(
        symbol for _, symbols in SYMBOL_SECTIONS for symbol in symbols
    )
    return " ".join(seen)


# ----------------------------------------------------------------------------
# Kaomoji
# ----------------------------------------------------------------------------

KAOMOJI = [
    "(˶ᵔ ᵕ ᵔ˶)", "ʕ•ᴥ•ʔ", "(づ｡◕‿‿◕｡)づ", "¯\\_(ツ)_/¯", "(╯°□°)╯︵ ┻━┻",
    "┬─┬ノ( º _ ºノ)", "(ノ◕ヮ◕)ノ*:･ﾟ✧", "♪(´▽｀)", "(≧◡≦)", "(¬‿¬)", "ಠ_ಠ",
    "(•̀ᴗ•́)و ̑̑", "(｡♥‿♥｡)", "(◕‿◕✿)", "( ˘ ³˘)♥", "(*^‿^*)", "(ᵔᴥᵔ)",
    "٩(◕‿◕｡)۶", "┌( ಠ_ಠ)┘", "ᕙ(⇀‸↼‶)ᕗ", "(☞ﾟヮﾟ)☞", "☜(ﾟヮﾟ☜)", "(⌐■_■)",
    "( •_•)>⌐■-■", "(-_-)zzz", "(ಥ﹏ಥ)", "(︶︹︺)", "(╥﹏╥)", "(。•́︿•̀。)",
    "(´• ω •`)ﾉ", "(=^･ω･^=)", "ฅ^•ﻌ•^ฅ", "(੭ˊᵕˋ)੭", "(๑˃ᴗ˂)ﻭ",
    "⸜(｡˃ ᵕ ˂ )⸝♡", "(⁄ ⁄•⁄ω⁄•⁄ ⁄)", "(ꈍᴗꈍ)", "(｡•̀ᴗ-)✧", "ଘ(੭*ˊᵕˋ)੭*",
    "૮ ˶ᵔ ᵕ ᵔ˶ ა", "₍ᐢ•ﻌ•ᐢ₎", "(҂◡_◡)", "( ◡‿◡ *)", "(｡･ω･｡)ﾉ♡",
    "✧｡٩(ˊᗜˋ*)و✧*｡", "(ᗒᗨᗕ)", "(¬_¬)", "(ง •̀_•́)ง", "(つ✧ω✧)つ",
    "(˶˃ ᵕ ˂˶)", "(｡Ó﹏Ò｡)", "⚞^. .^⚟", "( ＾ω＾ )", "≽^•⩊•^≼", "(ᵕ—ᴗ—)",
]


# ----------------------------------------------------------------------------
# Cute combos (copied from the emojicombos.com "cute symbols" page)
# ----------------------------------------------------------------------------

CUTE_COMBOS = [
    "⋆‧°𓏲ּ𝄢", "⋆˚꩜｡", "𑣲.", ".𖥔 ݁ ˖", "𐙚🧸ྀི", "⋆˚࿔", ".✦ ݁˖", "𝜗𝜚⋆₊˚",
    "𖦹 ׂ 𓈒🐇 ೀ", "˖ ᡣ𐭩 ⊹ ࣪ ౨ৎ˚₊", "˙⋆✮", "ᢉ𐭩", ">⩊<.ᐟ", "𐙚⋆.˚",
    "࣪˖⋆𓍢ִ໋", "‧₊ ♪˚⊹", "❀.ೃ࿔*:･", "ᶻ 𝗓 𐰁 .ᐟ", "ུ ❃۪", "᭝ ᨳଓ ՟",
    "⊹ ࣪ ˖", "۶ৎ", "ᨳଓ .", "𓏲﹕ ﹕⸝⸝", "⊹₊⟡⋆", "⋆✴︎˚｡⋆", "⋆˚𖤓˖°",
    "𓏲🪽˚. ˖ . ݁", "݁ ˖Ი𐑼ֶָ֢", "˙𐃷˙", "⋆˙⟡", ". ˖ ꒰𑁬 ♡ ໒꒱ ˖ .", "ᥫ᭡.",
    "˖ ݁𖥔 ݁˖ 𐙚 ˖ ݁𖥔 ݁˖", "⋆｡‧˚ʚ🍓ɞ˚‧｡⋆", "🐇𓍢ִ໋🌷͙֒🪐", "𖧷᭄᭡", "^ྀི",
    "૮₍ ´ ꒳ `₎ა", "𖤐ᝰ.ᐟ𖦹₊⊹", "•∘˙⊹. ꒰ঌ ᧔ෆ᧓ ໒꒱ .⊹˙∘•",
    ". ݁₊ ⊹ . ݁ ⟡ ݁ . ⊹ ₊ ݁.", "𐦂𖨆𐀪𖠋", "☁︎", "❦", ".ᐟ", "་༘࿐",
    "°❀⋆.ೃ࿔*:･", "જ⁀➴°⋆", ">ᴗ<", "૮꒰ ˶• ༝ •˶꒱ა ♡",
    "₊⋆·˚🪷.‧₊˚ 🦢༉‧₊˚.", "ᯓ★", "゛ ᢉ𐭩", "⚘.", "₍^. .^₎⟆",
]

# ----------------------------------------------------------------------------
# Bio lines
# ----------------------------------------------------------------------------

BIO_LINES = [
    "✦ Born to stand out, never to fit in",
    "♛ Queen of my own kingdom",
    "🖤 Soft heart, sharp mind, unbothered soul",
    "✧ Not for everyone, just for the few who understand",
    "☾ Moonlight on my mind, fire in my soul",
    "♕ Crowned by my own hustle",
    "⚡ Silent energy, loud results",
    "🌹 Elegance is the only beauty that never fades",
    "💎 Pressure makes diamonds, and I'm already shining",
    "✨ Stay mysterious, stay magnificent",
    "🦋 Growing quietly, glowing loudly",
    "🔥 Too classy to be basic, too real to be fake",
    "♡ Made of stardust and stubbornness",
    "👑 Apni dhun, apna dastoor",
    "🖤 Shaant hoon, kamzor nahi",
    "✦ Kismat likhi hai, mehnat se badalni hai",
    "♛ Shaan se jeena, shaan se jaana",
    "🌙 Raat ki khamoshi, subah ka tufaan",
    "💫 Sapne bade, irade usse bhi bade",
    "🪔 Roshni wahi jo andhere me bhi chamke",
    "⚔ Calm on the outside, a storm within",
    "🌸 Bloom where you are planted, then outgrow the garden",
    "✿ Gentle is not weak, quiet is not empty",
    "☁ Living in my own little universe",
    "🥂 Luxury is peace of mind",
    "🦅 Rise above, always",
    "💋 Classy, sassy and a bit of badassy",
    "🕊 Good vibes, soft soul, strong spine",
    "⟡ Dream big, glow bigger",
    "🌌 Ordinary is not in my vocabulary",
    "🧿 Protect your peace, polish your power",
    "🏰 Building an empire one quiet day at a time",
    "❥ Love deeply, speak softly, walk confidently",
    "☠ Don't chase, attract",
    "🎀 Sweet like honey, sharp like thorns",
    "♞ Strategy over drama",
    "🌊 Calm like the ocean, deep like the sea",
    "✦ Be the reason someone believes in magic",
    "♔ Royalty is a mindset",
    "🔮 Manifesting miracles in silence",
]

# ----------------------------------------------------------------------------
# Dividers
# ----------------------------------------------------------------------------

DIVIDERS = [
    "━━━━━━ ✦ ━━━━━━", "──── ⋆ ♡ ⋆ ────", "•·•·•·•·• ✧ •·•·•·•·•",
    "═══ ✦ ═══", "༺═──────────═༻", "꧁ ━━━━━━━━ ꧂", "✧･ﾟ: *✧･ﾟ:* *:･ﾟ✧*:･ﾟ✧",
    "⋆｡°✩ ───── ✩°｡⋆", "▬▬▬▬ ι═══════ﺤ", "╰┈┈┈┈┈┈┈┈┈╯", "♛ ───── ✧ ───── ♛",
    "❖ ── ✦ ── ❖", "┈┈┈┈ ❀ ┈┈┈┈", "︵‿︵‿︵‿︵‿︵", "⊱ ────── {.⋆☾⋆.} ────── ⊰",
    "·.·´¯`·.·★·.·´¯`·.·", "▁▂▃▄▅▆▇ ✦ ▇▆▅▄▃▂▁", "◤◢◤◢◤◢◤◢◤◢", "≋≋≋≋≋ ☾ ≋≋≋≋≋",
    "✦•······•✦•······•✦", "❀･ﾟ･*:.｡. .｡.:*･ﾟ･❀", "┏━━━━━━ ♡ ━━━━━━┓",
    "·:*¨༺ ♛ ༻¨*:·", "─── ･ ｡ﾟ☆: *.☽ .* :☆ﾟ. ───", "☆ﾟ.*･｡ﾟ ♡ ﾟ｡･*.ﾟ☆",
    "⟡ ━━━━ ⟡ ━━━━ ⟡", "𓆩♡𓆪 ───── 𓆩♡𓆪", "⸻⸻⸻ ✦ ⸻⸻⸻", "╔═══ ✧ ═══╗",
    "▰▰▰▰▰ ◈ ▰▰▰▰▰", "〰〰〰 ✦ 〰〰〰", "⌇⌇⌇⌇⌇ ☁ ⌇⌇⌇⌇⌇", "︶꒦꒷✦꒷꒦︶",
    "🌸 ──────── 🌸", "✨ ━━━━━━━━ ✨", "👑 ═════════ 👑", "🖤 ┈┈┈┈┈┈┈┈ 🖤",
]

# ----------------------------------------------------------------------------
# Username ideas
# ----------------------------------------------------------------------------

_USERNAME_PATTERNS = [
    "{b}", "its.{b}", "the.{b}", "{b}.official", "{b}_x", "x{b}x", "{b}.xo",
    "{b}.aesthetic", "real.{b}", "{b}_", "_{b}_", "{b}404", "{b}.hq",
    "{b}.luxe", "{b}.royal", "{b}.noir", "{b}.xx", "mr.{b}", "miss.{b}",
    "{b}.vibes", "{b}.studio", "{b}.world", "{b}.edit", "{b}.gram",
    "just.{b}", "{b}.diaries", "{b}.era", "{b}.zone", "iam.{b}", "{b}.101",
]


def generate_usernames(name: str) -> list[str]:
    """Clean, copy-ready handle ideas built from a name (max 30 chars)."""
    base = re.sub(r"[^a-z0-9]", "", name.lower())
    if not base:
        return []
    handles = []
    for pattern in _USERNAME_PATTERNS:
        handle = pattern.format(b=base)
        if len(handle) <= 30 and handle not in handles:
            handles.append(handle)
    return handles


VAULTS = {
    "cute": ("🧸 Cute Combos", "Soft aesthetic symbol combos", CUTE_COMBOS),
    "kao": ("😊 Kaomoji", "Cute and cool text faces", KAOMOJI),
    "bio": ("💬 Bio Lines", "Premium one-liners for your bio", BIO_LINES),
    "div": ("➖ Dividers", "Aesthetic separators and borders", DIVIDERS),
}


# ----------------------------------------------------------------------------
# Words that can be swapped for a symbol inside a name
# ----------------------------------------------------------------------------

SYMBOL_WORDS = {
    "moon": "☾", "star": "✦", "heart": "♡", "love": "♡", "crown": "♛",
    "king": "♔", "rose": "🌹", "angel": "🪽", "swan": "🦢", "butterfly": "🦋",
    "lotus": "🪷", "dragon": "🐉", "fire": "🔥", "flower": "❀", "cloud": "☁️",
    "diamond": "💎", "sun": "☀", "sparkle": "✧", "bunny": "🐇", "cherry": "🍒",
    "strawberry": "🍓", "kitty": "🐈", "ghost": "👻", "magic": "🪄",
    "bow": "🎀", "teddy": "🧸", "planet": "🪐", "music": "♪",
}


def symbolize_name(name: str) -> str:
    """Swap words that have a symbol (moon -> ☾). One real word always stays."""
    words = name.split(" ")
    swapped = [SYMBOL_WORDS.get(word.lower()) for word in words]
    if all(swapped):
        swapped[-1] = None  # keep the last word so the name is still a name
    return " ".join(
        symbol if symbol else word for word, symbol in zip(words, swapped)
    )
