"""ArtLayout-1. Simulated replies, actual layout APIs and isolated ENU metre tests."""

from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

from tests.test_floor_review import floor
from tests.test_mas_art_review import GROUP, TEXT, Replay
from wb import (
    architecture,
    art_constraints,
    art_review,
    geometry,
    layout_followup,
    layout_trials,
    use_routes,
)
from wb.common import Invalid, canonical
from wb.tasks import Scheduler

DESK = "level1/room1/desk1"
TOP = DESK + "/top1"


def obstacle(x, y, w, name):
    low, high = 1 - w, 1 + w
    a, b, c, d = [x - w, y, low], [x + w, y, low], [x + w, y, high], [x - w, y, high]
    return (
        dict(id=name),
        np.array([[a, b, c], [a, c, d]], float),
        np.full((2, 3), 100, np.uint8),
    )


def synthetic():
    # The screen moves behind the activity eye but fills the global eye's field.
    contract = dict(
        target=DESK,
        surface=TOP,
        camerasMdeg={
            "use": ([0, 0, 1], [0, 2, 1], 90),
            "entry": ([0, -3, 1], [0, 2, 1], 90),
        },
    )
    target = obstacle(0, 2, 0.6, TOP)

    def sample(screen):
        views, _ = art_constraints.observe([target, screen], contract, lambda: None)
        return dict(protectedHash="unchanged", views=views)

    return (
        sample(obstacle(-0.3, 1, 0.3, "near")),
        sample(obstacle(0, -1, 1, "screen")),
        sample(obstacle(0, 1, 1, "screen")),
    )


def test_local_gain_cannot_replace_a_lost_global_or_absent_original():
    before, after, invisible = synthetic()
    assert after["views"]["use"]["surfacePx"] > before["views"]["use"]["surfacePx"] > 0
    assert before["views"]["entry"]["groupPx"] > 0 == after["views"]["entry"]["groupPx"]
    with pytest.raises(Invalid, match="entry"):
        art_constraints.preserve(before, after)
    with pytest.raises(Invalid, match="use"):
        art_constraints.preserve(invisible, before)
    with pytest.raises(Invalid, match="受保护"):
        art_constraints.preserve(before, dict(before, protectedHash="changed"))


def test_unchanged_group_does_not_prove_a_visible_leaf():
    before, _, _ = synthetic()
    after = deepcopy(before)
    after["views"]["use"]["surfacePx"] = 0
    with pytest.raises(Invalid, match="use surfacePx"):
        art_constraints.preserve(before, after)


def test_original_stand_blocked_even_when_another_one_is_reached():
    c = floor()
    room = c.subdivision["level1"][0]
    boxes = use_routes.construction(c)

    def route():
        return use_routes.examine(c, boxes, room, [DESK], "top1")["routes"][DESK]

    before = route()
    x, y = before["standingM"]
    locked = dict(target=DESK, surface=TOP, stationM=[x, y])
    boxes["temporary"] = [x - 0.03, y - 0.03, 0.16, x + 0.03, y + 0.03, 1.5]
    new = route()
    assert new["status"] == "reached" and new["standingM"] != [x, y]
    with pytest.raises(Invalid, match="原活动站位"):
        art_constraints.check_position(c, boxes, {}, locked)


class BoundReplay(Replay):
    def __init__(self, decision="accept", on_receipt=None):
        super().__init__()
        self.decision = decision
        self.on_receipt = on_receipt

    def request(self, role, action, guide, ctx, receipt, **kwargs):
        if role == "E":
            assert ctx["layout"]["target"] == DESK
            assert ctx["layout"]["surface"] == TOP
            assert ctx["layoutBefore"]["views"]["use"]["surfacePx"] > 0
            if self.on_receipt:
                self.on_receipt()
            if ctx["requestOnly"]:
                assert ctx["ranges"] is None
                return dict(
                    ticket=ctx["ticket"],
                    path=GROUP,
                    decision=self.decision,
                    owner="layout",
                    question="能否保留原站位并核对邻组遮挡？",
                    reason="原叶件受保护，交责任方重议",
                )
        if guide.startswith(art_review.DESIGN):
            guide = art_review.DESIGN
        if guide.startswith(art_review.COMPARE):
            guide = art_review.COMPARE
        if role == "F" or guide == art_review.COMPARE:
            assert (
                ctx["layoutBefore"]["protectedHash"]
                == ctx["layoutAfter"]["protectedHash"]
            )
        result = super().request(role, action, guide, ctx, receipt, **kwargs)
        if guide == art_review.COMPARE:
            result["layoutReview"] = "D 的工作面在原活动视角和室门均保留，入口仍不可见"
        return result


def prepare():
    c = floor()
    builder = geometry.BlenderBuilder(geometry.detect())
    initial = c, *architecture.realize(c, builder, lambda: True)
    run = Scheduler(Replay(), {"contentHash": "isolated"})
    task = run.delegate(None, TEXT, {"unit"}, "isolated")
    selection, _ = layout_trials.measure(
        c, c.subdivision["level1"][0], dict(kit="desk", index=1, surface="top1")
    )
    measured = layout_trials.verify(run, task, selection, c, initial[1])
    checkpoint = layout_followup.checkpoint(run, task, initial, selection, measured)
    return initial, builder, selection, checkpoint


@pytest.fixture(scope="module")
def built():
    if not geometry.detect():
        pytest.skip("Blender required")
    return prepare()


def inspect(data, model, protected=(), capture=None):
    initial, builder, selection, checkpoint = data
    run = Scheduler(model, {"contentHash": "isolated"})
    if capture:
        run.capture = capture
    task = run.delegate(None, TEXT, {"unit"}, "isolated")
    result = art_review.inspect(
        SimpleNamespace(run=run, builder=builder),
        task,
        TEXT,
        {},
        initial,
        selection=selection,
        checkpoint=checkpoint,
        protected=protected,
    )
    return result, run


@pytest.mark.parametrize(
    "bad", ["cells", "asset", "stand", "leaf", "absent", "groups", "pair"]
)
def test_mixed_proof_returns_current_build_before_any_request(built, bad):
    initial, _, selection, checkpoint = built
    other = deepcopy(checkpoint)
    if bad == "cells":
        other["cellsHash"] = "old"
    elif bad == "asset":
        other["measurement"]["assetHash"] = "other"
    elif bad == "stand":
        other["measurement"]["useRoutes"]["routes"][DESK]["standingM"] = [0, 0]
    elif bad == "leaf":
        other["measurement"]["useRoutes"]["routes"][DESK]["surface"] = DESK + "/leg1"
    elif bad == "groups":
        selection = dict(selection, changedGroup=GROUP)
    elif bad == "pair":
        pair = dict(groups=[GROUP, DESK], surfaces=[GROUP + "/top1", TOP])
        selection = dict(selection, basePair=pair)
        other["measurement"]["basePair"] = pair
    else:
        other = None
    result, run = inspect((initial, None, selection, other), BoundReplay())
    assert result is initial and not run.calls and run.events[-1]["stage"] == "rollback"


def test_preserves_d_focus_and_original_stand_through_actual_build(built):
    initial, _, selection, checkpoint = built
    source = canonical([selection, checkpoint, initial[0].cells])
    result, run = inspect(built, BoundReplay())
    events = {r["stage"]: r for r in run.events if r["event"] == "art_review"}
    assert "adopt" in events, run.events[-1]
    assert result is not initial and set(result[0].overrides) == {GROUP}
    assert canonical([selection, checkpoint, initial[0].cells]) == source
    assert events["layout_before"]["layoutHash"] == events["layout_after"]["layoutHash"]
    assert (
        events["layout_before"]["layout"]["stationM"] == selection["route"]["standingM"]
    )
    assert events["layout_after"]["layoutAfter"]["assetHash"] == result[1].id
    canonical(run.report())


@pytest.mark.parametrize("decision", ["request", "accept", "counter", "reject"])
def test_protected_leaf_allows_referral_but_never_executes(built, decision):
    initial, _, selection, checkpoint = built
    result, run = inspect(
        (initial, None, selection, checkpoint), BoundReplay(decision), [GROUP + "/top1"]
    )
    assert result is initial and run.calls[-1]["role"] == "E"
    assert run.events[-1]["stage"] == ("rollback" if decision == "accept" else "keep")
    assert any(e.get("stage") == "referral" for e in run.events) == (
        decision == "request"
    )
    assert run.calls[-1]["response"]["reason"]


def test_changed_checkpoint_during_owner_reply_is_not_replayed(built):
    initial, _, selection, checkpoint = built
    other = deepcopy(checkpoint)
    model = BoundReplay(on_receipt=lambda: other["groups"].append(GROUP))
    result, run = inspect((initial, None, selection, other), model)
    assert result is initial and "布局证明已变" in run.events[-1]["reason"]
