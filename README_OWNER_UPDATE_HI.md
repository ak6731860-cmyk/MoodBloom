# MoodBloom — Owner + Daily OFF + Social update

## Install (pehle .env set karo)
1. Bot stop karo, is ZIP ki files apne project me copy/replace karo (apna `data/` folder mat badalna).
2. `.env` me apna numeric ID likho: `OWNER_ID=123456789` (ID pata nahi? bot ko `/id` bhejo). Kai owner: `OWNER_ID=111,222`
3. Bot restart karo.

## Owner commands (sirf OWNER_ID wale)
- `/ownerstats` — users, groups, aaj/7 din active, photo/video/GIF/sticker/message counts, top groups
  (media counts is update ke baad se ginne shuru hote hain; purana data recover nahi ho sakta)
- `/cast` — kisi bhi message par reply karke `/cast`, `/cast users`, `/cast groups` (text, photo, video, GIF, sticker, file sab).
  Seedha text: `/cast all Happy New Year!` — pehle preview aata hai, phir ✅ Send. Ant me sent/failed report.
- `/block`, `/unblock`, `/blocked` — user ban (ID ya reply se)
- `/maintenance on|off` — bot sabke liye pause
- `/getdb` — data ka ZIP backup (private chat)
- `/ownerhelp` — list;  `/id` — sabke liye (user/chat/reply ID)
- Koi error aaye to owner ko DM alert aata hai.

## Daily messages OFF
- `/dailymsgs` (ya /wishes) — Morning / Afternoon / Night / Mystery ke alag ON/OFF + "Sab OFF".
- `/dailyoff` , `/dailyon` — ek command me sab band/chalu.
- /notifications menu me bhi "Daily messages ON/OFF" button hai. Group me sirf admins.
- Pehle ye wishes kisi setting ko check hi nahi karte the, isliye band nahi hote the. Ab har send se pehle check hota hai.

## Reminders
- Fix: do text-handlers ek hi group me the (ek chal hi nahi raha tha) — alag kiye.
- Fix: reminder bhejte waqt naya bana reminder overwrite ho sakta tha — ab safe merge.
- Naya: repeat (roz / har hafte / har mahine), aur reminder aane par Snooze (10 min / 1 ghanta / kal) + Done buttons.

## /hug /kiss /gift /chocolate /surprise /heart
Kisi ke message par reply karke command do. Bot "A ne B ko ..." likhta hai (real mention ke saath) + sticker/GIF.
Media ka order: (1) aapka pool → (2) online GIF (hug/kiss/heart) → (3) Telegram ke animated emoji stickers → (4) sirf text.
Apni pasand ke cute sticker/GIF add karne ke liye (owner): sticker/GIF par reply karke `/addmedia hug` (hug|kiss|gift|chocolate|surprise|heart). Saaf: `/clearmedia hug`.
Online GIF band karna ho: `.env` me `SOCIAL_GIF_API=off`.
