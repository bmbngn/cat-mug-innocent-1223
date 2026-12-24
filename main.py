#!/usr/bin/env python3
"""PAWS UP — it wasn't me, officer.

One square picture for the make.fun bounty "The Cat Clearly Did Not
Knock Over That Mug": a giant orange tabby fills the frame, sitting
upright beside a big red mug lying on its side, coffee pouring out of
the mug's mouth into a dark puddle that spreads toward the viewer.
Both front paws are raised beside its head in the universal "hands
up, wasn't me" surrender, pink toe beans showing; its eyes are huge
and glancing away from the mug, mouth a tiny shocked "o", and a
coffee splash stain on its cream chest quietly contradicts the act.
The tail curls along the table and its tip rests at the puddle's
edge. No caption, no text: raised paws + toppled mug + spill is the
whole joke, readable in two seconds at thumbnail size.

Design notes (visual-hook rules: big saturated subject, one readable
moment, dense frame):
- The cat occupies roughly three quarters of the frame height and
  more than half its width; the mug is the second-largest shape.
  Nothing is small, pale, or tucked in a corner.
- Four colour blocks that cannot merge when shrunk: teal wall,
  orange cat, red mug, dark-brown coffee, on a warm mustard table
  with a cream spotlight disc behind the cat.
- The evidence is as obvious as the innocence: mug on its side with
  its open mouth visible, a pouring stream, a wide puddle, steam
  curls, droplets, and the chest stain.
- The denial is body language, not a caption: both paws up, wide
  eyes looking away, raised brows, ears slightly back.

Rendering: pure Python standard library. Flat bold shapes (scanline
polygons, ellipses, capsules, rings) are drawn on a 2048x2048 buffer
in 1024-space coordinates and box-downsampled to 1024x1024 for clean
edges, then encoded as PNG with zlib + struct. Deterministic: no
randomness, time, or environment input beyond the output path, so
both grader runs produce byte-identical output.
"""

import math
import os
import struct
import sys
import zlib

W = 1024          # final image is W x W
SS = 2            # supersampling factor for the drawing buffer
BW = W * SS       # buffer width/height


def hx(code):
    """'#RRGGBB' -> (r, g, b)."""
    return (int(code[1:3], 16), int(code[3:5], 16), int(code[5:7], 16))


# Palette: saturated blocks, mid-bright, almost no near-black.
TEAL = hx("#0E7C86")        # wall
TEAL_D = hx("#0A5E66")      # wall shadow band
CREAM = hx("#FFE8B0")       # spotlight disc / muzzle / chest
TABLE = hx("#E9A13B")       # mustard table top
TABLE_D = hx("#C97E24")     # table front edge
ORANGE = hx("#F5821F")      # cat body
ORANGE_D = hx("#D96A0D")    # cat stripes / shading
ORANGE_L = hx("#FFA64D")    # cat highlight
INK = hx("#3A2113")         # warm dark-brown outline / pupils
PINK = hx("#FF8FA3")        # nose, inner ear, toe beans
RED = hx("#D7263D")         # mug
RED_D = hx("#A8162B")       # mug shading
COFFEE = hx("#4A2410")      # spilled coffee
COFFEE_L = hx("#7A4416")    # coffee highlight streaks
WHITE = hx("#FFFFFF")
STEAM = hx("#DFF6F2")


class Canvas:
    """A flat RGB buffer with bold-shape primitives in 1024-space."""

    def __init__(self):
        self.buf = bytearray(BW * BW * 3)

    def _span(self, y, x0, x1, colour):
        if y < 0 or y >= BW:
            return
        x0 = max(0, x0)
        x1 = min(BW - 1, x1)
        if x1 < x0:
            return
        row = y * BW * 3
        r, g, b = colour
        seg = bytes((r, g, b)) * (x1 - x0 + 1)
        self.buf[row + x0 * 3: row + (x1 + 1) * 3] = seg

    def rect(self, x0, y0, x1, y1, colour):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self._span(y, int(x0 * SS), int(x1 * SS), colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        for by in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            dy = (by / SS - cy) / ry
            if abs(dy) > 1:
                continue
            half = rx * math.sqrt(1.0 - dy * dy)
            self._span(by, int((cx - half) * SS), int((cx + half) * SS),
                       colour)

    def ring(self, cx, cy, rx, ry, thick, colour):
        """Elliptical outline of the given thickness (1024-space)."""
        for by in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            dy = (by / SS - cy) / ry
            if abs(dy) > 1:
                continue
            half = rx * math.sqrt(1.0 - dy * dy)
            inner_rx = max(0.0, rx - thick)
            inner_ry = max(1.0, ry - thick)
            idy = (by / SS - cy) / inner_ry
            if abs(idy) < 1:
                ihalf = inner_rx * math.sqrt(1.0 - idy * idy)
                self._span(by, int((cx - half) * SS),
                           int((cx - ihalf) * SS), colour)
                self._span(by, int((cx + ihalf) * SS),
                           int((cx + half) * SS), colour)
            else:
                self._span(by, int((cx - half) * SS),
                           int((cx + half) * SS), colour)

    def polygon(self, pts, colour):
        """Scanline-filled polygon; pts are (x, y) in 1024-space."""
        ys = [p[1] for p in pts]
        n = len(pts)
        for by in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = by / SS
            xs = []
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(by, int(xs[i] * SS), int(xs[i + 1] * SS), colour)

    def capsule(self, x0, y0, x1, y1, radius, colour):
        """Thick round-ended line segment, stamped along its length."""
        length = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(length / 3))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                          radius, radius, colour)

    def arc(self, cx, cy, rx, ry, a0, a1, radius, colour):
        """Elliptical arc from angle a0 to a1 (radians), thick line."""
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 3))
        px = py = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            x = cx + rx * math.cos(a)
            y = cy + ry * math.sin(a)
            if px is not None:
                self.capsule(px, py, x, y, radius, colour)
            px, py = x, y

    def blob(self, cx, cy, rx, ry, wobble, colour, phase=0.0):
        """Organic puddle/splat: radius modulated by a few harmonics."""
        pts = []
        for i in range(72):
            a = 2 * math.pi * i / 72
            m = 1.0 + wobble * (0.6 * math.sin(3 * a + phase)
                                + 0.4 * math.sin(5 * a + phase * 2.0))
            pts.append((cx + rx * m * math.cos(a),
                        cy + ry * m * math.sin(a)))
        self.polygon(pts, colour)

    def outlined_ellipse(self, cx, cy, rx, ry, colour, outline=INK, ow=7):
        self.ellipse(cx, cy, rx + ow, ry + ow, outline)
        self.ellipse(cx, cy, rx, ry, colour)

    def to_png(self):
        """Box-downsample SSx and encode as a 1024x1024 RGB PNG."""
        raw = bytearray()
        step = SS * 3
        for y in range(W):
            raw.append(0)  # filter: none
            top = (y * SS) * BW * 3
            for x in range(W):
                base = top + x * step
                r = g = b = 0
                for dy in range(SS):
                    row = base + dy * BW * 3
                    for dx in range(SS):
                        i = row + dx * 3
                        r += self.buf[i]
                        g += self.buf[i + 1]
                        b += self.buf[i + 2]
                n = SS * SS
                raw += bytes((r // n, g // n, b // n))

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

        ihdr = struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                + chunk(b"IEND", b""))


def draw_scene(c):
    # ---- room: teal wall, cream spotlight, mustard table -------------
    c.rect(0, 0, W, W, TEAL)
    c.rect(0, 700, W, 762, TEAL_D)                 # wall shadow band
    c.ellipse(360, 420, 385, 385, CREAM)           # spotlight disc
    c.ring(360, 420, 385, 385, 10, TABLE)          # disc rim
    c.rect(0, 762, W, W, TABLE)                    # table top
    c.rect(0, 762, W, 778, TABLE_D)                # table edge line
    for x in range(60, W, 170):                    # table plank seams
        c.capsule(x, 790, x - 46, 1010, 4, TABLE_D)

    # ---- coffee puddle: wide, dark, spreading to the viewer ---------
    c.blob(700, 905, 330, 92, 0.16, COFFEE, phase=0.7)
    c.blob(520, 940, 210, 58, 0.20, COFFEE, phase=2.1)
    c.blob(700, 895, 240, 58, 0.14, COFFEE_L, phase=1.3)
    c.blob(690, 888, 150, 34, 0.12, COFFEE, phase=0.2)
    for (x, y, r) in [(968, 838, 17), (420, 868, 13), (905, 972, 15),
                      (300, 962, 11), (985, 922, 10)]:
        c.ellipse(x, y, r, r * 0.55, COFFEE)       # stray droplets

    # ---- toppled red mug, mouth open toward the cat ------------------
    # handle first (behind body): a fat ring standing off the far end,
    # pushed up-right so its arc clears the body silhouette
    c.ring(936, 612, 78, 72, 32, INK)
    c.ring(936, 612, 69, 63, 23, RED)
    # body: a lying cylinder, slightly tilted, mouth at lower-left
    body = [(648, 618), (905, 566), (952, 742), (700, 806)]
    grown = [(636, 606), (912, 552), (966, 748), (694, 820)]
    c.polygon(grown, INK)
    c.polygon(body, RED)
    c.polygon([(648, 618), (905, 566), (922, 632), (668, 690)], RED_D)
    # white stripe + heart-ish dot so the mug reads as a mug, not a pot
    c.polygon([(712, 706), (930, 652), (940, 692), (722, 748)], WHITE)
    c.ellipse(822, 700, 30, 30, RED)
    c.ellipse(822, 700, 17, 17, CREAM)
    # open mouth: cream rim ellipse with dark coffee inside
    c.ellipse(672, 712, 58, 96, INK)
    c.ellipse(672, 712, 50, 88, CREAM)
    c.ellipse(676, 716, 38, 74, COFFEE)
    c.ellipse(668, 668, 20, 30, COFFEE_L)          # coffee surface sheen
    # pouring stream from mouth down into the puddle
    c.polygon([(640, 762), (690, 752), (716, 872), (648, 880)], COFFEE)
    c.polygon([(656, 764), (676, 760), (692, 866), (666, 870)], COFFEE_L)
    c.ellipse(682, 876, 52, 16, COFFEE)            # splash crown base
    for (x, y, r) in [(636, 842, 10), (724, 830, 12), (700, 806, 8)]:
        c.ellipse(x, y, r, r, COFFEE)              # flying droplets
    # steam curls rising off the puddle only, kept clear of the mug so
    # they never read as marks on its side
    for (x, y, s) in [(838, 852, 0.75), (948, 868, 0.6)]:
        c.arc(x, y - 40 * s, 24 * s, 44 * s, -0.4, 2.6, 7, STEAM)
        c.arc(x + 6, y - 102 * s, 19 * s, 36 * s, 2.8, 5.9, 6, STEAM)

    # ---- the cat: giant, upright, paws up ----------------------------
    # tail curling along the table to the puddle's edge (behind body)
    c.capsule(560, 820, 700, 862, 40, INK)
    c.capsule(560, 820, 700, 862, 32, ORANGE)
    for t in (0.35, 0.55, 0.75):                   # tail stripes
        x = 560 + 140 * t
        y = 820 + 42 * t
        c.capsule(x, y - 30, x + 8, y + 30, 9, ORANGE_D)
    c.ellipse(706, 864, 34, 30, COFFEE)            # tail tip in coffee

    # sitting body: wide haunches tapering to the chest
    c.polygon([(150, 852), (168, 560), (250, 452), (470, 452),
               (552, 560), (570, 852)], INK)
    c.polygon([(162, 844), (180, 566), (256, 464), (464, 464),
               (540, 566), (558, 844)], ORANGE)
    c.ellipse(360, 852, 212, 66, INK)              # haunch base outline
    c.ellipse(360, 846, 204, 60, ORANGE)
    c.ellipse(360, 668, 128, 196, CREAM)           # cream chest/belly
    # coffee splash stain on the chest: the evidence on the suspect
    c.blob(428, 640, 44, 58, 0.30, COFFEE, phase=1.1)
    c.blob(392, 706, 26, 34, 0.30, COFFEE, phase=2.6)
    for (x, y, r) in [(478, 596, 9), (366, 586, 7), (470, 700, 8)]:
        c.ellipse(x, y, r, r, COFFEE)
    # seated hind paws peeking out at the base
    for cx in (196, 524):
        c.outlined_ellipse(cx, 872, 66, 36, ORANGE_L, ow=6)
        for dx in (-26, 0, 26):
            c.capsule(cx + dx, 850, cx + dx, 878, 5, INK)

    # raised front legs + paws (the surrender): capsules up beside head
    for (sx, px) in [(232, 104), (488, 616)]:
        c.capsule(sx, 560, px, 300, 52, INK)
        c.capsule(sx, 560, px, 300, 43, ORANGE)
        c.capsule(sx, 520, px + (18 if px < sx else -18), 360, 15,
                  ORANGE_D)                        # leg stripe
        # paw pad facing the viewer, toe beans up, clear of the head
        c.outlined_ellipse(px, 258, 66, 76, ORANGE_L, ow=7)
        c.ellipse(px, 280, 32, 28, PINK)           # main pad
        for dx, dy in [(-40, 214), (-14, 200), (14, 200), (40, 214)]:
            c.ellipse(px + dx, dy, 14, 18, PINK)   # toe beans

    # ears, slightly back (guilty), pink inside
    for pts, inner in [([(196, 268), (168, 84), (330, 168)],
                        [(216, 232), (202, 128), (292, 178)]),
                       ([(524, 268), (552, 84), (390, 168)],
                        [(504, 232), (518, 128), (428, 178)])]:
        c.polygon([(x + (10 if x < 360 else -10), y - 8) for x, y in pts],
                  INK)
        c.polygon(pts, ORANGE)
        c.polygon(inner, PINK)

    # huge head
    c.outlined_ellipse(360, 348, 208, 192, ORANGE, ow=8)
    for dx in (-88, -30, 30, 88):                  # forehead stripes
        c.capsule(360 + dx, 176, 360 + dx * 0.82, 238, 11, ORANGE_D)
    for sx in (168, 552):                          # cheek stripes
        for dy in (-26, 14):
            c.capsule(sx, 392 + dy, sx + (52 if sx < 360 else -52),
                      404 + dy, 9, ORANGE_D)
    c.ellipse(360, 452, 118, 82, CREAM)            # muzzle
    # wide innocent eyes, pupils glancing up-left, away from the mug
    for cx in (272, 448):
        c.outlined_ellipse(cx, 348, 56, 68, WHITE, ow=6)
        c.ellipse(cx - 20, 326, 30, 38, INK)       # pupil, looking away
        c.ellipse(cx - 30, 310, 11, 14, WHITE)     # catchlight
        c.ellipse(cx - 8, 344, 6, 8, WHITE)
    # raised brows: two high arcs selling the shock
    c.arc(272, 282, 58, 34, math.pi * 1.12, math.pi * 1.88, 10, INK)
    c.arc(448, 282, 58, 34, math.pi * 1.12, math.pi * 1.88, 10, INK)
    # nose + tiny shocked "o" mouth
    c.polygon([(332, 424), (388, 424), (360, 452)], PINK)
    c.ring(360, 488, 20, 24, 8, INK)
    # whiskers, fanned wide
    for side in (-1, 1):
        for dy, tilt in [(-16, -34), (4, -6), (24, 24)]:
            c.capsule(360 + side * 92, 446 + dy,
                      360 + side * 238, 446 + dy + tilt, 5, INK)
    # blush: the act is not quite holding
    c.ellipse(196, 446, 34, 20, PINK)
    c.ellipse(524, 446, 34, 20, PINK)

    # a few sparkles of fake innocence around the raised paws
    for (x, y, r) in [(86, 150, 26), (646, 170, 22), (96, 470, 18)]:
        c.polygon([(x, y - r), (x + r * 0.28, y - r * 0.28),
                   (x + r, y), (x + r * 0.28, y + r * 0.28),
                   (x, y + r), (x - r * 0.28, y + r * 0.28),
                   (x - r, y), (x - r * 0.28, y - r * 0.28)], WHITE)


def main(argv):
    out = os.environ.get("OUTPUT_PATH") or "/output/entry.png"
    if len(argv) > 1:
        out = argv[1]
    canvas = Canvas()
    draw_scene(canvas)
    png = canvas.to_png()
    parent = os.path.dirname(os.path.abspath(out))
    os.makedirs(parent, exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(png)
    print("wrote %s (%d bytes, %dx%d)" % (out, len(png), W, W))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
