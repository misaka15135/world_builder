"""LayoutCoverage-1. Scripted agents, real WIR-C2 cell assemblies, local ENU m."""

from copy import deepcopy
from types import SimpleNamespace as NS

import pytest

from tests.test_layout_trials import fixture
from wb import layout_coverage as coverage
from wb import layout_scope, layout_trials
from wb.common import Invalid, canonical

MAIN = "level1/room1"
OTHER = "level1/room2"
TEXT = "一室每组一张桌子，桌上要能看见资料夹。二室独立。"
CLAIM = "用户禁止二室有桌子"


def vote(**changes):
    answer = dict(
        mode="keep",
        room=MAIN,
        kit="desk",
        quote=TEXT,
        counts={MAIN: 2, OTHER: 1},
        issue="distribution",
        owner="",
        reason="一室两张桌，二室另有一张，无排他要求。保留原位，资料夹仍需核实。",
    )
    return dict(answer, **changes)


def run_case(*answers, primary="desk", repeat=2):
    floors, build = fixture()
    main, other = floors["level1"]
    main.update(fixture=primary, quantities=[repeat])
    other.update(fixture="desk")
    before = deepcopy(floors)
    source = dict(group=OTHER + "/desk1", question=CLAIM, frontStatus="reached")
    audit = dict(content=deepcopy(source))
    events, calls = [], []
    building = NS(id="b", parent=None, scope={"model"})
    floor = NS(id="f", parent="b", scope={"model/band1"})
    station = NS(id="s", parent="f", scope={"model/band1/level1_room1"})
    piece = NS(id="p", parent="s", scope={"model/band1/level1_room1/piece"})
    other_task = NS(id="x", parent="z", scope={"wrong/band1"})
    pending = iter(answers)

    def ask(role, action, guide, ctx):
        assert role == "D" and action == "propose"
        canonical(ctx)
        calls.append(guide)
        assert ctx["intent"] == TEXT
        assert ctx["contentReview"]["group"] == source["group"]
        assert CLAIM not in str(ctx["contentReview"])
        view = ctx["coverage"]
        assert view["owners"][MAIN] == dict(
            building="b", floor="f", stations="s", piece="p"
        )
        assert view["owners"][OTHER] == dict(building="b", floor="f")
        assert view["inventory"][OTHER]["desk"] == [OTHER + "/desk1"]
        return next(pending)

    run = NS(
        model=NS(layout_trials=True),
        tasks={t.id: t for t in (building, floor, station, piece, other_task)},
        ask=ask,
        log=lambda event, **data: events.append(data),
        warnings=[],
        check=lambda: None,
    )
    assert (
        layout_trials.rehearse(
            run, building, TEXT, "", floors, build if repeat > 1 else None, audit
        )
        is None
    )
    assert before == floors and audit["content"] == source
    assert next(pending, None) is None
    return events, audit, calls, run.warnings


def test_extra_group_does_not_establish_a_prohibition_or_a_shortage():
    wrong = vote(mode="refer", issue="missing", owner="f", reason=CLAIM)
    events, audit, _, warnings = run_case(wrong, vote())
    assert events[-3]["stage"] == "invalid_focus"
    assert events[-1]["stage"] == "keep"
    measured = events[-1]["comparison"]["measured"]
    assert measured["groups"][MAIN] == [MAIN + "/desk1", MAIN + "/desk2"]
    assert measured["coreAndActivity"] == "未证实"
    assert "handoff" not in audit and not warnings


def test_extra_group_cannot_substitute_for_absent_target_room_equipment():
    counts = {MAIN: 0, OTHER: 1}
    answer = vote(
        mode="refer", counts=counts, issue="missing", owner="f", reason="一室缺桌。"
    )
    events, audit, _, warnings = run_case(vote(counts=counts), answer, primary="locker")
    assert events[-3]["stage"] == "invalid_focus"
    issue = audit["handoff"]
    assert issue["measured"]["groups"] == {MAIN: [], OTHER: [OTHER + "/desk1"]}
    assert issue["owner"] == "f" and issue["quote"] == TEXT
    assert "group" not in issue and warnings


def test_review_routes_to_real_contributor_without_copying_an_inferred_rule():
    answer = vote(mode="refer", owner="p", issue="activity", reason=CLAIM)
    _, audit, _, warnings = run_case(answer)
    assert audit["handoff"]["owner"] == "p"
    assert audit["handoff"]["returnTo"] == "b"
    assert CLAIM not in str(audit["handoff"]) + str(warnings)
    assert audit["handoff"]["measured"]["coreAndActivity"] == "未证实"
    for delta in (
        dict(owner="x"),
        dict(room=OTHER),
        dict(issue="boundary"),
        dict(quote=CLAIM),
        dict(counts={MAIN: 2}),
        dict(counts={MAIN: 2, OTHER: True}),
    ):
        with pytest.raises(Invalid):
            coverage.check(dict(answer, **delta), TEXT, audit["coverage"])


def test_old_unbound_referral_allows_d_to_refocus_and_measure_the_main_room():
    old = dict(
        mode="refer",
        room="",
        kit="",
        quote=TEXT,
        question=CLAIM,
        index=0,
        surface="",
        activity="",
    )
    focus = dict(
        mode="layout",
        room=MAIN,
        kit="desk",
        index=2,
        quote=TEXT,
        surface="top1",
        activity="阅读",
        question="怎样减少相邻遮挡？",
        goal=dict(peer=1, metric="walkM"),
    )
    events, audit, calls, warnings = run_case(
        old, focus, dict(kind="refer", reason="须核实活动。")
    )
    assert calls == [layout_trials.FOCUS, layout_trials.FOCUS, layout_scope.BIND]
    assert any(e["stage"] == "base" for e in events)
    assert audit["handoff"]["owner"] == "b"
    assert audit["handoff"]["group"] == MAIN + "/desk2"
    assert CLAIM not in str(warnings)


def test_singletons_across_rooms_do_not_start_layout_or_raise_a_layout_warning():
    events, audit, calls, warnings = run_case(repeat=1)
    assert not warnings and not calls and set(audit) == {"content"}
    assert len(events) == 1 and events[0]["stage"] == "skip"
    assert events[0]["applicable"] is False


def test_design_assignment_and_access_do_not_establish_activity_contents():
    floors, build = fixture()
    main = floors["level1"][0]
    main.update(
        fixture="workbench",
        workroom=dict(
            version="Studio-1",
            stores=[],
            lights=[],
            reason="两组分工",
            groups=["下料组", "拼接组"],
        ),
        equipment=["cut", "none"],
    )
    first, second = MAIN + "/workbench1", MAIN + "/workbench2"
    c = build(floors)
    view = coverage.survey(NS(), NS(id="root"), c, {second: {"reached": True}})
    assert view["inventory"][MAIN] == {"workbench": [first, second]}
    assert view["stationEvidence"][first]["process"] == "cut"
    assert view["stationEvidence"][second]["designGroup"] == "拼接组"
    assert view["stationEvidence"][second]["process"] is None
    assert view["owners"][MAIN] == {"building": "root"}
