"""LightingRecheck-1. Real local mesh when available, simulated E and RGB8 frames."""

from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

from tests.test_mas_lighting_trials import GROUP, LEG, LIGHT, TOP, recipe
from wb import (
    architecture,
    components,
    geometry,
    lighting_recheck,
    lighting_surface,
    lighting_trials,
)
from wb.common import Invalid
from wb.tasks import Scheduler

CAMERA = dict(eyeM=[-2.51, -1.7, 1.7], aimM=[-2.51, 0.735, 0.96], hfovDeg=70)
SURVEY = dict(quotes=["阅读"], reason="观察阅读面", groups=[GROUP], camera=CAMERA)


def test_empty_quotes_and_too_many_groups_are_separate_vetoes():
    c = components.restore(recipe())
    rooms = lighting_trials.inventory(c)
    for quotes in ([], [" "], ["非原句"]):
        with pytest.raises(Invalid, match="连续原文"):
            lighting_trials.validate_survey(
                dict(SURVEY, quotes=quotes), rooms, c, "阅读"
            )
    with pytest.raises(Invalid, match="观察组"):
        lighting_trials.validate_survey(
            dict(SURVEY, groups=[GROUP] * 4), rooms, c, "阅读"
        )


def scheduler():
    replies = iter(
        [
            SURVEY,
            dict(focus=TOP, reference="@surround", diagnosis="暗部", plans=[LIGHT]),
            dict(select="trial1", reason="试读"),
        ]
    )
    model = SimpleNamespace(
        ready=True,
        lighting_review=True,
        floor_review=True,
        request=lambda *args: next(replies),
    )
    run = Scheduler(model, {})
    task = run.delegate(None, "试改", ["object"], "test")
    return run, task


def test_after_floor_cannot_reuse_prior_acceptance():
    run, task = scheduler()
    run.log("floor_evidence", task=task.id, review=dict(decision="approved"))
    assert (
        lighting_recheck.before_floor(run, task, "object", "阅读", None, None) is None
    )
    assert run.events[-1]["status"] == "rejected" and not run.calls


@pytest.fixture(scope="module")
def pair():
    if not geometry.detect():
        pytest.skip("Blender required")
    builder = geometry.BlenderBuilder(geometry.detect())
    c = components.restore(recipe())
    raw, slots, report = architecture.realize(c, builder, lambda: True)
    report["staleApproval"] = True
    built = c, raw, slots, report
    run, task = scheduler()

    def render(builder, pair, camera, run):
        shade = 90 if "light_oak" in pair[1] else 40
        return (
            dict(lighting_surface.conditions(camera), blender="stub"),
            bytes([shade]),
            np.full((252, 420, 3), shade, np.uint8),
        )

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(lighting_surface, "render", render)
        pending = lighting_recheck.before_floor(
            run, task, "object", "阅读", built, builder
        )
    assert pending is not None, run.events[-1]
    proposed, record = pending
    assert not c.overrides and report["staleApproval"]
    assert "staleApproval" not in proposed[3]
    assert "components" not in proposed[1].mesh
    assert proposed[1].id == record["trialRaw"]
    assert not any(e["event"] == "floor_evidence" for e in run.events)
    before = lighting_recheck._draft(built)
    adjusted = dict(before[0], overrides=proposed[0].overrides, evidence=proposed[3])
    after = adjusted, (components.attach(proposed[0], proposed[1]), proposed[2])
    return before, after, run.events, record


def test_local_record_is_not_an_approval(pair):
    before, after, _, record = pair
    assert record["status"] == "pending_floor_review"
    assert record["trialAsset"] == after[1][0].id != before[1][0].id
    assert record["path"] == TOP and LEG in record["siblings"]
    assert record["target"]["px"] >= 12
    assert record["targetReadings"][0]["darkPx"] == 0
    assert record["fromMaterial"] == "oak" and record["toMaterial"] == "light_oak"
    assert record["leafCount"] == len(before[1][0].mesh["components"]["spans"])
    assert record["invalidated"] == list(lighting_recheck.INVALIDATED)


@pytest.mark.parametrize(
    "change", ["none", "room", "late", "duplicate", "no_error", "wrong_reason"]
)
def test_local_requires_a_single_justified_retry_before_the_base_frame(pair, change):
    before, after, events, record = deepcopy(pair)
    retry = next(e for e in events if e.get("stage") == "survey")
    index = events.index(retry)
    initial = dict(retry, reply=dict(SURVEY, quotes=[]))
    if change == "room":
        initial["reply"] = dict(SURVEY, watch=["level1/entry/extra1"])
    rejected = dict(
        initial,
        event="lighting_survey_rejected",
        issues=lighting_trials.survey_issues(
            initial["reply"],
            "阅读",
            lighting_trials.inventory(components.restore(recipe())),
        ),
    )
    retry["stage"] = "survey_retry"
    events[index:index] = [initial, rejected]
    args = dict(owner="object", task=record["task"], text="阅读")
    if change in ("none", "room"):
        checked = lighting_recheck.local(before, after, events, **args)
        assert checked["status"] == "pending_floor_review"
        assert checked["quotes"] == SURVEY["quotes"]
        assert checked["invalidated"] == list(lighting_recheck.INVALIDATED)
        return
    if change == "late":
        events.remove(retry)
        events.append(retry)
    elif change == "duplicate":
        events.append(retry)
    elif change == "no_error":
        initial["reply"] = SURVEY
    else:
        rejected["issues"] = dict(groups="越界")
    with pytest.raises(Invalid):
        lighting_recheck.local(before, after, events, **args)


@pytest.mark.parametrize(
    "change",
    [
        "eye",
        "ev",
        "both_ev",
        "frame",
        "mask",
        "owner",
        "lock",
        "raw",
        "slot",
        "extra_override",
        "selected",
        "duplicate",
    ],
)
def test_stale_and_cross_scope_pairs_fail_closed(pair, change):
    before, after, events, record = deepcopy(pair)
    args = dict(owner="object", task=record["task"], text="阅读")
    base, trial = [e for e in events if e["event"] == "lighting_observed"]
    if change == "eye":
        trial["settings"]["views"][0]["eyeM"] = [0, 0, 0]
    elif change in ("ev", "both_ev"):
        trial["settings"]["views"][0]["exposureEV"] = 2
        if change == "both_ev":
            base["settings"]["views"][0]["exposureEV"] = 2
    elif change == "frame":
        trial["asset"] = base["asset"]
    elif change == "mask":
        trial["surfaces"][TOP]["px"] += 1
    elif change == "owner":
        args["owner"] = "other"
    elif change == "lock":
        args["locked"] = [GROUP]
    elif change == "raw":
        after[1][0].mesh["positions"][0] += 0.0001
    elif change == "slot":
        after[1][1][after[1][1].index("walnut")] = "brass"
    elif change == "extra_override":
        after[0]["overrides"][LEG] = {"color": "dark_walnut"}
    elif change == "selected":
        next(e for e in events if e.get("stage") == "compare")["reply"]["select"] = (
            "base"
        )
    else:
        events.append(deepcopy(trial))
    with pytest.raises(Invalid):
        lighting_recheck.local(before, after, events, **args)
