#!/usr/bin/env python3
"""MISO ON NIGHTS - one image: a cat working the night shift at a
convenience store.

Stdlib only (no PIL): a tiny software rasterizer draws the scene at 2x
supersampling into a bytearray, box-downsamples to 1024x1024 for clean
anti-aliased edges, and writes the PNG with a hand-rolled encoder
(zlib + struct + binascii CRC). Fully deterministic: no randomness, no
clock, no network, no file reads. Writes /output/entry.png (falling
back to ./entry.png when /output is not writable, for local runs).

Composition (2-second read): one huge saturated orange tabby fills the
frame behind the checkout counter, wearing a teal apron and a MISO name
tag, one paw pressing a scanner whose red beam hits a tuna can. A wall
clock reads 3:07, an OPEN 24H sign glows, packed snack shelves and a
moonlit window sell the convenience store at 3 a.m.
"""
import binascii
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024 * S           # working canvas
px = bytearray(W * H * 3)  # RGB framebuffer


def put(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        px[i:i + 3] = bytes(c)


def rect(x0, y0, x1, y1, c):
    x0, y0 = max(0, int(x0)), max(0, int(y0))
    x1, y1 = min(W, int(x1)), min(H, int(y1))
    row = bytes(c) * (x1 - x0)
    for y in range(y0, y1):
        i = (y * W + x0) * 3
        px[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, c):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        if not 0 <= y < H:
            continue
        t = (y - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        rect(cx - dx, y, cx + dx, y + 1, c)


def circle(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def poly(pts, c):
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        if not 0 <= y < H:
            continue
        xs = []
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            rect(xs[i], y, xs[i + 1], y + 1, c)


def line(x0, y0, x1, y1, w, c):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / (w * 0.22)))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, c)


def rrect(x0, y0, x1, y1, r, c):
    rect(x0 + r, y0, x1 - r, y1, c)
    rect(x0, y0 + r, x1, y1 - r, c)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, c)


def ring(cx, cy, r, w, c):
    for y in range(int(cy - r), int(cy + r) + 1):
        if not 0 <= y < H:
            continue
        t = (y - cy) / r
        if abs(t) >= 1:
            continue
        dx = r * math.sqrt(1 - t * t)
        t2 = (y - cy) / (r - w)
        if abs(t2) < 1:
            dx2 = (r - w) * math.sqrt(1 - t2 * t2)
            rect(cx - dx, y, cx - dx2, y + 1, c)
            rect(cx + dx2, y, cx + dx, y + 1, c)
        else:
            rect(cx - dx, y, cx + dx, y + 1, c)


# 5x7 bitmap font, rows top-to-bottom, '#' = ink. Only glyphs we print.
FONT = {
    'A': ".##./#..#/#..#/####/#..#/#..#/#..#",
    'B': "###./#..#/#..#/###./#..#/#..#/###.",
    'C': ".###/#.../#.../#.../#.../#.../.###",
    'E': "####/#.../#.../###./#.../#.../####",
    'H': "#..#/#..#/#..#/####/#..#/#..#/#..#",
    'I': "####/.##./.##./.##./.##./.##./####",
    'K': "#..#/#.#./##../#.../##../#.#./#..#",
    'M': "#..#/####/####/#..#/#..#/#..#/#..#",
    'N': "#..#/##.#/##.#/#.##/#.##/#..#/#..#",
    'O': ".##./#..#/#..#/#..#/#..#/#..#/.##.",
    'P': "###./#..#/#..#/###./#.../#.../#...",
    'S': ".###/#.../#.../.##./...#/...#/###.",
    'T': "####/.##./.##./.##./.##./.##./.##.",
    'U': "#..#/#..#/#..#/#..#/#..#/#..#/.##.",
    'X': "#..#/#..#/.##./.##./.##./#..#/#..#",
    '0': ".##./#..#/#.##/#.##/##.#/#..#/.##.",
    '1': ".##./###./.##./.##./.##./.##./####",
    '2': ".##./#..#/...#/..#./.#../#.../####",
    '3': "###./...#/...#/.##./...#/...#/###.",
    '4': "..#./.##./#.#./#..#/####/...#/...#",
    '7': "####/...#/..#./..#./.#../.#../.#..",
    ':': "..../.##./.##./..../.##./.##./....",
    '.': "..../..../..../..../..../..../.##.",
    '$': "..#./####/#.#./.##./.#.#/####/..#.",
    ' ': "..../..../..../..../..../..../....",
}


def text(s, cx, cy, scale, c):
    """Draw string centered at (cx, cy); scale = px per font cell."""
    cw = 5 * scale
    x = cx - (len(s) * cw - scale) / 2
    y = cy - 7 * scale / 2
    for ch in s:
        glyph = FONT[ch].split('/')
        for gy, row in enumerate(glyph):
            for gx, cell in enumerate(row):
                if cell == '#':
                    rect(x + gx * scale, y + gy * scale,
                         x + (gx + 1) * scale, y + (gy + 1) * scale, c)
        x += cw


def star(cx, cy, r, c):
    poly([(cx, cy - r), (cx + r * 0.28, cy - r * 0.28), (cx + r, cy),
          (cx + r * 0.28, cy + r * 0.28), (cx, cy + r),
          (cx - r * 0.28, cy + r * 0.28), (cx - r, cy),
          (cx - r * 0.28, cy - r * 0.28)], c)


def write_png(path):
    """Box-downsample 2x -> 1024x1024 and encode PNG by hand."""
    ow = oh = 1024
    raw = bytearray()
    for y in range(oh):
        raw.append(0)  # filter: none
        sy = y * S
        for x in range(ow):
            sx = x * S
            r = g = b = 0
            for dy in range(S):
                base = ((sy + dy) * W + sx) * 3
                for dx in range(S):
                    i = base + dx * 3
                    r += px[i]; g += px[i + 1]; b += px[i + 2]
            n = S * S
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data +
                struct.pack('>I', binascii.crc32(tag + data) & 0xffffffff))

    ihdr = struct.pack('>IIBBBBB', ow, oh, 8, 2, 0, 0, 0)
    png = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) +
           chunk(b'IDAT', zlib.compress(bytes(raw), 9)) +
           chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)
    return len(png)


# ---- scene, authored in 1024-space, scaled by S -------------------------
def R(x0, y0, x1, y1, c): rect(x0 * S, y0 * S, x1 * S, y1 * S, c)
def RR(x0, y0, x1, y1, r, c): rrect(x0 * S, y0 * S, x1 * S, y1 * S, r * S, c)
def E(cx, cy, rx, ry, c): ellipse(cx * S, cy * S, rx * S, ry * S, c)
def C(cx, cy, r, c): circle(cx * S, cy * S, r * S, c)
def P(pts, c): poly([(x * S, y * S) for x, y in pts], c)
def L(x0, y0, x1, y1, w, c): line(x0 * S, y0 * S, x1 * S, y1 * S, w * S, c)
def TX(s, cx, cy, scale, c): text(s, cx * S, cy * S, scale * S, c)
def RG(cx, cy, r, w, c): ring(cx * S, cy * S, r * S, w * S, c)
def ST(cx, cy, r, c): star(cx * S, cy * S, r * S, c)

# palette: saturated, mid-bright, almost no near-black
WALL   = (24, 105, 122)
WALL_D = (17, 82, 97)
CREAM  = (255, 243, 214)
CORAL  = (255, 92, 72)
TEAL   = (0, 168, 150)
TEAL_D = (0, 128, 116)
YELLOW = (255, 196, 0)
ORANGE = (247, 143, 30)     # the cat
ORANGE_D = (214, 105, 16)   # tabby stripes
PINK   = (255, 138, 150)
INK    = (38, 34, 48)
WHITE  = (255, 255, 255)
NIGHT  = (26, 42, 92)
RED    = (235, 45, 55)
GREEN  = (52, 199, 123)
PURPLE = (138, 92, 246)
BLUE   = (52, 140, 255)
BROWN  = (150, 96, 52)


def shelf(x0, x1, y_top):
    """One packed snack shelf unit: 3 boards of cans/boxes/bottles."""
    R(x0 - 6, y_top - 10, x1 + 6, y_top + 330, WALL_D)
    goods = [CORAL, YELLOW, GREEN, BLUE, PURPLE, PINK, TEAL, ORANGE]
    for row in range(3):
        yb = y_top + row * 108
        R(x0 - 6, yb + 92, x1 + 6, yb + 104, BROWN)
        x = x0 + 4
        i = row * 3
        while x < x1 - 34:
            c = goods[i % len(goods)]
            kind = i % 3
            if kind == 0:      # can
                RR(x, yb + 34, x + 34, yb + 92, 5, c)
                R(x, yb + 52, x + 34, yb + 74, CREAM)
                C(x + 17, yb + 63, 7, c)
            elif kind == 1:    # box
                RR(x, yb + 18, x + 40, yb + 92, 4, c)
                R(x + 5, yb + 30, x + 35, yb + 46, WHITE)
                C(x + 20, yb + 68, 10, YELLOW if c != YELLOW else CORAL)
            else:              # bottle
                RR(x + 8, yb + 8, x + 26, yb + 26, 4, c)
                RR(x + 2, yb + 24, x + 32, yb + 92, 8, c)
                R(x + 2, yb + 52, x + 32, yb + 72, CREAM)
            x += 46
            i += 1


def scene():
    # wall + floor
    R(0, 0, 1024, 1024, WALL)
    for y in range(0, 760, 64):                     # subtle wall panels
        R(0, y, 1024, y + 3, WALL_D)
    R(0, 900, 1024, 1024, (240, 230, 205))          # checker floor
    for i in range(8):
        for j in range(2):
            if (i + j) % 2 == 0:
                R(i * 128, 900 + j * 62, i * 128 + 128, 962 + j * 62,
                  (196, 216, 208))

    # moonlit window, top-left: it is clearly the middle of the night
    RR(36, 36, 252, 300, 18, CREAM)
    RR(52, 52, 236, 284, 12, NIGHT)
    C(176, 118, 34, YELLOW)
    C(158, 106, 30, NIGHT)                          # crescent bite
    for sx, sy, sr in ((92, 92, 11), (120, 170, 8), (205, 205, 9),
                       (84, 238, 8), (150, 252, 7)):
        ST(sx, sy, sr, CREAM)
    R(138, 52, 150, 284, CREAM)
    R(52, 160, 236, 172, CREAM)

    # packed shelves flanking the cat
    shelf(268, 452, 120)
    shelf(640, 824, 120)

    # OPEN 24H sign, top centre, glowing coral
    RR(368, 26, 656, 104, 20, CORAL)
    RR(378, 36, 646, 94, 14, (255, 116, 92))
    TX("OPEN 24H", 512, 66, 6.5, WHITE)

    # wall clock, top-right: 3:07 a.m.
    C(922, 128, 78, CORAL)
    C(922, 128, 66, CREAM)
    for a in range(12):
        ang = a * math.pi / 6
        L(922 + 52 * math.sin(ang), 128 - 52 * math.cos(ang),
          922 + 60 * math.sin(ang), 128 - 60 * math.cos(ang), 5, INK)
    L(922, 128, 922 + 34, 128 + 8, 10, INK)         # hour hand just past 3
    L(922, 128, 922 + 30, 128 - 44, 7, INK)         # minute hand on 7 min
    C(922, 128, 8, CORAL)

    # speech bubble: the whole joke in one sleepy word
    E(156, 392, 132, 64, WHITE)
    P([(228, 420), (300, 470), (210, 452)], WHITE)
    TX("NEXT...", 156, 394, 6.5, INK)

    # ---------------- the cat: huge, saturated, centre frame ----------
    # tail curling up beside the counter
    L(770, 760, 856, 640, 54, ORANGE)
    L(856, 640, 838, 540, 50, ORANGE)
    L(838, 540, 800, 486, 44, ORANGE_D)
    L(832, 596, 872, 612, 15, ORANGE_D)
    L(818, 688, 862, 696, 15, ORANGE_D)
    # ears
    P([(300, 300), (322, 96), (470, 196)], ORANGE)
    P([(724, 300), (702, 96), (554, 196)], ORANGE)
    P([(330, 262), (342, 148), (428, 208)], PINK)
    P([(694, 262), (682, 148), (596, 208)], PINK)
    # head
    E(512, 400, 252, 222, ORANGE)
    # forehead tabby stripes
    for dx, tilt in ((-92, -16), (-34, -6), (34, 6), (92, 16)):
        L(512 + dx, 196, 512 + dx + tilt, 262, 17, ORANGE_D)
    # cheek stripes
    for sgn in (-1, 1):
        L(512 + sgn * 238, 420, 512 + sgn * 176, 438, 15, ORANGE_D)
        L(512 + sgn * 230, 478, 512 + sgn * 172, 488, 15, ORANGE_D)
    # muzzle
    E(512, 520, 138, 92, CREAM)
    # sleepy half-lidded eyes, looking straight at the customer
    for sgn in (-1, 1):
        ex = 512 + sgn * 108
        E(ex, 408, 52, 58, WHITE)
        C(ex, 420, 34, (32, 160, 90))
        E(ex, 420, 13, 30, INK)
        C(ex - 12, 404, 9, WHITE)
        E(ex, 362, 56, 34, ORANGE)                  # heavy eyelid
        L(ex - 52, 388, ex + 52, 388, 8, ORANGE_D)  # lid line
        L(ex - 46, 330, ex + 40, 320, 11, ORANGE_D) # tired brow
    # nose + small flat mouth: professional, unimpressed
    P([(488, 492), (536, 492), (512, 520)], PINK)
    L(512, 520, 512, 538, 7, INK)
    L(512, 538, 482, 548, 7, INK)
    L(512, 538, 542, 548, 7, INK)
    # whiskers
    for sgn in (-1, 1):
        for dy, tilt in ((-16, -26), (8, 0), (32, 26)):
            L(512 + sgn * 120, 512 + dy, 512 + sgn * 268, 512 + dy + tilt,
              6, WHITE)
    # blush
    E(330, 500, 34, 20, PINK)
    E(694, 500, 34, 20, PINK)

    # torso in a teal apron with a name tag
    P([(330, 1024), (356, 640), (668, 640), (694, 1024)], TEAL)
    P([(356, 640), (668, 640), (660, 700), (364, 700)], TEAL_D)
    L(430, 612, 470, 668, 20, TEAL_D)               # apron straps
    L(594, 612, 554, 668, 20, TEAL_D)
    RR(382, 698, 508, 754, 10, WHITE)               # name tag
    C(404, 726, 9, CORAL)
    TX("MISO", 456, 727, 5, INK)
    RR(536, 724, 640, 792, 12, TEAL_D)              # apron pocket
    L(566, 726, 566, 700, 12, YELLOW)               # pen in pocket
    C(566, 694, 8, CORAL)

    # ---------------- checkout counter --------------------------------
    R(0, 792, 1024, 1024, (255, 170, 60))
    R(0, 792, 1024, 830, CREAM)
    for i in range(8):                              # counter front stripes
        if i % 2 == 0:
            R(i * 128, 880, i * 128 + 64, 1024, (240, 140, 40))
    TX("CHECKOUT", 512, 918, 8, WHITE)

    # till with a glowing screen, right of the cat
    RR(796, 640, 986, 800, 16, INK)
    RR(816, 660, 966, 740, 10, (170, 240, 210))
    TX("$4.20", 891, 688, 6, INK)
    TX("3:07 AM", 891, 724, 4, TEAL_D)
    for r in range(2):
        for cc in range(5):
            RR(822 + cc * 30, 752 + r * 22, 844 + cc * 30, 768 + r * 22, 4,
               [CORAL, YELLOW, GREEN, BLUE, PINK][(cc + r) % 5])

    # left paw resting on the counter, right paw on the scanner
    E(268, 806, 74, 40, ORANGE)
    for dx in (-40, 0, 40):
        L(268 + dx, 786, 268 + dx, 812, 7, ORANGE_D)
    # tuna can waiting to be scanned, barcode facing the beam
    RR(596, 724, 700, 800, 8, BLUE)
    R(596, 748, 700, 776, CREAM)
    C(632, 762, 12, CORAL)
    for i in range(6):
        R(656 + i * 7, 752, 660 + i * 7, 772, INK)
    # scanner gun in the right paw, red beam on the barcode
    L(700, 648, 664, 752, 14, RED)
    C(664, 754, 12, RED)                  # beam to the barcode
    L(716, 660, 682, 760, 5, (255, 120, 120))
    P([(694, 600), (792, 600), (792, 668), (748, 668), (748, 756),
       (706, 756)], INK)
    R(694, 614, 792, 632, CORAL)
    C(743, 584, 13, RED)                            # scanner light
    E(728, 736, 56, 44, ORANGE)                     # paw gripping handle
    for dx in (-28, 2, 32):
        L(728 + dx, 708, 728 + dx, 736, 7, ORANGE_D)

    # coffee keeping the cashier alive + service bell
    P([(96, 706), (196, 706), (186, 800), (106, 800)], WHITE)
    R(100, 736, 192, 772, CORAL)
    TX("3AM", 146, 755, 5, WHITE)
    RR(92, 692, 200, 710, 8, INK)
    for dx in (-26, 0, 26):                         # steam curls
        L(146 + dx, 676, 146 + dx - 12, 646, 7, CREAM)
        L(146 + dx - 12, 646, 146 + dx + 8, 618, 7, CREAM)
    E(452, 796, 52, 26, YELLOW)                     # bell
    C(452, 764, 11, INK)
    R(394, 806, 510, 818, INK)


def main():
    scene()
    out = '/output/entry.png'
    try:
        os.makedirs('/output', exist_ok=True)
        n = write_png(out)
    except OSError:
        out = 'entry.png'
        n = write_png(out)
    print('wrote', out, n, 'bytes, 1024x1024')


if __name__ == '__main__':
    main()
