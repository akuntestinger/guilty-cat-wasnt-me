#!/usr/bin/env python3
"""Wasn't Me: a wordless guilty-cat cartoon in pure Python.

An orange tabby sits beside a freshly knocked-over coffee mug, one paw
still resting on the mug, eyes slid hard away from it, ears flat, over a
caption that denies everything. Drawn with the standard library only,
supersampled 2x and box-downscaled, written as a 1024x1024 PNG to
$MAKEFUN_OUTPUT_DIR/entry.png when set, else /output/entry.png.
"""
import math
import os
import struct
import zlib

SS = 2
SIZE = 1024
CW = CH = SIZE * SS
pixels = bytearray(CW * CH * 3)


def rgb(hexs):
    return tuple(int(hexs[i:i + 2], 16) for i in (1, 3, 5))


CREAM = rgb("#F7E8C9")
FLOOR = rgb("#E8C98F")
ORANGE = rgb("#F2992E")
ORANGE_D = rgb("#D97A16")
MUZZLE = rgb("#FFF1D6")
PINK = rgb("#E87A8A")
TEAL = rgb("#1F8A8C")
TEAL_D = rgb("#146668")
WHITE = rgb("#FFFFFF")
COFFEE = rgb("#5A3317")
COFFEE_L = rgb("#7A4A22")
INK = rgb("#2B1A0E")
BAND = rgb("#3B2412")
BAND_TX = rgb("#FFF6E0")


def hspan(y, x0, x1, col):
    if 0 <= y < CH:
        x0, x1 = max(0, x0), min(CW, x1)
        if x1 > x0:
            i = (y * CW + x0) * 3
            pixels[i:i + (x1 - x0) * 3] = bytes(col) * (x1 - x0)


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0 * SS), int(y1 * SS)):
        hspan(y, int(x0 * SS), int(x1 * SS), col)


def rrect(x0, y0, x1, y1, r, col):
    for y in range(int(y0 * SS), int(y1 * SS)):
        yy = y / SS
        dy = max(y0 + r - yy, 0.0, yy - (y1 - r))
        inset = 0.0 if dy == 0 else r - math.sqrt(max(0.0, r * r - dy * dy))
        hspan(y, int((x0 + inset) * SS), int((x1 - inset) * SS), col)


def ellipse(cx, cy, rx, ry, col, rot=0.0):
    if rot == 0.0:
        for y in range(int((cy - ry) * SS), int((cy + ry) * SS)):
            yy = (y / SS - cy) / ry
            if abs(yy) < 1:
                dx = rx * math.sqrt(1 - yy * yy)
                hspan(y, int((cx - dx) * SS), int((cx + dx) * SS), col)
        return
    c, s = math.cos(rot), math.sin(rot)
    ext = math.sqrt((rx * c) ** 2 + (ry * s) ** 2)
    exty = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
    for y in range(int((cy - exty) * SS), int((cy + exty) * SS)):
        yy = y / SS - cy
        run = None
        for x in range(int((cx - ext) * SS), int((cx + ext) * SS)):
            xx = x / SS - cx
            u = (xx * c + yy * s) / rx
            v = (-xx * s + yy * c) / ry
            inside = u * u + v * v <= 1.0
            if inside and run is None:
                run = x
            elif not inside and run is not None:
                hspan(y, run, x, col)
                run = None
        if run is not None:
            hspan(y, run, int((cx + ext) * SS), col)


def poly(pts, col):
    n = len(pts)
    ys = [p[1] for p in pts]
    for y in range(int(min(ys) * SS), int(max(ys) * SS)):
        yy = y / SS
        nodes = []
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            hspan(y, int(nodes[i] * SS), int(nodes[i + 1] * SS), col)


def line(x1, y1, x2, y2, w, col):
    """Thick round-capped segment."""
    r = w / 2.0
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    for y in range(int((min(y1, y2) - r) * SS), int((max(y1, y2) + r) * SS)):
        yy = y / SS
        run = None
        for x in range(int((min(x1, x2) - r) * SS), int((max(x1, x2) + r) * SS)):
            xx = x / SS
            t = max(0.0, min(1.0, ((xx - x1) * dx + (yy - y1) * dy) / length2))
            px, py = x1 + t * dx, y1 + t * dy
            inside = (xx - px) ** 2 + (yy - py) ** 2 <= r * r
            if inside and run is None:
                run = x
            elif not inside and run is not None:
                hspan(y, run, x, col)
                run = None
        if run is not None:
            hspan(y, run, int((max(x1, x2) + r) * SS), col)


def arc(cx, cy, rx, ry, a0, a1, w, col):
    steps = 48
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, col)
        prev = p


# 5x7 bitmap font for the caption letters we need.
FONT = {
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "'": ["00100", "00100", "01000", "00000", "00000", "00000", "00000"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    " ": ["00000"] * 7,
}


def text(s, cx, y, scale, col):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2
    for ch in s:
        glyph = FONT[ch]
        for row in range(7):
            for col_i in range(5):
                if glyph[row][col_i] == "1":
                    rect(x + col_i * scale, y + row * scale,
                         x + (col_i + 1) * scale, y + (row + 1) * scale, col)
        x += 6 * scale


def draw():
    # Room: plain wall and floor.
    rect(0, 0, SIZE, 800, CREAM)
    rect(0, 800, SIZE, 930, FLOOR)
    rect(0, 796, SIZE, 804, rgb("#DDB978"))

    # Coffee spill first (under mug and paw): puddle spreading right/down.
    ellipse(905, 885, 95, 42, COFFEE)
    ellipse(845, 862, 80, 34, COFFEE)
    ellipse(955, 845, 48, 26, COFFEE)
    ellipse(880, 878, 52, 20, COFFEE_L)
    ellipse(790, 900, 34, 14, COFFEE)
    ellipse(985, 905, 16, 9, COFFEE)      # satellite droplets
    ellipse(730, 915, 13, 8, COFFEE)
    ellipse(940, 918, 11, 7, COFFEE)

    # Tail curling around the left side along the floor.
    arc(300, 790, 185, 95, math.radians(95), math.radians(215), 54, ORANGE)
    arc(300, 790, 185, 95, math.radians(150), math.radians(168), 56, ORANGE_D)
    arc(300, 790, 185, 95, math.radians(195), math.radians(210), 56, ORANGE_D)

    # Body: big sitting trapezoid-ellipse, haunches, cream belly.
    ellipse(430, 665, 262, 240, ORANGE)
    ellipse(238, 822, 105, 82, ORANGE)   # left haunch
    ellipse(622, 822, 105, 82, ORANGE)   # right haunch
    ellipse(430, 715, 150, 165, MUZZLE)  # belly

    # Left front leg planted innocently; right leg reaches to the mug.
    line(338, 640, 332, 852, 74, ORANGE)
    ellipse(332, 868, 56, 30, ORANGE)
    line(332, 852, 332, 878, 6, ORANGE_D)
    line(312, 850, 310, 874, 6, ORANGE_D)
    line(352, 850, 354, 874, 6, ORANGE_D)
    line(585, 590, 725, 712, 72, ORANGE)  # reaching leg (paw drawn over mug)

    # The knocked-over mug: teal body on its side, mouth to the right.
    arc(768, 712, 62, 52, math.radians(180), math.radians(360), 26, TEAL_D)  # handle
    rrect(688, 712, 892, 868, 34, TEAL)
    rect(726, 712, 762, 868, WHITE)      # white band
    ellipse(892, 790, 34, 78, WHITE)     # rim
    ellipse(894, 790, 24, 64, COFFEE)    # coffee inside the mouth
    ellipse(886, 762, 9, 20, COFFEE_L)
    # Fresh drip from mouth into the puddle.
    line(905, 845, 912, 888, 13, COFFEE)

    # The guilty paw, still resting on top of the mug.
    ellipse(742, 714, 62, 40, ORANGE, rot=math.radians(-18))
    line(716, 692, 710, 720, 7, ORANGE_D)  # toe lines
    line(744, 686, 742, 716, 7, ORANGE_D)
    line(772, 692, 776, 718, 7, ORANGE_D)

    # Airplane ears, flattened sideways-down (behind head).
    poly([(268, 190), (88, 318), (238, 372)], ORANGE)
    poly([(592, 190), (772, 318), (622, 372)], ORANGE)
    poly([(248, 232), (140, 312), (238, 338)], PINK)
    poly([(612, 232), (720, 312), (622, 338)], PINK)

    # Head: huge, ~49% of canvas width.
    ellipse(430, 332, 252, 228, ORANGE)
    # Forehead and cheek stripes.
    for sx in (372, 430, 488):
        line(sx, 128, sx, 178, 22, ORANGE_D)
    line(196, 372, 248, 388, 18, ORANGE_D)
    line(200, 422, 250, 430, 18, ORANGE_D)
    line(664, 372, 612, 388, 18, ORANGE_D)
    line(660, 422, 610, 430, 18, ORANGE_D)

    # Cream muzzle, pink nose, tiny frozen "o" mouth shifted away from mug.
    ellipse(430, 452, 138, 82, MUZZLE)
    poly([(404, 408), (456, 408), (430, 438)], PINK)
    ellipse(414, 478, 17, 20, INK)
    ellipse(414, 478, 9, 12, MUZZLE)

    # Whiskers, bold and drooping.
    for dy, ey in ((-14, 452), (8, 482), (30, 512)):
        line(338, 448 + dy, 196, ey, 7, INK)
        line(522, 448 + dy, 664, ey, 7, INK)

    # Eyes: big whites, pupils slammed hard LEFT, away from the mug.
    for ex in (338, 522):
        ellipse(ex, 332, 58, 70, WHITE)
        ellipse(ex - 30, 340, 25, 34, INK)
        ellipse(ex - 38, 326, 8, 10, WHITE)
        # Upper lid covering the top quarter, angled down toward centre.
        poly([(ex - 62, 238), (ex + 62, 238), (ex + 62, 294),
              (ex - 62, 308)], ORANGE)
    # Guilty brows: inner ends raised.
    line(282, 252, 392, 226, 17, INK)
    line(578, 252, 468, 226, 17, INK)

    # Caption band: the denial.
    rect(0, 930, SIZE, SIZE, BAND)
    text("WASN'T ME.", 512, 948, 8, BAND_TX)


def write_png(path):
    # Box-downscale SS x SS to SIZE x SIZE.
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        for x in range(SIZE):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += pixels[i]
                    g += pixels[i + 1]
                    b += pixels[i + 2]
            o = (y * SIZE + x) * 3
            n = SS * SS
            out[o], out[o + 1], out[o + 2] = r // n, g // n, b // n
    raw = b"".join(b"\x00" + bytes(out[y * SIZE * 3:(y + 1) * SIZE * 3])
                   for y in range(SIZE))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
