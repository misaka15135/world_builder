"""ContentRevision-1. ENU metres. Isolated role replies and synthetic mesh receipts."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_content_trials import BOX, POINT, ROWS, SITE, kit
from wb import architecture
from wb import content_revision as rev
from wb import content_trials as t
from wb.common import Invalid

INTENT = "桌上有带横杆的样件，人能走到桌边坐下"
PLAN = dict(
    mode="trial",
    features=["样件", "横杆"],
    plans=dict(A="顶部托住", B="向前伸出"),
    reason="空桌",
)


def test_features_and_distinct_approaches():
    scope = dict(intent=INTENT)
    assert rev.plan(PLAN, scope)["features"] == ["样件", "横杆"]
    assert rev.plan(dict(mode="trial", reason="旧回执"), scope) == {}
    for change in (
        dict(features=["未提到"]),
        dict(features=["横杆", "横杆"]),
        dict(plans=dict(A="相同", B="相同")),
    ):
        with pytest.raises(Invalid):
            rev.plan(dict(PLAN, **change), scope)


def test_support_only_does_not_count_as_second_design():
    rows = deepcopy(ROWS)
    for row in rows:
        row[1] += 1
    rows.insert(0, ["plinth", 0, "top", 0, 0, 0.32, 0.28, 0.02, "brass"])
    assert not t.different(kit(ROWS), kit(rows))
    rows[-1][2] = "right"
    assert t.different(kit(ROWS), kit(rows))


def test_round_diameter_is_one_factor_but_profile_and_resize_are_two():
    rows = deepcopy(ROWS)
    rows[2] = ["cap", 2, "top", 0, 0, 0.08, 0.03, "brass"]
    edit = dict(key="A", part=3, row=deepcopy(rows[2]), reason="加宽")
    edit["row"][5] = 0.12
    assert kit(t.single(dict(mounts=rows), edit)["mounts"])["roundParts"] == [3]
    edit["row"] = ROWS[2]
    with pytest.raises(Invalid, match="一个尺寸"):
        t.single(dict(mounts=rows), edit)


def test_conflicted_geometry_is_seen_even_after_renaming():
    rows = deepcopy(ROWS)
    rows.append(["pin", 2, "top", 0, 0, 0.04, 0.04, 0.04, "iron"])
    seen = set()
    for error in ("穿插", "重复"):
        with pytest.raises(Invalid, match=error):
            t.assemble(
                dict(mounts=rows, reason="试建"),
                SITE,
                "south",
                POINT,
                BOX,
                {},
                seen=seen,
            )
        rows[-1][0] = "renamed"
        rows[-1][-1] = "oak"


def test_review_requires_observation_and_move_from_this_draft():
    draft = rev.review(
        dict(mounts=ROWS),
        dict(
            views=dict(station=[120, [5, 8, 0]]),
            blind=dict(observed="方块", unknown="上部不清"),
        ),
        SITE["limitM"],
    )
    assert draft["visibility"][2]["px"]["station"] == 0
    edit = dict(
        key="A", ref="3-left", reason="保持高度", feature="横杆", evidence="上部不清"
    )
    change = rev.resolve(edit, draft, PLAN["features"])
    assert change["part"] == 3 and change["row"][2] == "left"
    assert ROWS[2][2] == "top"
    for update in (dict(ref="3-top"), dict(feature="外壳"), dict(evidence="其他稿")):
        with pytest.raises(Invalid):
            rev.resolve(dict(edit, **update), draft, PLAN["features"])


@pytest.mark.parametrize(
    "outcome,retained",
    [
        ("revise", "R"),
        ("keep", "A"),
        ("same", "A"),
        ("hidden", "B"),
        ("repeat", "A"),
        ("base", None),
        ("refer", None),
        ("veto", None),
    ],
)
def test_bounded_revision_and_handoff(monkeypatch, outcome, retained):
    events = []
    audit = {}
    built = []
    shots = dict(station=[[0, 0, 1], [1, 1, 1], 60], high=[[1, 0, 2], [1, 1, 1], 60])
    route = dict(
        status="reached",
        standingM=[0, 0],
        lengthM=1,
        observedFrom="west",
        front="south",
    )
    proof = dict(
        support=POINT,
        neighbors={},
        route=route,
        frontRoute=dict(status="blocked"),
        touch=[],
        blind=dict(observed="空面", unknown="无"),
        views={k: dict(supportPx=10, partPx=[]) for k in shots},
    )

    def materialize(flow, task, key, base, point, source, cameras, model, reply):
        built.append(key)
        paths = model["sourcePaths"]
        boxes = {path: [i, 0, 0, i + 1, 1, 1] for i, path in enumerate(paths)}
        if key == "R":
            boxes[paths[-1]][5] = 2
        image = "A" if outcome == "hidden" and key == "R" else key
        result = dict(
            proof,
            assetHash=key,
            parts=[dict(profile="block") for _ in paths],
            views={
                k: dict(
                    supportPx=10,
                    partPx=[4, 5, 0 if image == "A" else 2],
                    hash=image,
                    cameraMdeg=cam,
                )
                for k, cam in cameras.items()
            },
            blind=dict(
                observed="立柱", unknown="顶端被挡" if key == "A" else "侧面不明"
            ),
        )
        return dict(
            built=(boxes, SimpleNamespace(id=key)), kit=model, proof=result, reply=reply
        )

    def ask(role, action, guide, data, task=None, **kwargs):
        if guide == t.SCOPE:
            return dict(
                mode="inspect",
                quote="样件",
                content="小件",
                support=POINT,
                reason="空面",
            )
        if guide == t.EDGE:
            return dict(side="west", reason="仅侧面观察")
        if guide == t.PICK:
            return dict(site="1", reason="有空余")
        if guide == t.ANGLE:
            return dict(view="high", reason="俯视")
        if guide == t.ASSESS:
            assert data["intent"] == INTENT and data["observerFace"] == "left"
            return (
                dict(mode="refer", reason="需调整承载面")
                if outcome == "refer"
                else PLAN
            )
        if guide.startswith(t.DESIGN):
            assert data["plans"] == PLAN["plans"]
            rows = deepcopy(ROWS)
            if data["draft"] == "B" and outcome != "repeat":
                rows[2][2] = "front"
            return dict(mounts=rows, reason="构造")
        if guide.startswith(t.REFINE):
            assert role == "E" and data["features"] == PLAN["features"]
            if outcome != "repeat":
                assert "3-front" not in data["drafts"]["A"]["faceChanges"]
            if outcome == "same":
                return dict(
                    key="A",
                    part=3,
                    row=ROWS[2],
                    reason="无效同参",
                    feature="横杆",
                    evidence="顶端被挡",
                )
            return dict(
                key="A",
                feature="横杆",
                evidence="顶端被挡",
                ref="3-left",
                reason="移向观察面",
            )
        if guide == t.DECIDE:
            assert data["intent"] == INTENT
            if outcome in ("same", "hidden"):
                assert "R" not in data["trials"] and "revision" not in data
            else:
                delta = data["revision"]
                assert delta["source"] == "A" and [
                    p["id"] for p in delta["changed"]
                ] == [3]
                assert delta["views"]["station"]["deltaPx"] == [0, 0, 2]
            return dict(
                choice=retained or ("R" if outcome == "veto" else "base"),
                reason="按观察选择",
            )
        assert role == "F" and guide == t.CHECK
        return {
            "pass": outcome != "veto",
            "issues": ["不可辨"] if outcome == "veto" else [],
        }

    monkeypatch.setattr(
        architecture, "realize", lambda *a: (SimpleNamespace(id="base"),)
    )
    monkeypatch.setattr(
        t.access, "geometry", lambda c, a: c if isinstance(c, dict) else {POINT: BOX}
    )
    monkeypatch.setattr(t.evidence, "inventory", lambda c: {POINT: dict(front="south")})
    monkeypatch.setattr(t.evidence, "route", lambda *a: proof["frontRoute"])
    monkeypatch.setattr(t.evidence, "edge_routes", lambda *a: dict(west=route))
    monkeypatch.setattr(t.evidence, "measure", lambda *a, **kw: proof)
    monkeypatch.setattr(t.evidence, "cameras", lambda *a: shots)
    monkeypatch.setattr(t.evidence, "frames", lambda *a: ({}, {}))
    monkeypatch.setattr(t.portable, "rects", lambda *a: {"1": SITE})
    monkeypatch.setattr(t, "record_geometry", lambda *a: None)
    monkeypatch.setattr(t, "source_kits", lambda *a: {})
    monkeypatch.setattr(t, "materialize", materialize)
    run = SimpleNamespace(
        ask=ask,
        log=lambda event, **kw: events.append(kw),
        warnings=[],
        active=lambda: True,
        check=lambda: None,
    )
    result = t.rehearse(
        SimpleNamespace(run=run, builder=None),
        SimpleNamespace(id="t"),
        INTENT,
        "完整活动",
        {},
        lambda f: SimpleNamespace(cells=[]),
        audit,
    )
    assert (result and result["proof"]["assetHash"]) == retained
    assert (
        audit["handoff"]["intent"] == INTENT
        and audit["handoff"]["frontStatus"] == "blocked"
    )
    assert audit["handoff"]["observedFrom"] == "west"
    assert events[-1]["stage"] == ("checkpoint" if retained else "declined")
    if not retained:
        assert events[-2]["stage"] == "referred"
    if outcome == "repeat":
        assert built == ["A", "R"]
        assert any("原样重交" in r.get("reason", "") for r in events)
    if outcome == "same":
        assert built == ["A", "B"]
    if outcome == "refer":
        assert built == []
