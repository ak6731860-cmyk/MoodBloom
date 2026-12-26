"""Image cards for MoodBloom fun features (all PIL, rendered off the event loop).

pair_card()   – couples / BFF / match cards with two avatars
wanted()      – fake WANTED poster (just for fun)
certificate() – funny certificate
quote_card()  – turn a message into a shareable quote image
"""
from __future__ import annotations

import asyncio
import math
import textwrap
import unicodedata
from datetime import datetime
from io import BytesIO

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

import character_system as cs

_GATE = asyncio.Semaphore(2)  # never render more than 2 cards at once


async def render(func, *args, **kwargs) -> BytesIO | None:
    """Run a renderer in a worker thread; returns None on any failure."""
    try:
        async with _GATE:
            return await asyncio.to_thread(func, *args, **kwargs)
    except Exception as exc:
        print(f"Card render error ({getattr(func, '__name__', func)}):", exc)
        return None


# ------------------------------------------------------------------ helpers

def _strip_emoji(text: str) -> str:
    """Card fonts have no colour emoji (they would render as boxes) — drop them."""
    keep = []
    for ch in text:
        cp = ord(ch)
        if ch in "\u200d\ufe0f" or 0x1F000 <= cp <= 0x1FAFF or 0x2600 <= cp <= 0x27BF or 0x2B00 <= cp <= 0x2BFF \
                or unicodedata.category(ch) in ("So", "Sk", "Cf"):
            continue
        keep.append(ch)
    return "".join(keep)


def _safe(text: str, size: int, limit: int = 60) -> str:
    text = " ".join(_strip_emoji(unicodedata.normalize("NFKC", str(text or ""))).split())[:limit] or "Member"
    return "".join(cs._displayable(c, size) for c in cs._clusters(text)) or "Member"


def _fit(d, text: str, font_fn, start: int, max_width: int, bold=True, minimum=22):
    size = start
    while size > minimum:
        font = font_fn(size)
        if d.textlength(text, font=font) <= max_width:
            return font
        size -= 2
    return font_fn(minimum)


def _center(d, cx, y, text, font, fill):
    w = d.textlength(text, font=font)
    d.text((cx - w / 2, y), text, font=font, fill=fill)


def _avatar(im, center, size, avatar_bytes, name, th):
    A, A2, A3 = th["accent"], th["accent2"], th["accent3"]
    cs._glow_circle(im, center, size // 2 + 16, A, alpha=110, blur=26)
    d = ImageDraw.Draw(im)
    r = size // 2
    d.ellipse((center[0] - r - 10, center[1] - r - 10, center[0] + r + 10, center[1] + r + 10), fill=(20, 14, 40, 255))
    cs._ring(im, center, r + 4, 6, [A3, A, A2, A])
    ax, ay = center[0] - r, center[1] - r
    drawn = False
    if avatar_bytes:
        try:
            av = Image.open(BytesIO(avatar_bytes)).convert("RGB")
            side = min(av.size)
            av = av.crop(((av.width - side) // 2, (av.height - side) // 2,
                          (av.width + side) // 2, (av.height + side) // 2)).resize((size, size), Image.Resampling.LANCZOS)
            im.paste(av, (ax, ay), cs._aa_circle_mask(size))
            drawn = True
        except Exception:
            drawn = False
    if not drawn:
        inner = cs._gradient_image((size, size), [cs._lerp(A, (20, 14, 40), .55), cs._lerp(A2, (20, 14, 40), .7)], vertical=True)
        im.paste(inner, (ax, ay), cs._aa_circle_mask(size))
        d = ImageDraw.Draw(im)
        letter = (_safe(name, 60)[:1] or "M").upper()
        f = cs._serif(int(size * .45))
        bb = d.textbbox((0, 0), letter, font=f)
        d.text((center[0] - (bb[2] - bb[0]) / 2 - bb[0], center[1] - (bb[3] - bb[1]) / 2 - bb[1]), letter, font=f, fill=(255, 244, 250))


def _heart(im, center, size, colors):
    pts = []
    for i in range(0, 360, 3):
        t = math.radians(i)
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((x, -y))
    k = size / 34
    pts = [(center[0] + x * k, center[1] + y * k) for x, y in pts]
    w = int(size * 1.2)
    scale = 3  # supersample for smooth edges
    mask = Image.new("L", (w * 2 * scale, w * 2 * scale), 0)
    shifted = [((x - center[0] + w) * scale, (y - center[1] + w) * scale) for x, y in pts]
    ImageDraw.Draw(mask).polygon(shifted, fill=255)
    mask = mask.resize((w * 2, w * 2), Image.Resampling.LANCZOS)
    fill = cs._gradient_image((w * 2, w * 2), colors, vertical=True)
    cs._glow_circle(im, center, size, colors[0], alpha=110, blur=28)
    im.paste(fill, (int(center[0] - w), int(center[1] - w)), mask)


def _out(im) -> BytesIO:
    out = BytesIO()
    im.convert("RGB").save(out, format="PNG")
    out.seek(0)
    out.name = "moodbloom_card.png"
    return out


# ------------------------------------------------------------------ pair card

def pair_card(kind: str, name_a: str, name_b: str, av_a: bytes | None, av_b: bytes | None,
              big: str, subtitle: str, lines: list[str], theme: str = "rose") -> BytesIO:
    W, H = 1280, 760
    th = cs.THEMES.get(theme, cs.THEMES["rose"])
    A, A2, A3 = th["accent"], th["accent2"], th["accent3"]
    im = cs._background(W, H, th)
    cs._glass(im, (28, 28, W - 28, H - 28), radius=44, tint=(255, 255, 255, 12), border=(*A, 110), shadow=False)
    d = ImageDraw.Draw(im)
    cs._gradient_text(im, (64, 50), "MOODBLOOM", cs._serif(34), [A3, A, A2])
    d = ImageDraw.Draw(im)
    tag_font = cs._serif(30)
    _center(d, W - 250, 52, kind.upper(), tag_font, A3)
    _avatar(im, (250, 300), 230, av_a, name_a, th)
    _avatar(im, (W - 250, 300), 230, av_b, name_b, th)
    _heart(im, (W // 2, 290), 118, [A2, A, A3])
    d = ImageDraw.Draw(im)
    na, nb = _safe(name_a, 30, 24), _safe(name_b, 30, 24)
    _center(d, 250, 442, na, _fit(d, na, cs._serif, 40, 400), cs.TEXT)
    _center(d, W - 250, 442, nb, _fit(d, nb, cs._serif, 40, 400), cs.TEXT)
    big_font = cs._serif(92)
    bw = d.textlength(big, font=big_font)
    cs._gradient_text(im, (int(W / 2 - bw / 2), 505), big, big_font, [A3, A, A2])
    d = ImageDraw.Draw(im)
    _center(d, W / 2, 618, _safe(subtitle, 32, 60), cs._serif(32), A3)
    for i, line in enumerate(lines[:2]):
        _center(d, W / 2, 668 + i * 32, _safe(line, 20, 90), cs._font(22, True), cs.MUTED)
    return _out(im)


# ------------------------------------------------------------------ wanted poster

def wanted(name: str, avatar: bytes | None, bounty: str, crime: str) -> BytesIO:
    W, H = 900, 1200
    paper = Image.new("RGB", (W, H), (226, 200, 150))
    px = paper.load()
    for y in range(H):
        for x in range(W):
            vignette = 1 - 0.35 * (((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2) / 2
            r, g, b = px[x, y]
            px[x, y] = (int(r * vignette), int(g * vignette), int(b * vignette))
    im = paper.convert("RGBA")
    d = ImageDraw.Draw(im)
    ink = (70, 42, 20)
    for inset, wd in ((26, 8), (46, 3)):
        d.rectangle((inset, inset, W - inset, H - inset), outline=ink, width=wd)
    _center(d, W / 2, 74, "WANTED", cs._serif(150), ink)
    _center(d, W / 2, 238, "~ DEAD OR ALIVE (mostly alive) ~", cs._font(30, True), ink)
    box = (190, 290, W - 190, 290 + (W - 380))
    d.rectangle((box[0] - 10, box[1] - 10, box[2] + 10, box[3] + 10), fill=ink)
    size = box[2] - box[0]
    photo = Image.new("RGB", (size, size), (150, 120, 80))
    if avatar:
        try:
            av = Image.open(BytesIO(avatar)).convert("RGB")
            side = min(av.size)
            av = av.crop(((av.width - side) // 2, (av.height - side) // 2, (av.width + side) // 2, (av.height + side) // 2))
            av = ImageOps.grayscale(av.resize((size, size), Image.Resampling.LANCZOS))
            photo = ImageOps.colorize(ImageEnhance.Contrast(av).enhance(1.25), (40, 22, 8), (240, 214, 168))
        except Exception:
            pass
    else:
        pd = ImageDraw.Draw(photo)
        letter = _safe(name, 60)[:1].upper()
        f = cs._serif(300)
        bb = pd.textbbox((0, 0), letter, font=f)
        pd.text((size / 2 - (bb[2] - bb[0]) / 2 - bb[0], size / 2 - (bb[3] - bb[1]) / 2 - bb[1]), letter, font=f, fill=(90, 60, 30))
    im.paste(photo, (box[0], box[1]))
    d = ImageDraw.Draw(im)
    nm = _safe(name, 60, 26).upper()
    _center(d, W / 2, box[3] + 30, nm, _fit(d, nm, cs._serif, 72, W - 140), ink)
    crime_txt = _safe(f"FOR: {crime}", 30, 60).upper()
    _center(d, W / 2, box[3] + 125, crime_txt, _fit(d, crime_txt, cs._font, 34, W - 140), ink)
    _center(d, W / 2, box[3] + 182, "REWARD", cs._font(34, True), ink)
    rw = _safe(bounty, 60, 24)
    _center(d, W / 2, box[3] + 222, rw, _fit(d, rw, cs._serif, 72, W - 160), (120, 30, 20))
    return _out(im)


# ------------------------------------------------------------------ certificate

def certificate(name: str, title: str, body: str, issuer: str = "MoodBloom") -> BytesIO:
    W, H = 1400, 990
    im = Image.new("RGBA", (W, H), (250, 244, 228, 255))
    d = ImageDraw.Draw(im)
    gold, ink = (176, 132, 40), (60, 42, 20)
    for inset, wd in ((22, 10), (44, 3), (58, 2)):
        d.rectangle((inset, inset, W - inset, H - inset), outline=gold, width=wd)
    _center(d, W / 2, 96, "CERTIFICATE", cs._serif(92), gold)
    _center(d, W / 2, 205, "O F   A C H I E V E M E N T", cs._font(30, True), ink)
    _center(d, W / 2, 292, "This is proudly presented to", cs._font(30), ink)
    nm = _safe(name, 60, 28)
    _center(d, W / 2, 346, nm, _fit(d, nm, cs._serif, 100, W - 220), (110, 30, 70))
    d.line((W / 2 - 340, 470, W / 2 + 340, 470), fill=gold, width=3)
    t = _safe(title, 40, 44).upper()
    _center(d, W / 2, 500, t, _fit(d, t, cs._serif, 62, W - 200), ink)
    wrapped = textwrap.wrap(_safe(body, 28, 160), 54)[:3]
    for i, line in enumerate(wrapped):
        _center(d, W / 2, 604 + i * 42, line, cs._font(28), ink)
    seal = (W // 2, 840)
    d.ellipse((seal[0] - 62, seal[1] - 62, seal[0] + 62, seal[1] + 62), fill=gold)
    d.ellipse((seal[0] - 50, seal[1] - 50, seal[0] + 50, seal[1] + 50), outline=(250, 244, 228), width=3)
    star = []
    for i in range(10):
        r = 26 if i % 2 == 0 else 11
        ang = math.radians(-90 + i * 36)
        star.append((seal[0] + r * math.cos(ang), seal[1] - 20 + r * math.sin(ang)))
    d.polygon(star, fill=(250, 244, 228))
    _center(d, seal[0], seal[1] + 14, "MB", cs._font(20, True), (250, 244, 228))
    d.text((140, 850), f"Signed: {issuer}", font=cs._serif(34), fill=ink)
    d.line((140, 905, 470, 905), fill=ink, width=2)
    stamp = datetime.now().strftime("%d %b %Y")
    d.text((W - 140 - d.textlength(stamp, font=cs._font(28)), 858), stamp, font=cs._font(28), fill=ink)
    d.line((W - 470, 905, W - 140, 905), fill=ink, width=2)
    return _out(im)


# ------------------------------------------------------------------ quote card

def quote_card(text: str, author: str, avatar: bytes | None, theme: str = "violet") -> BytesIO:
    W = 1200
    th = cs.THEMES.get(theme, cs.THEMES["violet"])
    A, A2, A3 = th["accent"], th["accent2"], th["accent3"]
    body = _safe(text, 40, 420)
    font_size = 54 if len(body) < 120 else 44 if len(body) < 220 else 36
    font = cs._serif(font_size)
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    max_chars, lines = 36, []
    while True:
        lines = textwrap.wrap(body, max_chars) or [body]
        if max(probe.textlength(l, font=font) for l in lines) <= W - 280 or max_chars <= 12:
            break
        max_chars -= 2
    line_h = int(font_size * 1.35)
    H = max(560, 330 + line_h * len(lines) + 150)
    im = cs._background(W, H, th)
    cs._glass(im, (28, 28, W - 28, H - 28), radius=44, tint=(255, 255, 255, 12), border=(*A, 100), shadow=False)
    d = ImageDraw.Draw(im)
    d.text((86, 40), "“", font=cs._serif(240), fill=(*A, 255))
    y = 210
    for line in lines:
        d.text((130, y), line, font=font, fill=cs.TEXT)
        y += line_h
    y += 40
    d.line((130, y, 330, y), fill=A, width=4)
    text_x = 130
    if avatar:
        try:
            av = Image.open(BytesIO(avatar)).convert("RGB")
            side = min(av.size)
            av = av.crop(((av.width - side) // 2, (av.height - side) // 2, (av.width + side) // 2, (av.height + side) // 2)).resize((84, 84))
            im.paste(av, (130, y + 28), cs._aa_circle_mask(84))
            cs._ring(im, (172, y + 70), 44, 3, [A3, A])
            text_x = 236
        except Exception:
            pass
    d = ImageDraw.Draw(im)
    au = _safe(author, 34, 28)
    d.text((text_x, y + 40), f"— {au}", font=cs._font(34, True), fill=A3)
    d.text((text_x, y + 86), "MOODBLOOM QUOTES", font=cs._font(16, True), fill=cs.MUTED)
    return _out(im)
