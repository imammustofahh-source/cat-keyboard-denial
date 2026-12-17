#!/usr/bin/env python3
"""Cat caught sitting on the keyboard, denying everything.

Stdlib only. Draws a 1024x1024 PNG to /output/entry.png.
Screen gibberish is abstract bars only -- no real words anywhere.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling for smooth edges


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


class Canvas:
    def __init__(self):
        self.w, self.h = W * SS, H * SS
        self.buf = bytearray(self.w * self.h * 3)

    def span(self, y, x1, x2, color):
        if y < 0 or y >= self.h:
            return
        x1 = max(0, int(x1)); x2 = min(self.w - 1, int(x2))
        if x2 < x1:
            return
        i = (y * self.w + x1) * 3
        n = x2 - x1 + 1
        self.buf[i:i + n * 3] = bytes(color) * n

    def rect(self, x, y, w, h, color):
        x1, x2 = int(x * SS), int((x + w) * SS)
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, x1, x2, color)

    def gradient(self, top, bottom, y0=0, y1=H):
        for y in range(int(y0 * SS), int(y1 * SS)):
            t = (y / SS - y0) / max(1, (y1 - y0))
            col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self.span(y, 0, self.w - 1, col)

    def ellipse(self, cx, cy, rx, ry, color):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(yy, cx - dx, cx + dx, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def rrect(self, x, y, w, h, r, color):
        for yy in range(int(y * SS), int((y + h) * SS)):
            ly = yy / SS - y
            if ly < r:
                inset = r - math.sqrt(max(0, r * r - (r - ly) ** 2))
            elif ly > h - r:
                d = ly - (h - r)
                inset = r - math.sqrt(max(0, r * r - d * d))
            else:
                inset = 0
            self.span(yy, (x + inset) * SS, (x + w - inset) * SS, color)

    def poly(self, pts, color):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, xs[i], xs[i + 1], color)

    def line(self, x1, y1, x2, y2, width, color):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist / max(1.5, width * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, color)

    def curve(self, p0, p1, p2, width, color):
        prev = p0
        for i in range(1, 41):
            t = i / 40
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
            self.line(prev[0], prev[1], x, y, width, color)
            prev = (x, y)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        steps = 48
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], p[0], p[1], width, color)
            prev = p

    def save(self, path):
        out = bytearray(W * H * 3)
        sw = self.w
        for y in range(H):
            for x in range(W):
                r = g = b = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * sw + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        r += self.buf[i]; g += self.buf[i + 1]; b += self.buf[i + 2]
                o = (y * W + x) * 3
                n = SS * SS
                out[o], out[o + 1], out[o + 2] = r // n, g // n, b // n
        raw = b"".join(b"\x00" + bytes(out[y * W * 3:(y + 1) * W * 3]) for y in range(H))

        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(raw, 9))
               + chunk(b"IEND", b""))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(png)


def draw():
    cv = Canvas()
    # ---- dark room, screen glow ----
    cv.gradient(C("#1b2440"), C("#2c3a63"), 0, 1024)
    for (x, y, r) in [(70, 80, 6), (950, 60, 7), (900, 150, 5), (120, 180, 5), (60, 330, 6)]:
        cv.circle(x, y, r, C("#8fb8ff"))
    cv.ellipse(512, 420, 470, 360, C("#33477d"))      # glow halo
    cv.ellipse(512, 420, 400, 300, C("#3d5494"))

    # ---- monitor with gibberish bars ----
    cv.rrect(112, 64, 800, 560, 34, C("#141a2e"))
    cv.rrect(140, 92, 744, 504, 22, C("#0f2e3d"))
    cv.rect(140, 92, 744, 58, C("#16405a"))           # title bar
    for i, col in enumerate(["#ef6f8f", "#ffc300", "#35d0a5"]):
        cv.circle(182 + i * 48, 121, 15, C(col))
    cv.rrect(560, 108, 290, 26, 13, C("#0f2e3d"))     # address pill (blank)
    # gibberish "code" rows: abstract bars, indents, a few alarming red ones
    palette = ["#4cc9f0", "#35d0a5", "#f1fa8c", "#c39bff", "#8fb8ff", "#ffb3c1"]
    rows = [
        (0, [150, 90, 210]), (1, [110, 260, 70]), (1, [190, 80, 150]),
        (2, [90, 300]), (2, [240, 110, 90]), (1, [130, 180]),
        (0, [200, 120, 160]), (1, [80, 90, 280]), (2, [310, 100]),
        (2, [120, 140, 200]), (1, [260, 90]), (0, [170, 230]),
    ]
    y = 186
    for ri, (indent, bars) in enumerate(rows):
        x = 186 + indent * 56
        for bi, bw in enumerate(bars):
            col = "#ff5964" if (ri in (4, 8) and bi == 0) else palette[(ri + bi) % len(palette)]
            cv.rrect(x, y, bw, 24, 12, C(col))
            x += bw + 26
        y += 34
    # warning triangle shape on screen (no letters)
    cv.poly([(792, 452), (856, 556), (728, 556)], C("#ffc300"))
    cv.poly([(792, 478), (836, 544), (748, 544)], C("#0f2e3d"))
    cv.circle(792, 528, 10, C("#ffc300"))
    cv.rrect(786, 492, 12, 26, 6, C("#ffc300"))
    # sticky notes on monitor edges (abstract lines only)
    for (x, y, col) in [(84, 150, "#f1fa8c"), (884, 210, "#ffb3c1"), (896, 420, "#a7f3d0")]:
        cv.rrect(x, y, 92, 92, 8, C(col))
        for i in range(3):
            cv.rrect(x + 14, y + 18 + i * 24, 64 - i * 14, 11, 5, C("#8a7a3a"))
    # monitor stand
    cv.poly([(462, 624), (562, 624), (592, 706), (432, 706)], C("#141a2e"))
    cv.ellipse(512, 712, 150, 26, C("#141a2e"))

    # ---- desk ----
    cv.rect(0, 706, 1024, 318, C("#8a5a3b"))
    cv.rect(0, 706, 1024, 26, C("#a06a45"))
    for i in range(3):
        cv.line(0, 800 + i * 78, 1024, 800 + i * 78, 5, C("#71482c"))
    # papers with abstract bars, pencil
    cv.poly([(36, 806), (226, 780), (252, 928), (58, 958)], C("#fdf6e3"))
    for i in range(4):
        cv.rrect(70, 822 + i * 30, 130 - i * 18, 13, 6, C("#b8c4d4"))
    cv.line(96, 972, 252, 930, 16, C("#ffc300"))
    cv.poly([(252, 930), (282, 922), (258, 946)], C("#f1fa8c"))
    cv.poly([(262, 928), (282, 922), (270, 938)], C("#333333"))
    # mug with steam
    cv.rrect(856, 736, 104, 118, 18, C("#e63946"))
    cv.arc(968, 795, 34, 40, -80, 80, 17, C("#e63946"))
    cv.ellipse(908, 742, 48, 15, C("#5b3a1e"))
    for sx in (884, 928):                             # S-curve steam wisps
        cv.curve((sx, 712), (sx + 18, 694), (sx, 676), 9, C("#cfe8ff"))
        cv.curve((sx, 676), (sx - 18, 658), (sx, 640), 9, C("#cfe8ff"))
    # desk lamp glow left
    cv.line(58, 706, 58, 470, 15, C("#141a2e"))
    cv.line(58, 470, 132, 410, 15, C("#141a2e"))
    cv.poly([(86, 452), (150, 382), (196, 420), (132, 492)], C("#ffc300"))
    cv.circle(164, 448, 19, C("#fff3b0"))

    # ---- keyboard (big, foreground) ----
    cv.poly([(150, 1006), (196, 796), (828, 796), (874, 1006)], C("#141a2e"))
    cv.poly([(172, 986), (212, 816), (812, 816), (852, 986)], C("#232c4a"))
    key_cols = ["#e8edf7", "#dbe4f5", "#e8edf7", "#cfe0ff"]
    for row in range(4):
        ky = 832 + row * 40
        inset = 232 - row * 8
        for k in range(11):
            kx = inset + k * 52
            col = "#ffb03a" if (row == 2 and k in (5, 6)) else key_cols[(row + k) % 4]
            cv.rrect(kx, ky, 42, 30, 8, C(col))
    cv.rrect(372, 952, 280, 32, 10, C("#e8edf7"))     # spacebar
    # mouse + cable
    cv.curve((852, 856), (930, 820), (918, 742), 8, C("#141a2e"))
    cv.ellipse(884, 916, 56, 76, C("#232c4a"))
    cv.ellipse(884, 906, 44, 62, C("#39466e"))
    cv.line(884, 852, 884, 896, 7, C("#141a2e"))
    cv.rrect(876, 872, 16, 30, 8, C("#ffc300"))

    # ---- THE CAT, sitting on the keyboard, denying everything ----
    fur, dark, cream = C("#8d99ae"), C("#5c677d"), C("#f4f6fb")
    cv.ellipse(512, 838, 250, 46, C("#71482c"))       # shadow on desk
    # tail curling around keyboard side, tip up innocently
    cv.curve((668, 800), (806, 820), (822, 700), 54, fur)
    cv.curve((822, 700), (830, 620), (786, 572), 50, fur)
    for (x, y) in [(760, 806), (820, 742), (828, 660)]:
        cv.line(x - 22, y, x + 22, y + 8, 15, dark)
    cv.circle(786, 568, 30, cream)
    # haunches + body
    cv.ellipse(368, 782, 104, 92, fur)
    cv.ellipse(656, 782, 104, 92, fur)
    cv.ellipse(512, 648, 196, 212, fur)
    cv.ellipse(512, 700, 118, 142, cream)             # chest/belly
    for (x, y) in [(372, 600), (652, 600), (360, 680), (664, 680)]:
        cv.arc(x, y, 52, 34, 200, 340, 15, dark)       # side stripes
    # raised paw: "wasn't me" palm-out gesture (left)
    cv.curve((392, 640), (300, 600), (272, 500), 62, fur)
    cv.circle(268, 478, 58, fur)
    cv.ellipse(268, 492, 34, 28, C("#ffb3c1"))        # paw pad
    for dx in (-38, -13, 13, 38):
        cv.circle(268 + dx, 442 - abs(dx) // 3, 15, C("#ffb3c1"))  # toe beans
    # guilty paw planted firmly on the keys (right, foreground)
    cv.curve((624, 680), (664, 782), (640, 884), 66, fur)
    cv.ellipse(638, 912, 74, 52, fur)
    for dx in (-44, -15, 15, 44):
        cv.circle(638 + dx, 892, 21, fur)
        cv.line(638 + dx, 878, 638 + dx, 902, 7, dark)
    cv.ellipse(638, 930, 36, 20, C("#ffb3c1"))
    # head
    cv.poly([(392, 356), (404, 228), (486, 316)], fur)    # ears
    cv.poly([(632, 356), (620, 228), (538, 316)], fur)
    cv.poly([(412, 338), (420, 268), (464, 320)], C("#ffb3c1"))
    cv.poly([(612, 338), (604, 268), (560, 320)], C("#ffb3c1"))
    cv.circle(512, 430, 158, fur)
    cv.ellipse(512, 500, 100, 70, cream)              # muzzle
    for (x, y) in [(458, 292), (512, 282), (566, 292)]:
        cv.line(x, y, x, y + 42, 15, dark)            # forehead stripes
    # huge innocent eyes, glancing sideways away from the evidence
    cv.ellipse(450, 424, 44, 52, C("#ffffff"))
    cv.ellipse(574, 424, 44, 52, C("#ffffff"))
    cv.circle(432, 430, 21, C("#222222"))
    cv.circle(556, 430, 21, C("#222222"))
    cv.circle(440, 420, 8, C("#ffffff"))
    cv.circle(564, 420, 8, C("#ffffff"))
    cv.arc(450, 366, 42, 26, 195, 345, 11, dark)      # raised brows
    cv.arc(574, 366, 42, 26, 195, 345, 11, dark)
    cv.poly([(496, 488), (528, 488), (512, 508)], C("#ef6f8f"))  # nose
    cv.circle(512, 536, 17, C("#7f1d2d"))             # tiny "o" mouth of denial
    cv.circle(512, 542, 9, C("#ef6f8f"))
    for dy in (-18, 0, 18):                           # whiskers
        cv.line(424, 496 + dy, 322, 480 + dy * 2, 7, C("#ffffff"))
        cv.line(600, 496 + dy, 702, 480 + dy * 2, 7, C("#ffffff"))
    cv.circle(408, 496, 28, C("#ffb3c1"))             # blush
    cv.circle(616, 496, 28, C("#ffb3c1"))
    # sweat drop of guilt
    cv.poly([(688, 330), (664, 378), (712, 378)], C("#4cc9f0"))
    cv.circle(688, 380, 24, C("#4cc9f0"))
    cv.circle(680, 372, 7, C("#ffffff"))
    # flying keycaps: evidence mid-air, clear of the cat's body
    for (x, y, col) in [(196, 716, "#e8edf7"), (752, 640, "#ffc300"), (150, 640, "#ffc300")]:
        cv.rrect(x, y, 46, 36, 9, C("#141a2e"))
        cv.rrect(x + 5, y + 5, 36, 26, 7, C(col))
    for (x, y) in [(176, 688), (806, 612), (118, 612)]:
        cv.line(x, y, x + 34, y - 22, 8, C("#8fb8ff"))  # motion ticks

    return cv


if __name__ == "__main__":
    draw().save("/output/entry.png")
    print("wrote /output/entry.png")
