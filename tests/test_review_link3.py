"""ReviewSignals-1. Real ownership, receipt identity and sparse coverage limits."""

from types import SimpleNamespace as NS

import pytest

from tests.test_review_link import owner
from wb import art_review, review_signals
from wb.common import canonical, digest


@pytest.mark.parametrize("case", ["current", "foreign", "stale", "unauthorized"])
def test_referral_never_grants_writes_or_launders_other_task(case):
    run, task = owner()
    built = (
        NS(
            index=NS(paths=["p"]),
            cells=[[1]],
            p={},
            subdivision={},
            arrival={},
            overrides={},
        ),
        NS(id="mesh"),
        [],
    )
    audit = dict(
        **art_review.source(run, task, built),
        kind="unbound",
        owner="handoff",
        question="实物在哪",
        intent="原话",
    )
    if case == "foreign":
        audit["task"] = "foreign"
    if case == "unauthorized":
        task.delegated.add("item")
    start = len(run.events)
    run.log("art_review", stage="referral", **audit)
    if case == "stale":
        built[1].id = "changed"
    sent = []

    def ask(role, action, guide, data, task, retry):
        sent.append((role, task, retry))
        return dict(decision="accept", reason="复核")

    run.ask = ask
    review_signals.art(run, task, "item", "原话", built, start, dict(handoff=audit))
    assert bool(sent) == (case == "current")
    assert run.warnings
    if sent:
        assert sent == [("D", None, False)]
        assert not run.events[-1]["applied"]


def test_only_current_trail_samples_are_forwarded_and_no_clearance_pass():
    run, t = owner()
    state = dict(measurements=dict(regions=[dict(trailSegments=5)]))
    obj = dict(assetRef="mesh", geometry=dict(landRegions=state))
    src = dict(plan={}, shape={}, areas=[{}], seed=1)
    code = digest(canonical([{}, {}, [{}], 1]))
    run.log("nature_result", task=t.id, choice="A", result=code, source="draft")
    run.log(
        "nature_path_survey",
        task=t.id,
        source="draft",
        report=dict(status="measured", components=2, gaps=[[0, 1, 2, None, 38.5]]),
    )
    for k, hits in [("A", []), ("B", [[1, 1, 0.6]])]:
        run.log(
            "nature_observation",
            task=t.id,
            source="draft",
            variant=k,
            report=dict(overhead=dict(hits=hits, uniquePoints=119)),
        )
    review_signals.trail(run, t, obj, state, src)
    v = NS(data={"objects": [obj]})
    row = review_signals.final_trail(run, v)
    assert row["samples"]["hitCount"] == 0 and row["passage"] == "unverified"
    state["areas"] = []
    assert review_signals.final_trail(run, v) is None
