"""ZVER L8 hardware rev 2 (DriftAnalyser v2 board) customer datasheet (RU) -> datasheet.html, PDF, page PNGs.

Connector pins from PCB/v2/gen/model.py, positions from PCB/v2/gen/placement.py,
enclosure sizes from enclosure/enclosure.py. Page frame, CSS and diagram helpers are
taken from the v3 generator so both documents look the same.
Run with the enclosure venv (needs cadquery for the enclosure import):
    enclosure/.venv/bin/python PCB/v2/docs/datasheet/gen_datasheet.py
"""
import base64
import importlib.util
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
V2 = os.path.join(ROOT, "PCB", "v2")
sys.path.insert(0, V2)
sys.path.insert(0, os.path.join(ROOT, "enclosure"))
import enclosure as E  # noqa: E402
from gen import model as M, placement as P  # noqa: E402

# the v3 generator imports its own `gen` package: drop ours before loading it
for name in [m for m in sys.modules if m == "gen" or m.startswith("gen.")]:
    del sys.modules[name]
sys.path.remove(V2)
spec = importlib.util.spec_from_file_location(
    "l8_v3_datasheet", os.path.join(ROOT, "PCB", "v3", "docs", "datasheet", "gen_datasheet.py"))
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)

DOC = "ZVER-L8-TD-002"
REV = "rev 0.1"
DATE = "2026-12-21"
STATUS = "предварительная · плата v2 · ПО ветки v2"
HTML = os.path.join(HERE, "datasheet.html")
PDF = os.path.join(ROOT, "docs", "client", "ZVER_L8_v2_client.pdf")
INK, ACC, RED = B.INK, B.ACC, B.RED
GC, HATCH, chip, fmt = B.GC, B.HATCH, B.chip, B.fmt

# ------------------------------------------------------------------ pins, checked against the model
PINS = {p.ref: p.pins for p in M.PARTS}
assert PINS["J1"] == {"1": "GND", "2": "VBAT"}
assert PINS["J6"] == {"1": "CANH", "2": "CANL", "3": "K_LINE", "4": "GND"}
for i in range(1, 7):
    assert PINS[f"J{10 + i}"] == {"1": "12V_LED", "2": f"LED{i}_DATA", "3": "GND"}
VH, XH, XT = 3.96, 2.5, 7.2  # connector pitches, mm
STRIP_PINS = (("p12", "+12V"), ("data", "DATA"), ("gled", "GND"))
OBD_PINS = (("can", "CAN High"), ("can", "CAN Low"), ("kline", "K-line"), ("gsig", "GND"))

# enclosure outline in board coordinates (x right, y down, origin = board top-left corner)
OX0, OX1 = E.IN_X0 - E.WALL, E.IN_X1 + E.WALL
OY0, OY1 = E.IN_Y0 - E.WALL, E.IN_Y1 + E.WALL
CX, CY = (OX0 + OX1) / 2, (OY0 + OY1) / 2
EAR_HX = (CX - E.OUT_W / 2 - E.EAR_L / 2 - 1.0, CX + E.OUT_W / 2 + E.EAR_L / 2 + 1.0)
HEIGHT = E.BASE_H + E.LID_T
PLUG_TOP = E.Z_BOARD_TOP + 17.0  # mated JST VH plug above the unit bottom (enclosure.py, COMP_H note)
SLOT = (P._strip_x(1) + VH - 8.0, P._strip_x(6) + VH + 8.0)  # lid wire slot over the strip connectors
OBD_X = P.PLACE["J6"][0]
OBD_NOTCH = (OBD_X + 3.75 - 7.5, OBD_X + 3.75 + 7.5, OY1 - 14.0)
XT_X = (P.PLACE["J1"][0] - XT, P.PLACE["J1"][0])  # pad 2 (+), pad 1 (GND): the footprint is turned 180
USB_X = P.PLACE["J2"][0]


# ------------------------------------------------------------------ page 1: unit from above
def glyph(g, x, y, r, num=None):
    _, _, _, fill, tc, shape = GC[g]
    paint = f"url(#ht-{g})" if shape == "gnd" else fill
    if shape == "hex":
        R = r * 1.15
        pts = " ".join(f"{x + R * math.cos(math.radians(a)):.2f},{y + R * math.sin(math.radians(a)):.2f}"
                       for a in range(-90, 270, 60))
        s = f'<polygon points="{pts}" fill="{paint}" stroke="{INK}" stroke-width="0.16"/>'
    else:
        s = (f'<rect x="{x - r:.2f}" y="{y - r:.2f}" width="{2 * r:.2f}" height="{2 * r:.2f}" rx="0.25" '
             f'fill="{paint}" stroke="{INK}" stroke-width="0.16"/>')
    if num is not None:
        halo = f' stroke="{fill}" stroke-width="0.45" paint-order="stroke"' if shape == "gnd" else ""
        s += (f'<text x="{x}" y="{y + r * 0.47:.2f}" fill="{tc}"{halo} text-anchor="middle" '
              f'style="font:700 {r * 1.3:.2f}px &quot;IBM Plex Mono&quot;,Menlo,monospace">{num}</text>')
    return s


def hatch_defs():
    return "<defs>" + "".join(
        f'<pattern id="ht-{g}" width="0.9" height="0.9" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        f'<rect width="0.9" height="0.9" fill="{GC[g][3]}"/><rect width="0.35" height="0.9" fill="{HATCH[g]}"/></pattern>'
        for g in HATCH) + "</defs>"


def outline(o, cls="ol"):
    """enclosure body with ears, lid openings and connectors, board coordinates."""
    for hx, side in zip(EAR_HX, (-1, 1)):
        x0 = OX0 - E.EAR_L if side < 0 else OX1
        o.append(f'<rect class="{cls}" x="{x0}" y="{CY - E.EAR_W / 2}" width="{E.EAR_L}" height="{E.EAR_W}" rx="2"/>')
        o.append(f'<circle class="{cls}" cx="{hx}" cy="{CY}" r="{E.EAR_HOLE / 2}"/>')
    o.append(f'<rect class="{cls}" x="{OX0}" y="{OY0}" width="{OX1 - OX0}" height="{OY1 - OY0}" rx="{E.OUTER_R}"/>')
    # lid openings: strip wire slot, OBD notch, vents, button and indicator holes
    o.append(f'<rect class="cav" x="{SLOT[0]}" y="{OY0}" width="{SLOT[1] - SLOT[0]}" height="16"/>')
    o.append(f'<rect class="cav" x="{OBD_NOTCH[0]}" y="{OBD_NOTCH[2]}" width="15" height="{OY1 - OBD_NOTCH[2]}"/>')
    for x0, n, dx, y in ((86.0, 4, 5.0, 26.0), (44.0, 6, 5.5, 52.0)):
        for i in range(n):
            o.append(f'<rect class="vent" x="{x0 + i * dx - 1.2}" y="{y - 7}" width="2.4" height="14" rx="0.6"/>')
    for ref, d in (("SW1", 3.5), ("SW2", 3.5), ("D5", 2.0), ("D6", 2.0)):
        x, y, *_ = P.PLACE[ref]
        o.append(f'<circle class="vent" cx="{x}" cy="{y}" r="{d / 2}"/>')
    # XT60 and USB-C windows in the wall
    o.append(f'<rect class="cav" x="9.1" y="{OY1 - 9}" width="16.6" height="9"/>')
    o.append(f'<rect class="cav" x="{USB_X - 5.4}" y="{OY1 - 4}" width="10.8" height="4" rx="1"/>')


def svg_unit():
    o = [hatch_defs()]
    outline(o)
    ld = lambda pts: '<polyline class="ld" points="' + " ".join(f"{x:.2f},{y:.2f}" for x, y in pts) + '"/>'  # noqa: E731
    # strip connectors
    for i in range(1, 7):
        x = P._strip_x(i)
        o.append(f'<rect class="con" x="{x - 2.0}" y="1.7" width="{2 * VH + 4.0}" height="8.6" rx="0.5"/>')
        for k, (g, _) in enumerate(STRIP_PINS):
            o.append(glyph(g, x + k * VH, 6.0, 1.45, k + 1))
        cx = x + VH
        o.append(ld([(cx, 1.7), (cx, -8.5)]))
        o.append(f'<text class="fl" x="{cx}" y="-13.4" text-anchor="middle">ЛЕНТА {i}</text>'
                 f'<text class="fp" x="{cx}" y="-10.2" text-anchor="middle">LED{i}</text>')
    # power
    for x, g, sign in ((XT_X[0], "p12", "+"), (XT_X[1], "gsig", "−")):
        o.append(glyph(g, x, OY1 - 4.5, 2.1))
        o.append(f'<text x="{x}" y="{OY1 - 3.4}" text-anchor="middle" fill="#fff" '
                 f'style="font:700 3.4px &quot;IBM Plex Mono&quot;,Menlo,monospace">{sign}</text>')
    # OBD
    y6 = P.PLACE["J6"][1]
    o.append(f'<rect class="con" x="{OBD_X - 2.45}" y="{y6 - 2.35}" width="{3 * XH + 4.9}" height="5.75" rx="0.4"/>')
    for k, (g, _) in enumerate(OBD_PINS):
        o.append(glyph(g, OBD_X + k * XH, y6, 1.0, k + 1))
    # bottom labels
    YB = 92.0
    for cx, lx, name, sub in (((XT_X[0] + XT_X[1]) / 2, 14.0, "ПИТАНИЕ · XT60", "+ слева, − справа"),
                              (USB_X, USB_X, "USB-C", "прошивка, диагностика"),
                              (OBD_X + 1.5 * XH, 101.0, "OBD · JST XH", "1 CAN H · 2 CAN L · 3 K · 4 GND")):
        o.append(ld([(cx, OY1), (cx, 84.0), (lx, 84.0), (lx, YB - 4.6)]))
        o.append(f'<text class="fl" x="{lx}" y="{YB}" text-anchor="middle">{name}</text>'
                 f'<text class="fp" x="{lx}" y="{YB + 3.4}" text-anchor="middle">{sub}</text>')
    # left: buttons under the lid
    (x1, y1, *_), (x2, _, *_) = P.PLACE["SW1"], P.PLACE["SW2"]
    o.append(ld([(x2, y1 + 1.75), (x2, y1 + 5.5), (-21.5, y1 + 5.5)]))
    o.append(ld([(x1, y1 + 1.75), (x1, y1 + 5.5)]))
    o.append(f'<text class="fl" x="-22.5" y="{y1 + 4.4}" text-anchor="end">EN / BOOT</text>'
             f'<text class="fp" x="-22.5" y="{y1 + 7.8}" text-anchor="end">кнопки под крышкой</text>')
    # right: mounting direction, +X of the motion sensor
    ax, ay = OX1 + E.EAR_L + 4.0, 20.0
    o.append(f'<path d="M{ax} {ay} L{ax + 13} {ay}" stroke="{ACC}" stroke-width="0.9" fill="none"/>'
             f'<path d="M{ax + 16.5} {ay} L{ax + 12} {ay - 2.4} L{ax + 12} {ay + 2.4} Z" fill="{ACC}"/>')
    o.append(f'<text class="fl" x="{ax}" y="{ay - 4.6}">ПЕРЁД</text>'
             f'<text class="fl" x="{ax}" y="{ay + 6.6}">МАШИНЫ</text>'
             f'<text class="fp" x="{ax}" y="{ay + 10.0}">ось X датчика</text>')
    return '<svg class="unit" viewBox="-45 -18 191 116" xmlns="http://www.w3.org/2000/svg">' + "".join(o) + "</svg>"


SHAPE_KEY = (f'<div class="skey">{chip("p12")} питание &nbsp; {chip("gled")} масса (штриховка) &nbsp; '
             f'{chip("data")} сигнал &nbsp;·&nbsp; номер — контакт разъёма, контакт 1 слева</div>')


# ------------------------------------------------------------------ page 2: pin tables
def pin_table(rows):
    body = "".join(f'<tr><td class="gb" style="background:{B.css_bg(g)}"></td><td class="pn">{n}</td>'
                   f'<td>{name}</td><td class="tg">{GC[g][2]}</td></tr>' for n, g, name in rows)
    return ('<table class="pl"><tr><th></th><th class="pn">№</th><th>Сигнал</th><th class="tg">Группа</th></tr>'
            + body + "</table>")


def strip_cards():
    cards = []
    for i in range(1, 7):
        rs = "".join(f'<div class="cr">{chip(g)}<span class="cl">{lbl}</span><span class="rw"></span>'
                     f'<span class="pn">{k}</span></div>' for k, (g, lbl) in enumerate(STRIP_PINS, 1))
        cards.append(f'<div class="card"><div class="ct"><span>Лента</span><b>{i}</b></div>{rs}</div>')
    return '<div class="cards" style="grid-template-columns:repeat(6,minmax(0,1fr));gap:2mm">' + "".join(cards) + "</div>"


# ------------------------------------------------------------------ diagrams
def svg_can(sub, speed, dark_label):
    s = [B.box(10, 70, 80, 46, "ЭБУ", sub), B.box(225, 10, 110, 46, "ZVER L8", dark_label, True),
         B.box(225, 130, 110, 46, "Другие блоки", "шина авто")]
    s.append(B.bus(90, 280, 93, speed))
    s.append(B.vbus(280, 56, 130))
    s.append(B.nodes(280, 93))
    return '<svg class="dia" viewBox="0 0 345 186" xmlns="http://www.w3.org/2000/svg">' + "".join(s) + "</svg>"


def svg_kline():
    s = [B.box(10, 70, 80, 46, "ЭБУ", "BMW MS43"), B.box(225, 70, 110, 46, "ZVER L8", "OBD, конт. 3", True)]
    s.append(f'<line x1="90" y1="93" x2="225" y2="93" stroke="{INK}" stroke-width="1.3"/>'
             f'<text x="157" y="85" text-anchor="middle" font-size="11" fill="{INK}">K-line · DS2 · 9600 8E1</text>')
    return '<svg class="dia" viewBox="0 0 345 186" xmlns="http://www.w3.org/2000/svg">' + "".join(s) + "</svg>"


def svg_power():
    s = []
    blk, gl, dt = INK, GC["gled"][3], GC["data"][3]
    s.append(f'<rect x="10" y="60" width="120" height="80" fill="#fff" stroke="{blk}" stroke-width="1.2"/>')
    s.append(f'<text x="70" y="106" text-anchor="middle" font-size="15" font-weight="700" fill="{blk}">АКБ 12 В</text>')
    s.append(f'<rect x="28" y="48" width="22" height="12" fill="{RED}" stroke="{blk}"/>'
             f'<text x="39" y="42" text-anchor="middle" font-size="14" fill="{RED}" font-weight="700">+</text>')
    s.append(f'<rect x="90" y="48" width="22" height="12" fill="{blk}" stroke="{blk}"/>'
             '<text x="101" y="42" text-anchor="middle" font-size="16" font-weight="700">−</text>')
    # fuse in the + cable
    s.append(f'<path d="M39 48 L39 22 L150 22" fill="none" stroke="{RED}" stroke-width="4"/>')
    s.append(f'<rect x="150" y="12" width="46" height="20" fill="#fff" stroke="{blk}" stroke-width="1.2"/>'
             '<text x="173" y="26" text-anchor="middle" font-size="11" font-weight="600">30 А</text>')
    s.append('<text x="173" y="8" text-anchor="middle" font-size="11">предохранитель у АКБ</text>')
    s.append(f'<path d="M196 22 L226 22 L226 92 L262 92" fill="none" stroke="{RED}" stroke-width="4"/>')
    s.append(f'<path d="M101 140 L101 168 L226 168 L226 112 L262 112" fill="none" stroke="{blk}" stroke-width="4"/>')
    s.append('<text x="160" y="184" text-anchor="middle" font-size="11">минус — на минус АКБ</text>')
    # unit
    s.append(f'<rect x="280" y="40" width="160" height="125" fill="#F4F5F6" stroke="{blk}" stroke-width="1.6"/>')
    s.append(f'<rect x="280" y="40" width="160" height="6" fill="{blk}"/>')
    s.append(f'<text x="368" y="108" text-anchor="middle" font-size="15" font-weight="700" fill="{blk}">ZVER L8</text>')
    s.append(f'<rect x="262" y="82" width="18" height="40" fill="{blk}"/>'
             '<text x="271" y="76" text-anchor="middle" font-size="11">XT60</text>')
    s.append(f'<text x="288" y="96" font-size="11" fill="{RED}" font-weight="700">+</text>'
             '<text x="288" y="116" font-size="12" font-weight="700">−</text>')
    for i, y in enumerate((50, 95, 140)):
        s.append(f'<rect x="440" y="{y}" width="12" height="16" fill="{blk}"/>')
        s.append(f'<line x1="452" y1="{y + 3}" x2="520" y2="{y + 3}" stroke="{RED}" stroke-width="2"/>')
        s.append(f'<line x1="452" y1="{y + 8}" x2="520" y2="{y + 8}" stroke="{dt}" stroke-width="1.4"/>')
        s.append(f'<line x1="452" y1="{y + 13}" x2="520" y2="{y + 13}" stroke="{gl}" stroke-width="2"/>')
        s.append(f'<rect x="520" y="{y - 2}" width="70" height="20" fill="#fff" stroke="{blk}"/>'
                 f'<text x="555" y="{y + 12}" text-anchor="middle" font-size="11">лента</text>')
    s.append('<text x="515" y="184" text-anchor="middle" font-size="11">+12V / DATA / GND — JST VH, 6 лент</text>')
    return ('<svg class="pwr" viewBox="0 0 650 196" xmlns="http://www.w3.org/2000/svg">' + "".join(s) + "</svg>")


# ------------------------------------------------------------------ mounting drawing (mm)
def svg_top():
    o = []
    outline(o, "f")
    for hx in EAR_HX:
        o.append(f'<line class="cl" x1="{hx - 4.5}" y1="{CY}" x2="{hx + 4.5}" y2="{CY}"/>'
                 f'<line class="cl" x1="{hx}" y1="{CY - 4.5}" x2="{hx}" y2="{CY + 4.5}"/>')
    for i in range(1, 7):
        o.append(f'<text class="lb" x="{P._strip_x(i) + VH}" y="{OY0 + 21}" text-anchor="middle">LED{i}</text>')
    for x, t in ((17.4, "12V"), (USB_X, "USB"), (OBD_X + 3.75, "OBD")):
        o.append(f'<text class="lb" x="{x}" y="{OY1 - (16 if t == "OBD" else 11)}" text-anchor="middle">{t}</text>')
    o.append(B.dim_h(OX0, OX1, OY0 - 8, OY0 - 1, OY0 - 1, fmt(OX1 - OX0) + " мм"))
    o.append(B.dim_h(EAR_HX[0], EAR_HX[1], OY1 + 9, CY + 4, CY + 4, fmt(EAR_HX[1] - EAR_HX[0]) + " мм", above=False))
    o.append(B.dim_h(OX0 - E.EAR_L, OX1 + E.EAR_L, OY1 + 18, CY + E.EAR_W / 2 + 1, CY + E.EAR_W / 2 + 1,
                     fmt(OX1 - OX0 + 2 * E.EAR_L) + " мм по ушам", above=False))
    xr = OX1 + E.EAR_L + 8
    o.append(B.dim_v(OY0, OY1, xr, OX1 + 1, OX1 + 1, fmt(OY1 - OY0) + " мм", left=False))
    o.append(B.dim_v(OY0, CY, OX0 - E.EAR_L - 6, OX0 - 1, EAR_HX[0] - 3.5, fmt(CY - OY0) + " мм"))
    vb = (OX0 - E.EAR_L - 14, OY0 - 15, (OX1 - OX0) + 2 * E.EAR_L + 34, (OY1 - OY0) + 41)
    return vb, "".join(o)


def svg_side():
    """Side view from the right end: drawing x = board y (strip edge at left), drawing y = -z."""
    Z = lambda z: -z  # noqa: E731
    o = []
    y6 = P.PLACE["J6"][1]
    for y0, y1, t in ((1.7, 10.3, "вилки лент"), (y6 - 2.35, y6 + 3.4, "OBD")):
        o.append(B.rrect(y0, Z(PLUG_TOP), y1, Z(HEIGHT), 0.8, "dash"))
        o.append(f'<text class="lb" x="{(y0 + y1) / 2}" y="{Z(PLUG_TOP + 2.5)}" text-anchor="middle">{t}</text>')
    o.append(f'<rect class="f" x="{CY - E.EAR_W / 2}" y="{Z(E.EAR_T)}" width="{E.EAR_W}" height="{E.EAR_T}"/>')
    o.append(B.rrect(OY0, Z(HEIGHT), OY1, Z(0), 1.0, "f"))
    o.append(f'<line class="h" x1="{OY0}" y1="{Z(E.BASE_H)}" x2="{OY1}" y2="{Z(E.BASE_H)}"/>')
    o.append(B.dim_h(OY0, OY1, Z(0) + 8, Z(0) + 0.5, Z(0) + 0.5, fmt(OY1 - OY0) + " мм", above=False))
    o.append(B.dim_v(Z(HEIGHT), Z(0), OY1 + 7, OY1 + 0.5, OY1 + 0.5, fmt(HEIGHT) + " мм", left=False))
    o.append(B.dim_v(Z(PLUG_TOP), Z(0), OY1 + 17, y6 + 3.9, OY1 + 0.5, fmt(PLUG_TOP) + " мм", left=False))
    o.append(B.dim_v(Z(E.EAR_T), Z(0), OY0 - 6, OY0 - 0.5, OY0 - 0.5, fmt(E.EAR_T) + " мм"))
    vb = (OY0 - 30, -(PLUG_TOP + 9), (OY1 - OY0) + 62, PLUG_TOP + 9 + 15)
    return vb, "".join(o)


# ------------------------------------------------------------------ html
CSS = B.CSS + """
.unit { display:block; width:179mm; margin:1mm 0 0; }
.unit .ol { fill:#fff; stroke:var(--ink); stroke-width:0.35; }
.unit .cav { fill:var(--soft); stroke:var(--ink); stroke-width:0.2; }
.unit .vent { fill:var(--soft); stroke:#9AA1AA; stroke-width:0.15; }
.unit .con { fill:#fff; stroke:var(--ink); stroke-width:0.25; }
.unit .ld { fill:none; stroke:var(--ink); stroke-width:0.16; }
.unit .fl { font:600 2.7px "IBM Plex Sans","Helvetica Neue",sans-serif; fill:var(--ink); }
.unit .fp { font:500 2.15px "IBM Plex Mono",Menlo,monospace; fill:var(--mut); }
.top2 { width:112mm; display:block; flex:none; }
.side2 { width:120mm; display:block; margin:4mm auto 0; }
.top2 .cav, .top2 .vent { fill:#fff; stroke:#111; stroke-width:0.18; }
"""


def page(n, body, cover=False):
    band = f'<div class="band"><div class="vt">ZVER L8 <i>■</i> {DOC}</div></div>'
    head = "" if cover else f'<div class="rh"><b>ZVER L8 · ревизия 2</b><span>{DOC} · {REV} · {DATE}</span></div>'
    return (f'<section class="page">{band}{head}{body}'
            f'<div class="ftr"><div class="meta"><b>{DOC}</b> · {REV} · {DATE} · {STATUS}<br>'
            f'ZVER · контроллер светодиодных лент · техническое описание</div>'
            f'<div class="pg">{n:02d}<small><i>/</i>@@TOTAL@@</small></div></div></section>')


def cover():
    kf = [("6", "каналов лент"), ("20 А", "суммарный ток лент"), ("12 В", "номинальное питание"),
          ("XT60", "вход питания"), ("JST VH", "3 конт. на ленту"), ("CAN + K", "данные автомобиля")]
    cells = "".join(f'<div><div class="v">{v}</div><div class="l">{lbl}</div></div>' for v, lbl in kf)
    return (f'<div class="cover"><div class="mast"><div class="k">ТЕХНИЧЕСКОЕ ОПИСАНИЕ · {DOC}</div>'
            f'<div class="nm">ZVER<i>L8</i></div>'
            f'<div class="sub">Контроллер светодиодных лент, 6 каналов · аппаратная ревизия 2</div>'
            f'<div class="st">{REV} · {DATE} · плата DriftAnalyser v2</div></div>'
            f'<div class="kf">{cells}</div></div>')


def build_html():
    iso = base64.b64encode(open(os.path.join(HERE, "iso.jpg"), "rb").read()).decode()
    alert = B.alert
    pages = []

    pages.append(page(1, f"""{cover()}
<h2>Разъёмы <span>вид сверху на блок, крышка установлена</span></h2>
{svg_unit()}
{SHAPE_KEY}
<div class="fnote"><div><b>Ленты — JST VH, 3 контакта: 1 +12V, 2 DATA, 3 GND.</b>
Питание — XT60, плюс слева, если смотреть на разъём снаружи. CAN и K-line — JST XH, 4 контакта.</div></div>
{alert("Внимание — перед первым включением", '''<ul>
<li>Прозвонить полярность своей пары XT60: переполюсовка выводит плату из строя.</li>
<li>Предохранитель 30 А ставится в плюсовой провод у АКБ, на плате его нет.</li>
<li>У ленты WS2815 контакт BI первого пикселя соединить с GND на самой ленте.</li></ul>''')}
""", cover=True))

    strip_rows = [(k, g, f"Лента: {lbl}") for k, (g, lbl) in enumerate(STRIP_PINS, 1)]
    obd_rows = [(k, g, lbl) for k, (g, lbl) in enumerate(OBD_PINS, 1)]
    pwr_rows = [(1, "gsig", "GND, минус АКБ"), (2, "p12", "+12V, плюс АКБ")]
    pages.append(page(2, f"""
<h2>Распиновка <span>по номерам контактов</span></h2>
<div class="two">
<div><p class="dcap"><b>LED1–LED6</b>JST VH <span class="m">B3P-VH</span>, шаг 3,96 мм</p>{pin_table(strip_rows)}</div>
<div><p class="dcap"><b>OBD</b>JST XH <span class="m">B4B-XH-A</span>, шаг 2,5 мм</p>{pin_table(obd_rows)}</div>
</div>
<div class="two" style="margin-top:4mm">
<div><p class="dcap"><b>12V</b>AMASS <span class="m">XT60PW-M</span></p>{pin_table(pwr_rows)}</div>
<div><p class="small" style="margin-top:8mm">Контакт 1 каждого разъёма — левый на виде сверху (страница 1).
У XT60 плюс — прямой торец корпуса, минус — скошенный. Отдельного входа зажигания, универсальных входов
и питания датчиков у ревизии 2 нет.</p></div>
</div>
<h2>Каналы лент <span>шесть одинаковых разъёмов вдоль одной стенки</span></h2>
{strip_cards()}
<h2>Жгут</h2>
<p>Разъём подключается к <b>началу</b> ленты (со стороны входа данных). Питание и масса ленты —
1,0–1,25 мм², DATA — 0,5 мм². На один разъём — до ~2 м ленты 144 светодиода/м: дальше растёт просадка
напряжения по длине и ток на контакте JST VH (предел 10 А на контакт). CAN High / CAN Low — витая пара.
Вилки лент и OBD вставляются сверху и выходят через прорези крышки.</p>
<p>Ленты WS2815 имеют четвёртый контакт BI (резервная линия данных). На разъём он не выведен:
BI первого пикселя соединяется с GND прямо на ленте, иначе лента может не запуститься.</p>
"""))

    pages.append(page(3, f"""
<h2>Основные характеристики</h2>
<table class="spec">
<tr><td>Назначение</td><td>Контроллер 12 В адресных светодиодных лент: 6 каналов, CAN, K-line, датчик движения, Wi-Fi</td></tr>
<tr><td>Напряжение питания</td><td>9–16 В (номинал 12 В, 3S LiPo допустим); TVS-диод на входе. 4S и выше не подключать</td></tr>
<tr><td>Выходы лент</td><td>6 каналов данных, общее питание +12 В через один защищённый ключ: все ленты включаются и выключаются вместе</td></tr>
<tr><td>Суммарный ток лент</td><td>до 20 А длительно (предел платы и ключа); суммарный ток измеряется</td></tr>
<tr><td>Защита лент</td><td>отключение по току (порог в настройках, по умолчанию 15 А) и по сигналу аварии ключа; тепловая защита ключа</td></tr>
<tr><td>Данные лент</td><td>6 линий DATA, уровень 5 В, WS2815 и совместимые; до 1000 светодиодов на канал</td></tr>
<tr><td>CAN</td><td>1 канал, 500 кбит/с: OBD2 (опрос), BMW MS43 (только приём), сниффер; терминатор 120 Ом — перемычка JP1</td></tr>
<tr><td>K-line</td><td>1 линия, BMW MS43 по DS2; подтяжка 510 Ом к +12 В — перемычка JP2</td></tr>
<tr><td>Датчик движения</td><td>акселерометр + гироскоп (6 осей), встроенный</td></tr>
<tr><td>Настройка</td><td>Wi-Fi (ESP32-S3, встроенная антенна), веб-интерфейс на самой плате; обновление прошивки по воздуху. USB-C на стенке корпуса — прошивка и диагностика</td></tr>
<tr><td>Разъёмы</td><td>питание XT60, ленты 6 × JST VH 3 конт., CAN / K-line JST XH 4 конт., USB-C</td></tr>
<tr><td>Не задействовано</td><td>слот microSD, внутренние разъёмы UART и EXT</td></tr>
<tr><td>Габариты</td><td>{fmt(OX1 - OX0)} × {fmt(OY1 - OY0)} мм, высота {fmt(HEIGHT)} мм ({fmt(PLUG_TOP)} мм с вилками); {fmt(OX1 - OX0 + 2 * E.EAR_L)} мм по крепёжным ушам. Плата {fmt(E.BW)} × {fmt(E.BH)} мм</td></tr>
</table>

<h2>Выходы лент</h2>
<p>Шесть разъёмов LED1–LED6, на каждом +12V, DATA и GND. Питание +12V всех лент идёт через один ключ:
он включается после первого кадра и остаётся включённым, пока в интерфейсе включён Master. Отдельно
отключить питание одной ленты нельзя — только её вывод данных. Суммарный ток всех лент — до <b>20 А</b>.
Для каждой ленты задаются число светодиодов, порядок цветов, направление, режим и яркость.</p>

<h2>Защита по току</h2>
<p>Прошивка выключает ключ лент и держит его выключенным, если сглаженный суммарный ток выше порога
«LED max current» (по умолчанию 15 А) дольше 100 мс или ключ сообщает об аварии дольше 50 мс.
Сброс — кнопка «Reset power latch» на странице System. Светодиод статуса: горит при загрузке,
мигает 1 раз в секунду в работе, 5 раз в секунду при сработавшей защите.</p>
"""))

    pages.append(page(4, f"""
<h2>Питание и масса</h2>
<p>Питание подаётся на разъём XT60 (на корпусе отмечен «12V»). Через него идёт весь ток лент, до 20 А:
кабель 2,5–4 мм², ответная часть — XT60 «мама» на проводе. В плюсовой провод у АКБ ставится
предохранитель <b>30 А</b>. Входа зажигания у ревизии 2 нет: чтобы блок не потреблял ток на стоянке,
питание берётся с цепи, которая отключается вместе с зажиганием или отдельным выключателем.</p>
{svg_power()}
{alert("Полярность XT60", '''<p>Плюс — левый контакт, если смотреть на разъём блока снаружи (прямой торец корпуса),
минус — правый (скошенный торец). Разводка проверена по чертежу разъёма, поэтому перед первым включением
полярность своей пары XT60 обязательно прозвонить тестером.</p>''')}

<h2>Масса лент</h2>
<p>Обратный ток каждой ленты идёт по её проводу GND через разъём JST VH на плату и дальше на минус XT60.
Провод GND ленты подключается только в разъём блока, не на кузов рядом с лентой. Масса OBD (контакт 4) —
в ту же точку массы, что и минус питания блока.</p>

<h2>Поведение при заглушенном двигателе</h2>
<p>Настройка «Engine off / no data» задаёт, что делают ленты, когда данных с автомобиля нет или обороты
ниже 300: продолжать работу, приглушить до заданного процента или выключить. Программный лимит
«Power limit mA at 12V» ограничивает яркость по расчётному току; аппаратная защита — порог
«LED max current».</p>
"""))

    pages.append(page(5, f"""
<h2>Шина связи CAN</h2>
<p>Разъём OBD, контакты <span class="m">1</span> (CAN High) и <span class="m">2</span> (CAN Low), витая пара.
Скорость <b class="nw">500 кбит/с</b>. Источник выбирается на странице CAN: <b>OBD2</b> — блок сам опрашивает ЭБУ
(обороты, скорость, дроссель, температура), <b>BMW MS43</b> — только приём, блок ничего не передаёт
в шину, <b>Sniffer</b> — приём и таблица кадров по идентификаторам.</p>
<p>Терминатор 120 Ом — перемычка <b>JP1 внутри корпуса</b>. Ставится, только если блок — крайнее
устройство на шине. На шине автомобиля со своими терминаторами (обычный случай) JP1 снята.</p>
<div class="dias">
<div><div class="dcap"><b>А</b>CAN — блок на шине автомобиля</div>{svg_can("", "CAN 500 кбит/с", "OBD, конт. 1/2")}
<div class="dtxt">ЭБУ → шина CAN автомобиля<br>ZVER L8 → та же шина, 500 кбит/с<br>JP1 — обычно снята</div></div>
<div><div class="dcap"><b>Б</b>K-line — BMW MS43</div>{svg_kline()}
<div class="dtxt">ЭБУ → K-line → OBD, контакт 3<br>масса — OBD, контакт 4<br>JP2 — если линию никто не подтягивает</div></div>
</div>

<h2>K-line</h2>
<p>Разъём OBD, контакт <span class="m">3</span>. Для BMW MS43 по протоколу DS2: обороты, скорость, педаль,
дроссель, температуры, напряжение. Трансивер K-line работает только при поданных 12 В. Подтяжка 510 Ом
к +12 В — перемычка <b>JP2 внутри корпуса</b>: ставить, если ЭБУ сам линию не подтягивает
(у большинства ЭБУ подтяжка своя, сначала пробовать без неё).</p>

<h2>Перемычки внутри корпуса</h2>
<table class="tbl">
<tr><th>Перемычка</th><th>Установлена</th><th>Снята</th></tr>
<tr><td><b class="m">JP1</b> CAN TERM</td><td>120 Ом между CAN H и CAN L: блок на конце шины</td><td>блок — ответвление на терминированной шине</td></tr>
<tr><td><b class="m">JP2</b> K PULLUP</td><td>подтяжка K-line 510 Ом к +12 В: в машине нет своей подтяжки</td><td>только CAN, или линия уже подтянута</td></tr>
</table>
<p class="small" style="margin-top:3mm">Нумерация перемычек у ревизии 2 обратная по сравнению с ревизией 3.</p>
"""))

    pages.append(page(6, """
<h2>Wi-Fi и веб-интерфейс</h2>
<p>В домашней сети: <span class="m">http://zvercustom.local</span>. Если за 20 с подключиться не удалось,
появляется точка <b>ZverCustomLed</b>, пароль <span class="m">qwerty12345</span>, адрес
<span class="m">http://192.168.4.1</span>; блок продолжает пробовать домашнюю сеть каждые 30 с и гасит
точку, когда подключится. Антенна встроена в модуль, корпус рядом с ней не закрывать металлом.
Приложение не нужно, интерфейс открывается в браузере, только по http.</p>
<table class="tbl">
<tr><th>Страница</th><th>Что на ней</th></tr>
<tr><td>Dashboard</td><td>выключатель Master, обороты, скорость, температура, дроссель, поперечное ускорение, статус CAN и Wi-Fi</td></tr>
<tr><td>LEDs</td><td>настройки каждой ленты, общая яркость и скорость анимаций, шкала и shift light, три пресета</td></tr>
<tr><td>CAN</td><td>источник данных: OBD2 / BMW MS43 / K-line / Sniffer, сырые значения</td></tr>
<tr><td>Wi-Fi</td><td>имя и пароль домашней сети, состояние подключения</td></tr>
<tr><td>IMU</td><td>выбор осей датчика движения и калибровка нуля</td></tr>
<tr><td>System</td><td>напряжение питания, ток лент, защита по току, журнал, перезагрузка</td></tr>
</table>
<p style="margin-top:3mm">Режимы ленты: <b>Animation</b> — одна из 16 анимаций, <b>Scale</b> — шкала по оборотам,
скорости, дросселю, поперечному ускорению или угловой скорости, <b>Hybrid</b> — шкала выше минимума, иначе
анимация. Обновление прошивки — файлом через вкладку информации об устройстве.</p>

<h2>Провода</h2>
<div class="cols">
<table class="tbl wide">
<tr><th>Цепь</th><th>Сечение</th><th class="nw">AWG</th></tr>
<tr><td>+12V и GND ленты</td><td>1,0–1,25 мм²</td><td class="nw m">18–16</td></tr>
<tr><td>DATA ленты</td><td>0,5 мм²</td><td class="nw m">20</td></tr>
<tr><td>CAN, K-line, масса OBD</td><td>0,2–0,3 мм²</td><td class="nw m">24–22</td></tr>
<tr><td>Питание на XT60 (до 20 А)</td><td>2,5–4 мм²</td><td class="nw m">14–12</td></tr>
</table>
<table class="tbl">
<tr><th>Деталь</th><th>Номер</th></tr>
<tr><td>Разъём ленты на плате</td><td class="m">JST B3P-VH</td></tr>
<tr><td>Вилка ленты</td><td class="m">JST VHR-3N</td></tr>
<tr><td>Разъём OBD на плате</td><td class="m">JST B4B-XH-A</td></tr>
<tr><td>Вилка OBD</td><td class="m">JST XHP-4</td></tr>
<tr><td>Питание на плате</td><td class="m">AMASS XT60PW-M</td></tr>
</table>
</div>
<p class="small" style="margin-top:3mm">Контакты под обжим подбирать по сечению провода из каталога JST для серий VH и XH.</p>
"""))

    tvb, tbody = svg_top()
    svb, sbody = svg_side()
    pages.append(page(7, f"""
<h2>Монтаж и расположение</h2>
<div class="mount">
{B.svg_wrap(tvb, tbody, "top2", 1.5)}
<div>
<div class="mnote" style="margin-top:0">
<p>Крепление — 2 винта M4 через уши на торцах основания, отверстия Ø{fmt(E.EAR_HOLE)} мм.</p>
<p>Ставить крышкой вверх, стороной с разъёмом OBD вправо по ходу — к носу машины: так оси датчика движения
совпадают с настройками по умолчанию. Иначе оси выбираются на странице IMU.</p>
<p>Над крышкой оставить место под вилки лент и OBD и изгиб проводов: ≈ 30 мм.</p>
<p>Корпус с вентиляционными прорезями, не герметичен: ставить в сухом месте, подальше от источников тепла.</p>
</div>
<img class="iso" src="data:image/jpeg;base64,{iso}" alt="ZVER L8, ревизия 2" style="width:58mm">
</div>
</div>
{B.svg_wrap(svb, sbody, "side2", 1.3)}
"""))

    fonts = ("https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600;700"
             "&family=IBM+Plex+Sans:wght@400;500;600;700&display=block")
    html = ('<!doctype html><html lang="ru"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>ZVER L8 rev 2 · {DOC}</title>'
            f'<link href="{fonts.replace("&", "&amp;")}" rel="stylesheet">'
            f'<style>{CSS}</style></head><body>' + "".join(pages).replace("@@TOTAL@@", f"{len(pages):02d}")
            + "</body></html>")
    with open(HTML, "w", encoding="utf-8") as f:
        f.write(html)
    return len(pages)


def render():
    subprocess.run([B.CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    "--virtual-time-budget=8000", f"--print-to-pdf={PDF}", "file://" + HTML],
                   check=True, capture_output=True, timeout=90)
    for n in (1, 2):
        subprocess.run(["pdftoppm", "-png", "-r", "110", "-f", str(n), "-l", str(n), "-singlefile", PDF,
                        os.path.join(HERE, f"page{n}")], check=True)


if __name__ == "__main__":
    print("pages:", build_html())
    render()
