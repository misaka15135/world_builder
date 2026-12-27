"""ArtReview-5. Synthetic opaque ENU metre geometry and simulated role replies."""

from types import SimpleNamespace

import numpy as np
import pytest

from wb import access, art_observation, art_review, components, sight
from wb.common import Invalid
from wb.tasks import Scheduler

GROUP = "level1/room1/unit1"
ROOM = GROUP.rpartition("/")[0]
LEFT, RIGHT = GROUP + "/left1", GROUP + "/right1"
OTHER = "level1/room1/unit2"
FRONT = ([0, 0, 1], [0, 2, 1], 80)
BACK = ([0, -1, 1], [0, -3, 1], 80)
SIDE = ([0.6, 0, 1], [-0.45, 2, 1], 80)
ENTRIES = {"threshold": BACK, "passage": ([0, -2, 1], [0, -4, 1], 80)}


def panel(path, x, y, r):
    a, b, c, d = (
        [x - r, y, 1 - r],
        [x + r, y, 1 - r],
        [x + r, y, 1 + r],
        [x - r, y, 1 + r],
    )
    return (
        dict(id=path),
        np.array([[a, b, c], [a, c, d]], float),
        np.full((2, 3), 140, np.uint8),
    )


def mesh(monkeypatch, extra=()):
    pieces = [
        panel(LEFT, -0.45, 2, 0.2),
        panel(RIGHT, 0.45, 2, 0.2),
        panel(GROUP + "/base1", 0, 3, 0.23),
        *extra,
    ]
    monkeypatch.setattr(sight, "partition", lambda *a, **kw: pieces)
    return art_observation.Survey((), GROUP, [LEFT, RIGHT])


def test_no_projection_occlusion_partial_and_foreign_subject_are_distinct(monkeypatch):
    survey = mesh(monkeypatch)
    assert survey.project(BACK)[2]["limitation"] == "noProjection"
    assert survey.project(FRONT)[2]["limitation"] is None
    with pytest.raises(Invalid):
        art_observation.Survey((), GROUP, [OTHER + "/left1"])
    hidden = mesh(monkeypatch, [panel(OTHER, 0, 1, 0.5)]).project(FRONT)[2]
    assert hidden["projectedPx"] > 0 == hidden["subjectPx"]
    assert hidden["limitation"] == "occluded" and hidden["blockersPx"] == {
        OTHER: hidden["projectedPx"]
    }
    partial = mesh(monkeypatch, [panel(OTHER, 0.225, 1, 0.14)]).project(FRONT)[2]
    assert partial["subjectPx"] > 0 and partial["limitation"] == "partial"
    assert partial["unseen"] == [RIGHT]


def test_same_eye_with_another_aim_does_not_make_two_stations():
    rows = {
        str(i): dict(cameraMdeg=([0, 0, 1], [i, 2, 1], 80), limitation=None)
        for i in (0, 1)
    }
    assert len(art_review.valid_eyes(rows)) == 1


class SurveyReply:
    ready = True
    vision = True
    model = "offline"

    def __init__(self, mode):
        self.mode = mode

    def request(self, role, action, guide, ctx, receipt, *, images=None):
        if guide == art_review.SELECT:
            assert "camerasMdeg" not in ctx
            if self.mode == "no_group":
                return dict(
                    missing="清单缺对应承载组",
                    owner="handoff",
                    question="请核实该功能是否已有承载组",
                )
            return dict(
                focus=GROUP,
                quote="两片",
                goal="比较侧向和正面",
                assumption="可从两侧接近",
                reason="检查能否分开辨认",
                scope="parts",
                subject="两片",
            )
        if guide == art_review.BIND:
            assert set(ctx["leaves"]) == {LEFT, RIGHT, GROUP + "/base1"}
            if self.mode in ("content", "handoff"):
                return dict(
                    missing="目标连接件未被绑定",
                    owner=self.mode,
                    question="请核对承载组内实物",
                )
            return dict(
                parts=[LEFT, OTHER if self.mode == "borrow" else RIGHT],
                reason="绑定所需叶件",
            )
        if guide == art_review.VIEWS:
            if self.mode == "lost_entry":
                assert not ctx["probe"]["threshold"]["limitation"]
                return dict(views=["A", "B"], reason="只补看两个近景")
            assert ctx["probe"]["threshold"]["limitation"] == "noProjection"
            assert ctx["probe"]["A"]["subjectPx"] > 0
            return dict(views=list(ENTRIES), reason="保留两处原入口对照")
        if role == "Q":
            assert (
                not {"intent", "goal", "focus", "subject", "parts", "probe", "leaves"}
                & ctx.keys()
            )
            assert len(images) == 1
            return dict(
                first="中央方块", point=[500, 500], unknown="用途", basis="边缘形状"
            )
        if guide == art_review.RECHECK:
            assert ctx["needed"] == 2 and set(ctx["available"]) == {"A", "B", "alias"}
            views = {"short": ["A"], "duplicate": ["A", "alias"]}.get(
                self.mode, ["A", "B"]
            )
            return dict(views=views, reason="正侧两处检查同一组")
        if self.mode == "lost_entry":
            if guide == art_review.DESIGN:
                return dict(
                    gap="首读落在中间底座",
                    options=[
                        dict(view="A", lead=GROUP, idea="留出右边界", cost="左侧裁切"),
                        dict(
                            view="B", lead=GROUP, idea="保留斜向间距", cost="入口遮挡"
                        ),
                    ],
                    pick=1,
                    reason="观察边界变化",
                    path=GROUP,
                    change="偏移",
                    test="从正面检查轮廓",
                    veto="入口缺片",
                )
            assert role == "E"
            return dict(
                ticket=ctx["ticket"],
                path=GROUP,
                decision="accept",
                reason="试建检查",
                deltaM=[-1.1, 0],
            )
        assert guide == art_review.DESIGN
        assert set(ctx["before"]) == {"A", "B", *ENTRIES}
        assert ctx["before"]["A"]["firstOnSubject"] is False
        assert ctx["entryBefore"]["passage"]["subjectPx"] == 0
        return dict(keep="不能用补看消除入口缺口")


def review(
    monkeypatch,
    mode,
    *,
    model=None,
    audit=None,
    repeat=False,
    extra=(),
    locked=False,
    poses=None,
):
    original = mesh(monkeypatch, extra)
    monkeypatch.setattr(
        sight, "inventory", lambda c: [dict(id=ROOM, groups=[dict(path=GROUP)])]
    )
    spans = {k: (0, 3) for k in (*original.leaves.values(), OTHER + "/other1")}
    monkeypatch.setattr(components, "binding", lambda c, mesh: dict(spans=spans))
    entries = dict(ENTRIES)
    if mode == "lost_entry":
        entries["threshold"] = ([0, -1, 1], [0, 2, 1], 30)

        def trial(flow, initial, study, path, receipt):
            shift = [*receipt["deltaM"], 0]
            pieces = [(p, xyz + shift, rgb) for p, xyz, rgb in original.pieces]
            monkeypatch.setattr(sight, "partition", lambda *a, **kw: pieces)
            after = art_observation.Survey((), GROUP, [LEFT, RIGHT])
            for pose in (FRONT, SIDE):
                assert not after.project(pose)[2]["limitation"]
            return (initial[0], SimpleNamespace(id="shifted"), [], {}), [LEFT, RIGHT]

        monkeypatch.setattr(art_review, "build", trial)
        monkeypatch.setattr(art_review.movement, "ranges", lambda *a, **kw: {})
    monkeypatch.setattr(sight, "entry_cameras", lambda depth: entries)
    monkeypatch.setattr(
        access, "shared_state", lambda *args: dict(neighbors={}, stationsM={})
    )
    monkeypatch.setattr(access, "movable", lambda *args: {GROUP: dict(locked=locked)})
    menu = dict(entries, A=FRONT, B=SIDE, alias=([0, 0, 1], [0.1, 2, 1], 80))
    monkeypatch.setattr(art_observation.Survey, "menu", lambda *args: poses or menu)
    c = SimpleNamespace(
        index=SimpleNamespace(paths=[]),
        cells=[],
        p={"door": True},
        subdivision={"level1": [{}]},
        overrides={},
        arrival={},
        size=[4, 6, 3],
        sheltered=False,
        sky_ports={},
    )
    initial = c, SimpleNamespace(id="test", mesh={}), [], {}
    run = Scheduler(model or SurveyReply(mode), {"contentHash": "fixture"})
    task = run.delegate(None, "test", {"unit"}, "fixture")
    args = (SimpleNamespace(run=run), task, "两片", {}, initial)
    result = art_review.inspect(*args, audit=audit)
    assert result is initial
    if repeat:
        n = len(run.calls)
        second = {}
        assert art_review.inspect(*args, audit=second) is initial
        assert (
            len(run.calls) == n and run.events[-1]["stage"] == "skip" and second == {}
        )
        assert sum(r.get("stage") == "referral" for r in run.events) <= 1
    assert any(r["role"] == "E" for r in run.calls) == (mode == "lost_entry")
    return {r["stage"]: r for r in run.events if r["event"] == "art_review"}


def test_two_new_eyes_preserve_both_failed_entrances(monkeypatch):
    ev = review(monkeypatch, "two")
    assert set(ev["before"]["views"]) == set(ENTRIES)
    assert set(ev["supplement"]["views"]) == {"A", "B"}
    assert "proposal" in ev and "keep" in ev


@pytest.mark.parametrize("mode", ["short", "duplicate", "borrow"])
def test_one_eye_or_foreign_part_cannot_rescue_a_proposal(monkeypatch, mode):
    ev = review(monkeypatch, mode)
    assert "rollback" in ev and "proposal" not in ev


@pytest.mark.parametrize("owner", ["content", "handoff"])
def test_missing_object_is_referred_before_selecting_a_camera(monkeypatch, owner):
    ev = review(monkeypatch, owner)
    assert ev["referral"]["owner"] == owner and ev["referral"]["path"] == GROUP
    assert "cameras" not in ev and "before" not in ev and "keep" in ev


def test_unbound_carrier_is_referred_without_inventing_a_group(monkeypatch):
    ev = review(monkeypatch, "no_group")
    assert ev["referral"]["path"] is None and ev["referral"]["owner"] == "handoff"
    assert "inventory" not in ev and "keep" in ev


def test_unselected_entrance_lost_even_though_both_close_views_still_see_parts(
    monkeypatch,
):
    ev = review(monkeypatch, "lost_entry")
    assert set(ev["before"]["views"]) == {"A", "B"}
    assert ev["entry_after"]["views"]["threshold"]["limitation"] == "partial"
    assert ev["rollback"]["reason"] == "试稿丢失原入口目标依据"
    assert "compare" not in ev


class RoomReply(SurveyReply):
    attempts = 0

    def request(self, role, action, guide, ctx, receipt, **kwargs):
        if guide == art_review.SELECT:
            goal = super().request(role, action, guide, ctx, receipt, **kwargs)
            return dict(goal, focus=ROOM)
        if guide == art_review.REFOCUS:
            self.attempts += 1
            assert self.attempts == 1
            assert ctx["goal"]["focus"] == ROOM
            assert [g["path"] for g in ctx["candidates"]] == [GROUP]
            assert "other1" not in ctx["candidates"][0]["leaves"]
            if self.mode == "truncated":
                raise Invalid("模型响应被截断")
            if self.mode == "missing":
                return dict(
                    missing="无法绑定两片", owner="handoff", question="请核对承载组"
                )
            patch = {
                "repeat": dict(focus=ROOM),
                "neighbor": dict(focus=OTHER),
                "foreign": dict(focus="level1/entry/unit1"),
                "swap": dict(witness="other1"),
                "change": dict(goal="另一活动"),
                "fabricate": dict(excerpt="三片"),
            }.get(self.mode, {})
            return dict(
                dict(
                    focus=GROUP,
                    witness="left1",
                    excerpt="两片",
                    basis="左片与相邻片的相对位置",
                    remaining="整体关系尚未核实",
                ),
                **patch,
            )
        if guide.startswith(art_review.BIND):
            assert ctx["goal"]["check"]["witness"] == LEFT
            if self.mode == "lost":
                return dict(parts=[RIGHT], reason="改用邻片")
            guide = art_review.BIND
        if guide == art_review.DESIGN:
            assert ctx["goal"]["goal"] == "比较侧向和正面"
            assert ctx["goal"]["check"]["remaining"] == "整体关系尚未核实"
        return super().request(role, action, guide, ctx, receipt, **kwargs)


def test_one_room_correction_keeps_the_original_goal_and_failed_eyes(monkeypatch):
    ev = review(monkeypatch, "two", model=RoomReply("two"), repeat=True)
    assert ev["goal"]["reply"]["focus"] == ROOM
    assert ev["refocused"]["goal"]["focus"] == GROUP
    assert ev["refocus_request"]["inputs"]["goal"] == ev["goal"]["reply"]
    assert "proposal" in ev and "referral" not in ev and "keep" in ev
    assert set(ev["before"]["views"]) == set(ENTRIES)


@pytest.mark.parametrize(
    "mode",
    [
        "repeat",
        "foreign",
        "neighbor",
        "swap",
        "change",
        "fabricate",
        "lost",
        "truncated",
    ],
)
def test_invalid_room_correction_stops_without_retry_or_referral(monkeypatch, mode):
    model = RoomReply(mode)
    ev = review(monkeypatch, mode, model=model, repeat=True)
    assert model.attempts == 1 and "rollback" in ev
    assert not {"referral", "cameras", "request"} & ev.keys()


@pytest.mark.parametrize("mode", ["missing", "content", "handoff"])
def test_missing_evidence_delivery_is_distinct_from_a_failed_camera(monkeypatch, mode):
    audit = {}
    ev = review(
        monkeypatch,
        mode,
        model=RoomReply(mode) if mode == "missing" else None,
        audit=audit,
        repeat=True,
    )
    packet = audit["handoff"]
    assert packet["status"] == "pending" and packet["room"] == ROOM
    assert packet["attempt"] == ev["referral"]["attempt"]
    assert packet["path"] == (None if mode == "missing" else GROUP)
    assert packet["goal"]["goal"] == ev["goal"]["reply"]["goal"]
    assert ("candidates" if mode == "missing" else "leaves") in packet["evidence"]
    assert "cameras" not in ev and "keep" in ev
    packet["goal"].clear()
    assert ev["referral"]["goal"]
