"""ContentProposal-1. Isolated input comparisons in local XYZ metres."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_content_trials import BOX, POINT, ROWS, SITE
from wb import content_proposals as proposals
from wb import content_trials as t
from wb.common import Invalid


def test_dual_support_geometry_ignores_labels_and_detects_changed_span_axis():
    # Expanded tool output in sample-local XYZ metres, independent of bridge wiring.
    a = dict(
        supportBridge=[3, 1, 2],
        roundParts=[],
        parts=[
            ["a", 0, -0.1475, 0, 0.16, 0.16, 0.16, "top", 0.08, "iron"],
            ["b", 0, 0.1475, 0, 0.16, 0.16, 0.16, "top", 0.08, "iron"],
            ["c", 1, 0, 0, 0.135, 0.16, 0.04, "right", 0.14, "brass"],
        ],
    )
    b = deepcopy(a)
    b["parts"][0][0] = "renamed"
    b["parts"][1][-1] = "oak"
    assert t.structural(a) == t.structural(b)
    assert not t.different(a, b)
    b["parts"][0][2:4] = [0, -0.145]
    b["parts"][1][2:4] = [0, 0.145]
    b["parts"][2][4:8] = [0.16, 0.13, 0.04, "back"]
    assert t.structural(a) != t.structural(b)
    assert t.different(a, b)


def test_compare_before_expansion_and_reject_duplicate_across_invalid_plans(
    monkeypatch,
):
    rows = [
        ["a", 0, "top", -0.6, 0, 0.12, 0.08, 0.1, "oak"],
        ["b", 0, "top", 0.6, 0, 0.12, 0.08, 0.1, "oak"],
        ["beam", 1, "bridge", 2, 0.02, "iron"],
    ]
    events, calls = [], []

    def unavailable(mounts, *, limit):
        assert limit == SITE["limitM"]
        calls.append(deepcopy(mounts))
        raise Invalid("连接引用待核实")

    def ask(role, action, guide, data, task=None):
        assert role == "E"
        if guide == t.ASSESS:
            return dict(mode="trial", reason="旧诊断")
        assert guide.startswith(t.DESIGN)
        history = data["priorAttempts"]
        if history:
            assert history[0]["links"] == [
                dict(part=3, arms=[1, 2], parents=[0, 0], faces=["top", "top"])
            ]
            assert history[0]["reason"] == "连接引用待核实"
        if data["draft"] == "B":
            assert not data["other"] and history[1]["duplicateOf"] == "A1"
            assert (
                data["limitM"] == SITE["limitM"] and data["focus"]["support"] == POINT
            )
            if "previous" in data:
                assert history[-1]["differences"] == {"A1": [], "A2": []}
                return dict(stop="无法在此条件下构造不同连接")
        trial = deepcopy(rows)
        trial[0][0] = data["draft"]
        trial[0][-1] = "brass" if history else "oak"
        return dict(mounts=trial, reason="第" + str(len(history) + 1) + "次")

    monkeypatch.setattr(t.sample_tools, "expand", unavailable)
    monkeypatch.setattr(t.access, "geometry", lambda *a: {POINT: BOX})
    monkeypatch.setattr(t, "source_kits", lambda *a: {})
    run = SimpleNamespace(
        ask=ask, log=lambda event, **kw: events.append(kw), check=lambda: None
    )
    proof = dict(
        support=POINT,
        route=dict(status="reached", standingM=[0, 0], lengthM=1),
        neighbors={},
        touch=[],
        views={},
        blind=dict(observed="空面", unknown="未见"),
    )
    with pytest.raises(Invalid, match="未获得可观察"):
        t.attempt(
            SimpleNamespace(run=run),
            SimpleNamespace(id="t"),
            (None, None),
            POINT,
            SITE,
            {},
            proof,
            dict(intent="样件", focus=dict(quote="样件", support=POINT)),
            {POINT: dict(front="south")},
        )
    assert len(calls) == 1
    assert [
        e["receipt"]["status"] for e in events if e["stage"] == "input_comparison"
    ] == ["invalid", "duplicate", "duplicate"]
    assert "stop" in events[-1]["reply"]


def test_one_explicit_argument_only_and_unchanged_inputs():
    before = dict(mounts=deepcopy(ROWS), reason="原方案")
    edit = dict(change=dict(part=2, field="heightM", value=0.17), reason="抬高")
    after = proposals.apply(before, edit)
    assert before["mounts"] == ROWS
    assert proposals.difference(proposals.inputs(before), proposals.inputs(after)) == [
        dict(part=2, fields={"heightM": [0.15, 0.17]})
    ]
    for change in (
        dict(part=True),
        dict(field="color"),
        dict(field="profile"),
        dict(part=9),
        dict(value2=0),
    ):
        with pytest.raises(Invalid):
            proposals.apply(before, dict(edit, change=dict(edit["change"], **change)))


def test_round_profile_and_bridge_argument_diffs_survive_failed_expansion():
    before = dict(mounts=[*deepcopy(ROWS[:2]), ["cap", 1, "bridge", 2, 0.02, "iron"]])
    after = proposals.apply(
        before,
        dict(change=dict(part=3, field="thicknessM", value=0.04), reason="改变厚度"),
    )
    assert proposals.difference(proposals.inputs(before), proposals.inputs(after)) == [
        dict(part=3, fields={"thicknessM": [0.02, 0.04]})
    ]
    after["mounts"][2] = ["cap", 2, "top", 0, 0, 0.07, 0.03, "brass"]
    change = proposals.difference(proposals.inputs(before), proposals.inputs(after))
    assert change[0]["fields"]["profile"] == ["bridge", "cylinder"]


def test_conflicting_part_ids_are_measured_and_repair_can_still_correct_bad_material():
    rows = deepcopy(ROWS)
    rows.append(["pin", 2, "top", 0, 0, 0.04, 0.04, 0.04, "oak"])
    receipt = proposals.record("A", 1, dict(mounts=rows), [])
    with pytest.raises(Invalid, match="穿插"):
        t.assemble(
            dict(mounts=rows, reason="试建"),
            SITE,
            "south",
            POINT,
            BOX,
            {},
            receipt=receipt,
        )
    assert receipt["phase"] == "assembly" and receipt["failedParts"] == [3, 4]
    rows[-1][-1] = "unknown"
    invalid = proposals.record("B", 1, dict(mounts=rows), [])
    invalid["phase"] = "assembly"
    rows[-1][-1] = "oak"
    assert "duplicateOf" not in proposals.record("B", 2, dict(mounts=rows), [invalid])


def test_partial_observations_cannot_create_measured_differences():
    reply = dict(mounts=deepcopy(ROWS))
    a = proposals.record("A", 1, reply, [])
    a["phase"] = "materialize"
    proposals.built(a, dict(assetHash="a", parts=[dict(profile="block")]), [])
    assert "measured" not in a
    reply["mounts"][2][2] = "front"
    b = proposals.record("B", 1, reply, [a])
    b["phase"] = "materialize"
    part = dict(profile="block", face="front", localM=[0, 0, 0.1, 0.1, 0.1, 0.2])
    proposals.built(b, dict(assetHash="b", parts=[part]), [a])
    review = proposals.review([a, b])
    assert review[1]["differences"]["A1"][0]["fields"] == {"face": ["top", "front"]}
    assert "measuredChanges" not in review[1]


def test_review_preserves_failed_input_without_reclassifying_it_as_measured():
    reply = dict(mounts=deepcopy(ROWS))
    a = proposals.record("A", 1, reply, [])
    a.update(phase="assembly", failedParts=[1, 3])
    proposals.failed(a, "穿插")
    reply["mounts"][2][2] = "front"
    b = proposals.record("B", 1, reply, [a])
    proposals.built(b, dict(assetHash="b"), [a])
    review = proposals.review([a, b])
    assert review[0]["inputs"][2]["face"] == "top"
    assert review[0]["failedParts"] == [1, 3] and review[0]["reason"] == "穿插"
    assert "measured" not in review[0] and "measuredChanges" not in review[1]
    assert b["differences"]["A1"]
