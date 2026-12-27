"""Primary-1. Offline instance binding, measured positions and same-scope edits."""

from copy import deepcopy
from math import pi

import numpy as np
import pytest

from wb.assetlib_primary import design
from wb.assetlib_scene import PlacementTools
from wb.common import Invalid, canonical
from wb.geometry import Asset, basic
from wb.primary_geometry import fit, replace, subjects
from wb.scene import SceneCheck, empty_object, table
from wb.tasks import Scheduler

from .test_mas_assetlib_scene import sample, scene

stock = sample


def room():
    value = scene()
    old = value.data["objects"][-1]
    old["kind"] = "item_owner"
    a = value.assets[old["assetRef"]]
    a.tool = "compose.shape_owner"
    old["transform"]["scale"] = [0.15, 0.2, 0.4]
    floor = empty_object("floor", "楼板", "floor", "world", [4, 4, -0.1])
    spec = dict(size=[8, 8, 0.1])
    m = Asset(basic("box", spec), "box", spec)
    floor.update(geometry={"type": "mesh"}, assetRef=m.id, materialSlots=["white"])
    value.assets[m.id] = m
    value.data["objects"].append(floor)
    value.data["settings"].update(
        counts={"item_owner": 1, "floor": 1},
        parametric=dict(plan=dict(environment="indoor")),
    )
    SceneCheck().run(value)
    return value


def test_subject_same_scope_and_edit(stock):
    cat, rev = stock
    value = room()
    saved = canonical(value.data)
    row = subjects(value, ["desk"])["m1"]
    rev = cat.revise(rev["instance"], rev["version"], size_m=row["sizeM"])
    v, receipt = replace(cat, value, row, rev, 180)
    assert v.diff(value.data, "desk") == ["desk"] and canonical(value.data) == saved
    target = table(v.data["objects"])["desk"]
    assert target["parentId"] == "group" and target["kind"] == "item_owner"
    assert target["geometry"]["external"]["support"]["host"] == "floor"
    assert receipt["yawRad"] == pi and receipt["supportGapM"] == pytest.approx(0)
    assert np.allclose(receipt["worldBoundsM"], row["boundsM"])
    tools = PlacementTools(cat, v, (), None, target="desk")
    tools.call(
        dict(
            tool="revise", material=dict(slot=0, roughnessFactor=0.43), reason="改一件"
        )
    )
    tools.call(dict(tool="place_original", reason="复测"))
    assert tools.offer.diff(v.data, "desk") == ["desk"]
    from wb.assetlib_tools import selected_change

    proof = selected_change(v, tools.offer, "desk")
    assert proof["sameWorldGeometry"] and proof["sameUV"]
    assert proof["before"] == proof["after"] and proof[
        "vertexMaxAbsDeltaM"
    ] == pytest.approx(0)
    with pytest.raises(Invalid, match="包络"):
        tools.call(
            dict(
                tool="revise",
                uniform=dict(axis="Z", target_m=1.5),
                reason="不得改变包络",
            )
        )
    target["transform"]["translationM"][0] += 0.1
    assert not selected_change(v, tools.offer, "desk")["sameWorldGeometry"]
    with pytest.raises(Invalid, match="原主体"):
        SceneCheck().run(v)


def test_protect_child_scope_and_stale_mesh(stock):
    cat, rev = stock
    v = room()
    row = subjects(v, ["desk"])["m1"]
    assert subjects(v, ["floor"]) == {}
    with pytest.raises(Invalid, match="原有包络"):
        replace(cat, v, row, rev, 0)
    v.data["objects"].append(empty_object("child", "依存", "group", "desk", [0, 0, 0]))
    assert subjects(v, ["desk"]) == {}
    with pytest.raises(Invalid, match="无子件"):
        replace(cat, v, row, rev, 0)
    with pytest.raises(Invalid, match="原件已变"):
        replace(cat, v, dict(row, sourceMesh="bad"), rev, 0)
    with pytest.raises(Invalid):
        fit([1, 1, 2], [2, 1, 1], 45)


def test_selected_component_bypasses_furniture():
    from types import SimpleNamespace

    from wb.assetlib_primary import existing

    flow = SimpleNamespace(
        component="part",
        asset_library=True,
        run=SimpleNamespace(model=SimpleNamespace(vision=True)),
    )
    assert existing(flow, room(), "改材", "desk") is None


def test_multi_slot_validation_is_atomic(stock):
    cat, rev = stock
    patch = dict(slot=0, roughnessFactor=0.43)
    for bad in ([], [patch, patch], [patch, dict(slot=9999, roughnessFactor=0.3)]):
        with pytest.raises(Invalid):
            cat.revise(rev["instance"], rev["version"], material=bad)
    revised = cat.revise(rev["instance"], rev["version"], material=[patch])
    assert revised["overrides"]["0"]["roughnessFactor"] == 0.43


def test_clearance_is_geometric():
    from wb.primary_geometry import side_distances

    v = room()
    r = subjects(v, ["desk"])["m1"]
    lo, hi = r["boundsM"]
    r["site"]["boundsXY_M"] = [lo[0] - 1.1, lo[1] - 1.3, hi[0] + 0.22, hi[1] + 0.63]
    assert {k: p["gapM"] for k, p in side_distances(v, r).items()} == dict(
        E=0.22, N=0.63, W=1.1, S=1.3
    )


@pytest.mark.parametrize(
    "verdict", ["reject_Q", "reject_F", "bad_schema", "contradiction", "accept"]
)
def test_e_owns_choice_and_two_independent_vetoes(stock, verdict):
    cat, rev = stock
    v = room()
    base = deepcopy(v.data)
    row = subjects(v, ["desk"])["m1"]
    hit = cat.search()["hits"][0]
    # A small synthetic triangle, so choose matching bounds for this protocol fixture.
    size = hit["sizeM"]
    table(v.data["objects"])["desk"]["transform"]["scale"] = [
        size[1] / 4,
        size[0] / 3,
        size[2],
    ]
    base = deepcopy(v.data)
    row = subjects(v, ["desk"])["m1"]

    class Model:
        model = "test"
        ready = vision = True

        def request(self, role, action, guide, ctx, rec, *, images=None):
            if role == "Q":
                if len(images) == 1:
                    return dict(observation="叶片")
                assert len(images) == 3 and images[0] != images[1]
                return dict(
                    before="初稿",
                    after="新稿",
                    loss="不明",
                    difference="局部",
                    improved=verdict != "reject_Q",
                )
            if role == "F":
                assert not images and "improved" not in ctx["measured"]["observation"]
                from wb.model import review_arguments

                assert "issues" in guide and "suggestions" in guide
                if verdict == "bad_schema":
                    return review_arguments(
                        {
                            "action": "check",
                            "arguments": {"pass": True, "reason": "错键"},
                        },
                        rec,
                    )
                return review_arguments(
                    {
                        "action": "check",
                        "arguments": {
                            "pass": verdict in ("accept", "contradiction"),
                            "issues": [] if verdict == "accept" else ["用途不符"],
                        },
                    },
                    rec,
                )
            if ctx["last"].get("error") or ctx["last"].get("rejected"):
                assert not ctx["trial"] and "submit" not in ctx["tools"]
                return dict(tool="keep", reason="留稿")
            if ctx["trial"]:
                return dict(tool="submit", reason="送审")
            if ctx["observed"]:
                return dict(
                    tool="trial", id="c1", angle=0, view="iso", reason="按原尺度"
                )
            return dict(tool="look", ids=["c1"], reason="自选")

    run = Scheduler(Model(), dict(projectId=cat.project_id))
    t = run.delegate(None, "试件", {"desk"}, "layout")
    candidate, result = design(
        run, t, cat, "更换", v, row, dict(category=hit["category"]), None
    )
    assert base == v.data
    assert result["accepted"] == (verdict == "accept")
    assert (candidate is v) == (verdict != "accept")
    assert sum(c["role"] == "F" for c in run.calls) == int(verdict != "reject_Q")


def test_assignments_distinguish_real_furniture_from_what_it_carries():
    from wb.local_placement import separate_subjects

    class Run:
        def ask(self, *args):
            return dict(
                routes=[
                    dict(slot=2, mode="add", spec="other"),
                    dict(slot=3, mode="replace", spec="unknown"),
                    dict(slot=1, mode="replace", spec="x"),
                    dict(slot=1, mode="add", spec="x"),
                ]
            )

        def log(self, *args, **kwargs):
            pass

    jobs = {i: dict(quote=str(i), purpose="示例", on="x") for i in range(1, 4)}
    extras, priority = separate_subjects(
        Run(), None, "要求", {}, dict(x=["A"], other=["B"]), jobs
    )
    assert extras == {2: dict(jobs[2], on="other")}
    assert priority == [dict(request="1", instances=["A"], purpose="示例")]
    assert jobs[2]["on"] == "x"
