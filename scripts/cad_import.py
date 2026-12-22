"""Convert CADmium (DeepCAD) sketch-and-extrude parts into PartDesign parts with gold FreeCAD scripts.

Step 1 of docs/cad-open-dataset-plan.md: convert and filter. No task text yet.
Each kept part gets <out>/<id>/{answer.py, reference.FCStd, part.json, iso.svg}; <out>/index.html shows them all.
reference.FCStd is what answer.py itself wrote, so script and reference cannot disagree.

  curl -L -o datasets/cadmium/train.parquet \\
    https://huggingface.co/datasets/chandar-lab/CADmium-ds/resolve/main/data/train-00000-of-00001.parquet
  .venv/bin/python scripts/cad_import.py --source datasets/cadmium/train.parquet --out datasets/cad-import --count 100
Needs Docker and the cad-grader image (scripts/cad_grader.Dockerfile).
"""
import argparse
import collections
import html
import json
import math
import random
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cad_env import IMAGE, docker_run  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LEVELS = {1: 0.4, 2: 0.4, 3: 0.2}  # share of 1-step, 2-3 step and 4+ step parts
MIN_SIDE = 2.0       # mm, smallest bounding-box side
MIN_FEATURE = 0.5    # mm, smallest edge, face width or step; rounding to 0.01 mm otherwise leaves 0.01 mm slivers
SIMPLE_SHARE = 0.1   # at most this share of parts with 6 faces or fewer (boxes, cylinders)
CHUNK = 40           # parts per container

SCRIPT = '''import os

import FreeCAD as App
import Part

V = App.Vector
doc = App.newDocument("part")
body = doc.addObject("PartDesign::Body", "Body")
xy_plane = [f for f in body.Origin.OriginFeatures if f.Role == "XY_Plane"][0]


def sketch(name, origin, x_axis, normal, curves):
    """Sketch on the plane through origin; curves use its local x and y in mm."""
    sk = body.newObject("Sketcher::SketchObject", name)
    sk.AttachmentSupport = [(xy_plane, "")]
    sk.MapMode = "FlatFace"
    x, n = V(*x_axis), V(*normal)
    sk.AttachmentOffset = App.Placement(V(*origin), App.Rotation(x, n.cross(x), n, "ZXY"))
    for kind, *c in curves:
        if kind == "line":
            sk.addGeometry(Part.LineSegment(V(*c[0]), V(*c[1])))
        elif kind == "arc":
            sk.addGeometry(Part.Arc(V(*c[0]), V(*c[1]), V(*c[2])))
        else:
            sk.addGeometry(Part.Circle(V(*c[0]), V(0, 0, 1), c[1]))
    return sk


def extrude(name, sk, depth, cut=False):
    """Add (or cut) material along the sketch normal."""
    f = body.newObject("PartDesign::Pocket" if cut else "PartDesign::Pad", name)
    f.Profile = sk
    f.Length = depth
    f.Reversed = cut  # a Pocket cuts against the normal unless reversed
    return f

'''

# Runs in the container: execute every gold script, measure the file it saved, and rebuild the part a second way.
MEASURE = r'''
import glob, json, math, os, runpy, sys
import FreeCAD as App, Part, TechDraw
V = App.Vector
def measure(path):
    doc = App.openDocument(path)
    body = [o for o in doc.Objects if o.TypeId == "PartDesign::Body"][0]
    steps = [o for o in body.Group if o.TypeId in ("PartDesign::Pad", "PartDesign::Pocket")]
    s = body.Shape
    out = dict(valid=bool(s.isValid()) and all(o.isValid() for o in steps), solids=[len(o.Shape.Solids) for o in steps],
               volumes=[o.Shape.Volume for o in steps], **shape_info(s))
    out.update(shells=len(s.Shells), smallest=smallest(s))
    svg = TechDraw.projectToSVG(s, App.Vector(1, -1, 0.8))
    App.closeDocument(doc.Name)
    return out, svg
def smallest(s):
    """Smallest edge, face width, or step between nearby parallel flat faces."""
    size = min([e.Length for e in s.Edges] + [abs(2 * f.Area / f.Length) for f in s.Faces])
    flat = [(f, f.normalAt(0, 0), f.CenterOfMass) for f in s.Faces if f.Surface.TypeId == "Part::GeomPlane"]
    for i, (f, n, c) in enumerate(flat):
        for g, m, d in flat[i + 1:]:
            step = abs((c - d).dot(n))
            if abs(n.dot(m)) > 0.9999 and 1e-5 < step < size and f.distToShape(g)[0] <= step + 0.05:
                size = step
    return size
def rebuild(steps):
    """The same part from plain solids, one per sketch face, without PartDesign."""
    solid = None
    for s in steps:
        x, n = V(*s["x_axis"]), V(*s["normal"])
        at, loops, tool = App.Placement(V(*s["origin"]), App.Rotation(x, n.cross(x), n, "ZXY")), list(s["loops"]), None
        for count in s["loops_per_face"]:
            faces = []
            for loop in [loops.pop(0) for _ in range(count)]:
                es = [Part.makeLine(V(*c[0]), V(*c[1])) if k == "line" else Part.Arc(*(V(*q) for q in c)).toShape()
                      if k == "arc" else Part.makeCircle(c[1], V(*c[0])) for k, *c in loop]
                faces.append(Part.Face(Part.Wire(Part.__sortEdges__(es))))
            faces.sort(key=lambda f: -f.Area)
            f = faces[0].cut(faces[1:]) if faces[1:] else faces[0]
            f.Placement = at.multiply(f.Placement)
            bar = f.extrude(n * s["depth"])
            tool = bar if tool is None else tool.fuse(bar)
        solid = tool if solid is None else solid.cut(tool) if s["op"] == "cut" else solid.fuse(tool)
    solid = solid.removeSplitter()
    return [solid.Volume, solid.Area]
def shape_info(s):
    b = s.optimalBoundingBox(False)
    m = sorted(s.Solids[0].PrincipalProperties["Moments"]) if s.Solids else [0, 0, 0]
    return dict(volume=s.Volume, area=s.Area, faces=len(s.Faces), sides=sorted([b.XLength, b.YLength, b.ZLength]), moments=m)
if __name__ == "__main__":
    for d in sorted(glob.glob("/w/*/")):
        try:
            runpy.run_path(d + "answer.py")
            for n in list(App.listDocuments()): App.closeDocument(n)
            r, svg = measure(d + "answer.FCStd")
            r["rebuilt"] = rebuild(json.load(open(d + "steps.json")))
            open(d + "iso.svg", "w").write(svg)
        except Exception as e:
            for n in list(App.listDocuments()): App.closeDocument(n)
            r = dict(error=f"{type(e).__name__}: {e}"[:200])
        json.dump(r, open(d + "metrics.json", "w"))
    for f in sorted(glob.glob("/bench/*/solution/reference*.FCStd")):
        doc = App.openDocument(f)
        print("BENCH", json.dumps(shape_info([o for o in doc.Objects if o.TypeId == "PartDesign::Body"][0].Shape)))
        App.closeDocument(doc.Name)
'''


def axes(angles):
    """CADmium angles -> the sketch's x axis and normal in world space.

    CADmium stores scipy as_euler("zyx") of the matrix whose ROWS are the sketch axes, so angles are
    [about z, about y, about x] of the world-to-sketch rotation. Its captions often misstate this.
    """
    a, b, c = (math.radians(v) for v in angles)
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    x = (ca * cb, -sa * cb, sb)                                      # row 0 of Rx(c) Ry(b) Rz(a)
    n = (sa * sc - ca * sb * cc, ca * sc + sa * sb * cc, cb * cc)    # row 2
    return tuple(round(v, 6) + 0.0 for v in x), tuple(round(v, 6) + 0.0 for v in n)


def merge_lines(curves):
    """Join consecutive collinear lines, so a rectangle has four edges and not five."""
    def collinear(p, q):
        if p[0] != "line" or q[0] != "line" or p[2] != q[1]:
            return False
        (ax, ay), (bx, by), (cx, cy) = p[1], p[2], q[2]
        ux, uy, vx, vy = bx - ax, by - ay, cx - bx, cy - by
        return (abs(ux * vy - uy * vx) <= 1e-4 * math.hypot(ux, uy) * math.hypot(vx, vy)
                and ux * vx + uy * vy > 0)
    out = []
    for c in curves:
        if out and collinear(out[-1], c):
            out[-1] = ("line", out[-1][1], c[2])
        else:
            out.append(c)
    if len(out) > 3 and collinear(out[-1], out[0]):
        out[0] = ("line", out.pop()[1], out[0][2])
    return out


def steps_of(desc, scale):
    """CADmium JSON -> build steps in mm, rounded to 0.01. None if a step is not a plain add or cut."""
    r = lambda v: round(v * scale, 2) + 0.0
    pt = lambda p: (r(p[0]), r(p[1]))
    steps = []
    for part in desc["parts"].values():
        ex, cs = part["extrusion"], part["coordinate_system"]
        op = {"NewBodyFeatureOperation": "add", "JoinFeatureOperation": "add",
              "CutFeatureOperation": "cut"}.get(ex["operation"])
        up, down = r(ex["extrude_depth_towards_normal"]), r(ex["extrude_depth_opposite_normal"])
        if op is None or up < 0 or down < 0 or up + down <= 0 or (not steps and op == "cut"):
            return None
        x, n = axes(cs["Euler Angles"])
        origin = tuple(round(r(t) - down * k, 2) + 0.0 for t, k in zip(cs["Translation Vector"], n))
        loops = []
        for face in part["sketch"].values():
            for loop in face.values():
                curves = []
                for name, g in loop.items():
                    if name.startswith("line"):
                        curves.append(("line", pt(g["Start Point"]), pt(g["End Point"])))
                    elif name.startswith("arc"):
                        curves.append(("arc", pt(g["Start Point"]), pt(g["Mid Point"]), pt(g["End Point"])))
                    else:
                        curves.append(("circle", pt(g["Center"]), r(g["Radius"])))
                loops.append(merge_lines([c for c in curves if c[0] != "line" or c[1] != c[2]]))
        steps.append(dict(op=op, origin=origin, x_axis=x, normal=n, loops=loops, depth=round(up + down, 2),
                          loops_per_face=[len(f) for f in part["sketch"].values()]))
    return steps


def gold_script(steps):
    src = [SCRIPT]
    for i, s in enumerate(steps, 1):
        src.append(f"# Step {i}: {'cut' if s['op'] == 'cut' else 'add material'}, {s['depth']} mm deep")
        src.append(f"sk{i} = sketch(\"Sketch{i}\", {s['origin']}, {s['x_axis']}, {s['normal']}, [")
        src += [f"    {c!r}," for loop in s["loops"] for c in loop]
        src.append("])")
        src.append(f"extrude(\"{'Cut' if s['op'] == 'cut' else 'Pad'}{i}\", sk{i}, {s['depth']}"
                   f"{', cut=True' if s['op'] == 'cut' else ''})\n")
    src.append("doc.recompute()\ndoc.saveAs(os.path.splitext(os.path.abspath(__file__))[0] + \".FCStd\")")
    return "\n".join(src) + "\n"


def signature(m):
    """Scale-free shape numbers: resizing a part does not make it a new one."""
    v = m["volume"]
    return (m["faces"], m["area"] / v ** (2 / 3), *(s / m["sides"][2] for s in m["sides"][:2]),
            *(k / v ** (5 / 3) for k in m["moments"]))


def same_shape(a, b, tol=0.01):
    return a[0] == b[0] and all(abs(x - y) <= tol * max(abs(x), abs(y), 1e-9) for x, y in zip(a[1:], b[1:]))


def reject_reason(m):
    if m is None:
        return "timed out"
    if "error" in m:
        return "script error"
    if not m["valid"] or any(n != 1 for n in m["solids"]):
        return "not one valid solid at every step"
    pairs = list(zip(m["volumes"], m["volumes"][1:]))
    if any(abs(a - b) <= 1e-4 * max(a, b) for a, b in pairs):
        return "a step changes nothing"
    if any(abs(a / b - 1) > 1e-3 for a, b in zip((m["volume"], m["area"]), m["rebuilt"])):
        return "second construction disagrees"
    if m["shells"] > 1:
        return "hidden cavity"
    if m["sides"][0] < MIN_SIDE:
        return "thinner than 2 mm"
    if m["smallest"] < MIN_FEATURE:
        return "feature under 0.5 mm"
    return None


def level(steps):
    return 1 if len(steps) == 1 else 2 if len(steps) <= 3 else 3


def run_chunk(items, bench=False):
    """Build and measure parts in one container. Returns {id: (metrics, FCStd bytes, svg)} and cad-bench shapes."""
    with tempfile.TemporaryDirectory() as tmp:
        w = Path(tmp).resolve()
        for pid, steps in items:
            (w / pid).mkdir()
            (w / pid / "answer.py").write_text(gold_script(steps))
            (w / pid / "steps.json").write_text(json.dumps(steps))
        with tempfile.NamedTemporaryFile("w", suffix=".py") as f:
            f.write(MEASURE)
            f.flush()
            mounts = ["-v", f"{w}:/w", "-v", f"{Path(f.name).resolve()}:/measure.py:ro"]
            if bench:
                mounts += ["-v", f"{ROOT / 'datasets/cad-bench'}:/bench:ro"]
            _, out = docker_run([*mounts, IMAGE, "timeout", "-s", "KILL", "150", "python", "/measure.py"], 150)
        built = {}
        for pid, _ in items:
            d = w / pid
            m = json.loads((d / "metrics.json").read_text()) if (d / "metrics.json").exists() else None
            ok = m is not None and "error" not in m
            built[pid] = (m, (d / "answer.FCStd").read_bytes() if ok else None,
                          (d / "iso.svg").read_text() if ok else None)
        return built, [json.loads(x[6:]) for x in out.splitlines() if x.startswith("BENCH ")]


def page(parts):
    """One HTML page to review every part: isometric line drawing, size, and gold script."""
    cards = []
    for p in parts:
        x, y, z = p["metrics"]["sides"]
        cards.append(f"<article><svg viewBox='-10 -10 20 20' preserveAspectRatio='xMidYMid meet'>{p['svg']}</svg>"
                     f"<h2>{p['id']}</h2><p>{len(p['steps'])} step{'s' * (len(p['steps']) > 1)}, "
                     f"{p['metrics']['faces']} faces, {z:.1f} × {y:.1f} × {x:.1f} mm</p>"
                     f"<details><summary>Gold script</summary><pre>"
                     f"{html.escape(p['script'].split(SCRIPT)[1])}</pre></details></article>")
    return ("<!DOCTYPE html><meta charset=utf-8><title>Imported CAD parts</title><style>"
            "body{font:14px system-ui;margin:24px;color:#1a1a1a;background:#fff}"
            "main{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:20px}"
            "article{border:1px solid #ccc;border-radius:6px;padding:12px;min-width:0}"
            "svg{width:100%;height:170px}svg *{vector-effect:non-scaling-stroke;stroke-width:1.2px!important}"
            "h2{font-size:13px;margin:8px 0 2px}p{margin:0 0 6px;color:#555}pre{overflow:auto;font-size:11px}</style>"
            f"<h1>{len(parts)} imported parts</h1><main>{''.join(cards)}</main><script>"
            "document.querySelectorAll('article>svg').forEach(s=>{const b=s.getBBox(),m=Math.max(b.width,b.height)*.04;"
            "s.setAttribute('viewBox',[b.x-m,b.y-m,b.width+2*m,b.height+2*m].join(' '))})</script>")


def main(a):
    import pyarrow.parquet as pq
    out = Path(a.out)
    if out.exists():
        raise FileExistsError(f"{out} exists; choose a new --out")
    table = pq.read_table(a.source, columns=["uid", "json_desc"])
    rng = random.Random(a.seed)
    want = {k: round(a.count * v) for k, v in LEVELS.items()}
    simple_left = round(a.count * SIMPLE_SHARE)
    kept, seen, why, bench, tried = [], [], collections.Counter(), [], 0
    order = rng.sample(range(table.num_rows), table.num_rows)
    pool = ThreadPoolExecutor(a.workers)
    while any(want.values()) and order:
        batch = []
        while order and len(batch) < CHUNK * a.workers:
            i = order.pop()
            desc = json.loads(table["json_desc"][i].as_py())
            size = max(max(p["description"][k] for k in ("length", "width", "height")) for p in desc["parts"].values())
            if size <= 0:
                continue
            steps = steps_of(desc, rng.uniform(20, 200) / size)
            tried += 1
            if steps is None:
                why["unsupported operation"] += 1
            elif want[level(steps)]:
                batch.append((table["uid"][i].as_py().replace("/", "-"), steps))
            else:
                tried -= 1  # level already full: never built, so not part of the yield
        chunks = [batch[k:k + CHUNK] for k in range(0, len(batch), CHUNK)]
        for n, (built, b) in enumerate(pool.map(run_chunk, chunks, [not bench and k == 0 for k in range(len(chunks))])):
            if b:
                bench = [signature(m) for m in b]
            for pid, steps in chunks[n]:
                m, fcstd, svg = built[pid]
                reason = reject_reason(m)
                sig = None if reason else signature(m)
                if sig and any(same_shape(sig, s) for s in bench):
                    reason = "matches a cad-bench reference"
                elif sig and any(same_shape(sig, s) for s in seen):
                    reason = "same shape as a kept part"
                elif sig and m["faces"] <= 6 and not simple_left:
                    reason = "too many plain shapes"
                elif sig and not want[level(steps)]:
                    reason = "level full"
                if reason:
                    why[reason] += 1
                    continue
                simple_left -= m["faces"] <= 6
                want[level(steps)] -= 1
                seen.append(sig)
                kept.append(dict(id=pid, steps=steps, metrics=m, fcstd=fcstd, svg=svg, script=gold_script(steps)))
        if not bench:
            raise RuntimeError("could not read the cad-bench references, so overlap was not checked")
    out.mkdir(parents=True)
    kept.sort(key=lambda p: (len(p["steps"]), p["metrics"]["faces"]))
    for p in kept:
        d = out / p["id"]
        d.mkdir()
        (d / "answer.py").write_text(p["script"])
        (d / "reference.FCStd").write_bytes(p["fcstd"])
        (d / "iso.svg").write_text(p["svg"])
        (d / "part.json").write_text(json.dumps(dict(source="chandar-lab/CADmium-ds", uid=p["id"].replace("-", "/"),
                                                     steps=p["steps"], metrics=p["metrics"]), indent=1))
    (out / "index.html").write_text(page(kept))
    summary = dict(kept=len(kept), tried=tried, rejected=dict(why.most_common()), seed=a.seed,
                   levels=dict(collections.Counter(level(p["steps"]) for p in kept)), bench_references=len(bench))
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", required=True, help="CADmium parquet file")
    ap.add_argument("--out", required=True)
    ap.add_argument("--count", type=int, default=100)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=5)
    main(ap.parse_args())
