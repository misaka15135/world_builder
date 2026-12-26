"""LayoutPair-1. ENU metres, component envelopes, scripted roles without user settings."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_layout_followup import reply
from tests.test_layout_trials import fixture
from tests.test_use_routes import focus
from wb import layout_metrics as metrics
from wb import layout_trials as trials
from wb.common import Invalid, canonical, digest


def sample(boxes, pair=("one", "two"), linked=True):
    routes = dict(
        routes={p: dict(surface=p + "/top1", status="reached") for p in pair},
        components=[list(pair)] if linked else [[p] for p in pair],
        links=[],
    )
    return metrics.sample(boxes, routes, pair)


def row(a, b, metric="gapM", gaps=()):
    return dict(
        pair=b, stationConfirmed=True, comparison=metrics.compare(a, b, metric, gaps)
    )


def vote(key, data):
    result = data["comparison"]
    return dict(choice=key, **result["primary"], cost=next(iter(result["costs"])))


def replay(reviews, answers):
    requests, errors = [], []

    def ask(role, action, guide, ctx):
        assert role == "D"
        requests.append(ctx)
        return answers[len(requests) - 1]

    decision = metrics.decide(
        SimpleNamespace(ask=ask),
        lambda stage, **r: errors.append((stage, r)),
        dict(trials=reviews),
    )
    if errors:
        assert requests[1]["correction"] == errors[0][1]["reason"]
    return decision, errors


def test_wrong_direction_and_legacy_claim_cannot_override_pair():
    # Reduced envelopes from the archived rehearsal. All fronts were reachable.
    boxes = dict(one=[-7.15, -2.67, -5.05, -1.67], two=[-7.15, -0.07, -5.05, 0.93])
    base = sample(boxes)
    a = sample(dict(boxes, one=[-7.15, -1.97, -5.05, -0.97]))
    b = sample(dict(boxes, two=[-7.15, -1.27, -5.05, -0.27]))
    assert base["side"] == a["side"] == b["side"] == "north"
    assert [p["linked"] for p in (base, a, b)] == [1, 1, 1]
    reviews = {k: row(base, p) for k, p in (("base", base), ("A", a), ("B", b))}
    assert [r["comparison"]["primary"]["delta"] for r in reviews.values()] == [
        0,
        -0.7,
        -1.2,
    ]
    claim = dict(choice="B", advantage="间距由1.0米增至2.2米", cost="未验")
    result, errors = replay(reviews, [claim, vote("B", reviews["B"])])
    assert result["choice"] == "base" and len(errors) == 2
    assert errors[0][1]["reply"] == claim


def test_gain_can_outweigh_a_different_pairs_loss_but_requires_acknowledgment():
    base = sample(dict(one=[0, 0, 2, 1], two=[0, 3.4, 2, 4.4]))
    b = sample(dict(one=[0, -1.2, 2, -0.2], two=[0, 3.4, 2, 4.4]))
    reviews = {"B": row(base, b, gaps=[[1, 3, "南北", 1.6, 0.4]])}
    correct = vote("B", reviews["B"])
    assert correct["cost"] == "otherGap"
    result, errors = replay(reviews, [dict(correct, delta=-1.2), correct])
    assert len(errors) == 1 and result["choice"] == "B"
    assert "2.4 → 3.6" in result["advantage"] and "0.4" in result["cost"]
    for changed in (dict(cost="unverified"), dict(before=True), dict(after=3.7)):
        with pytest.raises(Invalid):
            metrics.accept(dict(correct, **changed), reviews)
    with pytest.raises(Invalid):
        metrics.accept(correct, {"B": dict(reviews["B"], stationConfirmed=False)})


def test_no_gain_and_missing_alignment_are_not_positive_evidence():
    boxes = dict(one=[0, 0, 2, 1], two=[0, 2, 2, 3])
    base = sample(boxes)
    for trial in (
        base,
        sample(dict(boxes, two=[0, -5, 2, -4])),
        sample(dict(boxes, two=[4, 4, 6, 5])),
        sample(dict(boxes, two=[0, 5, 2, 6], fixed=[1, 2, 3, 4])),
    ):
        review = row(base, trial)
        assert not review["comparison"]["improved"]
        if trial is not base:
            assert review["comparison"]["primary"]["delta"] is None
        result, errors = replay({"A": review}, [vote("A", review), dict(choice="base")])
        assert result["choice"] == "base" and len(errors) == 1
    with pytest.raises(Invalid, match="更换"):
        row(base, sample(boxes, ("two", "one")))
    assert row(sample(boxes, linked=False), base, "linked")["comparison"]["improved"]
    assert not row(base, base, "visiblePct")["comparison"]["improved"]


@pytest.mark.parametrize(
    "peer,metric", [(1, "gapM"), (True, "gapM"), (3, "walkM"), (2, "guess")]
)
def test_focus_binds_an_existing_other_instance(peer, metric):
    with pytest.raises(Invalid):
        trials.check_focus(
            dict(focus(), mode="layout", goal=dict(peer=peer, metric=metric)),
            {"level1/room1": {"desk": 2}},
            "使用",
        )


def session(metric="walkM", winner="A"):
    floors, build = fixture()
    original = deepcopy(floors)
    events = []
    frames = {}

    def ask(role, action, guide, ctx, task=None, **kw):
        if guide == trials.FOCUS:
            return dict(
                focus(),
                mode="layout",
                index=2,
                goal=dict(peer=1, metric=metric),
                question="两桌间传递材料时如何布置？",
            )
        if role == "E":
            assert ctx["basePair"]["side"] == "west"
            if ctx["requested"] == ["A", "B"]:
                return dict(
                    trials=[
                        dict(
                            idea="沿同侧缩短传递距离",
                            moves=[
                                [[1], "place", 2, 3, "south"],
                                [[2], "place", 7, 3, "south"],
                            ],
                        ),
                        dict(
                            idea="另一平行排", moves=[[[1, 2], "shift", 0, 1.2, "keep"]]
                        ),
                    ]
                )
            assert ctx["requested"] == ["B"] and "相同" in ctx["corrections"]["B"]
            assert guide.startswith(trials.RECOMPOSE)

            def turn(n, side):
                key = next(
                    k for k, v in ctx["tools"].items() if n in v[0] and v[-1] == side
                )
                return [key, [n]]

            return dict(
                trials=[dict(idea="相向操作", moves=[turn(1, "east"), turn(2, "west")])]
            )
        if role == "Q":
            assert not ctx.keys() & {
                "goal",
                "intent",
                "focus",
                "idea",
                "pair",
                "comparison",
            }
            assert len(kw["images"]) == 3
            return reply(True)
        assert role == "D" and guide == metrics.DECIDE
        reviews = ctx["trials"]
        assert set(reviews) == {"base", "A", "B"}
        assert len({tuple(x["pair"]["surfaces"]) for x in reviews.values()}) == 1
        if "correction" not in ctx:
            return dict(choice="A", before=1, after=2, delta=1, cost="unverified")
        return (
            vote(winner, reviews[winner]) if winner != "base" else dict(choice="base")
        )

    run = SimpleNamespace(
        ask=ask,
        log=lambda event, **r: events.append(dict(event=event, **r)),
        check=lambda: None,
        warnings=[],
        model=SimpleNamespace(vision=True),
        capture=lambda name, images: frames.update({name: images}),
    )
    task = SimpleNamespace(id="test")
    selected = trials.rehearse(run, task, "使用桌面传递材料", "", floors, build)
    assert original == floors and not run.warnings
    assert sum(r["stage"] == "observed" for r in events) == 3
    assert sum(r["stage"] == "contradiction" for r in events) == 1
    assert events[-1]["decision"]["choice"] == winner
    if winner == "base":
        assert selected is None
        return
    branch, report = selected
    c = build(branch)
    assert digest(canonical(c.cells)) == report["cellsHash"]
    assert report["pair"]["sight"]["projectedPx"] > 0
    assert report["pair"]["surfaces"] == [
        "level1/room1/desk2/top1",
        "level1/room1/desk1/top1",
    ]
    return run, task, c, report, events, frames


def test_measure_build_recompose_and_decide():
    _, _, _, report, events, _ = session()
    result = report["comparison"]
    assert result["primary"] == dict(before=7.1, after=4.5, delta=-2.6)
    assert result["deltas"]["gapM"] < 0 and "gapM" in result["costs"]
    assert result["deltas"]["linked"] == 0
    assert result["deltas"]["visiblePct"] > 0
    assert "净距" in events[-1]["decision"]["cost"]
    assert report["basePair"]["approach"] == ["reached", "reached"]


def test_correct_to_different_organization_for_width():
    _, _, _, report, _, _ = session("gapM", "B")
    assert report["comparison"]["primary"] == dict(before=6.81, after=7.21, delta=0.4)
    assert [p[-1] for p in report["poses"]] == ["east", "west"]


def test_keep_original_when_both_already_connected():
    session("linked", "base")


def test_occlusion_requires_target_projection_and_is_independent_of_walkability():
    boxes = {
        "one/top1": [-0.5, -1.0, 0.8, 0.5, -0.5, 1.0],
        "two/top1": [-0.5, 3.0, 0.8, 0.5, 4.0, 1.0],
    }
    start = dict(status="reached", standingM=[0, 0])
    peer = dict(surface="two/top1")
    clear = metrics.visibility(boxes, start, peer)
    blocked = metrics.visibility(dict(boxes, wall=[-2, 1, 0, 2, 1.2, 3]), start, peer)
    assert clear["projectedPx"] == blocked["projectedPx"] > 0
    assert clear["visiblePx"] == clear["projectedPx"] and blocked["visiblePx"] == 0
    assert metrics.visibility(boxes, dict(status="blocked"), peer) is None


def test_unverified_route_cannot_generate_a_connection_gain():
    boxes = dict(one=[0, 0, 2, 1], two=[0, 2, 2, 3])
    routes = dict(
        routes={p: dict(surface=p + "/top1", status="unverified") for p in boxes},
        components=[],
        links=[],
    )
    unknown = metrics.sample(
        boxes, routes, list(boxes), dict(projectedPx=0, visiblePx=0)
    )
    assert unknown["visiblePct"] is None and unknown["linked"] is None
    assert not metrics.compare(unknown, sample(boxes), "linked")["improved"]


def test_mesh_recheck_rejects_loss_of_selected_benefit():
    floors, build = fixture()
    c = build(floors)
    boxes = trials.use_routes.construction(c)
    paths = ["level1/room1/desk1", "level1/room1/desk2"]
    routes = trials.use_routes.examine(
        c, boxes, floors["level1"][0], paths, "top1", origin=paths[1]
    )
    pair = metrics.measure(
        boxes, trials.access.groups_in(boxes, paths), routes, paths[::-1]
    )
    assert routes["links"][0]["end"] == paths[1]
    previous = dict(basePair=pair, comparison=dict(metric="walkM"))
    with pytest.raises(Invalid, match="未保留"):
        metrics.recheck(c, boxes, routes, previous)


def test_live_focus_cannot_fall_back_to_unchecked_legacy_choice():
    floors, build = fixture()
    old = dict(focus(), mode="layout")
    legacy = {k: v for k, v in old.items() if k not in ("surface", "mode")}
    assert trials.check_focus(old, {"level1/room1": {"desk": 2}}, "使用") == old
    answers = iter((old, legacy))
    calls = []

    def ask(role, action, guide, ctx):
        calls.append(role)
        assert guide == trials.FOCUS
        return next(answers)

    run = SimpleNamespace(
        model=SimpleNamespace(layout_trials=True),
        ask=ask,
        log=lambda *a, **kw: None,
        warnings=[],
        check=lambda: None,
    )
    assert (
        trials.rehearse(run, SimpleNamespace(id="t"), "使用", "", floors, build) is None
    )
    assert calls == ["D", "D"] and run.warnings
