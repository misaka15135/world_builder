"""Assembly-1. Local ENU metres. Static support and bounded editable parts."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_floor_review import floor
from wb import architecture, assembly, component_edit, components, geometry, sight
from wb.common import Invalid


def model():
    return [
        ["底板", 0, 0, 0, 0.34, 0.20, 0.05, "slate"],
        ["柱", 1, 0, 0, 0.06, 0.05, 0.7, "oak"],
        ["托板", 2, 0, 0, 0.32, 0.20, 0.04, "copper"],
        ["物件", 3, -0.08, 0, 0.05, 0.10, 0.23, "walnut"],
        ["附件", 3, 0.08, 0, 0.05, 0.08, 0.18, "teal"],
    ]


@pytest.mark.parametrize(
    "index,col,value",
    [
        (1, 1, 2),
        (1, 1, False),
        (2, 4, 3),
        (3, 2, 0.24),
        (4, 2, -0.08),
        (2, 7, "undefined"),
        (3, 3, float("nan")),
    ],
)
def test_reject_unsafe_parts(index, col, value):
    parts = model()
    parts[index][col] = value
    with pytest.raises(Invalid):
        assembly.positions(parts, [1.3, 0.65, 1.95])


def test_reuse_and_leaf_binding_without_mutating_original():
    c = floor()
    for room in c.subdivision["level1"]:
        offers = assembly.sites(c, room)
        assert offers
        req = dict(
            name="小型展架", wall=offers[0]["wall"], parts=model(), purpose="展品支承"
        )
        built = assembly.design_trial(c, room["id"], offers, req)
        assert "assemblies" not in room
        component_edit.preflight(built)
        recipe = dict(plan=c.p, sizeM=c.size, subdivision=deepcopy(built.subdivision))
        path = room["id"] + "/assembly1/module4"
        component_edit.apply(recipe, path, dict(color="wine"))
        edited = components.restore(recipe)
        assert components.difference(built, edited) == [path]
        assert edited.index.nodes[path]["name"] == "物件"
        recipe["overrides"][path] = {"moveM": [0, 0, 0.02]}
        with pytest.raises(Invalid):
            components.restore(recipe)


@pytest.mark.skipif(not geometry.detect(), reason="Blender required")
def test_actual_mesh_and_same_room_probes():
    c = floor()
    room = c.subdivision["level1"][0]
    sites = assembly.sites(c, room)
    request = dict(name="展具", wall=sites[0]["wall"], parts=model(), purpose="布置")
    trial = assembly.design_trial(c, room["id"], sites, request)
    asset, slots, evidence = architecture.realize(
        trial, geometry.BlenderBuilder(geometry.detect()), lambda: True
    )
    assert evidence["overlaps"] == evidence["blocked"] == 0
    assert (
        room["id"] + "/assembly1/module1"
        in components.binding(trial, asset.mesh)["spans"]
    )


def stack():
    return [
        ["基脚", 0, 1, 1, 0.1, "steel"],
        ["立柱", 1, 0.3, 0.5, 0.7, "oak"],
        ["操作台", 2, 1, 1, 0.1, "oak"],
        ["左件", 3, 0.8, 0.5, 0.25, "teal"],
        ["右件", 3, 0.8, 0.5, 0.22, "wine"],
    ]


def test_resolve_columns_and_contact():
    rows = stack()
    parts = assembly.resolve(rows, [1, 0.6, 1.95])
    assert [r[2] for r in parts[-2:]] == [-0.25, 0.25]
    assert parts[2][4] == 1
    assert parts[3][4] == 0.4
    for i, value in [(1, 4), (1, True), (2, 1.1), (4, 1.94)]:
        invalid = deepcopy(rows)
        invalid[3][i] = value
        with pytest.raises(Invalid):
            assembly.resolve(invalid, [1, 0.6, 1.95])


@pytest.mark.skipif(not geometry.detect(), reason="Blender required")
@pytest.mark.parametrize("accept", [True, False])
def test_anonymous_trial_with_actual_frames_and_veto(accept):
    c = floor()
    rooms = sight.inventory(c)
    room = rooms[0]
    key = room["id"]
    offers = assembly.sites(c, c.subdivision["level1"][0])
    checks = [
        dict(id=r["id"], activity="创作", status="uncertain", reason="缺证")
        for r in rooms
    ]
    summary = dict(assessment=dict(checks=checks), floorParts=[dict(id=key)])
    events = []

    def ask(role, action, guide, data, *args, images=None):
        if role == "E":
            if "error" in data:
                assert data["error"]["verdict"]["pass"] is False
                return dict(skip="放弃")
            return dict(
                wall=offers[0]["wall"], name="新件", stack=stack(), purpose="创作"
            )
        assert "新件" not in str(data) and "操作台" not in str(data)
        assert len(data["detail"]["boxesM"]) == 5
        assert data["before"]["cameraMdeg"] == data["after"]["cameraMdeg"]
        if role == "Q":
            assert len(images) == 3
            return dict(decision="adopt", status="uncertain", reason="部分改善")
        assert role == "F" and not images and "decision" not in data
        return {"pass": accept, "issues": [] if accept else ["无改善"]}

    run = SimpleNamespace(
        ask=ask,
        active=lambda: True,
        check=lambda: None,
        model=SimpleNamespace(vision=True),
        log=lambda name, **kw: events.append((name, kw)),
    )
    builder = geometry.BlenderBuilder(geometry.detect())
    initial = (c, *architecture.realize(c, builder, run.active))
    result, review = assembly.attempt(
        SimpleNamespace(run=run, builder=builder),
        SimpleNamespace(id="tx"),
        dict(intent="创作", rooms=rooms),
        initial,
        summary,
        offers,
        checks[0],
    )
    if accept:
        assert result[1].id != initial[1].id
        assert review["floorParts"][0]["parts"]["module"] == 5
        assert review["assessment"]["checks"][0]["reason"] == "部分改善"
        assert review["assessment"]["decision"] == "uncertain"
    else:
        assert result is initial and review is summary
        assert events[-1][1]["retainedHash"] == initial[1].id
