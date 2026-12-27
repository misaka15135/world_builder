"""StoreyStudio-1. Offline geometry and simulated decisions, ENU metres."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from wb import components
from wb import storey_studio as studio
from wb.common import Invalid, canonical

from .test_layout_trials import fixture


def test_room_scope_and_views():
    floors, build = fixture()
    c = build(floors)
    key = next(iter(studio.rooms(c)))
    before = canonical(c.cells)
    options, menu = studio.inventory(studio.rooms(c)[key])
    original, s = studio.observe(c, key)
    assert options and menu and len(original) == 3 and s["pixels"]["door"]
    first = next(iter(menu))
    candidate, actions, changed = studio.apply(
        c, key, menu, dict(actions=[first]), build
    )
    assert all(components.within(p, key) for p in changed)
    assert (
        studio.observe(candidate, key)[0] != original and canonical(c.cells) == before
    )
    for order in (
        dict(actions=[first, first]),
        dict(actions=["unknown"]),
        dict(free=[["none", 1, 0, 0, "north"]]),
        dict(free=[["desk", 1, 104, 0, "keep"]]),
    ):
        with pytest.raises(Invalid):
            studio.apply(c, key, menu, order, build, actions)
    assert canonical(c.cells) == before


def test_upper_level_views_and_actual_repair():
    floors, _ = fixture()
    second = deepcopy(floors["level1"])
    for r in second:
        r["id"] = r["id"].replace("level1", "level2")
    floors["level2"] = second
    from .test_architecture import BASE

    def build(branch):
        return components.restore(
            dict(
                plan=dict(BASE, levels=2, rooms=["hall", "hall"], roof="flat"),
                subdivision=branch,
                sizeM=[16, 13, 8.4],
            )
        )

    c = build(floors)
    key = second[0]["id"]
    original = canonical(c.cells)
    assert studio.observe(c, key)[1]["cameras"]["door"][0][2] > 4
    events = []

    def ask(role, action, guide, ctx, *args, **kwargs):
        assert bool(kwargs.get("images")) == (role == "Q")
        if role == "Q":
            return dict(observation="measured", improved=True)
        if role == "F":
            return {"pass": True, "issues": [], "suggestions": []}
        ids = list(ctx["actions"])
        if guide == studio.PLAN:
            return dict(plans=[dict(actions=[ids[0]]), dict(actions=[ids[1]])])
        if "decision" in ctx:
            assert (
                "base" not in ctx
                and ctx["parentSteps"]
                and ctx["decision"]["tool"] == "revise_A"
            )
            return dict(actions=[ids[2]])
        if "R1" not in ctx["trials"]:
            return dict(tool="revise_A", reason="move")
        return dict(tool="submit_R1")

    run = SimpleNamespace(
        ask=ask,
        check=lambda: None,
        log=lambda event, **data: events.append((event, data)),
    )
    new, result = studio.run_room(run, SimpleNamespace(id="t"), "frame", c, key, build)
    assert result["accepted"] and result["option"] == "R1"
    assert sum(t == "storey_trial" for t, _ in events) == 3
    assert canonical(c.cells) == original and all(
        components.within(p, key) for p in components.difference(c, new)
    )


def test_repair_form_and_protected_ledger():
    floors, build = fixture()
    c = build(floors)
    key = next(iter(studio.rooms(c)))
    room = studio.rooms(c)[key]
    options, menu = studio.inventory(room)
    line = next(iter(menu.values()))
    assert studio.decode(dict(actions={"one": line}), menu) == [line]
    with pytest.raises(Invalid):
        studio.decode(dict(actions=["outdated-key"]), menu)
    locked = deepcopy(room)
    locked["anchors"] = [[line[0], "west"]]
    assert line[0] not in studio.inventory(locked)[0]
    with pytest.raises(Invalid):
        studio.apply(c, key, menu, dict(free=[line]), lambda branch: build(floors))


def test_veto_keeps_the_exact_original():
    floors, build = fixture()
    c = build(floors)
    key = next(iter(studio.rooms(c)))
    before = canonical(c.cells)
    votes = []

    def ask(role, action, guide, ctx, *args, **kwargs):
        if role == "Q":
            return dict(improved=True, observation="visible")
        if role == "F":
            votes.append(1)
            return {"pass": False, "issues": ["blocked"], "suggestions": []}
        if guide == studio.PLAN:
            return dict(plans=[dict(actions=[next(iter(ctx["actions"]))])])
        return dict(tool="submit_A" if "submit_A" in ctx["tools"] else "keep")

    run = SimpleNamespace(ask=ask, check=lambda: None, log=lambda *a, **kw: None)
    new, result = studio.run_room(run, SimpleNamespace(id="t"), "frame", c, key, build)
    assert (
        new is c
        and canonical(c.cells) == before
        and not result["accepted"]
        and votes == [1]
    )


def test_only_malformed_reviews_can_be_requested_again():
    calls = []

    def ask(role, act, guide, ctx):
        calls.append(ctx)
        if len(calls) == 1:
            return {"pass": True, "issues": "none"}
        return {"pass": False, "issues": ["obscured"]}

    result = studio.adjudicate(SimpleNamespace(ask=ask), {"room": "x"})
    assert not result["pass"] and len(calls) == 2 and "correction" in calls[1]


def test_grounded_counts_are_wire_safe():
    import numpy as np

    from wb import storey_assets

    bounds = {
        "a": np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]]),
        "b": np.array([[0.0, 0.0, 2.0], [1.0, 1.0, 3.0]]),
    }
    n = storey_assets.grounded(bounds, 0.0)
    assert n == 1 and canonical(dict(groundedBodies=n, canReplace=n == 1))


def test_non_overlapping_operations_resolve_to_one_pose():
    floors, build = fixture()
    c = build(floors)
    key = next(iter(studio.rooms(c)))
    _, menu = studio.inventory(studio.rooms(c)[key])
    k, n, x, y, f = next(r for r in menu.values() if r[2] and r[3] and r[4] != "keep")
    _, steps, _ = studio.apply(
        c,
        key,
        menu,
        dict(free=[[k, n, x, 0, "keep"], [k, n, 0, y, "keep"], [k, n, 0, 0, f]]),
        build,
    )
    assert steps == [[k, n, x, y, f]]
    with pytest.raises(Invalid):
        studio.apply(
            c, key, menu, dict(free=[[k, n, x, 0, "keep"], [k, n, -x, y, f]]), build
        )


def test_split_requires_independent_ground_contact(monkeypatch):
    import numpy as np

    from wb import storey_assets as inventory

    base = "level2/room1/mixed1"
    boxes = {
        base + "/a": np.array([[0.0, 0.0, 3.0], [1.0, 1.0, 4.0]]),
        base + "/b": np.array([[2.0, 0.0, 3.0], [3.0, 1.0, 4.0]]),
        base + "/c": np.array([[2.0, 0.0, 4.0], [3.0, 1.0, 4.1]]),
    }
    mesh = {
        "components": {"nodes": [dict(id=k, name=k) for k in boxes]},
        "positions": [0, 0, 0],
    }
    v = SimpleNamespace(
        data=dict(objects=[dict(id="host", assetRef="building")]),
        assets={"building": SimpleNamespace(mesh=mesh)},
    )
    monkeypatch.setattr(inventory, "world", lambda _: {"host": np.eye(4)})
    monkeypatch.setattr(inventory.primary_carry, "bounds", lambda *args: dict(boxes))
    original = {"item": dict(owner="host", path=base, name="unit", site=dict(zM=3.0))}
    members = inventory.members(v, original)
    assert set(members) == {"itemp1", "itemp2"}
    assert members["itemp1"]["floorPeers"] == [base + "/b", base + "/c"]
    assert members["itemp2"]["floorPeers"] == [base + "/a"]
    boxes[base + "/c"][:, 2] += 0.3
    assert inventory.members(v, original) == original


@pytest.mark.parametrize("north,inside,clear", [(False, 0.8, 3), (True, 6.8, 2)])
def test_late_addition_respects_the_original_threshold(north, inside, clear):
    from wb.storey_assets import reserve

    rows = [dict(boundsM=[0, 0, 6, 7], northDoor=north, id="level2/room1")]
    with pytest.raises(Invalid, match="门前保留区"):
        reserve(rows, [2, inside, 0], [4, inside + 0.4, 1])
    reserve(rows, [2, clear, 0], [4, clear + 0.4, 1])
    reserve(rows, [0, inside, 0], [1, inside + 0.4, 1])
