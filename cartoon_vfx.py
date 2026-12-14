"""Sprite loading, 4x-supersampled cartoon VFX, and frame compositing for Desktop-CartoonPet_CN."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageSequence

CANVAS_SIZE = 132
SPRITE_SIZE = 80

CHARACTERS: Dict[str, Dict[str, str]] = {
    "doraemon": {
        "display_name": "Doraemon",
        "front": "doraemon.gif",
        "back": "doraemon_back.gif",
        "power": "bamboo_copter",
        "power_label": "Bamboo-Copter",
        "tagline": "22nd-century robot cat with 4D pocket gadgets",
        "accent": "#1894E8",
    },
    "shinchan": {
        "display_name": "Shin Chan",
        "front": "shinchan.gif",
        "back": "shinchan_back.gif",
        "power": "chocobi_party",
        "power_label": "Chocobi Boogie",
        "tagline": "Mischievous Kasukabe kid with Chocobi stars",
        "accent": "#E02A2E",
    },
    "ninjahattori": {
        "display_name": "Ninja Hattori",
        "front": "ninjahattori.gif",
        "back": "ninjahattori_back.gif",
        "power": "shuriken_storm",
        "power_label": "Shuriken Storm",
        "tagline": "Swift Iga shinobi master",
        "accent": "#224EB2",
    },
    "chhotabheem": {
        "display_name": "Chhota Bheem",
        "front": "chhotabheem.gif",
        "back": "chhotabheem_back.gif",
        "power": "laddoo_boost",
        "power_label": "Laddoo Power",
        "tagline": "Dholakpur hero powered by golden laddoos",
        "accent": "#F27218",
    },
    "keymonache": {
        "display_name": "Keymon Ache",
        "front": "keymonache.gif",
        "back": "keymonache_back.gif",
        "power": "toyland_sparkles",
        "power_label": "Toyland Magic",
        "tagline": "Magical talking blue schoolbag buddy",
        "accent": "#2086E8",
    },
    "mightyraju": {
        "display_name": "Mighty Raju",
        "front": "mightyraju.gif",
        "back": "mightyraju_back.gif",
        "power": "mighty_punch",
        "power_label": "Mighty Watch Punch",
        "tagline": "Aryanagar kid superhero with power watch",
        "accent": "#E8B828",
    },
}

ALIASES: Dict[str, str] = {
    "doraemon": "doraemon",
    "shinchan": "shinchan",
    "shin-chan": "shinchan",
    "ninjahattori": "ninjahattori",
    "ninja-hattori": "ninjahattori",
    "hattori": "ninjahattori",
    "chhotabheem": "chhotabheem",
    "chhota-bheem": "chhotabheem",
    "bheem": "chhotabheem",
    "keymonache": "keymonache",
    "keymon-ache": "keymonache",
    "keymon": "keymonache",
    "mightyraju": "mightyraju",
    "mighty-raju": "mightyraju",
    "raju": "mightyraju",
}


def resolve_character_name(raw: str) -> Optional[str]:
    """Normalize a user-supplied character name or alias to its canonical key."""
    cleaned = raw.strip().lower().replace("_", "-")
    if cleaned.startswith("cartoon-"):
        cleaned = cleaned[len("cartoon-"):]
    elif cleaned.startswith("spawn-"):
        cleaned = cleaned[len("spawn-"):]
    return ALIASES.get(cleaned)


def load_gif_frames(path: str | Path) -> List[Tuple[Image.Image, int]]:
    """Decode an animated GIF into [(RGBA Image, duration_ms), ...]."""
    frames: List[Tuple[Image.Image, int]] = []
    with Image.open(path) as im:
        for frame in ImageSequence.Iterator(im):
            rgba = frame.convert("RGBA").copy()
            dur = max(40, int(frame.info.get("duration") or 90))
            frames.append((rgba, dur))
    return frames


def _draw_star(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    outer_r: float,
    inner_r: float,
    points: int,
    rotation: float,
    fill: Tuple[int, int, int, int],
    outline: Tuple[int, int, int, int],
    outline_w: float,
    S: int,
    highlight: Optional[Tuple[int, int, int, int]] = None,
) -> None:
    verts = []
    for i in range(points * 2):
        ang = rotation + i * (math.pi / points) - math.pi / 2.0
        rad = outer_r if i % 2 == 0 else inner_r
        verts.append(((cx + math.cos(ang) * rad) * S, (cy + math.sin(ang) * rad) * S))
    draw.polygon(verts, fill=fill)
    if highlight is not None and inner_r >= 1.4:
        hr = inner_r * 0.55
        draw.ellipse(((cx - hr) * S, (cy - hr) * S, (cx + hr) * S, (cy + hr) * S), fill=highlight)
    if outline[3] > 0 and outline_w > 0:
        draw.line(verts + [verts[0]], fill=outline, width=max(1, int(round(outline_w * S))), joint="curve")


def _draw_tapered_trail(
    draw: ImageDraw.ImageDraw,
    pts: List[Tuple[float, float]],
    max_width: float,
    color: Tuple[int, int, int, int],
    S: int,
) -> None:
    if len(pts) < 2:
        return
    n = len(pts) - 1
    for i in range(n):
        u = (i + 0.5) / n
        w = max(0.8, max_width * math.sin(u * math.pi))
        p0 = (pts[i][0] * S, pts[i][1] * S)
        p1 = (pts[i + 1][0] * S, pts[i + 1][1] * S)
        draw.line([p0, p1], fill=color, width=max(1, int(round(w * S))))


def draw_cartoon_emote(
    canvas: Image.Image,
    emote: Optional[str],
    progress: float,
    facing_right: bool = True,
) -> None:
    """Draw smooth 4x-supersampled cartoon powers and ambient emotes onto an RGBA canvas."""
    if not emote:
        return

    out_w, out_h = canvas.size
    w, h = 128, 128
    p = min(1.0, max(0.0, progress))
    S = 4

    if emote in ("bamboo_copter", "chocobi_party", "shuriken_storm", "laddoo_boost", "toyland_sparkles", "mighty_punch"):
        alpha = 255
    elif p < 0.18:
        alpha = int(255 * (p / 0.18))
    elif p > 0.80:
        alpha = int(255 * max(0.0, (1.0 - p) / 0.20))
    else:
        alpha = 255

    if alpha <= 5:
        return

    overlay = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay, "RGBA")

    if emote == "bamboo_copter":
        cx = w * 0.5
        cy = 34.0 - math.sin(p * math.pi) * 5.0
        blade = 4.0 + abs(math.cos(p * math.tau * 6.0)) * 14.0
        draw.line([(cx * S, (cy + 6.0) * S), (cx * S, cy * S)], fill=(184, 134, 24, 255), width=max(2, int(2.2 * S)))
        draw.line(
            [((cx - blade) * S, cy * S), ((cx + blade) * S, cy * S)],
            fill=(164, 108, 12, 255),
            width=max(2, int(3.4 * S)),
        )
        draw.line(
            [((cx - blade) * S, cy * S), ((cx + blade) * S, cy * S)],
            fill=(255, 224, 66, 255),
            width=max(2, int(1.9 * S)),
        )
        draw.ellipse(((cx - 2.2) * S, (cy - 2.2) * S, (cx + 2.2) * S, (cy + 2.2) * S), fill=(255, 248, 180, 255))
        for idx in range(4):
            ang = p * math.tau * 1.5 + idx * (math.pi / 2.0)
            sx = cx + math.cos(ang) * 28.0
            sy = h * 0.55 + math.sin(ang) * 17.0
            _draw_star(
                draw, sx, sy, 4.6, 1.5, 4, ang,
                (118, 226, 255, 250), (24, 118, 212, 240), 0.75, S,
                highlight=(255, 255, 245, 255),
            )

    elif emote == "chocobi_party":
        for idx in range(4):
            sp = (p * 1.6 + idx * 0.25) % 1.0
            sa = int(255 * math.sin(sp * math.pi))
            if sa > 12:
                sx = w * (0.20 + idx * 0.20) + math.sin(sp * math.tau + idx) * 5.0
                sy = 34.0 - sp * 20.0
                col = (255, 114, 178, sa) if idx % 2 == 0 else (255, 218, 72, sa)
                out = (178, 32, 98, sa) if idx % 2 == 0 else (168, 102, 16, sa)
                _draw_star(draw, sx, sy, 5.2, 2.1, 5, sp * 3.0 + idx, col, out, 0.85, S)

    elif emote == "shuriken_storm":
        direction = 1.0 if facing_right else -1.0
        ox = w * (0.58 if facing_right else 0.42)
        oy = h * 0.50
        for idx, y_off in enumerate((-9.0, 5.0)):
            lp = p * 1.5 - idx * 0.16
            if lp <= 0.0 or lp > 1.0:
                continue
            sx = ox + direction * lp * 46.0
            sy = oy + y_off
            _draw_tapered_trail(draw, [(sx - direction * 18.0, sy), (sx - direction * 8.0, sy), (sx, sy)], 2.8, (118, 226, 255, 180), S)
            _draw_star(
                draw, sx, sy, 6.2, 2.1, 4, lp * math.tau * 3.0,
                (212, 222, 238, 255), (42, 52, 74, 255), 1.0, S,
                highlight=(255, 255, 255, 255),
            )

    elif emote == "laddoo_boost":
        cx, cy = w * 0.5, h * 0.52
        aura_r = 30.0 + math.sin(p * math.tau * 3.0) * 4.0
        draw.ellipse(
            ((cx - aura_r) * S, (cy - aura_r * 0.85) * S, (cx + aura_r) * S, (cy + aura_r * 0.85) * S),
            outline=(255, 198, 48, 165),
            width=max(2, int(3.0 * S)),
        )
        for lx_off, delay in ((-26.0, 0.0), (26.0, 0.25)):
            lp = (p * 1.6 - delay) % 1.0
            la = int(255 * math.sin(lp * math.pi))
            if la > 15:
                lx = cx + lx_off
                ly = h * 0.44 - lp * 16.0
                r = 4.6
                draw.ellipse(
                    ((lx - r) * S, (ly - r) * S, (lx + r) * S, (ly + r) * S),
                    fill=(246, 178, 36, la),
                    outline=(158, 86, 14, la),
                    width=max(1, int(1.1 * S)),
                )
        for idx in range(4):
            ang = p * math.tau * 2.0 + idx * (math.pi / 2.0)
            _draw_star(
                draw, cx + math.cos(ang) * 32.0, cy + math.sin(ang) * 24.0,
                4.8, 1.6, 4, ang,
                (255, 224, 68, 250), (196, 108, 14, 240), 0.8, S,
            )

    elif emote == "toyland_sparkles":
        cx, cy = w * 0.5, h * 0.48
        for idx in range(5):
            ang = p * math.tau * 1.8 + idx * (math.tau / 5.0)
            rad = 26.0 + math.sin(p * math.pi) * 8.0
            bx = cx + math.cos(ang) * rad
            by = cy + math.sin(ang) * rad * 0.72
            if idx % 2 == 0:
                _draw_star(
                    draw, bx, by, 5.0, 1.7, 4, ang,
                    (118, 226, 255, 250), (24, 114, 212, 240), 0.8, S,
                    highlight=(255, 255, 255, 255),
                )
            else:
                r = 3.8
                draw.ellipse(
                    ((bx - r) * S, (by - r) * S, (bx + r) * S, (by + r) * S),
                    fill=(255, 224, 72, 235),
                    outline=(182, 116, 18, 235),
                    width=max(1, int(1.0 * S)),
                )

    elif emote == "mighty_punch":
        direction = 1.0 if facing_right else -1.0
        ox = w * (0.64 if facing_right else 0.36)
        oy = h * 0.52
        ring_r = 6.0 + math.sin(p * math.tau * 3.0) * 2.5
        draw.ellipse(
            ((ox - ring_r) * S, (oy - ring_r) * S, (ox + ring_r) * S, (oy + ring_r) * S),
            outline=(86, 236, 255, 235),
            width=max(2, int(2.0 * S)),
        )
        if p >= 0.20:
            bp = (p - 0.20) / 0.80
            bx = ox + direction * min(38.0, bp * 54.0)
            _draw_tapered_trail(draw, [(ox, oy), (bx, oy)], 5.2, (255, 214, 52, 225), S)
            _draw_star(
                draw, bx, oy, 10.5, 4.4, 6, bp * 3.0,
                (255, 224, 66, 255), (218, 34, 42, 255), 1.2, S,
                highlight=(255, 252, 220, 255),
            )

    elif emote == "zzz":
        zx = (w * 0.66 + p * 10.0) * S
        zy = (28.0 - p * 16.0) * S
        sz = 8.0 * S
        pts = [(zx, zy), (zx + sz, zy), (zx, zy + sz), (zx + sz, zy + sz)]
        draw.line(pts, fill=(36, 72, 132, alpha), width=max(2, int(2.6 * S)), joint="curve")
        draw.line(pts, fill=(176, 226, 255, alpha), width=max(1, int(1.4 * S)), joint="curve")

    elif emote == "dust":
        dx = w * (0.24 if facing_right else 0.76) + (-p * 9.0 if facing_right else p * 9.0)
        dy = h * 0.82 - p * 5.0
        r = max(1.8, 5.0 - p * 2.4)
        col = (242, 238, 232, int(alpha * 0.75))
        draw.ellipse(((dx - r) * S, (dy - r) * S, (dx + r) * S, (dy + r) * S), fill=col)

    elif emote == "sparkle":
        _draw_star(
            draw, w * 0.74, 22.0 - p * 10.0, 5.8, 2.0, 4, p * 2.0,
            (255, 228, 74, alpha), (176, 108, 16, alpha), 0.9, S,
        )

    else:
        return

    downsampled = overlay.resize((out_w, out_h), Image.Resampling.LANCZOS)
    canvas.alpha_composite(downsampled)


def render_pet_frame(
    frame_rgba: Image.Image,
    *,
    facing_right: bool,
    view: str = "front",
    depth_scale: float = 1.0,
    offset_x: float = 0.0,
    offset_y: float = 0.0,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
    tilt_deg: float = 0.0,
    emote: Optional[str] = None,
    emote_progress: float = 0.0,
    canvas_size: int = CANVAS_SIZE,
    sprite_size: int = SPRITE_SIZE,
) -> Image.Image:
    """Composite a single character frame with 3D orientation, scaling, tilt, and cartoon VFX."""
    needs_flip = (view != "back" and facing_right) or (view == "back" and not facing_right)
    img = frame_rgba.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if needs_flip else frame_rgba

    fw, fh = img.size
    base_scale = min(sprite_size / fw, sprite_size / fh) * depth_scale
    nw = max(4, min(canvas_size - 8, round(fw * base_scale * scale_x)))
    nh = max(4, min(canvas_size - 8, round(fh * base_scale * scale_y)))
    scaled = img.resize((nw, nh), Image.Resampling.NEAREST)

    if abs(tilt_deg) >= 1.0:
        scaled = scaled.rotate(-tilt_deg, resample=Image.Resampling.NEAREST, expand=True)

    sw, sh = scaled.size
    canvas = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    ground_y = round(canvas_size * ((canvas_size - 14.0) / canvas_size))
    px = max(0, min(canvas_size - sw, round((canvas_size - sw) / 2.0 + offset_x)))
    py = max(0, min(canvas_size - sh, round(ground_y - sh + offset_y)))
    canvas.paste(scaled, (px, py), scaled)

    draw_cartoon_emote(canvas, emote, emote_progress, facing_right=facing_right)
    return canvas

