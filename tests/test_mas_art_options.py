"""ArtReview-7. Isolated ENU m panels, opaque px, scripted C and Q, no service."""

import pytest

from tests.test_mas_art_survey import (
    ENTRIES,
    FRONT,
    GROUP,
    LEFT,
    OTHER,
    RIGHT,
    ROOM,
    SIDE,
    SurveyReply,
    panel,
    review,
)
from wb import art_review as art

BLOCKER = GROUP + "/screen1"
ALIAS = ([0, 0, 1], [0.4, 2, 1], 80)


def test_supplement_needs_distinct_eyes_and_applicable_stations():
    poses = dict(A=FRONT, alias=ALIAS, B=SIDE)
    probes = {
        k: dict(subjectPx=5, projectedPx=6, limitation=None, blockersPx={})
        for k in poses
    }
    assert art.supplement(poses, probes, {}, []) is None
    assert art.supplement(dict(A=FRONT, alias=ALIAS), probes, {}) is None
    menu = art.supplement(poses, probes, {}, ["A"])
    assert menu["needsUseView"] and set(menu["available"]) == {"A", "B"}
    before = {"B": dict(cameraMdeg=SIDE, limitation=None)}
    menu = art.supplement(poses, probes, before, ["A"])
    assert menu["useViews"] == ["A"] and list(menu["probe"]) == ["A"]
    probes["A"]["limitation"] = "partial"
    assert art.supplement(poses, probes, before, ["A"]) is None
    menu = art.supplement(poses, probes, before, ["A", "B"])
    assert not menu["needsUseView"] and menu["useViews"] == []
    assert list(menu["available"]) == list(menu["probe"]) == ["alias"]


def test_permissions_separate_visible_read_only_requests_and_edits():
    foreign = "level1/room2/group1"
    fixed = ROOM + "/locked1"
    plan = dict(scope="activity", room=ROOM, focus=GROUP)
    base = dict(
        A=dict(limitation=None, visiblePx={OTHER: 2, foreign: 60}),
        B=dict(limitation=None, visiblePx={GROUP: 2}),
        bad=dict(limitation="partial", visiblePx={fixed: 15}),
    )
    rights = art.permissions(
        plan,
        base,
        {GROUP, OTHER, foreign, fixed},
        {OTHER: {}, foreign: {}, fixed: {}},
        [GROUP],
    )
    assert rights["writableByView"] == {"A": [OTHER], "B": []}
    assert rights["requestOnlyByView"] == {"A": [GROUP], "B": [GROUP]}
    assert set(rights["readOnlyGroups"]) == {fixed, foreign}
    assert list(rights["movable"]) == [OTHER]


class Reply(SurveyReply):
    def request(self, role, action, guide, ctx, receipt, **kw):
        if guide == art.BIND:
            assert BLOCKER in ctx["leaves"]
            return dict(parts=[LEFT, RIGHT], reason="两片为观察目标，前方另有挡片")
        if guide == art.VIEWS:
            views = ["A", "threshold"] if self.mode == "empty" else ["A", "B"]
            return dict(views=views, reason="原位核实两片")
        if role == "Q":
            assert "internalPx" not in ctx
        if guide.startswith(art.LIMIT) or guide.startswith(art.DESIGN):
            assert ctx["internalPx"]["A"][LEFT][BLOCKER] > 0
            assert BLOCKER not in ctx["internalPx"]["A"].get(RIGHT, {})
            if self.mode == "move":
                assert guide.startswith(art.DESIGN)
                assert GROUP in ctx["writableByView"]["A"]
                return dict(
                    gap="同组两件重叠",
                    options=[
                        dict(idea="移位", cost="失去原站位", view="A", lead=GROUP),
                        dict(idea="保留", cost="仍有遮挡", view="B", lead=GROUP),
                    ],
                    pick=1,
                    path=GROUP,
                    change="平移整组",
                    reason="希望解除内部重叠",
                    test="看左片",
                    veto="遮挡",
                    gain=dict(kind="unblock", path=LEFT, blocker=BLOCKER),
                )
            assert guide.startswith(art.LIMIT) and art.CONTENT in guide
            assert not ctx["movable"] and GROUP in ctx["readOnlyGroups"]
            assert "available" not in ctx and "probe" not in ctx
            if self.mode == "empty":
                assert ctx["before"]["threshold"]["limitation"] == "noProjection"
                return dict(keep="没有互补眼点")
            return dict(
                decision="refer",
                owner="content",
                view="A",
                target=RIGHT if self.mode == "other" else LEFT,
                blocker=OTHER if self.mode == "foreign" else BLOCKER,
                reason="原位重叠",
                question="核对遮挡关系",
                preserve="保留两片",
                test="复核原位",
                **({"path": GROUP} if self.mode == "mixed" else {}),
            )
        return super().request(role, action, guide, ctx, receipt, **kw)


@pytest.mark.parametrize(
    "mode", ["empty", "refer", "foreign", "other", "mixed", "move"]
)
def test_no_illegal_recheck_or_group_move(monkeypatch, mode):
    audit = {}
    rows = review(
        monkeypatch,
        mode,
        model=Reply(mode),
        audit=audit,
        repeat=mode == "refer",
        locked=mode not in ("move", "empty"),
        extra=[panel(BLOCKER, -0.225, 1, 0.045)],
        poses=dict(ENTRIES, A=FRONT, alias=ALIAS) if mode == "empty" else None,
    )
    assert "request" not in rows and "recheck" not in rows
    if mode == "refer":
        issue = audit["handoff"]
        assert rows["referral"]["blockedPx"] == issue["blockedPx"] > 0
        assert issue["imageHash"] == rows["before"]["views"]["A"]["imageHash"]
        assert issue["target"] == LEFT and issue["blocker"] == BLOCKER
        assert issue["owner"] == "content" and issue["status"] == "pending"
        assert "keep" in rows and "skip" in rows
    else:
        assert not audit and "referral" not in rows
        assert ("keep" if mode == "empty" else "rollback") in rows
        if mode == "move":
            assert "整组平移" in rows["rollback"]["reason"]
