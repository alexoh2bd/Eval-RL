"""Parametric FreeCAD part families: training tasks with known-correct scripts.

Each family samples parameters, describes the part, and has two builders that
make the same solid by different PartDesign constructions. `gold` writes the
reference; `alt` checks that the grader accepts another valid construction.
Generated tasks copy the datasets/cad-bench layout and verifier, so
scripts/cad_env.py and Harbor grade them exactly like cad-bench.

  python scripts/cad_families.py test                     # no Docker
  python scripts/cad_families.py generate --split train --out datasets/cad-train --per-family 10
  python scripts/cad_families.py generate --split heldout --out datasets/cad-heldout --per-family 10
  python scripts/cad_families.py gate --out jobs/cad-qwen/gate   # Docker + cad-grader image
"""
import argparse
import inspect
import json
import math
import random
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = {"create": ROOT / "datasets/cad-bench/freecad-03561c2ec4",
             "create_and_edit": ROOT / "datasets/cad-bench/freecad-0280cda4fc"}
HELD_OUT = ("ribbed_bracket", "enclosure")  # whole families never trained on


# ---- FreeCAD-side helpers. Copied into every generated script; never called here.
def _plane(body, role):
    return [f for f in body.Origin.OriginFeatures if f.Role == role][0]


def sketch(body, name, wires, role="XY_Plane", z=0.0):
    sk = body.newObject("Sketcher::SketchObject", name)
    sk.AttachmentSupport = [(_plane(body, role), "")]
    sk.MapMode = "FlatFace"
    sk.AttachmentOffset = App.Placement(App.Vector(0, 0, z), App.Rotation())
    for w in wires:
        if w[0] == "circle":
            sk.addGeometry(Part.Circle(App.Vector(w[1], w[2], 0), App.Vector(0, 0, 1), w[3]))
        else:
            pts = w[1]
            for a, b in zip(pts, pts[1:] + pts[:1]):
                sk.addGeometry(Part.LineSegment(App.Vector(a[0], a[1], 0), App.Vector(b[0], b[1], 0)))
    return sk


def poly(pts):
    return ("poly", list(pts))


def rect(x0, y0, x1, y1):
    return poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def circle(cx, cy, d):
    return ("circle", cx, cy, d / 2)


def pad(body, name, sk, length, midplane=False):
    f = body.newObject("PartDesign::Pad", name)
    f.Profile, f.Length, f.Midplane = sk, length, midplane
    return f


def pocket(body, name, sk, depth=None):
    f = body.newObject("PartDesign::Pocket", name)
    f.Profile = sk
    if depth is None:
        f.Type, f.Midplane = "ThroughAll", True
    else:
        f.Length = depth
    return f


def revolve(body, name, sk):
    f = body.newObject("PartDesign::Revolution", name)
    f.Profile, f.ReferenceAxis, f.Angle = sk, (sk, ["V_Axis"]), 360.0
    return f


def make(path, build, p):
    doc = App.newDocument("part")
    body = doc.addObject("PartDesign::Body", "Body")
    build(body, p)
    doc.recompute()
    s = body.Shape
    assert s.isValid() and len(s.Solids) == 1, f"{build.__name__}: {len(s.Solids)} solids"
    doc.saveAs(path)
    App.closeDocument(doc.Name)


def boxed(build):
    """Wrong answer for the gate: one pad filling the gold part's bounding box."""
    def box(body, p):
        doc = App.newDocument("probe")
        probe = doc.addObject("PartDesign::Body", "Body")
        build(probe, p)
        doc.recompute()
        b = probe.Shape.BoundBox
        App.closeDocument(doc.Name)
        pad(body, "Box", sketch(body, "BoxSketch", [rect(b.XMin, b.YMin, b.XMax, b.YMax)], z=b.ZMin), b.ZLength)
    box.__name__ = "box"
    return box


LIB = [_plane, sketch, poly, rect, circle, pad, pocket, revolve, make, boxed]


# ---- Families. Coordinates: X/Y in the XY plane, Z up; XZ sketches map (x, y) -> (X, Z).
def grid(n_cols, n_rows, sx, sy, cx=0.0, cy=0.0):
    return [(cx + (i - (n_cols - 1) / 2) * sx, cy + (j - (n_rows - 1) / 2) * sy)
            for i in range(n_cols) for j in range(n_rows)]


def plate_gold(body, p):
    L, W = p["plate_length"], p["plate_width"]
    pad(body, "Plate", sketch(body, "PlateSketch", [rect(-L / 2, -W / 2, L / 2, W / 2)]), p["plate_thickness"])
    holes = [circle(x, y, p["hole_diameter"]) for x, y in
             grid(p["number_of_holes"] // 2, 2, p["hole_spacing_length"], p["hole_spacing_width"])]
    pocket(body, "Holes", sketch(body, "HoleSketch", holes, z=p["plate_thickness"]))


def plate_alt(body, p):
    L, W = p["plate_length"], p["plate_width"]
    holes = [circle(x, y, p["hole_diameter"]) for x, y in
             grid(p["number_of_holes"] // 2, 2, p["hole_spacing_length"], p["hole_spacing_width"])]
    pad(body, "Plate", sketch(body, "PlateSketch", [rect(-L / 2, -W / 2, L / 2, W / 2)] + holes),
        p["plate_thickness"])


def flange_holes(p):
    n, r = p["number_of_bolt_holes"], p["bolt_circle_diameter"] / 2
    return [circle(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n),
                   p["bolt_hole_diameter"]) for k in range(n)]


def flange_gold(body, p):
    pad(body, "Disc", sketch(body, "DiscSketch", [circle(0, 0, p["flange_diameter"])]), p["flange_thickness"])
    pocket(body, "Bore", sketch(body, "BoreSketch", [circle(0, 0, p["bore_diameter"])], z=p["flange_thickness"]))
    pocket(body, "BoltHoles", sketch(body, "BoltSketch", flange_holes(p), z=p["flange_thickness"]))


def flange_alt(body, p):
    prof = rect(p["bore_diameter"] / 2, 0, p["flange_diameter"] / 2, p["flange_thickness"])
    revolve(body, "Disc", sketch(body, "Profile", [prof], role="XZ_Plane"))
    pocket(body, "BoltHoles", sketch(body, "BoltSketch", flange_holes(p), z=p["flange_thickness"]))


def shaft_sections(p):
    z, out = 0.0, []
    for k in (1, 2, 3):
        out.append((p[f"section_{k}_diameter"] / 2, z, z + p[f"section_{k}_length"]))
        z += p[f"section_{k}_length"]
    return out


def shaft_gold(body, p):
    pts = [(0, 0)]
    for r, z0, z1 in shaft_sections(p):
        pts += [(r, z0), (r, z1)]
    pts.append((0, pts[-1][1]))
    revolve(body, "Shaft", sketch(body, "Profile", [poly(pts)], role="XZ_Plane"))


def shaft_alt(body, p):
    for k, (r, z0, z1) in enumerate(shaft_sections(p), 1):
        pad(body, f"Section{k}", sketch(body, f"Section{k}Sketch", [circle(0, 0, 2 * r)], z=z0), z1 - z0)


def bracket_hole(body, p):
    x = (p["leg_length"] + p["bracket_thickness"]) / 2
    pocket(body, "Hole", sketch(body, "HoleSketch", [circle(x, 0, p["hole_diameter"])], z=p["bracket_thickness"]))


def bracket_gold(body, p):
    a, h, t = p["leg_length"], p["leg_height"], p["bracket_thickness"]
    prof = poly([(0, 0), (a, 0), (a, t), (t, t), (t, h), (0, h)])
    pad(body, "Bracket", sketch(body, "Profile", [prof], role="XZ_Plane"), p["bracket_width"], midplane=True)
    bracket_hole(body, p)


def bracket_alt(body, p):
    a, h, t, w = p["leg_length"], p["leg_height"], p["bracket_thickness"], p["bracket_width"]
    pad(body, "Base", sketch(body, "BaseSketch", [rect(0, -w / 2, a, w / 2)]), t)
    pad(body, "Upright", sketch(body, "UprightSketch", [rect(0, t, t, h)], role="XZ_Plane"), w, midplane=True)
    bracket_hole(body, p)


def keyway(body, p):
    d, k = p["bore_diameter"], p["keyway_width"]
    prof = rect(0, -k / 2, d / 2 + p["keyway_depth"], k / 2)
    pocket(body, "Keyway", sketch(body, "KeywaySketch", [prof], z=p["hub_length"]))


def hub_gold(body, p):
    pad(body, "Hub", sketch(body, "HubSketch", [circle(0, 0, p["hub_diameter"])]), p["hub_length"])
    pocket(body, "Bore", sketch(body, "BoreSketch", [circle(0, 0, p["bore_diameter"])], z=p["hub_length"]))
    keyway(body, p)


def hub_alt(body, p):
    prof = rect(p["bore_diameter"] / 2, 0, p["hub_diameter"] / 2, p["hub_length"])
    revolve(body, "Hub", sketch(body, "Profile", [prof], role="XZ_Plane"))
    keyway(body, p)


def channel_gold(body, p):
    W, H, t = p["channel_width"], p["channel_height"], p["wall_thickness"]
    prof = poly([(-W / 2, 0), (W / 2, 0), (W / 2, H), (W / 2 - t, H), (W / 2 - t, t),
                 (-W / 2 + t, t), (-W / 2 + t, H), (-W / 2, H)])
    pad(body, "Channel", sketch(body, "Profile", [prof], role="XZ_Plane"), p["channel_length"], midplane=True)


def channel_alt(body, p):
    W, H, t, L = p["channel_width"], p["channel_height"], p["wall_thickness"], p["channel_length"]
    pad(body, "Block", sketch(body, "BlockSketch", [rect(-W / 2, -L / 2, W / 2, L / 2)]), H)
    inner = rect(-W / 2 + t, -L / 2 - 1, W / 2 - t, L / 2 + 1)
    pocket(body, "Trough", sketch(body, "TroughSketch", [inner], z=H), H - t)


def boss_points(p):
    return grid(p["number_of_bosses"] // 2, 2, p["boss_spacing_length"], p["boss_spacing_width"])


def boss_gold(body, p):
    L, W, T, bh = p["plate_length"], p["plate_width"], p["plate_thickness"], p["boss_height"]
    pad(body, "Plate", sketch(body, "PlateSketch", [rect(-L / 2, -W / 2, L / 2, W / 2)]), T)
    pad(body, "Bosses", sketch(body, "BossSketch", [circle(x, y, p["boss_diameter"]) for x, y in boss_points(p)], z=T), bh)
    holes = [circle(x, y, p["boss_hole_diameter"]) for x, y in boss_points(p)]
    pocket(body, "BossHoles", sketch(body, "BossHoleSketch", holes, z=T + bh), bh)


def boss_alt(body, p):
    L, W, T = p["plate_length"], p["plate_width"], p["plate_thickness"]
    pad(body, "Plate", sketch(body, "PlateSketch", [rect(-L / 2, -W / 2, L / 2, W / 2)]), T)
    rings = [c for x, y in boss_points(p)
             for c in (circle(x, y, p["boss_diameter"]), circle(x, y, p["boss_hole_diameter"]))]
    pad(body, "Bosses", sketch(body, "BossSketch", rings, z=T), p["boss_height"])


def step_hole(body, p):
    x = (p["upper_step_length"] + p["block_length"]) / 2
    pocket(body, "Hole", sketch(body, "HoleSketch", [circle(x, 0, p["hole_diameter"])], z=p["lower_step_height"]))


def step_gold(body, p):
    L, L2, H1, H2 = p["block_length"], p["upper_step_length"], p["lower_step_height"], p["upper_step_height"]
    prof = poly([(0, 0), (L, 0), (L, H1), (L2, H1), (L2, H1 + H2), (0, H1 + H2)])
    pad(body, "Block", sketch(body, "Profile", [prof], role="XZ_Plane"), p["block_width"], midplane=True)
    step_hole(body, p)


def step_alt(body, p):
    L, L2, W = p["block_length"], p["upper_step_length"], p["block_width"]
    pad(body, "Lower", sketch(body, "LowerSketch", [rect(0, -W / 2, L, W / 2)]), p["lower_step_height"])
    upper = sketch(body, "UpperSketch", [rect(0, -W / 2, L2, W / 2)], z=p["lower_step_height"])
    pad(body, "Upper", upper, p["upper_step_height"])
    step_hole(body, p)


def rib(body, p):
    t, rl, rh = p["base_thickness"], p["rib_length"], p["rib_height"]
    prof = poly([(t, t), (t + rl, t), (t, t + rh)])
    pad(body, "Rib", sketch(body, "RibSketch", [prof], role="XZ_Plane"), p["rib_thickness"], midplane=True)


def ribbed_gold(body, p):
    L, W, t, H = p["base_length"], p["base_width"], p["base_thickness"], p["wall_height"]
    pad(body, "Base", sketch(body, "BaseSketch", [rect(0, -W / 2, L, W / 2)]), t)
    pad(body, "Wall", sketch(body, "WallSketch", [rect(0, t, t, H)], role="XZ_Plane"), W, midplane=True)
    rib(body, p)


def ribbed_alt(body, p):
    L, W, t, H = p["base_length"], p["base_width"], p["base_thickness"], p["wall_height"]
    prof = poly([(0, 0), (L, 0), (L, t), (t, t), (t, H), (0, H)])
    pad(body, "Angle", sketch(body, "Profile", [prof], role="XZ_Plane"), W, midplane=True)
    rib(body, p)


def enclosure_holes(body, p):
    pts = grid(2, 2, p["box_length"] - 2 * p["hole_inset_distance"], p["box_width"] - 2 * p["hole_inset_distance"])
    holes = [circle(x, y, p["mounting_hole_diameter"]) for x, y in pts]
    pocket(body, "MountHoles", sketch(body, "MountSketch", holes, z=p["floor_thickness"]))


def enclosure_gold(body, p):
    L, W, H, t, f = (p[k] for k in ("box_length", "box_width", "box_height", "wall_thickness", "floor_thickness"))
    pad(body, "Box", sketch(body, "BoxSketch", [rect(-L / 2, -W / 2, L / 2, W / 2)]), H)
    inner = rect(-L / 2 + t, -W / 2 + t, L / 2 - t, W / 2 - t)
    pocket(body, "Cavity", sketch(body, "CavitySketch", [inner], z=H), H - f)
    enclosure_holes(body, p)


def enclosure_alt(body, p):
    L, W, H, t, f = (p[k] for k in ("box_length", "box_width", "box_height", "wall_thickness", "floor_thickness"))
    walls = [rect(-L / 2, -W / 2, L / 2, W / 2), rect(-L / 2 + t, -W / 2 + t, L / 2 - t, W / 2 - t)]
    pad(body, "Walls", sketch(body, "WallSketch", walls), H)
    pad(body, "Floor", sketch(body, "FloorSketch", [rect(-L / 2, -W / 2, L / 2, W / 2)]), f)
    enclosure_holes(body, p)


def u(rng, lo, hi):
    return round(rng.uniform(lo, hi) * 2) / 2  # 0.5 mm steps


# sample(rng) -> params in description order; valid(p) guards edits; text names every parameter.
# unmeasured: dimensions the validator's generic spec checker cannot find (rib legs, keyway, step
# offsets, hole inset). They stay in the instruction but not in spec.json; geometry similarity checks them.
FAMILIES = {
    "plate": dict(
        name="mounting plate", gold=plate_gold, alt=plate_alt, edit=["plate_thickness", "hole_diameter"],
        sample=lambda r: dict(plate_length=u(r, 60, 140), plate_width=u(r, 40, 90), plate_thickness=u(r, 3, 12),
                              number_of_holes=r.choice([4, 6]), hole_diameter=u(r, 4, 10),
                              hole_spacing_length=u(r, 15, 30), hole_spacing_width=u(r, 20, 30)),
        valid=lambda p: (p["hole_diameter"] < min(p["hole_spacing_length"], p["hole_spacing_width"]) - 3
                         and (p["number_of_holes"] // 2 - 1) * p["hole_spacing_length"] + p["hole_diameter"] < p["plate_length"] - 8
                         and p["hole_spacing_width"] + p["hole_diameter"] < p["plate_width"] - 8),
        text="A flat rectangular mounting plate of plate_length (along X) by plate_width (along Y), centered on the "
             "origin, rising from the XY plane by plate_thickness. number_of_holes through holes of hole_diameter form "
             "a centered grid of two rows along X: hole_spacing_length between neighbouring holes along X and "
             "hole_spacing_width between the two rows along Y."),
    "flange": dict(
        name="bolted round flange", gold=flange_gold, alt=flange_alt, edit=["bore_diameter", "number_of_bolt_holes"],
        sample=lambda r: dict(flange_diameter=u(r, 80, 160), flange_thickness=u(r, 6, 20), bore_diameter=u(r, 20, 45),
                              number_of_bolt_holes=r.choice([4, 6, 8]), bolt_hole_diameter=u(r, 6, 12),
                              bolt_circle_diameter=0.0),
        valid=lambda p: (p["bore_diameter"] + p["bolt_hole_diameter"] + 8 < p["bolt_circle_diameter"]
                         < p["flange_diameter"] - p["bolt_hole_diameter"] - 8
                         and math.pi * p["bolt_circle_diameter"] / p["number_of_bolt_holes"] > p["bolt_hole_diameter"] + 4),
        text="A round flange disc of flange_diameter centered on the Z axis, rising from the XY plane by "
             "flange_thickness. A centered through bore of bore_diameter. number_of_bolt_holes through holes of "
             "bolt_hole_diameter are spaced evenly on a bolt circle of bolt_circle_diameter, with the first hole on "
             "the +X axis."),
    "shaft": dict(
        name="stepped shaft", gold=shaft_gold, alt=shaft_alt, edit=["section_2_length", "section_3_diameter"],
        sample=lambda r: dict(section_1_diameter=u(r, 20, 40), section_1_length=u(r, 15, 40),
                              section_2_diameter=u(r, 12, 30), section_2_length=u(r, 20, 60),
                              section_3_diameter=u(r, 8, 20), section_3_length=u(r, 10, 40)),
        valid=lambda p: p["section_1_diameter"] > p["section_2_diameter"] + 2 > p["section_3_diameter"] + 4,
        text="A solid stepped shaft on the Z axis made of three coaxial cylinders stacked upward from the XY plane: "
             "section 1 (section_1_diameter, section_1_length), then section 2 (section_2_diameter, "
             "section_2_length), then section 3 (section_3_diameter, section_3_length)."),
    "bracket": dict(
        name="L bracket", gold=bracket_gold, alt=bracket_alt, edit=["leg_height", "hole_diameter"],
        sample=lambda r: dict(leg_length=u(r, 40, 90), leg_height=u(r, 30, 80), bracket_thickness=u(r, 4, 10),
                              bracket_width=u(r, 25, 60), hole_diameter=u(r, 5, 12)),
        valid=lambda p: (p["hole_diameter"] < min(p["bracket_width"], p["leg_length"] - p["bracket_thickness"]) - 8
                         and p["leg_height"] > p["bracket_thickness"] + 10),
        text="An L-shaped bracket of uniform bracket_thickness and bracket_width (along Y, centered on the XZ plane). "
             "The horizontal leg lies on the XY plane and runs from X=0 to leg_length. The vertical leg rises at X=0 "
             "to leg_height overall. One through hole of hole_diameter passes vertically through the horizontal leg, "
             "centered across its width and midway between the inner face of the vertical leg and the leg's end."),
    "hub": dict(
        unmeasured=['keyway_width', 'keyway_depth'],
        name="keyed hub", gold=hub_gold, alt=hub_alt, edit=["bore_diameter", "keyway_width"],
        sample=lambda r: dict(hub_diameter=u(r, 40, 80), hub_length=u(r, 20, 60), bore_diameter=u(r, 12, 30),
                              keyway_width=u(r, 4, 8), keyway_depth=u(r, 2, 4)),
        valid=lambda p: (p["bore_diameter"] / 2 + p["keyway_depth"] < p["hub_diameter"] / 2 - 6
                         and p["keyway_width"] < p["bore_diameter"] / 2),
        text="A cylindrical hub of hub_diameter on the Z axis, rising from the XY plane by hub_length. A centered "
             "through bore of bore_diameter runs its full length, with one keyway slot of keyway_width cut into the "
             "bore wall toward +X, keyway_depth deep beyond the bore surface, along the full length."),
    "channel": dict(
        name="U channel", gold=channel_gold, alt=channel_alt, edit=["wall_thickness", "channel_height"],
        sample=lambda r: dict(channel_width=u(r, 30, 70), channel_height=u(r, 20, 50),
                              wall_thickness=u(r, 2, 6), channel_length=u(r, 60, 150)),
        valid=lambda p: p["channel_width"] > 4 * p["wall_thickness"] + 10 and p["channel_height"] > p["wall_thickness"] + 8,
        text="A U-shaped channel open at the top and at both ends, running channel_length along Y (centered on the XZ "
             "plane). Its cross-section is channel_width across X (centered on the origin) and channel_height tall from "
             "the XY plane, with the base and both side walls of wall_thickness."),
    "boss_plate": dict(
        name="plate with hollow bosses", gold=boss_gold, alt=boss_alt, edit=["boss_height", "boss_hole_diameter"],
        sample=lambda r: dict(plate_length=u(r, 70, 140), plate_width=u(r, 50, 100), plate_thickness=u(r, 4, 10),
                              number_of_bosses=r.choice([2, 4]), boss_diameter=u(r, 10, 18), boss_height=u(r, 6, 20),
                              boss_hole_diameter=u(r, 4, 8), boss_spacing_length=u(r, 35, 60),
                              boss_spacing_width=u(r, 25, 40)),
        valid=lambda p: (p["boss_hole_diameter"] < p["boss_diameter"] - 4
                         and p["boss_spacing_length"] + p["boss_diameter"] < p["plate_length"] - 6
                         and p["boss_spacing_width"] + p["boss_diameter"] < p["plate_width"] - 6
                         and p["boss_spacing_width"] > p["boss_diameter"] + 3),
        text="A rectangular plate of plate_length (X) by plate_width (Y), centered on the origin, rising from the XY "
             "plane by plate_thickness. number_of_bosses cylindrical bosses of boss_diameter stand on its top face, "
             "boss_height tall, in a centered grid of two rows: boss_spacing_length apart along X (when there are "
             "four) and boss_spacing_width apart along Y. Each boss has a centered hole of boss_hole_diameter running "
             "from its top down to the plate's top face."),
    "step_block": dict(
        unmeasured=['upper_step_length', 'upper_step_height'],
        name="stepped block", gold=step_gold, alt=step_alt, edit=["upper_step_length", "hole_diameter"],
        sample=lambda r: dict(block_length=u(r, 60, 120), block_width=u(r, 30, 60), lower_step_height=u(r, 10, 25),
                              upper_step_length=u(r, 25, 55), upper_step_height=u(r, 10, 30), hole_diameter=u(r, 5, 12)),
        valid=lambda p: (p["block_length"] - p["upper_step_length"] > p["hole_diameter"] + 10
                         and p["hole_diameter"] < p["block_width"] - 10 and p["upper_step_length"] > 15),
        text="A stepped block running along X from X=0 to block_length, block_width across Y (centered on the XZ "
             "plane), sitting on the XY plane. The lower step is lower_step_height tall over the full length; an upper "
             "step from X=0 to upper_step_length rises a further upper_step_height. One vertical through hole of "
             "hole_diameter is centered on the lower step's exposed top face."),
    "ribbed_bracket": dict(
        unmeasured=['rib_length', 'rib_height'],
        name="ribbed angle bracket", gold=ribbed_gold, alt=ribbed_alt, edit=["wall_height", "rib_thickness"],
        sample=lambda r: dict(base_length=u(r, 50, 100), base_width=u(r, 30, 70), base_thickness=u(r, 5, 10),
                              wall_height=u(r, 40, 90), rib_length=u(r, 20, 45), rib_height=u(r, 20, 45),
                              rib_thickness=u(r, 3, 8)),
        valid=lambda p: (p["base_thickness"] + p["rib_length"] < p["base_length"] - 2
                         and p["base_thickness"] + p["rib_height"] < p["wall_height"] - 2
                         and p["rib_thickness"] < p["base_width"] - 6),
        text="An angle bracket: a base plate on the XY plane from X=0 to base_length, base_width across Y (centered on "
             "the XZ plane), base_thickness thick; a vertical wall of the same thickness and width at X=0 rising to "
             "wall_height overall; and one centered triangular rib of rib_thickness in the inside corner, its legs "
             "running rib_length along the base top and rib_height up the wall face."),
    "enclosure": dict(
        unmeasured=['hole_inset_distance'],
        name="open-top enclosure", gold=enclosure_gold, alt=enclosure_alt, edit=["box_height", "wall_thickness"],
        sample=lambda r: dict(box_length=u(r, 60, 140), box_width=u(r, 40, 100), box_height=u(r, 20, 60),
                              wall_thickness=u(r, 2, 5), floor_thickness=u(r, 2, 6), mounting_hole_diameter=u(r, 3, 6),
                              hole_inset_distance=0.0),
        valid=lambda p: (p["hole_inset_distance"] > p["wall_thickness"] + p["mounting_hole_diameter"] / 2 + 1
                         and p["box_height"] > p["floor_thickness"] + 8 and p["box_width"] > 2 * p["hole_inset_distance"] + 10),
        text="An open-top rectangular box, box_length (X) by box_width (Y) outside, centered on the origin, "
             "box_height tall from the XY plane, with side walls of wall_thickness and a floor of floor_thickness. "
             "Four through holes of mounting_hole_diameter pass through the floor, each hole_inset_distance in from "
             "the two nearest outside faces."),
}


def derive(fam, p):
    """Fill parameters that depend on others, so samples start valid more often."""
    if fam == "flange":
        lo = p["bore_diameter"] + p["bolt_hole_diameter"] + 10
        hi = p["flange_diameter"] - p["bolt_hole_diameter"] - 10
        p["bolt_circle_diameter"] = round((lo + hi) / 4) * 2.0
    if fam == "enclosure":
        p["hole_inset_distance"] = p["wall_thickness"] + p["mounting_hole_diameter"] / 2 + 4.0
    return p


def sample(fam, rng):
    f = FAMILIES[fam]
    for _ in range(1000):
        p = derive(fam, f["sample"](rng))
        if f["valid"](p):
            return p
    raise RuntimeError(f"{fam}: no valid sample")


def edit(fam, p, rng):
    """Change the family's two editable parameters; returns new params and the edit instruction."""
    f = FAMILIES[fam]
    for _ in range(1000):
        q = dict(p)
        for k in f["edit"]:
            q[k] = (p[k] + rng.choice([-2, 2]) if isinstance(p[k], int)
                    else round(p[k] * rng.choice([rng.uniform(0.7, 0.9), rng.uniform(1.1, 1.4)]) * 2) / 2)
        if fam == "enclosure":  # holes stay clear of the new walls
            q["hole_inset_distance"] = q["wall_thickness"] + q["mounting_hole_diameter"] / 2 + 4.0
        if f["valid"](q) and all(q[k] != p[k] and q[k] > 0 for k in f["edit"]):
            changed = [k for k in q if q[k] != p[k]]
            text = ("Revise the part: " + "; ".join(f"change {k} from {fmt(p[k])} to {fmt(q[k])}" for k in changed)
                    + ". Keep every other dimension, position and feature as in the base part.")
            return q, text
    raise RuntimeError(f"{fam}: no valid edit")


def fmt(v):
    return str(v) if isinstance(v, int) else f"{v:.2f} mm"


def param_list(p, skip=()):
    return "\n".join(f"- {k} = {fmt(v)}" for k, v in p.items() if k not in skip)


def script(build, p, edit_p=None):
    """A complete answer.py: helpers, builder, params, and the save calls cad-bench expects."""
    names = {b.__name__ for b in LIB} | {"grid", "flange_holes", "shaft_sections", "bracket_hole", "keyway",
                                        "boss_points", "step_hole", "rib", "enclosure_holes"}
    helpers = [globals()[n] for n in sorted(names)] + ([build] if build.__name__ not in names else [])
    src = ["import math, os", "import FreeCAD as App", "import Part", ""]
    src += [inspect.getsource(h) for h in helpers]
    stem = 'os.path.join(os.path.dirname(os.path.abspath(__file__)), os.path.splitext(os.path.basename(__file__))[0])'
    src.append(f"STEM = {stem}")
    if edit_p is None:
        src.append(f"make(STEM + '.FCStd', {build.__name__}, {p!r})")
    else:
        src.append(f"make(STEM + '_base.FCStd', {build.__name__}, {p!r})")
        src.append(f"make(STEM + '_edit.FCStd', {build.__name__}, {edit_p!r})")
    return "\n".join(src) + "\n"


def instruction(fam, p, edit_p=None, edit_text=None):
    f = FAMILIES[fam]
    head = (TEMPLATES["create_and_edit" if edit_p else "create"] / "instruction.md").read_text()
    if edit_p is None:
        intro = head.split("**Part description:**")[0]
        return (f"{intro}**Part description:**\n\n{f['text']}\n\n**Key parameters:**\n\n{param_list(p)}\n\n"
                "**Scope**: Solve only the CAD task described above.\n")
    intro = head.split("**Base part description:**")[0]
    return (f"{intro}**Base part description:**\n\n{f['text']}\n\n**Base part key parameters:**\n\n{param_list(p)}\n\n"
            f"**Edit instruction:**\n\n{edit_text}\n\n**Target key parameters:**\n\n{param_list(edit_p)}\n\n"
            "**Scope**: Solve only the CAD task described above.\n")


def write_task(out, fam, idx, mode, seed):
    """Write one task folder (no reference FCStd yet; see build_references)."""
    rng = random.Random(f"{fam}-{idx}-{seed}")
    p = sample(fam, rng)
    edit_p, edit_text = edit(fam, p, rng) if mode == "create_and_edit" else (None, None)
    name = f"cadtrain-{fam.replace('_', '-')}-{'edit' if edit_p else 'create'}-{idx:03d}"
    d = Path(out) / name
    tpl = TEMPLATES[mode]
    shutil.copytree(tpl / "environment", d / "environment")
    shutil.copytree(tpl / "tests", d / "tests", ignore=shutil.ignore_patterns("grader"))
    (d / "tests/grader").mkdir()
    (d / "solution").mkdir()
    toml = (tpl / "task.toml").read_text().split("[metadata]")[0]
    toml = toml.replace(toml.split('name = "')[1].split('"')[0], f"evallab/{name}")
    toml = toml.replace(toml.split('description = "')[1].split('"')[0], FAMILIES[fam]["name"])
    (d / "task.toml").write_text(toml + f'[metadata]\ncategory = "cad"\nfamily = "{fam}"\n'
                                 f'split = "{"heldout" if fam in HELD_OUT else "train"}"\nseed = "{seed}"\n\n'
                                 + (tpl / "task.toml").read_text().split("[verifier]", 1)[1].join(["[verifier]", ""]))
    (d / "instruction.md").write_text(instruction(fam, p, edit_p, edit_text))
    spec = {"mode": mode, "name": FAMILIES[fam]["name"], "conditions": ""}
    skip = FAMILIES[fam].get("unmeasured", ())
    if edit_p:
        spec.update(base_description=FAMILIES[fam]["text"], base_key_parameters=param_list(p, skip),
                    description=FAMILIES[fam]["text"] + "\n\n" + edit_text, key_parameters=param_list(edit_p, skip))
    else:
        spec.update(description=FAMILIES[fam]["text"], key_parameters=param_list(p, skip))
    (d / "tests/grader/spec.json").write_text(json.dumps(spec, indent=2))
    meta = dict(family=fam, mode=mode, params=p, edit_params=edit_p)
    (d / "solution/params.json").write_text(json.dumps(meta, indent=2))
    (d / "solution/answer.py").write_text(script(FAMILIES[fam]["gold"], p, edit_p))
    (d / "solution/solve.sh").write_text("#!/bin/bash\nset -euo pipefail\ncp /solution/answer.py /app/answer.py\n"
                                         "cd /app && python3 answer.py\n")
    return d


def build_references(task_dir):
    """Run the gold script in the sandbox and install its outputs as the hidden references."""
    from cad_env import run_script
    d = Path(task_dir)
    with tempfile.TemporaryDirectory() as work:
        res = run_script((d / "solution/answer.py").read_text(), work, timeout=120)
        made = sorted(p.name for p in Path(work).glob("answer*.FCStd"))
        if res["returncode"] != 0 or not made:
            raise RuntimeError(f"{d.name}: gold script failed:\n{res['output'][-1500:]}")
        for f in made:
            ref = {"answer.FCStd": "reference.FCStd", "answer_base.FCStd": "reference_base.FCStd",
                   "answer_edit.FCStd": "reference_target.FCStd"}[f]
            shutil.copy(Path(work) / f, d / "tests/grader" / ref)
            shutil.copy(Path(work) / f, d / "solution" / ref)


def generate(a):
    out = Path(a.out)
    if out.exists():
        raise FileExistsError(f"{out} exists; choose a new --out")
    fams = [f for f in FAMILIES if a.split == "all" or (f in HELD_OUT) == (a.split == "heldout")]
    jobs = [(fam, i, "create" if i % 2 == 0 else "create_and_edit") for fam in fams for i in range(a.per_family)]
    dirs = [write_task(out, fam, i, mode, a.seed) for fam, i, mode in jobs]
    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(build_references, dirs))
    print(f"Wrote {len(dirs)} tasks to {out} ({len(HELD_OUT)} held-out families: {', '.join(HELD_OUT)})")


def gate(a):
    """Gold and alt must score >= 0.95; bounding box, empty and +15% dimensions must score clearly lower."""
    from cad_env import grade, run_script
    out = Path(a.out)
    tasks = [write_task(out, fam, 900, mode, a.seed) for fam in FAMILIES for mode in ("create", "create_and_edit")]
    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(build_references, tasks))

    def probes(d):
        meta = json.loads((d / "solution/params.json").read_text())
        f, p, q = FAMILIES[meta["family"]], meta["params"], meta["edit_params"]
        grow = lambda x: x and {k: (v if isinstance(v, int) else round(v * 1.15, 2)) for k, v in x.items()}
        return {"gold": script(f["gold"], p, q), "alt": script(f["alt"], p, q),
                "bbox": box_script(f["gold"], p, q),
                "plus15": script(f["gold"], grow(p), grow(q)), "empty": "print('no part')\n"}

    def score(args):
        d, kind, code = args
        with tempfile.TemporaryDirectory() as work:
            run = run_script(code, work, timeout=120)
            g = grade(d, work)
        return d.name, kind, g["reward"], run["returncode"], g.get("reason", "")

    jobs = [(d, k, c) for d in tasks for k, c in probes(d).items()]
    with ThreadPoolExecutor(a.workers) as ex:
        rows = list(ex.map(score, jobs))
    table = {}
    for name, kind, r, rc, why in rows:
        table.setdefault(name, {})[kind] = r
        if kind in ("gold", "alt") and r < 0.95:
            print(f"  {name} {kind}: reward {r:.3f} exit {rc} {why[:200]}")
    kinds = ["gold", "alt", "bbox", "plus15", "empty"]
    print("task".ljust(40) + "".join(k.rjust(8) for k in kinds) + "  pass")
    ok_all = True
    for name, s in sorted(table.items()):
        ok = (s["gold"] >= 0.95 and s["alt"] >= 0.95 and s["empty"] == 0
              and max(s["bbox"], s["plus15"]) <= min(s["gold"], s["alt"]) - 0.2)
        ok_all &= ok
        print(name.ljust(40) + "".join(f"{s[k]:8.3f}" for k in kinds) + f"  {'yes' if ok else 'NO'}")
    (out / "gate.json").write_text(json.dumps(table, indent=2))
    return ok_all


def box_script(build, p, edit_p=None):
    """The bounding-box probe: same params, but the builder is boxed(gold)."""
    src = script(build, p, edit_p)
    return src.replace(f", {build.__name__}, ", f", boxed({build.__name__}), ")


def test():
    rng = random.Random(0)
    for fam, f in FAMILIES.items():
        for i in range(50):
            p = sample(fam, rng)
            q, text = edit(fam, p, rng)
            assert f["valid"](p) and f["valid"](q), fam
            assert all(k in f["text"] for k in p), (fam, [k for k in p if k not in f["text"]])
            assert all(fmt(q[k]) in text for k in f["edit"]), fam
            for build in (f["gold"], f["alt"]):
                for src in (script(build, p), script(build, p, q), box_script(build, p, q)):
                    compile(src, "answer.py", "exec")
            assert "boxed(" in box_script(f["gold"], p, q)
            assert "'_edit.FCStd'" in script(f["gold"], p, q) and "'_base.FCStd'" not in script(f["gold"], p)
    with tempfile.TemporaryDirectory() as t:
        d = write_task(t, "plate", 1, "create_and_edit", 0)
        assert (d / "tests/test.sh").exists() and not (d / "tests/grader/reference_base.FCStd").exists()
        assert "two-step task" in (d / "instruction.md").read_text()
        toml = (d / "task.toml").read_text()
        assert 'name = "evallab/cadtrain-plate-edit-001"' in toml and 'split = "train"' in toml
        assert "[verifier]" in toml and "gnucleus" not in toml.split("[verifier]")[0].split("authors")[0]
        spec = json.loads((d / "tests/grader/spec.json").read_text())
        assert spec["mode"] == "create_and_edit" and "plate_thickness" in spec["base_key_parameters"]
        d = write_task(t, "hub", 2, "create", 0)
        spec = json.loads((d / "tests/grader/spec.json").read_text())
        assert "keyway_width" not in spec["key_parameters"] and "keyway_width" in (d / "instruction.md").read_text()
    print(f"Checked {len(FAMILIES)} families x 50 samples: params named in text, edits valid, scripts compile.")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["test", "generate", "gate"])
    ap.add_argument("--out")
    ap.add_argument("--per-family", type=int, default=6)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--split", choices=["train", "heldout", "all"], default="all", help="generate: which families")
    a = ap.parse_args()
    if a.mode == "test":
        test()
    elif not a.out:
        ap.error("--out is required")
    elif a.mode == "generate":
        generate(a)
    else:
        sys.exit(0 if gate(a) else 1)
