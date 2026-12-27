"""Portable-2 ownership checks only. Stub scene probes, ENU m, local XYZ m."""

from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

from tests.test_handoff import AUX, BAY, MAIN, PAIR, POINT
from tests.test_mas_handoff_draft import session, too_many
from wb import (
    access,
    activity_space,
    architecture,
    assembly,
    cross_review,
    floor_review,
    handoff,
    handoff_pending,
    handoff_support,
    portable,
    sample_review,
    sight,
)
from wb.common import Invalid, canonical, digest
from wb.tasks import Scheduler

GROUP = POINT.rpartition("/")[0]
PATHS = [GROUP + f"/portable1/module{i}" for i in (1, 2, 3)]
TEXT = "甲乙两室使用同一件双脚架，必须有横梁"
SCOPE = dict(
    kind="assembly",
    objectQuote="双脚架，必须有横梁",
    quotes=["双脚架", "横梁"],
    supportQuote="",
)


def test_corrected_input_keeps_explicit_joint_but_cannot_replace_the_scope():
    mounts = [
        ["a", 0, "top", -0.6, 0, 0.08, 0.05, 0.12, "steel"],
        ["b", 0, "top", 0.6, 0, 0.08, 0.05, 0.12, "steel"],
        ["link", 2, "bridge", 1, 0.024, "oak"],
    ]
    reply = dict(mounts=mounts, reason="保留横梁和支脚")

    # The geometry tool already tested the expansion. Its result has a single parent per row.
    def expanded(rows):
        if len(rows) != 3:
            raise Invalid("初稿需3至5件")
        return [
            *deepcopy(rows[:2]),
            ["link", 2, "left", 0, 1, 0.142, 0.05, 0.024, "oak"],
        ], []

    _, book, calls, data, seed = session(reply)
    data.update(intent=TEXT, sampleScope=deepcopy(SCOPE))
    state, _, _ = seed(too_many(), expand=expanded)
    assert calls[0]["sampleScope"] == SCOPE and len(calls) == 1
    assert state["submittedMounts"] == mounts
    assert book.states[1]["mounts"][2][2] == "left"
    mounts[2][3] = 999
    assert state["submittedMounts"][2][3] == 1
    _, book, calls, data, seed = session(dict(reply, sampleScope=dict(quotes=[])))
    data.update(intent=TEXT, sampleScope=deepcopy(SCOPE))
    with pytest.raises(Invalid):
        seed(too_many(), expand=expanded)
    assert not book.states and data["sampleScope"] == SCOPE and len(calls) == 1


@pytest.mark.parametrize(
    "outcome",
    ["receive_no", "missing", "owner_no", "f_no", "ok", "receiver", "wrong_leaf"],
)
def test_two_feet_stay_with_owner_on_each_veto(monkeypatch, outcome):
    source = dict(
        version="Portable-2",
        sourcePaths=PATHS,
        supportBridge=[3, 2, 1],
        placements=[dict(support=POINT, front="south", offsetM=[0, 0])],
        parts=[
            ["a", 0, -0.108, 0, 0.08, 0.05, 0.12, "top", 0.06, "steel"],
            ["b", 0, 0.108, 0, 0.08, 0.05, 0.12, "top", 0.06, "steel"],
            ["link", 2, 0, 0, 0.136, 0.05, 0.024, "left", 0.108, "oak"],
        ],
        sizeM=[0.296, 0.05, 0.12],
        roundParts=[],
    )
    original = deepcopy(source)
    rooms = [dict(id=MAIN, name="甲", portableKit=source), dict(id=AUX, name="乙")]
    c = SimpleNamespace(
        subdivision=dict(level1=rooms),
        cells=[],
        room_parts={MAIN: [], AUX: []},
        index=SimpleNamespace(
            paths=[POINT, *PATHS],
            nodes={POINT: dict(kind="top"), **dict.fromkeys(PATHS)},
        ),
    )
    initial = (c, SimpleNamespace(id="original"), {}, {})
    boxes = {
        POINT: [-1, -1, 0.9, 1, 1, 1],
        PATHS[0]: [-0.148, -0.025, 1, -0.068, 0.025, 1.12],
        PATHS[1]: [0.068, -0.025, 1, 0.148, 0.025, 1.12],
        PATHS[2]: [-0.068, -0.025, 1.096, 0.068, 0.025, 1.12],
    }

    def stub(module, name, result):
        monkeypatch.setattr(module, name, lambda *args, **kw: deepcopy(result))

    receiver = outcome in ("receiver", "wrong_leaf")
    intent, plan = TEXT, PAIR
    question = dict(group=GROUP, support=POINT, quote=SCOPE["objectQuote"])
    pickup = BAY + "/shelf2"
    copy_paths = [BAY + f"/portable1/module{i}" for i in (1, 2, 3)]
    if receiver:
        tail = "乙区架上也放一副"
        intent = "甲区台上放双脚架，必须有横梁。" + tail
        plan = dict(PAIR, mainQuote=intent.split("。")[0], auxQuote=tail)
        leaf = pickup if outcome == "receiver" else BAY + "/top1"
        boxes[leaf] = [2, -1, 0.9, 4, 1, 1]
        c.index.paths.append(leaf)
        c.index.nodes[leaf] = dict(kind="shelf")
        question = dict(group=BAY, support=leaf, quote=tail)
        question["delivery"] = dict(
            **question,
            version="ContentDelivery-1",
            axes="ENU",
            units="m",
            status="pending",
            intent=intent,
            assetHash="original",
            cellsHash=digest(canonical(c.cells)),
            boxM=boxes[leaf],
            touch=[],
            measurement=dict(
                frontStatus="blocked",
                observedFrom="south",
                status="blocked",
                standingM=None,
                lengthM=None,
            ),
        )
        stub(handoff_pending, "check_measurement", None)
    trial_boxes = deepcopy(boxes)
    for old, new in zip(PATHS, copy_paths):
        trial_boxes[new] = [
            v + 3 if i in (0, 3) else v for i, v in enumerate(boxes[old])
        ]
    monkeypatch.setattr(
        access, "geometry", lambda c, a: boxes if a.id == "original" else trial_boxes
    )
    stub(access, "fronts", {GROUP: "south", BAY: "south"})
    stub(access, "shared_state", dict(stationsM={}, neighbors={MAIN: True, AUX: True}))
    stub(activity_space, "snapshot", dict(measuredPortals=[]))
    stub(sight, "inventory", rooms)
    stub(assembly, "sites", [])
    stub(handoff, "inventory", ({}, {"1": dict(path=POINT, front="south")}, {BAY: {}}))
    stub(
        handoff,
        "observe",
        dict(path=BAY, blind={}, views=dict(face=dict(cameraMdeg=[[], [], 60]))),
    )
    stub(portable, "rects", {})
    stub(portable, "clusters", {"1": source})
    stub(sample_review, "observe", dict(visible=[1, 2, 3]))
    stub(
        cross_review,
        "inspection",
        dict(
            shelf=BAY + "/shelf2",
            cameraMdeg=[[], [], 60],
            visiblePx=[20, 20, 20],
            paths=[BAY + f"/portable1/module{i}" for i in (1, 2, 3)],
        ),
    )
    stub(sight, "room_probe", ({}, {}))
    stub(handoff, "travel", dict(verified=True, collect={}))
    stub(handoff, "station", dict(primaryPx=180))
    stub(floor_review, "check_trial", None)
    stub(architecture, "realize", (SimpleNamespace(id="candidate"), {}, {}))
    monkeypatch.setattr(sight, "partition", lambda scene, asset, *a: asset.id)
    monkeypatch.setattr(
        sight,
        "raster",
        lambda name, *a: (np.full((1, 1, 3), int(name == "candidate")), None),
    )
    stub(sight, "png", b"")

    def construct(base, room, stock, site, kit):
        assert base is c and room == AUX
        assert kit["supportBridge"] == [3, 2, 1] and kit["sourcePaths"] == PATHS
        return deepcopy(base), []

    monkeypatch.setattr(handoff, "construct", construct)
    checked = []
    comparison = handoff_support.comparison

    def check_roots(base, built, held, point, roots, reason):
        checked.append((held["support"], point, list(roots)))
        return comparison(base, built, held, point, roots, reason)

    monkeypatch.setattr(handoff_support, "comparison", check_roots)
    monkeypatch.setattr(
        portable,
        "verify_pair",
        lambda built, model, kit, pickup: ([], next(portable.addresses(kit))[2]),
    )
    run = Scheduler(SimpleNamespace(portable_design=True, cross_review=True), {})
    task = run.delegate(None, "首层", {"item"}, "offline")
    seen = []

    def ask(role, action, guide, data, *args, **kwargs):
        seen.append((role, deepcopy(data)))
        if role == "D":
            return plan
        if role == "Q":
            if "quotes" in data:
                return dict(
                    checks=[
                        dict(ids=[1, 2], reason="两脚"),
                        dict(
                            ids=[] if outcome == "missing" else [3], reason="横梁待核"
                        ),
                    ]
                )
            if "facts" in data:
                return dict(
                    supported=True,
                    mainSupported=True,
                    recognizable=True,
                    reason="均可使用",
                )
            return deepcopy(SCOPE)
        if role == "F":
            deny = outcome == "f_no"
            return {"pass": not deny, "issues": ["拒绝"] if deny else []}
        if "verdict" in data:
            assert data["direction"] is None
            return dict(reject="不以改层位掩盖原问题")
        if "groups" in data:
            return dict(mode="reuse", group=1, reason="整组复用")
        if "locations" in data and "trial" not in data:
            if outcome == "receive_no":
                return dict(reject="不接收")
            return dict(places=[1], widthM=0.6, stance="accept", reason="同意")
        if "places" in data:
            return dict(rows=[[1, 2, 1, 1, 1, 0]], take=2, reason="两件支脚同层")
        if "trial" in data:
            return dict(accept=outcome != "owner_no", reason="主区复核")
        return dict(samples=[], point=1, widthM=0.6, reason="复用")

    run.ask = ask
    summary = dict(
        assessment=dict(
            checks=[
                dict(id=r["id"], status="uncertain", reason="待核", activity="取用")
                for r in rooms
            ]
        )
    )
    selected, report = handoff.review(
        SimpleNamespace(run=run, builder=None),
        task,
        "item",
        intent,
        dict(supportQuestion=question),
        initial,
        summary,
        [{}],
        early=True,
    )
    expected = dict(
        version="Portable-2", supportBridge=[3, 2, 1], sourcePaths=PATHS, support=POINT
    )
    packet = next(d["samples"]["1"] for r, d in seen if r == "E" and "locations" in d)
    assert {k: packet[k] for k in expected} == expected
    record = report["handoff"]
    accepted = outcome in ("ok", "receiver")
    assert source == original and record["adopted"] is accepted
    assert (selected is initial) is (not accepted)
    assert [
        list(e["changes"].values()) for e in run.events if e["event"] == "propose"
    ] == [[selected[1].id]] * 2
    final = [d for r, d in seen if r == "F"]
    if outcome == "receive_no":
        assert not checked and not final and "不接收" in record["reason"]
        return
    if receiver:
        assert checked == [(leaf, pickup, copy_paths[:2])]
        offer = next(d for r, d in seen if r == "E" and "points" in d)
        assert (
            offer["receiverSupport"]["support"] == leaf and "supportTask" not in offer
        )
        assert offer["sampleScope"]["quotes"] == SCOPE["quotes"]
        if outcome == "wrong_leaf":
            assert not final and "承载叶" in record["reason"]
            return
        assert final[0]["facts"]["supportTask"]["support"] == pickup
        assert (
            final[0]["facts"]["sampleScope"]["placement"]["original"]["quote"] == tail
        )
    else:
        assert checked == [(POINT, POINT, PATHS[:2])]
    assert [
        d["facts"]["portableSource"] for r, d in seen if r == "Q" and "facts" in d
    ] == [expected]
    assert [
        d["trial"]["portableSource"] for r, d in seen if r == "E" and "trial" in d
    ] == [expected]
    assert len(final) == 1 and final[0]["facts"]["portableSource"] == expected
    assert record["portableSource"] == expected
    assert final[0]["facts"]["sampleScope"]["quotes"] == SCOPE["quotes"]
    if not accepted:
        revisions = [d for r, d in seen if r == "E" and "verdict" in d]
        assert len(revisions) == 1
        assert revisions[0]["portableSource"] == expected
        assert revisions[0]["features"] == record["features"]
        assert revisions[0]["verdict"] == record["verdict"]
    if outcome == "missing":
        assert len(record["unproven"]) == 2 and all(
            "横梁" in s for s in record["unproven"]
        )
