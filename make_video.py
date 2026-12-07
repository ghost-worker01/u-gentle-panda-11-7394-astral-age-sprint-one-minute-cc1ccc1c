#!/usr/bin/env python3
"""
make_video.py — builds "ASTRAL AGE", a 45-second vertical pilot for the
80s New Age space-magic fantasy series (make.fun bounty
u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c).

Everything is 100% original and procedural: nebulae, stars, chrome
geometry, sigils and the hooded traveller are drawn with PIL/numpy from
seeded randomness; the synth-pad soundtrack is summed sine chords made
with ffmpeg aevalsrc. No borrowed footage, art, music, logos or people.

Pipeline:
  1. draw all assets (PNG, RGBA where needed) into ./assets/
  2. render 8 shots x 5.625 s with ffmpeg (zoompan / rotate / overlay)
  3. concat the shots + synth-pad audio -> video.mp4 (720x1280, 30 fps,
     H.264 CRF 23, AAC 128k, 45.07 s)

Run:  python3 make_video.py        (needs ffmpeg + ffprobe on PATH)
"""
import math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(ROOT, "assets")
SHOTS = os.path.join(ROOT, "shots")
W, H = 720, 1280
FPS = 30
SHOT_S = 5.625
FRAMES = 169                      # 169 frames @30fps = 5.6333 s per shot
N_SHOTS = 8

BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

os.makedirs(ASSETS, exist_ok=True)
os.makedirs(SHOTS, exist_ok=True)


# ---------------------------------------------------------------- helpers
def run(cmd, **kw):
    print("  $", " ".join(cmd[:2]), "...", cmd[-1] if cmd else "")
    subprocess.run(cmd, check=True, **kw)


def lut_from_stops(stops):
    """stops: [(pos 0..1, (r,g,b)), ...] -> (256,3) uint8 lookup table."""
    xs = [s[0] * 255 for s in stops]
    lut = np.zeros((256, 3), dtype=np.uint8)
    for ch in range(3):
        ys = [s[1][ch] for s in stops]
        lut[:, ch] = np.interp(np.arange(256), xs, ys)
    return lut


def screen(a, b):
    """screen blend of two float arrays in 0..1"""
    return 1.0 - (1.0 - a) * (1.0 - b)


def cloud_layer(rng, small_w, small_h, blur, gamma, lut, weight):
    noise = rng.random((small_h, small_w))
    img = (Image.fromarray((noise * 255).astype("uint8"))
           .resize((W, H), Image.BICUBIC)
           .filter(ImageFilter.GaussianBlur(blur)))
    arr = np.asarray(img).astype(np.float32) / 255.0
    arr = np.power(arr, gamma)
    idx = (arr * 255).astype(np.uint8)
    rgb = lut[idx].astype(np.float32) / 255.0
    return rgb * weight


def star_overlay(rng, n=380, n_bright=22):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for _ in range(n):
        x = rng.uniform(0, W); y = rng.uniform(0, H)
        r = rng.choice([1, 1, 1, 2, 2, 3])
        a = int(rng.uniform(90, 255))
        c = [(255, 255, 255), (200, 240, 255), (255, 220, 240),
             (255, 244, 200)][int(rng.integers(0, 4))]
        d.ellipse([x - r, y - r, x + r, y + r], fill=c + (a,))
    for _ in range(n_bright):
        x = rng.uniform(20, W - 20); y = rng.uniform(20, H - 20)
        L = rng.uniform(7, 16)
        d.line([x - L, y, x + L, y], fill=(255, 255, 255, 220), width=1)
        d.line([x, y - L, x, y + L], fill=(255, 255, 255, 220), width=1)
        d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 255, 255, 255))
    return ov


def text_png(name, text, size, fill, glow, spacing=6, glow_blur=10):
    """Letterspaced glowing text, transparent PNG, full 720 wide."""
    font = ImageFont.truetype(BOLD, size)
    widths = [font.getlength(ch) for ch in text]
    total = sum(widths) + spacing * (len(text) - 1)
    th = font.getbbox(text)[3] + 20
    img = Image.new("RGBA", (W, th + 30), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = (W - total) / 2
    y = 12
    for ch, wch in zip(text, widths):
        d.text((x, y), ch, font=font, fill=fill)
        x += wch + spacing
    glow_img = Image.new("RGBA", img.size, (0, 0, 0, 0))
    dg = ImageDraw.Draw(glow_img)
    x = (W - total) / 2
    for ch, wch in zip(text, widths):
        dg.text((x, y), ch, font=font, fill=glow + (255,))
        x += wch + spacing
    glow_img = glow_img.filter(ImageFilter.GaussianBlur(glow_blur))
    out = Image.alpha_composite(glow_img, img)
    out.save(os.path.join(ASSETS, name))
    return out


# ---------------------------------------------------------------- nebulae
def make_nebula(name, seed, bg_top, bg_bot, clouds):
    rng = np.random.default_rng(seed)
    base = np.zeros((H, W, 3), dtype=np.float32)
    t = np.linspace(0, 1, H)[:, None, None]
    top = np.array(bg_top, dtype=np.float32) / 255.0
    bot = np.array(bg_bot, dtype=np.float32) / 255.0
    base[:] = top * (1 - t) + bot * t
    for (sw, sh, blur, gamma, stops, weight) in clouds:
        lut = lut_from_stops(stops)
        layer = cloud_layer(rng, sw, sh, blur, gamma, lut, weight)
        base = screen(base, layer)
    img = Image.fromarray((np.clip(base, 0, 1) * 255).astype("uint8"), "RGB")
    img = img.filter(ImageFilter.GaussianBlur(1.2))
    img.save(os.path.join(ASSETS, name))
    return img


PURPLE = [(0.0, (0, 0, 0)), (0.35, (70, 20, 120)), (0.7, (150, 40, 180)),
          (1.0, (255, 120, 220))]
TEAL = [(0.0, (0, 0, 0)), (0.35, (0, 60, 90)), (0.7, (0, 180, 190)),
        (1.0, (190, 255, 240))]
MAGENTA = [(0.0, (0, 0, 0)), (0.4, (120, 10, 90)), (0.75, (230, 40, 150)),
           (1.0, (255, 190, 230))]
VIOLET = [(0.0, (0, 0, 0)), (0.4, (40, 20, 110)), (0.75, (110, 70, 220)),
          (1.0, (220, 200, 255))]
EMBER = [(0.0, (0, 0, 0)), (0.4, (110, 40, 10)), (0.75, (230, 120, 50)),
         (1.0, (255, 220, 170))]


def build_assets():
    print("== assets ==")
    make_nebula("nebula1.png", 11, (10, 4, 26), (26, 8, 48), [
        (48, 84, 42, 1.9, PURPLE, 0.85),
        (60, 105, 55, 2.0, TEAL, 0.55),
        (36, 64, 30, 1.7, MAGENTA, 0.6),
        (90, 150, 70, 2.2, VIOLET, 0.5),
    ])
    make_nebula("nebula2.png", 77, (4, 8, 30), (20, 6, 44), [
        (52, 92, 46, 1.9, TEAL, 0.8),
        (44, 76, 36, 1.8, PURPLE, 0.7),
        (70, 120, 60, 2.1, VIOLET, 0.55),
        (30, 52, 26, 1.6, EMBER, 0.4),
    ])
    rng = np.random.default_rng(5)
    star_overlay(rng).save(os.path.join(ASSETS, "stars.png"))
    build_traveller()
    build_sigil()
    build_gem()
    build_ring()
    build_crystal()
    build_grid()
    build_floor()
    build_constellation()
    build_planet()
    build_streak()
    # thin glowing horizon line for the grid-walk shot
    hz = Image.new("RGBA", (W, 12), (0, 0, 0, 0))
    dh = ImageDraw.Draw(hz)
    dh.line([0, 6, W, 6], fill=(140, 250, 255, 255), width=3)
    hz = hz.filter(ImageFilter.GaussianBlur(3))
    hz.save(os.path.join(ASSETS, "horizon.png"))
    text_png("title.png", "ASTRAL AGE", 82, (255, 255, 255),
             (255, 46, 166), spacing=10)
    text_png("subtitle.png", "ONE MINUTE OF STAR MAGIC", 30, (210, 245, 255),
             (0, 200, 220), spacing=5, glow_blur=8)
    text_png("subtitle2.png", "THE JOURNEY BEGINS", 30, (255, 230, 250),
             (255, 46, 166), spacing=5, glow_blur=8)
    print("   assets done")


# ---------------------------------------------------------------- traveller
def build_traveller():
    """Hooded traveller silhouette with cyan/magenta rim light, glowing
    eyes and a staff topped by a light orb. Canvas 560x1050."""
    w, h = 560, 1050
    cx = 280
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    # cloak with wavy hem
    hem = []
    for x in range(150, 411, 10):
        hem.append((x, 1040 + 8 * math.sin(x / 28.0)))
    pts = [(cx, 330), (205, 380), (185, 560), (170, 760)] + hem + \
          [(390, 760), (375, 560), (355, 380)]
    d.polygon(pts, fill=255)
    # shoulders + hood
    d.ellipse([190, 320, 370, 440], fill=255)
    d.ellipse([198, 150, 362, 372], fill=255)
    d.polygon([(cx, 52), (206, 215), (354, 215)], fill=255)
    # staff (right side)
    d.line([432, 300, 448, 1050], fill=255, width=11)
    # chest sigil emblem
    d.ellipse([cx - 26, 448, cx + 26, 500], outline=255, width=5)
    d.polygon([(cx, 462), (cx + 14, 490), (cx - 14, 490)], fill=255)

    def shifted(dx, dy):
        m = Image.new("L", (w, h), 0)
        m.paste(mask, (dx, dy))
        return m

    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for dx, color, blur in [(-6, (255, 46, 166), 9), (6, (0, 229, 199), 9)]:
        glow = Image.new("RGBA", (w, h), color + (0,))
        glow.putalpha(shifted(dx, 0).filter(ImageFilter.GaussianBlur(blur)))
        canvas = Image.alpha_composite(canvas, glow)
    body = Image.new("RGBA", (w, h), (7, 4, 15, 255))
    body.putalpha(mask)
    canvas = Image.alpha_composite(canvas, body)
    # face void + glowing eyes
    d2 = ImageDraw.Draw(canvas)
    d2.ellipse([238, 192, 322, 330], fill=(3, 2, 8, 255))
    for ex in (264, 296):
        glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        dg = ImageDraw.Draw(glow)
        dg.ellipse([ex - 7, 248, ex + 7, 262], fill=(140, 250, 255, 255))
        glow = glow.filter(ImageFilter.GaussianBlur(5))
        canvas = Image.alpha_composite(canvas, glow)
        d2.ellipse([ex - 4, 251, ex + 4, 259], fill=(230, 255, 255, 255))
    # staff orb
    orb = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    do = ImageDraw.Draw(orb)
    do.ellipse([408, 248, 468, 308], fill=(190, 250, 255, 255))
    orb = orb.filter(ImageFilter.GaussianBlur(14))
    canvas = Image.alpha_composite(canvas, orb)
    d2.ellipse([418, 258, 458, 298], fill=(240, 255, 255, 255))
    d2.ellipse([428, 268, 448, 288], fill=(255, 255, 255, 255))
    canvas.save(os.path.join(ASSETS, "traveller.png"))


# ---------------------------------------------------------------- sigil
def build_sigil():
    """Glowing rune circle. Canvas 640x640."""
    s = 640
    cx = cy = 320
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cyan = (125, 249, 255, 255)
    mag = (255, 90, 200, 255)
    for r, col, wd in [(298, cyan, 6), (268, cyan, 3), (200, mag, 4),
                       (150, cyan, 3), (42, cyan, 5)]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=wd)
    for k in range(24):
        a = 2 * math.pi * k / 24
        x1 = cx + 272 * math.cos(a); y1 = cy + 272 * math.sin(a)
        x2 = cx + 292 * math.cos(a); y2 = cy + 292 * math.sin(a)
        d.line([x1, y1, x2, y2], fill=cyan, width=3)
    # runes around the ring (DejaVu Sans covers Runic; fallback glyphs)
    font = ImageFont.truetype(REG, 44)
    runes = "ᚠᚢᚦᚨᚱᚲᚷᚹᚺᚾᛁᛃ"
    if font.getmask(runes[0]).getbbox() is None:
        runes = "△◇○✦△◇○✦△◇○✦"
    for k, ch in enumerate(runes):
        a = 2 * math.pi * k / len(runes) - math.pi / 2
        x = cx + 234 * math.cos(a); y = cy + 234 * math.sin(a)
        wch = font.getlength(ch)
        d.text((x - wch / 2, y - 22), ch, font=font, fill=mag)
    # inner star: two triangles
    for pts, col in [([(cx, cy - 140), (cx + 121, cy + 70), (cx - 121, cy + 70)], cyan),
                     ([(cx, cy + 140), (cx + 121, cy - 70), (cx - 121, cy - 70)], mag)]:
        d.polygon(pts, outline=col, width=5)
    d.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=(255, 255, 255, 255))
    glow = img.filter(ImageFilter.GaussianBlur(10))
    out = Image.alpha_composite(glow, img)
    out.save(os.path.join(ASSETS, "sigil.png"))


# ---------------------------------------------------------------- chrome gem
def facet_gradient(mask, direction, c_hi, c_lo):
    """Fill a boolean mask with a linear metallic gradient."""
    ys, xs = np.mgrid[0:640, 0:640]
    t = (xs * direction[0] + ys * direction[1]) / 640.0
    t = (t - t.min()) / (t.max() - t.min() + 1e-9)
    hi = np.array(c_hi, dtype=np.float32)
    lo = np.array(c_lo, dtype=np.float32)
    rgb = lo[None, None, :] * (1 - t[..., None]) + hi[None, None, :] * t[..., None]
    # metallic bands
    bands = 0.82 + 0.18 * np.sin(t * math.pi * 5.0)
    rgb = rgb * bands[..., None]
    out = np.zeros((640, 640, 4), dtype=np.uint8)
    out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[..., 3] = (mask * 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def build_gem():
    """Chrome octahedron gem, 640x640."""
    s = 640
    cx, cy = 320, 320
    top, left, right, bot = (320, 60), (140, 320), (500, 320), (320, 580)
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    facets = [
        ([top, left, (cx, cy)], (-0.7, -0.7), (232, 246, 255), (125, 216, 255)),
        ([top, (cx, cy), right], (0.7, -0.7), (255, 215, 242), (255, 122, 217)),
        ([left, bot, (cx, cy)], (-0.7, 0.7), (157, 184, 214), (58, 74, 107)),
        ([(cx, cy), right, bot], (0.7, 0.7), (201, 166, 255), (90, 46, 166)),
    ]
    for pts, direction, hi, lo in facets:
        m = Image.new("L", (s, s), 0)
        ImageDraw.Draw(m).polygon(pts, fill=255)
        img = Image.alpha_composite(
            img, facet_gradient(np.asarray(m) > 0, direction, hi, lo))
    d = ImageDraw.Draw(img)
    for a, b in [(top, left), (top, right), (left, bot), (right, bot),
                 (top, (cx, cy)), (left, (cx, cy)), (right, (cx, cy)),
                 (bot, (cx, cy)), (left, right)]:
        d.line([a, b], fill=(255, 255, 255, 230), width=3)
    d.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=(255, 255, 255, 255))
    glow = img.filter(ImageFilter.GaussianBlur(12))
    out = Image.alpha_composite(glow, img)
    out.save(os.path.join(ASSETS, "gem.png"))


def build_ring():
    """Chrome torus ring (tilted ellipse), metallic bands by angle."""
    w, h = 720, 400
    cx, cy, rx, ry = 360, 200, 300, 92
    ys, xs = np.mgrid[0:h, 0:w]
    ex = (xs - cx) / rx
    ey = (ys - cy) / ry
    r = np.sqrt(ex ** 2 + ey ** 2)
    mask = (np.abs(r - 1.0) < 0.045).astype(np.float32)
    ang = np.arctan2(ey, ex)
    bright = 0.55 + 0.45 * np.sin(ang * 3.0)
    tint = np.zeros((h, w, 3), dtype=np.float32)
    tint[..., 0] = 200 + 55 * np.sin(ang)
    tint[..., 1] = 220 + 35 * np.sin(ang + 2.1)
    tint[..., 2] = 255
    rgb = tint * bright[..., None]
    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[..., 3] = (mask * 255).astype(np.uint8)
    img = Image.fromarray(out, "RGBA")
    img.save(os.path.join(ASSETS, "ring.png"))


# ---------------------------------------------------------------- crystal
def build_crystal():
    """Tall chrome crystal obelisk, 480x1080."""
    w, h = 480, 1080
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    pts = [(240, 40), (360, 190), (360, 920), (240, 1040), (120, 920),
           (120, 190)]
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    ys, xs = np.mgrid[0:h, 0:w]
    t = xs / w
    rgb = np.zeros((h, w, 3), dtype=np.float32)
    rgb[..., 0] = 90 + 140 * t
    rgb[..., 1] = 140 + 110 * np.sin(t * math.pi)
    rgb[..., 2] = 220 + 35 * (1 - t)
    rgb *= (0.85 + 0.15 * np.sin(ys / 37.0))[..., None]
    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[..., 3] = (np.asarray(m) > 0).astype(np.uint8) * 255
    img = Image.alpha_composite(img, Image.fromarray(out, "RGBA"))
    d = ImageDraw.Draw(img)
    for a, b in zip(pts, pts[1:] + pts[:1]):
        d.line([a, b], fill=(255, 255, 255, 220), width=3)
    d.line([(240, 40), (240, 1040)], fill=(255, 255, 255, 160), width=2)
    glow = img.filter(ImageFilter.GaussianBlur(12))
    out2 = Image.alpha_composite(glow, img)
    out2.save(os.path.join(ASSETS, "crystal.png"))


# ---------------------------------------------------------------- grid / floor
def build_grid():
    """Perspective synthwave grid, 720x640, vertical tile period 320 px."""
    w, h = 720, 640
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cy_col = (0, 229, 199, 255)
    # horizontal lines: two tile periods of 320 px
    for base in (0, 320):
        for k in range(8):
            y = base + 320 * (1 - 0.72 ** k)
            if y >= 640:
                break
            a = int(60 + 195 * (y % 320) / 320)
            d.line([0, y, w, y], fill=cy_col[:3] + (a,), width=2)
    for i in range(11):
        x_bot = 360 + (i - 5) * 150
        d.line([360, 0, x_bot, h], fill=(0, 229, 199, 170), width=2)
    glow = img.filter(ImageFilter.GaussianBlur(4))
    out = Image.alpha_composite(glow, img)
    out.save(os.path.join(ASSETS, "grid.png"))


def build_floor():
    img = Image.new("RGBA", (W, 640), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for y in range(640):
        a = int(235 - 120 * (y / 640))
        d.line([0, y, W, y], fill=(8, 3, 18, a))
    img.save(os.path.join(ASSETS, "floor.png"))


# ---------------------------------------------------------------- constellation
def build_constellation():
    w, h = 720, 900
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pts = [(360, 110), (250, 300), (470, 300), (180, 520), (360, 430),
           (540, 520), (280, 700), (440, 700), (360, 820)]
    edges = [(0, 1), (0, 2), (1, 3), (2, 5), (1, 4), (2, 4), (3, 6),
             (5, 7), (4, 6), (4, 7), (6, 8), (7, 8), (3, 4), (5, 4)]
    for a, b in edges:
        d.line([pts[a], pts[b]], fill=(150, 220, 255, 170), width=2)
    for (x, y) in pts:
        d.line([x - 12, y, x + 12, y], fill=(255, 255, 255, 230), width=1)
        d.line([x, y - 12, x, y + 12], fill=(255, 255, 255, 230), width=1)
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(255, 255, 255, 255))
    d.ellipse([60, 40, 660, 860], outline=(125, 249, 255, 90), width=2)
    glow = img.filter(ImageFilter.GaussianBlur(5))
    out = Image.alpha_composite(glow, img)
    out.save(os.path.join(ASSETS, "constellation.png"))


def build_planet():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cx, cy, r = 360, 380, 175
    ys, xs = np.mgrid[0:H, 0:W]
    dist = np.sqrt((xs - cx) ** 2 + (ys - cy) ** 2)
    disc = (dist <= r).astype(np.float32)
    shade = np.clip(0.35 + 0.65 * (1 - (xs - cx + r) / (2 * r)), 0, 1)
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[..., 0] = 40 + 120 * shade
    rgb[..., 1] = 140 + 110 * shade
    rgb[..., 2] = 190 + 60 * shade
    # bands
    rgb[..., 1] += 25 * np.sin(ys / 23.0) * disc
    out = np.zeros((H, W, 4), dtype=np.uint8)
    out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[..., 3] = (disc * 255).astype(np.uint8)
    img = Image.alpha_composite(img, Image.fromarray(out, "RGBA"))
    d = ImageDraw.Draw(img)
    # ring: back half, then front arc
    d.ellipse([cx - 265, cy - 60, cx + 265, cy + 60],
              outline=(200, 240, 255, 200), width=9)
    d.arc([cx - 265, cy - 60, cx + 265, cy + 60], start=15, end=165,
          fill=(230, 250, 255, 230), width=9)
    glow = img.filter(ImageFilter.GaussianBlur(8))
    out2 = Image.alpha_composite(glow, img)
    out2.save(os.path.join(ASSETS, "planet.png"))


def build_streak():
    w, h = 320, 60
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(300, 26), (60, 30), (20, 34), (300, 34)], fill=(255, 255, 255, 255))
    d.ellipse([292, 18, 316, 42], fill=(255, 255, 255, 255))
    glow = img.filter(ImageFilter.GaussianBlur(6))
    out = Image.alpha_composite(glow, img)
    out.save(os.path.join(ASSETS, "streak.png"))


# ---------------------------------------------------------------- shots
def A(p):
    return os.path.join(ASSETS, p)


def shot_cmd(idx, inputs, filt, out):
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for path in inputs:
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", str(SHOT_S),
                "-i", path]
    cmd += ["-filter_complex", filt, "-map", "[out]",
            "-frames:v", str(FRAMES),
            "-c:v", "libx264", "-crf", "18", "-preset", "medium",
            "-pix_fmt", "yuv420p", "-r", str(FPS), out]
    return cmd


def zoom(bg, zexpr, xexpr=None, yexpr=None):
    z = f"zoompan=z='{zexpr}':d=1:s={W}x{H}:fps={FPS}"
    if xexpr:
        z += f":x='{xexpr}'"
    if yexpr:
        z += f":y='{yexpr}'"
    return f"[0:v]{z}[bg]"


def overlay_chain(base, layers):
    """layers: list of (filter_label, x, y) applied in order."""
    cur = base
    filt = ""
    for i, (lbl, x, y) in enumerate(layers):
        nxt = f"o{i}"
        filt += f"[{cur}][{lbl}]overlay=x={x}:y={y}[{nxt}];"
        cur = nxt
    return filt, cur


def render_shots():
    print("== shots ==")
    # ---- shot 0: opening — traveller + sigil halo + title
    filt = (
        zoom("nebula1.png", "1+0.06*on/168") + ";"
        "[1:v]format=rgba,fade=t=in:st=0:d=2:alpha=1[stars];"
        "[2:v]format=rgba,rotate=a='0.15*t':fillcolor=black@0,scale=420:420[sg];"
        "[3:v]scale=470:882[tr];"
        "[4:v]format=rgba,fade=t=in:st=0.8:d=1.2:alpha=1[ti];"
        "[5:v]format=rgba,fade=t=in:st=1.6:d=1.2:alpha=1[sub];"
    )
    f2, last = overlay_chain("bg", [
        ("stars", 0, 0), ("sg", 150, 330),
        ("tr", 125, "'398+6*sin(2*t)'"), ("ti", 0, 90), ("sub", 0, 300)])
    filt += f2 + f"[{last}]format=yuv420p[out]"
    run(shot_cmd(0, [A("nebula1.png"), A("stars.png"), A("sigil.png"),
                    A("traveller.png"), A("title.png"), A("subtitle.png")],
                 filt, os.path.join(SHOTS, "shot0.mp4")))

    # ---- shot 1: chrome gem + spinning ring + grid floor + meteor
    filt = (
        zoom("nebula2.png", "1.12-0.06*on/168") + ";"
        "[1:v]format=rgba,fade=t=in:st=0:d=1.5:alpha=1[stars];"
        "[2:v]scale=w='560*(1+0.04*sin(t*1.5))':h=-1:eval=frame[gem];"
        "[3:v]format=rgba,rotate=a='0.5*t':fillcolor=black@0[ring];"
        "[4:v]format=rgba,fade=t=in:st=0.5:d=1:alpha=1[grid];"
        "[5:v]format=rgba,fade=t=in:st=0.5:d=0.5:alpha=1,"
        "fade=t=out:st=3.5:d=0.8:alpha=1[met];"
    )
    f2, last = overlay_chain("bg", [
        ("stars", 0, 0), ("grid", 0, 640), ("gem", "'(720-w)/2'", "'(1280-h)/2-60'"),
        ("ring", 0, "'(1280-400)/2-60+8*sin(t)'"),
        ("met", "'-320+260*t'", "'180+110*t'")])
    filt += f2 + f"[{last}]format=yuv420p[out]"
    run(shot_cmd(1, [A("nebula2.png"), A("stars.png"), A("gem.png"),
                    A("ring.png"), A("grid.png"), A("streak.png")],
                 filt, os.path.join(SHOTS, "shot1.mp4")))

    # ---- shot 2: nebula pan + ringed planet + meteor
    filt = (
        zoom("nebula2.png", "1.15", xexpr="(iw-iw/zoom)*on/168",
             yexpr="(ih-ih/zoom)/2") + ";"
        "[1:v]format=rgba,fade=t=in:st=0:d=1.5:alpha=1[stars];"
        "[2:v]format=rgba[pl];"
        "[3:v]format=rgba,fade=t=in:st=1.0:d=0.5:alpha=1,"
        "fade=t=out:st=4.0:d=0.8:alpha=1[met];"
        "[4:v]scale=224:420[tr];"
    )
    f2, last = overlay_chain("bg", [
        ("stars", 0, 0), ("pl", 0, "'-30+8*t'"), ("tr", 248, 860),
        ("met", "'-320+280*t'", "'700+90*t'")])
    filt += f2 + f"[{last}]format=yuv420p[out]"
    run(shot_cmd(2, [A("nebula2.png"), A("stars.png"), A("planet.png"),
                    A("streak.png"), A("traveller.png")],
                 filt, os.path.join(SHOTS, "shot2.mp4")))

    # ---- shot 3: sigil close-up, small traveller gazing up
    filt = (
        zoom("nebula1.png", "1+0.05*on/168") + ";"
        "[1:v]format=rgba,fade=t=in:st=0:d=1.5:alpha=1[stars];"
        "[2:v]format=rgba,rotate=a='0.12*t':fillcolor=black@0,"
        "scale=w='620*(1+0.03*sin(t*2))':h=-1:eval=frame[sg];"
        "[3:v]scale=224:420[tr];"
    )
    f2, last = overlay_chain("bg", [
        ("stars", 0, 0), ("sg", "'(720-w)/2'", "'(1280-h)/2-140'"),
        ("tr", 248, 860)])
    filt += f2 + f"[{last}]format=yuv420p[out]"
    run(shot_cmd(3, [A("nebula1.png"), A("stars.png"), A("sigil.png"),
                    A("traveller.png")],
                 filt, os.path.join(SHOTS, "shot3.mp4")))

    # ---- shot 4: grid walk — traveller crosses the synthwave floor
    filt = (
        zoom("nebula1.png", "1.05") + ";"
        "[1:v]format=rgba,fade=t=in:st=0:d=1.5:alpha=1[stars];"
        "[2:v]format=rgba[fl];"
        "[3:v]format=rgba[g0];[3:v]format=rgba[g1];[3:v]format=rgba[g2];"
        "[4:v]scale=336:630[tr];"
        "[5:v]format=rgba,rotate=a='0.1*t':fillcolor=black@0,"
        "scale=220:220,fade=t=in:st=0.5:d=1.5:alpha=1[sg];"
        "[6:v]format=rgba,fade=t=in:st=0.3:d=1:alpha=1[hz];"
    )
    f2, last = overlay_chain("bg", [
        ("stars", 0, 0), ("sg", 470, 110), ("fl", 0, 640),
        ("g0", 0, "'640+mod(90*t,320)-320'"),
        ("g1", 0, "'640+mod(90*t,320)'"),
        ("g2", 0, "'640+mod(90*t,320)+320'"),
        ("hz", 0, 634),
        ("tr", "'60+40*t'", "'1280-630-40+5*sin(t*5)'")])
    filt += f2 + f"[{last}]format=yuv420p[out]"
    run(shot_cmd(4, [A("nebula1.png"), A("stars.png"), A("floor.png"),
                    A("grid.png"), A("traveller.png"), A("sigil.png"),
                    A("horizon.png")],
                 filt, os.path.join(SHOTS, "shot4.mp4")))

    # ---- shot 5: chrome crystal + halo ring
    filt = (
        zoom("nebula2.png", "1+0.04*on/168") + ";"
        "[1:v]format=rgba,fade=t=in:st=0:d=1.5:alpha=1[stars];"
        "[2:v]scale=w='400*(1+0.03*sin(t*1.2))':h=-1:eval=frame[cr];"
        "[3:v]format=rgba,rotate=a='-0.6*t':fillcolor=black@0[ring];"
        "[4:v]format=rgba,colorchannelmixer=aa=0.45,fade=t=in:st=0.5:d=1:alpha=1[grid];"
    )
    f2, last = overlay_chain("bg", [
        ("stars", 0, 0), ("grid", 0, 640),
        ("cr", "'(720-w)/2'", 170),
        ("ring", 0, 560)])
    filt += f2 + f"[{last}]format=yuv420p[out]"
    run(shot_cmd(5, [A("nebula2.png"), A("stars.png"), A("crystal.png"),
                    A("ring.png"), A("grid.png")],
                 filt, os.path.join(SHOTS, "shot5.mp4")))

    # ---- shot 6: constellation + small traveller on the horizon
    filt = (
        zoom("nebula2.png", "1.1") + ";"
        "[1:v]format=rgba,fade=t=in:st=0:d=1.5:alpha=1[stars];"
        "[2:v]format=rgba,rotate=a='0.02*t':fillcolor=black@0,"
        "fade=t=in:st=0.5:d=2:alpha=1[cs];"
        "[3:v]scale=224:420[tr];"
        "[4:v]format=rgba,fade=t=in:st=1.5:d=0.5:alpha=1,"
        "fade=t=out:st=4.2:d=0.8:alpha=1[met];"
    )
    f2, last = overlay_chain("bg", [
        ("stars", 0, 0), ("cs", 0, 150), ("tr", 248, 860),
        ("met", "'-320+260*t'", "'300+80*t'")])
    filt += f2 + f"[{last}]format=yuv420p[out]"
    run(shot_cmd(6, [A("nebula2.png"), A("stars.png"),
                    A("constellation.png"), A("traveller.png"),
                    A("streak.png")],
                 filt, os.path.join(SHOTS, "shot6.mp4")))

    # ---- shot 7: finale — traveller returns, sigil flares, title
    filt = (
        zoom("nebula1.png", "1+0.10*on/168") + ";"
        "[1:v]format=rgba,fade=t=in:st=0:d=2:alpha=1[stars];"
        "[2:v]format=rgba,rotate=a='0.10*t':fillcolor=black@0,"
        "scale=w='520*(1+0.25*t/5.6)':h=-1:eval=frame,fade=t=in:st=0.3:d=1.5:alpha=1[sg];"
        "[3:v]scale=w='520*(1+0.05*t/5.6)':h=-1:eval=frame[tr];"
        "[4:v]format=rgba,fade=t=in:st=0.5:d=1.2:alpha=1[ti];"
        "[5:v]format=rgba,fade=t=in:st=2.0:d=1.2:alpha=1[sub];"
    )
    f2, last = overlay_chain("bg", [
        ("stars", 0, 0), ("sg", "'(720-w)/2'", "'(1280-h)/2-100'"),
        ("tr", "'(720-w)/2'", "'1280-h'"), ("ti", 0, 90), ("sub", 0, 300)])
    filt += f2 + f"[{last}]format=yuv420p,fade=t=out:st=4.9:d=0.7[out]"
    run(shot_cmd(7, [A("nebula1.png"), A("stars.png"), A("sigil.png"),
                    A("traveller.png"), A("title.png"), A("subtitle2.png")],
                 filt, os.path.join(SHOTS, "shot7.mp4")))
    print("   shots done")


# ---------------------------------------------------------------- audio
CHORDS = [
    (55.0, 110.0, 130.81, 164.81, 246.94),    # Am9
    (43.65, 87.31, 110.0, 130.81, 164.81),    # Fmaj7
    (65.41, 130.81, 164.81, 196.0, 246.94),   # Cmaj7
    (49.0, 98.0, 123.47, 146.83, 164.81),     # G6
]


def chord_expr(freqs):
    gains = [0.085, 0.11, 0.095, 0.085, 0.06]
    parts = []
    for f, g in zip(freqs, gains):
        parts.append(f"{g}*sin(2*PI*{f}*t)")
    pad = "+".join(parts)
    # slow breathing tremolo + a faint high shimmer an octave up
    shimmer = "0.025*sin(2*PI*880*t)*(0.5+0.5*sin(2*PI*0.05*t))"
    return f"({pad})*(0.8+0.2*sin(2*PI*0.07*t))+{shimmer}"


def render_audio():
    print("== audio ==")
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for freqs in CHORDS:
        cmd += ["-f", "lavfi", "-i",
                f"aevalsrc={chord_expr(freqs)}:d=13.5"]
    filt = ("[0:a][1:a]acrossfade=d=2:c1=tri:c2=tri[a01];"
            "[a01][2:a]acrossfade=d=2:c1=tri:c2=tri[a012];"
            "[a012][3:a]acrossfade=d=2:c1=tri:c2=tri[a];"
            "[a]afade=t=in:st=0:d=1,afade=t=out:st=42:d=3,"
            "atrim=0:45,alimiter=limit=0.95,volume=0.9[aout]")
    cmd += ["-filter_complex", filt, "-map", "[aout]",
            os.path.join(SHOTS, "pad.wav")]
    run(cmd)
    print("   audio done")


# ---------------------------------------------------------------- assemble
def assemble():
    print("== assemble ==")
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for i in range(N_SHOTS):
        cmd += ["-i", os.path.join(SHOTS, f"shot{i}.mp4")]
    cmd += ["-i", os.path.join(SHOTS, "pad.wav")]
    filt = "".join(f"[{i}:v]" for i in range(N_SHOTS))
    filt += f"concat=n={N_SHOTS}:v=1:a=0[v]"
    cmd += ["-filter_complex", filt, "-map", "[v]", "-map",
            f"{N_SHOTS}:a", "-c:v", "libx264", "-crf", "23",
            "-preset", "medium", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-t", "45",
            "-movflags", "+faststart",
            os.path.join(ROOT, "video.mp4")]
    run(cmd)
    print("   video.mp4 done")


if __name__ == "__main__":
    build_assets()
    render_shots()
    render_audio()
    assemble()
    print("DONE")
