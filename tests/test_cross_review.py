"""CrossReview-1 / ShelfLayout-1, real mesh checks in local ENU m."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests import test_portable as cases
from tests.test_handoff import AUX, BAY, POINT
from tests.test_responsibility import agent
from wb import (
    access,
    architecture,
    components,
    cross_review,
    handoff,
    portable,
    shelf_stock,
)
from wb.common import Invalid, canonical

PICKUP = cases.PICKUP


@pytest.fixture(scope="module")
def example():
    return cases.example.__wrapped__()


@pytest.fixture(scope="module")
def pair(example):
    return cases.pair.__wrapped__(example)


def proposal(*edits):
    return dict(edits=list(edits), reason="调整横向净距")


def test_old_and_custom_spacing_are_bounded_and_do_not_move_source():
    stock = cases.order(dict(sourcePaths=[POINT], sizeM=[0.20, 0.15, 0.25]))
    old = deepcopy(stock)
    first = shelf_stock.cells(stock[BAY]["rows"])
    assert first[1][1] - first[0][1] == pytest.approx(0.24)
    updated = cross_review.apply(stock, BAY, 2, proposal([2, 0.16, 0.04, 0]))
    cells = shelf_stock.cells(updated[BAY]["rows"])
    assert cells[1][1] - cells[0][1] == pytest.approx(0.36)
    assert cells[0][2] - first[0][2] == pytest.approx(0.04)
    assert stock == old
    assert [row[0] for row in cells] == [row[0] for row in first]
    for edit in (
        [2, 0.04, 0, 0],
        [2, 0.16, 0.31, 0],
        [2, 1.27, 0, 0],
        [2, 0, 0, 0],
        [2, 0.14, 0, 2],
        [1, 0.15, 0, 0],
        [2, "x", 0, 0],
        [2, False, 0, 0],
    ):
        with pytest.raises(Invalid):
            cross_review.apply(stock, BAY, 2, proposal(edit))
    with pytest.raises(Invalid):
        cross_review.apply(stock, BAY, 2, proposal([2, 0.12, 0, 0], [2, 0.1, 0, 0]))
    updated[BAY]["rows"][0]["layout"]["version"] = "unknown"
    with pytest.raises(Invalid):
        shelf_stock.cells(updated[BAY]["rows"])


def facts(built, model, kit):
    selected = portable.verify_pair(built, model, kit, PICKUP)[1]
    leg = dict(
        status="reached",
        standingM=[3, 2],
        surface=PICKUP,
        front=kit["placements"][0]["front"],
    )
    s = access.geometry(*built[:2])[PICKUP]
    from wb.assembly_faces import turn

    x, y = turn(portable.WALL[leg["front"]], 0, -0.87)
    leg["standingM"] = [(s[0] + s[3]) / 2 + x, (s[1] + s[4]) / 2 + y]
    return selected, dict(
        route=dict(collect=leg, assetHash=built[1].id),
        new=dict(blind="待辨认"),
        pairedSamples={},
    )


@pytest.mark.parametrize("key", ("standing", "level", "left", "right"))
def test_pose_choice_and_strict_instance_identity(pair, key):
    built, model, kit = pair
    stock = cases.order(model)
    selected, record = facts(*pair)
    run = agent(
        dict(tool=key, reason="核对是否独立支承"),
        dict(observed="立体物件", unknown="未证实用途"),
    )
    obs = cross_review.inspection(
        run, SimpleNamespace(id="t2"), built, stock, kit, selected, record
    )
    assert obs["paths"] == selected[:3] and obs["tool"] == key
    assert obs["measurements"]["nearestPeerM"] == pytest.approx(0.04, abs=3e-5)
    assert abs(obs["measurements"]["contactDeltaM"]) < 3e-5
    assert obs["assetHash"] == built[1].id
    if obs["imageCount"]:
        assert "level1" not in str(run.calls[-1][1])
    with pytest.raises(Invalid):
        cross_review.targets(kit, PICKUP, selected[::-1], stock)


def test_same_pose_delta_and_portable_reopen(example, pair):
    built, model, kit = pair
    task = SimpleNamespace(id="t4")
    stock = cases.order(model)
    selected, record = facts(*pair)
    run = agent(
        dict(tool="level", reason="检查接触"),
        dict(observed="圆形零件", unknown="不能确认"),
        dict(observed="间隔清晰", unknown="用途"),
    )
    first = cross_review.inspection(run, task, built, stock, kit, selected, record)
    history = dict(built=built, inspection=first)
    with pytest.raises(Invalid, match="未发生"):
        cross_review.inspection(run, task, built, stock, kit, selected, record, history)
    revised = cross_review.apply(stock, BAY, 2, proposal([2, 0.18, 0.04, 0]))
    base = portable.realize_source(example[0][0], model)
    newkit = portable.copies(model, revised, access.fronts(base))
    c, _ = handoff.construct(base, AUX, revised, kit=newkit)
    fresh = (c, *architecture.realize(c, example[1], lambda: True))
    portable.verify_pair(fresh, model, newkit, PICKUP)
    assert [x[2] for x in portable.addresses(newkit)] == [
        x[2] for x in portable.addresses(kit)
    ]
    second = cross_review.inspection(
        run,
        task,
        fresh,
        revised,
        newkit,
        selected,
        dict(record, route=dict(record["route"], assetHash=fresh[1].id)),
        history,
    )
    assert (
        first["cameraMdeg"] == second["cameraMdeg"]
        and first["paths"] == second["paths"]
    )
    assert second["targetChangedPx"] > 0 and first["frameHash"] != second["frameHash"]
    assert second["measurements"]["nearestPeerM"] == pytest.approx(0.18, abs=3e-5)
    assert all(
        components.within(p, BAY) for p in components.difference(built[0], fresh[0])
    )
    assert canonical(model) == canonical(pair[1])
    assert sum(k == "cross_select" for k, _ in run.events) == 1


def test_one_column_recess_preserves_all_stacked_items():
    stock = cases.order(dict(sourcePaths=[POINT], sizeM=[0.18, 0.11, 0.07]))
    row = stock[BAY]["rows"][0]
    row.update(across=1, layers=3)
    result = cross_review.apply(stock, BAY, 2, proposal([2, 0, 0.07, 0]))
    after = shelf_stock.cells(result[BAY]["rows"])
    before = shelf_stock.cells([row])
    for x, y in zip(before, after, strict=True):
        assert x[3:] == y[3:] and y[2] - x[2] == pytest.approx(0.07)
    with pytest.raises(Invalid):
        cross_review.apply(stock, BAY, 2, proposal([2, 0.01, 0.07, 0]))


def test_subject_adjustment_preserves_root_and_instance_ids(pair):
    built, model, kit = pair
    saved = canonical(model)
    updated = cross_review.reshape(model, [[2, -0.65, 0.2, 0.062, 0.065]])
    assert canonical(model) == saved
    assert updated["sizeM"] == model["sizeM"]
    assert updated["sourcePaths"] == model["sourcePaths"]
    assert updated["parts"][0] == model["parts"][0]
    assert updated["parts"][1] != model["parts"][1]
    assert updated["parts"][2] == model["parts"][2]
    assert updated["placements"] == model["placements"]
    assert cross_review.faces(model)[0]["axes"] == "XZ"
    for moves in (
        [],
        [[1, 0, 0, 0.04, 0.03]],
        [[2, 0, 0, 0.07, 0.07]],
        [[2, 0, 0, 0.19, 0.07]],
        [[2, -2, 0, 0.04, 0.05]],
    ):
        with pytest.raises(Invalid):
            cross_review.reshape(model, moves)


def test_shared_stack_limit_requires_an_explicit_decision():
    data = dict(rows=[[4, k, k, 3, 8, 0] for k in range(1, 5)], take=1, reason="初始")
    snapshot = deepcopy(data)
    options = handoff.adjustments(data)
    assert data == snapshot and len(options) == 2
    for op in options:
        assert op["before"] == 96 and op["after"] <= 64
        assert len(op["also"]) == 3
        accepted = handoff.reduce_order(
            data, options, dict(pick=op["ref"], reason="各层同步调整")
        )
        assert not handoff.adjustments(accepted)
        assert [r[:3] for r in accepted["rows"]] == [r[:3] for r in data["rows"]]
        assert data == snapshot


def test_bind_postposed_physical_features_only_in_same_main_clause():
    from wb import responsibility

    answer = dict(
        kind="assembly",
        objectQuote="装置",
        quotes=["装置", "上盖", "竖杆"],
        supportQuote="台面",
    )
    main = "甲区台面放装置，有上盖和竖杆"
    plan = dict(mainQuote=main, auxQuote="乙区存放同款")
    task = SimpleNamespace(id="t1")
    run = agent(answer)
    text = main + "。乙区存放同款"
    scope = responsibility.scope(run, task, text, plan)
    assert scope["objectQuote"] == "装置，有上盖和竖杆" and len(run.calls) == 1
    assert scope["objectQuote"].join(scope["surroundings"]) == text
    assert [k for k, _ in run.events] == ["responsibility_span", "responsibility_scope"]
    for adj in (
        dict(answer, quotes=["乙区"]),
        dict(answer, quotes=["虚构"]),
        dict(answer, quotes=["台面"]),
    ):
        assert responsibility.quoted_span(adj, text, plan) == adj
    repeated = main + "和上盖"
    assert (
        responsibility.quoted_span(answer, repeated, dict(plan, mainQuote=repeated))
        == answer
    )


def test_declining_probe_stops_without_querying_the_same_trial(pair):
    run = agent(dict(tool="decline", reason="无法查明"))
    selected, record = facts(*pair)
    obs = cross_review.inspection(
        run,
        SimpleNamespace(id="t1"),
        pair[0],
        cases.order(pair[1]),
        pair[2],
        selected,
        record,
    )
    assert (
        obs["unavailable"] == "无法查明" and len(run.calls) == 1 and "blind" not in obs
    )


def test_invalid_root_edit_never_renders_and_only_corrects_once(pair):
    task = SimpleNamespace(id="t9")
    model = pair[1]
    invalid = dict(tool="shape", edits=[[1, 0, 0, 0.2, 0.1]], reason="轮廓")
    valid = dict(tool="shape", edits=[[2, 0.35, 0, 0.05, 0.05]], reason="部件朝向")
    for reply in [invalid, dict(tool="layout", reason="变更责任")]:
        run = agent(reply)
        with pytest.raises(Invalid):
            cross_review.preflight(run, task, model, invalid)
        assert len(run.calls) == 1
    run = agent(valid)
    updated, choice = cross_review.preflight(run, task, model, invalid)
    assert choice == valid and updated["parts"][1][2] > 0
    assert all(row["id"] != 1 for row in run.calls[0][1]["editable"])
    run = agent(dict(tool="stop", reason="停止"))
    assert cross_review.preflight(run, task, model, invalid)[0] is None


def test_old_route_cannot_authorize_a_new_observation(pair):
    run = agent()
    selected, record = facts(*pair)
    record["route"]["assetHash"] = "old"
    with pytest.raises(Invalid, match="试案不一致"):
        cross_review.inspection(
            run,
            SimpleNamespace(id="t1"),
            pair[0],
            cases.order(pair[1]),
            pair[2],
            selected,
            record,
        )
    assert not run.calls
