"""PendingHandoff-1, scripted choices on a local WIR-C2 mesh in ENU m."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_handoff import AUX, MAIN, PAIR, POINT
from tests.test_handoff import example as reading
from wb import (
    access,
    content_evidence,
    handoff,
    responsibility,
)
from wb import handoff_pending as pending
from wb import handoff_support as support
from wb.common import Invalid, canonical, digest
from wb.tasks import Scheduler

LOCAL = "甲台上放样本"
SHARED = "甲乙两室都能取同款画册"
TEXT = LOCAL + "。" + SHARED + "。"
ASSIGN = dict(action="assign", quote=SHARED, plan=PAIR)
KEY = "building"


@pytest.fixture(scope="module")
def built():
    return reading.__wrapped__()[0]


def local(text=TEXT):
    return dict(
        query=dict(tool="unbound", target=MAIN, quote=text, reason="两处仍待检查"),
        assessment=dict(
            decision="uncertain",
            reason="局部缺件",
            checks=[
                dict(id=MAIN, activity="检查", status="uncertain", reason="局部缺件")
            ],
        ),
        existing=dict(choice=dict(quote=LOCAL, path=POINT.rpartition("/")[0])),
        extra=dict(known=False),
    )


def setup(*answers):
    run = Scheduler(
        SimpleNamespace(
            room_handoff=True, responsibility_review=True, portable_design=True
        ),
        {},
    )
    parent = run.delegate(None, "首层", {KEY}, "layout")
    child = run.part(parent, KEY, "assemblyRevision", "单室核验")
    run.deliver(child, child.brief(), {next(iter(child.scope)): "baseline"}, "local")
    replies = iter(answers)
    run.inputs = []

    def ask(role, action, guide, data, *args, **kwargs):
        run.inputs.append((role, data))
        return next(replies)

    run.ask = ask
    return SimpleNamespace(run=run), parent


def packet(built):
    boxes = access.geometry(*built[:2])
    return dict(
        version="ContentDelivery-1",
        axes="ENU",
        units="m",
        status="pending",
        intent=TEXT,
        quote=LOCAL,
        support=POINT,
        group=POINT.rpartition("/")[0],
        assetHash=built[1].id,
        cellsHash=digest(canonical(built[0].cells)),
        boxM=boxes[POINT],
        touch=content_evidence.contacts(boxes, POINT),
        measurement=dict(
            frontStatus="blocked",
            observedFrom="south",
            status="blocked",
            standingM=None,
            lengthM=None,
            views={},
        ),
        features=["样本"],
        assumptions=["相邻"],
        unverified=[],
        unresolved=[SHARED],
        extension="保留",
    )


def test_same_run_claim_survives_e_rejection_and_never_reenters_local(built):
    flow, parent = setup(
        ASSIGN,
        dict(kind="simple", objectQuote="画册", quotes=["画册"], supportQuote=""),
        dict(reject="主区不接受"),
    )
    before = local()
    result, summary = pending.after_local(flow, parent, KEY, TEXT, {}, built, before)
    assert result is built and summary["assessment"] == before["assessment"]
    assert summary["pendingHandoff"]["status"] == "blocked"
    assert "主区不接受" in summary["pendingHandoff"]["reason"]
    assert [r for r, _ in flow.run.inputs] == ["D", "Q", "E"]
    assert flow.run.inputs[0][1]["owners"][0]["owner"] == "t2"
    assert flow.run.inputs[1][1]["pendingQuote"] == SHARED
    assert len(flow.run.tasks) == 4 and all(
        t.state == "done" for t in list(flow.run.tasks.values())[1:]
    )
    assert pending.after_local(flow, parent, KEY, TEXT, {}, built, before) == (
        built,
        before,
    )


def test_single_room_and_cross_room_decisions_remain_independent(built, monkeypatch):
    flow, parent = setup(ASSIGN)
    delivery = packet(built)
    summary = local()
    before = deepcopy(summary)

    def approve(flow, main, aux, text, plan, rooms, current, prior, study, **kw):
        assert main.id != aux.id and kw["early"] and plan["pendingQuote"] == SHARED
        assert set(rooms) == {MAIN, AUX} and prior == before
        return current, dict(adopted=True, verdict={"pass": True, "issues": []})

    monkeypatch.setattr(handoff, "exchange", approve)
    _, result = pending.after_local(
        flow,
        parent,
        KEY,
        TEXT,
        dict(layoutQuestion=dict(delivery=delivery)),
        built,
        summary,
    )
    assert result["pendingHandoff"]["status"] == "adopted"
    assert result["pendingHandoff"]["localScope"]["unresolved"] == [SHARED]
    assert result["pendingHandoff"]["localScope"]["status"] == "pending"
    assert result["assessment"] == summary["assessment"] and summary == before
    context = flow.run.inputs[0][1]
    assert context["delivery"]["packet"]["extension"] == "保留"
    assert context["supports"] and context["inventory"][0]["groups"][0]["kinds"]
    assert "pendingHandoff" not in summary


@pytest.mark.parametrize(
    "patch",
    [
        dict(version="unknown"),
        dict(axes="Y-up"),
        dict(units="cm"),
        dict(cellsHash="other"),
        dict(assetHash="old"),
        dict(boxM=[0] * 6),
        dict(touch=[]),
        dict(support=POINT.rpartition("/")[0]),
        dict(group=AUX),
        dict(quote="设计假设"),
        dict(intent="另一题"),
        dict(measurement={}),
        dict(measurement=dict(frontStatus="reached")),
        dict(measurement=dict(frontStatus="blocked", standingM=[1, 1])),
        dict(measurement=dict(observedFrom="east", status="reached")),
        dict(measurement=dict(observedFrom="invalid", status="blocked")),
    ],
)
def test_mismatch_requires_remeasurement_not_reassignment(built, patch):
    flow, parent = setup()
    result, summary = pending.after_local(
        flow,
        parent,
        KEY,
        TEXT,
        {},
        built,
        local(),
        delivery=dict(packet(built), **patch),
    )
    assert result is built and summary["pendingHandoff"]["status"] == "remeasure"
    assert summary["pendingHandoff"]["pending"]["unresolved"] == [SHARED]
    assert pending.after_local(flow, parent, KEY, TEXT, {}, built, summary) == (
        built,
        summary,
    )
    assert not flow.run.inputs and len(flow.run.tasks) == 2


def test_side_measurement_is_distinct_from_front_and_allows_retry(built):
    flow, parent = setup(dict(action="skip", reason="不需另派"))
    delivery = packet(built)
    boxes = access.geometry(*built[:2])
    route = content_evidence.edge_routes(built[0], boxes, POINT)["east"]
    assert route["status"] == "reached"
    delivery["measurement"].update(
        observedFrom="east",
        status="reached",
        standingM=[0, 0],
        lengthM=route["lengthM"],
    )
    _, stale = pending.after_local(
        flow, parent, KEY, TEXT, {}, built, local(), delivery=delivery
    )
    assert stale["pendingHandoff"]["status"] == "remeasure" and not flow.run.inputs
    delivery["measurement"]["standingM"] = route["standingM"]
    _, fresh = pending.after_local(
        flow, parent, KEY, TEXT, {}, built, stale, delivery=delivery
    )
    assert fresh["pendingHandoff"]["status"] == "skip"
    assert flow.run.inputs[0][1]["delivery"]["state"] == "current"


def test_cross_room_adoption_cannot_displace_local_contents(built, monkeypatch):
    flow, parent = setup(ASSIGN)
    delivery = packet(built)
    boxes = access.geometry(*built[:2])
    after = (built[0], SimpleNamespace(id="displaced"))
    displaced = {k: v for k, v in boxes.items() if k != delivery["touch"][0]}
    monkeypatch.setattr(
        access, "geometry", lambda c, a: displaced if a.id == "displaced" else boxes
    )
    monkeypatch.setattr(
        handoff, "exchange", lambda *a, **kw: (after, dict(adopted=True))
    )
    selected, summary = pending.after_local(
        flow, parent, KEY, TEXT, {}, built, local(), delivery=delivery
    )
    assert selected is built and "原接触件丢失" in summary["pendingHandoff"]["reason"]


@pytest.mark.parametrize(
    "reply,status",
    [
        (dict(action="skip", reason="两室无关联"), "skip"),
        (dict(action="reject", reason="未能识别"), "reject"),
        (
            dict(action="counter", owner="t2", quote=LOCAL, reason="重新核实原支承"),
            "counter",
        ),
        (dict(action="counter", owner="other", quote=LOCAL, reason="换人"), "blocked"),
        (dict(ASSIGN, quote=LOCAL), "blocked"),
        (dict(ASSIGN, quote="台上放样本"), "blocked"),
        (dict(ASSIGN, quote="样本。甲乙两室"), "blocked"),
        (dict(ASSIGN, quote="无关摘录"), "blocked"),
        (dict(ASSIGN, plan=dict(PAIR, aux=MAIN)), "blocked"),
    ],
)
def test_only_independent_work_can_be_delegated(built, reply, status):
    flow, parent = setup(reply)
    result, summary = pending.after_local(flow, parent, KEY, TEXT, {}, built, local())
    record = summary["pendingHandoff"]
    assert record["status"] == status and record["deliveryState"] == "absent"
    assert result is built and len(flow.run.tasks) == 2
    assert pending.after_local(flow, parent, KEY, TEXT, {}, built, summary) == (
        built,
        summary,
    )


def test_external_owner_cannot_be_replaced(built):
    flow, parent = setup(ASSIGN)
    _, summary = pending.after_local(
        flow,
        parent,
        KEY,
        TEXT,
        {},
        built,
        local(),
        owners=[dict(owner="already", quote="同款画册")],
    )
    assert summary["pendingHandoff"]["status"] == "blocked" and len(flow.run.tasks) == 2


def test_explicit_owner_precedes_inferred_scope_and_one_check_does_not_cover_all(built):
    flow, parent = setup(
        dict(action="counter", owner="t1", quote=LOCAL, reason="重新确认范围")
    )
    held = [dict(owner="t1", quote=LOCAL, path=POINT)]
    _, summary = pending.after_local(
        flow,
        parent,
        KEY,
        TEXT,
        {},
        built,
        local(),
        delivery=dict(packet(built), status="existing"),
        owners=held,
    )
    assert flow.run.inputs[0][1]["owners"] == held
    assert summary["pendingHandoff"]["status"] == "counter" and len(flow.run.tasks) == 2


def test_disabled_or_already_dispatched_no_second_decision(built):
    flow, parent = setup()
    review = local()
    flow.run.model.responsibility_review = False
    assert pending.after_local(flow, parent, KEY, TEXT, {}, built, review) == (
        built,
        review,
    )
    flow.run.model.responsibility_review = True
    review["handoff"] = dict(adopted=False)
    assert pending.after_local(flow, parent, KEY, TEXT, {}, built, review) == (
        built,
        review,
    )
    assert not flow.run.inputs


def test_unrelated_activity_does_not_get_a_pair(built):
    intent = "甲单独看画。乙单独阅读。"
    flow, parent = setup(dict(action="skip", reason="没有关联活动"))
    review = local(intent)
    review["existing"]["choice"]["quote"] = "甲单独看画"
    result, summary = pending.after_local(flow, parent, KEY, intent, {}, built, review)
    assert result is built and summary["pendingHandoff"]["status"] == "skip"
    assert len(flow.run.tasks) == 2 and flow.run.inputs[0][1]["intent"] == intent


def test_q_cannot_reclaim_local_object_as_shared(built):
    wrong = dict(
        kind="simple", objectQuote="样本", quotes=["样本"], supportQuote="甲台"
    )
    flow, parent = setup(wrong, wrong)
    with pytest.raises(Invalid, match="未决范围"):
        responsibility.scope(flow.run, parent, TEXT, dict(PAIR, pendingQuote=SHARED))


def test_new_root_must_touch_identical_support_not_floor_or_neighbor(
    built, monkeypatch
):
    delivery = packet(built)
    old = access.geometry(*built[:2])
    placed = deepcopy(old)
    after = (built[0], SimpleNamespace(id="candidate"))
    monkeypatch.setattr(
        access, "geometry", lambda c, a: placed if a.id == "candidate" else old
    )
    path = MAIN + "/reading1/module1"
    x, y, _, u, v, z = old[POINT]
    placed[path] = [
        (x + u) / 2,
        (y + v) / 2,
        z,
        (x + u) / 2 + 0.1,
        (y + v) / 2 + 0.1,
        z + 0.1,
    ]
    assert (
        path in pending.verify_attachment(built, after, TEXT, delivery, [path])["touch"]
    )
    for state in ("existing", "retained"):
        with pytest.raises(Invalid):
            pending.verify_attachment(
                built, after, TEXT, dict(delivery, status=state), [path]
            )
    for bad in (
        [x, y, 0, x + 0.1, y + 0.1, 0.1],
        [u - 0.01, y, z, u + 0.1, y + 0.1, z + 0.1],
        [u + 1, y, z, u + 1.1, y + 0.1, z + 0.1],
    ):
        placed[path] = bad
        with pytest.raises(Invalid, match="贴合"):
            pending.verify_attachment(built, after, TEXT, delivery, [path])


# Two identically named leaves in distinct rooms reproduce the r006/new ownership boundary.
ORIGINAL = MAIN + "/altar1/displayCounter1"
OTHER = AUX + "/altar1/displayCounter1"
WRONG = MAIN + "/reception1/top1"
ITEM = AUX + "/altar1/module1"
QUOTE = "进门能看见柜台上的双筒望远镜，两个镜筒和中间的连接件要看得清"
GROUND = "另外单独设置一座落地衣架"
INTENT = (
    QUOTE
    + "。旁边单独设器材库，架上的同款望远镜能取到柜台，取用路上不要绕到室外。"
    + GROUND
    + "。"
)


@pytest.fixture
def counters(monkeypatch):
    boxes = {
        ORIGINAL: [-6.09, 0.255, 1, -4.27, 1.215, 1.08],
        OTHER: [3, 0, 1, 4, 2, 1.08],
        WRONG: [-6.09, -2.18, 1.12, -4.23, -1.32, 1.2],
    }
    fronts = {p.rpartition("/")[0]: "south" for p in boxes}
    nodes = {p: dict(kind="top" if p == WRONG else "displayCounter") for p in boxes}
    c = SimpleNamespace(
        index=SimpleNamespace(nodes=nodes, paths=list(boxes)),
        cells=[[p, n["kind"]] for p, n in nodes.items()],
    )
    source = (c, SimpleNamespace(id="before", boxes=boxes))
    trial = (
        c,
        SimpleNamespace(
            id="after", boxes={**boxes, ITEM: [3.2, 0.1, 1.08, 3.6, 0.5, 1.16]}
        ),
    )
    monkeypatch.setattr(access, "geometry", lambda c, a: a.boxes)
    monkeypatch.setattr(access, "fronts", lambda c: fronts)
    monkeypatch.setattr(
        content_evidence,
        "route",
        lambda c, b, p: dict(
            front="south", status="reached", standingM=[-4.4, -0.22], lengthM=10.24
        ),
    )
    question = dict(
        group=ORIGINAL.rpartition("/")[0], support=ORIGINAL, quote=QUOTE, intent=INTENT
    )
    delivery = dict(
        **question,
        version="ContentDelivery-1",
        axes="ENU",
        units="m",
        confirmedDetail="核对位置",
        assetHash=source[1].id,
        cellsHash=digest(canonical(c.cells)),
        boxM=boxes[ORIGINAL],
        touch=[],
        measurement=dict(
            frontStatus="reached",
            observedFrom="south",
            status="reached",
            standingM=[-4.4, -0.22],
            lengthM=10.24,
            views={},
        ),
        status="pending",
        features=[],
        assumptions=[],
        unverified={},
        unresolved=dict(
            local=True,
            otherPositions=True,
            fullActivity=True,
            outsideQuote=[[len(QUOTE), len(INTENT)]],
        ),
    )
    proof = dict(
        assetHash=source[1].id,
        choice=dict(path=OTHER.rpartition("/")[0], quote=QUOTE),
        verdict=dict(status="missing"),
    )
    return source, trial, dict(question, delivery=delivery), proof


@pytest.mark.parametrize("old", [True, False])
@pytest.mark.parametrize(
    "quote", [QUOTE, "双筒望远镜", "连接件要看得清。旁边单独设器材库"]
)
def test_r006_new_same_quote_survives_room_switch_and_same_suffix(counters, old, quote):
    source, _, question, proof = counters
    if old:
        del question["delivery"]
    proof["choice"]["quote"] = quote
    flow, task = setup()
    for verdict in (dict(status="missing"), dict(status="match", corePaths=[OTHER])):
        proof["verdict"] = verdict
        result = support.fixture_guard(flow.run, task, source, INTENT, question, proof)
        assert (
            result["protected"] and not result["mayUse"] and not result.get("remeasure")
        )
        assert result["support"] == ORIGINAL and result["quote"] == QUOTE
    assert not flow.run.inputs


@pytest.mark.parametrize(
    "key,value", [("assetHash", "other"), ("quote", GROUND), ("support", OTHER)]
)
def test_outer_binding_never_overwrites_stale_or_conflicting_packet(
    counters, key, value
):
    source, _, question, proof = counters
    question["delivery"][key] = value
    flow, task = setup()
    guard = support.fixture_guard(flow.run, task, source, INTENT, question, proof)
    assert guard["protected"] and guard["remeasure"] and not guard["mayUse"]


def test_separate_floor_request_is_decided_by_d_even_at_same_group(counters):
    source, _, question, proof = counters
    proof["choice"].update(path=question["group"], quote=GROUND)
    for action in ("hold", "independent"):
        flow, task = setup(
            dict(disposition=action, quote=GROUND, reason="核对独立用途与支承")
        )
        guard = support.fixture_guard(flow.run, task, source, INTENT, question, proof)
        assert guard["protected"] == (action == "hold")
        assert flow.run.inputs[0][0] == "D"
        assert flow.run.inputs[0][1]["supportTask"]["support"] == ORIGINAL
    flow, task = setup(dict(disposition="independent", quote=QUOTE, reason="更换原文"))
    with pytest.raises(Invalid, match="范围"):
        support.fixture_guard(flow.run, task, source, INTENT, question, proof)


def test_exact_group_use_needs_evidence_on_original_leaf(built):
    flow, task = setup()
    delivery = packet(built)
    question = dict(
        group=delivery["group"], support=POINT, quote=LOCAL, delivery=delivery
    )
    proof = dict(
        assetHash=built[1].id,
        choice=dict(quote=LOCAL, path=question["group"]),
        verdict=dict(status="match", corePaths=[POINT]),
    )
    assert not support.fixture_guard(flow.run, task, built, TEXT, question, proof)[
        "mayUse"
    ]
    proof["verdict"]["corePaths"] = delivery["touch"]
    assert support.fixture_guard(flow.run, task, built, TEXT, question, proof)["mayUse"]


def test_r006_new_exchange_reselection_needs_same_kind_and_physical_contact(counters):
    source, trial, question, _ = counters
    held = support.for_exchange(
        source, INTENT, question, dict(objectQuote="双筒望远镜，两个镜筒和中间的连接件")
    )
    assert held["support"] == ORIGINAL
    assert (
        support.for_exchange(source, INTENT, question, dict(objectQuote="衣架")) is None
    )
    with pytest.raises(Invalid, match="类别"):
        support.check_selection(source, held, WRONG)
    for status in ("existing", "retained", None):
        with pytest.raises(Invalid, match="待解决"):
            support.check_selection(source, dict(held, status=status), OTHER)
    with pytest.raises(Invalid, match="依据"):
        support.comparison(source, trial, held, OTHER, [ITEM], "")
    trial[1].boxes[ITEM][2] = 0.16
    with pytest.raises(Invalid, match="直接接触"):
        support.comparison(source, trial, held, OTHER, [ITEM], "提出换位")


def test_f_must_sign_both_full_paths_and_can_veto(counters):
    source, trial, question, _ = counters
    held = support.binding(source, INTENT, question)
    comparison = support.comparison(
        source, trial, held, OTHER, [ITEM], "两处高程相同，拟换到另一可达陈列面"
    )
    verdict = {"pass": True, "issues": []}
    assert support.accepted(verdict, None)
    with pytest.raises(Invalid):
        support.accepted(verdict, comparison)
    approval = dict(
        accept=True,
        original=ORIGINAL,
        selected=OTHER,
        reason="已核对使用面和原文所需视角",
    )
    for patch in (
        dict(accept=False),
        dict(original=OTHER),
        dict(selected=ORIGINAL),
        dict(reason=""),
    ):
        assert not support.accepted(
            dict(verdict, supportReview=dict(approval, **patch)), comparison
        )
    assert support.accepted(dict(verdict, supportReview=approval), comparison)


def test_same_leaf_cannot_get_duplicate_main_item(counters):
    source, trial, question, _ = counters
    held = support.binding(source, INTENT, question)
    trial[1].boxes[ITEM] = [-5.8, 0.4, 1.08, -5.6, 0.5, 1.2]
    assert (
        support.comparison(source, trial, held, ORIGINAL, [ITEM], "按原叶承载") is None
    )
    with pytest.raises(Invalid, match="重复新增"):
        support.comparison(
            source, trial, dict(held, status="retained"), ORIGINAL, [ITEM], "另加一件"
        )


def test_support_question_precedes_layout_and_never_releases_legacy_quote(built):
    for with_packet in (False, True):
        original = packet(built)
        question = dict(group=original["group"], support=POINT, quote=LOCAL)
        if with_packet:
            question["delivery"] = original
        study = dict(
            supportQuestion=question,
            layoutQuestion=dict(delivery={"version": "unrelated"}),
        )
        review = local()
        review["existing"]["choice"]["path"] = AUX + "/reading1"
        flow, parent = setup(dict(ASSIGN, quote=LOCAL))
        _, result = pending.after_local(flow, parent, KEY, TEXT, study, built, review)
        assert result["pendingHandoff"]["status"] == "blocked"
        assert flow.run.inputs[0][1]["owners"] == [
            dict(owner="content", quote=LOCAL, path=POINT)
        ]
        assert len(flow.run.tasks) == 2
