# v3 enclosure concept, second pass (updated 2026-10-19)

Generator `enclosure/v3/enclosure_v3.py` (CadQuery), renders `enclosure/v3/render_v3.py` (VTK).
Run: `enclosure/.venv/bin/python enclosure/v3/enclosure_v3.py` (~20 s; `--no-render` skips PNGs, `--clash` runs the clash check).
Fitted to the routed board (`PCB/v3/driftanalyser-v3.kicad_pcb`, commit 8f96087, 55 × 112).
`out/board.step` is a kicad-cli export (`--subst-models`) of a temp copy of that board; U1 and J3 have no 3D model in this KiCad install, so they are drawn as blocks from their F.Fab outlines, like the switches and J1. The da3 REDCUBE footprint has no 3D model, so both blocks are drawn here (13.0 square, 13.5 high).
Board.step re-exported 2026-10-18 from a temp copy of PCB/v3 (`kicad-cli` is at /Applications/KiCad/KiCad.app/Contents/MacOS/).

## Lid registration in XY (2026-10-19)

The flat seam previously had no geometric registration: without the screws, the lid could
slide across the base. The M3 screw clearance holes also allowed movement before tightening.
Two integral collars now locate the lid on the diagonal screw pilasters, outside the gasket:

- Collar centres in board coordinates: (-8.0, 2.0) and (63.0, 110.0).
- Collars: 6.0 mm diameter, 2.0 mm above the seam, 0.3 mm tip chamfer; M3 tapped bores continue through them.
- First lid socket: 6.10 mm diameter. Second socket: 6.40 x 6.10 mm slot along the line joining
  the collars, allowing 0.15 mm extra centre-distance tolerance each way without freeing rotation.
- Both sockets are 2.20 mm deep, leaving 0.20 mm above the collars and 1.80 mm of lid material
  under the screw heads. The lid therefore seats on the flat seam, rather than on the collar tips.
- Nominal radial clearance is 0.05 mm per side (0.10 mm total translational travel with no rotation).
  Screws provide the final clamp. This is a nominal fit for the milled aluminium concept;
  actual fit still depends on machining tolerances and surface finish. A printed prototype needs
  its own clearance calibration; the model does not establish a measured physical fit.

Geometry checks: base and lid are valid single solids; seated position and offsets of +/-0.045 mm
along either axis have no overlap. Offsets of +/-0.060 mm along either axis and rotations of
+/-0.1 degrees about the first collar are blocked. Vertical withdrawal is clear, and a 2.1 mm
lift releases the collars. Updated base and lid must be used together.
The full assembly and mated-board clash checks are clean apart from the documented intentional
thread and header overlaps. STEP, STL and enclosure renders were regenerated.
`out/render-lid-inside.png` shows the two locating sockets from below.

## Size
| | mm |
|---|---|
| body | 64.0 × 120.5 (was 64.0 × 108.5) |
| over lid-screw pilasters and ears | 88.0 × 120.5 |
| rear (base + flat lid) | 25.1 high |
| hood over J1 | 41.0 high |
| boot tops (both terminals) | 45.7 |
| lug/boot past the rear wall | J5 boot ~10, J2 flush; cables continue to the rear |
| plug + loom out of the front | ~40 + cable |

## Power terminals: Wurth 7461059 REDCUBE (2026-10-18)
Stack, bottom to top, same at J2 and J5:
1. REDCUBE block 13.0 sq x 13.5 (board top T to T+13.5), M6 thread from the top, drawn bore 12.5 deep (read off the section on the drawing, runs ~full height; not a stated number).
2. Brass riser, 12 OD / 6.4 ID, 6.8 high (T+13.5 to T+20.3). Carries the current from the block face to the lug.
3. Ring lug 1.6, washer 1.2, M6 x 20 bolt (head 4 high). Thread engagement 10.4 mm (1.5 d = 9), tip stays 2.1 above the thread bottom. Tightening torque limit is the Wurth 3.9 N*m, below normal M6 torque, so use A2-70 or 8.8 and a torque wrench; add a spring/Nord-Lock washer.
4. PA66/PEEK insulating cup + sleeve in the lid: wall 22 OD / 19.6 ID round the block, roof 1.1 over the block top (0.2 gap), tube 16 OD / 12.4 ID through the 4 mm lid, flange 22 on the boss, two anti-rotation fingers either side of the tongue (unchanged), red / black boot on the flange.
Lid: 22.2 pocket from the underside up to T+14.8 (block pokes 1.0 above the T+12.5 seam). Radial gap block corner to cup 0.6, to lid wall 1.9. The lid is unchanged on top, so all heights, boots, and the hood are as before.

Why not the lug directly on the block top: the block top is T+13.5, inside the lid (T+12.5..T+16.5); the cable would have to leave through a notch in the lid, across the seam O-ring line and over the base wall. A short stud instead of a riser puts the current through the M6 thread, so the riser it is.
Gaps (measured on the solids, unchanged): centres 31.9, ring lug to ring lug 17.9, bolt head to bolt head 21.2, boot to boot 7.9. Lug to lid 1.8, riser to lid 1.75 (through the sleeve). J5 boot sticks out 9.8 past the rear wall (boot to y+30 vs wall at 116.5), J2 flush.
Clash check (`--clash`): clean, only overlaps are screws in tap holes and bolts in the block threads.

Bare board with all mating parts: `out/render-board-mated-iso-j1.png`, `-iso-studs.png`, `-top.png` (no base or lid; plug and loom on J1, lugs sit directly on the blocks with M6 x 12, red/black cables, SMA + whip at the wall position, USB-C plug in J3, shunts on JP1/JP2, 4-way Dupont on J4). Generated by `--mated` or any normal run; `--clash` checks it too (shunt/Dupont overlap the header pins on purpose). Parts: plug overmold and cable sizes are guesses.

## Changes from the first pass
- Board 55 × 112, holes from `placement.HOLES`: (3.8, 27.4), (51.2, 27.4), (3.5, 108.5), (51.5, 108.5).
- Second M6 stud J5 (battery negative, GND) at (44.4, 96.3), same stack as J2 at (14, 86.5): brass spacer through a PA66/PEEK sleeve, ring lug, washer, M6 bolt, boot. J2 boot and cable red, J5 black.
- Both lug tongues point to the rear (+board y). Two fingers on each sleeve flange (|x| 4.3–5.5, 5.8–8.6 behind the stud axis) flank the tongue so a lug can't swing toward the other stud; they're on the insulating sleeve, not the aluminium lid, since the lug is live. The boot has a matching tongue channel.
- Stud spacing: centres 31.9, ring lug to ring lug 17.9, bolt head to bolt head 21.2, boot to boot 7.9 (measured on the solids).
- USB-C J3 at x 14 on the bottom edge (shell 9.5–18.5, front at y 111.3). **No rear-wall opening** (USB_OPENING = False, 2026-10-18): USB is only for the first flash with the lid off, updates go over the air. Set USB_OPENING = True to cut the 13 × 7.5 slot again.
- U1 at (45.1, 57.3); u.FL at (51.1, 50.2) from the footprint's fab circle. The SMA bulkhead hole moved to y 50.2, still 7.5 above the board top. Inner nut (AF8, flats up): 0.3 above the U1 can's corner (overlaps it by 0.65 in x), 1.0 under the lid.
- Middle lid-screw pilasters moved to y 63 (clear of the SMA spot face), rear pair to y 110; ears to y 32 / 88.
- Heat pedestals from the routed copper, 2 mm high with a 1.0 mm insulating pad (drawn, light blue):
  - four, one per switch, each inside its B.Cu VBUS patch (zones 6 × 5 at x 10.1 / 19.7 / 29.3 / 38.9, y 25.9–30.9), inset 0.3 → 5.4 × 4.4;
  - one under the Q1/Q2 drain tabs (x 13.65–23.9, y 61.8–66.3). B.Cu there is the GND pour with VBUS via barrels (column at x 18.77); there's no B.Cu VBUS patch under the FETs.
- Clash check (`--clash`, every pair of parts, volume > 0.001 mm³): clean; the only overlap is the lid screws in their tap holes. Plug/latch/J1 ramp, SMA/antenna threads, pigtail and the gasket (now drawn compressed) were trimmed so mating parts don't overlap.
- Renders: `out/render-closed-connector.png`, `out/render-closed-stud-antenna.png`, `out/render-open.png`, `out/render-exploded.png`, and the new `out/render-top-studs.png` (top view, both studs).

## Clearances checked
- Tallest parts: C3 10.5 (2.0 under the lid), pin headers JP1/JP2/J4 8.5; THT pins 1.4 below the board, 1.1 above the floor.
- Riser to lid 1.75 (through the sleeve); lug to lid 1.8.

## Assumptions (not verified)
- J1 27.9 mm tall (pdm30 note); flange/shroud/groove heights are guesses, not from the TE drawing.
- REDCUBE bore/thread depth 12.5 and the top bevel are read off the drawing; the PA66 cup and the 12 mm riser are my design.
- WROOM-1U can is 3.2 high and leaves the u.FL corner (x > 48.8, y < 52) open.
- M6 ring lugs 14 OD with an 8 mm tongue (16–25 mm² cable).
- Plug 4-1437290-0 drawn as a block over the shroud.

## Open questions
1. J1 panel cutout/thickness from TE drawing ENG_CD_9-1437287-8; how the U-slot is sealed (header seal, U gasket or bolted front plate).
2. Q1/Q2 pedestal sits under the B.Cu GND pour, not a VBUS patch: heat goes only through the via barrels. Keep it, or add a B.Cu VBUS patch under the drains (PCB change)?
3. Do both battery cables really come in from the rear? J5's boot sticks out ~10 past the rear wall; a side exit would need other finger positions. Riser (current through the faces) is the chosen stack; confirm thread depth with Wurth.

## Native Fusion model (2026-10-19)

The saved `L8-v3` document now contains separate `Base - native` and `Lid - native`
components, built from native Fusion sketches, extrusions, fillets, chamfers and
boolean features. All 85 sketches are fully constrained; 62 user parameters use
an `l8_` prefix. PCB, connector, terminals and hardware are imported STEP reference
components under `PCB and hardware - reference`. Their geometry does not follow
changes to enclosure parameters automatically.

The builder and local MCP client are in `fusion/build_native.py` and
`fusion/mcp_client.py`. The builder guards the target document's data-file ID and
refuses to overwrite existing native components. Its stages are `setup`,
`build_base`, `build_lid`, `import_hardware`, `check_parameter_updates`,
`finish_view` and `export_model`. Run a stage with
`python3 enclosure/v3/fusion/mcp_client.py stage STAGE` from the repository root;
do not rerun construction stages in the completed document.

Editable archive: `fusion/out/L8-v3.f3d`. The same directory contains native
`base.step`, `lid.step` and `geometry-check.json`. Reference STEP files are in
`fusion/reference/`. Geometry validation:

- Both native parts are valid single solids; their symmetric difference against
  the CadQuery reference parts is 0.0 mm³ at the comparison kernel's tolerance.
- Seated parts have zero interference. X/Y translations of ±0.045 mm remain
  clear; ±0.060 mm are blocked by the locating geometry.
- Changing `l8_LOC_FIT` from 0.05 to 0.08 mm changes the socket geometry, then
  restoring it recovers the original volume.
- Changing `l8_LID_T` from 4 to 4.5 mm rebuilds the lid; restoring 4 mm recovers
  the original volume. The final timeline has no warning or error features.

Repeat the independent STEP comparison with
`enclosure/.venv/bin/python enclosure/v3/fusion/verify_geometry.py`.
The Fusion transfer preserves the dimensional assumptions and open questions
listed above; it is not an additional manufacturing or physical-fit validation.
