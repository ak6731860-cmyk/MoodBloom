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


# ============================================================
# PREMIUM CARD RENDERER
# ============================================================
# Colour management: every colour on the card comes from ONE theme
# (picked by the member's rank tier), so the card always looks
# harmonious instead of mixing random colours.

import math

try:  # numpy ships with matplotlib (already in requirements); fall back gracefully anyway
    import numpy as _np
except Exception:  # pragma: no cover
    _np = None

ASSET_FONTS = ROOT / "assets" / "fonts"

THEMES = {
    # tier: (accent, accent2, accent3, bg_top, bg_bottom, glow_a, glow_b)
    "rose":    dict(accent=(255, 143, 190), accent2=(214, 160, 255), accent3=(255, 214, 170),
                    bg_top=(26, 10, 34), bg_bottom=(10, 8, 24), glow_a=(255, 80, 150), glow_b=(150, 90, 255)),
    "aqua":    dict(accent=(110, 226, 220), accent2=(120, 180, 255), accent3=(190, 255, 226),
                    bg_top=(8, 26, 36), bg_bottom=(6, 10, 26), glow_a=(40, 200, 210), glow_b=(70, 120, 255)),
    "gold":    dict(accent=(255, 205, 112), accent2=(255, 150, 110), accent3=(255, 238, 190),
                    bg_top=(34, 22, 8), bg_bottom=(14, 9, 20), glow_a=(255, 170, 40), glow_b=(255, 100, 90)),
    "violet":  dict(accent=(196, 150, 255), accent2=(255, 140, 220), accent3=(150, 190, 255),
                    bg_top=(26, 12, 48), bg_bottom=(9, 8, 26), glow_a=(150, 80, 255), glow_b=(255, 70, 190)),
    "indigo":  dict(accent=(150, 178, 255), accent2=(210, 222, 255), accent3=(120, 230, 240),
                    bg_top=(10, 16, 46), bg_bottom=(6, 8, 24), glow_a=(70, 110, 255), glow_b=(140, 90, 255)),
    "legend":  dict(accent=(255, 214, 140), accent2=(255, 140, 200), accent3=(120, 230, 235),
                    bg_top=(22, 12, 36), bg_bottom=(8, 8, 22), glow_a=(255, 160, 70), glow_b=(120, 90, 255)),
    "ny27":    dict(accent=(255, 215, 120), accent2=(255, 120, 190), accent3=(150, 230, 255),
                    bg_top=(8, 10, 38), bg_bottom=(3, 3, 14), glow_a=(255, 190, 60), glow_b=(255, 70, 160)),
    # premium (sirf shop se)
    "royal":   dict(accent=(255, 120, 130), accent2=(255, 200, 120), accent3=(255, 230, 200),
                    bg_top=(44, 6, 18), bg_bottom=(16, 4, 14), glow_a=(255, 50, 80), glow_b=(255, 170, 60)),
    "galaxy":  dict(accent=(170, 140, 255), accent2=(90, 220, 255), accent3=(255, 170, 240),
                    bg_top=(14, 6, 40), bg_bottom=(3, 4, 16), glow_a=(120, 70, 255), glow_b=(40, 190, 255)),
    "diamond": dict(accent=(190, 240, 255), accent2=(230, 200, 255), accent3=(255, 255, 255),
                    bg_top=(14, 28, 44), bg_bottom=(6, 10, 22), glow_a=(130, 220, 255), glow_b=(210, 170, 255)),
}
_TIER_BY_LEVEL = [(18, "legend"), (12, "indigo"), (8, "violet"), (5, "gold"), (3, "aqua"), (1, "rose")]
TEXT = (247, 242, 252)
MUTED = (178, 172, 204)


# Optional hooks installed by badges.install_card_hooks(): user_id -> theme key / footer tagline.
CARD_HOOKS = {"theme": None, "tagline": None}


def theme_for_level(level: int) -> dict:
    for minimum, key in _TIER_BY_LEVEL:
        if level >= minimum:
            return THEMES[key]
    return THEMES["rose"]


_FONT_CACHE = {}


def _font_paths(kind: str) -> list:
    """Candidate font files for sans / sansbold / serifbold / symbols on Windows, Linux and macOS."""
    assets = [str(p) for p in sorted(ASSET_FONTS.glob("*.[to]tf"))] if ASSET_FONTS.exists() else []
    table = {
        "sans": ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
                 "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                 "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
                 "/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf"],
        "sansbold": ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf",
                     "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                     "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                     "/System/Library/Fonts/Supplemental/Arial Bold.ttf"],
        "serifbold": ["C:/Windows/Fonts/georgiab.ttf", "C:/Windows/Fonts/timesbd.ttf",
                      "/usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
                      "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
                      "/System/Library/Fonts/Supplemental/Georgia Bold.ttf"],
        "symbols": ["C:/Windows/Fonts/seguisym.ttf", "C:/Windows/Fonts/segoeui.ttf",
                    "/usr/share/fonts/truetype/noto/NotoSansSymbols2-Regular.ttf",
                    "/usr/share/fonts/truetype/noto/NotoSansSymbols-Regular.ttf",
                    "/usr/share/fonts/truetype/noto/NotoSansMath-Regular.ttf",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
    }
    return assets + table[kind] if kind in ("sans", "sansbold") and assets else table[kind]


def _load_font(kind: str, size: int):
    for path in _font_paths(kind):
        key = (path, size)
        try:
            if key not in _FONT_CACHE:
                _FONT_CACHE[key] = ImageFont.truetype(path, size)
            return _FONT_CACHE[key]
        except Exception:
            continue
    return ImageFont.load_default()


def _font(size, bold=False):
    return _load_font("sansbold" if bold else "sans", size)


def _serif(size, bold=True):
    return _load_font("serifbold", size)


_NOTDEF_CACHE = {}


def _has_glyph(font, char) -> bool:
    """True when the font really draws this character (not the 'tofu' box)."""
    try:
        key = id(font)
        if key not in _NOTDEF_CACHE:
            _NOTDEF_CACHE[key] = bytes(font.getmask("\U0010FFFF"))
        mask = font.getmask(char)
        return bool(mask.getbbox()) and bytes(mask) != _NOTDEF_CACHE[key]
    except Exception:
        return False


def _name_font_for_char(char, size):
    """Telegram names often use math-alphanumerics / dingbats; pick a font that really has them."""
    cp = ord(char)
    if cp > 0x2000:
        for path in _font_paths("symbols"):
            key = (path, size)
            try:
                if key not in _FONT_CACHE:
                    _FONT_CACHE[key] = ImageFont.truetype(path, size)
                if _has_glyph(_FONT_CACHE[key], char):
                    return _FONT_CACHE[key]
            except Exception:
                continue
    return _font(size, True)


def _displayable(cluster: str, size: int) -> str:
    """Keep the user's decorative letters when some font can draw them; otherwise fall back to NFKC letters."""
    visible = [c for c in cluster if c not in ("\u200d", "\ufe0f")]
    if not visible:
        return cluster
    if _has_glyph(_name_font_for_char(visible[0], size), visible[0]):
        return cluster
    plain = unicodedata.normalize("NFKC", cluster)
    return plain if plain != cluster and plain.strip() else cluster


def _clusters(value: str) -> list:
    try:
        import regex as _regex
        return _regex.findall(r"\X", value)
    except Exception:
        return list(value)


def _cluster_width(draw, cluster, size) -> float:
    char = next((c for c in cluster if c not in ("\u200d", "\ufe0f")), " ")
    font = _name_font_for_char(char, size)
    try:
        return draw.textlength(cluster, font=font)
    except Exception:
        return draw.textbbox((0, 0), cluster, font=font)[2]


def _draw_name(draw, name, x, y, max_width, palette, start=56):
    """Draw the exact Telegram name (decorations kept) in the theme palette; returns the clean name."""
    value = " ".join(str(name or "Member").replace("\r", " ").replace("\n", " ").split()) or "Member"
    clusters = [_displayable(c, 40) for c in _clusters(value)]
    size = start
    while size > 18 and sum(_cluster_width(draw, c, size) for c in clusters) > max_width:
        size -= 2
    cursor = x
    for idx, cluster in enumerate(clusters):
        visible = [c for c in cluster if c not in ("\u200d", "\ufe0f")]
        if not visible:
            continue
        font = _name_font_for_char(visible[0], size)
        color = palette[(idx * len(palette)) // max(1, len(clusters))]
        draw.text((cursor + 2, y + 3), cluster, font=font, fill=(0, 0, 0, 120))
        draw.text((cursor, y), cluster, font=font, fill=(*color, 255))
        cursor += max(2, _cluster_width(draw, cluster, size))
    return value


def _lerp(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def _multi(colors, t):
    t = max(0.0, min(1.0, t))
    if len(colors) == 1:
        return colors[0]
    pos = t * (len(colors) - 1)
    i = min(len(colors) - 2, int(pos))
    return _lerp(colors[i], colors[i + 1], pos - i)


def _background(W, H, th):
    """Fast aurora background: vertical gradient + soft theme-coloured glows + faint grain."""
    if _np is not None:
        ys = _np.linspace(0, 1, H, dtype="float32")[:, None]
        xs = _np.linspace(0, 1, W, dtype="float32")[None, :]
        top = _np.array(th["bg_top"], dtype="float32")
        bottom = _np.array(th["bg_bottom"], dtype="float32")
        base = top[None, None, :] * (1 - ys[..., None]) + bottom[None, None, :] * ys[..., None]
        base = _np.broadcast_to(base, (H, W, 3)).copy()
        aspect = W / H

        def blob(cx, cy, r, color, strength):
            d = _np.sqrt(((xs - cx) * aspect) ** 2 + (ys - cy) ** 2) / r
            a = _np.clip(1 - d, 0, 1) ** 2 * strength
            base[:] += a[..., None] * _np.array(color, dtype="float32")[None, None, :]

        blob(0.88, 0.05, 0.62, th["glow_b"], 0.34)
        blob(0.06, 0.95, 0.60, th["glow_a"], 0.30)
        blob(0.52, 0.48, 0.55, th["accent3"], 0.06)
        rng = _np.random.default_rng(7)
        base += rng.normal(0, 1.6, size=(H, W, 1)).astype("float32")
        return Image.fromarray(_np.clip(base, 0, 255).astype("uint8"), "RGB").convert("RGBA")
    im = Image.linear_gradient("L").resize((W, H))
    base = Image.composite(Image.new("RGB", (W, H), th["bg_bottom"]), Image.new("RGB", (W, H), th["bg_top"]), im).convert("RGBA")
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((780, -210, 1510, 510), fill=(*th["glow_b"], 80))
    gd.ellipse((-250, 490, 530, 1250), fill=(*th["glow_a"], 70))
    base.alpha_composite(glow.filter(ImageFilter.GaussianBlur(100)))
    return base


def _glass(im, rect, radius=26, tint=(255, 255, 255, 22), border=(255, 255, 255, 60), shadow=True):
    """Frosted panel. Works on a local crop so it stays fast."""
    x1, y1, x2, y2 = rect
    pad = 26
    ox, oy = max(0, x1 - pad), max(0, y1 - pad)
    ex, ey = min(im.width, x2 + pad), min(im.height, y2 + pad)
    layer = Image.new("RGBA", (ex - ox, ey - oy), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    lx1, ly1, lx2, ly2 = x1 - ox, y1 - oy, x2 - ox, y2 - oy
    if shadow:
        sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((lx1, ly1 + 7, lx2, ly2 + 7), radius=radius, fill=(0, 0, 0, 95))
        layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(11)))
        ld = ImageDraw.Draw(layer)
    ld.rounded_rectangle((lx1, ly1, lx2, ly2), radius=radius, fill=tint, outline=border, width=2)
    ld.line((lx1 + radius, ly1 + 2, lx2 - radius, ly1 + 2), fill=(255, 255, 255, 70), width=1)
    im.alpha_composite(layer, (ox, oy))


def _gradient_image(size, colors, vertical=False):
    w, h = size
    if _np is not None:
        n = h if vertical else w
        strip = _np.array([_multi(colors, i / max(1, n - 1)) for i in range(n)], dtype="uint8")
        arr = _np.repeat(strip[:, None, :], w, axis=1) if vertical else _np.repeat(strip[None, :, :], h, axis=0)
        return Image.fromarray(arr, "RGB").convert("RGBA")
    img = Image.new("RGBA", size)
    d = ImageDraw.Draw(img)
    n = h if vertical else w
    for i in range(n):
        c = _multi(colors, i / max(1, n - 1))
        d.line(((0, i, w, i) if vertical else (i, 0, i, h)), fill=(*c, 255))
    return img


def _gradient_text(im, xy, text, font, colors):
    d = ImageDraw.Draw(im)
    bbox = d.textbbox((0, 0), text, font=font)
    w, h = bbox[2] + 6, bbox[3] + 6
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((0, 0), text, font=font, fill=255)
    im.paste(_gradient_image((w, h), colors), xy, mask)


def _bar(im, x, y, width, height, amount, colors):
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((x, y, x + width, y + height), radius=height // 2, fill=(62, 54, 90, 255))
    fill_w = int(width * max(0.0, min(1.0, amount)))
    if fill_w < height:
        fill_w = height if amount > 0 else 0
    if fill_w <= 0:
        return
    grad = _gradient_image((fill_w, height), colors)
    mask = Image.new("L", (fill_w, height), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, fill_w - 1, height - 1), radius=height // 2, fill=255)
    im.paste(grad, (x, y), mask)


def _line(im, xy, color, alpha=70, width=1):
    """Translucent line (ImageDraw on RGBA would ignore alpha)."""
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).line(xy, fill=(*color[:3], alpha), width=width)
    im.alpha_composite(layer)


def _aa_circle_mask(size, scale=4):
    big = Image.new("L", (size * scale, size * scale), 0)
    ImageDraw.Draw(big).ellipse((0, 0, size * scale - 1, size * scale - 1), fill=255)
    return big.resize((size, size), Image.Resampling.LANCZOS)


def _ring(im, center, radius, width, colors):
    """Anti-aliased gradient ring."""
    size = (radius + width) * 2 + 4
    scale = 3
    big = Image.new("L", (size * scale, size * scale), 0)
    bd = ImageDraw.Draw(big)
    c = size * scale // 2
    bd.ellipse((c - radius * scale, c - radius * scale, c + radius * scale, c + radius * scale),
               outline=255, width=width * scale)
    mask = big.resize((size, size), Image.Resampling.LANCZOS)
    im.paste(_gradient_image((size, size), colors, vertical=True), (center[0] - size // 2, center[1] - size // 2), mask)


def _glow_circle(im, center, radius, color, alpha=110, blur=26):
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse((center[0] - radius, center[1] - radius, center[0] + radius, center[1] + radius), fill=(*color, alpha))
    im.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur)))


def _icon(draw, kind, cx, cy, color):
    """Tiny vector icons (no font dependency)."""
    fill = (*color, 255)
    if kind == "heart":
        draw.ellipse((cx - 14, cy - 12, cx, cy + 2), fill=fill)
        draw.ellipse((cx, cy - 12, cx + 14, cy + 2), fill=fill)
        draw.polygon([(cx - 14, cy - 3), (cx + 14, cy - 3), (cx, cy + 15)], fill=fill)
    elif kind == "star":
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            r = 16 if i % 2 == 0 else 7
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
        draw.polygon(pts, fill=fill)
    else:  # chat bubble
        draw.rounded_rectangle((cx - 16, cy - 12, cx + 16, cy + 8), radius=8, fill=fill)
        draw.polygon([(cx - 6, cy + 7), (cx - 12, cy + 16), (cx + 2, cy + 7)], fill=fill)


def _diamond(draw, cx, cy, r, color):
    draw.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=(*color, 255))


def _text_center(draw, cx, y, text, font, fill):
    w = draw.textlength(text, font=font) if hasattr(draw, "textlength") else draw.textbbox((0, 0), text, font=font)[2]
    draw.text((cx - w / 2, y), text, font=font, fill=fill)
    return w


def _ellipsize(draw, text, font, max_width):
    text = str(text)
    if draw.textlength(text, font=font) <= max_width:
        return text
    while len(text) > 1 and draw.textlength(text + "…", font=font) > max_width:
        text = text[:-1]
    return text.rstrip() + "…"


def render_card(user_id: int, name="Member", avatar_bytes=None, mode: str = "id",
                group_name: str | None = None, member_no: int | None = None) -> BytesIO:
    """Render the premium Character ID card.

    mode: "id" (default), "welcome" or "goodbye" — the last two add a banner with the group name.
    """
    p = get_profile(user_id, name)
    W, H = 1400, 940
    xp = int(p.get("xp", 0))
    level = _level(xp)
    title = _rank(level)
    th = theme_for_level(level)
    try:
        if CARD_HOOKS["theme"]:
            override = CARD_HOOKS["theme"](user_id)
            if override in THEMES:
                th = THEMES[override]
    except Exception:
        pass
    A, A2, A3 = th["accent"], th["accent2"], th["accent3"]

    im = _background(W, H, th)

    # Outer frame: gradient border + inner glass sheet.
    frame_mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(frame_mask).rounded_rectangle((14, 14, W - 15, H - 15), radius=50, outline=255, width=5)
    glow = Image.new("RGBA", (W, H), (*A, 0))
    glow.putalpha(frame_mask.filter(ImageFilter.GaussianBlur(10)))
    im.alpha_composite(glow)
    im.paste(_gradient_image((W, H), [A, A2, A3, A], vertical=True), (0, 0), frame_mask)
    _glass(im, (30, 30, W - 30, H - 30), radius=42, tint=(255, 255, 255, 10), border=(255, 255, 255, 38), shadow=False)

    # ---- header ----
    _glass(im, (58, 56, W - 58, 160), radius=28, tint=(255, 255, 255, 20), border=(*A, 90))
    _gradient_text(im, (94, 68), "MOODBLOOM", _serif(42), [A3, A, A2])
    d = ImageDraw.Draw(im)
    d.text((97, 124), "THE CHARACTER ATELIER   ·   DIGITAL IDENTITY", font=_font(15, True), fill=MUTED)

    banner = {"welcome": "WELCOME", "goodbye": "FAREWELL"}.get(mode, "CHARACTER ID")
    chip_font = _serif(26)
    cw = int(d.textlength(banner, font=chip_font)) + 64
    cx2 = W - 94
    chip = (cx2 - cw, 76, cx2, 128)
    chip_layer = Image.new("RGBA", (cw, 52), (0, 0, 0, 0))
    cm = Image.new("L", (cw, 52), 0)
    ImageDraw.Draw(cm).rounded_rectangle((0, 0, cw - 1, 51), radius=26, fill=255)
    chip_layer.paste(_gradient_image((cw, 52), [A, A2]), (0, 0), cm)
    im.alpha_composite(chip_layer, (chip[0], chip[1]))
    d = ImageDraw.Draw(im)
    _text_center(d, chip[0] + cw / 2, 88, banner, chip_font, (24, 14, 40))
    if group_name and mode in ("welcome", "goodbye"):
        label = _ellipsize(d, str(group_name).upper(), _font(14, True), 360)
        w = d.textlength(label, font=_font(14, True))
        d.text((cx2 - w, 134), label, font=_font(14, True), fill=A3)

    # ---- avatar ----
    center = (240, 350)
    _glow_circle(im, center, 150, A, alpha=120, blur=34)
    d = ImageDraw.Draw(im)
    d.ellipse((center[0] - 134, center[1] - 134, center[0] + 134, center[1] + 134), fill=(20, 14, 40, 255))
    _ring(im, center, 132, 7, [A3, A, A2, A])
    _ring(im, center, 118, 2, [A2, A3])
    avatar_size = 232
    ax, ay = center[0] - avatar_size // 2, center[1] - avatar_size // 2
    plain_name = unicodedata.normalize("NFKC", str(name or "M"))
    initials = "".join(next((ch for ch in part if ch.isalnum() and ord(ch) < 0x2000), "") for part in plain_name.split()[:2]).upper() or "M"
    drawn = False
    if avatar_bytes:
        try:
            avatar = Image.open(BytesIO(avatar_bytes)).convert("RGB")
            side = min(avatar.size)
            avatar = avatar.crop(((avatar.width - side) // 2, (avatar.height - side) // 2,
                                  (avatar.width + side) // 2, (avatar.height + side) // 2)).resize((avatar_size, avatar_size), Image.Resampling.LANCZOS)
            im.paste(avatar, (ax, ay), _aa_circle_mask(avatar_size))
            drawn = True
        except Exception:
            drawn = False
    if not drawn:
        inner = _gradient_image((avatar_size, avatar_size), [_lerp(A, (20, 14, 40), .55), _lerp(A2, (20, 14, 40), .7)], vertical=True)
        im.paste(inner, (ax, ay), _aa_circle_mask(avatar_size))
        d = ImageDraw.Draw(im)
        f = _serif(96)
        bb = d.textbbox((0, 0), initials, font=f)
        d.text((center[0] - (bb[2] - bb[0]) / 2 - bb[0], center[1] - (bb[3] - bb[1]) / 2 - bb[1]), initials, font=f, fill=(255, 244, 250))

    # Level medal on the avatar.
    medal = (center[0] + 96, center[1] + 98)
    d = ImageDraw.Draw(im)
    _glow_circle(im, medal, 44, A, alpha=150, blur=12)
    _ring(im, medal, 40, 4, [A3, A])
    d = ImageDraw.Draw(im)
    d.ellipse((medal[0] - 38, medal[1] - 38, medal[0] + 38, medal[1] + 38), fill=(22, 14, 42, 255))
    _text_center(d, medal[0], medal[1] - 27, "LV", _font(13, True), A3)
    _text_center(d, medal[0], medal[1] - 14, str(level), _serif(34), TEXT)

    # Rank pill under avatar.
    pill_font = _serif(24)
    pw = int(d.textlength(title.upper(), font=pill_font)) + 56
    pill = (center[0] - pw // 2, 508, center[0] + pw // 2, 556)
    _glass(im, pill, radius=24, tint=(*A, 40), border=(*A, 170), shadow=False)
    d = ImageDraw.Draw(im)
    _text_center(d, center[0], 516, title.upper(), pill_font, A3)

    # ---- identity block ----
    left, right = 450, W - 70
    d = ImageDraw.Draw(im)
    _draw_name(d, name, left, 190, right - left, [A3, A, A2, A3])
    code = f"MB-{hashlib.sha1(str(user_id).encode()).hexdigest()[:8].upper()}"
    d.text((left + 2, 262), f"CHARACTER NO.   {code}", font=_font(17, True), fill=MUTED)
    _line(im, (left + 16, 300, right, 300), A, 80)
    d = ImageDraw.Draw(im)
    _diamond(d, left + 6, 300, 6, A)

    # XP panel
    _glass(im, (left, 322, right, 424), radius=24, tint=(255, 255, 255, 18), border=(*A, 80))
    d = ImageDraw.Draw(im)
    d.text((left + 28, 338), "BLOOM XP", font=_font(15, True), fill=MUTED)
    xp_text = f"{xp:,} XP"
    d.text((right - 28 - d.textlength(xp_text, font=_serif(28)), 330), xp_text, font=_serif(28), fill=A3)
    progress = xp % 100
    _bar(im, left + 28, 372, right - left - 56, 16, progress / 100, [A3, A, A2])
    d = ImageDraw.Draw(im)
    d.text((left + 28, 396), f"{100 - progress} XP to level {level + 1}", font=_font(13, True), fill=MUTED)

    # Trait tiles
    counts = p.get("counts", {})
    traits = [("KINDNESS", int(counts.get("kindness", 0)), "heart", A),
              ("ENCOURAGEMENT", int(counts.get("encouragement", 0)), "star", A3),
              ("FRIENDLINESS", int(counts.get("friendliness", 0)), "bubble", A2)]
    maximum = max([v for _, v, _, _ in traits] + [1])
    gap = 22
    tile_w = (right - left - gap * 2) // 3
    for i, (label, value, icon, color) in enumerate(traits):
        x1 = left + i * (tile_w + gap)
        x2, y1, y2 = x1 + tile_w, 448, 650
        _glass(im, (x1, y1, x2, y2), radius=26, tint=(*color, 20), border=(*color, 120))
        d = ImageDraw.Draw(im)
        d.ellipse((x1 + 22, y1 + 20, x1 + 70, y1 + 68), fill=_lerp(color, (24, 16, 44), .78), outline=_lerp(color, (24, 16, 44), .3), width=2)
        _icon(d, icon, x1 + 46, y1 + 44, color)
        d.text((x1 + 84, y1 + 32), label, font=_font(15, True), fill=TEXT)
        d.text((x1 + 26, y1 + 84), f"{value:,}", font=_serif(58), fill=(*color, 255))
        d.text((x1 + 28, y1 + 152), "POSITIVE SIGNALS", font=_font(12, True), fill=MUTED)
        _bar(im, x1 + 26, y1 + 176, tile_w - 52, 10, value / maximum, [A3, color])

    # Stat strip
    positives = int(p.get("positive", 0)); negatives = int(p.get("negative", 0))
    total = positives + negatives
    positivity = f"{round(100 * positives / total)}%" if total else "100%"
    best = max(counts, key=counts.get).replace("_", " ").upper() if counts and any(counts.values()) else "KINDNESS"
    strip = (70, 682, right, 786)
    _glass(im, strip, radius=26, tint=(255, 255, 255, 16), border=(*A, 70))
    d = ImageDraw.Draw(im)
    cells = [("POSITIVE MOMENTS", f"{positives:,}"), ("POSITIVITY", positivity),
             ("SIGNATURE TRAIT", best), ("MEMBER SINCE", str(p.get("created", date.today().isoformat())))]
    cell_w = (strip[2] - strip[0]) // len(cells)
    for i, (label, value) in enumerate(cells):
        cx = strip[0] + cell_w * i + cell_w // 2
        _text_center(d, cx, 702, label, _font(12, True), MUTED)
        _text_center(d, cx, 728, _ellipsize(d, value, _serif(26), cell_w - 30), _serif(26), TEXT)
        if i:
            _line(im, (strip[0] + cell_w * i, 700, strip[0] + cell_w * i, 768), A, 70)
            d = ImageDraw.Draw(im)

    # ---- footer message ----
    if mode == "welcome":
        line1 = f"WELCOME TO {str(group_name or 'THE GROUP').upper()}"
        line2 = (f"YOU ARE MEMBER #{member_no}   ·   " if member_no else "") + "SAY HI & BLOOM WITH US"
    elif mode == "goodbye":
        line1 = f"THANK YOU FOR BEING PART OF {str(group_name or 'THE GROUP').upper()}"
        line2 = "THE DOOR STAYS OPEN   ·   COME BACK ANYTIME"
    else:
        line1 = "A LIVING SNAPSHOT OF YOUR WORDS & ACTIONS"
        line2 = "KEEP IT KIND   ·   KEEP IT BLOOMING"
        try:
            tagline = CARD_HOOKS["tagline"](user_id) if CARD_HOOKS["tagline"] else None
            if tagline:
                line1 = tagline
        except Exception:
            pass
    d = ImageDraw.Draw(im)
    f1 = _serif(24)
    line1 = _ellipsize(d, line1, f1, W - 240)
    _gradient_text(im, (int(W / 2 - d.textlength(line1, font=f1) / 2), 818), line1, f1, [A3, A, A2])
    d = ImageDraw.Draw(im)
    _text_center(d, W / 2, 860, line2, _font(15, True), MUTED)
    for dx in (-1, 1):
        _diamond(d, int(W / 2 + dx * (d.textlength(line1, font=f1) / 2 + 28)), 832, 5, A)
    _line(im, (W / 2 - 120, 896, W / 2 + 120, 896), A, 90)

    out = BytesIO()
    im.convert("RGB").save(out, format="PNG", optimize=False)
    out.seek(0)
    out.name = "moodbloom_character_id.png" if mode == "id" else f"moodbloom_{mode}_card.png"
    return out
