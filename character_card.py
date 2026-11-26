"""Private, mood-history-based MoodBloom character cards."""
from collections import Counter
from datetime import datetime
import database
import moods

ARCHETYPES = {
 "happy":("☀️ The Sunshine Bloom","You often check in with a bright, upbeat mood. Your card celebrates the positive moments you have recorded."),
 "loved":("💗 The Heartkeeper","Your check-ins often reflect warmth and connection. Your card highlights the moments you chose to record as meaningful."),
 "sad":("🌧️ The Gentle Rain","You have recorded some quieter or difficult moments too. This card recognises honesty in checking in, not a label about who you are."),
 "angry":("🔥 The Firestarter","Your check-ins include moments of strong energy. A pause and a little space can help you choose your next step."),
 "tired":("🌙 The Moon Restorer","Your check-ins show that rest and energy matter in your routine. Your card gives that space a place."),
 "okay":("🌿 The Steady Gardener","Your check-ins often sit around a steady middle. Small, consistent steps can be your signature.")
}

def build_character_card(user_id):
    history=database.get_user_history(user_id) or []
    counts=Counter(str(x.get("mood","")).lower() for x in history if isinstance(x,dict))
    valid={k:v for k,v in counts.items() if k in ARCHETYPES}
    if not valid:
        return {"has_data":False,"total":0}
    dominant=Counter(valid).most_common(1)[0][0]
    title,description=ARCHETYPES[dominant]
    total=sum(valid.values())
    recent=[str(x.get("mood","")).lower() for x in history[-7:] if isinstance(x,dict) and str(x.get("mood","")).lower() in ARCHETYPES]
    recent_mood=Counter(recent).most_common(1)[0][0] if recent else dominant
    streak=0
    try:
        import analytics
        streak=analytics.current_streak(history)
    except Exception: pass
    profile=database.get_user_profile(user_id) or {}
    level=profile.get("level",1)
    try: level=int(level)
    except Exception: level=1
    traits={
      "Consistency":"Regular check-ins build a clearer picture." if total>=10 else "A few more check-ins will make this card more personal.",
      "Self-awareness":"You make space to notice how you feel.",
      "Balance":"Every mood is welcome here; no mood is a score of your worth."
    }
    return {
      "has_data":True,"title":title,"description":description,"dominant":dominant,
      "total":total,"recent_mood":recent_mood,"recent_count":len(recent),
      "streak":streak,"level":level,"counts":valid,"traits":traits,
      "updated":datetime.now().strftime("%d %b %Y")
    }

def format_card(card,user_name="Bloom"):
    try:
        from telegram.helpers import escape_markdown
        user_name = escape_markdown(str(user_name), version=1)
    except Exception:
        user_name = str(user_name).replace("_","\\_").replace("*","\\*").replace("[","\\[")
    if not card.get("has_data"):
        return ("🌸 *Your Mood Character Card*\n\n"
                "Your story is just beginning. Record a few mood check-ins and come back to discover your Bloom character.\n\n"
                "Use /mood to start.")
    counts=card["counts"]
    total=max(1,card["total"])
    bars=[]
    for key in ("happy","loved","okay","tired","sad","angry"):
        n=counts.get(key,0)
        if n:
            bars.append(f"{moods.MOODS[key]['emoji']} {moods.MOODS[key]['name']}: {n} ({round(n*100/total)}%)")
    traits="\n".join(f"• {k}: {v}" for k,v in card["traits"].items())
    return (
      f"🌸 *MOODBLOOM CHARACTER CARD*\n"
      f"👤 {user_name}\n\n"
      f"*{card['title']}*\n{card['description']}\n\n"
      f"✨ *Your check-in snapshot*\n"
      f"• Total check-ins: {card['total']}\n"
      f"• Recent mood: {moods.MOODS[card['recent_mood']]['emoji']} {moods.MOODS[card['recent_mood']]['name']}\n"
      f"• Current streak: {card['streak']} days\n"
      f"• MoodBloom level: {card['level']}\n\n"
      f"📊 *Mood mix*\n"+"\n".join(bars)+"\n\n"
      f"🌱 *Your Bloom notes*\n{traits}\n\n"
      f"_{card['updated']} · Based on your saved check-ins_\n"
      "💗 This is a fun reflection card, not a psychological assessment."
    )
