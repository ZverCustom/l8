"""DriftAnalyser v2 enclosure: 3D-printed base + snap-on lid, generated with CadQuery.

Board frame (KiCad): x right, y down, origin at the board's top-left corner.
CAD frame here: X = board x, Y = -board y (so +Y is the strip-connector edge),
Z up, board bottom face at Z = 0.

Run:  enclosure/.venv/bin/python enclosure/enclosure.py
Out:  enclosure/out/{base,lid}.stl, enclosure/out/enclosure.step, enclosure/out/*.svg
"""
import math
import os
import sys

import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "PCB", "v2"))
from gen import placement  # noqa: E402

OUT = os.path.join(HERE, "out")

# ---------------------------------------------------------------- parameters
BW, BH = placement.BOARD_W, placement.BOARD_H   # 110 x 75
PCB_T = 1.6

WALL = 2.4            # side wall
FLOOR = 2.0
CLEAR = 1.0           # board edge -> inner wall (right, top, bottom)
LEFT_EXT = 6.0        # extra cavity on the left for the ESP32 antenna overhang
STANDOFF_H = 5.0      # board bottom above the floor
COMP_H = 12.0         # tallest part above board top (JST VH 11.5); mated plugs (VH 17, XH 10) go through the lid notches
LID_T = 2.0
LIP_H = 3.0           # lid lip going down inside the walls
LIP_T = 1.6
FIT = 0.15            # rigid lip -> wall gap per side; spring tabs take up the remaining play
LIP_CHAMFER = 0.3     # lead-in on the bottom of the rigid lip
OUTER_R = 3.0         # vertical corner radius outside

STANDOFF_D = 6.5
INSERT_HOLE = 2.9     # M3 screwed straight into plastic, the board is light; 4.0 for a heat-set insert
INSERT_DEPTH = 5.0

EAR_W, EAR_L, EAR_T, EAR_HOLE = 14.0, 12.0, 3.0, 4.5   # mounting ears, screw 4 mm

# snap tabs: on the lid, bump outward into recesses in the wall inner face
# bumps are ramped both ways so the lid pulls off, slits free the tab from the lip so it
# flexes over its whole length instead of cracking at the lip edge
TAB_W, TAB_H, TAB_T, BUMP = 10.0, 6.0, 1.2, 0.5
TAB_FIT = 0.25        # independent of FIT; preserves the existing base's snap-pocket heights
POCKET_EXTRA = 0.20   # existing pocket depth beyond the relaxed ridge tip
SNAP_PRELOAD = 0.10   # nominal radial overlap at the retaining flank, taken up by tab bending
SLIT = 1.0
# Both flanks retain the original ramp angle. Move the lid ridge upward so the
# upper pocket flank pushes it inward AND downward at the fully seated position.
# The 1.2 mm tabs are isolated through the full lip height to reduce bending stiffness.
RAMP_DEG = 25.0
PRY_W, PRY_D = 12.0, 1.5   # finger notch at the top of each short wall

# ------------------------------------------------------------- derived sizes
IN_X0 = -LEFT_EXT                    # cavity x range in board coords
IN_X1 = BW + CLEAR
IN_Y0 = -CLEAR                       # board y range (KiCad y) of the cavity
IN_Y1 = BH + CLEAR
CAV_W = IN_X1 - IN_X0
CAV_D = IN_Y1 - IN_Y0
CAV_H = STANDOFF_H + PCB_T + COMP_H  # floor top -> lid underside
OUT_W = CAV_W + 2 * WALL
OUT_D = CAV_D + 2 * WALL
BASE_H = FLOOR + CAV_H

Z_BOARD_TOP = FLOOR + STANDOFF_H + PCB_T     # in base coords (floor bottom = 0)


def bx(x):
    """board x -> CAD X (cavity centred on 0)."""
    return x - (IN_X0 + IN_X1) / 2


def by(y):
    """board y (down) -> CAD Y (up)."""
    return -(y - (IN_Y0 + IN_Y1) / 2)


# ---------------------------------------------------------------- the base
def make_base():
    base = (cq.Workplane("XY").box(OUT_W, OUT_D, BASE_H, centered=(True, True, False))
            .edges("|Z").fillet(OUTER_R))
    cavity = (cq.Workplane("XY").workplane(offset=FLOOR)
              .box(CAV_W, CAV_D, CAV_H + 1, centered=(True, True, False))
              .edges("|Z").fillet(max(OUTER_R - WALL, 0.5)))
    base = base.cut(cavity)

    # standoffs with insert holes
    for (hx, hy) in placement.HOLES:
        post = (cq.Workplane("XY").workplane(offset=FLOOR).center(bx(hx), by(hy))
                .circle(STANDOFF_D / 2).extrude(STANDOFF_H))
        hole = (cq.Workplane("XY").workplane(offset=FLOOR + STANDOFF_H - INSERT_DEPTH)
                .center(bx(hx), by(hy)).circle(INSERT_HOLE / 2).extrude(INSERT_DEPTH + 0.01))
        base = base.union(post).cut(hole)

    # ---- windows in the bottom wall (board y = 75 side, CAD -Y)
    ywall_out = -OUT_D / 2
    def bottom_window(x0, x1, z0, z1):
        w = x1 - x0; h = z1 - z0
        return (cq.Workplane("XZ", origin=(0, ywall_out + WALL / 2, 0))
                .center(bx((x0 + x1) / 2), z0 + h / 2).rect(w, h).extrude(WALL + 2, both=True))

    def wall_profile(wp):
        return wp.extrude(WALL + 2, both=True)
    wall_wp = cq.Workplane("XZ", origin=(0, ywall_out + WALL / 2, 0))

    # XT60PW-M: courtyard x 9.1..25.7, body 8.2 tall, two top corners bevelled; ~0.5 mm around
    x0, x1, z0, z1, ch = bx(8.6), bx(26.2), Z_BOARD_TOP - 0.4, Z_BOARD_TOP + 8.7, 3.0
    xt60 = [(x0, z0), (x1, z0), (x1, z1 - ch), (x1 - ch, z1), (x0 + ch, z1), (x0, z1 - ch)]
    base = base.cut(wall_profile(wall_wp.polyline(xt60).close()))
    # USB-C: receptacle x 51.6..62.4, centre 1.6 above the board; the shell alone was too short
    # to seat through the wall, so the window takes a plug overmold (usually up to ~12 x 6.5)
    usb = wall_wp.center(bx(57.0), Z_BOARD_TOP + 1.6).slot2D(12.5, 7.0)
    base = base.cut(wall_profile(usb))

    # no microSD slot: the card sits 14 mm in from the wall, can't reach it through one anyway

    # ---- low intake slots in both long walls (chimney draught with the lid vents)
    for (x0, x1) in ((30.0, 48.0), (64.0, 84.0)):
        for i in range(int((x1 - x0) / 6.0) + 1):
            x = x0 + i * 6.0
            for sign in (1, -1):
                slot = (cq.Workplane("XZ", origin=(0, sign * (OUT_D / 2 - WALL / 2), 0))
                        .center(bx(x), FLOOR + 2.5).rect(2.5, 4.0).extrude(WALL + 2, both=True))
                base = base.cut(slot)

    # ---- snap recesses in the wall inner faces (mate with lid tabs)
    for (cx, cy, along_x, tw) in _tab_positions():
        base = base.cut(_wedge(cx, cy, along_x, tw + 0.6, -0.05, BUMP + POCKET_EXTRA + 0.05, BASE_H + _bump_peak()))

    # ---- pry notches so a screwdriver or nail gets under the lid
    for sign in (-1, 1):
        pry = (cq.Workplane("XY").center(sign * (OUT_W / 2 - WALL / 2), by(20.0))
               .rect(WALL + 2, PRY_W).extrude(PRY_D + 1).translate((0, 0, BASE_H - PRY_D)))
        base = base.cut(pry)

    # ---- mounting ears on the left and right ends
    for sign in (-1, 1):
        ear = (cq.Workplane("XY")
               .center(sign * (OUT_W / 2 + EAR_L / 2 - 0.01), 0)
               .rect(EAR_L, EAR_W).extrude(EAR_T)
               .edges("|Z").fillet(2.0))
        hole = (cq.Workplane("XY").center(sign * (OUT_W / 2 + EAR_L / 2 + 1.0), 0)
                .circle(EAR_HOLE / 2).extrude(EAR_T + 1))
        base = base.union(ear).cut(hole)
    return base


def _wedge(cx, cy, along_x, w, off, h, zm):
    """Triangular ridge on the cavity wall face at a tab position, pointing out of the
    cavity: base from off to off + h past the face, peak at zm, flanks at RAMP_DEG."""
    half = h / math.tan(math.radians(RAMP_DEG))
    z0, z1 = zm - half, zm + half
    if along_x:
        sign = 1 if by(cy) > 0 else -1          # board y is flipped in CAD, not just signed
        f = sign * (CAV_D / 2)
        pts = [(f + sign * off, z0), (f + sign * (off + h), zm), (f + sign * off, z1)]
        return (cq.Workplane("YZ", origin=(bx(cx) - w / 2, 0, 0)).polyline(pts).close().extrude(w))
    sign = 1 if bx(cx) > 0 else -1
    f = sign * (CAV_W / 2)
    pts = [(f + sign * off, z0), (f + sign * (off + h), zm), (f + sign * off, z1)]
    return (cq.Workplane("XZ", origin=(0, by(cy) + w / 2, 0)).polyline(pts).close().extrude(w))


def _bump_peak():
    """Original pocket centre, in lid-local Z; keep compatible with existing bases."""
    return -(LIP_H + TAB_H) + 0.3 + (TAB_FIT + BUMP + 0.05) / math.tan(math.radians(RAMP_DEG))


def _lid_bump_peak():
    """Upper-flank contact removes vertical clearance and preloads the spring tab."""
    return _bump_peak() + (POCKET_EXTRA + SNAP_PRELOAD) / math.tan(math.radians(RAMP_DEG))


def _tab_positions():
    """(board x, board y, along_x, width) of the snap tabs / recesses.

    Two on the strip-connector wall (board y = IN_Y0, CAD +Y), two on the
    XT60/USB/OBD wall (board y = IN_Y1, CAD -Y), one on each short wall.
    Tabs sit on the lid lip and bump outward into the recesses.

    The strip wall has no room between the connectors: the six wire notches are
    16 mm wide on a 15.3 mm pitch, so they overlap into one slot from board
    x 10.96 to 103.46. The only clear stretches on that wall are its two ends,
    and the right one only fits a short tab.
    """
    return [
        (2.0, IN_Y0, True, 10.0),                       # strip wall, west of the LED1 notch
        (107.0, IN_Y0, True, 5.0),                      # strip wall, east of the LED6 notch
        (38.0, IN_Y1, True, 10.0),                      # between the XT60 and USB windows
        (82.0, IN_Y1, True, 10.0),                      # between the USB window and the OBD notch
        (IN_X0, 66.0, False, TAB_W),                    # left wall, below the antenna zone
        (IN_X1, 62.0, False, TAB_W),                    # right wall, below the microSD
    ]


# ---------------------------------------------------------------- the lid
def make_lid():
    lid = (cq.Workplane("XY").box(OUT_W, OUT_D, LID_T, centered=(True, True, False))
           .edges("|Z").fillet(OUTER_R))
    lip_outer = (cq.Workplane("XY").rect(CAV_W - 2 * FIT, CAV_D - 2 * FIT).extrude(-LIP_H)
                 .edges("|Z").fillet(1.0))
    lip_inner = (cq.Workplane("XY").rect(CAV_W - 2 * FIT - 2 * LIP_T, CAV_D - 2 * FIT - 2 * LIP_T)
                 .extrude(-LIP_H - 1).edges("|Z").fillet(0.5))
    lip = lip_outer.cut(lip_inner).edges("<Z").chamfer(LIP_CHAMFER)
    lid = lid.union(lip)

    # ---- one wire slot over all six strip connectors (open to the +Y edge); per-plug
    # notches 16 wide on a 15.3 pitch overlapped anyway and only left slivers
    # plugs are top-entry and stick up through the lid: cover the whole VH body (board y 1.7..10.3)
    sx0 = placement._strip_x(1) + 3.96 - 8.0
    sx1 = placement._strip_x(6) + 3.96 + 8.0
    notch = (cq.Workplane("XY").center(bx((sx0 + sx1) / 2), OUT_D / 2 - 7.5)
             .rect(sx1 - sx0, 15.0 + 2).extrude(-(LID_T + LIP_H + 2)).translate((0, 0, LID_T + 0.5)))
    lid = lid.cut(notch)
    # ---- wire notch over the OBD connector (JST XH, vertical entry) at the -Y edge
    notch = (cq.Workplane("XY").center(bx(92.0 + 3.75), -OUT_D / 2 + 6.5)
             .rect(15.0, 13.0 + 2).extrude(-(LID_T + LIP_H + 2)).translate((0, 0, LID_T + 0.5)))
    lid = lid.cut(notch)

    # ---- pin holes for BOOT / EN, light holes for the two LEDs
    for ref, d in (("SW1", 3.5), ("SW2", 3.5), ("D5", 2.0), ("D6", 2.0)):
        x, y, *_ = placement.PLACE[ref]
        lid = lid.cut(cq.Workplane("XY").center(bx(x), by(y)).circle(d / 2).extrude(LID_T + 1))

    # ---- vent slots over the strip switch (BTS7002 at board 94,26)
    for i in range(4):
        x = 86.0 + i * 5.0
        lid = lid.cut(cq.Workplane("XY").center(bx(x), by(26.0)).rect(2.4, 14.0).extrude(LID_T + 1))

    # ---- spring tabs rooted directly in the lid; clear the rigid lip behind each tab
    for (cx, cy, along_x, tw) in _tab_positions():
        relief = max(LIP_T, TAB_T) + 2 * TAB_FIT + 1.0
        if along_x:
            sign = 1 if by(cy) > 0 else -1          # board y is flipped in CAD, not just signed
            yc = sign * (CAV_D / 2 - TAB_FIT - TAB_T / 2)
            lid = lid.cut(cq.Workplane("XY").center(bx(cx), yc)
                          .rect(tw + 2 * SLIT, relief).extrude(-LIP_H - 1))
            tab = cq.Workplane("XY").center(bx(cx), yc).rect(tw, TAB_T).extrude(-(LIP_H + TAB_H))
        else:
            sign = 1 if bx(cx) > 0 else -1
            xc = sign * (CAV_W / 2 - TAB_FIT - TAB_T / 2)
            lid = lid.cut(cq.Workplane("XY").center(xc, by(cy))
                          .rect(relief, tw + 2 * SLIT).extrude(-LIP_H - 1))
            tab = cq.Workplane("XY").center(xc, by(cy)).rect(TAB_T, tw).extrude(-(LIP_H + TAB_H))
        bump = _wedge(cx, cy, along_x, tw, -TAB_FIT - 0.05, TAB_FIT + BUMP + 0.05, _lid_bump_peak())
        lid = lid.union(tab).union(bump)

    # ---- labels: build each text on a fresh XY workplane at the lid top so the
    # origin never drifts with the face centroid after previous cuts
    def engrave(txt, x, y, size):
        t = (cq.Workplane("XY").workplane(offset=LID_T).center(x, y)
             .text(txt, size, -0.5, halign="center", valign="center"))
        return t
    lid = lid.cut(engrave("DriftAnalyser v2", bx(55.0), by(36.0), 5.0))
    for i in range(1, 7):
        x = placement._strip_x(i) + 3.96
        lid = lid.cut(engrave(f"LED{i}", bx(x), OUT_D / 2 - 19.0, 3.2))
    lid = lid.cut(engrave("OBD", bx(95.75), -OUT_D / 2 + 17.0, 3.2))
    lid = lid.cut(engrave("12V", bx(17.5), -OUT_D / 2 + 17.0, 3.2))
    lid = lid.cut(engrave("USB", bx(57.0), -OUT_D / 2 + 17.0, 3.2))

    # ---- more lid venting over the hot zone: buck/LDO (board x 40..80, y 40..62)
    for i in range(6):
        x = 44.0 + i * 5.5
        lid = lid.cut(cq.Workplane("XY").center(bx(x), by(52.0)).rect(2.4, 14.0).extrude(LID_T + 1))
    return lid


def main():
    os.makedirs(OUT, exist_ok=True)
    base = make_base()
    lid = make_lid()
    cq.exporters.export(base, os.path.join(OUT, "base.stl"), tolerance=0.02, angularTolerance=0.1)
    # lid STL in print orientation: flipped, top face on the bed, tabs growing up
    lid_print = lid.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, LID_T))
    cq.exporters.export(lid_print, os.path.join(OUT, "lid.stl"), tolerance=0.02, angularTolerance=0.1)
    cq.exporters.export(base, os.path.join(OUT, "base.step"))
    cq.exporters.export(lid, os.path.join(OUT, "lid.step"))

    # assembly STEP: lid seated on the base
    lid_on = lid.translate((0, 0, BASE_H))
    asm = cq.Assembly()
    asm.add(base, name="base", color=cq.Color(0.25, 0.25, 0.28))
    asm.add(lid_on, name="lid", color=cq.Color(0.85, 0.5, 0.1))
    asm.save(os.path.join(OUT, "enclosure.step"))
    # exploded preview for a quick look
    lid_up = lid.translate((0, 0, BASE_H + 25))
    cq.exporters.export(base.union(lid_up), os.path.join(OUT, "preview-iso.svg"),
                        opt={"projectionDir": (1, -1, 0.8), "width": 1400, "height": 1000,
                             "showHidden": False, "marginLeft": 20, "marginTop": 20})
    cq.exporters.export(lid.rotate((0, 0, 0), (1, 0, 0), 180), os.path.join(OUT, "preview-lid-inside.svg"),
                        opt={"projectionDir": (0.3, -0.5, 1), "width": 1400, "height": 1000,
                             "showHidden": False})
    cq.exporters.export(base, os.path.join(OUT, "preview-base-top.svg"),
                        opt={"projectionDir": (0.2, -0.3, 1), "width": 1400, "height": 1000,
                             "showHidden": False})
    print(f"outer {OUT_W:.1f} x {OUT_D:.1f} x {BASE_H + LID_T:.1f} mm, cavity {CAV_W:.1f} x {CAV_D:.1f} x {CAV_H:.1f}")
    print("written:", sorted(os.listdir(OUT)))


if __name__ == "__main__" and "--parts" not in sys.argv:
    main()


# ------------------------------------------------ extra: parts for renders
def make_vh_housing():
    """JST B3P-VH header body (no 3D model in KiCad): 14.8 x 8.6 x 11.5 mm box with
    pin-1 at the local origin, pins along +X at 3.96 pitch, wall toward -Y."""
    body = (cq.Workplane("XY").center(3.96, 0).rect(14.8, 8.6).extrude(11.5)
            .edges("|Z").fillet(0.6))
    for i in range(3):
        body = body.cut(cq.Workplane("XY").center(3.96 * i, 0).rect(2.4, 3.2).extrude(11.5).translate((0, 0, 2.0)))
    return body


def make_missing_connectors():
    """Bodies for parts KiCad has no 3D model for, in KiCad model space of a footprint
    at the board origin: X = board x, Y = -board y, Z up from the board top."""
    def box(x0, x1, y0, y1, h, z0=0.0):
        return (cq.Workplane("XY").center((x0 + x1) / 2, -(y0 + y1) / 2)
                .rect(x1 - x0, y1 - y0).extrude(h).translate((0, 0, z0)))
    j1, _ = placement.PLACE["J1"][:2], None
    xt60 = box(j1[0] - 8.3, j1[0] + 8.3, j1[1] - 2.6, j1[1] + 15.0, 8.2)      # XT60PW-M, plug toward +y edge
    j2 = placement.PLACE["J2"]
    usb = box(j2[0] - 4.5, j2[0] + 4.5, j2[1] - 4.5, j2[1] + 4.2, 3.2)          # USB-C HRO, opening toward +y edge
    j5 = placement.PLACE["J5"]
    sd = box(j5[0] - 8.5, j5[0] + 8.5, j5[1] - 7.5, j5[1] + 7.5, 1.9)           # microSD DM3BT
    return xt60.union(usb).union(sd)


def export_render_parts():
    os.makedirs(OUT, exist_ok=True)
    cq.exporters.export(make_missing_connectors(), os.path.join(OUT, "connectors.step"))
    cq.exporters.export(make_base(), os.path.join(OUT, "base.step"))
    cq.exporters.export(make_lid(), os.path.join(OUT, "lid.step"))
    cq.exporters.export(make_vh_housing(), os.path.join(OUT, "vh3.step"))
    print("render parts written")


if __name__ == "__main__" and "--parts" in sys.argv:
    export_render_parts()
