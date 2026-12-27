"""FacadeReview-1. Scripted E only. Synthetic building-local ENU m, HFOV deg, px."""

from copy import deepcopy

import pytest

from tests.test_mas_facade_decision import (
    ANSWER,
    REFER,
    fixture,
    inventory,
    observation,
)
from tests.test_mas_facade_review import PICK, scheduler
from wb import facade_review, facade_visibility
from wb.checkpoint import Checkpoint
from wb.common import Invalid, canonical, digest
from wb.composition.flow import propose

LONG = dict(ANSWER, finding="观" * 396)
SHORT = dict(finding="邻窗仍可见，建议另查进门视线。")


def setup(monkeypatch, *replies):
    built = fixture()
    facts, images = observation(None, None, None)
    facts["camerasMdeg"] = dict(street=[[0, -8, 1.6], [0, -2, 1.2], 55])
    facts["views"]["street"]["proposal"]["imageHash"] = "proposal"
    monkeypatch.setattr(facade_visibility, "survey", inventory)
    monkeypatch.setattr(facade_visibility, "measure", lambda *args: (facts, images))
    run, task = scheduler(PICK, *replies)
    run.retry_limit = 10

    def review():
        return facade_review.review(run, propose, task, "原话", built, complete=True)

    return run, task, built, facts, review


def events(run, stage):
    return [e for e in run.events if e.get("stage") == stage]


def test_finding_only_on_same_e_same_observation_and_original_referral(monkeypatch):
    def shorten(ctx):
        assert ctx["original"] == LONG and ctx["originalHash"] == digest(
            canonical(LONG)
        )
        assert ctx["brief"] == task.brief() and ctx["selection"] == PICK
        assert ctx["order"] == ["base", "proposal"] and ctx["evidence"] == facts
        # A client changing its local copy cannot edit evidence or the verdict.
        ctx["original"]["refer"]["question"] = "改动提议"
        ctx["evidence"]["views"]["street"]["base"]["throughPx"] = 354
        return SHORT

    run, task, _, facts, invoke = setup(monkeypatch, LONG, shorten)
    result = invoke()
    assert result["stage"] == "advisory" and result["reply"] == dict(LONG, **SHORT)
    assert result["layout"]["stage"] == "outOfScope"
    assert run.repairs == 1 and [c["task"] for c in run.calls] == [task.id] * 3
    (rejected,) = events(run, "rejected")
    (revised,) = events(run, "finding_revised")
    assert rejected["reply"] == LONG and rejected["length"] == 396
    assert rejected["reviewHash"] == revised["reviewHash"]
    assert rejected["originalHash"] == revised["originalHash"]
    assert facts["views"]["street"]["base"]["throughPx"] == 0


@pytest.mark.parametrize(
    "patch",
    [
        LONG,
        dict(finding=LONG["finding"] + " "),
        dict(finding="文" * 241),
        dict(finding=" "),
        dict(finding=None),
        dict(decline="不愿省略局限"),
        dict(SHORT, advice="retain"),
        dict(SHORT, view="oblique"),
        dict(SHORT, refer=REFER),
        dict(SHORT, throughPx=[0, 0]),
        dict(SHORT, supplementPx=[]),
        dict(SHORT, citations=[]),
    ],
)
def test_terminal_second_response_retains_invalid_or_declined_receipt(
    monkeypatch, patch
):
    run, _, _, _, invoke = setup(monkeypatch, LONG, patch)
    result = invoke()
    assert (
        result["stage"] == "unreviewed"
        and "reply" not in result
        and "layout" not in result
    )
    assert run.events[-2]["reply"] == patch and run.events[-2]["stage"] == (
        "finding_declined" if "decline" in patch else "rejected"
    )
    assert len(run.calls) == 3 and run.repairs == 1


@pytest.mark.parametrize(
    "bad",
    [
        dict(advice="reject"),
        dict(view="entrance"),
        dict(throughPx=[0, 1]),
        dict(elsewherePx=[14, True]),
        dict(citations=[]),
        dict(refer=dict(REFER, visiblePx=9)),
        dict(refer=dict(REFER, question="问" * 241)),
        dict(finding=None),
        dict(finding=" "),
        dict(finding=23),
    ],
)
def test_no_new_verdict_for_content_errors(monkeypatch, bad):
    raw = dict(LONG, **bad)
    run, _, _, _, invoke = setup(monkeypatch, raw)
    assert invoke()["stage"] == "unreviewed"
    assert (
        len(run.calls) == 2
        and run.repairs == 0
        and events(run, "rejected")[0]["reply"] == raw
    )


def test_existing_advice_within_limit_is_final(monkeypatch):
    reply = dict(ANSWER, finding="查" * 240)
    run, _, _, _, invoke = setup(monkeypatch, reply)
    assert invoke()["reply"] == reply
    assert len(run.calls) == 2 and run.repairs == 0


@pytest.mark.parametrize("bad", ["supplement", "citation", None])
def test_optional_projections_and_citations_must_match_before_shortening(
    monkeypatch, bad
):
    citation = dict(
        view="street", case="proposal", source="blockers", path="post", px=5
    )
    original = dict(LONG, citations=[citation], supplementPx=[[0, None]])
    run, _, _, facts, invoke = setup(monkeypatch, original, SHORT)
    facts["supplement"] = dict(
        order=["passage"], views=dict(passage=dict(leafPx=0, upperPx=None))
    )
    facts["views"]["street"]["proposal"]["blockers"] = [("post", 5)]
    if bad == "citation":
        citation["px"] = 6
    elif bad == "supplement":
        original["supplementPx"] = [[0, 0]]
    result = invoke()
    if bad:
        assert result["stage"] == "unreviewed" and len(run.calls) == 2
    else:
        assert result["reply"] == dict(original, **SHORT) and len(run.calls) == 3


def test_expired_before_rewrite_does_not_ask_again(monkeypatch):
    def stale(ctx):
        built[0].overrides = {"change": True}
        return LONG

    run, _, built, _, invoke = setup(monkeypatch, stale)
    assert invoke()["stage"] == "unreviewed" and len(run.calls) == 2
    assert not events(run, "finding_requested")


@pytest.mark.parametrize(
    "change",
    ["scope", "brief", "base", "mesh", "cells", "pose", "proposal", "frontage"],
)
def test_stale_binding_cannot_publish_a_rewrite(monkeypatch, change):
    def shorten(ctx):
        if change == "scope":
            task.delegated.add("building")
        elif change == "brief":
            task.version += 1
        elif change == "base":
            run.base["revision"] = 3
        elif change == "mesh":
            built[1].mesh["extra"] = True
        elif change == "cells":
            built[0].cells.append("edit")
        elif change == "pose":
            facts["camerasMdeg"]["street"][2] += 1
        elif change == "proposal":
            facts["views"]["street"]["proposal"]["imageHash"] = "replaced"
        else:
            built[0].frontage["changed"] = True
        return SHORT

    run, task, built, facts, invoke = setup(monkeypatch, LONG, shorten)
    original = deepcopy(facts)
    result = invoke()
    assert result["stage"] == "unreviewed" and result["evidence"] == original
    assert not events(run, "finding_revised") and len(run.calls) == 3
    assert events(run, "observed")[0]["evidence"] == original


def test_once_per_review_even_if_reentered(monkeypatch):
    run, _, _, _, invoke = setup(monkeypatch, LONG, LONG, PICK, LONG)
    assert invoke()["stage"] == invoke()["stage"] == "unreviewed"
    assert len(run.calls) == 5 and len(events(run, "finding_requested")) == 1


def test_zero_retry_budget_keeps_original_rejection(monkeypatch):
    run, _, _, _, invoke = setup(monkeypatch, LONG)
    run.retry_limit = 0
    assert invoke()["stage"] == "unreviewed"
    assert len(run.calls) == 2 and not events(run, "finding_requested")


@pytest.mark.parametrize("repair", [True, False])
def test_checkpoint_only_reuses_a_valid_first_read(monkeypatch, tmp_path, repair):
    run, _, _, _, invoke = setup(monkeypatch, LONG if repair else ANSWER, SHORT)
    run.model.model = "scripted"
    run.resume_home = tmp_path
    cp = run.checkpoint = Checkpoint(run, "原话")
    assert invoke()["stage"] == "advisory"
    assert len(cp.rows) == (1 if repair else 2)
    assert LONG not in cp.rows.values() and SHORT not in cp.rows.values()
    if not repair:
        cp.old = deepcopy(cp.rows)
        assert invoke()["reply"] == ANSWER and len(run.calls) == 2


def test_no_transport_retry_or_auth_swallowing(monkeypatch):
    def fail(ctx):
        raise Invalid("模型响应被截断")

    def unauthorized(ctx):
        raise Invalid("鉴权失败")

    run, _, _, _, invoke = setup(monkeypatch, LONG, fail)
    assert invoke()["stage"] == "unreviewed" and len(run.calls) == 3
    run, _, _, _, invoke = setup(monkeypatch, LONG, unauthorized)
    with pytest.raises(Invalid, match="鉴权"):
        invoke()
    assert len(run.calls) == 3
