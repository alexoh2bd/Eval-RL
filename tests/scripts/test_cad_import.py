"""scripts/cad_import.py: rotation rule, line merging, and an end-to-end build of a part with a known volume."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import cad_env  # noqa: E402
import cad_import  # noqa: E402

has_image = subprocess.run(["docker", "image", "inspect", cad_env.IMAGE], capture_output=True).returncode == 0


def loop(*pts):
    return {f"line_{i}": {"Start Point": a, "End Point": b} for i, (a, b) in enumerate(zip(pts, pts[1:] + pts[:1]), 1)}


def part(loops, op="NewBodyFeatureOperation", depth=1.0, angles=(0, 0, 0), at=(0, 0, 0)):
    return {"coordinate_system": {"Euler Angles": angles, "Translation Vector": at},
            "sketch": {"face_1": {f"loop_{i}": x for i, x in enumerate(loops)}},
            "extrusion": {"extrude_depth_towards_normal": depth, "extrude_depth_opposite_normal": 0.0, "operation": op}}


def test_axes_follow_cadmium_order():
    assert cad_import.axes([0, 0, 0]) == ((1, 0, 0), (0, 0, 1))
    # DeepCAD part 0047/00475335: the front plane. CADmium's caption wrongly calls this a turn about Z.
    assert cad_import.axes([0, 0, -90]) == ((1, 0, 0), (0, -1, 0))
    assert cad_import.axes([-90, 0, 0]) == ((0, 1, 0), (0, 0, 1))


def test_merge_lines_and_unsupported_steps():
    square = loop([0, 0], [0, 0.5], [0, 1], [1, 1], [1, 0])  # left edge split in two
    steps = cad_import.steps_of({"parts": {"a": part([square])}}, 10)
    assert len(steps[0]["loops"][0]) == 4
    assert cad_import.steps_of({"parts": {"a": part([square], op="CutFeatureOperation")}}, 10) is None
    assert cad_import.steps_of({"parts": {"a": part([square], op="IntersectFeatureOperation")}}, 10) is None


@pytest.mark.skipif(not has_image, reason=f"needs Docker image {cad_env.IMAGE}")
def test_build_known_volumes_and_rejects():
    base, small = loop([0, 0], [1, 0], [1, 1], [0, 1]), loop([0.2, 0.2], [0.7, 0.2], [0.7, 0.7], [0.2, 0.7])
    far = loop([3, 3], [4, 3], [4, 4], [3, 4])
    make = lambda *ps: cad_import.steps_of({"parts": dict(enumerate(ps))}, 10)
    items = [
        ("cut", make(part([base]), part([small], "CutFeatureOperation", 0.4))),        # 1000 - 5*5*4
        ("tilted", make(part([base]), part([base], "JoinFeatureOperation", 0.5, (0, 0, -90)))),  # 1000 + 500 in -Y
        ("noop", make(part([base]), part([far], "CutFeatureOperation", 1.0))),
        ("apart", make(part([base]), part([far], "JoinFeatureOperation", 1.0))),
    ]
    ring = lambda a, b: {"loop_1": {"circle_1": {"Center": [2, 2], "Radius": a}}, "loop_2": {"circle_1": {"Center": [2, 2], "Radius": b}}}
    rings = part([])
    rings["sketch"] = {"face_1": ring(2, 1.5), "face_2": ring(1.5, 1)}      # share a circle: one sketch cannot hold both
    items += [("rings", make(rings)),
              ("sliver", make(part([base]), part([loop([0, 0], [0.999, 0], [0.999, 1], [0, 1])], "CutFeatureOperation", 0.4)))]
    built, _ = cad_import.run_chunk(items)
    assert built["cut"][0]["volume"] == pytest.approx(900) and cad_import.reject_reason(built["cut"][0]) is None
    assert built["tilted"][0]["volume"] == pytest.approx(1500)
    assert sorted(built["tilted"][0]["sides"]) == pytest.approx([10, 10, 15])
    assert cad_import.reject_reason(built["noop"][0]) == "a step changes nothing"
    assert cad_import.reject_reason(built["apart"][0]) == "not one valid solid at every step"
    assert cad_import.reject_reason(built["rings"][0]) is not None
    assert cad_import.reject_reason(built["sliver"][0]) == "feature under 0.5 mm"
