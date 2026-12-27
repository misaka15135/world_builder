"""ArtReview-8. Isolated Sight-1 mesh in ENU m. Scripted roles, no service."""

from types import SimpleNamespace as NS

import numpy as np
import pytest

from tests.test_mas_art_survey import GROUP, SurveyReply, review
from wb import art_attention, art_review
from wb.common import Invalid

SURFACE, TARGET, STAND, HIT = [GROUP + "/" + p for p in ("top1", "a1", "b1", "c1")]


def box(path, x, width, bottom, top):
    points = np.array(
        [
            [x + i * width / 2, y, z]
            for z in (bottom, top)
            for y in (1.3, 1.6)
            for i in (-1, 1)
        ]
    )
    faces = [
        (0, 2, 3, 1),
        (4, 5, 7, 6),
        (0, 1, 5, 4),
        (2, 6, 7, 3),
        (0, 4, 6, 2),
        (1, 3, 7, 5),
    ]
    tri = np.array([t for a, b, c, d in faces for t in ((a, b, c), (a, c, d))])
    return dict(id=path), points[tri], np.full((len(tri), 3), 120, np.uint8)


class Attention(SurveyReply):
    def request(self, role, action, guide, ctx, receipt, **kw):
        if guide == art_review.BIND:
            return dict(parts=[SURFACE, TARGET], reason="台面及待辨认的小件")
        if guide == art_review.VIEWS:
            return dict(views=["A", "B"], reason="核对正面与侧面")
        if role == "Q":
            assert not {"support", "internalPx", "target", "hit"} & ctx.keys()
        if guide.startswith((art_review.DESIGN, art_review.LIMIT)):
            assert ctx["before"]["A"]["opinion"]["hitPath"] == HIT
            if self.mode == "gap":
                assert HIT not in ctx["support"]["on"]
            else:
                assert ctx["support"]["on"][STAND] == [SURFACE]
            assert ctx["contentLocked"] == (self.mode == "lock")
            if self.mode == "keep":
                return dict(keep="不请求改动这处遮挡")
            reply = dict(
                decision="refer",
                owner="content",
                diagnosis="priority",
                view="A",
                target=TARGET,
                surface=SURFACE,
                hit=HIT,
                adjust=STAND,
                reason="首读落在相邻物，原目标实见",
                question="请核实可否在原面内后移独立陈列架",
                test="原位复看目标是否获得首读",
                preserve="保留小件及原站位",
            )
            if self.mode == "wrong":
                reply["hit"] = STAND
            if self.mode == "self":
                reply["adjust"] = TARGET
            if self.mode == "geometry":
                reply.update(diagnosis="occlusion", blocker=STAND)
                del reply["adjust"]
            if self.mode == "other_eye":
                reply["view"] = "threshold"
            return reply
        return super().request(role, action, guide, ctx, receipt, **kw)


@pytest.mark.parametrize(
    "mode", ["ok", "lock", "wrong", "self", "other_eye", "gap", "geometry", "keep"]
)
def test_single_question_bound_to_anonymous_hit_and_measured_support(monkeypatch, mode):
    pieces = [
        box(SURFACE, 0, 1.2, 0.55, 0.64),
        box(TARGET, -0.32, 0.18, 0.64, 0.88),
        box(STAND, 0, 0.25, 0.64, 0.8),
        box(HIT, 0, 0.22, 0.81 if mode == "gap" else 0.8, 1.2),
    ]
    audit = {}
    rows = review(
        monkeypatch,
        mode,
        model=Attention(mode),
        extra=pieces,
        audit=audit,
        locked=mode == "lock",
        repeat=mode != "keep",
    )
    assert "request" not in rows
    if mode == "ok":
        issue = audit["handoff"]
        assert issue["kind"] == "firstReadQuestion" and issue["owner"] == "content"
        assert issue["hitBlockedPx"] == 0 and issue["visiblePx"] > 0
        assert issue["adjust"] == STAND and issue["on"][HIT] == [STAND]
        assert issue["firstRead"]["hitPath"] == HIT
        assert issue["recheck"]["desiredHit"] == TARGET
        assert (
            issue["originalViews"]["B"]["imageHash"]
            == rows["before"]["views"]["B"]["imageHash"]
        )
        assert "keep" in rows and "skip" in rows
    else:
        assert not audit and "referral" not in rows
        if mode != "keep":
            assert "rollback" in rows and "skip" in rows


def identity(mode):
    activity = dict(
        primaryPaths=[TARGET], corePaths=[TARGET, HIT], surfacePaths=[SURFACE]
    )
    boxes = {
        TARGET: [0, 0, 0, 0.5, 0.2, 1.2 if mode == "above" else 0.6],
        SURFACE: [0, 0, 1, 2, 2, 1.1],
        HIT: [1, 1, 1.1, 2, 2, 1.5],
    }
    support = dict(on={HIT: [SURFACE]}, boxesM=boxes)
    shot = NS(
        report=dict(
            cameraMdeg=([0, 0, 1], [0, 2, 1], 80),
            imageHash="orig",
            limitation="partial",
            opinion=dict(
                mode="projection" if mode == "projection" else "image", hitPath=HIT
            ),
        ),
        leaves={TARGET: 0},
    )
    reply = dict(
        view="A", target=TARGET, hit=HIT, surface=SURFACE, diagnosis="identity"
    )
    if mode == "move":
        reply["adjust"] = STAND
    if mode == "other":
        activity["primaryPaths"] = [HIT]
    return art_attention.evidence(
        reply,
        {"A": shot},
        [TARGET, SURFACE],
        support,
        {"A": {TARGET: {SURFACE: 43}}},
        activity,
        False,
    )


def test_identity_is_only_a_question_even_when_target_is_hidden():
    row = identity("ok")
    assert row["kind"] == "bindingQuestion" and row["surfaceBlockedPx"] == 43
    assert row["hitBlockedPx"] == 0 and row["recheck"]["metric"] == "binding"
    assert "adjust" not in row and row["limitation"] == "partial"


@pytest.mark.parametrize("mode", ["above", "projection", "move", "other"])
def test_identity_cannot_substitute_another_leaf_or_authorize_a_move(mode):
    with pytest.raises(Invalid):
        identity(mode)


def test_same_host_returned_item_does_not_block_another_room_or_draft():
    origin = dict(task="t1", assetHash="base", designHash="current")
    event = dict(
        event="content_trial",
        stage="referred",
        task="t1",
        handoff=dict(delivery=dict(assetHash="base", group=GROUP, status="rejected")),
    )
    prior = art_attention.prior_question
    assert prior([event], origin, GROUP)
    assert not prior([event], origin, "level1/room2/unit1")
    assert not prior([event], dict(origin, assetHash="other"), GROUP)
    sent = dict(
        event="art_review", stage="referral", path=GROUP, owner="content", **origin
    )
    assert prior([sent], origin, GROUP)
    assert not prior([sent], dict(origin, designHash="new"), GROUP)
