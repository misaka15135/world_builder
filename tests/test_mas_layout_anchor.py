"""LayoutAnchor-1. Scripted D, isolated WIR-C2 assemblies, building ENU m."""

from copy import deepcopy
from types import SimpleNamespace as NS

import pytest

from tests.test_layout_trials import fixture
from wb import (
    layout_coverage,
    layout_targets,
    layout_trials,
    stations,
    studio,
    use_routes,
)
from wb.common import Invalid

ROOM, OTHER = "level1/room1", "level1/room2"
WEST, EAST = [ROOM + "/workbench" + i for i in ("1", "2")]
TEXT = "分别在东西两侧加工，入口通到后方。"


def assembly():
    floors, build = fixture()
    room, other = floors["level1"]
    other.update(quantities=[2])
    room.update(
        fixture=studio.KIT,
        equipment=["cut", "join"],
        technology="modern",
        anchors=[[studio.KIT, "west"], [studio.KIT, "east"]],
    )
    a, b, d, e = room["boundsM"]
    y = (b + e) / 2
    poses = [[studio.KIT, a + 0.77, y, 1], [studio.KIT, d - 0.84, y, -1]]
    stations.record(room, studio.KIT, 2, "custom", poses)
    room["workroom"] = dict(
        version=studio.VERSION,
        stores=[],
        lights=studio.lighting(poses, room),
        taskGlow=True,
        roofMount=True,
        groups=["下料", "拼接"],
        reason="方便分工",
    )
    return floors, build


def referral(targets):
    return dict(
        mode="refer",
        issue="anchor",
        owner="b",
        room=ROOM,
        kit=studio.KIT,
        quote=TEXT,
        counts={ROOM: 2, OTHER: 0},
        sourceRef=targets["sourceRef"],
        groups=[EAST, WEST],
        question="方位要求是否限定墙距？保留装配、照明并复核操作面和入口通路。",
        reason="本室两组，邻室无。靠墙解释请建筑负责人复核。",
    )


def test_d_requests_review_without_authorization_or_edit():
    floors, build = assembly()
    original = deepcopy(floors)
    building = NS(id="b", scope={"model"}, parent=None)
    floor = NS(id="f", scope={"model/band1"}, parent="b")
    events, requests, models = [], [], []
    audit = {}

    def compile_floor(rows):
        models.append(build(rows))
        return models[-1]

    def ask(role, action, guide, ctx):
        assert (role, action) == (
            "D",
            "propose",
        ) and layout_targets.ANCHOR_GUIDE in guide
        targets = ctx["targets"]
        requests.append(targets)
        assert {v["room"] for v in targets["eligible"].values()} == {OTHER}
        evidence = targets["anchorReview"]["groups"]
        assert evidence[WEST] == dict(
            wall="west", nominalGapM=0.25, lampOffsetM=[0.08, 0]
        )
        assert evidence[EAST] == dict(
            wall="east", nominalGapM=0.32, lampOffsetM=[-0.01, 0]
        )
        if len(requests) == 1:
            return dict(referral(targets), authorization="granted")
        assert "字段" in ctx["error"]
        return referral(targets)

    run = NS(
        model=NS(layout_trials=True),
        check=lambda: None,
        ask=ask,
        tasks={"b": building, "f": floor},
        warnings=[],
        log=lambda ev, **data: events.append(data),
    )
    assert (
        layout_trials.rehearse(run, building, TEXT, "", floors, compile_floor, audit)
        is None
    )
    assert floors == original and len(models) == 1 and len(requests) == 2
    assert events[-1]["stage"] == "refer" and "focus" not in audit
    issue = audit["handoff"]
    assert len(run.warnings) == 1 and "待复核" in run.warnings[0]
    assert issue["returnTo"] == issue["owner"] == "b"
    request = issue["anchorReview"]
    assert request["authorization"] == "none" and request["status"] == "requested"
    targets = requests[-1]
    answer = referral(targets)
    assert request["designQuestion"] == answer["question"]
    assert list(request["groups"]) == [EAST, WEST]
    for changes in (
        dict(sourceRef="old"),
        dict(owner="f"),
        dict(groups=[WEST, WEST]),
        dict(groups=[OTHER + "/locker1"]),
        dict(groups=[WEST + "0"]),
        dict(groups=[]),
        dict(groups=[{}]),
        dict(question=" "),
        dict(quote="必须贴墙"),
        dict(moves=[]),
        dict(mode="keep"),
        dict(counts={ROOM: 1, OTHER: 0}),
    ):
        with pytest.raises(Invalid):
            layout_coverage.check(
                dict(answer, **changes), TEXT, audit["coverage"], targets=targets
            )
    with pytest.raises(Invalid):
        layout_coverage.check(answer, TEXT, audit["coverage"])
    assert not layout_trials.choices(floors["level1"][0])


def test_no_inferred_links_for_missing_physical_evidence_or_fixed_support():
    floors, build = assembly()
    room = floors["level1"][0]
    boxes = use_routes.construction(build(floors))
    del boxes[ROOM + "/taskLight1/opal1"]

    def evidence(fixed=()):
        targets = dict(protected={WEST: "wall", EAST: "wall"})
        layout_targets.anchor_review(targets, [room], boxes, fixed)
        return targets.get("anchorReview", {}).get("groups", {})

    assert evidence()[WEST]["lampOffsetM"] is None
    assert set(evidence({WEST})) == {EAST}
    del boxes[EAST + "/top1"]
    assert not evidence({WEST})
    room["anchors"].pop()
    assert not evidence()
