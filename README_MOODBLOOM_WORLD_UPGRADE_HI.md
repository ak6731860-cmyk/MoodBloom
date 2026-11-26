# MoodBloom World + Experience Upgrade

## Included
- Group-only MoodBloom World with shared petals, garden XP, seeds, planting, watering, harvesting, flower collection, daily/weekly group quests and contribution ranking.
- Garden shortcut in the group dashboard and `/garden`, `/gardenon`, `/gardenoff` commands.
- Private `/character` and `/mycharacter` mood-history character card. The card is intentionally private and is not shown in group chats.
- Chat ranking shortcuts for today, week, month, all-time and personal rank. Ranking output includes message counts and share among the displayed top members.
- Morning, afternoon and night wish templates use stable recipient/day selection for less repetitive broadcasts.
- Broadcast failures no longer automatically deactivate registered users/groups; transient Telegram errors should not silently remove valid recipients.

## Safe update
1. Stop the running bot.
2. Back up your existing `.env` and `data/` directory.
3. Extract this archive and replace the source files in your existing project.
4. Keep your existing `.env` and `data/` unchanged.
5. Install dependencies from `requirements.txt` if needed and restart the bot.
6. In a group, an admin can use `/gardenon`, then `/garden`.
7. In a private chat, use `/character` to view your personal mood card.

## Notes
- MoodBloom World data is stored separately in `data/group_world.json`.
- Garden rewards are group-shared petals/XP with individual contribution tracking.
- Character cards summarize saved check-ins; they are for reflection and are not a psychological assessment.
- Message ranking depends on messages the bot can observe. Telegram privacy settings and bot permissions may affect coverage.
- Compile check passed. Garden and text utility tests passed (6 tests). Full suite could not be run in this environment because the uploaded project requires a real `.env` BOT_TOKEN and `python-telegram-bot` package; live Telegram delivery was not tested.
