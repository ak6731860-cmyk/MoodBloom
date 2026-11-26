"""MoodBloom Character ID: lightweight, local behaviour scoring and image cards."""
from __future__ import annotations
import json, re, hashlib
from pathlib import Path
from io import BytesIO
from datetime import datetime, date
from collections import Counter
from threading import RLock
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "character_profiles.json"
_LOCK = RLock()

# Deliberately small, phrase-based lexicon. No message is sent to an external AI.
POSITIVE = {
    "kindness": ["thank you", "thanks", "please", "you're welcome", "welcome", "appreciate", "appreciated", "grateful", "kind", "helpful", "you helped", "good job", "well done", "proud of you", "sorry", "maaf", "shukriya", "dhanyawad", "kripya", "meherbani", "madad", "achha kiya", "bahut achha", "koi baat nahi", "khush raho", "dua", "respect", "izzat", "धन्यवाद", "शुक्रिया", "कृपया", "माफ़ कीजिए", "माफ कीजिए", "सम्मान", "इज्जत"],
    "encouragement": ["you can do it", "keep going", "never give up", "believe in yourself", "best of luck", "all the best", "good luck", "well played", "you got this", "i believe in you", "himmat", "hausla", "mehnat", "shabash", "kamyab", "keep it up", "शाबाश", "हिम्मत रखो", "बहुत खूब"],
    "friendliness": ["good morning", "good night", "good evening", "good afternoon", "how are you", "take care", "miss you", "love you", "welcome back", "hello", "hi everyone", "salaam", "namaste", "adaab", "kaise ho", "khayal rakhna", "नमस्ते", "सुप्रभात", "शुभ रात्रि", "ख्याल रखना"],
}
NEGATIVE = {
    "toxicity": ["shut up", "get lost", "idiot", "stupid", "moron", "useless", "hate you", "you are dumb", "bewakoof", "gadha", "pagal hai", "nikal yahan se", "chup kar", "teri aukaat", "bakwas insaan", "बेवकूफ", "चुप कर", "निकल यहां से", "गधा"],
}


def _load():
    try:
        if DATA.exists():
            obj = json.loads(DATA.read_text(encoding="utf-8"))
            return obj if isinstance(obj, dict) else {}
    except Exception:
        pass
    return {}


def _save(obj):
    DATA.parent.mkdir(parents=True, exist_ok=True)
    tmp = DATA.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(DATA)


def _profile(data, uid, name="Member"):
    key = str(uid)
    p = data.get(key)
    if not isinstance(p, dict):
        p = {"name": name, "xp": 0, "positive": 0, "negative": 0, "counts": {}, "events": [], "daily": {}, "created": date.today().isoformat(), "last_active": date.today().isoformat()}
        data[key] = p
    p["name"] = name or p.get("name") or "Member"
    p.setdefault("xp", 0); p.setdefault("positive", 0); p.setdefault("negative", 0)
    p.setdefault("counts", {}); p.setdefault("events", []); p.setdefault("daily", {})
    return p


def _level(xp):
    return max(1, 1 + int(max(0, xp) // 100))


def _rank(level):
    return [(1,"New Bloom"),(3,"Kind Soul"),(5,"Golden Heart"),(8,"Radiant Spirit"),(12,"Moonlit Guardian"),(18,"Bloom Legend")][-1][1] if level >= 18 else next((name for n,name in reversed([(1,"New Bloom"),(3,"Kind Soul"),(5,"Golden Heart"),(8,"Radiant Spirit"),(12,"Moonlit Guardian"),(18,"Bloom Legend")]) if level >= n),"New Bloom")


def observe_message(user_id: int, name: str, text: str):
    """Score at most one positive/negative event per message; hard daily caps."""
    if not text or len(text) > 1500:
        return None
    lowered = re.sub(r"\s+", " ", text.lower()).strip()
    if len(lowered) < 3:
        return None
    matches = []
    for category, phrases in POSITIVE.items():
        for phrase in phrases:
            if re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", lowered):
                matches.append((category, phrase, 5))
    if matches:
        category, phrase, points = matches[0]
        sentiment = "positive"
    else:
        neg = [(c, ph) for c, phrases in NEGATIVE.items() for ph in phrases if re.search(r"(?<!\w)"+re.escape(ph)+r"(?!\w)", lowered)]
        if not neg:
            return None
        category, phrase = neg[0]
        points, sentiment = -3, "negative"

    today = date.today().isoformat()
    with _LOCK:
        data = _load(); p = _profile(data, user_id, name)
        daily = p["daily"].setdefault(today, {"positive": 0, "negative": 0, "phrases": []})
        # One hit per phrase per day; caps prevent farming/spam.
        if phrase in daily.get("phrases", []):
            return None
        cap = 6 if sentiment == "positive" else 3
        if daily.get(sentiment, 0) >= cap:
            return None
        before = _level(int(p.get("xp", 0)))
        p["xp"] = max(0, int(p.get("xp", 0)) + points)
        p[sentiment] = int(p.get(sentiment, 0)) + 1
        p["counts"][category] = int(p["counts"].get(category, 0)) + 1
        daily[sentiment] = daily.get(sentiment, 0) + 1
        daily.setdefault("phrases", []).append(phrase)
        p["events"].append({"date": today, "type": sentiment, "category": category, "points": points})
        p["events"] = p["events"][-120:]
        p["last_active"] = today
        # Prune daily anti-farming records older than 14 days.
        p["daily"] = {k:v for k,v in p["daily"].items() if k >= date.fromordinal(date.today().toordinal()-14).isoformat()}
        after = _level(int(p["xp"]))
        _save(data)
    return {"sentiment": sentiment, "points": points, "before": before, "after": after, "level_change": after-before}


def get_profile(user_id: int, name="Member"):
    with _LOCK:
        data = _load(); p = _profile(data, user_id, name); _save(data)
        return json.loads(json.dumps(p))


def _font(size, bold=False):
    candidates = (["C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"] if bold else ["C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"])
    for path in candidates:
        try: return ImageFont.truetype(path, size)
        except Exception: pass
    return ImageFont.load_default()


def _wrap(draw, text, font, max_width):
    words = str(text).split(); lines=[]; line=""
    for word in words:
        trial = (line + " " + word).strip()
        if draw.textbbox((0,0), trial, font=font)[2] <= max_width: line=trial
        else:
            if line: lines.append(line)
            line=word
    if line: lines.append(line)
    return lines


def render_card(user_id: int, name="Member", avatar_bytes=None) -> BytesIO:
    p = get_profile(user_id, name)
    W,H = 1200,820
    im=Image.new("RGB",(W,H),(12,12,25)); pix=im.load()
    # smooth midnight-purple gradient
    for y in range(H):
        for x in range(W):
            glow=max(0,1-(((x-980)/850)**2+((y-30)/650)**2)**0.5)
            pix[x,y]=(int(13+25*glow),int(13+9*glow),int(31+49*glow))
    d=ImageDraw.Draw(im)
    # frame and accent
    d.rounded_rectangle((22,22,W-22,H-22),radius=34,outline=(174,111,226),width=3)
    d.rounded_rectangle((38,38,W-38,138),radius=24,fill=(35,24,58),outline=(104,71,145),width=2)
    d.text((72,58),"MOODBLOOM  /  CHARACTER DIVISION",font=_font(27,True),fill=(224,191,255))
    d.text((72,98),"PERSONAL CHARACTER IDENTITY",font=_font(17),fill=(177,164,201))
    d.text((1000,72),"MB • ID",font=_font(22,True),fill=(245,218,255))
    # avatar initials medallion
    initials="".join(x[0] for x in (name or "M").split()[:2]).upper() or "M"
    d.ellipse((72,180,330,438),fill=(67,39,91),outline=(218,162,255),width=5)
    d.ellipse((88,196,314,422),outline=(135,97,177),width=2)
    if avatar_bytes:
        try:
            import io
            avatar = Image.open(io.BytesIO(avatar_bytes)).convert("RGB").resize((210,210))
            mask = Image.new("L", (210,210), 0)
            ImageDraw.Draw(mask).ellipse((0,0,209,209), fill=255)
            im.paste(avatar, (96,204), mask)
        except Exception:
            pass
    if not avatar_bytes:
        box=d.textbbox((0,0),initials,font=_font(90,True)); d.text((201-(box[2]-box[0])/2,268-(box[3]-box[1])/2),initials,font=_font(90,True),fill=(255,231,255))
    level=_level(int(p.get('xp',0))); xp=int(p.get('xp',0)); title=_rank(level)
    d.text((380,183),(name or "Member")[:24],font=_font(43,True),fill=(255,255,255))
    d.text((382,244),title.upper(),font=_font(25,True),fill=(219,166,255))
    d.text((382,296),f"CHARACTER NO.  MB-{hashlib.sha1(str(user_id).encode()).hexdigest()[:8].upper()}",font=_font(17),fill=(173,174,202))
    d.text((382,338),f"LEVEL  {level}     •     {xp} XP",font=_font(24,True),fill=(255,222,170))
    # stat panel
    # Character traits are earned from observed phrase categories, not guessed psychology.
    counts=p.get('counts',{})
    traits=[('KINDNESS', int(counts.get('kindness',0))), ('ENCOURAGEMENT', int(counts.get('encouragement',0))), ('FRIENDLINESS', int(counts.get('friendliness',0)))]
    max_trait=max([v for _,v in traits]+[1])
    d.rounded_rectangle((72,476,1128,635),radius=22,fill=(27,25,47),outline=(89,69,120),width=2)
    d.text((105,493),"CHARACTER TRAITS  •  EARNED THROUGH CHAT",font=_font(19,True),fill=(215,187,245))
    for idx,(label,value) in enumerate(traits):
        x=105+idx*345
        d.text((x,532),label,font=_font(15,True),fill=(211,198,230))
        d.rounded_rectangle((x,561,x+280,578),radius=8,fill=(57,49,76))
        d.rounded_rectangle((x,561,x+int(280*min(1,value/max_trait)),578),radius=8,fill=(190,135,239))
        d.text((x,590),f"{value} positive signals",font=_font(15),fill=(170,222,194))
    positives=int(p.get('positive',0)); negatives=int(p.get('negative',0))
    best=max(counts, key=counts.get) if counts else "kindness"
    d.rounded_rectangle((72,651,1128,748),radius=18,fill=(22,21,40),outline=(78,65,105),width=1)
    d.text((105,669),f"Positive moments  {positives}",font=_font(21,True),fill=(139,232,190))
    d.text((470,669),f"Toxic moments  {negatives}",font=_font(21,True),fill=(255,154,166))
    d.text((105,709),f"Signature trait: {best.replace('_',' ').title()}",font=_font(17),fill=(245,230,255))
    d.text((760,709),f"Member since: {p.get('created', date.today().isoformat())}",font=_font(16),fill=(170,164,190))
    # progress to next level
    progress=xp%100; d.rounded_rectangle((380,390,1080,410),radius=10,fill=(55,48,72)); d.rounded_rectangle((380,390,380+int(700*progress/100),410),radius=10,fill=(195,133,245))
    d.text((380,421),f"NEXT LEVEL  {100-progress} XP TO GO",font=_font(15),fill=(185,173,207))
    d.text((72,780),"A living snapshot of your words and actions • Keep it kind.",font=_font(16),fill=(163,153,185))
    out=BytesIO(); im.save(out,format="PNG",optimize=True); out.seek(0); out.name="moodbloom_character_id.png"
    return out
