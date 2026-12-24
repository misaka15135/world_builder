"""Urban-1 regression. All model replies are offline and may run concurrently."""

from copy import deepcopy

import numpy as np
import pytest

from wb.common import Invalid, digest
from wb.creation import CreationFlow
from wb.export import GlbExporter
from wb.library import Library
from wb.project import Project
from wb.scene import SceneCheck, project
from wb.urban import layout, observer, plan

PLAN = dict(
    name="商住中心",
    style="海港",
    size=[132, 128, 48],
    night=True,
    coverage=0.40,
    lotM=29,
    landmarks=[
        dict(
            name="北塔",
            type="building",
            size=[20, 20, 48],
            count=1,
            zone="north",
            finish="navy",
        )
    ],
)
ROADS = {"x": [[11, 7], [53, 11], [81, 6]], "y": [[42, 9], [90, 6]]}


@pytest.mark.parametrize(
    "field,value,reason",
    [
        ("count", 45, "分区代理"),
        ("zone", "village", "zone"),
        ("finish", "invalid", "饰面"),
    ],
)
def test_landmark_feedback_identifies_which_limit(field, value, reason):
    p = deepcopy(PLAN)
    p["landmarks"][0][field] = value
    with pytest.raises(Invalid, match="北塔.*" + reason):
        plan.brief(p)


def test_connected_and_allocated():
    p = deepcopy(PLAN)
    roads, blocks, fixed, space = layout.fit_roads(ROADS, p)
    assert fixed[0][2] >= p["size"][1] * 0.64
    assert roads != ROADS and blocks == plan.streets(roads, p)
    g = plan.graph(roads, p)
    assert g["junctions"] == len(roads["x"]) * len(roads["y"])
    reached = {0}
    for _ in g["nodesM"]:
        for a, b, width in g["edges"]:
            assert 5 <= width <= 20
            if {a, b} & reached:
                reached.update((a, b))
    assert len(reached) == len(g["nodesM"])
    assert g["blocks"] == len(blocks)
    assert plan.eligible("建造一座都市")
    assert plan.eligible("丘陵与河流穿过的城市")
    assert not plan.eligible("制作城市中的图书馆室内场景")


def test_independent_landmarks_and_compass():
    rec = ["slab", "grid", "plant", "neon_cyan"]
    with pytest.raises(Invalid, match="重复"):
        plan.focus(dict(forms=[rec, rec]), 2)
    p = deepcopy(PLAN)
    p["landmarks"] = [
        dict(p["landmarks"][0], name=side + "办公楼", zone="flanks")
        for side in ("西侧", "东侧")
    ]
    plan.brief(p)
    _, _, fixed, _ = layout.fit_roads(ROADS, p)
    assert fixed[0][1] < 66 < fixed[1][1]


def test_visible_surface_wins_per_pixel():
    z = np.full((8, 8), -np.inf)
    rgb = np.zeros((8, 8, 3))
    mask = np.zeros((8, 8))
    on = np.zeros((8, 8), bool)
    for level in (1, 3, 2):
        observer.paint(
            np.array([[[1, 1, level], [6, 1, level], [1, 6, level]]]),
            np.array([[level, 1, 2]]),
            level,
            z,
            rgb,
            mask,
            on,
            np.array([level == 3]),
        )
    assert mask[2, 2] == rgb[2, 2, 0] == 3 and on[2, 2] and mask[7, 7] == 0


class CityModel:
    ready = True
    model = "fixture"

    def request(self, role, action, guide, ctx, rec):
        if role == "A":
            return (
                dict(landmarks=PLAN["landmarks"])
                if "initial" in ctx
                else deepcopy(PLAN)
            )
        if role == "B":
            return dict(
                districts=[
                    dict(name=name, center=[x, 50], heightM=[7, 21], plot=1)
                    for name, x in (("市场", 25), ("商办", 75))
                ]
            )
        if role == "D":
            return ROADS
        if role == "F":
            assert ctx["evidence"]["view"]["coverage"] > 0
            return {"pass": True, "issues": []}
        if "rounds" in ctx:
            assert ctx["rounds"][0]["measurements"]["hashes"]["plan"]
            return dict(diagnosis="检验低覆盖回退", fill=0.75, front=1, lights=1, mix=0)
        if "buildings" in ctx:
            return dict(forms=[["step", "grid", "clock", "neon_cyan"]])
        if "roads" in ctx:
            return dict(
                kit=["bus", "lamp", "tree", "flag"],
                pavement="gray",
                mark="white",
                spacingM=15,
                accent="neon_mint",
            )
        return dict(
            masses=["shaft", "offset"],
            skins=["grid", "shutters"],
            crowns=["spire", "gable"],
            walls=["stone", "ink"],
            glow=["neon_cyan", "neon_red"],
            pitchM=3.6,
            signRate=0.4,
        )


def test_pixels_to_candidate_reopen_and_export(tmp_path):
    p = Project(tmp_path / "WIR", True)

    def refine(plan):
        if not plan["draft"]["refine"]:
            return dict(draft=dict(plan["draft"], refine=True))
        return True

    engine = CreationFlow(p, Library(p), CityModel(), None, confirm=refine)
    frames = {}
    engine.run.capture = lambda step, f: frames.update({step: f})
    cid = engine.execute("夜景港口街区")
    data = p.candidate.value.data
    vis = data["settings"]["parametric"]["visual"]
    assert len(frames) >= 2
    assert (
        vis["selected"] == 1 and vis["rounds"][0]["loss"] <= vis["rounds"][-1]["loss"]
    )
    assert not p.doc["revision"]
    p.accept(cid, p.base)
    p = Project(tmp_path / "WIR")
    checks = SceneCheck().run(p.value)
    assert checks["collision"] == "pass"
    snap = project(p.value, p.doc)
    assert snap["lighting"] == "night" and any(
        "emissive" in m for m in snap["materials"]
    )
    measurements, _ = observer.inspect(p.value, lambda: None, {})
    assert measurements["hashes"] == {k: digest(v) for k, v in frames[1].items()}
    assert GlbExporter().write(p, tmp_path / "scene.glb")["verified"]
