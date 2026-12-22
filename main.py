#!/usr/bin/env python3
"""Mochi on the night shift: one 1024x1024 picture, pure stdlib.

A tired orange tabby in a tiny uniform works the till of a convenience
store at 3 a.m. Drawn as flat vector shapes on a 2x supersampled buffer,
then averaged down and written as a PNG with zlib/struct only.
"""
import hashlib
import math
import os
import struct
import zlib

SS = 2                 # supersampling factor for anti-aliasing
SIZE = 1024
W = SIZE * SS
buf = bytearray(W * W * 3)


def C(hexcode):
    return bytes.fromhex(hexcode)


# palette: warm fluorescent store against a deep-blue night
WALL = C("f6e7c8")
WALL_LOW = C("eed9ae")
TEAL = C("0e7c7b")
TEAL_DARK = C("0a5c5e")
TEAL_LIGHT = C("35a7a0")
CREAM = C("fff6e3")
NIGHT = C("16264f")
NIGHT_LIGHT = C("243a73")
MOON = C("ffe9a8")
PINK = C("ff5d8f")
RED = C("e63946")
ORANGE = C("f59b42")
ORANGE_DARK = C("d97a26")
ORANGE_PALE = C("ffd9a8")
INK = C("2b2118")
WHITE = C("ffffff")
GREY = C("8d99ae")
DARK = C("33415c")
YELLOW = C("ffc93c")
GREEN = C("7bc950")
BLUE = C("4ea8de")
PURPLE = C("9b5de5")


def _row(y, x0, x1, color):
    if y < 0 or y >= W:
        return
    x0 = max(0, x0)
    x1 = min(W, x1)
    if x1 <= x0:
        return
    start = (y * W + x0) * 3
    buf[start:start + (x1 - x0) * 3] = color * (x1 - x0)


def rect(x0, y0, x1, y1, color):
    for y in range(int(y0 * SS), int(y1 * SS)):
        _row(y, int(x0 * SS), int(x1 * SS), color)


def rrect(x0, y0, x1, y1, r, color):
    for yy in range(int(y0 * SS), int(y1 * SS)):
        y = yy / SS
        dy = max(y0 + r - y, y - (y1 - r), 0.0)
        inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0.0
        _row(yy, int((x0 + inset) * SS), int((x1 - inset) * SS), color)


def ellipse(cx, cy, rx, ry, color):
    for yy in range(int((cy - ry) * SS), int((cy + ry) * SS)):
        y = (yy + 0.5) / SS
        t = (y - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _row(yy, int((cx - dx) * SS), int((cx + dx) * SS), color)


def poly(points, color):
    ys = [p[1] for p in points]
    for yy in range(int(min(ys) * SS), int(max(ys) * SS)):
        y = (yy + 0.5) / SS
        hits = []
        for i in range(len(points)):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % len(points)]
            if (y0 <= y < y1) or (y1 <= y < y0):
                hits.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        hits.sort()
        for i in range(0, len(hits) - 1, 2):
            _row(yy, int(hits[i] * SS), int(hits[i + 1] * SS), color)


def line(x0, y0, x1, y1, width, color):
    r = width / 2
    vx, vy = x1 - x0, y1 - y0
    length2 = vx * vx + vy * vy or 1.0
    for yy in range(int((min(y0, y1) - r) * SS), int((max(y0, y1) + r) * SS)):
        y = (yy + 0.5) / SS
        for xx in range(int((min(x0, x1) - r) * SS), int((max(x0, x1) + r) * SS)):
            x = (xx + 0.5) / SS
            t = max(0.0, min(1.0, ((x - x0) * vx + (y - y0) * vy) / length2))
            dx, dy = x - (x0 + t * vx), y - (y0 + t * vy)
            if dx * dx + dy * dy <= r * r and 0 <= xx < W and 0 <= yy < W:
                i = (yy * W + xx) * 3
                buf[i:i + 3] = color


def curve(points, width, color):
    for a, b in zip(points, points[1:]):
        line(a[0], a[1], b[0], b[1], width, color)


GLYPHS = {
    "M": "10001 11011 10101 10101 10001 10001 10001",
    "A": "01110 10001 10001 11111 10001 10001 10001",
    "R": "11110 10001 10001 11110 10100 10010 10001",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "2": "01110 10001 00001 00010 00100 01000 11111",
    "4": "00010 00110 01010 10010 11111 00010 00010",
    "H": "10001 10001 10001 11111 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110",
    "C": "01110 10001 10000 10000 10000 10001 01110",
    "I": "01110 00100 00100 00100 00100 00100 01110",
    "3": "11110 00001 00001 01110 00001 00001 11110",
    ":": "00000 00100 00100 00000 00100 00100 00000",
    "0": "01110 10001 10011 10101 11001 10001 01110",
    "P": "11110 10001 10001 11110 10000 10000 10000",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "N": "10001 11001 10101 10011 10001 10001 10001",
    "L": "10000 10000 10000 10000 10000 10000 11111",
    "K": "10001 10010 10100 11000 10100 10010 10001",
    " ": "00000 00000 00000 00000 00000 00000 00000",
}


def text(s, cx, y, scale, color):
    width = len(s) * 6 * scale - scale
    x = cx - width / 2
    for ch in s:
        rows = GLYPHS[ch].split()
        for ry, row in enumerate(rows):
            for rx, bit in enumerate(row):
                if bit == "1":
                    rect(x + rx * scale, y + ry * scale,
                         x + (rx + 1) * scale, y + (ry + 1) * scale, color)
        x += 6 * scale


def store_background():
    rect(0, 0, SIZE, SIZE, WALL)
    rect(0, 560, SIZE, SIZE, WALL_LOW)
    # top sign band with awning stripes
    rect(0, 0, SIZE, 96, TEAL_DARK)
    for i in range(16):
        if i % 2 == 0:
            rect(i * 64, 84, i * 64 + 64, 104, TEAL)
    text("MART 24H", 512, 24, 7, CREAM)
    # hanging lamp glow
    ellipse(512, 150, 330, 46, C("fff1cf"))
    rect(500, 104, 524, 128, DARK)
    rrect(392, 126, 632, 158, 16, YELLOW)
    # night window, left
    rrect(36, 140, 292, 486, 18, TEAL_DARK)
    rrect(52, 156, 276, 470, 12, NIGHT)
    ellipse(214, 224, 42, 42, MOON)
    ellipse(196, 210, 38, 38, NIGHT)
    for sx, sy in [(92, 200), (140, 262), (84, 320), (238, 330), (176, 176)]:
        ellipse(sx, sy, 5, 5, WHITE)
    rect(156, 156, 168, 470, TEAL_DARK)
    text("OPEN", 150, 392, 5, PINK)
    # snack shelves, right
    rrect(648, 140, 988, 540, 14, TEAL_DARK)
    rrect(664, 156, 972, 524, 10, C("fdf3da"))
    packet_colors = [RED, YELLOW, GREEN, BLUE, PURPLE, PINK]
    for shelf in range(3):
        top = 176 + shelf * 122
        for i in range(5):
            x = 684 + i * 58
            color = packet_colors[(i + shelf * 2) % len(packet_colors)]
            rrect(x, top, x + 44, top + 82, 7, color)
            rect(x + 7, top + 14, x + 37, top + 34, CREAM)
            ellipse(x + 22, top + 58, 11, 11, CREAM)
        rect(664, top + 88, 972, top + 100, TEAL)


def cat():
    # ears, tall enough to read at a glance
    poly([(252, 332), (282, 150), (402, 252)], ORANGE)
    poly([(578, 332), (548, 150), (428, 252)], ORANGE)
    poly([(288, 296), (304, 202), (366, 256)], PINK)
    poly([(542, 296), (526, 202), (464, 256)], PINK)
    # body in a tiny teal uniform, behind the counter
    ellipse(415, 738, 214, 196, TEAL)
    poly([(352, 556), (478, 556), (415, 664)], CREAM)      # shirt V
    rect(407, 612, 423, 712, TEAL_DARK)                    # placket
    for by in (640, 676):
        ellipse(415, by, 7, 7, YELLOW)
    # name tag: the concrete comic detail, on the left chest
    rrect(258, 592, 364, 638, 8, WHITE)
    rect(258, 592, 364, 604, RED)
    text("MOCHI", 311, 608, 3, INK)
    # head
    ellipse(415, 402, 198, 178, ORANGE)
    ellipse(415, 492, 120, 86, ORANGE_PALE)                # muzzle
    # tabby cheek stripes
    line(232, 430, 288, 444, 15, ORANGE_DARK)
    line(598, 430, 542, 444, 15, ORANGE_DARK)
    # little work cap, worn at a tired angle
    ellipse(415, 244, 150, 66, TEAL)
    rrect(292, 250, 574, 282, 16, TEAL_DARK)
    ellipse(415, 192, 20, 14, YELLOW)
    text("MART", 415, 216, 3, CREAM)
    # half-lidded eyes: done this job for years
    for ex in (334, 496):
        ellipse(ex, 412, 44, 40, WHITE)
        ellipse(ex, 424, 21, 24, INK)
        ellipse(ex + 7, 416, 7, 7, WHITE)
        # heavy eyelid across the top half
        poly([(ex - 46, 412), (ex + 46, 412), (ex + 40, 374), (ex - 40, 374)], ORANGE)
        line(ex - 46, 414, ex + 46, 414, 8, ORANGE_DARK)
        # tired bags under the eyes
        curve([(ex - 34, 468), (ex, 478), (ex + 34, 468)], 6, ORANGE_DARK)
    # nose and flat, unimpressed mouth
    poly([(397, 476), (433, 476), (415, 496)], PINK)
    curve([(415, 496), (415, 512), (391, 522)], 7, INK)
    curve([(415, 512), (439, 522)], 7, INK)
    # whiskers
    for wy, tilt in [(478, -14), (504, 0), (530, 14)]:
        line(288, wy, 188, wy + tilt, 6, C("c98a4b"))
        line(542, wy, 642, wy + tilt, 6, C("c98a4b"))
    # blush of exhaustion
    ellipse(278, 488, 34, 18, C("ffb59e"))
    ellipse(552, 488, 34, 18, C("ffb59e"))


def counter_and_till():
    # counter front and top slab
    rect(0, 716, SIZE, SIZE, TEAL)
    for i in range(4):
        rrect(36 + i * 256, 786, 244 + i * 256, 966, 16, TEAL_LIGHT)
    # paw-print logo on the counter front
    ellipse(512, 902, 58, 44, CREAM)
    for px, py in [(442, 846), (492, 828), (544, 828), (590, 850)]:
        ellipse(px, py, 22, 30, CREAM)
    rect(0, 692, SIZE, 736, CREAM)
    rect(0, 730, SIZE, 744, C("e8d5b0"))
    # uniform sleeves, paws resting on the counter
    curve([(300, 664), (258, 692)], 66, TEAL)
    ellipse(238, 700, 52, 34, ORANGE)
    for tx in (212, 238, 264):
        line(tx, 682, tx, 700, 6, ORANGE_DARK)
    curve([(556, 656), (646, 674)], 66, TEAL)
    # milk carton waiting to be scanned, barcode facing the scanner
    poly([(540, 692), (540, 606), (574, 574), (608, 606), (608, 692)], WHITE)
    poly([(540, 606), (574, 574), (608, 606)], BLUE)
    rect(540, 630, 608, 692, BLUE)
    text("MILK", 564, 648, 2, WHITE)
    for bx in (592, 598, 604):
        rect(bx, 636, bx + 3, 686, INK)
    # scanner under the right paw, red beam on the barcode
    rrect(634, 650, 736, 706, 14, DARK)
    rrect(650, 634, 720, 666, 10, RED)
    line(650, 650, 606, 652, 7, RED)
    line(650, 664, 606, 676, 7, C("ff8fa3"))
    ellipse(686, 678, 46, 32, ORANGE)
    for tx in (662, 686, 710):
        line(tx, 660, tx, 680, 6, ORANGE_DARK)
    # coffee cup, steam curling: fuel for the shift
    poly([(96, 692), (108, 606), (188, 606), (200, 692)], WHITE)
    rect(102, 636, 194, 664, PINK)
    rrect(100, 590, 196, 612, 8, RED)
    curve([(130, 574), (138, 556), (140, 538), (132, 520), (130, 502)], 8, GREY)
    curve([(166, 574), (174, 556), (176, 538), (168, 520), (166, 502)], 8, GREY)
    # till with its little screen: 3:00 a.m.
    rrect(756, 560, 968, 700, 16, DARK)
    rrect(776, 484, 948, 586, 14, DARK)
    rrect(792, 500, 932, 570, 8, C("b8f1cc"))
    text("3:00", 862, 520, 5, TEAL_DARK)
    for row in range(2):
        for col in range(5):
            rrect(778 + col * 38, 612 + row * 38, 808 + col * 38, 640 + row * 38,
                  6, [YELLOW, CREAM, PINK, BLUE, GREEN][(col + row) % 5])


def render():
    store_background()
    cat()
    counter_and_till()
    # average the 2x buffer down to 1024x1024
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        top = (2 * y) * W * 3
        bot = (2 * y + 1) * W * 3
        dst = y * SIZE * 3
        for x in range(SIZE):
            a = top + 6 * x
            b = bot + 6 * x
            o = dst + 3 * x
            out[o] = (buf[a] + buf[a + 3] + buf[b] + buf[b + 3] + 2) >> 2
            out[o + 1] = (buf[a + 1] + buf[a + 4] + buf[b + 1] + buf[b + 4] + 2) >> 2
            out[o + 2] = (buf[a + 2] + buf[a + 5] + buf[b + 2] + buf[b + 5] + 2) >> 2
    return bytes(out)


def png_bytes(pixels):
    raw = b"".join(b"\x00" + pixels[y * SIZE * 3:(y + 1) * SIZE * 3]
                   for y in range(SIZE))

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


EXPECTED_PIXEL_SHA256 = (
    "767d4d2975db4ed68ff9605983e2a19fdf7eec5afe5ac2312df797b6ef969b70"
)
EXPECTED_PIXEL_BYTES = 3145728
EXPECTED_PNG_BYTES = 30160


def main():
    pixels = render()
    data = png_bytes(pixels)
    # pinned output: the exact picture judged must be the one drawn here
    assert len(pixels) == EXPECTED_PIXEL_BYTES
    assert hashlib.sha256(pixels).hexdigest() == EXPECTED_PIXEL_SHA256
    # PNG size is pinned as a reference only; zlib output may vary by build,
    # so the gate that matters is the 1 MiB cap, checked exactly.
    assert abs(len(data) - EXPECTED_PNG_BYTES) < 4096, len(data)
    assert len(data) <= 1048576, len(data)
    print("pixels", len(pixels), "sha256", hashlib.sha256(pixels).hexdigest())
    print("png bytes", len(data))
    target = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    with open(target, "wb") as fh:
        fh.write(data)
    print("wrote", target)


if __name__ == "__main__":
    main()
