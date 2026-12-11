#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M. -- MILK STANDING GUARD.

Pure-stdlib procedural illustration. A big milk carton stands guard in the
middle of an open fridge at 3 a.m. (little helmet, flashlight beam), while
the other foods peek and hide on the dark shelves behind it. No text in
the image. Output: a single 1024x1024 PNG, deterministic, <= 1 MiB.

Span-based rasterizer (scanline fills, no per-pixel full-canvas loops) +
hand-rolled PNG encoder (zlib + struct). No third-party libraries.
"""
import math
import os
import struct
import zlib

W = 1024
H = 1024

# Composition variant: 1 = centred guard, beam right-down (default);
# 2 = guard shifted left, more food visible right; 3 = bigger guard.
VARIANT = int(os.environ.get("FRIDGE_VARIANT", "1"))


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def _clamp(self, a, b, limit):
        a = max(0, a)
        b = min(limit, b)
        return a, b

    def span(self, y, x0, x1, rgb):
        """Fill one horizontal run [x0, x1) on row y with a solid colour."""
        if y < 0 or y >= self.h:
            return
        x0, x1 = self._clamp(x0, x1, self.w)
        if x1 <= x0:
            return
        row = y * self.w * 3
        self.px[row + x0 * 3: row + x1 * 3] = bytes(rgb) * (x1 - x0)

    def span_blend(self, y, x0, x1, rgb, alpha):
        """Fill one run blending rgb over the existing pixels (alpha 0..1)."""
        if y < 0 or y >= self.h or alpha <= 0.0:
            return
        x0, x1 = self._clamp(x0, x1, self.w)
        if x1 <= x0:
            return
        if alpha >= 1.0:
            self.span(y, x0, x1, rgb)
            return
        px = self.px
        base = y * self.w * 3
        r0, g0, b0 = rgb
        inv = 1.0 - alpha
        for x in range(x0, x1):
            i = base + x * 3
            px[i] = int(r0 * alpha + px[i] * inv)
            px[i + 1] = int(g0 * alpha + px[i + 1] * inv)
            px[i + 2] = int(b0 * alpha + px[i + 2] * inv)

    def rect(self, x0, y0, x1, y1, rgb):
        for y in range(max(0, y0), min(self.h, y1)):
            self.span(y, x0, x1, rgb)

    def rect_blend(self, x0, y0, x1, y1, rgb, alpha):
        for y in range(max(0, y0), min(self.h, y1)):
            self.span_blend(y, x0, x1, rgb, alpha)

    def vgrad(self, x0, y0, x1, y1, top, bottom):
        """Vertical gradient rect, per-row solid spans."""
        for y in range(max(0, y0), min(self.h, y1)):
            t = (y - y0) / max(1, (y1 - y0 - 1))
            rgb = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self.span(y, x0, x1, rgb)

    def ellipse(self, cx, cy, rx, ry, rgb, alpha=1.0):
        for y in range(max(0, cy - ry), min(self.h, cy + ry + 1)):
            dy = (y - cy) / ry
            if abs(dy) > 1.0:
                continue
            dx = int(rx * math.sqrt(1.0 - dy * dy))
            if alpha >= 1.0:
                self.span(y, cx - dx, cx + dx + 1, rgb)
            else:
                self.span_blend(y, cx - dx, cx + dx + 1, rgb, alpha)

    def disc(self, cx, cy, r, rgb, alpha=1.0):
        self.ellipse(cx, cy, r, r, rgb, alpha)

    def rrect(self, x0, y0, x1, y1, r, rgb):
        """Rounded rectangle via spans: straight middle + ellipse caps."""
        r = min(r, (x1 - x0) // 2, (y1 - y0) // 2)
        for y in range(max(0, y0), min(self.h, y1)):
            if y < y0 + r:
                dy = (y - (y0 + r)) / r
                dx = int(r * math.sqrt(max(0.0, 1.0 - dy * dy)))
                self.span(y, x0 + r - dx, x1 - r + dx, rgb)
            elif y >= y1 - r:
                dy = (y - (y1 - r)) / r
                dx = int(r * math.sqrt(max(0.0, 1.0 - dy * dy)))
                self.span(y, x0 + r - dx, x1 - r + dx, rgb)
            else:
                self.span(y, x0, x1, rgb)

    def poly(self, pts, rgb, alpha=1.0):
        """Scanline polygon fill (convex or concave, even-odd)."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        ymin, ymax = int(max(0, min(ys))), int(min(self.h - 1, max(ys)))
        n = len(pts)
        for y in range(ymin, ymax + 1):
            xs = []
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    t = (y - y0) / (y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                if alpha >= 1.0:
                    self.span(y, int(xs[k]), int(xs[k + 1]) + 1, rgb)
                else:
                    self.span_blend(y, int(xs[k]), int(xs[k + 1]) + 1,
                                    rgb, alpha)

    def thick_line(self, x0, y0, x1, y1, width, rgb):
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln * width / 2.0, dx / ln * width / 2.0
        self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                   (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], rgb)


# ---------------------------------------------------------------- palette
INK = (8, 16, 28)            # near-black blue
WALL_TOP = (16, 32, 54)
WALL_BOT = (7, 14, 26)
CAVITY_TOP = (24, 48, 76)
CAVITY_BOT = (12, 24, 42)
SHELF = (44, 74, 102)
SHELF_HI = (84, 128, 164)
BULB = (255, 214, 130)
GLOW = (255, 196, 96)
MILK = (247, 242, 227)      # cream white carton
MILK_SHADE = (214, 205, 186)
MILK_RED = (196, 52, 44)
HELMET = (214, 62, 48)
HELMET_HI = (240, 110, 80)
BEAM = (255, 226, 150)
DARK_FOOD = (52, 74, 96)
CARROT = (232, 122, 46)
JAR_GLASS = (120, 170, 150)
CAKE = (244, 190, 205)
EGG = (240, 236, 222)


def draw(c):
    # ---- room / fridge cavity -------------------------------------------
    c.vgrad(0, 0, W, H, WALL_TOP, WALL_BOT)
    c.rrect(56, 36, 968, 988, 46, CAVITY_TOP)
    c.vgrad(76, 56, 948, 968, CAVITY_TOP, CAVITY_BOT)
    # inner shadow edges (left + top darker, right rim light)
    c.rect_blend(56, 36, 76, 988, INK, 0.35)
    c.rect_blend(56, 36, 968, 56, INK, 0.30)
    c.rect_blend(948, 36, 968, 988, (120, 160, 200), 0.18)

    # ---- little wall clock showing 3:00 (no text, just hands) ------------
    c.disc(872, 130, 44, (232, 228, 210))
    c.disc(872, 130, 38, (250, 246, 232))
    c.disc(872, 130, 5, (40, 40, 40))
    c.thick_line(872, 130, 872, 100, 6, (40, 40, 40))   # to 12
    c.thick_line(872, 130, 900, 130, 6, (40, 40, 40))   # to 3
    for ang in range(0, 360, 30):
        a = math.radians(ang)
        x = 872 + int(33 * math.sin(a))
        y = 130 - int(33 * math.cos(a))
        c.disc(x, y, 3, (90, 90, 90))

    # ---- fridge bulb + warm glow -----------------------------------------
    c.ellipse(512, 108, 270, 100, GLOW, 0.16)
    c.ellipse(512, 108, 180, 70, GLOW, 0.22)
    c.ellipse(512, 108, 110, 46, GLOW, 0.30)
    c.rrect(488, 74, 536, 104, 8, (70, 60, 50))
    c.ellipse(512, 116, 26, 30, BULB)
    c.ellipse(512, 118, 16, 20, (255, 240, 190))

    # ---- shelves ----------------------------------------------------------
    for sy in (556, 856):
        c.rect(84, sy, 940, sy + 14, SHELF)
        c.rect(84, sy, 940, sy + 4, SHELF_HI)
        c.rect(84, sy + 14, 940, sy + 18, (20, 34, 52))

    # ---- background foods (dim, small, never steal focus) ---------------
    # Jar with eyes peeking, top-left shelf
    c.rrect(120, 420, 252, 556, 18, (38, 58, 74))
    c.rrect(132, 436, 240, 540, 12, JAR_GLASS)
    c.rrect(120, 420, 252, 448, 18, (60, 84, 100))
    c.disc(168, 470, 11, (255, 255, 255))
    c.disc(208, 470, 11, (255, 255, 255))
    c.disc(170, 472, 5, (20, 20, 20))
    c.disc(206, 472, 5, (20, 20, 20))
    # Carrot peeking from behind the jar
    c.poly([(268, 556), (292, 430), (316, 556)], CARROT)
    c.poly([(292, 432), (276, 396), (292, 420), (308, 398)], (96, 160, 80))
    c.disc(288, 500, 8, (255, 255, 255))
    c.disc(302, 500, 8, (255, 255, 255))
    c.disc(289, 501, 4, (20, 20, 20))
    c.disc(301, 501, 4, (20, 20, 20))
    # Cake slice hiding behind the door edge, top-right shelf
    c.poly([(760, 556), (760, 452), (908, 452), (908, 556)], (30, 44, 62))
    c.poly([(772, 556), (772, 470), (896, 470), (896, 556)], CAKE)
    c.poly([(772, 470), (772, 500), (896, 500), (896, 470)], (255, 255, 255))
    c.disc(800, 528, 9, (255, 255, 255))
    c.disc(828, 528, 9, (255, 255, 255))
    c.disc(801, 529, 4, (20, 20, 20))
    c.disc(827, 529, 4, (20, 20, 20))
    c.disc(814, 452, 12, (196, 52, 44))  # cherry on top
    # Leftover containers holding a tiny meeting, top shelf centre-left
    c.rrect(330, 500, 400, 556, 10, (150, 90, 120))
    c.rrect(408, 508, 470, 556, 10, (90, 130, 150))
    c.disc(360, 492, 10, (255, 255, 255))
    c.disc(440, 500, 10, (255, 255, 255))
    c.disc(361, 493, 4, (20, 20, 20))
    c.disc(439, 501, 4, (20, 20, 20))
    # Sleeping egg soldiers on the middle shelf, right side
    for i, ex in enumerate((700, 776, 852)):
        c.ellipse(ex, 812, 34, 44, EGG)
        c.ellipse(ex, 812, 28, 38, (250, 247, 238))
        # closed eyes (sleeping) + tiny nightcap
        c.thick_line(ex - 12, 800, ex - 2, 800, 4, (60, 60, 60))
        c.thick_line(ex + 4, 800, ex + 14, 800, 4, (60, 60, 60))
        c.poly([(ex - 16, 778), (ex + 16, 778), (ex + 26, 748),
                (ex - 26, 748)], (70, 110, 170))
        c.disc(ex + 26, 748, 8, (240, 240, 240))
    # Small yoghurt tub peeking, middle shelf left
    c.rrect(120, 780, 220, 856, 14, (180, 200, 220))
    c.rrect(120, 780, 220, 806, 14, (120, 140, 165))
    c.disc(160, 826, 10, (255, 255, 255))
    c.disc(188, 826, 10, (255, 255, 255))
    c.disc(161, 827, 4, (20, 20, 20))
    c.disc(187, 827, 4, (20, 20, 20))

    # ---- MILK CARTON, the guard ------------------------------------------
    if VARIANT == 2:
        cx, scale = 462, 1.0
    elif VARIANT == 3:
        cx, scale = 512, 1.15
    else:
        cx, scale = 512, 1.0
    w2 = int(118 * scale)          # half width
    top = int(392 - 60 * (scale - 1.0))
    bot = 884
    x0, x1 = cx - w2, cx + w2
    # floor shadow under the carton
    c.ellipse(cx, bot + 6, int(w2 * 1.25), 16, INK, 0.45)
    # body
    c.rrect(x0, top + 92, x1, bot, 10, MILK)
    # gable roof (folded top)
    c.poly([(x0, top + 96), (cx, top + 6), (x1, top + 96)], MILK)
    c.poly([(x0, top + 96), (cx, top + 6), (cx, top + 96)], MILK_SHADE)
    # roof ridge + red cap
    c.thick_line(cx - 26, top + 8, cx + 26, top + 8, 10, MILK_RED)
    c.poly([(x0, top + 92), (x1, top + 92), (x1, top + 108),
            (x0, top + 108)], MILK_SHADE)
    # side shading so the carton reads 3-D
    c.rect_blend(x1 - 26, top + 96, x1, bot, (120, 110, 90), 0.35)
    c.rect_blend(x0, top + 96, x0 + 14, bot, (255, 255, 255), 0.25)
    # label band (red stripe, no text)
    c.rect(x0 + 10, top + 330, x1 - 10, top + 352, MILK_RED)
    c.rect(x0 + 10, top + 352, x1 - 10, top + 358, (150, 30, 26))

    # ---- helmet on top of the gable --------------------------------------
    hy = top - 6
    c.ellipse(cx, hy, int(80 * scale), int(58 * scale), HELMET)
    c.ellipse(cx, hy - 10, int(58 * scale), int(38 * scale), HELMET_HI)
    c.rrect(cx - int(94 * scale), hy + 24, cx + int(94 * scale),
            hy + 40, 8, HELMET)
    c.thick_line(cx, hy - 34, cx, hy + 12, 8, (150, 40, 30))

    # ---- guard face: wary eyes, angled brows, small firm mouth ----------
    ey = top + 190
    for ex in (cx - 52, cx + 52):
        c.disc(ex, ey, 26, (255, 255, 255))
        c.disc(ex + 6, ey + 2, 12, (24, 24, 24))
        c.disc(ex + 10, ey - 2, 4, (255, 255, 255))
    c.thick_line(cx - 80, ey - 44, cx - 28, ey - 28, 10, (40, 32, 24))
    c.thick_line(cx + 80, ey - 44, cx + 28, ey - 28, 10, (40, 32, 24))
    c.thick_line(cx - 22, ey + 62, cx + 22, ey + 62, 8, (60, 44, 32))
    # rosy cheeks (a guard can still blush at 3 a.m.)
    c.ellipse(cx - 84, ey + 40, 16, 10, (240, 170, 150), 0.55)
    c.ellipse(cx + 84, ey + 40, 16, 10, (240, 170, 150), 0.55)

    # ---- arms: left stub, right arm holding the flashlight ---------------
    c.ellipse(x0 - 6, top + 300, 26, 18, MILK)
    c.ellipse(x0 - 6, top + 300, 18, 12, MILK_SHADE)
    ax, ay = x1 - 4, top + 300
    c.thick_line(ax, ay, ax + 66, ay + 44, 30, MILK)
    # flashlight body + lens
    fx, fy = ax + 82, ay + 54
    c.rrect(fx - 22, fy - 19, fx + 38, fy + 19, 10, (52, 58, 66))
    c.rrect(fx + 26, fy - 23, fx + 50, fy + 23, 8, (200, 205, 210))
    c.ellipse(fx + 48, fy, 9, 21, (255, 250, 210))
    # the beam: layered translucent wedges into the dark
    bx, by = fx + 46, fy
    c.poly([(bx, by - 14), (988, by - 150), (988, by + 210), (bx, by + 14)],
           BEAM, 0.10)
    c.poly([(bx, by - 10), (988, by - 96), (988, by + 140), (bx, by + 10)],
           BEAM, 0.14)
    c.poly([(bx, by - 6), (988, by - 52), (988, by + 82), (bx, by + 6)],
           BEAM, 0.20)
    c.disc(bx + 10, by, 12, (255, 244, 200))
    # beam catches a startled pickle jar at the far right edge
    c.rrect(930, 700, 990, 856, 12, (60, 90, 60))
    c.disc(952, 760, 9, (255, 255, 255))
    c.disc(968, 760, 9, (255, 255, 255))
    c.disc(953, 761, 4, (20, 20, 20))
    c.disc(967, 761, 4, (20, 20, 20))

    # ---- vignette: darken the corners so the guard pops -------------------
    for yy in range(0, 90):
        a = 0.30 * (1.0 - yy / 90.0)
        c.span_blend(yy, 0, W, INK, a)
        c.span_blend(H - 1 - yy, 0, W, INK, a)
    for xx in range(0, 60):
        a = 0.22 * (1.0 - xx / 60.0)
        for yy in range(0, H, 4):
            c.span_blend(yy, xx, xx + 1, INK, a)
            c.span_blend(yy, W - 1 - xx, W - xx, INK, a)


# ---------------------------------------------------------------- PNG
def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return out


def encode_png(c):
    raw = bytearray()
    stride = c.w * 3
    for y in range(c.h):
        raw.append(0)  # filter: none
        raw += c.px[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", c.w, c.h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", ihdr)
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += _chunk(b"IEND", b"")
    return png


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "entry.png")
    c = Canvas(W, H)
    draw(c)
    data = encode_png(c)
    with open(path, "wb") as f:
        f.write(data)
    os.chmod(path, 0o644)


if __name__ == "__main__":
    main()
