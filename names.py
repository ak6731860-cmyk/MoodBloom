"""Premium Name Boutique: curated names, each with its own font and frame."""

from math import gcd

from styles import NAME_FONTS, THEMES, stylize_name
from vaults import symbolize_name

# (key, section title, tagline, theme key, ten names)
CATEGORIES = [
    (
        "royal",
        "👑 Royal Opulence",
        "Crowns, courts and sovereign elegance",
        "royal",
        [
            "Aurelian Crown", "Sovereign Aurelia", "Imperial Verona",
            "Regalia Noir", "Duchess Aurelle", "Monarch Vesper",
            "Empress Valoria", "Dynasty Lumiere", "Crown Cassiopeia",
            "Majestic Seraphine",
        ],
    ),
    (
        "gems",
        "💎 Haute Gems",
        "Rare stones, flawless carats",
        "gems",
        [
            "Sapphire Dynasty", "Opaline Duchess", "Emerald Sovereign",
            "Tanzanite Muse", "Obsidian Carat", "Platinum Reverie",
            "Citrine Monarch", "Moonstone Maison", "Garnet Empress",
            "Pearl Imperium",
        ],
    ),
    (
        "celestial",
        "🌙 Celestial Muse",
        "Moonlight, nebulae and midnight skies",
        "celestial",
        [
            "Celestia Noir", "Orion Reverie", "Nebula Aurelia",
            "Eclipse Seraphine", "Stellar Vesper", "Aurora Zenith",
            "Solstice Muse", "Cosmos Elysian", "Lunara Eternal",
            "Galaxia Veil",
        ],
    ),
    (
        "noir",
        "🖤 Noir Couture",
        "Velvet shadows with a luxury finish",
        "noir",
        [
            "Noir Seraphim", "Midnight Sovereign", "Velvet Requiem",
            "Raven Empress", "Obsidian Reverie", "Nocturne Valkyrie",
            "Eclipse Baron", "Sable Monarch", "Umbra Duchess",
            "Dark Opulence",
        ],
    ),
    (
        "floral",
        "🌹 Floral Atelier",
        "Petals, perfume and quiet luxury",
        "floral",
        [
            "Rosalind Reverie", "Peony Dynasty", "Orchid Empress",
            "Jasmine Couture", "Lotus Sovereign", "Camellia Noir",
            "Magnolia Muse", "Wisteria Royale", "Lavender Opulence",
            "Dahlia Maison",
        ],
    ),
    (
        "fierce",
        "🔥 Fierce Dominion",
        "Bold, powerful and unforgettable",
        "fierce",
        [
            "Phoenix Dominion", "Titan Aurelius", "Inferno Sovereign",
            "Valor Maximus", "Draco Imperator", "Viper Royale",
            "Zeus Reverie", "Ragnar Eclipse", "Blaze Monarch",
            "Alpha Dynasty",
        ],
    ),
    (
        "soft",
        "🎀 Soft Serenity",
        "Dreamy, delicate and cashmere-smooth",
        "soft",
        [
            "Honey Serenity", "Pearlie Dream", "Cashmere Soul",
            "Blush Reverie", "Angelique Bloom", "Silk Serenade",
            "Vanilla Aurora", "Rosewater Muse", "Cherubic Dew",
            "Sweet Elysium",
        ],
    ),
    (
        "mystic",
        "🔮 Mystic Oracle",
        "Arcane, enchanted and a little dangerous",
        "mystic",
        [
            "Arcane Valkyrie", "Enchanted Sylvan", "Mystique Oracle",
            "Sorceress Aurelia", "Elven Serenade", "Runic Sovereign",
            "Fae Empress", "Grimoire Muse", "Oracle Vesper",
            "Spellbound Opaline",
        ],
    ),
    (
        "divine",
        "🪽 Divine Grace",
        "Angelic, radiant and untouchable",
        "divine",
        [
            "Seraphina Grace", "Celestine Halo", "Archangel Vesper",
            "Heaven Reverie", "Aurelia Divine", "Cherubim Dawn",
            "Ethereal Grace", "Halo Maison", "Divinity Veil",
            "Angelus Noir",
        ],
    ),
    (
        "prestige",
        "🥂 Prestige Life",
        "Penthouses, couture and champagne evenings",
        "prestige",
        [
            "Maison Doree", "Champagne Prestige", "Couture Monarch",
            "Velour Prestige", "Jetset Aurelia", "Penthouse Muse",
            "Riviera Sovereign", "Monaco Reverie", "Gilded Atelier",
            "Haute Reverie",
        ],
    ),
    (
        "nature",
        "🌊 Elemental Spirit",
        "Ocean, storm, glacier and flame",
        "nature",
        [
            "Tidal Serenity", "Zephyr Sovereign", "Glacier Reverie",
            "Ember Solstice", "Monsoon Muse", "Sahara Aurelia",
            "Everest Crown", "Cascade Elysium", "Typhoon Noir",
            "Sylvan Dynasty",
        ],
    ),
    (
        "desi",
        "🪔 Desi Royal",
        "Rajwada shaan with a modern edge",
        "desi",
        [
            "Maharaja Noir", "Rajkumari Aurelia", "Nawab Reverie",
            "Begum Dynasty", "Shehzada Royale", "Malika Sovereign",
            "Rajwada Muse", "Sultana Opulence", "Mehfil Maharani",
            "Badshah Eternal",
        ],
    ),
    (
        "cyber",
        "⚡ Neon Cyber",
        "Electric, futuristic and high-voltage",
        "cyber",
        [
            "Neon Sovereign", "Cipher Aurelia", "Quantum Vesper",
            "Pixel Monarch", "Voltage Reverie", "Hologram Noir",
            "Circuit Seraph", "Synth Dynasty", "Binary Empress",
            "Matrix Valkyrie",
        ],
    ),
    (
        "anime",
        "⛩️ Anime Legend",
        "Sakura, blades and moonlit rooftops",
        "anime",
        [
            "Sakura Sovereign", "Kitsune Reverie", "Ronin Aurelia",
            "Shinobi Noir", "Tsuki Seraphine", "Hanami Empress",
            "Katana Vesper", "Ayame Dynasty", "Yuki Monarch",
            "Kaiju Royale",
        ],
    ),
    (
        "glam",
        "💋 Glam Icon",
        "Spotlight, glitter and main-character energy",
        "glam",
        [
            "Stardust Diva", "Velvet Icon", "Champagne Muse",
            "Disco Aurelia", "Glitter Sovereign", "Pink Reverie",
            "Starlet Noir", "Cherry Prestige", "Honeyed Icon",
            "Lustre Empress",
        ],
    ),
    (
        "lines",
        "✒️ Signature Gold",
        "Ink, quills and a golden signature",
        "lines",
        [
            "Gilded Signature", "Ink Sovereign", "Golden Aurelia",
            "Calligraph Noir", "Royal Quill", "Auric Reverie",
            "Opus Monarch", "Scribe Seraphine", "Gold Leaf Muse",
            "Manuscript Empress",
        ],
    ),
    (
        "vintage",
        "📜 Vintage Heirloom",
        "Antique charm with old-world class",
        "vintage",
        [
            "Heirloom Aurelia", "Antique Reverie", "Victorian Noir",
            "Relic Sovereign", "Gramophone Muse", "Baroque Empress",
            "Rococo Vesper", "Parchment Duchess", "Renaissance Noir",
            "Mahogany Monarch",
        ],
    ),    (
        "dragon",
        "🐉 Dragon Empire",
        "Scales, flames and eastern thunder",
        "dragon",
        [
            "Draconic Sovereign",
            "Wyrm Aurelia",
            "Jade Dynasty",
            "Ember Dragoon",
            "Longwei Noir",
            "Scaled Seraphine",
            "Thunder Imperator",
            "Azure Wyvern",
            "Crimson Zhao",
            "Dragonheart Royale",
        ],
    ),
    (
        "ocean",
        "🐚 Ocean Pearl",
        "Tides, coral and deep-sea treasure",
        "ocean",
        [
            "Pearl Tidecaller",
            "Coral Sovereign",
            "Abyssal Aurelia",
            "Nereid Reverie",
            "Mariner Noir",
            "Siren Seraphine",
            "Lagoon Empress",
            "Atlantis Muse",
            "Mermaid Opulence",
            "Tsunami Royale",
        ],
    ),
    (
        "sunset",
        "🌅 Golden Hour",
        "Amber skies and honeyed light",
        "sunset",
        [
            "Golden Hour Muse",
            "Amber Reverie",
            "Dusk Sovereign",
            "Saffron Aurelia",
            "Horizon Noir",
            "Afterglow Empress",
            "Marigold Monarch",
            "Twilight Opulence",
            "Sundown Seraphine",
            "Copper Dynasty",
        ],
    ),
    (
        "romance",
        "💞 Romance Royale",
        "Love letters written in gold",
        "romance",
        [
            "Beloved Aurelia",
            "Amour Noir",
            "Valentine Sovereign",
            "Eternal Heartstring",
            "Rosebud Reverie",
            "Sweetheart Royale",
            "Devotion Muse",
            "Cupid Empress",
            "Lovelace Dynasty",
            "Forever Seraphine",
        ],
    ),
    (
        "swan",
        "🦢 Swan Elegance",
        "Porcelain, silk and quiet grace",
        "swan",
        [
            "Swan Aurelia",
            "Ballerina Noir",
            "Opaline Swan",
            "Ivory Sovereign",
            "Porcelain Muse",
            "Silk Empress",
            "Pristine Reverie",
            "Alabaster Duchess",
            "Crystal Seraphine",
            "Moonlit Cygnet",
        ],
    ),
    (
        "warrior",
        "⚔️ Warrior Legacy",
        "Honour, steel and unbroken will",
        "warrior",
        [
            "Spartan Dominion",
            "Valkyrie Aurelius",
            "Samurai Sovereign",
            "Gladiator Noir",
            "Paladin Reverie",
            "Crusader Royale",
            "Templar Monarch",
            "Centurion Vesper",
            "Viking Dynasty",
            "Warlord Aurelia",
        ],
    ),
    (
        "cute",
        "🧸 Cute Symbols",
        "Soft names where words turn into symbols",
        "cute",
        [
            "Moon Angel", "Star Butterfly", "Crown Heart", "Rose Cloud",
            "Swan Princess", "Lotus Moon", "Strawberry Moon", "Cherry Angel",
            "Bunny Star", "Magic Heart",
        ],
    ),
]


def _font_step(count: int) -> int:
    step = 7
    while gcd(step, count) != 1:
        step += 1
    return step


def _build_designs() -> list[tuple[str, str, str]]:
    """Give every name its own font and frame (no two designs repeat)."""
    step = _font_step(len(NAME_FONTS))
    designs = []
    seen_pairs = set()
    seen_text = set()
    position = 0
    for key, _title, _tagline, theme_key, names in CATEGORIES:
        frames = THEMES[theme_key]["frames"]
        for index, name in enumerate(names):
            prefix, suffix = frames[index % len(frames)]
            font_index = (position * step) % len(NAME_FONTS)
            while True:
                pair = (font_index, prefix, suffix)
                shown = symbolize_name(name) if key == "cute" else name
                text = (
                    f"{prefix}{stylize_name(shown, NAME_FONTS[font_index][1])}{suffix}"
                )
                if pair not in seen_pairs and text not in seen_text:
                    break
                font_index = (font_index + 1) % len(NAME_FONTS)
            seen_pairs.add(pair)
            seen_text.add(text)
            designs.append((key, name, text))
            position += 1
    return designs


NAME_DESIGNS = _build_designs()
NICKNAMES = [name for _, name, _ in NAME_DESIGNS]


def category_index(key: str) -> int:
    for index, category in enumerate(CATEGORIES):
        if category[0] == key:
            return index
    raise KeyError(key)


def get_category(index: int) -> tuple[str, str, str, list[tuple[str, str]]]:
    """Return (key, title, tagline, [(plain name, designed name), ...])."""
    key, title, tagline, _theme, _names = CATEGORIES[index]
    entries = [(name, text) for cat, name, text in NAME_DESIGNS if cat == key]
    return key, title, tagline, entries
