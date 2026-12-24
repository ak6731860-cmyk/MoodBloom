"""Telegram handlers for MoodBloom World."""
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import CommandHandler, CallbackQueryHandler, ContextTypes
import garden_engine as world

def _menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🌱 Plant",callback_data="garden|plant"),InlineKeyboardButton("💧 Water",callback_data="garden|water")],
        [InlineKeyboardButton("🌸 Harvest",callback_data="garden|harvest"),InlineKeyboardButton("📜 Daily Quests",callback_data="garden|quests")],
        [InlineKeyboardButton("🗓️ Weekly Quest",callback_data="garden|weekly")],
        [InlineKeyboardButton("💎 Collection",callback_data="garden|collection"),InlineKeyboardButton("🏆 Garden Rank",callback_data="garden|rank")],
        [InlineKeyboardButton("🔄 Refresh",callback_data="garden|home")]
    ])

def _is_group(update):
    return bool(update.effective_chat and update.effective_chat.type in ("group","supergroup"))

def _name(update):
    u=update.effective_user
    return (u.first_name or u.username or "Gardener") if u else "Gardener"

def _dashboard(chat_id,title):
    s=world.snapshot(chat_id,title)
    pct=min(100,int(s["xp"]*100/max(1,s["next_xp"])))
    lines=[
        "🌙 *MOODBLOOM WORLD*",
        f"🌸 *{s['title']} Garden*",
        "",
        ("⏸️ Garden status: *Paused by admin*" if not s.get("enabled", True) else "🌱 Garden status: *Blooming*"),
        f"✨ Garden Level: *{s['level']}*",
        f"⭐ XP: *{s['xp']}/{s['next_xp']}* ({pct}%)",
        f"🌷 Shared Petals: *{s['petals']}*",
        f"🌼 Flowers collected: *{s['flowers']}*",
        f"🌱 Growing plants: *{s['plants']}*",
        f"🧚 Gardeners: *{s['members']}*",
        "",
        "Every member can help this garden bloom. Choose an action below."
    ]
    return "\n".join(lines)

async def garden_command(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not _is_group(update):
        await update.effective_message.reply_text("🌙 MoodBloom World is a group-only feature. Add me to a group and use /garden there.")
        return
    await update.effective_message.reply_text(_dashboard(update.effective_chat.id,update.effective_chat.title),reply_markup=_menu(),parse_mode="Markdown")

async def garden_callback(update:Update,context:ContextTypes.DEFAULT_TYPE):
    q=update.callback_query
    await q.answer()
    if not _is_group(update):
        return
    chat=update.effective_chat; uid=update.effective_user.id; name=_name(update)
    parts=(q.data or "").split("|")
    action=parts[1] if len(parts)>1 else "home"
    title=chat.title or "Your Group"
    if action=="home":
        text=_dashboard(chat.id,title)
    elif action=="plant":
        rows=[]
        for key,seed in world.SEEDS.items():
            rows.append([InlineKeyboardButton(f"{seed['emoji']} {seed['name']} · {seed['cost']} petals",callback_data=f"garden|plantseed|{key}")])
        rows.append([InlineKeyboardButton("⬅️ Garden",callback_data="garden|home")])
        await q.edit_message_text("🌱 *Choose a seed*\n\nSeeds use the group's shared petals. Every planted seed helps the garden grow.",reply_markup=InlineKeyboardMarkup(rows),parse_mode="Markdown"); return
    elif action=="plantseed" and len(parts)>2:
        # callback format is garden|plantseed|seed
        key=parts[2] if len(parts)>2 else ""
        result=world.plant(chat.id,uid,name,key,title)
        if result.get("ok"): world.record_quest_progress(chat.id,"plant",title)
        text=("🌱 Seed planted successfully!\n" f"{result['plant']['emoji']} {result['plant']['seed_name']} is growing. Check back in a little while.\n🌷 Shared petals: {result['balance']}" if result.get("ok") else "⚠️ "+result.get("error","Could not plant seed."))
    elif action=="water":
        result=world.water(chat.id,uid,name,title=title)
        if result.get("ok"): world.record_quest_progress(chat.id,"water",title)
        text=("💧 You watered the garden. Every little effort helps it bloom!\n🌷 Shared petals: "+str(result["petals"]) if result.get("ok") else "⚠️ "+result.get("error","Could not water."))
    elif action=="harvest":
        result=world.harvest(chat.id,uid,name,title=title)
        if result.get("ok"): world.record_quest_progress(chat.id,"harvest",title)
        text=(f"🌸 *Flower discovered!*\n\n{result['emoji']} *{result['flower']}*\nRarity: *{result['rarity']}*\n🌷 Shared petals: {result['petals']}" if result.get("ok") else "⚠️ "+result.get("error","Could not harvest."))
    elif action=="quests":
        qdata=world.quest_status(chat.id,title)
        p=qdata["progress"]; t=qdata["targets"]
        text=("📜 *Today's Group Quests*\n\n"
              f"💧 Water: {p['water']}/{t['water']}\n"
              f"🌱 Plant: {p['plant']}/{t['plant']}\n"
              f"🌸 Harvest: {p['harvest']}/{t['harvest']}\n\n"
              + ("🎁 Reward claimed." if qdata["claimed"] else "Complete all three goals to unlock the group reward."))
    elif action=="claim":
        result=world.claim_quest(chat.id,uid,name,title)
        text=("🎁 *Group quest reward claimed!*\\n40 petals and 60 XP have been added to the shared garden." if result.get("ok") else "⚠️ "+result.get("error","Reward unavailable."))
    elif action=="weekly":
        qdata=world.weekly_quest_status(chat.id,title)
        p=qdata["progress"]; t=qdata["targets"]
        text=("🗓️ *Weekly Garden Quest*\\n\\n"
              f"💧 Water: {p['water']}/{t['water']}\\n"
              f"🌱 Plant: {p['plant']}/{t['plant']}\\n"
              f"🌸 Harvest: {p['harvest']}/{t['harvest']}\\n\\n"
              + ("🎁 Weekly reward claimed." if qdata["claimed"] else "Complete all objectives this week to unlock 120 petals + 180 XP."))
    elif action=="claimweekly":
        result=world.claim_weekly_quest(chat.id,uid,name,title)
        text=("🏆 *Weekly reward claimed!*\\n120 petals and 180 XP added to the shared garden." if result.get("ok") else "⚠️ "+result.get("error","Reward unavailable."))
    elif action=="collection":
        items=world.collection(chat.id,title)
        text="💎 *Garden Collection*\n\n"+("\n".join(f"• {k.replace(':',' — ')} × {v}" for k,v in sorted(items.items())) if items else "No flowers collected yet. Plant a seed and return when it is ready.")
    elif action=="rank":
        top=world.leaderboard(chat.id,title)
        text="🏆 *Top Gardeners*\n\n"+("\n".join(f"{i}. {m.get('name','Gardener')} — {m.get('contribution',0)} contribution" for i,(_,m) in enumerate(top,1)) if top else "No contributions yet.")
    else:
        text="🌙 Garden action not recognised."
    markup = _menu()
    if action == "quests":
        qdata = world.quest_status(chat.id,title)
        if not qdata.get("claimed") and all(qdata["progress"].get(k,0) >= qdata["targets"].get(k,0) for k in qdata["targets"]):
            markup = InlineKeyboardMarkup([[InlineKeyboardButton("🎁 Claim group reward",callback_data="garden|claim")],[InlineKeyboardButton("⬅️ Garden",callback_data="garden|home")]])
    elif action == "weekly":
        qdata = world.weekly_quest_status(chat.id,title)
        if not qdata.get("claimed") and all(qdata["progress"].get(k,0) >= qdata["targets"].get(k,0) for k in qdata["targets"]):
            markup = InlineKeyboardMarkup([[InlineKeyboardButton("🏆 Claim weekly reward",callback_data="garden|claimweekly")],[InlineKeyboardButton("⬅️ Garden",callback_data="garden|home")]])
    try:
        await q.edit_message_text(text,reply_markup=markup,parse_mode="Markdown")
    except Exception:
        await q.message.reply_text(text,reply_markup=_menu(),parse_mode="Markdown")

async def garden_on(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not _is_group(update): return
    member=await context.bot.get_chat_member(update.effective_chat.id,update.effective_user.id)
    if member.status not in ("administrator","creator"):
        await update.effective_message.reply_text("Only group admins can enable the garden."); return
    world.toggle(update.effective_chat.id,True,update.effective_chat.title)
    await garden_command(update,context)

async def garden_off(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not _is_group(update): return
    member=await context.bot.get_chat_member(update.effective_chat.id,update.effective_user.id)
    if member.status not in ("administrator","creator"):
        await update.effective_message.reply_text("Only group admins can pause the garden."); return
    world.toggle(update.effective_chat.id,False,update.effective_chat.title)
    await update.effective_message.reply_text("🌙 This group's garden has been paused. An admin can use /gardenon to reopen it.")

def register_handlers(app):
    app.add_handler(CommandHandler("garden",garden_command))
    app.add_handler(CommandHandler("gardenon",garden_on))
    app.add_handler(CommandHandler("gardenoff",garden_off))
    app.add_handler(CallbackQueryHandler(garden_callback,pattern=r"^garden\|"))
