"""LayoutSpace-1. Local ENU metres, offline WIR construction and scripted D."""

from copy import deepcopy
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tests.test_architecture import BASE
from wb import components, interiors, layout_space, layout_trials, stations
from wb.common import canonical, digest

ROOM = "level1/room1"
SHOP = "小店两个柜台，前场留空给等候的客人。"
CLASS = "教室要宽敞，各组在自己的操作台前制作。"


def scene(shop):
    size = [10, 10, 4.2]
    kit = "reception" if shop else "workbench"
    rooms = interiors.divide(
        1,
        "公共空间",
        dict(level=1, north=[["一", 1, "oak", "paired", [kit], [2], "open"]], south=[]),
        interiors.space(size, "east", 1),
        dict(technology="modern", requirements=[]),
    )
    room = rooms[0]
    if shop:
        poses = [[kit, -2, 2, 0], [kit, 2, 2, 0]]
    else:
        room["boundsM"][2] = -0.6
        poses = [[kit, -2, 0, 0], [kit, -2, 1.24, 2]]
    stations.record(room, kit, 2, "custom", poses)

    def build(branch):
        return components.restore(
            dict(
                plan=dict(BASE, levels=1, rooms=["hall"], roof="flat"),
                subdivision=branch,
                sizeM=size,
            )
        )

    return dict(level1=rooms), build


def exercise(shop, bounds, tools, reading, *, refer=False, mistake=""):
    floors, build = scene(shop)
    before = deepcopy(floors)
    events, audit = [], {}
    title, kit = (SHOP, "reception") if shop else (CLASS, "workbench")
    probe = dict(
        mode="inspect",
        room=ROOM,
        kit=kit,
        quote=title,
        reason="前场与活动面有何关系？",
        boundsM=bounds,
        surface="top1" if "fronts" in tools else "",
        tools=tools,
    )

    def ask(role, action, guide, ctx):
        assert (role, action, guide) == ("D", "propose", layout_trials.FOCUS)
        canonical(ctx)
        assert ctx["plan"]["rooms"] == {ROOM: "1"}
        if "inspection" not in ctx:
            if mistake == "outside" and "error" not in ctx:
                return dict(probe, boundsM=[-20, -20, 30, 30])
            return probe
        report = ctx["inspection"]
        assert report["cellsHash"] == ctx["coverage"]["cellsHash"]
        ref = report["ref"]
        if mistake == "stale" and "error" not in ctx:
            ref = "different"
        return dict(
            mode="refer" if refer else "keep",
            room=ROOM,
            kit=kit,
            quote=title,
            counts={ROOM: 2},
            issue="boundary" if refer else "distribution",
            owner="b" if refer else "",
            ref=ref,
            reading=reading,
            reason="请上级复核房间东界与操作台配置。"
            if refer
            else "维持前场及两柜台站位。",
        )

    frames = {}
    run = NS(
        model=NS(layout_trials=True),
        ask=ask,
        log=lambda ev, **kw: events.append(kw),
        capture=lambda name, images: frames.update({name: images["plan"]}),
        warnings=[],
        check=lambda: None,
    )
    assert (
        layout_trials.rehearse(run, NS(id="b"), title, "", floors, build, audit) is None
    )
    assert floors == before
    assert sum(e["stage"] == "space_inspection" for e in events) == 1
    image = frames["layout-b-" + audit["inspection"]["ref"] + "-space"]
    diagram = next(e["diagram"] for e in events if e["stage"] == "space_inspection")
    assert image.startswith(b"\x89PNG") and diagram["imageHash"] == digest(image)
    assert diagram["pixelsPerNode"] == 4 and diagram["stepM"] == 0.1
    assert sum(e["stage"] == "invalid_focus" for e in events) == bool(mistake)
    assert bool(run.warnings) == refer
    assert events[-1]["stage"] == ("refer" if refer else "keep")
    record = audit["handoff"] if refer else events[-1]["comparison"]
    assert record["designHypothesis"] == reading
    assert record["inspection"] == audit["inspection"]
    return record["inspection"], next(
        e["plan"] for e in events if e["stage"] == "coverage"
    )


def test_shop_reserves_empty_forecourt_despite_unaffected_approaches():
    probe, plan = exercise(
        True, [1, -2, 3.5, -0.5], ["area", "bypass"], "reserve", mistake="outside"
    )
    assert probe["area"]["roomOverlapM2"] == {ROOM: 3.75}
    assert probe["area"]["outsideRoomsM2"] == 0
    assert probe["area"]["reachedRectangle"]["nodes"] > 0
    assert not probe["bypass"]["lost"] and "fronts" not in probe
    assert "v" in "".join(plan["rows"])


def test_shop_crossing_strip_exposes_shared_route_without_covering_stands():
    probe, _ = exercise(True, [-4.3, -1.8, 4.3, -1.2], ["bypass"], "shared")
    assert {ROOM + "/reception1", ROOM + "/reception2"} <= set(probe["bypass"]["lost"])
    assert (
        not probe["bypass"]["touchesLostStand"] and not probe["bypass"]["coversEntry"]
    )
    assert "area" not in probe


def test_direct_loss_of_a_counter_stand_is_not_a_shared_route_finding():
    report, _ = exercise(True, [0.5, 0, 3.5, 2.4], ["bypass"], "uncertain")
    assert report["bypass"]["touchesLostStand"] == [ROOM + "/reception2"]
    assert report["bypass"]["lost"] == [ROOM + "/reception2"]


@pytest.mark.parametrize("refer", [True, False])
def test_classroom_back_gap_and_outside_space_do_not_force_same_decision(refer):
    report, plan = exercise(
        False,
        [1, -2, 3.5, 2],
        ["area", "fronts", "bypass"],
        "allocation" if refer else "uncertain",
        refer=refer,
        mistake="stale",
    )
    assert report["area"]["outsideRoomsM2"] == 10
    assert report["area"]["roomOverlapM2"] == {ROOM: 0}
    assert not report["bypass"]["lost"]
    result = report["fronts"]
    (gap,) = result["gaps"]
    assert gap["gapM"] == 0.24 and gap["edges"] == ["back", "back"]
    assert set(result["components"][0]) == set(gap["pair"])
    assert all(k["status"] == "reached" for k in result["stands"].values())
    assert all(s in "".join(plan["rows"]) for s in ("^", "v", ".", "1"))


def test_largest_rectangle_cannot_bridge_disconnected_or_unreached_cells():
    walk = NS(x=np.arange(6), y=np.arange(4), dist=np.zeros((4, 6), int))
    walk.dist[:, 2] = -1
    walk.dist[2, 0] = -1
    assert layout_space.rectangle(walk, [0, 0, 5, 3]) == dict(
        centerBoundsM=[3, 0, 5, 3], nodes=12
    )
    assert layout_space.rectangle(walk, [2, 0, 2, 3]) is None
