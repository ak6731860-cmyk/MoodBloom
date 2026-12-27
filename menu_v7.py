"""Command-menu entries and help text for the V7 feature set (one place to edit)."""

PRIVATE_EXTRA = [
    ("wallet", "Your coins & wallet"),
    ("checkin", "Daily check-in bonus"),
    ("spin", "Free daily lucky spin"),
    ("shop", "Shop: titles, card themes, boosts"),
    ("pet", "Your virtual pet"),
    ("badges", "Your badges"),
    ("invite", "Invite friends, earn coins"),
    ("wordle", "Play Wordle"),
    ("askme", "Get your anonymous Q&A link"),
    ("admirer", "Send a secret admirer message"),
    ("dailymsgs", "Daily messages ON/OFF"),
    ("thought", "Thought of the day"),
    ("weekly", "Your weekly mood report card"),
    ("calm", "Feeling low? Breathing, quotes, help"),
    ("habit", "Water / sleep / exercise tracker"),
    ("shayari", "Mood shayari"),
    ("playlist", "Mood song playlist"),
    ("persona", "Change bot's talking style"),
    ("frame", "Reply to photo: add a frame"),
    ("stickerize", "Reply to photo: make a sticker"),
]

GROUP_EXTRA = [
    ("wallet", "Your coins"),
    ("checkin", "Daily check-in bonus"),
    ("spin", "Free daily lucky spin"),
    ("flip", "Coin flip: /flip 50 heads"),
    ("slots", "Slot machine: /slots 50"),
    ("shop", "Shop"),
    ("pet", "Your virtual pet"),
    ("badges", "Your badges"),
    ("propose", "Reply to someone: propose 💞"),
    ("bff", "Reply to someone: become BFFs 🫶"),
    ("couple", "Your couple card"),
    ("match", "Reply: compatibility card"),
    ("roast", "Reply: friendly roast 🔥"),
    ("compliment", "Reply: send a compliment 💐"),
    ("wanted", "Reply: WANTED poster"),
    ("certificate", "Reply: funny certificate"),
    ("quote", "Reply: turn a message into a quote card"),
    ("kundli", "Reply: fun kundli"),
    ("tod", "Truth or Dare"),
    ("wouldyou", "Would you rather poll"),
    ("wordle", "Play Wordle together"),
    ("wordchain", "Word chain game"),
    ("guessnum", "Guess the number"),
    ("giveaway", "Admins: start a giveaway"),
    ("quest", "Monthly group quest"),
    ("challenge", "Weekly love challenge"),
    ("topgiver", "Top givers"),
    ("topreceived", "Most loved members"),
    ("streaks", "Your friend streaks"),
    ("dailymsgs", "Daily messages ON/OFF (admins)"),
    ("moodweather", "Group mood weather"),
    ("countdown", "Upcoming birthdays"),
    ("bdaycard", "Reply: birthday card"),
    ("frame", "Reply to photo: add a frame"),
    ("stickerize", "Reply to photo: make a sticker"),
    ("calm", "Mood help: breathing, quotes"),
    ("habit", "Habit tracker"),
]

HELP_V7 = (
    "\n💰 *Coins & games*\n"
    "/wallet /checkin /spin /flip /slots /shop /bag /pay /toprich /invite\n"
    "/wordle /guessnum /wordchain /endgame\n\n"
    "💞 *Love & friends* (reply karke)\n"
    "/propose /bff /couple /match /breakup /bffs /streaks\n"
    "/hug /kiss /heart ... poori list: /fun\n"
    "/topgiver /topreceived /badges /pet\n\n"
    "😄 *Fun*\n"
    "/roast /compliment /wanted /certificate /quote /kundli /tod /wouldyou /dareofday /thought /funfact\n"
    "/askme /admirer — anonymous (safe) messages\n\n"
    "🌿 *Wellness*\n"
    "/weekly /weeklyreport on|off /calm /habit /shayari /playlist /persona /moodweather\n\n"
    "🖼️ *Tools*\n"
    "/frame /stickerize (photo par reply) • /countdown /bdaycard /bdaycards on|off /festivals on|off\n\n"
    "🛡️ *Group admins*\n"
    "/antispam /linkfilter /warn /unwarn /warnlimit /addreply /giveaway /drops /setquest /dailymsgs\n"
)

GROUP_GUIDE_V7 = (
    "💰 COINS & GAMES\n"
    "• /checkin • /spin • /flip 50 • /slots 50 • /shop • /wallet\n"
    "• /wordle • /guessnum • /wordchain • /tod • /wouldyou\n\n"
    "💞 LOVE & FRIENDS (reply karke)\n"
    "• /propose • /bff • /couple • /match • /breakup\n"
    "• /topgiver • /topreceived • /streaks • /badges • /pet\n\n"
    "😄 FUN (reply karke)\n"
    "• /roast • /compliment • /wanted • /certificate • /quote • /kundli\n\n"
    "🌿 WELLNESS & TOOLS\n"
    "• /moodweather • /countdown • /bdaycard • /calm • /habit\n"
    "• /frame • /stickerize (photo par reply)\n\n"
    "🛡️ ADMIN TOOLS\n"
    "• /antispam on|off • /linkfilter on|off • /warn • /unwarn • /warnlimit\n"
    "• /addreply word | jawab • /replies • /giveaway 500 coins 10m • /drops on|off\n"
    "• /quest • /setquest 2000 • /challenge\n\n"
)
