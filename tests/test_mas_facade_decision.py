"""FacadeDecision-1. Scripted E and D, local ENU m. No user model or files."""

from types import SimpleNamespace

import numpy as np
import pytest

from tests.test_mas_facade_review import PICK, TARGET, scheduler
from tests.test_mas_facade_screen import FRONT, ITEM, PLAN, TEXT, recipe
from wb import facade_review, facade_visibility, frontage
from wb.common import Invalid, canonical, digest
from wb.composition.flow import propose


@pytest.mark.parametrize(
    "extras,expected",
    [
        ({}, "unmentioned"),
        (dict(trial="keep", trialReason="采光优先，保留全窗"), "kept"),
        (dict(trial="verify", trialReason="完工核对工位"), "pending"),
        (dict(trial="keep"), "invalid"),
        (dict(trial=None), "invalid"),
        (dict(trial="verify", trialReason="  "), "invalid"),
        (dict(trial="screen", mode="plain"), "outOfScope"),
        (dict(trial="screen", mode="retail", goods="pots"), "outOfScope"),
        (
            dict(trial="verify", trialReason="复核", mode="retail", goods="pots"),
            "pending",
        ),
    ],
)
def test_prebuild_record_does_not_change_recipe_or_force_a_trial(extras, expected):
    run, task = scheduler(dict(FRONT, **extras))
    records = []
    result = frontage.design(
        run,
        propose,
        task,
        "building",
        TEXT,
        ITEM,
        PLAN,
        3.52,
        on_decision=records.append,
    )
    assert len(run.calls) == 1
    assert not set(result).intersection({"trial", "trialReason", "screen"})
    assert records == [run.events[-1]["decision"]]
    decision = records[0]
    assert decision["frontageHash"] == digest(canonical(result))
    assert decision["status"] == expected and decision["basis"] == "briefAndShell"
    assert decision["reason"] == extras.get("trialReason", "")
    reply = facade_review.review(run, propose, task, TEXT, None, decision=decision)
    assert reply["stage"] == expected and len(run.calls) == 1


def test_neighbor_openings_exclude_ambiguous_and_occluded_pixels():
    subject = [(dict(id="top"),), (dict(id="leg"),)]
    silhouette = np.array([1, 1, 2, 1, 2, 2])
    other = np.array([1, 1, 1, 1, 1, 0], bool)
    gates = {
        "window1": np.array([1, 1, 1, 0, 0, 0], bool),
        "window2": np.array([0, 1, 0, 0, 1, 1], bool),
    }
    neighbors, unknown = facade_visibility.other_openings(
        subject, silhouette, other, gates
    )
    assert neighbors == {
        "window1": dict(visiblePx=2, parts=[("top", 1), ("leg", 1)]),
        "window2": dict(visiblePx=1, parts=[("leg", 1)]),
    }
    assert unknown == 2
    assert facade_visibility.other_openings(subject, silhouette, other, {}) == ({}, 5)


def test_owner_and_initial_recipe_are_bound():
    run, task = scheduler()
    receipt = dict(
        version="FacadeDecision-1",
        owner="building",
        parent=task.id,
        status="pending",
        frontageHash="old",
    )
    for kw in (
        dict(owner="other"),
        dict(authorized=False),
        dict(decision=dict(receipt, parent="other")),
    ):
        assert (
            facade_review.review(run, propose, task, TEXT, None, **kw)["stage"]
            == "outOfScope"
        )
    stale = facade_review.review(
        run, propose, task, TEXT, fixture(), complete=True, decision=receipt
    )
    assert stale["stage"] == "pending" and "初案" in stale["reason"]
    task.state = "done"
    assert facade_review.review(run, propose, task, TEXT, None)["stage"] == "outOfScope"
    assert not run.calls


def fixture():
    c = SimpleNamespace(
        cells=[],
        subdivision={"level1": True},
        sheltered=False,
        frontage=recipe()["streetFront"],
    )
    mesh = dict(components={"fixture": True})
    return c, SimpleNamespace(mesh=mesh, id=digest(canonical(mesh))), []


def inventory(built):
    return {TARGET: dict(path=TARGET)}, {"window2": {}, "window1": {}}, {}


def observation(built, selection, inventory):
    def case(n):
        return dict(
            throughPx=0,
            elsewherePx=n + 3,
            otherOpenings={"window1": dict(visiblePx=n)},
            unassignedPx=3,
        )

    view = dict(base=case(11), proposal=case(7))
    return dict(views=dict(street=view)), dict(base={}, proposal={})


def test_postbuild_explicit_keep_has_no_fake_measurement(monkeypatch):
    monkeypatch.setattr(facade_visibility, "survey", inventory)
    for choice, stage in [("keep", "kept"), ("omit", "omitted")]:
        run, task = scheduler({choice: "未要求展示工作面"})
        result = facade_review.review(
            run, propose, task, TEXT, fixture(), complete=True
        )
        assert result["stage"] == stage and len(run.calls) == 1
        assert "evidence" not in result and "layout" not in result


REFER = dict(opening="window1", visiblePx=7, question="是否应另查入室后的视线？")
ANSWER = dict(
    view="street",
    throughPx=[0, 0],
    elsewherePx=[14, 10],
    finding="目标偏向邻窗",
    advice="revisit",
    refer=REFER,
)


@pytest.mark.parametrize(
    "bad",
    [
        dict(refer=dict(REFER, opening="window2")),
        dict(refer=dict(REFER, visiblePx=11)),
        dict(refer=dict(REFER, visiblePx=10)),
        dict(refer=dict(REFER, visiblePx=True)),
        dict(advice="retain"),
        dict(refer=dict(REFER, move=True)),
    ],
)
def test_referral_requires_another_opening_in_the_final_view(bad):
    facts, frames = observation(None, None, None)
    with pytest.raises(Invalid):
        facade_review.assess(dict(ANSWER, **bad), facts, list(frames))


@pytest.mark.parametrize(
    "case,expected",
    [
        ("allowed", "answered"),
        ("no_grant", "outOfScope"),
        ("stale", "pending"),
        ("no_request", None),
        ("write", "unreviewed"),
    ],
)
def test_only_e_can_request_scoped_read_only_layout_review(monkeypatch, case, expected):
    monkeypatch.setattr(facade_visibility, "survey", inventory)
    monkeypatch.setattr(facade_visibility, "measure", observation)
    built = fixture()
    run, task = scheduler()

    def request(role, action, guide, ctx, rec):
        assert action == "propose"
        if role == "D":
            assert "brief" not in ctx and ctx["source"]["owner"] == "building"
            assert (
                ctx["review"]["refer"] == REFER and ctx["selection"]["target"] == TARGET
            )
            return dict(
                action="move" if case == "write" else "retain",
                reason="室内要求尚需室内视角",
            )
        assert role == "E" and ctx["brief"]["task_id"] == task.id
        if "groups" in ctx:
            return PICK
        if case == "stale":
            built[0].cells.append("edit")
        row = ANSWER.copy()
        if case == "no_request":
            row.pop("refer")
        return row

    run.model.request = request
    reply = facade_review.review(
        run, propose, task, TEXT, built, complete=True, allow_layout=case != "no_grant"
    )
    assert (
        reply["stage"] == "advisory"
        and reply.get("layout", {}).get("stage") == expected
    )
    assert [r["role"] for r in run.calls] == ["E", "E"] + (
        ["D"] if case in ("allowed", "write") else []
    )
    assert task.state == "active"
    if case != "stale":
        assert not built[0].cells
