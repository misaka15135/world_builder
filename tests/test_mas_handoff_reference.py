"""HandoffReference-1. Scripted ownership decisions, WIR-C2 ENU m, no scene writes."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_handoff import AUX, MAIN, PAIR
from wb import handoff_reference as reference
from wb import responsibility
from wb.common import Invalid
from wb.tasks import Scheduler

FRONT = "甲室台上放双脚架，竖杆之间有横梁"
BACK = "乙室另备一副，供交接"
TEXT = FRONT + "。" + BACK
PLAN = dict(PAIR, mainQuote=FRONT, auxQuote=BACK)
LEAF = AUX + "/bench1/top1"
OTHER = MAIN + "/bench1"
HELD = dict(group=LEAF.rpartition("/")[0], support=LEAF, quote=BACK, assetHash="old")
PLACEMENT = dict(room=AUX, original=HELD, rejectedGroup=OTHER, outside=[FRONT + "。"])


def session(*answers):
    run = Scheduler(SimpleNamespace(), {})
    task = run.delegate(None, "核对", {"item"}, "offline")
    replies = iter(answers)
    requests = []

    def ask(role, action, guide, data):
        requests.append((role, deepcopy(data)))
        return next(replies)

    run.ask = ask
    return run, task, requests


@pytest.mark.parametrize(
    "wrong",
    [
        dict(PLAN, main=AUX, aux=MAIN),
        dict(PLAN, mainQuote=BACK),
        dict(PLAN, mainQuote="乙室另备一副", auxQuote="供交接"),
        dict(PLAN, mainQuote="甲室", auxQuote="台上放双脚架"),
    ],
)
@pytest.mark.parametrize("stop", [False, True])
def test_d_can_correct_or_stop_without_moving_a_leaf(monkeypatch, wrong, stop):
    final = dict(skip="缺少可信对应") if stop else PLAN
    run, task, calls = session(wrong, final)
    supports = [dict(path=LEAF), dict(path=OTHER + "/top1")]
    monkeypatch.setattr(responsibility, "surfaces", lambda _: supports)
    data = dict(
        intent=TEXT,
        inventory=[dict(id=MAIN), dict(id=AUX)],
        placement=deepcopy(PLACEMENT),
    )
    assert (
        responsibility.decide(run, task, (None, SimpleNamespace(id="old")), data)
        == final
    )
    assert [role for role, _ in calls] == ["D", "D"]
    retry = calls[1][1]
    assert (
        retry["previous"] == wrong and retry["error"] and retry["supports"] == supports
    )
    assert retry["placement"] == PLACEMENT and "previous" not in data
    assert len(run.tasks) == 1


def test_old_denials_are_only_evidence_for_their_own_source_and_parent():
    run, task, _ = session()
    child = run.part(task, "item", "assemblyRevision", "核对")
    physical = dict(corePaths=[MAIN + "/bench1/book1"])
    run.log(
        "activity_binding", task=task.id, assetHash="old", step=1, physical=physical
    )
    run.log(
        "activity_audit",
        task=task.id,
        step=1,
        result=dict(eligible=False, reason="只是册页"),
    )
    run.log(
        "handoff_fixture_guard",
        task=child.id,
        assetHash="old",
        quote=BACK,
        support=LEAF,
        mayUse=False,
        choice=dict(path=OTHER, quote=BACK),
    )
    fact = reference.prior_evidence(run, task, HELD)
    assert fact == dict(
        rejectedCore=dict(paths=physical["corePaths"], reason="只是册页"),
        rejectedGroup=OTHER,
    )
    assert not reference.prior_evidence(run, task, dict(HELD, assetHash="new"))
    assert not reference.prior_evidence(run, SimpleNamespace(id="another"), HELD)
    scope = dict(placement=dict(PLACEMENT, **fact))
    with pytest.raises(Invalid, match="已否决"):
        reference.check_single(scope, {"1": dict(source=physical["corePaths"][0])})
    reference.check_single(scope, {"1": dict(source=AUX + "/bench1/book1")})


def test_repeated_tail_or_proposed_material_cannot_define_a_shared_item():
    tail = dict(objectQuote="一副", quotes=["一副"], supportQuote="", kind="simple")
    none = dict(tail, objectQuote="", quotes=[], kind="proposed")
    plan = dict(PLAN, placement=dict(PLACEMENT, role="aux"))
    run, task, calls = session(tail, none)
    with pytest.raises(Invalid, match="原物引文"):
        responsibility.scope(run, task, TEXT, plan)
    assert [role for role, _ in calls] == ["Q", "Q"]
    definition = dict(
        kind="assembly",
        objectQuote="双脚架",
        quotes=["双脚架", "竖杆", "横梁"],
        supportQuote="台上",
    )
    run, task, calls = session(tail, definition)
    result = responsibility.scope(run, task, TEXT, plan)
    assert result["objectQuote"] == "双脚架，竖杆之间有横梁"
    assert (
        BACK in result["surroundings"][-1] and result["placement"]["original"] == HELD
    )
    assert result["quotes"] == definition["quotes"]
    wrong_support = dict(definition, supportQuote="乙室")
    run, task, _ = session(wrong_support, wrong_support)
    with pytest.raises(Invalid, match="主区支承"):
        responsibility.scope(run, task, TEXT, plan)


def test_unrelated_claim_without_a_conflict_remains_separate():
    placement = dict(room=AUX, original=HELD)
    another = "另外甲乙互借画册"
    unrelated = dict(PAIR, mainQuote="另外甲", auxQuote="乙互借画册")
    assert reference.role(TEXT + another, unrelated, placement) is None
