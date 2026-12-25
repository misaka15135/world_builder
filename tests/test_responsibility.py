"""Responsibility-1 / SampleTools-1. Generic dispatch and physical preflight fixtures."""

# ruff: noqa: F811
from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_handoff import AUX, MAIN, PAIR, POINT
from tests.test_portable import example, pair  # noqa: F401
from wb import (
    assembly,
    assembly_draft,
    bench_piece,
    fixture_review,
    floor_review,
    handoff,
    responsibility,
    sample_review,
    sample_tools,
    sight,
)
from wb.common import Invalid


def agent(*answers):
    pending = iter(answers)
    calls = []
    events = []

    def ask(role, action, guide, data, *args, **kw):
        calls.append((role, data))
        return next(pending)

    run = SimpleNamespace(
        model=SimpleNamespace(
            room_handoff=True,
            responsibility_review=True,
            portable_design=True,
            vision=True,
        ),
        ask=ask,
        check=lambda: None,
        approved_changes=[],
        tasks=[],
        active=lambda: True,
        log=lambda key, **kw: events.append((key, kw)),
        calls=calls,
        events=events,
    )
    run.part = lambda parent, owner, k, goal: SimpleNamespace(
        id=k, scope={owner}, brief=lambda: {}
    )
    run.deliver = lambda *a: None
    return run


def dispatch(run, built):
    ctx = dict(intent="甲与乙", rooms=sight.inventory(built[0]))
    summary = dict(
        query=dict(target=MAIN),
        assessment=dict(
            checks=[
                dict(id=k, activity="核对", status="uncertain", reason="缺件")
                for k in (MAIN, AUX)
            ]
        ),
    )
    return floor_review.dispatch(
        SimpleNamespace(run=run),
        SimpleNamespace(id="t0", depth=1),
        "building",
        ctx,
        {},
        built,
        summary,
        [dict(id=MAIN, observed="实物")],
    )


@pytest.mark.parametrize("outcome", ("decline", "invalid", "approve"))
def test_handoff_has_unique_owner_even_after_rejection(example, monkeypatch, outcome):
    built = example[0]
    run = agent(PAIR)
    original = built[1].id
    seen = []

    def exchange(flow, main, aux, *args, **kw):
        seen.append((main.id, aux.id))
        assert kw["early"] and main.id != aux.id
        if outcome == "invalid":
            raise Invalid("试建冲突")
        return built, dict(
            adopted=outcome == "approve", reason="实物", verdict={"issues": ["待验"]}
        )

    monkeypatch.setattr(handoff, "exchange", exchange)
    monkeypatch.setattr(fixture_review, "review", lambda *a: pytest.fail("重复派工"))
    chosen, summary = dispatch(run, built)
    assert chosen[1].id == original and summary["handoff"]["adopted"] == (
        outcome == "approve"
    )
    assert seen == [("handoff_main", "handoff_aux")]
    assert any(row["path"] == POINT for row in run.calls[0][1]["supports"])


def test_independent_ground_plan_still_uses_fixture_review(example, monkeypatch):
    run = agent(dict(skip="独立落地设施"))
    seen = []
    monkeypatch.setattr(
        fixture_review, "review", lambda *a: (a[-2], a[-1], seen.append("fixture"))
    )
    chosen, summary = dispatch(run, example[0])
    assert chosen is example[0] and "handoff" not in summary and seen == ["fixture"]
    assert [r for r, _ in run.calls] == ["D"]


def test_invalid_plan_only_one_structural_correction(example, monkeypatch):
    run = agent(dict(PAIR, mainQuote="没有的原文"), dict(PAIR, aux=MAIN))
    monkeypatch.setattr(
        fixture_review, "review", lambda *a: pytest.fail("分派不明，不能改派落地")
    )
    chosen, summary = dispatch(run, example[0])
    assert (
        len(run.calls) == 2
        and not summary["handoff"]["adopted"]
        and chosen is example[0]
    )


def test_original_scope_is_lossless_and_bound_to_real_support(example):
    task = SimpleNamespace(id="m")
    text = "操作台上设双层装置，另室接收同一装置。"
    answer = dict(
        kind="assembly",
        supportQuote="操作台",
        objectQuote="双层装置",
        quotes=["装置", "双层"],
    )
    run = agent(dict(answer, quotes=["另室"]), answer)
    scope = responsibility.scope(run, task, text, PAIR)
    assert scope["objectQuote"].join(scope["surroundings"]) == text
    assert len(run.calls) == 2
    points = {"2": dict(path=POINT, front="south")}
    claim = responsibility.claim(
        run, task, SimpleNamespace(id="a"), example[0], PAIR, scope, POINT, points
    )
    assert claim["owner"] == "m" and claim["support"]["path"] == POINT
    for bad in (
        dict(answer, kind="proposed"),
        dict(answer, supportQuote="装置"),
        dict(answer, objectQuote="编造"),
    ):
        with pytest.raises(Invalid):
            responsibility.bind_scope(bad, text)
    with pytest.raises(Invalid):
        responsibility.claim(run, task, task, example[0], PAIR, scope, POINT, points)


def test_blind_negation_does_not_get_a_second_opinion():
    task = SimpleNamespace(id="m")
    denial = dict(observed="仅见薄片", unknown="不能确定用途")
    run = agent(denial)
    assert sample_review.read_blind(run, task, "blind", {}, None, "before") == denial
    assert len(run.calls) == 1
    run = agent(dict(note="仅见薄片"), denial)
    assert sample_review.read_blind(run, task, "blind", {}, None, "before") == denial
    assert run.calls[1][1] == dict(previous=dict(note="仅见薄片"))


def test_same_pixels_and_instance_can_reuse_but_neighbor_cannot(pair):
    from wb.portable import addresses

    built, model, kit = pair
    task = SimpleNamespace(id="m")
    denial = dict(observed="圆柱", unknown="用途不明")
    run = agent(denial, denial)
    one, two = list(addresses(kit))
    a = sample_review.observe(run, task, built, kit, one[1], one[2], "initial")
    b = sample_review.observe(
        run, task, built, kit, one[1], one[2], "joint", previous=a
    )
    c = sample_review.observe(
        run, task, built, kit, two[1], two[2], "other", previous=a
    )
    assert b["reused"] and len(run.calls) == 2 and "reused" not in c
    assert b["blind"] == a["blind"] and c["signature"] != a["signature"]


@pytest.mark.parametrize("face,axis", (("front", 1), ("left", 0), ("top", 2)))
def test_diameter_and_length_follow_selected_axis(face, axis):
    data = [
        ["x", 0, "top", 0, 0, 0.2, 0.2, 0.1, "ivory"],
        ["y", 1, face, 0, 0, 0.06, 0.02, "iron"],
        ["z", 1, "right", 0, 0, 0.03, 0.04, 0.05, "oak"],
    ]
    before = deepcopy(data)
    mounts, radial = sample_tools.expand(data)
    dims = [0.06] * 3
    dims[axis] = 0.02
    assert radial == [2] and mounts[1][5:8] == dims and data == before


def test_explicit_rebase_preserves_all_parts_and_remaps_profiles():
    rows, round_ids = sample_tools.expand(
        [
            ["root", 0, "top", 0, 0, 0.22, 0.2, 0.1, "jade"],
            ["disc", 1, "front", 0, 0, 0.06, 0.02, "iron"],
            ["block", 1, "top", 0, 0, 0.03, 0.05, 0.04, "oak"],
            ["foot", 1, "bottom", 0, 0, 0.19, 0.18, 0.03, "ivory"],
        ]
    )
    book = assembly_draft.Drafts(
        dict(limitM=[0.45, 0.4, 0.37]), list(assembly.MATERIALS)
    )
    book.record(rows)
    before = deepcopy(book.states)
    menu = sample_tools.choices(book, 1, round_ids)
    assert book.states == before and not before[1]["valid"]
    chosen = next(e for e in menu["options"] if e["kind"] == "support")
    assert (
        sample_tools.apply_support(
            book, menu, dict(pick="4", reason="无引用"), round_ids
        )
        is None
    )
    result, profiles = sample_tools.apply_support(
        book, menu, dict(pick=chosen["ref"], reason="直接支承"), round_ids
    )
    assert profiles == [3] and result["valid"] and book.states[1] == before[1]
    assert result["diff"]["oldIdsInNewOrder"] == [4, 1, 2, 3]
    assert result["diff"]["shiftM"] == [0, 0, 0.03]
    assert [r[1] for r in book.states[2]["mounts"]] == [0, 1, 2, 2]


def test_independent_bay_limits_do_not_implicitly_choose_or_skip_a_cabinet():
    rows = [[k, l, 1, 3, 8, 0] for k in [1, 3] for l in (1, 2, 3)]
    data = dict(rows=rows, take=1, reason="原案")
    options = handoff.adjustments(data)
    one = next(o["ref"] for o in options if o["replace"][0] == 1)
    two = next(o["ref"] for o in options if o["replace"][0] == 3)
    for picks in ([one], [one, one], []):
        with pytest.raises(Invalid):
            handoff.reduce_order(data, options, dict(picks=picks, reason="不足"))
    new = handoff.reduce_order(data, options, dict(picks=[one, two], reason="各改一项"))
    assert sum(r != s for r, s in zip(new["rows"], rows)) == 2
    assert not handoff.adjustments(new)
    assert handoff.adjustments(dict(rows=[[1, 1, 1, 7, 1, 0], [1, 2, 1, 7, 1, 0]]), 12)


def test_work_in_progress_can_cover_more_groups_with_same_part_budget():
    parts = [[str(i), "ivory", 0, 0, 20, 20, 5] for i in range(18)]
    proposal = dict(
        name="分步制作", parts=parts, stages=[[n, n + 8] for n in range(1, 11)]
    )
    with pytest.raises(Invalid, match="108"):
        bench_piece.assemble(proposal, set(range(1, 11)))
    proposal["stages"] = [[i, i + 12] for i in range(1, 7)]
    piece = bench_piece.assemble(proposal, set(range(1, 7)))
    assert len(piece["stages"]) == 6


def test_dimensions_only_e_may_correct_all_and_only_invalid_fields():
    rows = [
        ["box", 0, "top", 0, 0, 0.2, 0.2, 0.2, "iron"],
        ["disc", 1, "front", 0, 0, 0.1, 0.006, "iron"],
        ["cover", 1, "back", 0, 0, 0.1, 0.02, 2, "iron"],
    ]
    violations = sample_tools.limits(rows)
    assert [(e["part"], e["field"]) for e in violations] == [(2, 7), (3, 8)]
    for changes in (
        [],
        [[2, 7, 0.024], [2, 7, 0.012]],
        [[2, 7, 0.012], [1, 6, 0.2]],
        [[2, 7, 0.006], [3, 8, 0.04]],
    ):
        with pytest.raises(Invalid):
            sample_tools.resize(rows, violations, dict(setM=changes, reason="调整"))
    result = sample_tools.resize(
        rows, violations, dict(setM=[[3, 8, 0.04], [2, 7, 0.015]], reason="调整")
    )
    assert not sample_tools.limits(result)
    assert rows[1][6] == 0.006 and result[1][6] == 0.015 and result[2][7] == 0.04


def test_linear_progression_keeps_authored_order_and_complete_stage():
    assert bench_piece.sequence(dict(order=[3, 1, 7], start=4), 11) == [
        [3, 4],
        [1, 7],
        [7, 11],
    ]
    with pytest.raises(Invalid):
        bench_piece.sequence(dict(order=[3, 1, 7], start=10), 11)
    data = dict(
        name="进度",
        parts=[["x", "oak", 0, 0, 8, 8, 4] for i in range(18)],
        stages=dict(order=list(range(9, 0, -1)), start=3),
    )
    stages = bench_piece.assemble(data, set(range(1, 10)))["stages"]
    assert len(stages) == 9 and sum(stages.values()) <= 108 and stages["1"] == 18
    data["stages"]["order"] = [3, 2, 3]
    with pytest.raises(Invalid):
        bench_piece.assemble(data, set(range(1, 10)))


def test_joint_review_cannot_promote_an_incomplete_or_negative_answer():
    run = agent()
    task = SimpleNamespace(id="t1")
    valid = dict(supported=True, recognizable=False, reason="结构不可辨")
    assert handoff.room_check(run, task, valid, False) == valid
    complete = dict(valid, mainSupported=False)
    assert handoff.room_check(run, task, complete, True) == complete
    for invalid in (
        valid,
        None,
        dict(complete, extra=True),
        dict(complete, recognizable="false"),
    ):
        result = handoff.room_check(run, task, invalid, True)
        assert (
            result["supported"] is False
            and result["mainSupported"] is False
            and result["recognizable"] is False
        )
    assert len(run.events) == 4 and not run.calls


@pytest.mark.parametrize("mode", ["single", "confirmed", "legacy"])
def test_unrelated_tasks_keep_original_inspection(monkeypatch, example, mode):
    run = agent()
    built = example[0]
    if mode == "single":
        rooms = sight.inventory(built[0])
        monkeypatch.setattr(sight, "inventory", lambda c: rooms[:1])
    elif mode == "confirmed":
        run.approved_changes = ["preserve"]
    else:
        run.model.responsibility_review = False
        run.model.room_handoff = False
    seen = []

    def inspection(flow, task, owner, ctx, current, summary):
        seen.append(current[1].id)
        return current, dict(summary, existing={"status": "unchanged"}), None

    monkeypatch.setattr(fixture_review, "review", inspection)
    chosen, summary = dispatch(run, built)
    assert seen == [built[1].id] and chosen is built and not run.calls
    assert summary["existing"] == {"status": "unchanged"} and "handoff" not in summary
