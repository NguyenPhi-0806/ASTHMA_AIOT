#!/usr/bin/env python3
"""Sinh so do dau noi kieu breadboard (thuc te) cho Patient Node - theo firmware hien tai."""
import math
import os
import sys

OUT = sys.argv[1]
W, H = 2280, 1270
o = []


def add(*s):
    o.extend(s)


FONT = "'Noto Sans','DejaVu Sans',sans-serif"
MONO = "'DejaVu Sans Mono','Noto Mono',monospace"


def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def T(x, y, t, size=12, fill="#222", weight=400, anchor="start", family=FONT, extra=""):
    add(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" {extra}>{esc(t)}</text>')


def mix(c, k, other=(0, 0, 0)):
    c = c.lstrip("#")
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    r = round(r * (1 - k) + other[0] * k)
    g = round(g * (1 - k) + other[1] * k)
    b = round(b * (1 - k) + other[2] * k)
    return f"#{r:02x}{g:02x}{b:02x}"


# ---------------------------------------------------------------- mau day
C = dict(
    v33="#e12d2d", gnd="#262626", sda="#1f6fe0", scl="#f2b705",
    sck="#8e44d6", ws="#f07a12", sd="#16a352",
    b1="#13b3c6", b2="#e2539c", b3="#93602f",
)

# ---------------------------------------------------------------- hinh hoc
P = 22
# Breadboard (dung doc)
BBX0, BBX1, BBY0, BBY1 = 600, 1064, 172, 890
COL = {"L-": 630, "L+": 652, "a": 700, "b": 722, "c": 744, "d": 766, "e": 788,
       "f": 854, "g": 876, "h": 898, "i": 920, "j": 942, "R+": 1012, "R-": 1034}


def ry(r):
    return 212 + (r - 1) * P


def rail_y(i):
    return 212 + i * P


# ESP32-S3-DevKitC-1
EX, EY, EW, EH = 1230, 250, 240, 600
J1X, J3X = 1244, 1456


def py(k):
    return 300 + (k - 1) * P


J1 = ["3V3", "3V3", "RST", "4", "5", "6", "7", "15", "16", "17", "18", "8", "3", "46", "9",
      "10", "11", "12", "13", "14", "5V", "G"]
J3 = ["G", "TX", "RX", "1", "2", "42", "41", "40", "39", "38", "37", "36", "35", "0", "45",
      "48", "47", "21", "20", "19", "G", "G"]
USED_J1 = {1: C["v33"], 4: C["b1"], 5: C["b2"], 6: C["b3"], 8: C["ws"], 9: C["sd"],
           12: C["sda"], 15: C["scl"], 20: C["sck"], 22: C["gnd"]}

# OLED
OX, OY, OW, OH = 100, 175, 236, 241
OPIN_Y = 190
OPIN = {"GND": 185, "VCC": 207, "SCL": 229, "SDA": 251}
# MAX30102 (xoay, hang chan ben phai)
MX0, MY0, MX1, MY1 = 348, 498, 482, 676
MPIN_X = 470
MPINS = ["VIN", "SDA", "SCL", "INT", "IRD", "RD", "GND"]
# BME280
BX0, BY0, BX1, BY1 = 372, 718, 482, 828
BPIN_X = 470
BPINS = ["SDA", "SCL", "GND", "VIN"]
# INMP441
MCX, MCY, MR = 1230, 1030, 58
MIC = {"L/R": (1208, 987), "WS": (1230, 987), "SCK": (1252, 987),
       "GND": (1208, 1073), "VDD": (1230, 1073), "SD": (1252, 1073)}


# ---------------------------------------------------------------- helpers
def rpath(pts, r=16):
    if len(pts) == 2:
        return f"M{pts[0][0]:.1f},{pts[0][1]:.1f} L{pts[1][0]:.1f},{pts[1][1]:.1f}"
    d = [f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"]
    for i in range(1, len(pts) - 1):
        p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
        v1 = (p0[0] - p1[0], p0[1] - p1[1])
        l1 = math.hypot(*v1)
        v2 = (p2[0] - p1[0], p2[1] - p1[1])
        l2 = math.hypot(*v2)
        rr = min(r, l1 / 2, l2 / 2)
        a = (p1[0] + v1[0] / l1 * rr, p1[1] + v1[1] / l1 * rr)
        b = (p1[0] + v2[0] / l2 * rr, p1[1] + v2[1] / l2 * rr)
        d.append(f"L{a[0]:.1f},{a[1]:.1f} Q{p1[0]:.1f},{p1[1]:.1f} {b[0]:.1f},{b[1]:.1f}")
    d.append(f"L{pts[-1][0]:.1f},{pts[-1][1]:.1f}")
    return " ".join(d)


def unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l = math.hypot(dx, dy)
    return (dx / l, dy / l)


WIRES, ENDS = [], []


def dupont(pts, color, w=6.5, r=18):
    pts = [(float(x), float(y)) for x, y in pts]
    ua, ub = unit(pts[0], pts[1]), unit(pts[-1], pts[-2])
    p = list(pts)
    p[0] = (pts[0][0] + ua[0] * 12, pts[0][1] + ua[1] * 12)
    p[-1] = (pts[-1][0] + ub[0] * 12, pts[-1][1] + ub[1] * 12)
    WIRES.append((rpath(p, r), color, w))
    ENDS.append((pts[0], ua))
    ENDS.append((pts[-1], ub))


def housing(pt, u):
    ang = math.degrees(math.atan2(u[1], u[0]))
    cx, cy = pt[0] + u[0] * 15.5, pt[1] + u[1] * 15.5
    add(f'<g transform="translate({cx:.1f},{cy:.1f}) rotate({ang:.1f})">'
        '<rect x="-10.5" y="-6" width="21" height="12" rx="1.6" fill="url(#housing)" '
        'stroke="#000" stroke-width="0.6"/>'
        '<rect x="-8.5" y="-4" width="17" height="1.6" rx="0.8" fill="#fff" opacity="0.2"/>'
        '</g>')
    add(f'<line x1="{pt[0]:.1f}" y1="{pt[1]:.1f}" x2="{pt[0] + u[0] * 5.5:.1f}" '
        f'y2="{pt[1] + u[1] * 5.5:.1f}" stroke="#dcdcdc" stroke-width="3.2"/>')


def draw_wires():
    add('<g filter="url(#wshadow)" opacity="0.32">')
    for d, c, w in WIRES:
        add(f'<path d="{d}" fill="none" stroke="#000" stroke-width="{w + 1}" '
            'stroke-linecap="round" stroke-linejoin="round" transform="translate(3,5)"/>')
    add("</g>")
    for d, c, w in WIRES:
        add(f'<path d="{d}" fill="none" stroke="{mix(c, .45)}" stroke-width="{w + 2.2}" '
            'stroke-linecap="round" stroke-linejoin="round"/>')
        add(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}" '
            'stroke-linecap="round" stroke-linejoin="round"/>')
        add(f'<path d="{d}" fill="none" stroke="#fff" stroke-opacity="0.4" '
            f'stroke-width="{w * 0.28:.1f}" stroke-linecap="round" stroke-linejoin="round" '
            'transform="translate(-0.8,-1.3)"/>')
    for pt, u in ENDS:
        housing(pt, u)


def jumper(p1, p2, color, w=4.6):
    """Day cung (solid-core) cam tren breadboard."""
    u = unit(p1, p2)
    a = (p1[0] + u[0] * 5, p1[1] + u[1] * 5)
    b = (p2[0] - u[0] * 5, p2[1] - u[1] * 5)
    add(f'<line x1="{a[0]+2:.1f}" y1="{a[1]+3:.1f}" x2="{b[0]+2:.1f}" y2="{b[1]+3:.1f}" '
        f'stroke="#000" stroke-opacity=".22" stroke-width="{w+1}" stroke-linecap="round"/>')
    for pt, q in ((p1, a), (p2, b)):
        add(f'<line x1="{pt[0]:.1f}" y1="{pt[1]:.1f}" x2="{q[0]:.1f}" y2="{q[1]:.1f}" '
            'stroke="#cfd2d5" stroke-width="2.4"/>')
    add(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" '
        f'stroke="{mix(color, .45)}" stroke-width="{w+1.6}" stroke-linecap="round"/>')
    add(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" '
        f'stroke="{color}" stroke-width="{w}" stroke-linecap="round"/>')
    add(f'<line x1="{a[0]-.6:.1f}" y1="{a[1]-1:.1f}" x2="{b[0]-.6:.1f}" y2="{b[1]-1:.1f}" '
        'stroke="#fff" stroke-opacity=".35" stroke-width="1.2" stroke-linecap="round"/>')


def tag(x, y, text, color, rot=0, size=10.5):
    w = len(text) * size * 0.6 + 14
    h = size + 6
    add(f'<g transform="translate({x:.1f},{y:.1f}) rotate({rot})">'
        f'<rect x="{-w/2:.1f}" y="{-h/2:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{h/2:.1f}" '
        f'fill="#ffffff" stroke="{mix(color, .15)}" stroke-width="1.8"/>'
        f'<text x="0" y="{size*0.36:.1f}" font-family="{FONT}" font-size="{size}" '
        f'font-weight="700" fill="#1d2230" text-anchor="middle">{esc(text)}</text></g>')


def card(x, y, w, h, title, lines, accent, tsize=14.5):
    add(f'<g filter="url(#shs)"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" '
        'fill="#ffffff" stroke="#d6dae1" stroke-width="1"/></g>')
    add(f'<rect x="{x}" y="{y+8}" width="4" height="{h-16}" rx="2" fill="{accent}"/>')
    T(x + 15, y + 22, title, tsize, "#151a24", 700)
    for i, ln in enumerate(lines):
        T(x + 15, y + 41 + i * 17, ln, 12, "#4c5566")


# ---------------------------------------------------------------- pixel font 5x7
G = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "10001", "11001", "10101", "10011", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "10001", "01010", "00100", "00100", "00100"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11111", "00010", "00100", "00010", "00001", "10001", "01110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "k": ["10000", "10000", "10010", "10100", "11000", "10100", "10010"],
    "z": ["00000", "00000", "11111", "00010", "00100", "01000", "11111"],
    ":": ["00000", "01100", "01100", "00000", "01100", "01100", "00000"],
    " ": ["00000"] * 7,
}


def oled_pixels(lines, ax, ay, s):
    """lines: (x, y, text, size) theo toa do pixel OLED (Adafruit GFX 6x8 cell)."""
    lit = set()
    for x0, y0, txt, sz in lines:
        for ci, ch in enumerate(txt):
            g = G[ch]
            for gy in range(7):
                for gx in range(5):
                    if g[gy][gx] == "1":
                        for dy in range(sz):
                            for dx in range(sz):
                                lit.add((x0 + ci * 6 * sz + gx * sz + dx, y0 + gy * sz + dy))
    rects = [f'<rect x="{ax + px * s:.2f}" y="{ay + py_ * s:.2f}" width="{s * .86:.2f}" '
             f'height="{s * .86:.2f}"/>' for px, py_ in sorted(lit)]
    add(f'<g fill="#d6eeff" filter="url(#glow)">' + "".join(rects) + "</g>")


# ================================================================== SVG
add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
add("""<defs>
<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f5f6f8"/><stop offset="1" stop-color="#e4e7ec"/></linearGradient>
<pattern id="grid" width="22" height="22" patternUnits="userSpaceOnUse"><path d="M22 0H0V22" fill="none" stroke="#d9dde4" stroke-width="0.6"/></pattern>
<linearGradient id="bbBody" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fdfcf8"/><stop offset="1" stop-color="#ece7dc"/></linearGradient>
<linearGradient id="pcbBlack" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2a2e32"/><stop offset="1" stop-color="#121416"/></linearGradient>
<linearGradient id="pcbBlue" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2367c9"/><stop offset="1" stop-color="#10428e"/></linearGradient>
<linearGradient id="pcbPurple" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7140aa"/><stop offset="1" stop-color="#43206a"/></linearGradient>
<radialGradient id="pcbMic" cx=".4" cy=".35" r=".75"><stop offset="0" stop-color="#2f5fc4"/><stop offset="1" stop-color="#173478"/></radialGradient>
<linearGradient id="shield" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f1f3f5"/><stop offset=".55" stop-color="#bfc5cb"/><stop offset="1" stop-color="#dde1e5"/></linearGradient>
<radialGradient id="solder" cx=".35" cy=".35" r=".8"><stop offset="0" stop-color="#f7f8f9"/><stop offset="1" stop-color="#9da3a9"/></radialGradient>
<radialGradient id="gold" cx=".35" cy=".35" r=".8"><stop offset="0" stop-color="#f6db8c"/><stop offset="1" stop-color="#b3842a"/></radialGradient>
<linearGradient id="metal" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#eef0f2"/><stop offset="1" stop-color="#a5abb1"/></linearGradient>
<linearGradient id="glass" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#1b1f25"/><stop offset="1" stop-color="#050608"/></linearGradient>
<linearGradient id="housing" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3f3f3f"/><stop offset=".5" stop-color="#151515"/><stop offset="1" stop-color="#2a2a2a"/></linearGradient>
<linearGradient id="plug" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#2b2b2b"/><stop offset=".45" stop-color="#565656"/><stop offset="1" stop-color="#232323"/></linearGradient>
<radialGradient id="capG" cx=".38" cy=".32" r=".75"><stop offset="0" stop-color="#7fe8a6"/><stop offset=".45" stop-color="#26b35f"/><stop offset="1" stop-color="#16733b"/></radialGradient>
<radialGradient id="capB" cx=".38" cy=".32" r=".75"><stop offset="0" stop-color="#9cc0ff"/><stop offset=".45" stop-color="#2f6fe0"/><stop offset="1" stop-color="#173f8f"/></radialGradient>
<radialGradient id="capR" cx=".38" cy=".32" r=".75"><stop offset="0" stop-color="#ffaaaa"/><stop offset=".45" stop-color="#e03636"/><stop offset="1" stop-color="#8f1b1b"/></radialGradient>
<radialGradient id="ledW" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#e6dcc2"/></radialGradient>
<filter id="sh" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="3" dy="6" stdDeviation="6" flood-color="#1b2230" flood-opacity=".28"/></filter>
<filter id="shs" x="-20%" y="-20%" width="140%" height="160%"><feDropShadow dx="1.5" dy="2.5" stdDeviation="2.2" flood-color="#1b2230" flood-opacity=".18"/></filter>
<filter id="wshadow" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="2.4"/></filter>
<filter id="glow" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation=".7" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<g id="hole"><rect x="-4.2" y="-4.2" width="8.4" height="8.4" rx="1.4" fill="#d8d1c1"/><rect x="-3.2" y="-3.2" width="6.4" height="6.4" rx="0.9" fill="#2c2a27"/></g>
</defs>""")

# ---- nen + tieu de
add(f'<rect width="{W}" height="{H}" fill="url(#bg)"/>')
add(f'<rect width="{W}" height="{H}" fill="url(#grid)" opacity=".55"/>')
T(40, 56, "SƠ ĐỒ ĐẤU NỐI PHẦN CỨNG — PATIENT NODE", 30, "#141922", 800)
T(40, 86, "ASTHMA AIoT · ESP32-S3-DevKitC-1 (N8R8) · firmware v3.3, env:esp32dev · vẽ đúng chân theo code hiện tại",
  15, "#566073")

# ================================================================== BREADBOARD
add(f'<g filter="url(#sh)"><rect x="{BBX0}" y="{BBY0}" width="{BBX1-BBX0}" height="{BBY1-BBY0}" '
    'rx="10" fill="url(#bbBody)" stroke="#cdc6b6" stroke-width="1.2"/></g>')
add(f'<rect x="809" y="{BBY0+10}" width="22" height="{BBY1-BBY0-20}" rx="3" fill="#e2ddd0" '
    'stroke="#d0c9b9" stroke-width="0.8"/>')
add(f'<rect x="812" y="{BBY0+12}" width="16" height="{BBY1-BBY0-24}" rx="2" fill="#d9d3c4" opacity=".6"/>')
for x, col in ((617, "#2f6fd6"), (665, "#e03a3a"), (999, "#e03a3a"), (1047, "#2f6fd6")):
    add(f'<line x1="{x}" y1="{BBY0+22}" x2="{x}" y2="{BBY1-22}" stroke="{col}" stroke-width="2" opacity=".85"/>')
for x, s, col in ((617, "−", "#2f6fd6"), (665, "+", "#e03a3a"), (999, "+", "#e03a3a"), (1047, "−", "#2f6fd6")):
    T(x, BBY0 + 16, s, 13, col, 800, "middle")
    T(x, BBY1 - 6, s, 13, col, 800, "middle")
holes = []
for r in range(1, 31):
    for k in "abcdefghij":
        holes.append((COL[k], ry(r)))
for k in ("L-", "L+", "R+", "R-"):
    for i in range(30):
        if i % 6 != 5:
            holes.append((COL[k], rail_y(i)))
add("".join(f'<use href="#hole" x="{x}" y="{y}"/>' for x, y in holes))
for k in "abcdefghij":
    T(COL[k], BBY0 + 26, k, 9.5, "#9a9384", 600, "middle")
    T(COL[k], BBY1 - 12, k, 9.5, "#9a9384", 600, "middle")
for r in (1, 5, 10, 15, 20, 25, 30):
    T(680, ry(r) + 3.5, str(r), 8.5, "#9a9384", 600, "middle")
    T(965, ry(r) + 3.5, str(r), 8.5, "#9a9384", 600, "middle")

# ---- nut bam (vat qua ranh e-f)
BTNS = [  # (ten, gpio, hang tren, hang duoi, cap, mau day, hang GPIO, hang GND)
    ("CHECK", "GPIO4", 6, 8, "capG", C["b1"], 8, 6),
    ("MONITOR", "GPIO5", 9, 11, "capB", C["b2"], 9, 11),
    ("SLEEP", "GPIO6", 12, 14, "capR", C["b3"], 12, 14),
]
for name, gp, r0, r1, cap, wc, rg, rgnd in BTNS:
    cy = (ry(r0) + ry(r1)) / 2
    cx = 821
    for lx, ly in ((COL["e"], ry(r0)), (COL["f"], ry(r0)), (COL["e"], ry(r1)), (COL["f"], ry(r1))):
        add(f'<line x1="{cx + (26 if lx > cx else -26)}" y1="{ly}" x2="{lx}" y2="{ly}" '
            'stroke="#c9cdd1" stroke-width="3.4"/>')
    add(f'<g filter="url(#shs)"><rect x="{cx-26}" y="{cy-26}" width="52" height="52" rx="3.5" fill="#1c1c1c"/></g>')
    add(f'<rect x="{cx-22}" y="{cy-22}" width="44" height="44" rx="2.5" fill="url(#metal)" stroke="#7d8389" stroke-width=".8"/>')
    for dx, dy in ((-17, -17), (17, -17), (-17, 17), (17, 17)):
        add(f'<circle cx="{cx+dx}" cy="{cy+dy}" r="2.3" fill="#8b9096"/>')
    add(f'<circle cx="{cx}" cy="{cy+1.5}" r="16.5" fill="#000" opacity=".25"/>')
    add(f'<circle cx="{cx}" cy="{cy}" r="16" fill="url(#{cap})" stroke="rgba(0,0,0,.35)" stroke-width="1"/>')
    add(f'<ellipse cx="{cx-5}" cy="{cy-6}" rx="6" ry="3.5" fill="#fff" opacity=".35"/>')
    # nhan dan tren breadboard
    add(f'<g transform="rotate(-1.5 {COL["h"]} {cy})"><rect x="{COL["g"]-11}" y="{cy-19}" width="66" height="38" rx="2" '
        'fill="#fff8dc" stroke="#e1d6a8" stroke-width=".8" filter="url(#shs)"/>'
        f'<text x="{COL["h"]}" y="{cy-3}" font-family="{FONT}" font-size="{10.5 if len(name) < 6 else 9.6}" '
        f'font-weight="800" fill="#2a2a2a" text-anchor="middle">{name}</text>'
        f'<text x="{COL["h"]}" y="{cy+11}" font-family="{FONT}" font-size="9.5" font-weight="600" '
        f'fill="#6b5f3a" text-anchor="middle">{gp}</text></g>')

# ---- day cung tren breadboard
jumper((COL["a"], ry(6)), (COL["L-"], rail_y(4)), C["gnd"])       # CHECK -> GND
jumper((COL["a"], ry(11)), (COL["L-"], rail_y(10)), C["gnd"])     # MONITOR -> GND
jumper((COL["a"], ry(14)), (COL["L-"], rail_y(13)), C["gnd"])     # SLEEP -> GND
jumper((COL["f"], ry(16)), (COL["e"], ry(16)), C["sda"])          # cau SDA qua ranh
jumper((COL["f"], ry(17)), (COL["e"], ry(17)), C["scl"])          # cau SCL qua ranh

# ================================================================== OLED
add(f'<g filter="url(#sh)"><rect x="{OX}" y="{OY}" width="{OW}" height="{OH}" rx="7" fill="url(#pcbBlue)" '
    'stroke="#0d3878" stroke-width="1"/></g>')
for hx, hy in ((OX + 13, OY + 13), (OX + OW - 13, OY + 13), (OX + 13, OY + OH - 13), (OX + OW - 13, OY + OH - 13)):
    add(f'<circle cx="{hx}" cy="{hy}" r="8" fill="url(#solder)"/><circle cx="{hx}" cy="{hy}" r="4.6" fill="#e9ebef"/>')
add(f'<rect x="{min(OPIN.values())-13}" y="{OPIN_Y-9}" width="{max(OPIN.values())-min(OPIN.values())+26}" '
    'height="18" rx="2" fill="#141414"/>')
for nm, x in OPIN.items():
    add(f'<rect x="{x-3.2}" y="{OPIN_Y-3.2}" width="6.4" height="6.4" fill="url(#gold)"/>')
    T(x, OPIN_Y + 20, nm, 8.5, "#ffffff", 700, "middle")
add(f'<rect x="{OX+7}" y="{OY+39}" width="{OW-14}" height="160" rx="2.5" fill="url(#glass)" stroke="#000" stroke-width="1"/>')
add(f'<rect x="{OX+14}" y="{OY+46}" width="{OW-28}" height="114" rx="1" fill="#06080b"/>')
S = 1.47
AX, AY = OX + OW / 2 - 64 * S, OY + 55
oled_pixels([(0, 0, "READY", 2), (0, 28, "MAX30102: OK", 1), (0, 40, "INMP441 : 16kHz OK", 1),
             (0, 52, "BME280  : OK", 1)], AX, AY, S)
add(f'<polygon points="{OX+7},{OY+39} {OX+120},{OY+39} {OX+40},{OY+199} {OX+7},{OY+199}" fill="#fff" opacity=".045"/>')
add(f'<rect x="{OX+OW/2-30}" y="{OY+199}" width="60" height="16" rx="1.5" fill="#c58a2e" opacity=".92"/>')
add(f'<rect x="{OX+OW/2-26}" y="{OY+201}" width="52" height="3" fill="#e2b25e" opacity=".8"/>')
T(OX + OW / 2, OY + OH - 9, "0.96\" OLED 128×64 I2C", 8.5, "#d7e6ff", 600, "middle")

# ================================================================== MAX30102
add(f'<g filter="url(#sh)"><rect x="{MX0}" y="{MY0}" width="{MX1-MX0}" height="{MY1-MY0}" rx="5" fill="url(#pcbPurple)" '
    'stroke="#2e1550" stroke-width="1"/></g>')
for i, nm in enumerate(MPINS):
    y = 520 + i * P
    add(f'<circle cx="{MPIN_X}" cy="{y}" r="6.6" fill="url(#gold)" stroke="#7a5716" stroke-width=".6"/>'
        f'<rect x="{MPIN_X-2.2}" y="{y-2.2}" width="4.4" height="4.4" fill="#8a8f95"/>')
    T(MPIN_X - 11, y + 3.2, nm, 8.5, "#ffffff", 700, "end")
    if nm in ("INT", "IRD", "RD"):
        T(MPIN_X + 14, y + 3.5, "NC", 8.5, "#8a93a3", 700)
cx_, cy_ = 400, 587
add(f'<rect x="{cx_-17}" y="{cy_-29}" width="34" height="58" rx="3" fill="#2a2a2e" stroke="#111" stroke-width=".8"/>')
add(f'<rect x="{cx_-13}" y="{cy_-25}" width="26" height="22" rx="2" fill="#3b2c22" stroke="#6e5a48" stroke-width=".6"/>')
add(f'<rect x="{cx_-8}" y="{cy_-20}" width="6" height="5" fill="#e03b3b"/><rect x="{cx_+2}" y="{cy_-20}" width="6" height="5" fill="#4a3b52"/>')
add(f'<rect x="{cx_-13}" y="{cy_+3}" width="26" height="22" rx="2" fill="#15161a" stroke="#4d4f57" stroke-width=".6"/>')
add(f'<rect x="{cx_-6}" y="{cy_+8}" width="12" height="12" fill="#3c3f48"/>')
add(f'<rect x="{cx_-17}" y="{cy_-29}" width="34" height="58" rx="3" fill="#fff" opacity=".06"/>')
for yy in (526, 640):
    add(f'<rect x="{426}" y="{yy}" width="11" height="15" rx="1" fill="#1a1a1a"/>')
for yy in (560, 600):
    add(f'<rect x="{430}" y="{yy}" width="6" height="11" fill="#c9b07a"/><rect x="430" y="{yy+3}" width="6" height="5" fill="#2b2b2b"/>')
T(364, 587, "MAX30102", 10.5, "#efe6ff", 800, "middle", extra='transform="rotate(-90 364 587)"')

# ================================================================== BME280
add(f'<g filter="url(#sh)"><rect x="{BX0}" y="{BY0}" width="{BX1-BX0}" height="{BY1-BY0}" rx="5" fill="url(#pcbPurple)" '
    'stroke="#2e1550" stroke-width="1"/></g>')
for i, nm in enumerate(BPINS):
    y = 740 + i * P
    add(f'<circle cx="{BPIN_X}" cy="{y}" r="6.6" fill="url(#gold)" stroke="#7a5716" stroke-width=".6"/>'
        f'<rect x="{BPIN_X-2.2}" y="{y-2.2}" width="4.4" height="4.4" fill="#8a8f95"/>')
    T(BPIN_X - 11, y + 3.2, nm, 8.5, "#ffffff", 700, "end")
add(f'<rect x="{410}" y="{762}" width="22" height="22" rx="2" fill="url(#shield)" stroke="#7d848b" stroke-width=".7"/>')
add('<circle cx="415.5" cy="767.5" r="2" fill="#3a3d42"/>')
add('<rect x="412" y="738" width="10" height="13" rx="1" fill="#1a1a1a"/>')
add('<rect x="412" y="796" width="6" height="11" fill="#c9b07a"/><rect x="412" y="799" width="6" height="5" fill="#2b2b2b"/>')
add('<rect x="424" y="796" width="6" height="11" fill="#c9b07a"/><rect x="424" y="799" width="6" height="5" fill="#2b2b2b"/>')
T(388, 773, "GY-BME280", 9.5, "#efe6ff", 800, "middle", extra='transform="rotate(-90 388 773)"')

# ================================================================== INMP441
add(f'<g filter="url(#sh)"><circle cx="{MCX}" cy="{MCY}" r="{MR}" fill="url(#pcbMic)" stroke="#0f2457" stroke-width="1.2"/></g>')
for nm, (x, y) in MIC.items():
    add(f'<circle cx="{x}" cy="{y}" r="6.4" fill="url(#gold)" stroke="#7a5716" stroke-width=".6"/>'
        f'<rect x="{x-2.1}" y="{y-2.1}" width="4.2" height="4.2" fill="#8a8f95"/>')
    T(x, y + (17 if y < MCY else -11), nm, 7.8, "#ffffff", 700, "middle")
add(f'<circle cx="{MCX+8}" cy="{MCY}" r="10" fill="url(#solder)" stroke="#6f767d" stroke-width=".6"/>')
add(f'<circle cx="{MCX+8}" cy="{MCY}" r="3.8" fill="#15171a"/>')
T(MCX - 22, MCY + 3, "INMP441", 7.6, "#dfe8ff", 800, "middle")
add(f'<rect x="{MCX+24}" y="{MCY-4}" width="9" height="5" fill="#c9b07a"/>')

# ================================================================== ESP32-S3-DevKitC-1
add(f'<g filter="url(#sh)"><rect x="{EX}" y="{EY}" width="{EW}" height="{EH}" rx="9" fill="url(#pcbBlack)" '
    'stroke="#050505" stroke-width="1"/></g>')
add(f'<rect x="{EX+1.5}" y="{EY+1.5}" width="{EW-3}" height="{EH-3}" rx="8" fill="none" stroke="#3a3f44" stroke-width="1"/>')
# module WROOM-1
add('<rect x="1275" y="238" width="150" height="220" rx="3" fill="#1b1f22" stroke="#090a0b" stroke-width="1"/>')
ant = "M1290,284 " + " ".join(f"L{1290+i*12},{248 if i % 2 else 284}" for i in range(1, 11))
add(f'<path d="{ant}" fill="none" stroke="#c89b3c" stroke-width="2.4" stroke-linejoin="miter" opacity=".9"/>')
for yy in range(304, 452, 11):
    add(f'<rect x="1275" y="{yy}" width="4" height="6" fill="#c9a24a"/><rect x="1421" y="{yy}" width="4" height="6" fill="#c9a24a"/>')
add('<rect x="1283" y="296" width="134" height="154" rx="3" fill="url(#shield)" stroke="#8f969d" stroke-width="1"/>')
T(1350, 330, "ESP32-S3-WROOM-1", 10, "#5d656d", 800, "middle")
T(1350, 346, "N8R8 · 2.4 GHz", 9, "#6c747c", 600, "middle")
dm = 0x9E3779B1
for gy in range(12):
    for gx in range(12):
        dm = (dm * 1103515245 + 12345) & 0x7FFFFFFF
        if gx == 0 or gy == 11 or (dm >> 16) & 1:
            add(f'<rect x="{1329+gx*3.5:.1f}" y="{366+gy*3.5:.1f}" width="3.5" height="3.5" fill="#5e666e"/>')
T(1350, 425, "FCC · CE · IC", 8, "#7b838b", 600, "middle")
# radio
for rr in (10, 18, 26):
    add(f'<path d="M{1350-rr},{232} A{rr},{rr} 0 0 1 {1350+rr},{232}" fill="none" stroke="#7d8898" stroke-width="2" opacity=".7"/>')
# silkscreen khung header
for x in (J1X, J3X):
    add(f'<rect x="{x-9}" y="{py(1)-11}" width="18" height="{21*P+22}" rx="2" fill="none" stroke="#d9d9d9" stroke-width=".7" opacity=".55"/>')
T(J1X, py(1) - 16, "J1", 8.5, "#e5e5e5", 700, "middle")
T(J3X, py(1) - 16, "J3", 8.5, "#e5e5e5", 700, "middle")
for k in range(1, 23):
    y = py(k)
    for x, lab, side in ((J1X, J1[k - 1], 1), (J3X, J3[k - 1], -1)):
        if k == 1:
            add(f'<rect x="{x-7}" y="{y-7}" width="14" height="14" rx="1.5" fill="url(#solder)" stroke="#5f656b" stroke-width=".7"/>')
        else:
            add(f'<circle cx="{x}" cy="{y}" r="7.2" fill="url(#solder)" stroke="#5f656b" stroke-width=".7"/>')
        add(f'<rect x="{x-2.2}" y="{y-2.2}" width="4.4" height="4.4" fill="#8d9399"/>')
        lx = x + 12 * side
        anc = "start" if side == 1 else "end"
        if side == 1 and k in USED_J1:
            c = USED_J1[k]
            wlab = len(lab) * 5.6 + 6
            add(f'<rect x="{lx-2}" y="{y-6.5}" width="{wlab:.1f}" height="13" rx="3" fill="{c}"/>')
            T(lx + 1, y + 3.3, lab, 8.6, "#111" if c == C["scl"] else "#fff", 800, anc)
        else:
            T(lx, y + 3.2, lab, 8.4, "#e6e6e6", 600, anc)
# linh kien tren board
T(1350, 484, "ESP32-S3-DevKitC-1", 10.5, "#f3f3f3", 800, "middle")
add('<rect x="1337" y="505" width="26" height="26" rx="2.5" fill="#f2f1ec" stroke="#bdbab0" stroke-width=".8"/>')
add('<circle cx="1350" cy="518" r="8.5" fill="url(#ledW)"/>')
T(1350, 545, "RGB", 7.5, "#cfcfcf", 600, "middle")
add('<rect x="1288" y="566" width="36" height="26" rx="1.5" fill="#1e1e1e" stroke="#000" stroke-width=".6"/>'
    '<rect x="1291" y="558" width="30" height="9" fill="url(#metal)"/>'
    '<rect x="1292" y="592" width="5" height="7" fill="url(#metal)"/><rect x="1303.5" y="592" width="5" height="7" fill="url(#metal)"/>'
    '<rect x="1315" y="592" width="5" height="7" fill="url(#metal)"/>')
T(1306, 612, "LDO 3V3", 7.5, "#cfcfcf", 600, "middle")
add('<rect x="1372" y="620" width="34" height="34" rx="2" fill="#1a1a1a" stroke="#000" stroke-width=".6"/>'
    '<circle cx="1377" cy="625" r="1.5" fill="#555"/>')
for i in range(6):
    add(f'<rect x="{1375+i*5}" y="616" width="2.4" height="4" fill="#bbb"/><rect x="{1375+i*5}" y="654" width="2.4" height="4" fill="#bbb"/>')
T(1389, 670, "USB-UART", 7.5, "#cfcfcf", 600, "middle")
for x, y in ((1295, 640), (1310, 640), (1295, 660), (1340, 690), (1360, 700), (1395, 560), (1395, 580), (1330, 740)):
    add(f'<rect x="{x}" y="{y}" width="9" height="4.5" fill="#c9b07a"/><rect x="{x}" y="{y}" width="2" height="4.5" fill="#d8d8d8"/>'
        f'<rect x="{x+7}" y="{y}" width="2" height="4.5" fill="#d8d8d8"/>')
add('<rect x="1296" y="706" width="9" height="5" rx="1" fill="#ff3b30"/>')
T(1300.5, 724, "PWR", 7, "#cfcfcf", 600, "middle")
for bx, lab in ((1294, "BOOT"), (1406, "RST")):
    T(bx, 770, lab, 8, "#f0f0f0", 700, "middle")
    add(f'<rect x="{bx-18}" y="777" width="36" height="26" rx="2" fill="url(#metal)" stroke="#6f767d" stroke-width=".7"/>'
        f'<circle cx="{bx}" cy="790" r="7.5" fill="#222"/><circle cx="{bx-2}" cy="788" r="2.5" fill="#555"/>')
T(1350, 793, "GPIO0", 7, "#9fa6ae", 600, "middle")
for ux, lab in ((1293, "UART"), (1407, "USB")):
    T(ux, 830, lab, 8.5, "#f0f0f0", 800, "middle")
    add(f'<rect x="{ux-35}" y="836" width="70" height="30" rx="9" fill="url(#metal)" stroke="#6d7379" stroke-width=".8"/>'
        f'<rect x="{ux-25}" y="846" width="50" height="10" rx="5" fill="#202225"/>')

# ---- cap USB-C vao cong "USB"
add('<g filter="url(#sh)"><rect x="1371" y="866" width="72" height="70" rx="10" fill="url(#plug)"/></g>')
for i in range(5):
    add(f'<rect x="1381" y="{880+i*9}" width="52" height="2.2" rx="1" fill="#1b1b1b" opacity=".7"/>')
add('<rect x="1389" y="934" width="36" height="30" rx="5" fill="#2b2b2b"/>')
cable = "M1407,962 C1407,1060 1418,1150 1440,1270"
add(f'<path d="{cable}" fill="none" stroke="#000" stroke-opacity=".2" stroke-width="18" transform="translate(4,6)" filter="url(#wshadow)"/>')
add(f'<path d="{cable}" fill="none" stroke="#151515" stroke-width="17"/>')
add(f'<path d="{cable}" fill="none" stroke="#3a3a3a" stroke-width="14"/>')
add(f'<path d="{cable}" fill="none" stroke="#fff" stroke-opacity=".18" stroke-width="3" transform="translate(-3,0)"/>')
T(1446, 990, "Cáp USB-C", 13, "#1d2330", 800)
T(1446, 1008, "nguồn 5 V", 11.5, "#4c5566")
T(1446, 1024, "+ nạp code", 11.5, "#4c5566")
T(1446, 1040, "+ Serial CDC", 11.5, "#4c5566")
T(1446, 1056, "115200", 11.5, "#4c5566")

# ================================================================== DAY NOI
# ESP -> breadboard
dupont([(J1X, py(1)), (COL["R+"], py(1))], C["v33"])
dupont([(J1X, py(4)), (COL["j"], ry(8))], C["b1"])
dupont([(J1X, py(5)), (COL["j"], ry(9))], C["b2"])
dupont([(J1X, py(6)), (1075, py(6)), (1025, ry(12)), (COL["j"], ry(12))], C["b3"])
dupont([(J1X, py(12)), (COL["j"], ry(16))], C["sda"])
dupont([(J1X, py(15)), (1075, py(15)), (1035, ry(17)), (COL["j"], ry(17))], C["scl"])
dupont([(J1X, py(22)), (1215, py(22)), (1185, rail_y(24)), (COL["R-"], rail_y(24))], C["gnd"])
# ESP -> INMP441 (I2S)
dupont([(J1X, py(8)), (1160, py(8)), (1160, 935), (MIC["WS"][0], 935), MIC["WS"]], C["ws"])
dupont([(J1X, py(20)), (1182, py(20)), (1182, 915), (MIC["SCK"][0], 915), MIC["SCK"]], C["sck"])
dupont([(J1X, py(9)), (1204, py(9)), (1204, 895), (1305, 895), (1305, 1112), (MIC["SD"][0], 1112), MIC["SD"]], C["sd"])
# rail -> INMP441
dupont([(COL["R-"], rail_y(25)), (1124, rail_y(25)), (1124, MIC["L/R"][1]), MIC["L/R"]], C["gnd"])
dupont([(COL["R-"], rail_y(26)), (1104, rail_y(26)), (1104, 1112), (MIC["GND"][0], 1112), MIC["GND"]], C["gnd"])
dupont([(COL["R+"], rail_y(27)), (1084, rail_y(27)), (1084, 1134), (MIC["VDD"][0], 1134), MIC["VDD"]], C["v33"])
# cau noi 2 rail (duoi day breadboard)
dupont([(COL["R+"], rail_y(28)), (COL["R+"], 908), (COL["L+"], 908), (COL["L+"], rail_y(28))], C["v33"])
dupont([(COL["R-"], rail_y(28)), (COL["R-"], 932), (COL["L-"], 932), (COL["L-"], rail_y(28))], C["gnd"])
# OLED (vong qua dinh breadboard)
dupont([(OPIN["GND"], OPIN_Y), (OPIN["GND"], 116), (COL["R-"], 116), (COL["R-"], rail_y(0))], C["gnd"])
dupont([(OPIN["VCC"], OPIN_Y), (OPIN["VCC"], 133), (COL["R+"], 133), (COL["R+"], rail_y(0))], C["v33"])
dupont([(OPIN["SCL"], OPIN_Y), (OPIN["SCL"], 150), (COL["d"], 150), (COL["d"], ry(17))], C["scl"])
dupont([(OPIN["SDA"], OPIN_Y), (OPIN["SDA"], 167), (COL["c"], 167), (COL["c"], ry(16))], C["sda"])
# MAX30102
dupont([(MPIN_X, 520), (COL["L+"], 520)], C["v33"])
dupont([(MPIN_X, 542), (COL["a"], ry(16))], C["sda"])
dupont([(MPIN_X, 564), (COL["a"], ry(17))], C["scl"])
dupont([(MPIN_X, 652), (COL["L-"], 652)], C["gnd"])
# BME280
dupont([(BPIN_X, 740), (COL["b"], 740), (COL["b"], ry(16))], C["sda"])
dupont([(BPIN_X, 762), (COL["c"], 762), (COL["c"], ry(17))], C["scl"])
dupont([(BPIN_X, 784), (COL["L-"], 784)], C["gnd"])
dupont([(BPIN_X, 806), (COL["L+"], 806)], C["v33"])

draw_wires()

# ---- nhan tren day
for y, t, c in ((py(1), "3V3", C["v33"]), (py(4), "GPIO4", C["b1"]), (py(5), "GPIO5", C["b2"]),
                (py(6), "GPIO6", C["b3"]), (py(12), "GPIO8 · SDA", C["sda"]),
                (py(15), "GPIO9 · SCL", C["scl"]), (rail_y(24), "GND", C["gnd"])):
    tag(1112, y, t, c)
tag(1160, 832, "GPIO15 · WS", C["ws"], -90, 9.8)
tag(1182, 832, "GPIO14 · SCK", C["sck"], -90, 9.8)
tag(1204, 832, "GPIO16 · SD", C["sd"], -90, 9.8)

# ================================================================== THE NHAN MODULE
card(56, 428, 280, 60, "OLED SSD1306 0.96\"", ["I2C · địa chỉ 0x3C · 128×64"], "#2367c9")
card(36, 548, 300, 78, "MAX30102", ["Nhịp tim + SpO₂ (LED Red/IR)", "I2C · 0x57 · INT/IRD/RD bỏ trống"], "#7140aa")
card(36, 736, 324, 78, "BME280", ["Nhiệt độ · độ ẩm · áp suất", "I2C · 0x76 (code dò cả 0x77)"], "#7140aa")
card(1150, 1150, 216, 78, "INMP441 (mic I2S)", ["16 kHz · 32-bit · I2S0", "L/R nối GND → kênh trái"], "#2f5fc4")
add('<text x="1350" y="170" font-family="' + FONT + '" font-size="16" font-weight="800" fill="#151a24" text-anchor="middle">ESP32-S3-DevKitC-1 (N8R8)</text>')
T(1350, 190, "8 MB PSRAM · 16 MB Flash · WiFi / BLE / ESP-NOW", 11.5, "#4c5566", 500, "middle")
T(832, 962, "Breadboard half-size · rail đỏ (+) = 3V3, rail xanh (−) = GND · 2 bên nối bằng dây dưới đáy",
  11.5, "#5a6372", 500, "middle")

# ---- hop "doc breadboard"
bx0, by0 = 36, 990
add(f'<g filter="url(#shs)"><rect x="{bx0}" y="{by0}" width="560" height="238" rx="10" fill="#fff" stroke="#d6dae1"/></g>')
T(bx0 + 18, by0 + 30, "Cách đọc breadboard trong hình", 15, "#151a24", 800)
notes = [
    "• Mỗi hàng 1–30: 5 lỗ a–e thông nhau, 5 lỗ f–j thông nhau; rãnh giữa tách 2 nửa.",
    "• Hàng 16 = bus SDA, hàng 17 = bus SCL. Dây cứng ngắn f→e nối 2 nửa của hàng.",
    "• OLED, MAX30102, BME280 cùng cắm vào hàng 16/17 → chung bus I2C.",
    "• Rail đỏ (+) = 3V3, rail xanh (−) = GND, chạy dọc suốt bảng.",
    "• Nút bấm cắm vắt qua rãnh: 1 chân về GPIO (dây từ ESP32),",
    "   chân còn lại về GND (dây cứng đen sang rail −). Nhấn → GPIO = LOW.",
    "• Dây dupont: đầu đen là housing; đầu cắm vào lỗ/chân tương ứng.",
]
for i, n in enumerate(notes):
    T(bx0 + 18, by0 + 58 + i * 24, n, 12.5, "#3b4352")

# ================================================================== PANEL PHAI
PX, PY0, PW = 1560, 30, 690
add(f'<g filter="url(#sh)"><rect x="{PX}" y="{PY0}" width="{PW}" height="1205" rx="14" fill="#ffffff" stroke="#d6dae1"/></g>')
T(PX + 28, PY0 + 44, "Bảng đấu nối (đúng theo firmware)", 21, "#141922", 800)
T(PX + 28, PY0 + 68, "Nguồn chân: main.ino · sensors/inmp441_sensor.cpp · oled_display.cpp · max30102 · bme280",
  11.5, "#6a7383")
y = PY0 + 100
add(f'<rect x="{PX+20}" y="{y-18}" width="{PW-40}" height="28" rx="6" fill="#f1f3f7"/>')
for x, h in ((PX + 34, "Dây"), (PX + 80, "ESP32-S3"), (PX + 180, "Nối tới"), (PX + 470, "Ghi chú")):
    T(x, y, h, 12, "#545d6e", 800)
ROWS = [
    (C["v33"], "3V3", "Rail + → VCC/VIN/VDD mọi module", "LDO 3.3 V trên board"),
    (C["gnd"], "GND", "Rail − → GND module, L/R mic, 3 nút", "chân J1-22"),
    (C["sda"], "GPIO8", "SDA: OLED · MAX30102 · BME280", "I2C 400 kHz"),
    (C["scl"], "GPIO9", "SCL: OLED · MAX30102 · BME280", "chung 1 bus"),
    (C["sck"], "GPIO14", "INMP441 SCK (BCLK)", "I2S0 · 16 kHz"),
    (C["ws"], "GPIO15", "INMP441 WS (LRCLK)", "32-bit, ONLY_LEFT"),
    (C["sd"], "GPIO16", "INMP441 SD (DATA)", "mic → ESP32"),
    (C["b1"], "GPIO4", "Nút CHECK → GND", "PULLUP · đánh thức"),
    (C["b2"], "GPIO5", "Nút MONITOR → GND", "PULLUP · đánh thức"),
    (C["b3"], "GPIO6", "Nút SLEEP → GND", "INPUT_PULLUP"),
    (None, "GPIO0", "Nút BOOT có sẵn trên board", "dự phòng 3 nút"),
]
y += 34
for i, (c, pin, to, note) in enumerate(ROWS):
    if i % 2 == 1:
        add(f'<rect x="{PX+20}" y="{y-19}" width="{PW-40}" height="30" rx="5" fill="#f8f9fb"/>')
    if c:
        add(f'<rect x="{PX+30}" y="{y-7}" width="34" height="9" rx="4.5" fill="{c}" stroke="{mix(c, .4)}" stroke-width="1"/>')
    else:
        add(f'<rect x="{PX+30}" y="{y-7}" width="34" height="9" rx="4.5" fill="none" stroke="#9aa2ad" stroke-dasharray="3 2"/>')
    T(PX + 80, y + 1, pin, 13, "#141922", 800)
    T(PX + 180, y + 1, to, 12.5, "#2c3342", 500)
    T(PX + 470, y + 1, note, 11.5, "#6a7383", 500)
    y += 30

y += 18
T(PX + 28, y, "Địa chỉ I2C trên bus GPIO8/GPIO9", 15, "#141922", 800)
y += 26
for i, (nm, ad) in enumerate((("OLED SSD1306", "0x3C"), ("MAX30102", "0x57"), ("BME280", "0x76 / 0x77"))):
    x = PX + 28 + i * 215
    add(f'<rect x="{x}" y="{y-16}" width="200" height="26" rx="13" fill="#eef3ff" stroke="#c9d6f5"/>')
    T(x + 14, y + 2, nm, 12, "#24324f", 700)
    T(x + 186, y + 2, ad, 12, "#1f6fe0", 800, "end")

y += 44
T(PX + 28, y, "Chức năng nút (theo main.ino)", 15, "#141922", 800)
BF = [
    ("capG", "CHECK · GPIO4", ["Nhấn: đo 1 lần (CHECK).", "Đánh thức máy khỏi Light Sleep."]),
    ("capB", "MONITOR · GPIO5", ["Nhấn: theo dõi liên tục (MONITOR).", "Đánh thức máy khỏi Light Sleep."]),
    ("capR", "SLEEP · GPIO6", ["Nhấn: vào Light Sleep · đang đo thì STOP.",
                               "Giữ 3 s: ghép nối Bluetooth với app · giữ 10 s: factory reset."]),
    (None, "BOOT · GPIO0 (trên board)", ["Nhấn nhanh: CHECK/STOP · giữ 1–3 s: MONITOR.",
                                         "Giữ ≥ 3 s: ghép nối app (không có reset ở nút này)."]),
]
y += 16
for cap, ttl, lines in BF:
    cy = y + 22
    if cap:
        add(f'<circle cx="{PX+44}" cy="{cy}" r="12" fill="url(#{cap})" stroke="rgba(0,0,0,.3)"/>'
            f'<ellipse cx="{PX+40}" cy="{cy-4}" rx="4.5" ry="2.6" fill="#fff" opacity=".35"/>')
    else:
        add(f'<rect x="{PX+31}" y="{cy-10}" width="26" height="20" rx="2" fill="url(#metal)" stroke="#6f767d"/>'
            f'<circle cx="{PX+44}" cy="{cy}" r="5.5" fill="#222"/>')
    T(PX + 70, y + 18, ttl, 13, "#141922", 800)
    for j, ln in enumerate(lines):
        T(PX + 70, y + 37 + j * 17, ln, 12, "#3b4352")
    y += 36 + len(lines) * 17

y += 18
T(PX + 28, y, "Lưu ý khi lắp", 15, "#141922", 800)
TIPS = [
    "• Mọi module cấp 3.3 V (không dùng chân 5V). GPIO ESP32-S3 không chịu 5 V.",
    "• Module I2C đã có trở kéo lên trên board → không cần gắn thêm.",
    "• Nút không cần điện trở: firmware bật INPUT_PULLUP, nhấn = mức LOW.",
    "• Nút 4 chân: nếu không chắc cặp chân, nối GPIO và GND vào 2 chân chéo nhau.",
    "• Cắm cáp vào cổng \"USB\" (USB-CDC, ARDUINO_USB_CDC_ON_BOOT=1).",
    "• Ăng-ten PCB dùng chung WiFi · BLE · ESP-NOW: để ra mép hộp, tránh kim loại.",
    "• Chưa có trong code: đo pin, PM2.5 (xem HUONG_DAN_NOI_PIN_PM25.md).",
]
y += 24
for t in TIPS:
    T(PX + 28, y, t, 12, "#3b4352")
    y += 21

# ---- ky hieu
y += 16
T(PX + 28, y, "Ký hiệu", 15, "#141922", 800)
y += 28
lx, lx2 = PX + 34, PX + 360
add(f'<line x1="{lx}" y1="{y}" x2="{lx+54}" y2="{y}" stroke="{mix(C["sda"], .45)}" stroke-width="8.7" stroke-linecap="round"/>'
    f'<line x1="{lx}" y1="{y}" x2="{lx+54}" y2="{y}" stroke="{C["sda"]}" stroke-width="6.5" stroke-linecap="round"/>')
housing((lx + 74, y), (-1, 0))
T(lx + 92, y + 4, "Dây dupont (đầu đen = housing)", 12, "#3b4352")
jumper((lx2 + 4, y), (lx2 + 66, y), C["gnd"])
T(lx2 + 84, y + 4, "Dây cứng ngắn trên breadboard", 12, "#3b4352")
y += 30
add(f'<circle cx="{lx+30}" cy="{y}" r="6.6" fill="url(#gold)" stroke="#7a5716" stroke-width=".6"/>')
T(lx + 44, y + 3.5, "NC", 8.5, "#8a93a3", 700)
T(lx + 92, y + 4, "NC = chân để trống", 12, "#3b4352")
add(f'<rect x="{lx2+24}" y="{y-6.5}" width="22" height="13" rx="3" fill="{C["sda"]}"/>')
T(lx2 + 27, y + 3.3, "8", 8.6, "#fff", 800)
T(lx2 + 84, y + 4, "Chân ESP32 đang dùng (màu = dây)", 12, "#3b4352")
T(PX + 28, PY0 + 1190, "Hình minh hoạ, tỉ lệ gần đúng · ESP32-S3-DevKitC-1 nhìn từ trên, ăng-ten hướng lên.",
  10.5, "#8a93a3")

add("</svg>")

svg = "\n".join(o)
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "so_do_mach_patient_node.svg"), "w", encoding="utf-8") as f:
    f.write(svg)
with open(os.path.join(OUT, "_render.html"), "w", encoding="utf-8") as f:
    f.write('<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;padding:0;'
            f'background:#fff}}svg{{display:block}}</style></head><body>{svg}</body></html>')
print("ok", len(svg))
