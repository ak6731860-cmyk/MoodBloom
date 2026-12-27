"""Batch-2 image helpers: weekly report card, birthday card, photo frames, sticker export."""
from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageDraw, ImageFilter, ImageOps

import character_system as cs
import cards
from cards import _center, _fit, _out, _safe, _avatar


def weekly_card(name: str, avatar: bytes | None, days: list[tuple[str, float | None]], stats: list[str],
                title: str = "WEEKLY REPORT", theme: str = "violet") -> BytesIO:
    """days = 7 x (label, average mood score 1..5 or None)."""
    W, H = 1280, 760
    th = cs.THEMES.get(theme, cs.THEMES["violet"])
    A, A2, A3 = th["accent"], th["accent2"], th["accent3"]
    im = cs._background(W, H, th)
    cs._glass(im, (28, 28, W - 28, H - 28), radius=44, tint=(255, 255, 255, 12), border=(*A, 110), shadow=False)
    cs._gradient_text(im, (64, 50), "MOODBLOOM", cs._serif(34), [A3, A, A2])
    d = ImageDraw.Draw(im)
    cards._center(d, W - 250, 52, title, cs._serif(30), A3)
    _avatar(im, (170, 250), 150, avatar, name, th)
    d = ImageDraw.Draw(im)
    nm = _safe(name, 40, 26)
    d.text((290, 205), nm, font=_fit(d, nm, cs._serif, 52, 560), fill=cs.TEXT)
    for i, line in enumerate(stats[:4]):
        d.text((292, 275 + i * 34), _safe(line, 24, 56), font=cs._font(24, True), fill=cs.MUTED)
    # bar chart
    x0, x1, base, top = 90, W - 90, 690, 440
    d.line((x0, base, x1, base), fill=(*A, 120), width=2)
    slot = (x1 - x0) / 7
    for i, (label, val) in enumerate(days[:7]):
        cx = x0 + slot * i + slot / 2
        h = 0 if val is None else max(14, int((top - base) * -1 * (val / 5.0)))
        if val is not None:
            bar = Image.new("RGBA", (int(slot * 0.5), h), (0, 0, 0, 0))
            bd = ImageDraw.Draw(bar)
            bd.rounded_rectangle((0, 0, bar.width - 1, h - 1), radius=14, fill=(*(A if val >= 3 else A2), 235))
            im.alpha_composite(bar, (int(cx - bar.width / 2), base - h))
            d = ImageDraw.Draw(im)
            _center(d, cx, base - h - 34, f"{val:.1f}", cs._font(22, True), cs.TEXT)
        else:
            d = ImageDraw.Draw(im)
            _center(d, cx, base - 36, "-", cs._font(26, True), cs.MUTED)
        _center(d, cx, base + 8, _safe(label, 22, 5), cs._font(22, True), A3)
    return _out(im)


def birthday_card(name: str, avatar: bytes | None, big: str, subtitle: str, wish: str, theme: str = "rose") -> BytesIO:
    W, H = 1200, 760
    th = cs.THEMES.get(theme, cs.THEMES["rose"])
    A, A2, A3 = th["accent"], th["accent2"], th["accent3"]
    im = cs._background(W, H, th)
    cs._glass(im, (28, 28, W - 28, H - 28), radius=44, tint=(255, 255, 255, 12), border=(*A, 110), shadow=False)
    d = ImageDraw.Draw(im)
    for i in range(26):  # confetti
        x = (i * 211) % (W - 120) + 60
        y = (i * 97) % 220 + 60
        c = (A, A2, A3)[i % 3]
        d.ellipse((x, y, x + 10 + i % 7, y + 10 + i % 7), fill=(*c, 200))
    _avatar(im, (W // 2, 250), 230, avatar, name, th)
    d = ImageDraw.Draw(im)
    nm = _safe(name, 40, 24)
    _center(d, W / 2, 400, nm, _fit(d, nm, cs._serif, 62, 900), cs.TEXT)
    f = cs._serif(84)
    big = _safe(big, 84, 24)
    bw = d.textlength(big, font=f)
    cs._gradient_text(im, (int(W / 2 - bw / 2), 482), big, f, [A3, A, A2])
    d = ImageDraw.Draw(im)
    _center(d, W / 2, 598, _safe(subtitle, 32, 50), cs._serif(32), A3)
    _center(d, W / 2, 656, _safe(wish, 24, 80), cs._font(24, True), cs.MUTED)
    return _out(im)


FRAMES = {
    "gold": ((255, 210, 120), (255, 150, 60)),
    "rose": ((255, 143, 190), (214, 160, 255)),
    "ocean": ((90, 200, 255), (110, 120, 255)),
    "mint": ((120, 240, 190), (60, 190, 150)),
    "night": ((60, 50, 110), (160, 140, 255)),
}


def framed_photo(data: bytes, style: str = "rose", caption: str = "") -> BytesIO:
    img = ImageOps.exif_transpose(Image.open(BytesIO(data))).convert("RGB")
    img.thumbnail((1080, 1080))
    c1, c2 = FRAMES.get(style, FRAMES["rose"])
    pad, foot = 46, (96 if caption else 46)
    W, H = img.width + pad * 2, img.height + pad + foot
    grad = Image.linear_gradient("L").resize((W, H))
    frame = Image.composite(Image.new("RGB", (W, H), c2), Image.new("RGB", (W, H), c1), grad)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.width - 1, img.height - 1), radius=26, fill=255)
    frame.paste(img, (pad, pad), mask)
    d = ImageDraw.Draw(frame)
    if caption:
        cap = _safe(caption, 34, 60)
        _center(d, W / 2, pad + img.height + 22, cap, _fit(d, cap, cs._serif, 36, W - 80, minimum=18), (255, 255, 255))
    d.text((W - 190, 8), "MoodBloom", font=cs._font(22, True), fill=(255, 255, 255))
    out = BytesIO()
    frame.save(out, format="PNG")
    out.seek(0)
    out.name = "moodbloom_frame.png"
    return out


def sticker_webp(data: bytes) -> BytesIO:
    img = ImageOps.exif_transpose(Image.open(BytesIO(data))).convert("RGBA")
    img.thumbnail((512, 512))
    out = BytesIO()
    img.save(out, format="WEBP", lossless=True)
    out.seek(0)
    out.name = "sticker.webp"
    return out
