#!/usr/bin/env python3
"""Never Touched It. -- a golden retriever's proud denial, drawn procedurally.

Stdlib only. Renders at 2x and box-downsamples to a deterministic
1024x1024 PNG at /output/entry.png.
"""
import math
import os
import struct
import zlib

SS = 2
W = 1024
N = W * SS

# palette
INK = (74, 44, 28)
WALL_TOP = (250, 231, 199)
WALL_BOT = (243, 205, 158)
FLOOR = (196, 138, 92)
FLOOR_D = (172, 114, 72)
RUG = (176, 72, 62)
RUG_D = (150, 56, 50)
TEAL = (18, 122, 128)
TEAL_D = (11, 92, 102)
TEAL_L = (38, 152, 154)
TEAL_XL = (86, 186, 182)
GOLD = (232, 168, 76)
GOLD_D = (196, 126, 46)
GOLD_XD = (164, 98, 34)
CREAM = (252, 231, 196)
FLUFF = (255, 253, 248)
FLUFF_SH = (216, 222, 226)
FLUFF_OL = (196, 188, 172)
PINK = (240, 150, 140)
NOSE = (52, 36, 34)


class Canvas:
    def __init__(self):
        self.rows = [bytearray(N * 3) for _ in range(N)]

    def span(self, y, x0, x1, col):
        if y < 0 or y >= N:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(N, int(round(x1)))
        if x1 <= x0:
            return
        self.rows[y][x0 * 3:x1 * 3] = bytes(col) * (x1 - x0)

    def rect(self, x, y, w, h, col):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, x * SS, (x + w) * SS, col)

    def rrect(self, x, y, w, h, r, col):
        y0, y1 = int(y * SS), int((y + h) * SS)
        for yy in range(y0, y1):
            cy = yy / SS
            dy = max(y + r - cy, cy - (y + h - r), 0.0)
            inset = r - math.sqrt(max(r * r - dy * dy, 0.0)) if dy else 0.0
            self.span(yy, (x + inset) * SS, (x + w - inset) * SS, col)

    def rrect_o(self, x, y, w, h, r, col, ow=5):
        self.rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, INK)
        self.rrect(x, y, w, h, r, col)

    def ellipse(self, cx, cy, rx, ry, col, rot=0.0):
        if rot:
            pts = []
            ca, sa = math.cos(rot), math.sin(rot)
            for i in range(72):
                t = 2 * math.pi * i / 72
                ex, ey = rx * math.cos(t), ry * math.sin(t)
                pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
            self.poly(pts, col)
            return
        y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
        for yy in range(y0, y1 + 1):
            dy = (yy / SS - cy) / ry
            if abs(dy) >= 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self.span(yy, (cx - dx) * SS, (cx + dx) * SS, col)

    def ellipse_o(self, cx, cy, rx, ry, col, ow=5, rot=0.0):
        self.ellipse(cx, cy, rx + ow, ry + ow, INK, rot)
        self.ellipse(cx, cy, rx, ry, col, rot)

    def poly(self, pts, col):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
        m = len(pts)
        for yy in range(y0, y1 + 1):
            cy = yy / SS
            xs = []
            for i in range(m):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % m]
                if (yy1 <= cy < yy2) or (yy2 <= cy < yy1):
                    xs.append(x1 + (cy - yy1) * (x2 - x1) / (yy2 - yy1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, xs[i] * SS, xs[i + 1] * SS, col)

    def poly_o(self, pts, col, ow=5):
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        big = []
        for x, y in pts:
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy) or 1.0
            big.append((x + dx / d * ow, y + dy / d * ow))
        self.poly(big, INK)
        self.poly(pts, col)

    def capsule(self, p1, p2, w, col):
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        d = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / d * w / 2, dx / d * w / 2
        self.poly([(p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny),
                   (p2[0] - nx, p2[1] - ny), (p1[0] - nx, p1[1] - ny)], col)
        self.ellipse(p1[0], p1[1], w / 2, w / 2, col)
        self.ellipse(p2[0], p2[1], w / 2, w / 2, col)

    def capsule_o(self, p1, p2, w, col, ow=5):
        self.capsule(p1, p2, w + 2 * ow, INK)
        self.capsule(p1, p2, w, col)

    def bezier(self, p0, p1, p2, w0, w1, col, steps=42):
        for i in range(steps + 1):
            t = i / steps
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            r = (w0 + (w1 - w0) * t) / 2
            self.ellipse(x, y, r, r, col)

    def arc(self, cx, cy, rx, ry, a0, a1, w, col, steps=36):
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            self.ellipse(cx + rx * math.cos(t), cy + ry * math.sin(t),
                         w / 2, w / 2, col)

    def fluff(self, cx, cy, s, seed=0):
        """A cluster of cushion-stuffing puffs, s = overall radius."""
        offs = [(-0.62, 0.18, 0.52), (-0.30, -0.28, 0.60), (0.05, -0.42, 0.66),
                (0.42, -0.24, 0.58), (0.66, 0.16, 0.50), (0.30, 0.34, 0.56),
                (-0.08, 0.38, 0.60), (-0.44, 0.42, 0.46), (0.0, 0.0, 0.72)]
        rot = seed * 0.7
        ca, sa = math.cos(rot), math.sin(rot)
        pts = []
        for ox, oy, r in offs:
            pts.append((cx + (ox * ca - oy * sa) * s,
                        cy + (ox * sa + oy * ca) * s, r * s))
        for x, y, r in pts:  # warm outline so white reads on cream
            self.ellipse(x, y + s * 0.05, r + 4, r + 4, FLUFF_OL)
        for x, y, r in pts:
            self.ellipse(x, y, r, r * 0.92, FLUFF)
        # wispy stuffing strands poking out, so it reads as filling, not foam
        for i, (x, y, r) in enumerate(pts):
            a = rot + i * 2.4
            ex, ey = x + math.cos(a) * r * 1.25, y + math.sin(a) * r * 1.15
            self.capsule((x, y), (ex, ey), max(5.0, s * 0.10), FLUFF)
            self.ellipse(ex, ey, s * 0.09, s * 0.09, FLUFF)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def draw(c):
    # ---- room ----
    for yy in range(0, 760 * SS):
        t = yy / (760 * SS)
        c.span(yy, 0, N, lerp(WALL_TOP, WALL_BOT, t))
    c.rect(0, 760, 1024, 264, FLOOR)
    for i, y in enumerate(range(792, 1024, 58)):
        c.rect(0, y, 1024, 4, FLOOR_D)
    for x in range(90, 1024, 210):
        c.rect(x, 760, 4, 264, FLOOR_D)
    c.ellipse(512, 912, 470, 96, RUG_D)
    c.ellipse(512, 902, 470, 96, RUG)
    c.ellipse(512, 902, 392, 72, (190, 88, 74))

    # ---- explosion fluff behind everything ----
    for cx, cy, s, sd in [(168, 330, 78, 1), (856, 318, 86, 2),
                          (112, 500, 60, 3), (916, 492, 64, 4),
                          (268, 222, 58, 5), (756, 214, 62, 6)]:
        c.fluff(cx, cy, s, sd)

    # ---- sofa ----
    c.ellipse(512, 856, 448, 52, (140, 84, 52))          # ground shadow
    for x in (168, 816):
        c.rrect(x, 792, 40, 62, 10, (110, 70, 44))       # legs
    c.rrect_o(96, 356, 832, 360, 74, TEAL_D)             # backrest
    c.rrect(132, 384, 356, 268, 56, TEAL)                # back cushions
    c.rrect(536, 384, 356, 268, 56, TEAL)
    c.rrect(158, 406, 304, 104, 44, TEAL_L)
    c.rrect(562, 406, 304, 104, 44, TEAL_L)
    for x in (232, 792):                                 # buttons
        for y in (548, 612):
            c.ellipse(x, y, 11, 11, TEAL_D)
    c.rrect_o(88, 648, 848, 160, 44, TEAL_D)             # seat base
    c.rrect_o(126, 592, 318, 116, 40, TEAL_L)            # left seat cushion
    c.rrect(156, 612, 258, 42, 21, TEAL_XL)
    # right seat cushion: ripped wide open, stuffing bursting out.
    # The tear sits right of the raised forearm so it stays visible.
    c.rrect_o(580, 592, 330, 116, 40, TEAL_L)
    tear = [(728, 692), (752, 616), (786, 662), (816, 608), (846, 658),
            (874, 618), (898, 666), (906, 700), (832, 708), (762, 704),
            (732, 706)]
    c.poly_o(tear, (46, 34, 40), 4)
    c.poly([(752, 616), (786, 662), (760, 692), (730, 668)], TEAL_XL)  # flaps
    c.poly([(874, 618), (898, 666), (864, 690), (846, 648)], TEAL_XL)
    for x in range(744, 900, 26):                        # torn stitching
        c.capsule((x, 604), (x + 12, 604), 6, CREAM)
    c.fluff(862, 556, 44, 7)                             # burst above the tear
    # arms
    for x in (44, 884):
        c.rrect_o(x, 500, 104, 304, 52, TEAL)
        c.ellipse_o(x + 52, 508, 54, 38, TEAL_L)
    c.fluff(96, 484, 46, 10)                             # fluff on left arm

    # ---- tail (behind body, sweeping out to the left) ----
    c.bezier((386, 836), (196, 902), (128, 772), 96, 60, INK)
    c.bezier((386, 836), (196, 902), (128, 772), 84, 48, GOLD_D)
    c.bezier((292, 874), (196, 862), (150, 792), 34, 20, GOLD)

    # ---- dog body, sitting proud ----
    c.ellipse_o(356, 822, 112, 90, GOLD)                 # haunches
    c.ellipse_o(668, 822, 112, 90, GOLD)
    body = [(512, 452), (616, 520), (652, 690), (634, 856), (390, 856),
            (372, 690), (408, 520)]
    c.poly_o(body, GOLD, 6)
    c.ellipse(512, 660, 158, 216, GOLD)
    c.ellipse(420, 700, 56, 168, GOLD_D)                 # side shading
    c.ellipse(604, 700, 56, 168, GOLD_D)
    c.ellipse(512, 668, 152, 208, GOLD)
    # soft cream chest, small ruff points at the bottom only
    c.ellipse(512, 648, 84, 168, CREAM)
    c.arc(512, 700, 62, 110, 0.15 * math.pi, 0.85 * math.pi, 7,
          (240, 205, 160))
    chest = [(452, 756), (484, 800), (512, 764), (540, 800), (572, 756),
             (560, 716), (464, 716)]
    c.poly(chest, CREAM)
    # hind paws splayed at the base
    for cx, rot in [(330, -0.25), (694, 0.25)]:
        c.ellipse_o(cx, 896, 86, 42, CREAM, 5, rot)
        for dx in (-34, 0, 34):
            c.capsule((cx + dx, 872), (cx + dx, 896), 6, GOLD_XD)
    # left front leg planted straight and dignified
    c.capsule_o((438, 660), (432, 868), 76, GOLD)
    c.ellipse_o(430, 886, 58, 34, CREAM)
    for dx in (-24, 8):
        c.capsule((430 + dx, 866), (430 + dx, 888), 6, GOLD_XD)
    # right front paw raised in oath
    c.capsule_o((616, 612), (698, 706), 78, GOLD)
    c.capsule_o((698, 706), (722, 562), 70, GOLD)
    c.ellipse_o(726, 526, 52, 60, CREAM, 5, 0.12)
    c.ellipse(726, 542, 26, 20, PINK)                    # paw pads
    for dx, dy in [(-34, -30), (-12, -42), (12, -42), (34, -30)]:
        c.ellipse(726 + dx, 526 + dy, 11, 14, PINK)

    # ---- head, chin up ----
    c.ellipse_o(348, 356, 72, 152, GOLD_D, 6, 0.30)      # ears
    c.ellipse_o(676, 356, 72, 152, GOLD_D, 6, -0.30)
    c.ellipse(356, 380, 38, 104, GOLD_XD, 0.30)
    c.ellipse(668, 380, 38, 104, GOLD_XD, -0.30)
    c.ellipse_o(512, 348, 188, 168, GOLD, 6)             # skull
    c.ellipse(512, 262, 132, 74, (240, 188, 104))        # forehead light
    c.ellipse(392, 430, 66, 58, GOLD)                    # cheeks
    c.ellipse(632, 430, 66, 58, GOLD)
    c.ellipse(372, 452, 34, 20, (244, 178, 140))         # blush
    c.ellipse(652, 452, 34, 20, (244, 178, 140))
    # muzzle lifted, smug little smile
    c.ellipse_o(512, 436, 108, 76, CREAM, 5)
    c.ellipse(512, 402, 46, 30, NOSE)
    c.ellipse(496, 392, 15, 9, (140, 118, 112))
    c.capsule((512, 430), (512, 456), 7, INK)
    c.arc(478, 448, 36, 26, 0.15 * math.pi, 0.95 * math.pi, 8, INK)
    c.arc(548, 448, 36, 26, 0.05 * math.pi, 0.85 * math.pi, 8, INK)
    c.ellipse(512, 496, 30, 12, (240, 205, 160))         # chin
    # eyes glancing hard sideways under raised brows: pure denial
    for cx, brow_y in [(436, 286), (588, 272)]:
        c.ellipse_o(cx, 344, 36, 34, (255, 255, 255), 5)
        c.ellipse(cx + 20, 338, 18, 23, (66, 40, 24))    # iris to the side
        c.ellipse(cx + 21, 340, 9, 12, (24, 16, 12))
        c.ellipse(cx + 26, 330, 6, 6, (255, 255, 255))
        c.arc(cx, brow_y + 24, 46, 30, 1.12 * math.pi, 1.88 * math.pi,
              12, GOLD_XD)
        c.arc(cx, 330, 38, 30, 1.08 * math.pi, 1.92 * math.pi, 9, INK)
    # ear fur strokes
    for x, y, r in [(330, 300, 0.3), (694, 300, -0.3), (322, 392, 0.3),
                    (702, 392, -0.3)]:
        c.arc(x, y, 26, 60, 0.4 * math.pi, 1.1 * math.pi, 7, GOLD_XD)

    # ---- the one piece of evidence: a jaunty fluff crown ----
    c.fluff(562, 176, 64, 11)
    c.fluff(468, 200, 42, 12)
    c.fluff(694, 300, 30, 25)                            # stray puff on the ear

    # ---- fluff pile at the base + strays ----
    for cx, cy, s, sd in [(216, 888, 70, 14), (812, 884, 76, 15),
                          (128, 806, 48, 17), (900, 800, 52, 18),
                          (842, 748, 36, 26)]:
        c.fluff(cx, cy, s, sd)
    for cx, cy, s, sd in [(238, 150, 34, 19), (786, 128, 38, 20),
                          (902, 330, 30, 21), (116, 616, 28, 22),
                          (668, 96, 26, 23), (356, 92, 24, 24)]:
        c.fluff(cx, cy, s, sd)


def encode(c):
    out = bytearray()
    for y in range(W):
        r0, r1 = c.rows[2 * y], c.rows[2 * y + 1]
        row = bytearray(W * 3)
        for x in range(W):
            i, j = x * 6, x * 3
            row[j] = (r0[i] + r0[i + 3] + r1[i] + r1[i + 3] + 2) >> 2
            row[j + 1] = (r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4] + 2) >> 2
            row[j + 2] = (r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5] + 2) >> 2
        out.append(0)
        out += row

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(out), 9)) + chunk(b"IEND", b""))


def main():
    c = Canvas()
    draw(c)
    os.makedirs("/output", exist_ok=True)
    with open("/output/entry.png", "wb") as f:
        f.write(encode(c))


if __name__ == "__main__":
    main()
