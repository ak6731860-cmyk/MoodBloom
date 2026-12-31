"""Command-menu entries and help text for the V7 feature set (one place to edit)."""

PRIVATE_EXTRA = [
    ("wallet", "Your coins & wallet"),
    ("checkin", "Daily check-in bonus"),
    ("spin", "Free daily lucky spin"),
    ("shop", "Shop: badges, premium cards, boosts"),
    ("protect", "Buy coin protection (1-2 din)"),
    ("newyear", "New Year 2027 wish card 🎆"),
    ("wrapped", "Your 2026 Wrapped card"),
    ("personality", "Which character are you?"),
    ("lottery", "Daily coin lottery"),
    ("pet", "Your virtual pet"),
    ("badges", "Your badges"),
    ("invite", "Invite friends, earn coins"),
    ("wordle", "Play Wordle"),
    ("askme", "Get your anonymous Q&A link"),
    ("admirer", "Send a secret admirer message"),
    ("dailymsgs", "Daily messages ON/OFF"),
    ("thought", "Thought of the day"),
    ("calm", "Feeling low? Breathing, quotes, help"),
    ("habit", "Water / sleep / exercise tracker"),
    ("shayari", "Mood shayari"),
    ("playlist", "Mood song playlist"),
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
    ("protect", "Protect your coins 🛡️"),
    ("steal", "Reply: steal coins 🥷"),
    ("co", "Reply: see someone's coins"),
    ("bounty", "Reply: put bounty on someone 🎯"),
    ("lottery", "Daily coin lottery 🎟️"),
    ("newyear", "New Year wish card 🎆"),
    ("wrapped", "Your 2026 Wrapped"),
    ("match2027", "Reply: 2027 compatibility"),
    ("personality", "Which character are you? 🎭"),
    ("inviteboard", "New Year invite contest"),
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
    "/wallet /checkin /spin /flip /slots /shop /bag /pay /protect /steal /toprich /invite\n"
    "/wordle /guessnum /endgame\n\n"
    "💞 *Love & friends* (reply karke)\n"
    "/propose /bff /couple /match /breakup /bffs /streaks\n"
    "/hug /kiss /heart ... poori list: /fun\n"
    "/topgiver /topreceived /badges /pet\n\n"
    "😄 *Fun*\n"
    "/roast /compliment /wanted /certificate /quote /kundli /tod /wouldyou /dareofday /thought /funfact\n"
    "/askme /admirer — anonymous (safe) messages\n\n"
    "🌿 *Wellness*\n"
    "/weekcard /weeklyreport on|off /calm /habit /shayari /playlist /moodweather\n\n"
    "🖼️ *Tools*\n"
    "/frame /stickerize (photo par reply) • /countdown /bdaycard /bdaycards on|off /festivals on|off\n\n"
    "🛡️ *Group admins*\n"
    "/antispam /linkfilter /warn /unwarn /warnlimit /addreply /giveaway /drops on (default OFF) /setquest /dailymsgs\n"
)

GROUP_GUIDE_V7 = (
    "💰 COINS & GAMES\n"
    "• /checkin • /spin • /flip 50 • /slots 50 • /shop • /wallet\n"
    "• /wordle • /guessnum • /tod • /wouldyou\n\n"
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


# ---------------------------------------------------------------- the menu people actually see
# Telegram shows the full list when someone taps "/" — keep it short. Every other command
# still works when typed; /help lists them all.

PRIVATE_MENU = [
    ("start", "Open MoodBloom"),
    ("menu", "Open dashboard"),
    ("mood", "Record your mood"),
    ("daily", "Today's overview"),
    ("character", "Your Character ID card"),
    ("checkin", "Daily check-in bonus 🪙"),
    ("wallet", "Your coins"),
    ("shop", "Shop: titles & card themes"),
    ("spin", "Free daily lucky spin"),
    ("calm", "Feeling low? Get some support"),
    ("habit", "Water / sleep / exercise tracker"),
    ("reminders", "Reminder Studio"),
    ("remindme", "Quick reminder: /remindme 18:30 | text"),
    ("goals", "Daily goals"),
    ("streak", "Your streak"),
    ("weekcard", "Your weekly mood card"),
    ("pet", "Your virtual pet"),
    ("askme", "Anonymous Q&A link"),
    ("wordle", "Play Wordle"),
    ("fun", "All hug/kiss/gift commands"),
    ("settings", "Settings"),
    ("help", "Show all commands"),
]

GROUP_BASE = [
    ("group", "Group dashboard"),
    ("chatrank", "Most active members"),
    ("groupmood", "Group mood"),
    ("moodweather", "Group mood weather"),
    ("groupfun", "Group fun"),
    ("groupquestion", "Group question"),
    ("mystery", "Mystery Club"),
    ("character", "Your Character ID card"),
    ("remindme", "Remind yourself"),
    ("remindto", "Reply to someone to remind them"),
    ("reminders", "Reminder Studio"),
    ("groupbirthday", "Group birthdays"),
]

GROUP_ADMIN = [
    ("welcome", "Welcome & Goodbye Studio (admins)"),
    ("antispam", "Admins: anti-spam ON/OFF"),
    ("linkfilter", "Admins: link filter ON/OFF"),
    ("warn", "Admins: reply to warn a member"),
    ("warns", "Check warnings"),
    ("addreply", "Admins: add auto-reply"),
    ("replies", "List auto-replies"),
    ("drops", "Admins: gift drops ON/OFF"),
    ("bdaycards", "Admins: auto birthday cards"),
    ("festivals", "Admins: festival greetings"),
]

GROUP_TAIL = [
    ("grouphelp", "Group guide"),
    ("myid", "Show IDs"),
    ("help", "Show all commands"),
]
