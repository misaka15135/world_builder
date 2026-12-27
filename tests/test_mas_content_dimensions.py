"""ContentProposal-1. Local XYZ metres, isolated E choices and real preflight."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_content_trials import BOX, POINT, ROWS, SITE
from wb import content_proposals as p
from wb import content_trials as t
from wb.common import Invalid


def proposal():
    return dict(
        mounts=[
            *deepcopy(ROWS),
            ["pin1", 3, "top", -1, 0, 0.02, 0.008, "iron"],
            ["pin2", 3, "top", 1, 0, 0.01, 0.008, "iron"],
        ],
        reason="第一种结构",
    )


def decision():
    return dict(
        setM=[[4, 7, 0.016], [5, 6, 0.023], [5, 7, 0.018]], reason="分别选择三处尺寸"
    )


def diagnostics(reply):
    entry = p.record("A", 1, reply, [])
    with pytest.raises(Invalid) as failure:
        p.check_dimensions(reply, entry)
        t.assemble(reply, SITE, "south", POINT, BOX, {}, receipt=entry)
    p.failed(entry, str(failure.value), error=failure.value)
    assert entry["phase"] == "dimensions"
    return entry["violations"]


def test_authored_fields_are_distinct_from_expanded_xyz():
    reply = proposal()
    issues = diagnostics(reply)
    assert [
        (v["part"], v["field"], v["profile"], v["parameter"], v["value"])
        for v in issues
    ] == [
        (4, 7, "cylinder", "lengthM", 0.008),
        (5, 6, "cylinder", "diameterM", 0.01),
        (5, 7, "cylinder", "lengthM", 0.008),
    ]
    assert all(v["rangeM"] == [0.012, 1.95] for v in issues)
    fixed = p.repair(reply, issues, decision())
    assert reply == proposal()
    assert fixed["mounts"][:3] == reply["mounts"][:3]
    assert p.difference(p.inputs(reply), p.inputs(fixed)) == [
        dict(part=4, fields={"lengthM": [0.008, 0.016]}),
        dict(part=5, fields={"diameterM": [0.01, 0.023], "lengthM": [0.008, 0.018]}),
    ]
    assert t.assemble(fixed, SITE, "south", POINT, BOX, {})["roundParts"] == [4, 5]
    reply["mounts"][2][6] = 0
    assert diagnostics(reply)[0]["parameter"] == "depthM"


@pytest.mark.parametrize(
    "bad",
    [
        "same",
        "partial",
        "wrong",
        "repeat",
        "bool",
        "extra",
        "color",
        "name",
        "body",
        "delete",
        "skip",
        "duplicate",
        "foreign",
    ],
)
def test_no_hidden_changes_or_incomplete_decisions(bad):
    before = proposal()
    issues = diagnostics(before)
    answer = decision()
    values = answer["setM"]
    if bad == "same":
        values[0][2] = 0.008
    if bad == "partial":
        values.pop()
    if bad == "wrong":
        values[0][1] = 6
    if bad == "repeat":
        values[1] = values[0]
    if bad == "bool":
        values[0][2] = True
    if bad == "extra":
        answer["mounts"] = before["mounts"]
    if bad in ("color", "name", "body", "delete"):
        answer = p.repair(before, issues, answer)
        if bad == "delete":
            answer["mounts"].pop()
        elif bad == "body":
            answer["mounts"][1][5] = 0.14
        else:
            answer["mounts"][3][0 if bad == "name" else -1] = "oak"
    if bad in ("skip", "duplicate", "foreign"):
        rows = p.repair(before, issues, answer)["mounts"]
        answer = dict(replace=[[4, rows[3]]], reason="改行")
        if bad != "skip":
            answer["replace"].append([4 if bad == "duplicate" else 3, rows[4]])
    with pytest.raises(Invalid):
        p.repair(before, issues, answer)
    assert before == proposal()


@pytest.mark.parametrize(
    "mode", ["same", "renamed", "fix_only", "stop", "repair", "replace", "collision"]
)
def test_budget_preserved_and_no_second_attempt_on_copied_invalid_design(
    monkeypatch, mode
):
    plans = dict(A="顶部并列", B="侧面连接")
    log, calls, built = [], [], []

    def ask(role, action, guide, data, task=None):
        assert role == "E"
        if guide == t.ASSESS:
            return dict(mode="trial", plans=plans, features=["样件"], reason="补足")
        key = data["draft"]
        assert data["structuralIntent"] == plans[key]
        calls.append(key)
        if guide.startswith(p.DIMENSIONS):
            assert data["previous"] == proposal() and data["violations"] == diagnostics(
                proposal()
            )
            if mode == "stop":
                return dict(stop="无法保留主体")
            if mode == "repair":
                return decision()
            if mode in ("replace", "collision"):
                rows = p.repair(proposal(), data["violations"], decision())["mounts"]
                rows[3][2:5] = ["left", 0, 0]
                rows[4][2:5] = ["right" if mode == "replace" else "left", 0, 0]
                return dict(replace=[[4, rows[3]], [5, rows[4]]], reason="两侧")
            return proposal()
        assert guide.startswith(t.DESIGN)
        if key == "A":
            return proposal()
        assert "previous" not in data
        assert data["priorAttempts"][0]["phase"] == "dimensions"
        if mode in ("repair", "replace", "collision", "stop"):
            return dict(stop="另一构造放弃")
        if mode == "fix_only":
            return p.repair(proposal(), diagnostics(proposal()), decision())
        other = proposal()
        if mode == "renamed":
            other["mounts"][0][0] = "alt"
        return other

    def materialize(flow, task, key, base, point, proof, shots, kit, reply):
        assert reply["mounts"][:3] == ROWS
        built.append(key)
        raise Invalid("测试在完整几何预检后停止")

    monkeypatch.setattr(t, "materialize", materialize)
    monkeypatch.setattr(t.access, "geometry", lambda *a: {POINT: BOX})
    monkeypatch.setattr(t, "source_kits", lambda *a: {})
    run = SimpleNamespace(
        ask=ask, log=lambda name, **kw: log.append(kw), check=lambda: None
    )
    proof = dict(
        support=POINT,
        route=dict(status="reached", standingM=[0, 0], lengthM=1),
        neighbors={},
        touch=[],
        views={},
        blind=dict(observed="空面", unknown="用途"),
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
    assert calls == ["A", "A", "B"]
    receipts = [s["receipt"] for s in log if s["stage"] == "input_comparison"]
    if mode in ("same", "renamed", "fix_only"):
        assert (
            receipts[1]["duplicateOf"] == "A1" and receipts[2]["sameDesignAs"] == "A1"
        )
    if mode == "collision":
        assert receipts[-1]["failedParts"] == [4, 5]
    assert built == (["A"] if mode in ("repair", "replace") else [])
