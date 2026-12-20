"""Export a separate FDM fit-check enclosure; preserve the aluminium/Fusion model.

Run from L8: enclosure/.venv/bin/python enclosure/v3/print_h2s_asa.py
"""
import hashlib
import json
from pathlib import Path

import cadquery as cq
import vtk

import enclosure_v3 as model
import render_v3 as render

OUT = Path(__file__).parent / "print-h2s-asa"


def on_bed(part):
    bb = part.val().BoundingBox()
    return part.translate((-bb.xmin, -bb.ymin, -bb.zmin))


def export_part(name, part):
    assert part.val().isValid() and len(part.solids().vals()) == 1, name
    placed = on_bed(part)
    path = OUT / (name + ".stl")
    cq.exporters.export(placed, str(path), tolerance=0.025, angularTolerance=0.1)
    reader = vtk.vtkSTLReader()
    reader.SetFileName(str(path))
    reader.Update()
    mesh = reader.GetOutput()
    edges = vtk.vtkFeatureEdges()
    edges.SetInputData(mesh)
    edges.BoundaryEdgesOn()
    edges.NonManifoldEdgesOn()
    edges.FeatureEdgesOff()
    edges.ManifoldEdgesOff()
    edges.Update()
    assert edges.GetOutput().GetNumberOfCells() == 0, f"Open/non-manifold mesh: {name}"
    bounds = mesh.GetBounds()
    assert abs(bounds[4]) < 1e-6
    return placed, {
        "valid_solid": True,
        "solids": 1,
        "open_or_nonmanifold_edges": 0,
        "triangles": mesh.GetNumberOfCells(),
        "dimensions_mm": [round(bounds[i+1] - bounds[i], 3) for i in (0, 2, 4)],
        "volume_mm3": placed.val().Volume(),
        "minimum_z_mm": bounds[4],
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def main():
    OUT.mkdir(exist_ok=True)
    model.LOC_FIT = 0.20
    model.LOC_TOP_GAP = 0.30
    model.TAP_D = 2.7
    model.USB_OPENING = False
    # ASA does not replace the metal heat spreader. Omit plastic imitations of
    # its thermal pedestals, retaining PCB standoffs and the 3 mm floor clearance.
    model.PEDESTALS = []
    base = model.make_base()
    # A capsule slot clips the corners of the rectangular USB plug overmold.
    # Use a 14 x 8.5 mm rounded rectangle (R1.5) instead.
    usb_center_z = model.T + 1.6
    usb_cut = model.box(model.J3_X - 7, model.J3_X + 7,
                        model.BH + model.CLR - 1, model.Y1 + 1,
                        usb_center_z - 4.25, usb_center_z + 4.25).edges("|Y").fillet(1.5)
    base = base.cut(usb_cut)
    lid = model.make_lid()
    # FDM clearance around the original 22 mm cup / 15.9 mm sleeve.
    for sx, sy in model.STUDS.values():
        lid = lid.cut(model.cyl(sx, sy, model.Z_SEAM - 1, model.Z_POCKET, 22.6))
        lid = lid.cut(model.cyl(sx, sy, model.Z_SEAM - 1,
                                model.Z_LID_TOP + model.STUD_BOSS_H + 1, 16.5))
    overlap = base.val().intersect(lid.val()).Volume()
    assert overlap < 1e-5, f"Seated interference: {overlap}"
    # Clearance of the modelled plug with the newly opened rear wall.
    plug, _ = model.make_usb_plug()
    plug_overlap = base.val().intersect(plug.val()).Volume()
    assert plug_overlap < 1e-5, f"USB plug interference: {plug_overlap}"
    placed_base, base_info = export_part("L8-v3-ASA-base", base)
    placed_lid, lid_info = export_part("L8-v3-ASA-lid", lid)
    result = {
        "purpose": "FDM fit-check prototype; not thermally validated",
        "printer": "Bambu Lab H2S", "material": "ASA", "assumed_nozzle_mm": 0.4,
        "locator_radial_clearance_mm": model.LOC_FIT,
        "locator_axial_clearance_mm": model.LOC_TOP_GAP,
        "m3_pilot_diameter_mm": model.TAP_D,
        "usb_opening": True, "usb_opening_mm": [14, 8.5], "thermal_pedestals": False,
        "seated_intersection_mm3": overlap,
        "modelled_usb_plug_intersection_mm3": plug_overlap,
        "parts": {"base": base_info, "lid": lid_info},
    }
    (OUT / "geometry-check.json").write_text(json.dumps(result, indent=2) + "\n")
    assembly = cq.Assembly(name="L8_v3_ASA_fit_check")
    assembly.add(base, name="base")
    assembly.add(lid, name="lid")
    assembly.save(str(OUT / "L8-v3-ASA-assembly.step"))
    # Two upright parts: base on its floor; lid on its flat mating face.
    actors = [render._actor(str(OUT / "L8-v3-ASA-base.stl"), (0.22, 0.25, 0.29)),
              render._actor(str(OUT / "L8-v3-ASA-lid.stl"), (0.45, 0.49, 0.54), (110, 0, 0))]
    render._shot(actors, str(OUT / "print-orientation.png"),
                 (260, -190, 210), (96, 60, 8), 1.15)
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
