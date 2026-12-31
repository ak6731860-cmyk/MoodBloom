# MoodBloom V6 — Owner Control + Premium Character Edition

## Pehle problem kya thi?
Purane update ne `bot.py` / `config.py` overwrite kar diya tha, isliye ye sab gayab ho gaya tha:
`/cast`, `/owner`, `/ownerstats`, `/myid`, `OWNER_ID`, `/mystery`, `/grouphelp`, `/chatrank`, `/garden`
(garden bot.py mein import hi nahi hota tha). Aur kuch bugs bhi the jo ab fix hain (neeche list hai).

## Setup (2 minute)
1. `pip install -r requirements.txt`
2. Bot ko `/myid` bhejo -> apna numeric ID milega.
3. `.env` mein likho: `OWNER_ID=<aapka id>` (co-owner: `OWNER_IDS=111,222`)
4. Bot restart karo, phir owner ko ek baar `/start` bhejna (taaki owner ka command menu set ho).
5. Group mein bot ko **admin** banao (join/leave cards 100% tab chalte hain).

## Owner commands (sirf owner)
| Command | Kaam |
|---|---|
| `/owner` | Owner panel (stats, groups, users, backup, health, ban list, cast log) |
| `/ownerstats` | Users, groups, members, messages, check-ins, reminders, uptime |
| `/cast` | Broadcast. Text: `/cast hello` · **Reply**: kisi bhi photo/video/GIF/file/voice/sticker/poll par `/cast` · **Caption**: photo/video bhejo, caption `/cast text` |
| `/groups` `/users` | Registered groups / users (pages) |
| `/backup` | `data/` ka zip DM mein |
| `/health` | Uptime, API latency, data size, jobs |
| `/ban` `/unban` `/banned` | User ko bot se block/unblock (reply ya ID) |
| `/leavegroup <id>` | Bot ko group se nikalo |
| `/myid` `/id` | Sabke liye: apna / replied user ka ID |

Cast safety: preview -> **Users / Groups / Everyone** -> 🧪 Test (sirf aapko) -> 📌 Pin option -> live progress -> 🛑 Stop. Report aur last 20 casts ka log milta hai.

## Story hata di gayi
`story_engine.py`, story buttons, `/story`, `/groupstory`, group story, content-engine ka story data aur "Story Ticket" reward — sab remove. Purani saved `stories.json` / `story_ticket` bhi auto-clean hote hain.

## Mystery Club (polish)
`/mystery` -> hub: rank, solved, points, streak, 🟢Easy/🟡Medium/🔴Hard, Browse, Top Detectives.
Poora answer text message mein, buttons sirf Ⓐ Ⓑ Ⓒ. 2 tries + 1 hint, points sirf pehli baar (farming nahi), XP bhi milta hai.
Group mein pehla sahi jawab jeetta hai; galat try sirf us user ko private toast dikhta hai.
(Maine "mystery ko bhi polish" ko "mystery rakho aur behtar banao" samjha, remove nahi kiya.)

## Reminders
- **Kisi ko bheja hua reminder**: message mein saaf likha aata hai `From: <sender naam> (@username)`, aur normal sound/vibration ke saath jata hai (`disable_notification=False`) — kabhi silent nahi.
- DM nahi ja sakta (user ne bot start nahi kiya) aur reminder group se bana tha -> bot group mein usse **@mention** karke bhej deta hai.
- Recipient ke buttons: ✅ Done · ⏰ +10 min · 🚫 Block this sender (`/unblockreminders` se undo).
- Sender ko silent "delivered" receipt milti hai.
- Naye: `/remindme 18:30 | Paani peena`, `in 30m`, `2h30m`, `6pm`, `tomorrow 9am`; group mein kisi ke message par reply karke `/remindto in 30m | Call karna`; 🔁 Daily/Weekly repeat.
- Spam se bachne ke liye ek insaan max 15 pending reminders doosron ko bhej sakta hai.
- Fix: reminder banate waqt dispatcher purana data overwrite kar deta tha (naya reminder gayab ho sakta tha); group mein reminder flow atak jata tha; custom-reminder text handler kabhi chalta hi nahi tha (study handler ke saath same group). `/cancel` ab bot ke saare setup flows cancel karta hai.

> Telegram limit: agar recipient ne **chat khud mute** ki hai to bot us mute ko override nahi kar sakta. Bot sirf notification ON ke saath bhejta hai (aur group fallback mein @mention, jo mute group mein bhi aksar alert deta hai).

## Welcome / Goodbye + Character Card
Join par welcome text + premium card (member number ke saath); leave/remove par goodbye + farewell card.
Service message **aur** chat_member update dono sunta hai, duplicate nahi bhejta.
`/welcome` studio (admin): Welcome / Goodbye / Card ON-OFF, preview, `/setwelcome`, `/setgoodbye`, `/resetwelcome`.
Placeholders: `{name} {mention} {group} {count}`. Group `/group` -> Admin ke toggles ab sach mein kaam karte hain.

## Character card
Rank ke hisaab se 6 colour themes (Rose, Aqua, Gold, Violet, Indigo, Legend), glass panels, gradient ring, level medal, XP bar, vector icons.
~1 sec mein render hota hai aur event loop block nahi karta (pehle pixel-loop ~2 sec block karta tha).
Windows/Linux/Mac fonts auto-detect; custom font chahiye to `assets/fonts/` mein `.ttf` daalo.

## Group
`/chatrank` (Today/Week/Month/All + "meri rank"), `/grouphelp`, `/garden`, group dashboard mein Chat Rank / Mystery / Garden / Welcome Studio buttons.
Group birthdays ab aaj ke din usi group mein announce hote hain. Personal birthday menu ab dusron ke birthdays nahi dikhata (privacy fix).

## Aur bugs jo fix hue
- ~53 jagah menu text mein literal `\n` dikhta tha (goals, rewards, XP, analytics, settings, garden).
- `/settings` command registered hi nahi tha.
- `/mycharacter` (mood reflection) wapas.
- Group admin toggles memory mein the aur restart par reset hote the -> ab `data/ptb_persistence.pkl` mein save.
- Duplicate `quote/motivate/random` handlers hataye.
- Command menus ab alag: private, group, aur owner ke liye owner-only list.

## Tests
`pytest` chalao: 69 tests (owner cast, welcome, mystery, reminders, UI routes, ...).

## Dhyan do
Is environment mein internet nahi tha, isliye bot asli Telegram se connect karke test nahi hua. Saare modules compile/import hue, `main()` stub PTB ke saath chali (71 commands registered) aur 69 tests pass hue. Pehli baar live chalane par `/myid`, `/owner`, `/cast` (🧪 Test), aur ek test group mein join/leave check kar lena.

---
# V6.1 — Daily OFF + Fun commands + Media counts

## Daily messages OFF
`/dailymsgs` (Morning / Afternoon / Night / Mystery alag ON/OFF + Sab OFF), `/dailyoff`, `/dailyon`.
`/notifications` menu me bhi button. Group me sirf admins. Pehle ye wishes kisi setting ko check nahi karte the — ab har send se pehle check hota hai.

## Fun commands (kisi ke message par reply karke)
/hug /kiss /heart /gift /chocolate /surprise /teddy /rose /cake /coffee /pat /cuddle /highfive /tickle /slap /punch — poori list: `/fun`
- Ye sab ab Telegram ke command menu (private + group) me dikhte hain. Menu refresh hone me thoda time lag sakta hai; Telegram app restart karo.
- /heart: random rang ka dil + roz badalne wala 💘 Pyaar meter (same jodi ko din bhar same %).
- Har receiver ka count: "ab tak kul N hearts mil chuke hain".
- slap/punch sirf mazaak wale hain; khud par ya bot par karoge to pyaara reply milta hai.
- Media order: aapka pool -> online GIF -> Telegram animated emoji sticker -> sirf text.
  Apne cute sticker/GIF add karo (owner): sticker/GIF par reply karke `/addmedia hug` (koi bhi action), saaf: `/clearmedia hug`.
  Online GIF band: `.env` me `SOCIAL_GIF_API=off`.

## /ownerstats me media counts
Total/Text/Photo/Video/GIF/Sticker/Voice/Audio/Files/Commands (aaj -> total) + top groups. Counting is update ke baad se shuru hoti hai.

---
## V7 (Batch 1) — Naye features

**Economy:** /wallet /checkin /spin /flip /slots /pay /shop /bag /toprich /invite (referral)
**Social:** /topgiver /topreceived /streaks (friend streak), "Mera bhi banao" button
**Couple/BFF:** /propose /bff /couple /bffs /unbff /match /breakup + anniversary reminder (09:00 IST)
**Badges:** /badges (21 badges, character card par tagline/theme shop se)
**Fun:** /roast /compliment /kundli /thought /funfact /truth /dare /tod /dareofday /wouldyou /wanted /certificate /quote (reply) /askme /admirer /anon
**Games:** /wordle /guessnum /wordchain /endgame
**Pet:** /pet /petname
**Group tools (admin):** /antispam (default OFF) /linkfilter /warn /unwarn /warns /warnlimit /addreply /delreply /replies /giveaway /drops (gift drops default ON) /quest /setquest /challenge

Notes:
- Sab commands Telegram menu me dikhte hain (bot start par set hote hain).
- GIF/sticker online sources (nekos.best / sticker set) test nahi ho paye; na mile to text-only chalega. Owner /addmedia se apna media add kar sakta hai.
- Word chain me koi dictionary check nahi; Wordle ki word list 629 words ki hai.
- Anti-spam/warn ke liye bot ko group admin banana zaroori hai.
- Pending (Batch 2): weekly report card, mood weather map, habit tracker, voice/photo reminders, scheduled /cast, SQLite migration, personas, festival modes, etc.

---
## V7.1 (Batch 2) — Naye features

**Wellness (wellness.py):** /weekly (mood chart card), /weeklyreport on|off (Sunday 8 PM IST auto report), /calm (breathing, quote, mini challenge, shayari, playlist), /shayari, /playlist, /habit (paani/neend/exercise, perfect day = +20 coins), /moodweather (group), /persona (Pyaari Didi / Funny Bhai / Strict Teacher). Sad/tired mood save karne par "Thoda sahara chahiye?" button aata hai.
**Extras (extras2.py):** /countdown (group birthdays), /bdaycard, /bdaycards on|off (auto card 8:30 AM, default OFF), /festivals on|off (8 AM greeting, default OFF), owner: /festival add|del|list DD-MM text, owner: /castat 21:30 text (ya kisi message par reply), /castlist, /castdel id, /frame [gold|rose|ocean|mint|night] [caption] aur /stickerize (photo par reply).

Notes:
- Festival me sirf fixed-date tyohaar built-in hain; Diwali/Holi/Eid jaise ki date har saal /festival add se daalni hogi.
- /calm koi medical help nahi hai; ye message me likha hai.
- Abhi bhi pending: SQLite migration, bot ka apna mood, caption contest, treasure hunt, Bloom Town, secret santa, antakshari.

---
## V7.2 — Safai, speed aur safety

**Hataya / badla:** /persona aur /wordchain hata diye. Command menu chhota (private 22, group 21) — baaki commands type karne par chalte hain, poori list /help me. Gift drops default OFF (/drops on se chalu). Weekly auto report ab opt-in: /weeklyreport on. Apna report kabhi bhi: /weekcard (purana /weekly V6 wala hi hai).

**Load / crash safety:**
- Main database, V4 database aur groups ab memory me rehte hain aur har 10 second me (aur bot band hote waqt) atomic tarike se disk par likhe jate hain. Pehle har message par poori file likhi jaati thi. Purani file `.bak` me bachti hai; file kharab mile to bot `.bak` se uthata hai aur kharab file `.broken_...` naam se rakh leta hai.
- 64 updates ek saath process hote hain (pehle ek-ek karke). Telegram connection pool 128.
- Flood guard: ek user 10 second me 12 se zyada updates bheje to 30 second ke liye ignore (owner exempt).
- Daily wishes/broadcast ~20 msg/sec ki speed se jate hain aur Telegram "retry after" par ruk kar dobara try karte hain.
- Backup se pehle data flush hota hai; restore ke baad cache reload hota hai.

**Improved:**
- /slots: teeno reels dikhte hain, "Phir" aur "Double" buttons, coins animation se pehle settle (crash me bet nahi khoti), ek user ke do spin ek saath nahi chalte.
- /flip: replay, double aur side badalne ke buttons.
- /askme: link + aaj ke sawal ka count, /askme off|on, "Anonymous jawab do" button, "Ek aur sawal" button, 10 minute ka time-out, roz ki limit (bhejne 8, paane 30).
- /admirer: behtar help, anonymous jawab, deliver na hone par limit wapas.
- /pet: buttons sirf pet ke malik ke liye, daily gift (coins), level-up par +20 coins, stages (Baby/Teen/Adult/Legend), /toppets.

---
## V8 — Mystery Club v2, /usage, Garden cleanup

- **Mystery Club naya:** 11 detective "case files" (case_files.py): kahani, 4 suspects (har ek ka bayan), 5 clues. Pehle 2 clues dikhte hain, baaki button se khulte hain (clue 4 = 10 coins, clue 5 = 20 coins). Kam clues me solve = zyada points. Private me 2 ilzaam, group me har banda 1 ilzaam — pehle sahi pakadne wale ko inaam. Galat ilzaam wala suspect sabke liye ❌ ho jata hai. Daily case (roz 8 PM) par +20 coins bonus aur streak. Ranks: Rookie → Sherlock. Naya case jodna ho to case_files.py me ek entry copy karo (4 suspects, 5 clues, test_mystery_engine.py structure check karta hai).
- **/usage (sirf owner):** /usage ya /usage 30 — top commands, kaunse menu commands kabhi nahi chale, top buttons, active users.
- **Garden hata diya.** Shop title "Garden King" ka naam ab "Bloom King".
- Purana garden data file: data/group_world.json — ye bekaar hai, haath se delete kar sakte ho. Purani mystery progress: data/mystery_progress.json — ye bhi ab use nahi hoti.


## V8.1
- **Mystery Club: 72 cases** (easy/medium/hard, alibi + logic puzzles). Daily case in sab me se rotate hota hai.
- **Anonymous safety (/askme, /admirer):** har anonymous message par `🚨 Report` button. Report owner ko jaati hai (message, sender ID, reporter ID) with `⛔ Blacklist sender` / `✅ Dismiss`. Reporter ke liye sender auto-block ho jaata hai.
- **Owner blacklist:** `/anonban <id>`, `/anonunban <id>`, `/anonbans`. Blacklisted user na bhej sakta hai na receive kar sakta hai (vague error milta hai).
- **Startup cleanup:** har startup par `data/group_world.json` aur `data/mystery_progress.json` delete hoti hain (bot.py `post_init`). Kaam ho jaane ke baad ye loop hata sakte ho.

## V8.2
- Mystery ab compact (short story, 1-line suspects, chhote solution).
- Mood check-in: max 3 per din (`MOOD_DAILY_LIMIT` in bot.py).
- Shop prices badhe; naye Premium badges (💎 VIP → ⚜️ Bloom Emperor) aur Premium card themes (Royal, Galaxy, Diamond).
- `/steal` (reply) + `/protect`: protection 1 din = 199, 2 din = 249 (max 2 din, active rehte dobara nahi le sakte). Steal: 45% chance, 3/din thief, 2/din victim, 30 min cooldown, fail par 150 jurmana.

## V9 (New Year pack)
- `/newyear` wish card (reply = dost ko), `/wrapped` (2026), `/match2027`, midnight wish (1 Jan 00:00 IST auto, owner: `/newyearcast [force]`).
- Limited shop items (31 Dec–7 Jan): 🎆 badge, 🎇 card theme. Invite contest: `/inviteboard`, owner `/inviteprize`.
- `/personality` (5 sawal → character card).
- Owner: `/feature off|on <cmd>`, `/features`, `/maintenance on [msg]|off`, `/reports`.
- Economy: `/co` (reply), `/bounty` (10% fee, steal par milta hai), `/lottery` (daily 21:00 draw, 10% cut), owner `/lotterydraw`.
