"""Rebuild the L8-v3 enclosure with native Fusion sketches and timeline features.

Run through mcp_client.py with a small stage entry script. All lengths in source.json
and expressions below are mm; Fusion internal coordinates are cm. Purchased parts
are imported reference geometry. The base and lid are never imported as working parts.
"""
import json
import math
from pathlib import Path
import re

import adsk.core as C
import adsk.fusion as F

HERE = Path(__file__).resolve().parent
SOURCE = json.loads((HERE / "source.json").read_text())
DOCUMENT_ID = "urn:adsk.wipprod:dm.lineage:ULExQr83S5GP2-zTYin-Ww"
NAMES = set(SOURCE["parameters"])
DERIVED = {
    "Z_PCB_BOT": "FLOOR + STANDOFF", "T": "Z_PCB_BOT + PCB_T",
    "Z_SEAM": "T + REAR_H", "Z_LID_TOP": "Z_SEAM + LID_T",
    "Z_POCKET": "T + 14.8 mm", "HOOD_TOP": "T + J1_H + HOOD_CLR + HOOD_T",
    "X0": "-CLR - WALL", "X1": "BW + CLR + WALL",
    "Y0": "FRONT_OUT", "Y1": "BH + CLR + WALL", "HOOD_Y1": "23 mm + HOOD_BACK",
    "HOOD_YB": "HOOD_Y1 + HOOD_T - 2.5 mm",
    "LOC_DX": "X1 - X0 + 2 * PIL_OFF", "LOC_DY": "108 mm",
    "LOC_SPAN": "sqrt(LOC_DX * LOC_DX + LOC_DY * LOC_DY)",
}
NAMES.update(DERIVED)


def expr(value):
    if isinstance(value, (float, int)):
        return f"{value:.12g} mm"
    return re.sub(r"\b[A-Z][A-Z0-9_]*\b", lambda m: "l8_" + m[0] if m[0] in NAMES else m[0], value)


def vi(value):
    return C.ValueInput.createByString(expr(value))


def coll(items):
    result = C.ObjectCollection.create()
    for item in items:
        result.add(item)
    return result


def context():
    app = C.Application.get()
    doc = app.activeDocument
    if not doc or not doc.dataFile or doc.dataFile.id != DOCUMENT_ID:
        raise RuntimeError("Activate the user's saved L8-v3 document before running this script.")
    design = F.Design.cast(app.activeProduct)
    if not design:
        raise RuntimeError("The active product must be the Fusion Design workspace.")
    return app, design


def number(value):
    _, design = context()
    return design.unitsManager.evaluateExpression(expr(value), "mm")


def setup():
    _, design = context()
    if design.rootComponent.bRepBodies.count or design.rootComponent.occurrences.count:
        raise RuntimeError("Initial setup expects the empty L8-v3 document.")
    design.designType = F.DesignTypes.ParametricDesignType
    design.designIntent = F.DesignIntentTypes.HybridDesignIntentType
    for name, value in SOURCE["parameters"].items():
        if not design.userParameters.itemByName("l8_" + name):
            design.userParameters.add("l8_" + name, vi(value), "mm", "L8-v3 source dimension (mm)")
    for name, value in DERIVED.items():
        if not design.userParameters.itemByName("l8_" + name):
            design.userParameters.add("l8_" + name, vi(value), "mm", "L8-v3 derived dimension")
    print("Native parameters created:", design.userParameters.count)


class Builder:
    def __init__(self, name):
        self.app, self.design = context()
        root = self.design.rootComponent
        if any(o.component.name == name for o in root.occurrences):
            raise RuntimeError(f"Component {name} already exists; refusing to overwrite it.")
        occurrence = root.occurrences.addNewComponent(C.Matrix3D.create())
        self.comp = occurrence.component
        self.comp.name = name
        self.comp.attributes.add("L8", "generated", "native-enclosure-v1")

    def sketch(self, axis, offset, name):
        plane = {"Z": self.comp.xYConstructionPlane, "X": self.comp.yZConstructionPlane,
                 "Y": self.comp.xZConstructionPlane}[axis]
        normal_sign = getattr(plane.geometry.normal, axis.lower())
        if abs(number(offset)) > 1e-9 or isinstance(offset, str):
            plane_input = self.comp.constructionPlanes.createInput()
            plane_input.setByOffset(plane, vi(f"{normal_sign:g} * ({expr(offset)})"))
            plane = self.comp.constructionPlanes.add(plane_input)
            plane.name = name + " plane"
        sk = self.comp.sketches.add(plane)
        sk.name = name + " profile"
        sk.isComputeDeferred = False
        return sk, normal_sign

    def coord(self, sk, point, axis, value):
        v = number(value)
        if abs(v) < 1e-9:
            method = sk.geometricConstraints.addVerticalPoints if axis == 0 else sk.geometricConstraints.addHorizontalPoints
            method(sk.originPoint, point)
        else:
            orientation = F.DimensionOrientations.HorizontalDimensionOrientation if axis == 0 else F.DimensionOrientations.VerticalDimensionOrientation
            dimension = sk.sketchDimensions.addDistanceDimension(
                sk.originPoint, point, orientation, C.Point3D.create(point.geometry.x + .3, point.geometry.y + .3, 0))
            dimension.parameter.expression = expr(value) if v > 0 else "-(" + expr(value) + ")"

    def uv(self, sk, world):
        origin = sk.sketchToModelSpace(C.Point3D.create(0, 0, 0))
        axes = [sk.sketchToModelSpace(C.Point3D.create(1, 0, 0)),
                sk.sketchToModelSpace(C.Point3D.create(0, 1, 0))]
        result = []
        for end in axes:
            vec = origin.vectorTo(end)
            coefficients = (vec.x, vec.y, vec.z)
            terms = [f"{a:g} * ({expr(w)})" for a, w in zip(coefficients, world) if abs(a) > 1e-8]
            result.append(" + ".join(terms) or "0 mm")
        return result

    def point(self, sk, u, v):
        if abs(number(u)) < 1e-9 and abs(number(v)) < 1e-9:
            return sk.originPoint
        point = sk.sketchPoints.add(C.Point3D.create(number(u), number(v), 0))
        self.coord(sk, point, 0, u)
        self.coord(sk, point, 1, v)
        return point

    def polygon(self, points, axis, start, end, name):
        sk, sign = self.sketch(axis, start, name)
        coords = [self.uv(sk, p) for p in points]
        pts = [sk.sketchPoints.add(C.Point3D.create(number(u), number(v), 0)) for u, v in coords]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            sk.sketchCurves.sketchLines.addByTwoPoints(a, b)
        for axis_index in (0, 1):
            known = {}
            for point, values in zip(pts, coords):
                value = values[axis_index]
                key = round(number(value), 9)
                if key in known:
                    method = sk.geometricConstraints.addVerticalPoints if axis_index == 0 else sk.geometricConstraints.addHorizontalPoints
                    method(known[key], point)
                else:
                    self.coord(sk, point, axis_index, value)
                    known[key] = point
        return self.extrude(sk, sign, start, end, name)

    def extrude(self, sk, sign, start, end, name):
        sk.isComputeDeferred = False
        if sk.profiles.count != 1:
            raise RuntimeError(f"{name}: expected one closed profile, got {sk.profiles.count}")
        inp = self.comp.features.extrudeFeatures.createInput(sk.profiles.item(0), F.FeatureOperations.NewBodyFeatureOperation)
        direction = F.ExtentDirections.PositiveExtentDirection if sign > 0 else F.ExtentDirections.NegativeExtentDirection
        inp.setOneSideExtent(F.DistanceExtentDefinition.create(vi(f"({expr(end)}) - ({expr(start)})")), direction)
        feature = self.comp.features.extrudeFeatures.add(inp)
        feature.name = name
        sk.isVisible = False
        if sk.referencePlane.objectType == F.ConstructionPlane.classType():
            sk.referencePlane.isLightBulbOn = False
        body = feature.bodies.item(0)
        body.name = name
        return body

    def box(self, x0, x1, y0, y1, z0, z1, name, radius=None):
        # Inputs use KiCad board coordinates: CAD Y = -board Y.
        points = [(x0, f"-({expr(y1)})", 0), (x1, f"-({expr(y1)})", 0),
                  (x1, f"-({expr(y0)})", 0), (x0, f"-({expr(y0)})", 0)]
        body = self.polygon(points, "Z", z0, z1, name)
        if radius is not None:
            edges = [e for e in body.edges if e.startVertex and e.endVertex
                     and abs(e.startVertex.geometry.x - e.endVertex.geometry.x) < 1e-7
                     and abs(e.startVertex.geometry.y - e.endVertex.geometry.y) < 1e-7
                     and abs(e.startVertex.geometry.z - e.endVertex.geometry.z) > 1e-7]
            body = self.fillet(body, edges, radius, name + " corner radii")
        return body

    def cylinder(self, x, y, z0, z1, diameter, name, axis="Z"):
        # For X cylinders x is unused; y is board y, and z0/z1 are X extents;
        # pass the world Z coordinate through x. The public x_cylinder wrapper clarifies this.
        sk, sign = self.sketch(axis, z0, name)
        world = (x, f"-({expr(y)})", 0) if axis == "Z" else (0, f"-({expr(y)})", x)
        center = self.point(sk, *self.uv(sk, world))
        circle = sk.sketchCurves.sketchCircles.addByCenterRadius(center, number(diameter) / 2)
        dim = sk.sketchDimensions.addDiameterDimension(circle, C.Point3D.create(center.geometry.x + .5, center.geometry.y + .5, 0))
        dim.parameter.expression = expr(diameter)
        return self.extrude(sk, sign, z0, z1, name)

    def x_cylinder(self, x0, x1, y, z, diameter, name):
        return self.cylinder(z, y, x0, x1, diameter, name, axis="X")

    def combine(self, target, tools, name, operation=F.FeatureOperations.JoinFeatureOperation):
        if not isinstance(tools, (list, tuple)):
            tools = [tools]
        inp = self.comp.features.combineFeatures.createInput(target, coll(tools))
        inp.operation = operation
        inp.isKeepToolBodies = False
        feature = self.comp.features.combineFeatures.add(inp)
        feature.name = name
        return feature.bodies.item(0)

    def cut(self, target, tool, name):
        return self.combine(target, tool, name, F.FeatureOperations.CutFeatureOperation)

    def fillet(self, body, edges, radius, name):
        inp = self.comp.features.filletFeatures.createInput()
        inp.edgeSetInputs.addConstantRadiusEdgeSet(coll(edges), vi(radius), False)
        feature = self.comp.features.filletFeatures.add(inp)
        feature.name = name
        return feature.bodies.item(0)

    def pilasters(self, body, z0, z1):
        for y in SOURCE["lid_screw_y"]:
            for side, x, wall in ((-1, "X0 - PIL_OFF", "X0"), (1, "X1 + PIL_OFF", "X1")):
                name = f"M3 lug {'L' if side < 0 else 'R'} {y:g}"
                body = self.combine(body, self.cylinder(x, y, z0, z1, "PIL_D", name + " round"), name)
                a, b = (x, wall + " + 1 mm") if side < 0 else (wall + " - 1 mm", x)
                bridge = self.box(a, b, f"{y} mm - PIL_D/2", f"{y} mm + PIL_D/2", z0, z1, name + " bridge")
                body = self.combine(body, bridge, name + " bridge join")
        return body

    def j1_cuts(self, body, z_from, top_pockets, top_window):
        pocket_start = z_from if number(z_from) > number("T") else "T"
        window_start = z_from if number(z_from) > number("T + 2 mm - J1_FIT") else "T + 2 mm - J1_FIT"
        cuts = [
            ("J1_X - J1_FL_W/2 - J1_FIT", "J1_X + J1_FL_W/2 + J1_FIT", -2, "FRONT_IN + 0.1 mm", pocket_start, top_pockets, "J1 inner flange recess"),
            ("J1_X - J1_FL_W/2 - J1_FIT", "J1_X + J1_FL_W/2 + J1_FIT", "FRONT_OUT - 0.1 mm", -3, pocket_start, top_pockets, "J1 outer flange recess"),
            ("J1_X - J1_SH_W/2 - J1_FIT", "J1_X + J1_SH_W/2 + J1_FIT", -3.1, -1.9, window_start, top_window, "J1 connector aperture"),
        ]
        for args in cuts:
            body = self.cut(body, self.box(*args), args[-1] + " cut")
        return body


def build_base():
    b = Builder("Base - native")
    body = b.box("X0", "X1", "Y0", "Y1", 0, "Z_SEAM", "Base blank", "OUT_R")
    body = b.pilasters(body, 0, "Z_SEAM")
    for y in SOURCE["ear_y"]:
        for side, wall in ((-1, "X0"), (1, "X1")):
            name = f"M5 mounting ear {'L' if side < 0 else 'R'} {y:g}"
            x0, x1 = (wall + " - EAR_L", wall) if side < 0 else (wall, wall + " + EAR_L")
            ear = b.box(x0, x1, f"{y} mm - EAR_W/2", f"{y} mm + EAR_W/2", 0, "EAR_T", name, 2.5)
            body = b.combine(body, ear, name + " join")
            hole = b.cylinder(f"{wall} + ({side})*EAR_L/2", y, -1, "EAR_T + 1 mm", "EAR_HOLE", name + " drill")
            body = b.cut(body, hole, name + " hole")
    cavity = b.box("-CLR", "BW + CLR", "-CLR", "BH + CLR", "FLOOR", "Z_SEAM + 1 mm", "Main cavity tool", "CAV_R")
    body = b.cut(body, cavity, "Hollow base")
    for i, (x, y) in enumerate(SOURCE["holes"], 1):
        boss = b.cylinder(x, y, "FLOOR - 0.5 mm", "Z_PCB_BOT", "STANDOFF_D", f"PCB standoff {i}")
        body = b.combine(body, boss, f"Join PCB standoff {i}")
        hole = b.cylinder(x, y, "FLOOR - 2 mm", "Z_PCB_BOT + 1 mm", "TAP_D", f"PCB M3 drill {i}")
        body = b.cut(body, hole, f"PCB mounting thread core {i}")
    for i, (x0, x1, y0, y1) in enumerate(SOURCE["pedestals"], 1):
        pedestal = b.box(x0, x1, y0, y1, "FLOOR - 0.5 mm", "Z_PCB_BOT - PAD_T", f"Heat pedestal {i}", 1)
        body = b.combine(body, pedestal, f"Join heat pedestal {i}")
    body = b.j1_cuts(body, 0, "Z_SEAM + 1 mm", "Z_SEAM + 1 mm")
    outer = b.box("X0 + WALL/2 - GASKET_W/2", "X1 - WALL/2 + GASKET_W/2",
                  "(FRONT_IN + FRONT_OUT)/2 - GASKET_W/2", "Y1 - WALL/2 + GASKET_W/2",
                  "Z_SEAM - GASKET_D", "Z_SEAM + 1 mm", "Seal groove outer tool", "2 mm + GASKET_W/2")
    inner = b.box("X0 + WALL/2 + GASKET_W/2", "X1 - WALL/2 - GASKET_W/2",
                  "(FRONT_IN + FRONT_OUT)/2 + GASKET_W/2", "Y1 - WALL/2 - GASKET_W/2",
                  "Z_SEAM - GASKET_D - 1 mm", "Z_SEAM + 2 mm", "Seal groove inner tool", "2 mm - GASKET_W/2")
    groove = b.cut(outer, inner, "Seal groove ring")
    body = b.cut(body, groove, "Seam seal groove")
    for i, (x, y) in enumerate((("X0 - PIL_OFF", 2), ("X1 + PIL_OFF", 110)), 1):
        collar = b.cylinder(x, y, "Z_SEAM - 0.5 mm", "Z_SEAM + LOC_H", "LOC_D", f"Locator {i}")
        top = number("Z_SEAM + LOC_H")
        edges = [e for e in collar.edges if abs(e.boundingBox.minPoint.z-top)<1e-6 and abs(e.boundingBox.maxPoint.z-top)<1e-6]
        inp = b.comp.features.chamferFeatures.createInput(coll(edges), False)
        inp.setToEqualDistance(vi("LOC_CHAMFER"))
        feature = b.comp.features.chamferFeatures.add(inp)
        feature.name = f"Locator {i} lead-in"
        body = b.combine(body, feature.bodies.item(0), f"Join locator {i}")
    for y in SOURCE["lid_screw_y"]:
        for x in ("X0 - PIL_OFF", "X1 + PIL_OFF"):
            hole = b.cylinder(x, y, "Z_SEAM - 12 mm", "Z_SEAM + LOC_H + 1 mm", "TAP_D", f"Lid M3 tap drill {x} {y}")
            body = b.cut(body, hole, f"Lid thread core {x} {y}")
    body = b.cut(body, b.x_cylinder("BW", "X1 + 1 mm", SOURCE["ufl_xy"][1], "T + SMA_Z", "SMA_HOLE", "SMA drill"), "SMA wall opening")
    body = b.cut(body, b.x_cylinder("X1 - 0.5 mm", "X1 + 1 mm", SOURCE["ufl_xy"][1], "T + SMA_Z", 12, "SMA spot-face tool"), "SMA outside spot face")
    body.name = "Base"
    print("Base built; volume mm3:", body.volume * 1000, "bodies:", b.comp.bRepBodies.count)


def build_lid():
    b = Builder("Lid - native")
    body = b.box("X0", "X1", "Y0", "Y1", "Z_SEAM", "Z_LID_TOP", "Lid plate", "OUT_R")
    points = [(0, "-Y0", "Z_SEAM"), (0, "-Y0", "HOOD_TOP"),
              (0, "-HOOD_YB", "HOOD_TOP"), (0, "-(HOOD_YB + HOOD_SLOPE)", "Z_LID_TOP"),
              (0, "-(HOOD_YB + HOOD_SLOPE)", "Z_SEAM")]
    hood = b.polygon(points, "X", "X0", "X1", "Connector hood side profile")
    envelope = b.box("X0", "X1", "Y0", "Y1", "Z_SEAM", "HOOD_TOP + 1 mm", "Hood outline envelope", "OUT_R")
    hood = b.combine(hood, envelope, "Trim hood to rounded outline", F.FeatureOperations.IntersectFeatureOperation)
    body = b.combine(body, hood, "Join connector hood")
    top = number("HOOD_TOP")
    edges = {}
    for face in body.faces:
        if abs(face.boundingBox.minPoint.z-top)<1e-6 and abs(face.boundingBox.maxPoint.z-top)<1e-6:
            for edge in face.edges:
                edges[edge.entityToken] = edge
    body = b.fillet(body, list(edges.values()), 1.5, "Hood roof edge fillet")
    cavity = b.box("-CLR", "BW + CLR", "-CLR", "HOOD_Y1", "Z_SEAM - 1 mm", "HOOD_TOP - HOOD_T", "Hood interior tool", "CAV_R")
    body = b.cut(body, cavity, "Hollow connector hood")
    body = b.j1_cuts(body, "Z_SEAM - 1 mm", "T + 27.4 mm + J1_FIT", "T + 25 mm + J1_FIT")
    body = b.pilasters(body, "Z_SEAM", "Z_LID_TOP")
    for y in SOURCE["lid_screw_y"]:
        for x in ("X0 - PIL_OFF", "X1 + PIL_OFF"):
            hole = b.cylinder(x, y, "Z_SEAM - 1 mm", "Z_LID_TOP + 1 mm", "CLEAR_D", f"Lid clearance drill {x} {y}")
            body = b.cut(body, hole, f"M3 clearance hole {x} {y}")
    socket = b.cylinder("X0 - PIL_OFF", 2, "Z_SEAM - 0.1 mm", "Z_SEAM + LOC_H + LOC_TOP_GAP", "LOC_D + 2*LOC_FIT", "Round locator socket tool")
    body = b.cut(body, socket, "Round locator socket")
    # A capsule along the diagonal accommodates centre-distance tolerance.
    dx, dy = "LOC_RELIEF/2 * LOC_DX/LOC_SPAN", "LOC_RELIEF/2 * LOC_DY/LOC_SPAN"
    radius = "LOC_D/2 + LOC_FIT"
    ax, ay = f"X1 + PIL_OFF - ({dx})", f"110 mm - ({dy})"
    bx, by = f"X1 + PIL_OFF + ({dx})", f"110 mm + ({dy})"
    circles = [b.cylinder(x, y, "Z_SEAM - 0.1 mm", "Z_SEAM + LOC_H + LOC_TOP_GAP", "LOC_D + 2*LOC_FIT", f"Relieved locator end {i}") for i,(x,y) in enumerate(((ax,ay),(bx,by)),1)]
    px, py = f"({radius})*LOC_DY/LOC_SPAN", f"-({radius})*LOC_DX/LOC_SPAN"
    points = [(f"({x}) + ({sign})*({px})", f"-(({y}) + ({sign})*({py}))", 0)
              for x,y,sign in ((ax,ay,1),(bx,by,1),(bx,by,-1),(ax,ay,-1))]
    bridge = b.polygon(points, "Z", "Z_SEAM - 0.1 mm", "Z_SEAM + LOC_H + LOC_TOP_GAP", "Relieved locator middle")
    socket = b.combine(circles[0], [circles[1], bridge], "Relieved locator capsule")
    body = b.cut(body, socket, "Relieved locator socket")
    for ref,(x,y) in SOURCE["studs"].items():
        boss = b.cylinder(x,y,"Z_LID_TOP - 0.5 mm","Z_LID_TOP + STUD_BOSS_H","STUD_BOSS_D",ref+" terminal boss")
        body = b.combine(body,boss,ref+" boss join")
        pocket = b.cylinder(x,y,"Z_SEAM - 1 mm","Z_POCKET","POCKET_D",ref+" insulation cup pocket tool")
        body = b.cut(body,pocket,ref+" insulation cup pocket")
        hole = b.cylinder(x,y,"Z_SEAM - 1 mm","Z_LID_TOP + STUD_BOSS_H + 1 mm","SLEEVE_OD",ref+" sleeve hole tool")
        body = b.cut(body,hole,ref+" insulating sleeve bore")
    body.name = "Lid"
    print("Lid built; volume mm3:",body.volume*1000,"bodies:",b.comp.bRepBodies.count)


def inspect_model():
    _,design=context()
    items=[]
    for occurrence in design.rootComponent.occurrences:
        comp=occurrence.component
        items.append({"component":comp.name,"bodies":comp.bRepBodies.count,"sketches":comp.sketches.count,
                      "volumes_mm3":[body.volume*1000 for body in comp.bRepBodies]})
    unhealthy=[]
    for i in range(design.timeline.count):
        item=design.timeline.item(i)
        if item.healthState in (F.FeatureHealthStates.WarningFeatureHealthState, F.FeatureHealthStates.ErrorFeatureHealthState):
            unhealthy.append({"name":item.name,"message":item.errorOrWarningMessage})
    print(json.dumps({"components":items,"timeline":design.timeline.count,"parameters":design.userParameters.count,
                      "unhealthy":unhealthy},ensure_ascii=False))


def import_hardware():
    app, design = context()
    if any(o.component.name == "PCB and hardware - reference" for o in design.rootComponent.occurrences):
        raise RuntimeError("Reference hardware is already present.")
    occurrence = design.rootComponent.occurrences.addNewComponent(C.Matrix3D.create())
    occurrence.component.name = "PCB and hardware - reference"
    occurrence.component.attributes.add("L8", "generated", "reference-hardware-v1")
    options = app.importManager.createSTEPImportOptions(str(HERE / "reference" / "hardware.step"))
    options.isViewFit = False
    imported = app.importManager.importToTarget2(options, occurrence.component)
    if imported is None:
        raise RuntimeError("Hardware STEP import failed.")
    print("Reference hardware imported:", imported.count, "objects")


def export_model():
    app, design = context()
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    manager = design.exportManager
    for name, filename in (("Base - native", "base.step"), ("Lid - native", "lid.step")):
        comp = next(o.component for o in design.rootComponent.occurrences if o.component.name == name)
        if not manager.execute(manager.createSTEPExportOptions(str(out / filename), comp)):
            raise RuntimeError("Could not export " + filename)
    if not manager.execute(manager.createFusionArchiveExportOptions(str(out / "L8-v3.f3d"))):
        raise RuntimeError("Could not export the native Fusion archive.")
    print("Exported native archive and both STEP parts to", str(out))


def finish_view():
    app, design = context()
    material_library = app.materialLibraries.itemByName("Fusion Material Library")
    material = next((m for m in material_library.materials if m.name == "Aluminum 6061"), None)
    if material is None:
        material = next((m for m in material_library.materials if m.name.startswith("Aluminum")), None)
    for name, color in (("Base - native", (145, 150, 156)), ("Lid - native", (165, 170, 177))):
        comp = next(o.component for o in design.rootComponent.occurrences if o.component.name == name)
        body = comp.bRepBodies.item(0)
        # Appearance only: keep the material specification separate from the finish.
        original_appearance = body.appearance
        appearance = design.appearances.itemByName("L8 graphite " + body.name)
        if appearance is None:
            appearance = design.appearances.addByCopy(original_appearance, "L8 graphite " + body.name)
        appearance.appearanceProperties.itemById("metal_f0").value = C.Color.create(*color, 255)
        if material:
            body.material = material
        body.appearance = appearance
    if design.timeline.timelineGroups.count == 1:  # imported hardware already has a group
        for start, end, name in ((198, 340, "Lid - native features"), (0, 197, "Base - native features")):
            group = design.timeline.timelineGroups.add(start, end)
            group.name = name
            group.isCollapsed = True
    design.activateRootComponent()
    app.activeViewport.visualStyle = C.VisualStyles.ShadedWithVisibleEdgesOnlyVisualStyle
    camera = app.activeViewport.camera
    camera.cameraType = C.CameraTypes.OrthographicCameraType
    camera.target = C.Point3D.create(2.75, -5.6, 2.2)
    camera.eye = C.Point3D.create(18, -26, 20)
    camera.upVector = C.Vector3D.create(0, 0, 1)
    camera.viewExtents = 15
    camera.isSmoothTransition = False
    app.activeViewport.camera = camera
    app.activeViewport.refresh()
    print("View arranged; material:", material.name if material else "unchanged")


def check_parameter_updates():
    _, design = context()
    lid = next(o.component for o in design.rootComponent.occurrences if o.component.name == "Lid - native")
    baseline = lid.bRepBodies.item(0).volume
    for name, value in (("l8_LOC_FIT", "0.08 mm"), ("l8_LID_T", "4.5 mm")):
        parameter = design.userParameters.itemByName(name)
        old = parameter.expression
        parameter.expression = value
        design.computeAll()
        changed = lid.bRepBodies.item(0).volume
        parameter.expression = old
        design.computeAll()
        restored = lid.bRepBodies.item(0).volume
        if abs(changed-baseline) < 1e-7 or abs(restored-baseline) > 1e-6:
            raise RuntimeError("Parameter update/restore check failed: " + name)
        print(name, "changed volume mm3:", changed*1000, "restored:", restored*1000)
    inspect_model()
