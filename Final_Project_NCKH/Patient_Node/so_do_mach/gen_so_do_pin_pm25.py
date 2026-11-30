#!/usr/bin/env python3
"""Sinh so do noi them pin 18650 + cong tac + mach sac + cam bien bui GP2Y1014AU0F
vao mach Patient Node dang chay (breadboard 830 lo, phan ben phai cot 42-63).

Chan theo HUONG_DAN_NOI_PIN_PM25.md: GPIO1 = ap pin, GPIO7 = Vo (ADC1), GPIO17 = xung LED.
Chay:  python3 gen_so_do_pin_pm25.py <thu_muc_ra>                 (ban co MT3608 + 1N5819)
       python3 gen_so_do_pin_pm25.py <thu_muc_ra> --khong-boost   (ban khong co MT3608, 1N5819)
"""
import math
import os
import sys

OUT = sys.argv[1]
NB = "--khong-boost" in sys.argv[2:]   # pin cap thang vao chan 5V, khong boost, khong diode
SUF = "_khong_boost" if NB else ""
W, H = 2620, 1640
o = []


def add(*s):
    o.extend(s)


FONT = "'Noto Sans','DejaVu Sans',sans-serif"


def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def T(x, y, t, size=12, fill="#222", weight=400, anchor="start", extra=""):
    add(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" {extra}>{esc(t)}</text>')


def mix(c, k, other=(0, 0, 0)):
    c = c.lstrip("#")
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    r = round(r * (1 - k) + other[0] * k)
    g = round(g * (1 - k) + other[1] * k)
    b = round(b * (1 - k) + other[2] * k)
    return f"#{r:02x}{g:02x}{b:02x}"


# ---------------------------------------------------------------- mau
C = dict(
    vbat="#c92a2a",   # duong + pin (3,0-4,2 V)
    v5="#f76707",     # 5 V
    gnd="#262626",
    g1="#13b3c6",     # GPIO1
    g7="#8e44d6",     # GPIO7
    g17="#e2539c",    # GPIO17
    used="#8a929c",   # day dang co
)
RAIL = C["vbat"] if NB else C["v5"]   # mau cua thanh + duoi
CABLE = [("1", "V-LED", "#f4f4f4"), ("2", "LED-GND", "#2b6fd6"), ("3", "LED", "#1f9d55"),
         ("4", "S-GND", "#f2c511"), ("5", "Vo", "#1c1c1c"), ("6", "Vcc", "#e03131")]

# ---------------------------------------------------------------- breadboard (cot 42-63)
C0, C1 = 42, 63


def colx(c):
    return 1000 + (c - 42) * 31


ROW = {"T+": 527, "T-": 557, "j": 605, "i": 636, "h": 667, "g": 698, "f": 729,
       "e": 791, "d": 822, "c": 853, "b": 884, "a": 915, "B+": 963, "B-": 994}
BBX0, BBX1, BBY0, BBY1 = 972, 1690, 500, 1020


def hp(c, r):
    return (colx(c), ROW[r])


def rail_has(c):
    return (c - 42) % 6 != 5


# ESP32 (nam ngang, ang-ten ben phai, USB ben trai) - giong board tim trong anh
EX0, EY0, EX1, EY1 = 40, 190, 830, 432
J1Y, J3Y = 210, 412


def pinx(i):
    return 140 + i * 28


J1L = ["G", "5V", "14", "13", "12", "11", "10", "9", "46", "3", "8", "18", "17", "16", "15",
       "7", "6", "5", "4", "RST", "3V3", "3V3"]
J3L = ["G", "G", "19", "20", "21", "47", "48", "45", "0", "35", "36", "37", "38", "39", "40",
       "41", "42", "2", "1", "RX", "TX", "G"]
NEW_J1 = {"5V": RAIL, "17": C["g17"], "7": C["g7"]}
NEW_J3 = {"1": C["g1"]}
USED_J1 = {"14", "9", "8", "16", "15", "6", "5", "4"}


def j1(name):
    return (pinx(J1L.index(name)), J1Y)


def j3(name):
    return (pinx(J3L.index(name)), J3Y)


# ---------------------------------------------------------------- helpers ve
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


def wire(pts, color, w=6.5, start="housing", end="housing", r=18):
    """start/end: 'housing' (dau dupont cam lo) hoac 'solder' (han vao lo han)."""
    pts = [(float(x), float(y)) for x, y in pts]
    ua, ub = unit(pts[0], pts[1]), unit(pts[-1], pts[-2])
    p = list(pts)
    if start == "housing":
        p[0] = (pts[0][0] + ua[0] * 12, pts[0][1] + ua[1] * 12)
    if end == "housing":
        p[-1] = (pts[-1][0] + ub[0] * 12, pts[-1][1] + ub[1] * 12)
    WIRES.append((rpath(p, r), color, w))
    ENDS.append((pts[0], ua, start))
    ENDS.append((pts[-1], ub, end))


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
    for pt, u, style in ENDS:
        if style == "housing":
            housing(pt, u)
        elif style == "solder":
            add(f'<circle cx="{pt[0]:.1f}" cy="{pt[1]:.1f}" r="6.2" fill="url(#solder)" '
                'stroke="#7d848b" stroke-width=".7"/>')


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


def label(x, y, text, size=9.5, rot=0):
    """Nhan nho (giay vang) dan canh linh kien."""
    w = len(text) * size * 0.58 + 10
    h = size + 5
    add(f'<g transform="translate({x:.1f},{y:.1f}) rotate({rot})">'
        f'<rect x="{-w/2:.1f}" y="{-h/2:.1f}" width="{w:.1f}" height="{h:.1f}" rx="2" '
        'fill="#fff8dc" stroke="#d9c98f" stroke-width=".8"/>'
        f'<text x="0" y="{size*0.36:.1f}" font-family="{FONT}" font-size="{size}" '
        f'font-weight="800" fill="#3b3420" text-anchor="middle">{esc(text)}</text></g>')


BAND = {"k": "#1a1a1a", "n": "#7a4a21", "r": "#d42a2a", "o": "#f07a12", "y": "#f2c511",
        "g": "#1f9d55", "u": "#2b6fd6", "au": "#c9a227"}


def resistor(p1, p2, bands, metal=False, body=44):
    """Dien tro 1/4 W, chan cam vao p1, p2. bands: chuoi ma mau (k n r o y g u au)."""
    L = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
    ang = math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0]))
    bl = min(body, L - 16)
    bh = 13
    mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
    add(f'<line x1="{p1[0]+2}" y1="{p1[1]+3}" x2="{p2[0]+2}" y2="{p2[1]+3}" stroke="#000" '
        'stroke-opacity=".18" stroke-width="3"/>')
    add(f'<line x1="{p1[0]}" y1="{p1[1]}" x2="{p2[0]}" y2="{p2[1]}" stroke="#aeb4ba" stroke-width="2.4"/>')
    for p in (p1, p2):
        add(f'<circle cx="{p[0]}" cy="{p[1]}" r="2.8" fill="#c9ced3" stroke="#8d949b" stroke-width=".6"/>')
    grad = "url(#resB)" if metal else "url(#resC)"
    s = [f'<g transform="translate({mx:.1f},{my:.1f}) rotate({ang:.1f})">',
         f'<rect x="{-bl/2+1.5:.1f}" y="{-bh/2+2.5:.1f}" width="{bl:.1f}" height="{bh}" rx="{bh/2}" fill="#000" opacity=".22"/>',
         f'<rect x="{-bl/2:.1f}" y="{-bh/2:.1f}" width="{bl:.1f}" height="{bh}" rx="{bh/2}" fill="{grad}" '
         f'stroke="{"#164e86" if metal else "#9c8152"}" stroke-width=".8"/>']
    pos = [-0.33, -0.19, -0.05, 0.09, 0.31] if len(bands) == 5 else [-0.3, -0.15, 0.0, 0.3]
    for b, f in zip(bands, pos):
        s.append(f'<rect x="{f*bl-2.2:.1f}" y="{-bh/2+.6:.1f}" width="4.4" height="{bh-1.2:.1f}" fill="{BAND[b]}"/>')
    s.append(f'<rect x="{-bl/2+4:.1f}" y="{-bh/2+2:.1f}" width="{bl-8:.1f}" height="2.4" rx="1.2" fill="#fff" opacity=".35"/>')
    s.append("</g>")
    add("".join(s))


def diode(pa, pk):
    """1N5819: than den, vach xam o dau cathode (pk)."""
    L = math.hypot(pk[0] - pa[0], pk[1] - pa[1])
    ang = math.degrees(math.atan2(pk[1] - pa[1], pk[0] - pa[0]))
    bl = min(30, L - 12)
    mx, my = (pa[0] + pk[0]) / 2, (pa[1] + pk[1]) / 2
    add(f'<line x1="{pa[0]}" y1="{pa[1]}" x2="{pk[0]}" y2="{pk[1]}" stroke="#aeb4ba" stroke-width="2.6"/>')
    for p in (pa, pk):
        add(f'<circle cx="{p[0]}" cy="{p[1]}" r="2.8" fill="#c9ced3" stroke="#8d949b" stroke-width=".6"/>')
    add(f'<g transform="translate({mx:.1f},{my:.1f}) rotate({ang:.1f})">'
        f'<rect x="{-bl/2+1.5:.1f}" y="-4.5" width="{bl:.1f}" height="13" rx="3" fill="#000" opacity=".25"/>'
        f'<rect x="{-bl/2:.1f}" y="-7" width="{bl:.1f}" height="14" rx="3" fill="url(#diodeB)" stroke="#000" stroke-width=".6"/>'
        f'<rect x="{bl/2-8:.1f}" y="-7" width="4.5" height="14" fill="#c8ccd0"/>'
        '</g>')


# ================================================================== SVG
add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
add("""<defs>
<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f5f6f8"/><stop offset="1" stop-color="#e4e7ec"/></linearGradient>
<pattern id="grid" width="22" height="22" patternUnits="userSpaceOnUse"><path d="M22 0H0V22" fill="none" stroke="#d9dde4" stroke-width="0.6"/></pattern>
<linearGradient id="bbBody" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fdfcf8"/><stop offset="1" stop-color="#ece7dc"/></linearGradient>
<linearGradient id="pcbBlue" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2367c9"/><stop offset="1" stop-color="#10428e"/></linearGradient>
<linearGradient id="pcbPurple" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7a3fb4"/><stop offset="1" stop-color="#4b1f78"/></linearGradient>
<linearGradient id="pcbBlack" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2a2e32"/><stop offset="1" stop-color="#121416"/></linearGradient>
<linearGradient id="shield" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f1f3f5"/><stop offset=".55" stop-color="#bfc5cb"/><stop offset="1" stop-color="#dde1e5"/></linearGradient>
<linearGradient id="gp2y" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f4f5f6"/><stop offset=".45" stop-color="#b9bfc5"/><stop offset=".7" stop-color="#e3e6e9"/><stop offset="1" stop-color="#9aa1a8"/></linearGradient>
<radialGradient id="solder" cx=".35" cy=".35" r=".8"><stop offset="0" stop-color="#f7f8f9"/><stop offset="1" stop-color="#9da3a9"/></radialGradient>
<radialGradient id="gold" cx=".35" cy=".35" r=".8"><stop offset="0" stop-color="#f6db8c"/><stop offset="1" stop-color="#b3842a"/></radialGradient>
<linearGradient id="metal" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#eef0f2"/><stop offset="1" stop-color="#a5abb1"/></linearGradient>
<linearGradient id="glass" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#1b1f25"/><stop offset="1" stop-color="#050608"/></linearGradient>
<linearGradient id="housing" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3f3f3f"/><stop offset=".5" stop-color="#151515"/><stop offset="1" stop-color="#2a2a2a"/></linearGradient>
<linearGradient id="plug" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#2b2b2b"/><stop offset=".45" stop-color="#565656"/><stop offset="1" stop-color="#232323"/></linearGradient>
<linearGradient id="resC" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f0dcae"/><stop offset=".6" stop-color="#d8bb82"/><stop offset="1" stop-color="#b8975c"/></linearGradient>
<linearGradient id="resB" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7cc0f2"/><stop offset=".6" stop-color="#3b8fd6"/><stop offset="1" stop-color="#1f62a3"/></linearGradient>
<linearGradient id="diodeB" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#4a4a4a"/><stop offset=".5" stop-color="#151515"/><stop offset="1" stop-color="#2c2c2c"/></linearGradient>
<radialGradient id="capTop" cx=".4" cy=".38" r=".7"><stop offset="0" stop-color="#4a5466"/><stop offset=".7" stop-color="#1d2330"/><stop offset="1" stop-color="#0b0e14"/></radialGradient>
<linearGradient id="cell" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#1f8a43"/><stop offset=".35" stop-color="#4fd27c"/><stop offset=".6" stop-color="#2fb35f"/><stop offset="1" stop-color="#16713a"/></linearGradient>
<linearGradient id="to92" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3a3a3a"/><stop offset="1" stop-color="#0e0e0e"/></linearGradient>
<radialGradient id="ledR" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#ffd0c8"/><stop offset=".4" stop-color="#ff3b30"/><stop offset="1" stop-color="#ff3b30" stop-opacity="0"/></radialGradient>
<filter id="sh" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="3" dy="6" stdDeviation="6" flood-color="#1b2230" flood-opacity=".28"/></filter>
<filter id="shs" x="-20%" y="-20%" width="140%" height="160%"><feDropShadow dx="1.5" dy="2.5" stdDeviation="2.2" flood-color="#1b2230" flood-opacity=".18"/></filter>
<filter id="wshadow" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="2.4"/></filter>
<clipPath id="bbclip"><rect x="950" y="470" width="760" height="600"/></clipPath>
<g id="hole"><rect x="-4.2" y="-4.2" width="8.4" height="8.4" rx="1.4" fill="#d8d1c1"/><rect x="-3.2" y="-3.2" width="6.4" height="6.4" rx="0.9" fill="#2c2a27"/></g>
</defs>""")

add(f'<rect width="{W}" height="{H}" fill="url(#bg)"/>')
add(f'<rect width="{W}" height="{H}" fill="url(#grid)" opacity=".55"/>')
if NB:
    T(40, 56, "NỐI PIN 18650 · CÔNG TẮC · MẠCH SẠC · GP2Y1014 — BẢN KHÔNG CÓ MT3608 VÀ 1N5819", 30, "#141922", 800)
    T(40, 88, "Pin (qua công tắc) cấp thẳng vào chân 5V của ESP32, IC ổn áp trên board hạ xuống 3,3 V · "
      "GP2Y chạy bằng áp pin 3,0–4,2 V nên số bụi chỉ dùng để thử · cột 44–63 breadboard dưới", 15, "#566073")
else:
    T(40, 56, "NỐI THÊM PIN 18650 · CÔNG TẮC · MẠCH SẠC · CẢM BIẾN BỤI GP2Y1014AU0F", 30, "#141922", 800)
    T(40, 88, "Vào mạch Patient Node đang chạy · dùng phần trống bên phải breadboard dưới (cột 44–63) · "
      "hàng a nằm sát thanh nguồn dưới, giống ảnh thật · chân theo HUONG_DAN_NOI_PIN_PM25.md", 15, "#566073")

# ================================================================== BREADBOARD
jag = " ".join(f"L{BBX0 + (8 if k % 2 else 0)},{BBY0 + k * 20}" for k in range(1, 27))
add(f'<g filter="url(#sh)"><path d="M{BBX0},{BBY0} L{BBX1-10},{BBY0} Q{BBX1},{BBY0} {BBX1},{BBY0+10} '
    f'L{BBX1},{BBY1-10} Q{BBX1},{BBY1} {BBX1-10},{BBY1} L{BBX0},{BBY1} {jag} Z" fill="url(#bbBody)" '
    'stroke="#cdc6b6" stroke-width="1.2"/></g>')
add(f'<rect x="{BBX0+6}" y="745" width="{BBX1-BBX0-12}" height="31" rx="3" fill="#e2ddd0" stroke="#d0c9b9" stroke-width=".8"/>')
for y, col in ((512, "#e03a3a"), (573, "#2f6fd6"), (947, "#e03a3a"), (1009, "#2f6fd6")):
    add(f'<line x1="{BBX0+14}" y1="{y}" x2="{BBX1-12}" y2="{y}" stroke="{col}" stroke-width="2" opacity=".85"/>')
holes = []
for c in range(C0, C1 + 1):
    for r in "jihgfedcba":
        holes.append(hp(c, r))
    if rail_has(c):
        for r in ("T+", "T-", "B+", "B-"):
            holes.append(hp(c, r))
add("".join(f'<use href="#hole" x="{x}" y="{y}"/>' for x, y in holes))
for c in range(C0, C1 + 1):
    w = 700 if c % 5 == 0 else 500
    fc = "#7d7666" if c % 5 == 0 else "#aaa392"
    T(colx(c), 590, str(c), 9 if c % 5 == 0 else 8, fc, w, "middle")
    T(colx(c), 936, str(c), 9 if c % 5 == 0 else 8, fc, w, "middle")
for r in "jihgfedcba":
    T(BBX1 - 17, ROW[r] + 3.5, r, 10, "#9a9384", 700, "middle")
for y, s, col in ((ROW["T+"], "+", "#e03a3a"), (ROW["T-"], "−", "#2f6fd6"),
                  (ROW["B+"], "+", "#e03a3a"), (ROW["B-"], "−", "#2f6fd6")):
    T(BBX1 - 17, y + 4.5, s, 14, col, 800, "middle")

# ---- OLED dang co (phan ben phai cua no) - che cot <= 47 nua duoi va thanh nguon duoi
add('<g clip-path="url(#bbclip)">')
add('<g filter="url(#sh)"><rect x="850" y="710" width="274" height="338" rx="8" fill="url(#pcbBlue)" '
    'stroke="#0d3878" stroke-width="1"/></g>')
add('<rect x="850" y="770" width="262" height="206" rx="3" fill="url(#glass)" stroke="#000"/>')
add('<rect x="850" y="780" width="250" height="148" fill="#06080b"/>')
for i, t in enumerate(("AIoT  W:OK", "SpO2:--", "", "K:0", "DATA", "R:--")):
    T(958, 802 + i * 22, t, 14, "#e9f2ff", 700, extra='font-family="DejaVu Sans Mono,monospace" opacity=".9"')
add('<circle cx="1104" cy="730" r="9" fill="url(#solder)"/><circle cx="1104" cy="730" r="5" fill="#e9ebef"/>')
add('<circle cx="1104" cy="1028" r="9" fill="url(#solder)"/><circle cx="1104" cy="1028" r="5" fill="#e9ebef"/>')
for x in (969, 1000):
    add(f'<rect x="{x-5}" y="{ROW["f"]-5}" width="10" height="10" fill="#141414"/>'
        f'<rect x="{x-3}" y="{ROW["f"]-3}" width="6" height="6" fill="url(#gold)"/>')
T(1030, 1004, "OLED (đang có)", 12, "#d7e6ff", 800, "middle")
add("</g>")
# day xam dang co cua OLED (SDA) o j42
add(f'<path d="M{colx(42)},{ROW["j"]} C{colx(42)},540 990,520 960,505" fill="none" stroke="{C["used"]}" '
    'stroke-width="6" stroke-linecap="round" opacity=".85"/>')
housing(hp(42, "j"), (0, -1))

# ---- linh kien tren breadboard ------------------------------------------------
# GND: noi thanh - duoi <-> cot 50 duoi <-> qua ranh <-> cot 50 tren <-> thanh - tren
jumper(hp(50, "a"), hp(50, "B-"), C["gnd"])
jumper(hp(50, "e"), hp(50, "f"), C["gnd"])
jumper(hp(50, "j"), hp(50, "T-"), C["gnd"])
# cot 49 = cot nguon (5 V, hoac ap pin o ban khong boost)
jumper(hp(49, "a"), hp(49, "B+"), RAIL)
# S8050: E -> GND
jumper(hp(54, "a"), hp(54, "B-"), C["gnd"])

# do ap pin: 100k h44-h47, 100k g47-g50
resistor(hp(44, "h"), hp(47, "h"), ["n", "k", "y", "au"])
resistor(hp(47, "g"), hp(50, "g"), ["n", "k", "y", "au"])
# V-LED: 150 ohm c49-c52 (than xanh, 5 vach)
resistor(hp(49, "c"), hp(52, "c"), ["n", "g", "k", "k", "n"], metal=True)
# 1k e55-f55 (qua ranh)
resistor(hp(55, "e"), hp(55, "f"), ["n", "k", "r", "au"], body=34)
# 10k keo len: b56 -> thanh + (cot 57)
resistor(hp(56, "b"), hp(57, "B+"), ["n", "k", "o", "au"], body=40)
# chia ap Vo: 10k e58-f58, 10k h58-h61, 10k j61 -> thanh - tren
resistor(hp(58, "e"), hp(58, "f"), ["n", "k", "o", "au"], body=34)
resistor(hp(58, "h"), hp(61, "h"), ["n", "k", "o", "au"])
resistor(hp(61, "j"), hp(61, "T-"), ["n", "k", "o", "au"], body=30)
# diode 1N5819: anode thanh + (cot 62), cathode a62 (ban khong boost: day cung thay diode)
if NB:
    jumper(hp(62, "a"), hp(62, "B+"), RAIL)
else:
    diode(hp(62, "B+"), hp(62, "a"))

# tu 220uF dung: + d52, - d50
cx, cy = colx(51), ROW["d"] - 4
for p in (hp(50, "d"), hp(52, "d")):
    add(f'<line x1="{cx}" y1="{cy}" x2="{p[0]}" y2="{p[1]}" stroke="#aeb4ba" stroke-width="2.4"/>'
        f'<circle cx="{p[0]}" cy="{p[1]}" r="2.8" fill="#c9ced3" stroke="#8d949b" stroke-width=".6"/>')
add(f'<circle cx="{cx+2}" cy="{cy+4}" r="22" fill="#000" opacity=".25" filter="url(#wshadow)"/>')
add(f'<circle cx="{cx}" cy="{cy}" r="21" fill="url(#capTop)" stroke="#05070a" stroke-width="1"/>')
add(f'<path d="M{cx-21},{cy} A21,21 0 0 1 {cx-9},{cy-19} L{cx-9},{cy+19} A21,21 0 0 1 {cx-21},{cy}" fill="#b9c3d3" opacity=".75"/>')
T(cx - 15, cy + 4, "−", 13, "#1d2330", 900, "middle")
add(f'<path d="M{cx-6},{cy-8} l12,0 M{cx},{cy-14} l0,12 M{cx-6},{cy+8} l12,0" stroke="#6b7689" stroke-width="1.2" fill="none"/>')
T(cx + 6, cy + 2, "220µF", 7.5, "#c6cfdd", 700, "middle")

# transistor S8050 (TO-92, mat phang quay ve hang a = phia ban)
tx, ty = colx(55), ROW["c"]
for c in (54, 55, 56):
    add(f'<line x1="{colx(c)}" y1="{ty}" x2="{tx + (c-55)*12}" y2="{ty-18}" stroke="#aeb4ba" stroke-width="2.4"/>'
        f'<circle cx="{colx(c)}" cy="{ty}" r="2.8" fill="#c9ced3" stroke="#8d949b" stroke-width=".6"/>')
add(f'<path d="M{tx-27},{ty-14} L{tx+27},{ty-14} L{tx+27},{ty-30} A27,24 0 0 0 {tx-27},{ty-30} Z" '
    'fill="url(#to92)" stroke="#000" stroke-width=".8" filter="url(#shs)"/>')
T(tx, ty - 33, "S8050", 9, "#e6e6e6", 800, "middle")
T(tx, ty - 20, "E  B  C", 8.5, "#bdbdbd", 700, "middle")

# ================================================================== ESP32-S3 (board tim)
add(f'<g filter="url(#sh)"><rect x="{EX0}" y="{EY0}" width="{EX1-EX0}" height="{EY1-EY0}" rx="10" '
    'fill="url(#pcbPurple)" stroke="#2e1550" stroke-width="1"/></g>')
for yy in (245, 345):
    add(f'<rect x="20" y="{yy-24}" width="58" height="48" rx="9" fill="url(#metal)" stroke="#6d7379" stroke-width=".8"/>'
        f'<rect x="28" y="{yy-12}" width="40" height="24" rx="10" fill="#202225"/>')
T(108, 300, "USB-C ×2", 10, "#e9dcff", 700, "middle", extra='transform="rotate(-90 108 300)"')
add('<rect x="520" y="230" width="190" height="164" rx="3" fill="url(#shield)" stroke="#8f969d" stroke-width="1"/>')
T(615, 300, "ESP32-S3", 15, "#5d656d", 800, "middle")
T(615, 320, "WROOM-1", 11, "#6c747c", 700, "middle")
add('<rect x="712" y="230" width="104" height="164" rx="3" fill="#1b1f22"/>')
ant = "M728,250 " + " ".join(f"L{728 + (i % 2) * 70},{250 + i * 12}" for i in range(1, 13))
add(f'<path d="{ant}" fill="none" stroke="#c89b3c" stroke-width="2.4" opacity=".9"/>')
add('<circle cx="300" cy="320" r="26" fill="url(#ledR)" opacity=".85"/><rect x="291" y="311" width="18" height="18" rx="3" fill="#f2f1ec" stroke="#bdbab0"/>'
    '<circle cx="300" cy="320" r="6" fill="#ff5a4f"/>')
T(300, 350, "RGB", 9, "#e9dcff", 700, "middle")
for by, lab in ((268, "RST"), (338, "BOOT")):
    add(f'<rect x="400" y="{by-14}" width="40" height="28" rx="2" fill="url(#metal)" stroke="#6f767d" stroke-width=".7"/>'
        f'<circle cx="420" cy="{by}" r="8" fill="#222"/>')
    T(452, by + 4, lab, 9.5, "#f0f0f0", 700)
for x, y in ((180, 262), (196, 262), (212, 262), (360, 258), (360, 292), (470, 300), (180, 372), (240, 300)):
    add(f'<rect x="{x}" y="{y}" width="10" height="5" fill="#c9b07a"/><rect x="{x}" y="{y}" width="2.4" height="5" fill="#d8d8d8"/>'
        f'<rect x="{x+7.6}" y="{y}" width="2.4" height="5" fill="#d8d8d8"/>')
add('<rect x="150" y="296" width="28" height="22" rx="1.5" fill="#1e1e1e"/>')
T(150, 248, "IN-OUT", 8.5, "#e9dcff", 700)
# hang chan
for row, labs, y, newm, side in ((0, J1L, J1Y, NEW_J1, 1), (1, J3L, J3Y, NEW_J3, -1)):
    for i, lab in enumerate(labs):
        x = pinx(i)
        add(f'<circle cx="{x}" cy="{y}" r="8" fill="url(#solder)" stroke="#5f656b" stroke-width=".7"/>'
            f'<rect x="{x-2.4}" y="{y-2.4}" width="4.8" height="4.8" fill="#8d9399"/>')
        ly = y + 22 if side == 1 else y - 15
        if lab in newm:
            c = newm[lab]
            wl = len(lab) * 6.2 + 8
            add(f'<rect x="{x-wl/2:.1f}" y="{ly-10}" width="{wl:.1f}" height="14" rx="3.5" fill="{c}"/>')
            T(x, ly + 1, lab, 9.5, "#fff", 800, "middle")
        elif row == 0 and lab in USED_J1:
            add(f'<rect x="{x-11}" y="{ly-10}" width="22" height="14" rx="3.5" fill="#6d6280"/>')
            T(x, ly + 1, lab, 9, "#e9e4f2", 700, "middle")
        else:
            T(x, ly + 1, lab, 9, "#f1eafc", 600, "middle")
T(192, 182, "ESP32-S3 (board tím, đang chạy)", 13, "#2b2140", 800)
T(44, 452, "Ô xám = chân đang dùng (giữ nguyên) · ô màu = chân mới", 11, "#5a6372", 600)
if NB:
    T(44, 478, "⚠ Cắm USB vào ESP32 → gạt công tắc TẮT trước", 12.5, "#c92a2a", 800)

# ================================================================== KHOI NGUON (han day)
# TP4056 (co bao ve), USB-C ben trai, 4 lo han ben phai
add('<g filter="url(#sh)"><rect x="90" y="1300" width="220" height="120" rx="5" fill="url(#pcbBlue)" stroke="#0d3878"/></g>')
add('<rect x="66" y="1340" width="40" height="40" rx="8" fill="url(#metal)" stroke="#6d7379"/>'
    '<rect x="74" y="1350" width="24" height="20" rx="8" fill="#202225"/>')
add('<rect x="160" y="1338" width="36" height="28" rx="2" fill="#1a1a1a"/>')
T(178, 1356, "4056", 8, "#9aa0a6", 700, "middle")
add('<rect x="214" y="1344" width="18" height="14" rx="1.5" fill="#1a1a1a"/><rect x="214" y="1372" width="22" height="14" rx="1.5" fill="#1a1a1a"/>')
T(226, 1398, "DW01 · 8205", 7, "#cfe0ff", 600, "middle")
add('<rect x="132" y="1310" width="9" height="6" fill="#ff4d4d"/><rect x="146" y="1310" width="9" height="6" fill="#4d9dff"/>')
T(116, 1414, "IN+ IN− (không dùng)", 7.5, "#a9c3ec", 600)
TP = {"OUT+": 1312, "B+": 1346, "B−": 1374, "OUT−": 1408}
for nm, y in TP.items():
    add(f'<circle cx="297" cy="{y}" r="8" fill="url(#solder)" stroke="#7d848b"/><circle cx="297" cy="{y}" r="3" fill="#555"/>')
    T(284, y + 4, nm, 9.5, "#ffffff", 800, "end")
T(200, 1290, "Mạch sạc TP4056 có bảo vệ", 13, "#141922", 800, "middle")
# cap sac
add('<path d="M66,1360 C30,1360 28,1420 28,1480 L28,1600" fill="none" stroke="#151515" stroke-width="14"/>'
    '<path d="M66,1360 C30,1360 28,1420 28,1480 L28,1600" fill="none" stroke="#3a3a3a" stroke-width="11"/>')
add('<rect x="58" y="1346" width="18" height="28" rx="3" fill="url(#plug)"/>')
T(46, 1500, "cáp sạc USB-C 5 V", 12, "#1d2330", 800)
T(46, 1517, "(cắm vào mạch sạc,", 11, "#4c5566")
T(46, 1533, "không phải ESP32)", 11, "#4c5566")

# de pin 18650 dung doc: + o tren, - (lo xo) o duoi
add('<g filter="url(#sh)"><rect x="380" y="1210" width="90" height="330" rx="8" fill="#1b1b1b" stroke="#000"/></g>')
add('<rect x="391" y="1232" width="68" height="286" rx="14" fill="url(#cell)"/>')
add('<rect x="410" y="1222" width="30" height="12" rx="3" fill="url(#metal)"/>')
for k in range(5):
    add(f'<path d="M402,{1520 + k*3} l46,0" stroke="#c8ccd0" stroke-width="1.6"/>')
T(425, 1375, "18650  3,7 V", 13, "#eafff1", 800, "middle", extra='transform="rotate(-90 425 1375)"')
T(425, 1252, "+", 16, "#eafff1", 900, "middle")
T(425, 1505, "−", 18, "#eafff1", 900, "middle")
T(482, 1530, "Đế pin", 12, "#1d2330", 800)

# cong tac gat 3 chan (nhin ngang, giong anh)
SWX = (535, 560, 585)
add('<g filter="url(#shs)"><rect x="515" y="1092" width="90" height="34" rx="2" fill="url(#metal)" stroke="#6f767d"/></g>')
add('<rect x="566" y="1074" width="22" height="20" rx="2" fill="#222"/>')
for x in SWX:
    add(f'<rect x="{x-2.5}" y="1126" width="5" height="20" fill="#cfd3d7" stroke="#8d949b" stroke-width=".5"/>')
T(560, 1066, "BẬT (gạt sang phải)", 11, "#2b8a3e", 800, "middle")
T(535, 1121, "trái", 8.5, "#6a7383", 700, "middle")
T(560, 1121, "giữa", 8.5, "#141922", 800, "middle")
T(585, 1121, "phải", 8.5, "#141922", 800, "middle")
T(618, 1112, "Công tắc 3 chân", 13, "#141922", 800)
T(618, 1129, "chân trái để trống", 11, "#6a7383")

# MT3608 boost (ban khong boost: chi con 1 moi noi 3 day o cho VIN+ cu)
MT = {"VIN+": (713, 1303), "VIN−": (713, 1377), "VOUT+": (907, 1303), "VOUT−": (907, 1377)}
if NB:
    add('<rect x="740" y="1428" width="250" height="132" rx="8" fill="none" stroke="#868e96" '
        'stroke-width="1.6" stroke-dasharray="7 5"/>')
    for i, t in enumerate(("Sau này mua được MT3608:", "• Bỏ dây mối nối → cột 48.",
                           "• Mối nối → VIN+, VOUT+ → cột 48,", "   VIN− và VOUT− → thanh − dưới.",
                           "• Chỉnh 5,1–5,2 V trước khi nối.")):
        T(756, 1452 + i * 22, t, 12 if i else 12.5, "#3b4352" if i else "#141922", 600 if i else 800)
else:
    add('<g filter="url(#sh)"><rect x="700" y="1290" width="220" height="100" rx="5" fill="url(#pcbBlue)" stroke="#0d3878"/></g>')
    add('<rect x="770" y="1310" width="44" height="44" rx="4" fill="#4a4f55" stroke="#2a2e32"/>')
    T(792, 1337, "22", 12, "#c8ccd0", 800, "middle")
    add('<rect x="826" y="1318" width="40" height="28" rx="2" fill="#2b6fd6" stroke="#174a99"/><circle cx="858" cy="1332" r="7" fill="url(#gold)" stroke="#8a6a1e"/>'
        '<path d="M853,1332 l10,0" stroke="#6b4f10" stroke-width="2"/>')
    for nm, (x, y) in MT.items():
        add(f'<circle cx="{x}" cy="{y}" r="8" fill="url(#solder)" stroke="#7d848b"/><circle cx="{x}" cy="{y}" r="3" fill="#555"/>')
        T(x + (13 if x < 800 else -13), y + 4, nm, 9.5, "#ffffff", 800, "start" if x < 800 else "end")
    T(810, 1410, "Boost MT3608 · vặn vít xanh tới 5,1–5,2 V", 13, "#141922", 800, "middle")

# ================================================================== GP2Y1014AU0F
GX0, GY0, GX1, GY1 = 1330, 1112, 1640, 1330
add(f'<g filter="url(#sh)"><rect x="{GX0}" y="{GY0}" width="{GX1-GX0}" height="{GY1-GY0}" rx="6" fill="url(#gp2y)" '
    'stroke="#7c848c" stroke-width="1.2"/></g>')
add(f'<circle cx="{GX0+170}" cy="{GY0+120}" r="38" fill="#141518" stroke="#5d646b" stroke-width="3"/>')
for hx, hy, hr in ((GX0+120, GY0+40, 11), (GX0+190, GY0+38, 11), (GX0+240, GY0+92, 8),
                   (GX0+246, GY0+130, 8), (GX0+232, GY0+168, 8), (GX0+270, GY0+170, 8), (GX0+290, GY0+70, 7)):
    add(f'<circle cx="{hx}" cy="{hy}" r="{hr}" fill="#1c1e21" stroke="#6d747b" stroke-width="1.5"/>')
add(f'<circle cx="{GX1-26}" cy="{GY0+120}" r="11" fill="url(#solder)" stroke="#6f767d"/>'
    f'<circle cx="{GX0+22}" cy="{GY0+150}" r="11" fill="url(#solder)" stroke="#6f767d"/>')
T(GX0 + 150, GY1 - 16, "GP2Y1014AU0F (Sharp)", 13, "#3b4352", 800, "middle")
# dau noi + 6 day cap
add(f'<rect x="1346" y="1100" width="110" height="30" rx="3" fill="#f3efe6" stroke="#b9b2a2"/>')
SRC = [(1360 + k * 16, 1112) for k in range(6)]
TGT = [hp(52, "a"), hp(55, "B-"), hp(56, "a"), hp(57, "B-"), hp(58, "a"), hp(60, "B+")]
for k, ((num, nm, col), s, t) in enumerate(zip(CABLE, SRC, TGT)):
    wire([s, (s[0], 1086), (t[0], 1040), t], col, w=5, start="none")
    T(s[0], 1146, num, 10, "#3b4352", 800, "middle")

# ================================================================== DAY NOI
# khoi nguon (han)
wire([(425, 1206), (425, 1186), (350, 1186), (350, TP["B+"]), (297, TP["B+"])], "#e03131", w=5,
     start="solder", end="solder", r=10)
wire([(425, 1544), (425, 1566), (350, 1566), (350, TP["B−"]), (297, TP["B−"])], C["gnd"], w=5,
     start="solder", end="solder", r=10)
wire([(297, TP["OUT+"]), (330, TP["OUT+"]), (330, 1170), (SWX[1], 1170), (SWX[1], 1146)], C["vbat"], w=5.5,
     start="solder", end="solder", r=12)
JN = MT["VIN+"]   # ban khong boost: moi noi 3 day (cong tac -> thanh + duoi, j44)
wire([(SWX[2], 1146), (SWX[2], 1186), (660, 1186), (660, JN[1]), JN], C["vbat"], w=5.5,
     start="solder", end="none" if NB else "solder", r=12)
if NB:
    wire([(297, TP["OUT−"]), (330, TP["OUT−"]), (330, 1592), (640, 1592), (640, 1377), (colx(51), 1377),
          hp(51, "B-")], C["gnd"], w=5.5, start="solder", r=12)
else:
    wire([(297, TP["OUT−"]), (330, TP["OUT−"]), (330, 1592), (640, 1592), (640, MT["VIN−"][1]), MT["VIN−"]],
         C["gnd"], w=5.5, start="solder", end="solder", r=12)
# VBAT (sau cong tac) -> j44 (do ap pin)
wire([JN, (713, 1256), (880, 1256), (880, 478), (colx(44), 478), hp(44, "j")], C["vbat"],
     start="none" if NB else "solder")
# nguon va GND len thanh nguon duoi
if NB:
    wire([JN, (colx(48), 1303), hp(48, "B+")], C["vbat"], start="none")
else:
    wire([MT["VOUT+"], (colx(48), 1303), hp(48, "B+")], C["v5"], start="solder")
    wire([MT["VOUT−"], (colx(51), 1377), hp(51, "B-")], C["gnd"], start="solder")
# ESP32 -> breadboard
wire([j1("5V"), (j1("5V")[0], 124), (colx(62), 124), hp(62, "e")], RAIL)
wire([j1("17"), (j1("17")[0], 142), (colx(55), 142), hp(55, "j")], C["g17"])
wire([j1("7"), (j1("7")[0], 160), (colx(58), 160), hp(58, "j")], C["g7"])
wire([j3("1"), (j3("1")[0], 462), (colx(47), 462), hp(47, "j")], C["g1"])

draw_wires()

# moi noi 3 day (ong co nhiet) - ban khong boost
if NB:
    add('<g filter="url(#shs)"><rect x="687" y="1289" width="52" height="28" rx="9" fill="#1d1f22" '
        'stroke="#000" stroke-width=".8"/></g>')
    add('<rect x="694" y="1293" width="38" height="5" rx="2.5" fill="#fff" opacity=".2"/>')
    T(713, 1340, "Mối nối 3 dây", 12.5, "#141922", 800, "middle")
    T(713, 1357, "(hàn, bọc co nhiệt)", 11, "#4c5566", 600, "middle")

# ---- nhan day
tag(860, 124, "Pin → chân 5V ESP32 (nối thẳng)" if NB else "5V → chân 5V ESP32 (sau diode)", RAIL)
tag(1010, 142, "GPIO17 · xung LED", C["g17"])
tag(1215, 160, "GPIO7 · Vo (ADC)", C["g7"])
tag(800, 462, "GPIO1 · đo áp pin", C["g1"])
tag(880, 860, "VBAT (sau công tắc)", C["vbat"], -90)
if NB:
    tag(1060, 1303, "VBAT 3,0–4,2 V", C["vbat"])
    tag(1080, 1377, "OUT− → GND", C["gnd"])
    tag(470, 1592, "OUT−", C["gnd"], size=9.5)
else:
    tag(1060, 1303, "VOUT+ 5,1 V", C["v5"])
    tag(1080, 1377, "VOUT− GND", C["gnd"])
    tag(470, 1592, "OUT− → VIN−", C["gnd"], size=9.5)
tag(470, 1170, "OUT+", C["vbat"], size=9.5)

# ---- nhan linh kien
label(colx(45.5), ROW["h"] - 16, "100k")
label(colx(48.5), ROW["g"] + 16, "100k")
label(colx(50.5), ROW["c"] + 17, "150Ω")
label(colx(55) + 22, 760, "1k")
label(colx(56) - 21, 900, "10k")
label(colx(58) + 22, 760, "10k")
label(colx(59.5), ROW["h"] - 16, "10k")
label(colx(61) - 25, ROW["T-"] + 26, "10k")
label(colx(62) + 17, 940, "dây thẳng" if NB else "1N5819", size=8.5, rot=-90)
T(1176, 1062, "← cột 1–41 giữ nguyên", 12, "#5a6372", 600, "end")
for y, t, c in ((ROW["T+"], "+ 3V3 (cũ)", "#e03a3a"), (ROW["T-"], "− GND", "#2f6fd6"),
                (ROW["B+"], "+ PIN MỚI" if NB else "+ 5V MỚI", C["vbat"] if NB else "#e8590c"), (ROW["B-"], "− GND", "#2f6fd6")):
    T(BBX1 + 8, y + 4, t, 11.5, c, 800)
T(BBX1 + 8, ROW["T+"] + 17, "cấm nối pin" if NB else "cấm cắm 5V", 10, "#c92a2a", 700)
T(BBX1 + 8, ROW["B+"] + 17, "3,0–4,2 V" if NB else "dán nhãn 5V", 10, C["vbat"] if NB else "#e8590c", 700)

# ================================================================== INSET: 3 o trai giua
def box(x, y, w, h, title):
    add(f'<g filter="url(#shs)"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#fff" stroke="#d6dae1"/></g>')
    T(x + 16, y + 26, title, 14.5, "#151a24", 800)


# (1) cong tac
box(40, 495, 400, 276, "Công tắc gạt 3 chân hoạt động thế nào")
for k, (on, ox) in enumerate(((False, 70), (True, 250))):
    add(f'<rect x="{ox}" y="560" width="130" height="44" rx="3" fill="url(#metal)" stroke="#6f767d"/>')
    kx = ox + 82 if on else ox + 22
    add(f'<rect x="{kx}" y="536" width="26" height="26" rx="3" fill="#222"/>')
    px = (ox + 25, ox + 65, ox + 105)
    for x in px:
        add(f'<rect x="{x-3}" y="604" width="6" height="26" fill="#cfd3d7" stroke="#8d949b" stroke-width=".5"/>')
    a, b = (px[1], px[2]) if on else (px[0], px[1])
    add(f'<path d="M{a},592 L{b},592" stroke="{"#2b8a3e" if on else "#adb5bd"}" stroke-width="5" stroke-linecap="round"/>')
    T(ox + 65, 650, "BẬT: giữa ↔ phải thông" if on else "TẮT: giữa ↔ trái thông", 11, "#2b8a3e" if on else "#868e96", 800, "middle")
T(56, 682, "• Chân GIỮA → OUT+ mạch sạc · chân PHẢI → mối nối 3 dây." if NB else
  "• Chân GIỮA → OUT+ mạch sạc · chân PHẢI → VIN+ MT3608.", 11.5, "#3b4352")
T(56, 700, "• Chân trái bỏ trống → gạt sang trái là cắt nguồn.", 11.5, "#3b4352")
T(56, 718, "• Không chắc chiều: đo thông mạch giữa ↔ phải, kêu = BẬT.", 11.5, "#3b4352")
T(56, 736, "• Loại gạt mini chịu ~0,5 A: tạm được. Nếu nóng hoặc ESP", 11.5, "#3b4352")
T(56, 754, "   reset khi phát WiFi → đổi sang công tắc bập bênh.", 11.5, "#3b4352")

# (2) S8050
box(452, 495, 398, 276, "Transistor NPN S8050 (TO-92)")
sx0 = 520
add(f'<path d="M{sx0},540 L{sx0+90},540 L{sx0+90},600 Q{sx0+45},614 {sx0},600 Z" fill="url(#to92)" stroke="#000"/>')
T(sx0 + 45, 566, "S8050", 13, "#e6e6e6", 800, "middle")
T(sx0 + 45, 584, "D331", 9, "#9a9a9a", 700, "middle")
for k, nm in enumerate("EBC"):
    x = sx0 + 18 + k * 27
    add(f'<rect x="{x-2.5}" y="606" width="5" height="44" fill="#cfd3d7" stroke="#8d949b" stroke-width=".5"/>')
    T(x, 668, nm, 13, "#141922", 900, "middle")
T(sx0 + 45, 690, "mặt phẳng có chữ quay về phía bạn", 10.5, "#6a7383", 600, "middle")
for i, t in enumerate(("E → GND (thanh −)", "B → 1 kΩ → GPIO17", "C → chân 3 (LED) GP2Y",
                       "    + 10 kΩ lên thanh + dưới" if NB else "    + 10 kΩ kéo lên 5 V",
                       "GPIO17 = HIGH → LED sáng")):
    T(650, 556 + i * 20, t, 11.5, "#3b4352", 600 if i < 4 else 800)
T(468, 728, "Thay được: S9013, 2N2222, 2N3904 (E-B-C như S8050);", 11.5, "#3b4352")
T(468, 748, "C1815 là E-C-B, BC547 là C-B-E → cắm sao cho E c54, B c55, C c56.", 11.5, "#3b4352")

# (3) cap GP2Y
box(40, 786, 810, 262, "Cáp 6 sợi của GP2Y1014 (thứ tự trong ảnh của bạn)")
for k, (num, nm, col) in enumerate(CABLE):
    x = 80 + k * 128
    add(f'<rect x="{x-22}" y="826" width="44" height="18" rx="3" fill="#f3efe6" stroke="#b9b2a2"/>')
    add(f'<path d="M{x},844 L{x},894" stroke="{mix(col, .45)}" stroke-width="9" stroke-linecap="round"/>'
        f'<path d="M{x},844 L{x},894" stroke="{col}" stroke-width="7" stroke-linecap="round"/>')
    T(x, 916, f"{num} · {nm}", 12.5, "#141922", 800, "middle")
DEST = ["a52 (150 Ω + tụ)", "thanh − dưới", "a56 (C của S8050)", "thanh − dưới", "a58 (chia áp → GPIO7)",
        "thanh + dưới (pin)" if NB else "thanh + dưới (5V)"]
for k, d in enumerate(DEST):
    T(80 + k * 128, 934, d, 10.5, "#4c5566", 600, "middle")
T(56, 966, "• Dây đỏ ở mép = chân 6 (Vcc), đếm vào trong: đen 5, vàng 4, xanh lá 3, xanh dương 2, trắng 1.", 11.5, "#3b4352")
T(56, 985, "• Màu cáp không theo chuẩn: trước khi cấp điện, kiểm tra theo mục 4.5 của tài liệu (đồng hồ thông mạch).", 11.5, "#3b4352")
T(56, 1004, "• Cắt đầu JST còn lại, tuốt 5 mm, tráng thiếc hoặc hàn chân đực rồi bọc co nhiệt. Không nhét chân dupont vào đầu JST.", 11.5, "#3b4352")
T(56, 1023, "• Vo tối đa ~3,7 V → cầu chia 10k / (10k+10k) còn ~2,5 V vào GPIO7. Không cắm Vo thẳng vào ESP32.", 11.5, "#3b4352")

# ================================================================== PANEL PHAI
PX, PY0, PW = 1800, 110, 790
add(f'<g filter="url(#sh)"><rect x="{PX}" y="{PY0}" width="{PW}" height="1500" rx="14" fill="#ffffff" stroke="#d6dae1"/></g>')
T(PX + 26, PY0 + 42, "Thứ tự nối (lỗ ghi theo hình)", 22, "#141922", 800)
T(PX + 26, PY0 + 66, "Làm khi đã rút USB khỏi ESP32 và công tắc đang TẮT. Cột chỉ là ví dụ: chỗ nào bị chiếm thì",
  12, "#6a7383")
T(PX + 26, PY0 + 83, "dịch sang chỗ trống, giữ nguyên cách nối. \"a52\" = hàng a, cột 52.", 12, "#6a7383")
T(PX + 26, PY0 + 100, "Dây tới ESP32: cắm vào lỗ trống CÙNG CỘT với chân đó trên breadboard (như các dây đang có).", 12, "#6a7383")

STEPS = [
    ("1", "Khối nguồn (hàn dây, chưa cắm vào breadboard)", "#c92a2a", [
        "Đo cực pin trước. Dây đỏ đế pin → B+, dây đen → B− của TP4056.",
        "OUT+ → chân GIỮA công tắc. Chân PHẢI công tắc → VIN+ của MT3608.",
        "OUT− → VIN− của MT3608. (B− chỉ nối với pin, không nối GND nào khác.)",
        "Gạt BẬT, đo VOUT+ / VOUT−, vặn vít MT3608 tới 5,1–5,2 V. Gạt TẮT.",
    ]),
    ("2", "Đưa 5 V và GND lên breadboard", "#e8590c", [
        "VOUT+ → thanh + DƯỚI (cột 48). VOUT− → thanh − dưới (cột 51).",
        "Nối GND với mạch cũ: dây cứng a50 → thanh − dưới, e50 → f50, j50 → thanh − trên.",
        "Diode 1N5819: đầu KHÔNG vạch vào thanh + dưới (cột 62), đầu CÓ vạch vào a62.",
        "Dây e62 → chân 5V của ESP32 (hàng trên, cạnh chân G, phía cổng USB).",
    ]),
    ("3", "Đo áp pin → GPIO1", "#13b3c6", [
        "Hàn thêm 1 dây ở VIN+ MT3608 (điểm sau công tắc) → j44.",
        "100 kΩ (vạch vàng): h44–h47. 100 kΩ: g47–g50. Dây j47 → GPIO1 (hàng dưới ESP).",
    ]),
    ("4", "Mạch LED của GP2Y1014", "#8e44d6", [
        "Dây cứng a49 → thanh + dưới (cột 49 thành 5 V).",
        "150 Ω (thân xanh): c49–c52. Tụ 220 µF: chân dài (+) d52, chân ngắn (−, sọc) d50.",
        "S8050: E c54 · B c55 · C c56. Dây cứng a54 → thanh − dưới.",
        "1 kΩ (vạch đỏ): e55–f55, vắt qua rãnh. Dây j55 → GPIO17 (hàng trên ESP).",
        "10 kΩ (vạch cam): b56 → thanh + dưới (cột 57).",
    ]),
    ("5", "Ngõ ra Vo → GPIO7", "#8e44d6", [
        "10 kΩ: e58–f58 (vắt qua rãnh). 10 kΩ: h58–h61. 10 kΩ: j61 → thanh − trên.",
        "Dây j58 → GPIO7 (hàng trên ESP).",
    ]),
    ("6", "Cáp cảm biến", "#1f9d55", [
        "Trắng a52 · xanh dương thanh − (55) · xanh lá a56 · vàng thanh − (57) · đen a58 · đỏ thanh + (60).",
    ]),
]
if NB:
    STEPS[0:3] = [
        ("1", "Khối nguồn (hàn dây, chưa cắm vào breadboard)", "#c92a2a", [
            "Đo cực pin trước. Dây đỏ đế pin → B+, dây đen → B− của TP4056.",
            "OUT+ → chân GIỮA công tắc. Chân PHẢI công tắc → mối nối 3 dây.",
            "Từ mối nối: 1 dây → thanh + DƯỚI (cột 48), 1 dây → j44 (đo pin).",
            "OUT− → thanh − dưới (cột 51). B− chỉ nối với pin, không nối GND nào khác.",
        ]),
        ("2", "GND chung và nguồn cho ESP32", "#c92a2a", [
            "Nối GND với mạch cũ: dây cứng a50 → thanh − dưới, e50 → f50, j50 → thanh − trên.",
            "Dây cứng thanh + dưới (cột 62) → a62, thay chỗ diode. Dây e62 → chân 5V ESP32.",
            "Chân 5V nhận thẳng áp pin 3,0–4,2 V, IC ổn áp trên board hạ xuống 3,3 V.",
        ]),
        ("3", "Đo áp pin → GPIO1", "#13b3c6", [
            "100 kΩ (vạch vàng): h44–h47. 100 kΩ: g47–g50. Dây j47 → GPIO1 (hàng dưới ESP).",
        ]),
    ]
    STEPS[3][3][0] = "Dây cứng a49 → thanh + dưới (cột 49 thành cột nguồn pin)."
y = PY0 + 134
for num, ttl, col, lines in STEPS:
    add(f'<circle cx="{PX+40}" cy="{y-5}" r="13" fill="{col}"/>')
    T(PX + 40, y, num, 13, "#fff", 900, "middle")
    T(PX + 62, y, ttl, 15, "#141922", 800)
    y += 23
    for ln in lines:
        T(PX + 62, y, "• " + ln, 12.5, "#2c3342")
        y += 20
    y += 12

y += 4
add(f'<rect x="{PX+20}" y="{y-20}" width="{PW-40}" height="146" rx="8" fill="#fff4e6" stroke="#ffc078"/>')
T(PX + 36, y + 2, "Đo bằng đồng hồ trước khi bật công tắc" if NB else
  "Đo bằng đồng hồ trước khi cắm USB / bật công tắc", 14.5, "#7a3e00", 800)
CHK = [
    "Thanh + dưới ↔ thanh − dưới: không gần 0 Ω (tụ đang nạp nên số tăng dần là bình thường).",
    "Thanh + trên vẫn là 3,3 V, thanh + dưới là 5 V: không có dây nào nối hai thanh + với nhau.",
    "Bật công tắc (chưa cắm USB): thanh + dưới 5,1–5,2 V · chân 5V ESP ≈ 4,8 V · ESP khởi động.",
    "j47 ≈ ½ áp pin (1,5–2,1 V) · j58 dưới 3,0 V · c56 gần 5 V (LED đang tắt).",
    "Muốn nạp code: cắm USB vào ESP lúc nào cũng được, diode 1N5819 chặn dòng ngược.",
]
if NB:
    CHK = [
        "Thanh + dưới ↔ thanh − dưới: không gần 0 Ω (tụ đang nạp nên số tăng dần là bình thường).",
        "Thanh + trên (3,3 V) và thanh + dưới (pin) không có dây nào nối với nhau.",
        "Bật công tắc (chưa cắm USB): thanh + dưới = áp pin · chân 3V3 ESP ≥ 3,1 V · ESP khởi động.",
        "j47 ≈ ½ áp pin (1,5–2,1 V) · j58 dưới 2,8 V · c56 ≈ áp pin (LED đang tắt).",
        "Cắm USB vào ESP32 (nạp code) → LUÔN gạt công tắc TẮT trước. Không có diode chặn.",
    ]
for i, t in enumerate(CHK):
    warn = NB and i == len(CHK) - 1
    T(PX + 36, y + 24 + i * 22, "• " + t, 12, "#c92a2a" if warn else "#5c3a12", 800 if warn else 400)
y += 150

y += 18
add(f'<rect x="{PX+20}" y="{y-20}" width="{PW-40}" height="168" rx="8" fill="#f3f0ff" stroke="#b197fc"/>')
T(PX + 36, y + 2, "Thiếu MT3608, 1N5819, S8050 thì sao?" if NB else "Chưa có S8050 thì sao?",
  14.5, "#3b1f7a", 800)
S80 = [
    "Quan trọng, nên đi mua (rẻ, mua 2–3 con). Chân LED của GP2Y phải bị kéo xuống GND đúng",
    "0,32 ms mỗi 10 ms, rồi được thả hẳn lên 5 V. Mức HIGH 3,3 V của ESP không tắt hẳn được LED,",
    "nên nối thẳng GPIO17 vào chân 3 sẽ cho số đo sai.",
    "Trong lúc chờ: làm hết bước 1–3 và 5–6, chừa trống c54–c56; mạch cũ vẫn chạy bình thường.",
    "Có NPN khác cũng được: S9013, 2N2222, 2N3904, C1815, BC547 (xem ô S8050 bên trái).",
]
if NB:
    S80 = [
        "MT3608: ESP32 vẫn chạy bằng pin tới khi pin còn khoảng 3,4–3,5 V. GP2Y cần 4,5–5,5 V mà",
        "chỉ nhận 3,0–4,2 V: vẫn ra số, nhưng thấp hơn thật và trôi theo pin → chỉ dùng để thử.",
        "1N5819: không cần, chỉ phải nhớ gạt công tắc TẮT trước khi cắm USB vào ESP32.",
        "S8050: làm hết các bước khác, chừa trống c54–c56. Nối thẳng GPIO17 vào chân 3 sẽ đo sai.",
        "Nên mua: MT3608 (đo bụi đúng) và S8050 (hoặc S9013, 2N2222, 2N3904, C1815, BC547).",
    ]
for i, t in enumerate(S80):
    T(PX + 36, y + 24 + i * 21, t, 12, "#35225f")
y += 172

y += 18
T(PX + 26, y, "Linh kiện của bạn", 15, "#141922", 800)
y += 24
PARTS = [
    ("resC", ["n", "k", "y", "au"], "Túi vạch VÀNG = 100 kΩ (2 con: đo pin)"),
    ("resC", ["n", "k", "o", "au"], "Túi vạch CAM = 10 kΩ (4 con: kéo lên + chia áp Vo)"),
    ("resC", ["n", "k", "r", "au"], "Túi vạch ĐỎ = 1 kΩ (1 con: chân B S8050)"),
    ("resB", ["n", "g", "k", "k", "n"], "Con thân xanh = 150 Ω kèm cảm biến (chân 1 V-LED)"),
]
for grad, bands, txt in PARTS:
    resistor((PX + 34, y - 4), (PX + 104, y - 4), bands, metal=(grad == "resB"), body=46)
    T(PX + 120, y, txt, 12.5, "#2c3342")
    y += 24
T(PX + 34, y + 2, "Màu vạch đọc từ ảnh, có thể lệch: đo lại bằng đồng hồ thang Ω trước khi cắm.", 11.5, "#6a7383")
y += 30
T(PX + 26, y, "Firmware", 15, "#141922", 800)
y += 22
for t in ("Code hiện tại chưa dùng GPIO1, GPIO7, GPIO17: nối xong mạch cũ vẫn chạy như trước,",
          "nhưng chưa hiện % pin và bụi PM2.5. Cần thêm code đọc 2 phần này (mục 7 của tài liệu)."):
    T(PX + 26, y, t, 12, "#3b4352")
    y += 19

# ky hieu
y += 14
lx = PX + 30
add(f'<line x1="{lx}" y1="{y}" x2="{lx+50}" y2="{y}" stroke="{mix(C["g7"], .45)}" stroke-width="8.7" stroke-linecap="round"/>'
    f'<line x1="{lx}" y1="{y}" x2="{lx+50}" y2="{y}" stroke="{C["g7"]}" stroke-width="6.5" stroke-linecap="round"/>')
housing((lx + 70, y), (-1, 0))
T(lx + 92, y + 4, "dây dupont", 12, "#3b4352")
jumper((lx + 200, y), (lx + 250, y), C["gnd"])
T(lx + 262, y + 4, "dây cứng ngắn", 12, "#3b4352")
add(f'<line x1="{lx+390}" y1="{y}" x2="{lx+440}" y2="{y}" stroke="{C["vbat"]}" stroke-width="5.5" stroke-linecap="round"/>'
    f'<circle cx="{lx+440}" cy="{y}" r="6.2" fill="url(#solder)" stroke="#7d848b"/>')
T(lx + 456, y + 4, "dây hàn vào lỗ hàn", 12, "#3b4352")

# so do khoi nguon
y += 44
T(PX + 26, y, "Đường đi của nguồn", 15, "#141922", 800)
y += 18
CHAIN = [("Pin 18650", "3,0–4,2 V", "#2b8a3e"), ("TP4056", "sạc + bảo vệ", "#1c7ed6"),
         ("Công tắc", "giữa → phải", "#495057"), ("MT3608", "lên 5,1 V", "#1c7ed6"),
         ("Thanh + dưới", "5 V", "#e8590c")]
if NB:
    CHAIN[3:] = [("Mối nối", "nhánh → j44", "#495057"), ("Thanh + dưới", "3,0–4,2 V", "#c92a2a")]
bw, gap = 126, 30
for i, (a, b, col) in enumerate(CHAIN):
    x = PX + 26 + i * (bw + gap)
    add(f'<rect x="{x}" y="{y}" width="{bw}" height="46" rx="8" fill="{mix(col, .88, (255, 255, 255))}" stroke="{col}" stroke-width="1.4"/>')
    T(x + bw / 2, y + 20, a, 12.5, "#141922", 800, "middle")
    T(x + bw / 2, y + 37, b, 11, "#4c5566", 600, "middle")
    if i < len(CHAIN) - 1:
        ax = x + bw + 4
        add(f'<path d="M{ax},{y+23} l{gap-10},0" stroke="#868e96" stroke-width="2"/>'
            f'<path d="M{ax+gap-10},{y+18} l7,5 l-7,5 z" fill="#868e96"/>')
bx = PX + 26 + 4 * (bw + gap) + bw / 2
add(f'<path d="M{bx},{y+46} L{bx},{y+70} M{bx-250},{y+70} L{bx},{y+70} M{bx-250},{y+70} L{bx-250},{y+84} '
    f'M{bx},{y+70} L{bx},{y+84}" stroke="#868e96" stroke-width="2" fill="none"/>')
T(bx - 250, y + 100, "dây thẳng → chân 5V ESP32" if NB else "1N5819 → chân 5V ESP32 (≈ 4,8 V)",
  12, "#2c3342", 700, "middle")
T(bx, y + 100, "Vcc + V-LED GP2Y1014", 12, "#2c3342", 700, "end")
T(PX + 26, y + 124, "GND chung: OUT− · thanh − dưới · thanh − trên · chân G ESP32" if NB else
  "GND chung: OUT− · VIN−/VOUT− MT3608 · thanh − dưới · thanh − trên · chân G ESP32", 11.5, "#4c5566", 600)
T(1000, 1626, "Hình minh hoạ, tỉ lệ gần đúng. Kiểm tra chữ in trên từng module trước khi hàn.",
  11, "#8a93a3")

add("</svg>")

svg = "\n".join(o)
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, f"so_do_noi_pin_pm25{SUF}.svg"), "w", encoding="utf-8") as f:
    f.write(svg)
with open(os.path.join(OUT, f"_render_pm25{SUF}.html"), "w", encoding="utf-8") as f:
    f.write('<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;padding:0;'
            f'background:#fff}}svg{{display:block}}</style></head><body>{svg}</body></html>')
print("ok", len(svg))
