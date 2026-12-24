"""MoodBloom Character ID: local behaviour scoring + premium glass identity card."""
from __future__ import annotations
import json, re, hashlib, unicodedata, os
from pathlib import Path
from io import BytesIO
from datetime import date
from threading import RLock
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "character_profiles.json"
_LOCK = RLock()

POSITIVE = {
    "kindness": ["thank you", "thanks", "please", "you're welcome", "welcome", "appreciate", "appreciated", "grateful", "kind", "helpful", "you helped", "good job", "well done", "proud of you", "sorry", "maaf", "shukriya", "dhanyawad", "kripya", "meherbani", "madad", "achha kiya", "bahut achha", "koi baat nahi", "khush raho", "dua", "respect", "izzat", "धन्यवाद", "शुक्रिया", "कृपया", "माफ़ कीजिए", "माफ कीजिए", "सम्मान", "इज्जत"],
    "encouragement": ["you can do it", "keep going", "never give up", "believe in yourself", "best of luck", "all the best", "good luck", "well played", "you got this", "i believe in you", "himmat", "hausla", "mehnat", "shabash", "kamyab", "keep it up", "शाबाश", "हिम्मत रखो", "बहुत खूब"],
    "friendliness": ["good morning", "good night", "good evening", "good afternoon", "how are you", "take care", "miss you", "love you", "welcome back", "hello", "hi everyone", "salaam", "namaste", "adaab", "kaise ho", "khayal rakhna", "नमस्ते", "सुप्रभात", "शुभ रात्रि", "ख्याल रखना"],
}
NEGATIVE = {"toxicity": ["shut up", "get lost", "idiot", "stupid", "moron", "useless", "hate you", "you are dumb", "bewakoof", "gadha", "pagal hai", "nikal yahan se", "chup kar", "teri aukaat", "bakwas insaan", "बेवकूफ", "चुप कर", "निकल यहां से", "गधा"]}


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
    key = str(uid); p = data.get(key)
    if not isinstance(p, dict):
        p = {"name": name, "xp": 0, "positive": 0, "negative": 0, "counts": {}, "events": [], "daily": {}, "created": date.today().isoformat(), "last_active": date.today().isoformat()}
        data[key] = p
    # Keep Telegram's original full_name exactly; do not strip decorative Unicode.
    if name and (str(name) != "Member" or not p.get("name")):
        p["name"] = str(name).replace("\r", " ").replace("\n", " ")[:96]
    p.setdefault("xp", 0); p.setdefault("positive", 0); p.setdefault("negative", 0)
    p.setdefault("counts", {}); p.setdefault("events", []); p.setdefault("daily", {})
    return p


def _level(xp): return max(1, 1 + int(max(0, xp) // 100))


def _rank(level):
    ranks = [(1,"New Bloom"),(3,"Kind Soul"),(5,"Golden Heart"),(8,"Radiant Spirit"),(12,"Moonlit Guardian"),(18,"Bloom Legend")]
    return next((name for n,name in reversed(ranks) if level >= n), "New Bloom")


def observe_message(user_id: int, name: str, text: str):
    """Score at most one positive/negative event per message; hard daily caps."""
    if not text or len(text) > 1500: return None
    lowered = re.sub(r"\s+", " ", text.lower()).strip()
    if len(lowered) < 3: return None
    matches = [(cat, phrase, 5) for cat, phrases in POSITIVE.items() for phrase in phrases
               if re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", lowered)]
    if matches:
        category, phrase, points = matches[0]; sentiment = "positive"
    else:
        neg = [(cat, ph) for cat, phrases in NEGATIVE.items() for ph in phrases
               if re.search(r"(?<!\w)" + re.escape(ph) + r"(?!\w)", lowered)]
        if not neg: return None
        category, phrase = neg[0]; points, sentiment = -3, "negative"
    today = date.today().isoformat()
    with _LOCK:
        data = _load(); p = _profile(data, user_id, name)
        daily = p["daily"].setdefault(today, {"positive": 0, "negative": 0, "phrases": []})
        if phrase in daily.get("phrases", []): return None
        cap = 6 if sentiment == "positive" else 3
        if daily.get(sentiment, 0) >= cap: return None
        before = _level(int(p.get("xp", 0)))
        p["xp"] = max(0, int(p.get("xp", 0)) + points)
        p[sentiment] = int(p.get(sentiment, 0)) + 1
        p["counts"][category] = int(p["counts"].get(category, 0)) + 1
        daily[sentiment] = daily.get(sentiment, 0) + 1; daily.setdefault("phrases", []).append(phrase)
        p["events"].append({"date": today, "type": sentiment, "category": category, "points": points})
        p["events"] = p["events"][-120:]; p["last_active"] = today
        cutoff = date.fromordinal(date.today().toordinal()-14).isoformat()
        p["daily"] = {k:v for k,v in p["daily"].items() if k >= cutoff}
        after = _level(int(p["xp"])); _save(data)
    return {"sentiment": sentiment, "points": points, "before": before, "after": after, "level_change": after-before}


def get_profile(user_id: int, name="Member"):
    with _LOCK:
        data = _load(); p = _profile(data, user_id, name); _save(data)
        return json.loads(json.dumps(p, ensure_ascii=False))


_FONT_CACHE = {}
def _font(size, bold=False):
    candidates = ([
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf"] if bold else [
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arial.ttf"])
    for path in candidates:
        try:
            key=(path,size)
            if key not in _FONT_CACHE: _FONT_CACHE[key]=ImageFont.truetype(path,size)
            return _FONT_CACHE[key]
        except Exception: pass
    return ImageFont.load_default()


def _fit_font(draw, text, max_width, start=48, minimum=16, bold=True):
    for size in range(start, minimum-1, -1):
        f=_font(size,bold)
        if draw.textbbox((0,0), text, font=f)[2] <= max_width: return f
    return _font(minimum,bold)


def _glass_panel(im, rect, radius=28, tint=(105,75,145,52), border=(225,194,255,105), blur=14):
    x1,y1,x2,y2=rect
    # Subtle shadow + translucent glass surface with a blurred highlight.
    shadow=Image.new("RGBA",im.size,(0,0,0,0)); sd=ImageDraw.Draw(shadow)
    sd.rounded_rectangle((x1,y1+8,x2,y2+8),radius=radius,fill=(0,0,0,85))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(blur)))
    layer=Image.new("RGBA",im.size,(0,0,0,0)); ld=ImageDraw.Draw(layer)
    ld.rounded_rectangle(rect,radius=radius,fill=tint,outline=border,width=2)
    ld.line((x1+radius,y1+2,x2-radius,y1+2),fill=(255,255,255,85),width=2)
    im.alpha_composite(layer)


def _draw_gradient_border(im, rect, radius=42, width=5):
    x1,y1,x2,y2=rect; w,h=im.size
    grad=Image.new("RGBA",(w,h),(0,0,0,0)); gp=grad.load()
    stops=[(0,(255,194,238)),(.34,(169,133,255)),(.68,(110,225,239)),(1,(255,211,159))]
    for y in range(y1,y2+1):
        t=(y-y1)/max(1,y2-y1); i=min(2,int(t*3)); f=t*3-i
        c=tuple(int(stops[i][1][k]*(1-f)+stops[i+1][1][k]*f) for k in range(3))
        for x in range(x1,x2+1): gp[x,y]=(*c,245)
    mask=Image.new("L",(w,h),0); md=ImageDraw.Draw(mask)
    md.rounded_rectangle(rect,radius=radius,outline=255,width=width)
    glow=Image.new("RGBA",(w,h),(210,145,255,0)); glow.putalpha(mask.filter(ImageFilter.GaussianBlur(12)))
    im.alpha_composite(glow)
    grad.putalpha(mask); im.alpha_composite(grad)


def _name_font_for_char(char, size):
    # Telegram display names often use Mathematical Alphanumeric, symbol and dingbat blocks.
    cp=ord(char)
    if 0x1D400 <= cp <= 0x1D7FF:
        paths=["/usr/share/fonts/truetype/noto/NotoSansMath-Regular.ttf", "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"]
    elif (0x2000 <= cp <= 0x2BFF) or (0x2600 <= cp <= 0x27FF) or (0x1F000 <= cp <= 0x1FAFF):
        paths=["/usr/share/fonts/truetype/noto/NotoSansSymbols2-Regular.ttf", "/usr/share/fonts/truetype/noto/NotoSansSymbols-Regular.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    else:
        paths=["/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for path in paths:
        try:
            key=(path,size)
            if key not in _FONT_CACHE: _FONT_CACHE[key]=ImageFont.truetype(path,size)
            return _FONT_CACHE[key]
        except Exception: pass
    return _font(size,True)


def _draw_unicode_name(draw, value, x, y, size):
    # Draw grapheme clusters with fallback fonts; never transliterate or strip user decorations.
    try:
        import regex as _regex
        clusters=_regex.findall(r"\X", value)
    except Exception:
        clusters=list(value)
    cursor=x
    palette=[(255,218,143,255),(255,151,198,255),(190,160,255,255),(126,226,238,255),(187,244,205,255)]
    for idx, cluster in enumerate(clusters):
        visible=[c for c in cluster if c not in ("\u200d", "\ufe0f")]
        if not visible:
            continue
        char=visible[0]
        font=_name_font_for_char(char,size)
        draw.text((cursor,y),cluster,font=font,fill=palette[idx % len(palette)],stroke_width=1,stroke_fill=(25,18,48,230))
        try: cursor += max(2,draw.textlength(cluster,font=font))
        except Exception: cursor += max(2,draw.textbbox((0,0),cluster,font=font)[2])
    return cursor-x


def _draw_name(draw, name, x, y, max_width):
    # Keep the exact Telegram name, including decorative alphabets and mixed symbols.
    value=str(name or "Member").replace("\r"," ").replace("\n"," ")
    value=" ".join(value.split()) or "Member"
    for size in range(48,16,-1):
        try:
            import regex as _regex
            clusters=_regex.findall(r"\X", value)
        except Exception:
            clusters=list(value)
        width=0
        for cluster in clusters:
            c=next((z for z in cluster if z not in ("\u200d","\ufe0f")), " ")
            f=_name_font_for_char(c,size)
            try: width += draw.textlength(cluster,font=f)
            except Exception: width += draw.textbbox((0,0),cluster,font=f)[2]
        if width <= max_width:
            _draw_unicode_name(draw,value,x,y,size)
            return value
    _draw_unicode_name(draw,value,x,y,17)
    return value


def _serif(size, bold=False):
    paths = (["/usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"] if bold else
             ["/usr/share/fonts/truetype/noto/NotoSerif-Regular.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"])
    for path in paths:
        try:
            key=(path,size)
            if key not in _FONT_CACHE: _FONT_CACHE[key]=ImageFont.truetype(path,size)
            return _FONT_CACHE[key]
        except Exception: pass
    return _font(size,bold)


def _accent_bar(draw, x, y, width, height, amount, colors):
    draw.rounded_rectangle((x,y,x+width,y+height),radius=height//2,fill=(40,38,68,235))
    fill_w=int(width*max(0,min(1,amount)))
    if fill_w <= 0: return
    for xx in range(fill_w):
        t=xx/max(1,fill_w-1); seg=min(len(colors)-2,int(t*(len(colors)-1))); f=t*(len(colors)-1)-seg
        c=tuple(int(colors[seg][i]*(1-f)+colors[seg+1][i]*f) for i in range(3))
        draw.line((x+xx,y+2,x+xx,y+height-2),fill=(*c,255),width=1)
    # glossy top reflection
    draw.line((x+height//2,y+3,x+fill_w-height//2,y+3),fill=(255,255,255,95),width=2)


def render_card(user_id: int, name="Member", avatar_bytes=None) -> BytesIO:
    p=get_profile(user_id,name); W,H=1400,940
    im=Image.new("RGBA",(W,H),(8,8,22,255)); px=im.load()
    # Aurora spectrum base: midnight blue, violet, teal and rose.
    for y in range(H):
        for x in range(W):
            a=max(0,1-(((x-1160)/760)**2+((y-100)/620)**2)**.5)
            b=max(0,1-(((x-120)/700)**2+((y-820)/560)**2)**.5)
            c=max(0,1-(((x-720)/900)**2+((y-500)/700)**2)**.5)
            px[x,y]=(int(7+27*a+25*b+7*c),int(9+17*a+8*b+15*c),int(25+58*a+42*b+37*c),255)
    glow=Image.new("RGBA",(W,H),(0,0,0,0)); gd=ImageDraw.Draw(glow)
    gd.ellipse((780,-210,1510,510),fill=(155,94,255,76)); gd.ellipse((-250,490,530,1250),fill=(255,72,169,62))
    gd.ellipse((470,250,1120,880),fill=(55,218,218,32)); gd.ellipse((950,520,1540,1080),fill=(255,177,94,35))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(100)))
    _glass_panel(im,(28,28,W-28,H-28),radius=48,tint=(17,18,46,76),border=(235,215,255,125),blur=20)
    _draw_gradient_border(im,(20,20,W-20,H-20),radius=52,width=6)
    d=ImageDraw.Draw(im)
    # Multi-tone header with refined serif wordmark.
    _glass_panel(im,(58,58,W-58,174),radius=30,tint=(83,68,139,92),border=(255,220,246,145),blur=12)
    d=ImageDraw.Draw(im)
    d.text((98,76),"MOODBLOOM",font=_serif(35,True),fill=(255,225,244),stroke_width=1,stroke_fill=(86,50,122))
    d.text((100,124),"✦  THE CHARACTER ATELIER   /   DIGITAL IDENTITY",font=_font(17,True),fill=(196,225,241))
    d.text((1110,99),"MB  ✧  ID",font=_serif(25,True),fill=(255,211,167))
    # Avatar with layered spectrum rings and a soft halo.
    halo=Image.new("RGBA",im.size,(0,0,0,0)); hd=ImageDraw.Draw(halo)
    hd.ellipse((72,202,408,538),outline=(255,117,205,110),width=22)
    im.alpha_composite(halo.filter(ImageFilter.GaussianBlur(18)))
    d=ImageDraw.Draw(im)
    d.ellipse((88,218,392,522),fill=(38,31,73,245),outline=(255,220,246,245),width=5)
    d.ellipse((101,231,379,509),outline=(111,229,235,235),width=4)
    d.arc((77,207,403,533),start=205,end=330,fill=(255,188,119,255),width=8)
    d.arc((77,207,403,533),start=25,end=145,fill=(177,145,255,255),width=7)
    initials="".join(next((ch for ch in part if ch.isalnum()), "") for part in str(name or "M").split()[:2]).upper() or "M"
    if avatar_bytes:
        try:
            avatar=Image.open(BytesIO(avatar_bytes)).convert("RGB").resize((246,246),Image.Resampling.LANCZOS)
            mask=Image.new("L",(246,246),0); ImageDraw.Draw(mask).ellipse((0,0,245,245),fill=255)
            im.paste(avatar,(117,247),mask); d=ImageDraw.Draw(im)
            d.ellipse((117,247,363,493),outline=(255,255,255,220),width=4)
        except Exception: avatar_bytes=None
    if not avatar_bytes:
        f=_serif(94,True); bb=d.textbbox((0,0),initials,font=f)
        d.text((240-(bb[2]-bb[0])/2,370-(bb[3]-bb[1])/2),initials,font=f,fill=(255,231,247),stroke_width=2,stroke_fill=(126,85,190))
    # Name: preserve exact Unicode while using a jewel-tone letter treatment.
    _draw_name(d,name,450,220,850)
    level=_level(int(p.get("xp",0))); xp=int(p.get("xp",0)); title=_rank(level)
    d.text((454,292),title.upper(),font=_serif(27,True),fill=(255,190,221))
    d.text((454,341),f"CHARACTER NO.  MB-{hashlib.sha1(str(user_id).encode()).hexdigest()[:8].upper()}",font=_font(18,True),fill=(179,218,232))
    d.text((454,394),f"LEVEL  {level}     •     {xp} BLOOM XP",font=_serif(28,True),fill=(255,218,153))
    _glass_panel(im,(445,450,1285,526),radius=22,tint=(255,255,255,25),border=(210,199,255,100),blur=10); d=ImageDraw.Draw(im)
    progress=xp%100
    _accent_bar(d,475,480,780,18,progress/100,[(255,190,120),(255,120,190),(177,139,255),(91,222,224)])
    d.text((475,504),f"NEXT LEVEL  •  {100-progress} XP TO GO",font=_font(14,True),fill=(218,220,246))
    # Three independent glass tiles with different jewel accents.
    tiles=[(70,565,465,755,(255,133,191)),(503,565,897,755,(118,224,230)),(935,565,1330,755,(190,157,255))]
    counts=p.get("counts",{}); traits=[("KINDNESS",int(counts.get("kindness",0))),("ENCOURAGEMENT",int(counts.get("encouragement",0))),("FRIENDLINESS",int(counts.get("friendliness",0)))]
    maximum=max([v for _,v in traits]+[1])
    for idx,((x1,y1,x2,y2,accent),(label,value)) in enumerate(zip(tiles,traits)):
        _glass_panel(im,(x1,y1,x2,y2),radius=27,tint=(65+idx*5,53,105+idx*12,92),border=(*accent,155),blur=12)
        d=ImageDraw.Draw(im)
        d.ellipse((x1+24,y1+24,x1+42,y1+42),fill=(*accent,255))
        d.text((x1+56,y1+20),label,font=_serif(19,True),fill=(245,232,255))
        d.text((x1+28,y1+77),str(value),font=_serif(52,True),fill=(*accent,255))
        d.text((x1+30,y1+142),"POSITIVE SIGNALS",font=_font(13,True),fill=(199,213,236))
        _accent_bar(d,x1+28,y1+169,x2-x1-56,10,value/maximum,[(255,190,120),accent,(120,226,230)])
    # Footer: compact metrics in one wide glass strip.
    _glass_panel(im,(70,780,1330,875),radius=25,tint=(43,36,82,105),border=(225,201,255,110),blur=10); d=ImageDraw.Draw(im)
    positives=int(p.get("positive",0)); negatives=int(p.get("negative",0)); best=max(counts,key=counts.get) if counts else "kindness"
    d.text((108,799),f"✦  POSITIVE MOMENTS  {positives}",font=_serif(18,True),fill=(151,244,202))
    d.text((535,799),f"◈  NEGATIVE FLAGS  {negatives}",font=_serif(18,True),fill=(255,157,187))
    d.text((108,840),f"SIGNATURE TRAIT  •  {best.replace('_',' ').upper()}",font=_font(14,True),fill=(235,215,255))
    d.text((900,840),f"MEMBER SINCE  •  {p.get('created',date.today().isoformat())}",font=_font(14),fill=(190,218,232))
    d.text((78,897),"A LIVING SNAPSHOT OF YOUR WORDS & ACTIONS   •   KEEP IT KIND",font=_font(14,True),fill=(191,183,222))
    out=BytesIO(); im.convert("RGB").save(out,format="PNG",optimize=True); out.seek(0); out.name="moodbloom_character_id.png"
    return out
