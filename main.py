#!/usr/bin/env python3
"""IT WAS THE MOUSE - a cat, a mug, and a framed suspect.

A grey cat sits perfectly dry on a clean island inside a huge coffee
spill, one paw on its chest, the other pointing accusingly at a toy
mouse standing in coffee pawprints beside the fallen mug.  Pure
standard library: a tiny span rasteriser drawn at 2x and box-
downsampled to 1024x1024, plus a hand-written PNG encoder (the
grader sandbox has no Pillow).
"""
import math
import os
import struct
import zlib

SS = 2                 # supersampling factor for smooth edges
W = 1024               # final image is W x W
S = W * SS             # internal canvas side
buf = bytearray(S * S * 3)


def C(h):
    return bytes.fromhex(h)


CLIP = None            # optional (cx, cy, r) circular clip, canvas coords


def span(y, x0, x1, col):
    y = int(y)
    if y < 0 or y >= S:
        return
    x0 = max(0, int(x0))
    x1 = min(S - 1, int(x1))
    if CLIP is not None:
        ccx, ccy, cr = CLIP
        dy = (y + 0.5) / SS - ccy
        if abs(dy) >= cr:
            return
        dx = math.sqrt(cr * cr - dy * dy) * SS
        x0 = max(x0, int(ccx * SS - dx))
        x1 = min(x1, int(ccx * SS + dx))
    if x1 < x0:
        return
    i = (y * S + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = col * (x1 - x0 + 1)


def rect(x, y, w, h, col):
    for yy in range(int(y * SS), int((y + h) * SS)):
        span(yy, x * SS, (x + w) * SS - 1, col)


def poly(pts, col):
    pts = [(x * SS, y * SS) for x, y in pts]
    ys = [p[1] for p in pts]
    for yy in range(max(0, int(min(ys))), min(S - 1, int(max(ys))) + 1):
        yc = yy + 0.5
        xs = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= yc < y2) or (y2 <= yc < y1):
                xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, xs[i], xs[i + 1], col)


def ell(cx, cy, rx, ry, col, rot=0.0):
    if rot == 0.0:
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            dy = (yy / SS - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            span(yy, (cx - dx) * SS, (cx + dx) * SS, col)
    else:
        pts = []
        for i in range(56):
            a = 2 * math.pi * i / 56
            x, y = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + x * math.cos(rot) - y * math.sin(rot),
                        cy + x * math.sin(rot) + y * math.cos(rot)))
        poly(pts, col)


def circ(cx, cy, r, col):
    ell(cx, cy, r, r, col)


def line(x1, y1, x2, y2, w, col):
    d = math.hypot(x2 - x1, y2 - y1)
    n = max(2, int(d / (w * 0.35)))
    for i in range(n + 1):
        circ(x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n, w / 2, col)


def path(pts, w, col):
    for a, b in zip(pts, pts[1:]):
        line(a[0], a[1], b[0], b[1], w, col)


def bez(p0, p1, p2, p3, w, col, n=42):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t**3 * p3[1]))
    path(pts, w, col)


def ring(cx, cy, rx, ry, w, col):
    pts = [(cx + rx * math.cos(2 * math.pi * i / 72),
            cy + ry * math.sin(2 * math.pi * i / 72)) for i in range(72)]
    pts.append(pts[0])
    path(pts, w, col)


def arc(cx, cy, rx, ry, a0, a1, w, col):
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / 40),
            cy + ry * math.sin(a0 + (a1 - a0) * i / 40)) for i in range(41)]
    path(pts, w, col)


def rrect(x, y, w, h, r, col):
    rect(x + r, y, w - 2 * r, h, col)
    rect(x, y + r, w, h - 2 * r, col)
    for cx, cy in [(x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)]:
        circ(cx, cy, r, col)


def grad(y0, y1, c0, c1):
    a = [int(c0[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(c1[i:i + 2], 16) for i in (0, 2, 4)]
    for yy in range(int(y0 * SS), int(y1 * SS)):
        t = (yy / SS - y0) / (y1 - y0)
        span(yy, 0, S - 1,
             bytes(int(a[i] + (b[i] - a[i]) * t) for i in range(3)))


def save(pathname):
    out = bytearray()
    for y in range(W):
        out.append(0)
        r0 = (2 * y) * S * 3
        r1 = (2 * y + 1) * S * 3
        for x in range(W):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            out += bytes((
                (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) // 4,
                (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) // 4,
                (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) // 4))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(out), 9)) +
           chunk(b"IEND", b""))
    folder = os.path.dirname(pathname)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(pathname, "wb") as fh:
        fh.write(png)
    print("wrote", pathname, len(png), "bytes")


# ---------------------------------------------------------------- palette
INK = C("263238")
WALL0, WALL1 = "7fd1c8", "3fa7a0"
TABLE = C("e8a558")
TABLE_D = C("c47f35")
CREAM = C("fff6e8")
COFFEE = C("6f3b1d")
COFFEE_D = C("4c2712")
COFFEE_L = C("9a5a2e")
CAT = C("8d9db6")
CAT_D = C("68788f")
CAT_L = C("c3cede")
PINK = C("ff8fab")
RED = C("e63946")
SUN = C("ffd23f")
MOUSE = C("b08968")
MOUSE_D = C("8a6a4f")


def room():
    grad(0, 560, WALL0, WALL1)
    # wall tiles hint
    for x in range(0, 1025, 128):
        rect(x, 0, 5, 560, C("35938c"))
    rect(0, 252, 1024, 5, C("35938c"))
    # hanging pans / utensils silhouettes, shapes only
    for cx, cy, r in [(130, 150, 62), (300, 120, 46)]:
        circ(cx, cy, r, INK)
        circ(cx, cy, r - 12, C("cfd8dc"))
        circ(cx, cy, r - 30, C("90a4ae"))
        line(cx, cy - r, cx, cy - r - 46, 16, INK)
    # shelf with jars top-right
    rect(640, 210, 340, 20, TABLE_D)
    for x, h, col in [(668, 92, RED), (756, 118, SUN), (852, 84, C("2fa84f"))]:
        rrect(x, 210 - h, 66, h, 12, INK)
        rrect(x + 6, 216 - h, 54, h - 12, 9, col)
        rect(x + 10, 196 - h, 46, 16, INK)
    # tabletop the whole drama sits on
    rect(0, 548, 1024, 476, TABLE)
    rect(0, 548, 1024, 26, TABLE_D)
    for i in range(5):
        rect(0, 640 + i * 84, 1024, 6, TABLE_D)
    for x in (210, 560, 880):
        rect(x, 574, 6, 450, TABLE_D)


def spill():
    """One enormous glossy coffee spill with a perfectly dry island in
    the middle, where the cat happens to be sitting.  Coincidence."""
    # outer blob: union of ellipses for an organic puddle edge
    blobs = [(512, 800, 452, 205), (250, 760, 210, 130), (790, 770, 220, 140),
             (420, 905, 280, 105), (680, 900, 250, 100), (150, 860, 130, 80),
             (900, 865, 125, 78)]
    for cx, cy, rx, ry in blobs:
        ell(cx, cy, rx + 9, ry + 9, COFFEE_D)
    for cx, cy, rx, ry in blobs:
        ell(cx, cy, rx, ry, COFFEE)
    # glossy highlights sweeping the surface
    for cx, cy, rx, ry, a0, a1 in [(330, 735, 150, 52, 3.4, 5.6),
                                   (720, 720, 130, 46, 3.6, 5.8),
                                   (560, 935, 190, 40, 0.4, 2.2),
                                   (205, 830, 80, 30, 3.2, 5.4)]:
        arc(cx, cy, rx, ry, a0, a1, 17, COFFEE_L)
    # splash droplets flung clear of the main puddle
    for cx, cy, r in [(88, 660, 17), (150, 612, 12), (935, 645, 15),
                      (965, 720, 11), (70, 770, 12), (512, 612, 10),
                      (855, 975, 13), (180, 968, 12)]:
        ell(cx, cy, r + 5, r * 0.72 + 4, COFFEE_D)
        ell(cx, cy, r, r * 0.72, COFFEE)
    # THE dry island: clean tabletop the spill somehow flowed around
    ell(512, 822, 252, 128, COFFEE_D)
    ell(512, 818, 240, 118, TABLE)
    ell(512, 818, 240, 118, TABLE)
    arc(512, 818, 240, 118, 0.15 * math.pi, 0.85 * math.pi, 10, TABLE_D)


def fallen_mug():
    """The mug on its side at the spill's right edge, handle up, the
    last coffee still dribbling from its lip into the puddle."""
    # body lying sideways, mouth facing left toward the spill
    poly([(742, 648), (905, 622), (928, 742), (768, 772)], INK)
    poly([(752, 656), (898, 632), (918, 736), (772, 762)], RED)
    poly([(752, 656), (812, 646), (832, 754), (772, 762)], C("c22a38"))
    # cream band + paw emblem on the mug (shapes, no lettering)
    poly([(822, 642), (862, 636), (876, 744), (838, 750)], CREAM)
    circ(850, 702, 17, RED)
    for dx, dy in [(-22, -20), (-8, -28), (8, -28), (22, -20)]:
        circ(850 + dx, 702 + dy, 8, RED)
    # mouth ellipse with dark coffee inside
    ell(758, 708, 34, 62, INK, -0.16)
    ell(758, 708, 26, 53, CREAM, -0.16)
    ell(754, 716, 19, 43, COFFEE_D, -0.16)
    # handle arcing up off the top side
    arc(858, 618, 58, 52, math.pi * 1.02, math.pi * 1.98, 24, INK)
    arc(858, 618, 58, 52, math.pi * 1.02, math.pi * 1.98, 15, RED)
    # dribble from lip to puddle + a drip mid-air
    bez((742, 742), (716, 782), (724, 812), (700, 838), 15, COFFEE)
    ell(712, 792, 11, 17, COFFEE)
    # spoon flung aside, sugar cubes scattered
    line(96, 636, 196, 596, 15, C("cfd8dc"))
    ell(220, 590, 34, 22, C("cfd8dc"), -0.5)
    ell(220, 590, 22, 13, C("eceff1"), -0.5)
    for cx, cy, rot in [(905, 845, 0.4), (948, 892, -0.3)]:
        pts = []
        for i in range(4):
            a = rot + i * math.pi / 2 + 0.78
            pts.append((cx + 30 * math.cos(a), cy + 30 * math.sin(a)))
        poly(pts, INK)
        pts = [(cx + (x - cx) * 0.82, cy + (y - cy) * 0.82) for x, y in pts]
        poly(pts, CREAM)


def toy_mouse():
    """The framed suspect: a toy mouse left of the island, standing in
    a trail of coffee pawprints that leads from the spill to its feet.
    A wind-up key on its back gives the game away to everyone but
    the cat, who is pointing at it anyway."""
    # coffee pawprints marching from the puddle to the mouse
    def print_(cx, cy, s, rot):
        def R(x, y):
            return (cx + (x * math.cos(rot) - y * math.sin(rot)) * s,
                    cy + (x * math.sin(rot) + y * math.cos(rot)) * s)
        px, py = R(0, 8)
        ell(px, py, 16 * s, 13 * s, C('d99a55'), rot)
        for dx, dy in [(-18, -9), (-6, -17), (6, -17), (18, -9)]:
            tx, ty = R(dx, dy)
            ell(tx, ty, 7 * s, 9.5 * s, C('d99a55'), rot)
    print_(330, 905, 0.9, -1.2)
    print_(262, 862, 0.95, -1.5)
    print_(205, 905, 1.0, -1.15)

    cx, cy = 168, 800
    # tail curling behind, coffee-dipped tip
    bez((cx - 78, cy + 38), (cx - 150, cy + 60), (cx - 168, cy - 20),
        (cx - 118, cy - 52), 13, PINK)
    circ(cx - 118, cy - 52, 13, COFFEE)
    # plump body facing the cat, sitting up like a defendant
    ell(cx, cy, 88, 96, INK)
    ell(cx, cy, 80, 88, MOUSE)
    ell(cx + 18, cy + 34, 46, 52, CREAM)
    # stitched seam down the belly
    for i in range(5):
        line(cx + 8, cy - 6 + i * 24, cx + 30, cy + 6 + i * 24, 6, MOUSE_D)
    # feet in the coffee, one clearly coffee-stained
    ell(cx - 52, cy + 88, 34, 19, MOUSE_D)
    ell(cx + 56, cy + 88, 34, 19, COFFEE)
    # little arms raised in surrender
    line(cx - 66, cy - 6, cx - 112, cy - 62, 26, MOUSE)
    line(cx + 70, cy - 2, cx + 112, cy - 58, 26, MOUSE)
    circ(cx - 114, cy - 66, 17, PINK)
    circ(cx + 114, cy - 62, 17, PINK)
    # head: round ears, button eyes, whiskers, stitched mouth
    for sx in (-1, 1):
        circ(cx + sx * 56, cy - 118, 36, INK)
        circ(cx + sx * 56, cy - 118, 30, MOUSE)
        circ(cx + sx * 56, cy - 118, 17, PINK)
    circ(cx, cy - 82, 66, INK)
    circ(cx, cy - 82, 59, MOUSE)
    ell(cx + 26, cy - 52, 34, 25, CREAM)
    circ(cx + 56, cy - 66, 11, PINK)                    # nose toward cat
    for sx in (-1, 1):
        circ(cx + sx * 26, cy - 96, 10, INK)            # button eyes
        circ(cx + sx * 26 - 3, cy - 100, 3.5, CREAM)
        for dy in (-4, 10):
            line(cx + 44, cy - 58 + dy, cx + 104, cy - 66 + dy * 2, 5, CREAM)
    arc(cx + 30, cy - 44, 18, 12, 0.1 * math.pi, 0.9 * math.pi, 6, MOUSE_D)
    # wind-up key sticking out of its back
    line(cx - 72, cy - 52, cx - 118, cy - 88, 13, C("90a4ae"))
    ring(cx - 136, cy - 104, 24, 24, 11, SUN)
    ring(cx - 104, cy - 128, 19, 19, 10, SUN)


def cat():
    """Centre stage on the dry island: wide innocent eyes to camera,
    one paw pressed to its chest (who, me?), the other pointing
    straight at the mouse.  Not one coffee spot on it.  Suspicious."""
    cx = 512
    # tail curled neatly around the island, tip dry and fluffy
    bez((cx + 150, 872), (cx + 238, 845), (cx + 232, 768), (cx + 178, 730),
        54, INK)
    bez((cx + 150, 872), (cx + 238, 845), (cx + 232, 768), (cx + 178, 730),
        44, CAT)
    for t in (0.3, 0.55, 0.8):
        bx = cx + 150 + 88 * math.sin(t * 2.5)
        by = 872 - 142 * t
        line(bx - 20, by + 10, bx + 22, by - 8, 15, CAT_D)
    circ(cx + 176, 724, 27, CAT_L)

    # sitting body
    ell(cx, 716, 178, 208, INK)
    ell(cx, 716, 168, 198, CAT)
    ell(cx - 112, 798, 74, 100, CAT_D)
    ell(cx + 112, 798, 74, 100, CAT_D)
    ell(cx, 740, 112, 158, CAT_L)
    # hind paws on the dry island
    for sx in (-1, 1):
        ell(cx + sx * 158, 898, 56, 32, CAT, sx * 0.35)
        ell(cx + sx * 172, 905, 33, 21, CREAM, sx * 0.35)
    # one front leg planted, paw spotless
    line(cx + 56, 758, cx + 60, 898, 62, CAT)
    ell(cx + 60, 910, 45, 29, CREAM)
    for dx in (-17, 0, 17):
        line(cx + 60 + dx, 893, cx + 60 + dx, 920, 6, INK)

    # pointing arm: stretched out toward the mouse, one toe extended
    line(cx - 128, 640, 318, 712, 58, INK)
    line(cx - 128, 640, 318, 712, 48, CAT)
    circ(306, 716, 40, INK)
    circ(306, 716, 34, CAT)
    line(282, 708, 232, 700, 24, CAT)          # the accusing toe
    circ(228, 700, 15, CREAM)
    circ(296, 742, 16, CAT_D)
    circ(322, 738, 15, CAT_D)
    # paw-on-chest arm: who, me?
    bez((cx + 132, 640), (cx + 150, 712), (cx + 96, 748), (cx + 38, 724),
        56, INK)
    bez((cx + 132, 640), (cx + 150, 712), (cx + 96, 748), (cx + 38, 724),
        46, CAT)
    ell(cx + 30, 720, 40, 34, CREAM, -0.5)
    for dx in (-14, 4, 20):
        line(cx + 30 + dx, 700, cx + 24 + dx, 726, 6, INK)

    # head: ears up, halo of innocence hovering just above
    hy = 432
    for sx in (-1, 1):
        poly([(cx + sx * 68, hy - 92), (cx + sx * 146, hy - 212),
              (cx + sx * 164, hy - 52)], INK)
        poly([(cx + sx * 76, hy - 90), (cx + sx * 139, hy - 197),
              (cx + sx * 154, hy - 60)], CAT)
        poly([(cx + sx * 94, hy - 92), (cx + sx * 132, hy - 170),
              (cx + sx * 141, hy - 78)], PINK)
    circ(cx, hy, 150, INK)
    circ(cx, hy, 141, CAT)
    for dx in (-50, 0, 50):
        line(cx + dx, hy - 136, cx + dx, hy - 90, 15, CAT_D)
    ell(cx, hy + 70, 86, 60, CREAM)
    # enormous innocent eyes, pupils up at the viewer, brows raised
    for sx in (-1, 1):
        ell(cx + sx * 60, hy - 26, 34, 42, CREAM)
        circ(cx + sx * 60, hy - 34, 19, INK)
        circ(cx + sx * 60 - 7, hy - 44, 7, CREAM)
        circ(cx + sx * 60 + 8, hy - 22, 4, CREAM)
        arc(cx + sx * 60, hy - 86, 38, 22, 1.12 * math.pi, 1.88 * math.pi,
            11, CAT_D)
        for i, dy in enumerate((-4, 18, 40)):
            bez((cx + sx * 76, hy + 50 + dy // 2),
                (cx + sx * 148, hy + 38 + dy),
                (cx + sx * 202, hy + 42 + dy),
                (cx + sx * 234, hy + 56 + dy), 6, CREAM)
    poly([(cx - 16, hy + 40), (cx + 16, hy + 40), (cx, hy + 60)], PINK)
    # tiny round "o" of shock
    ell(cx, hy + 92, 17, 21, INK)
    ell(cx, hy + 97, 10, 12, C("7a2436"))
    ell(cx - 106, hy + 74, 29, 18, PINK)
    ell(cx + 106, hy + 74, 29, 18, PINK)
    # the halo, slightly crooked
    ring(cx + 6, hy - 196, 74, 22, 15, SUN)
    ring(cx + 6, hy - 196, 74, 22, 7, C("ffe89a"))


def scene():
    room()
    spill()
    fallen_mug()
    toy_mouse()
    cat()


if __name__ == "__main__":
    scene()
    save(os.environ.get("ENTRY_OUT", "/output/entry.png"))
