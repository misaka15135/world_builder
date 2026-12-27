"""StockTransfer-1. Offline ENU m mesh checks with scripted room judgments."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_floor_review import floor
from tests.test_handoff import AUX, BAY, MAIN, PAIR, POINT, SAMPLE
from tests.test_handoff import example as reading
from tests.test_responsibility import agent
from wb import (
    access,
    architecture,
    geometry,
    handoff,
    handoff_transfer,
    interiors,
    shelf_stock,
    sight,
)
from wb.common import Invalid


def test_wall_separates_free_stations_within_one_floor():
    walk = access.Walk(
        [0, 0, 6, 6],
        dict(xM=[1, 2], yM=[0, 0.1]),
        {"partition": [2.9, 0, 3.1, 6]},
        0.6,
    )
    assert walk.trace([1, 3, 2, 4])["status"] == "reached"
    other = walk.trace([4, 3, 5, 4])
    assert other["status"] == "blocked" and other["bottleneckStage"] == "passage"
    assert other["firstHit"]["obstacle"] == "partition"


def test_real_chairs_disconnect_receiving_station():
    built, builder, _ = reading.__wrapped__()
    stock = {
        BAY: dict(
            version=shelf_stock.VERSION,
            rows=[dict(SAMPLE, shelf=3, across=1, layers=2, offset=0)],
        )
    }
    c, _ = handoff.construct(built[0], AUX, stock)
    after = c, *architecture.realize(c, builder, lambda: True)
    pickup = BAY + "/shelf3"
    route = handoff.travel(after, POINT, pickup, 0.6)
    assert route["collect"]["status"] == "reached"
    assert route["receive"]["status"] == "blocked"
    assert route["receive"]["firstHit"]["obstacle"].startswith(MAIN + "/")
    assert not route["verified"] and "pathM" not in route
    _, selected = handoff.verify_stock(after, stock, pickup)
    result = handoff_transfer.evidence(after, route, pickup, stock, selected, {})
    assert not result["verified"] and result["status"] == "walkUnverified"


@pytest.fixture(scope="module")
def shop():
    if not geometry.detect():
        pytest.skip("Blender required")
    template = floor()
    study = dict(technology="modern", spaces=[], requirements=[])
    rooms = interiors.divide(
        1,
        "J",
        dict(
            level=1,
            north=[
                [
                    "甲",
                    4,
                    "teal",
                    "paired",
                    ["workbench"],
                    [2],
                    "door",
                    ["cut", "none"],
                ],
                ["乙", 4, "maple", "perimeter", ["archive"], [1], "door"],
            ],
            south=[],
        ),
        interiors.space(template.size, "east", 1),
        study,
    )
    c = architecture.Construction(
        template.p, template.size, subdivision={"level1": rooms}
    ).make()
    builder = geometry.BlenderBuilder(geometry.detect())
    return (c, *architecture.realize(c, builder, lambda: True)), builder, study


def simulate(
    shop, verdict=True, recognizable=True, capture=None, *, counter=False, sign=True
):
    built, builder, study = shop
    run = agent()
    run.model.cross_review = True
    if capture:
        run.capture = capture
    reviews = []
    samples = [2, 5]
    rows = [[1, 1, 2, 1, 2, 0], [1, 3, 5, 1, 2, 0]]
    if counter:
        samples.append(6)
        rows.append([1, 4, 6, 1, 1, 0])
    answers = iter(
        [
            dict(kind="proposed", objectQuote="", quotes=[], supportQuote=""),
            dict(samples=samples, point=1, widthM=0.6, reason="实物候选"),
            dict(mode="single", reason="复制单件"),
            dict(places=[1], stance="accept", widthM=0.6, reason="沿用"),
            dict(rows=rows, take=1, reason="分层"),
        ]
    )

    def ask(role, action, guide, data, *args, **kwargs):
        if role == "Q":
            if "parts" in data:
                assert "level1" not in str(data)
                return dict(observed="长方薄片", unknown="功能未明")
            if "tools" in data:
                return dict(tool="level", reason="检查层间贴合")
            if "facts" in data:
                return dict(
                    recognizable=recognizable, supported=True, reason="逐件核对"
                )
        if role == "E":
            if "trial" in data:
                if counter and data["trial"]["revision"]:
                    assert (
                        data["proposal"]["stance"]
                        == data["order"]["stance"]
                        == "counter"
                    )
                    return dict(accept=sign, reason="核对辅区反提")
                return dict(accept=True, reason="回签")
            if "options" in data:
                assert "verdict" in data
                if "choice" in data:
                    if counter:
                        key = next(
                            k for k, v in data["counters"].items() if v["sample"] == 5
                        )
                        return dict(counter=int(key), reason="改领在制件")
                    key = next(iter(data["options"]))
                    return dict(pick=int(key), reason="取另一层顶件")
                return dict(
                    point=3, sample=6 if counter else 5, reason="换接收面和取用件"
                )
        if role == "F":
            assert "transfer" in guide and "原文" in guide
            reviews.append(deepcopy(data))
            return {"pass": verdict, "issues": [] if verdict else ["实物用途不符"]}
        return next(answers)

    run.ask = ask
    flow = SimpleNamespace(run=run, builder=builder)
    rooms = {r["id"]: r for r in sight.inventory(built[0])}
    result, record = handoff.exchange(
        flow,
        SimpleNamespace(id="a"),
        SimpleNamespace(id="b"),
        "甲与乙",
        PAIR,
        rooms,
        built,
        dict(assessment=dict(checks=[])),
        study,
        early=True,
    )
    return result, record, reviews, run.events


@pytest.mark.parametrize(
    "verdict,recognizable", [(True, True), (False, True), (True, False)]
)
def test_joint_reselection_and_independent_veto(shop, verdict, recognizable):
    result, record, reviews, events = simulate(shop, verdict, recognizable)
    assert len(reviews) == 2
    before, after = [r["facts"] for r in reviews]
    assert before["route"]["verified"] and before["transfer"]["status"] == "blocked"
    assert before["transfer"]["firstBlockedSegment"]["obstacle"].startswith(AUX + "/")
    assert before["binding"]["binding"] != after["binding"]["binding"]
    assert before["candidate"] == after["candidate"]
    assert after["sampleScope"]["kind"] == "proposed"
    assert after["transfer"]["verified"] and after["transfer"]["status"] == "clear"
    proof = after["transfer"]
    assert after["instanceView"]["paths"] == [proof["item"]] == [BAY + "/stockUnit4"]
    assert after["instanceView"]["support"] == BAY + "/stockUnit3"
    assert (
        after["referenceView"]["path"]
        == proof["reference"]
        == MAIN + "/workbench1/workpiece2"
    )
    assert (
        after["binding"]["support"]["path"]
        == proof["point"]
        == MAIN + "/workbench2/top1"
    )
    assert proof["objectPathM"][-1] == proof["landingM"]
    assert [p[:2] for p in proof["objectPathM"][4:-3]] == after["route"]["pathM"]
    assert set(after["route"]["crossingsM"]) >= {MAIN, AUX}
    assert after["receiveView"]["surfacePx"] > 100
    assert "cross_proposal" not in [k for k, _ in events]
    assert record["adopted"] is (verdict and recognizable)
    assert (result is shop[0]) is (not record["adopted"])
    if record["adopted"]:
        # The walking path is valid. An image of a different layer is still invalid.
        stock = result[0].subdivision["level1"][1]["shelfStock"]
        _, selected = handoff.verify_stock(result, stock, proof["pickup"])
        with pytest.raises(Invalid, match="取用件"):
            handoff_transfer.evidence(
                result,
                after["route"],
                proof["pickup"],
                stock,
                selected,
                before["instanceView"],
            )
        wrong = deepcopy(stock)
        wrong[BAY]["rows"][1]["source"] = before["transfer"]["reference"]
        with pytest.raises(Invalid, match="尺度或材料"):
            handoff.verify_stock(result, wrong, proof["pickup"])


def test_landing_never_combines_disjoint_clearances():
    boxes = dict(table=[0, 0, 0, 1, 1, 1], bar=[0.4, 0, 1, 0.6, 1, 1.1])
    assert handoff_transfer.landing(boxes, "table", [0.5, 0.3, 0.1], [0.5, -1]) is None
    assert (
        handoff_transfer.landing(boxes, "table", [0.3, 0.5, 0.1], [0.5, -1]) is not None
    )
    with pytest.raises(Invalid):
        handoff_transfer.sweep(boxes, [[0, 0, 0], [1, 1, 0]], "item", [0.1] * 3)


@pytest.mark.parametrize("owner", ["main", "aux"])
def test_either_owner_can_stop_without_approving_another_option(monkeypatch, owner):
    options = {"1": dict(point=3, sample=2)}
    monkeypatch.setattr(handoff_transfer, "alternatives", lambda *_: options)
    replies = [dict(reject="缺少可交接的物件")]
    if owner == "aux":
        replies.insert(0, dict(point=3, sample=2, reason="换到空台"))
    run = agent(*replies)
    facts = dict(
        sampleScope={},
        transfer={},
        route={},
        referenceView={},
        new=dict(blind={}),
        roomCheck={},
        agreement={},
        instanceView={},
    )
    result = handoff_transfer.reassign(
        run,
        SimpleNamespace(id="main"),
        SimpleNamespace(id="aux"),
        "甲与乙",
        None,
        {"3": dict(path=POINT)},
        {},
        {},
        {},
        facts,
        {"pass": False, "issues": ["暂不接收"]},
    )
    assert result is None and run.events[-1][1]["task"] == owner
    assert len(run.calls) == len(replies)


def test_counterproposal_requires_new_main_signature_even_if_f_passes(shop):
    result, record, reviews, _ = simulate(shop, counter=True, sign=False)
    assert len(reviews) == 2
    revision = record["revision"]
    assert revision["main"]["sample"] == 6 and revision["after"]["sample"] == 5
    assert "counter" in revision["aux"] and record["order"] == "counter"
    assert record["transfer"]["verified"] and record["verdict"]["pass"]
    assert not record["agreement"]["accept"] and not record["adopted"]
    assert result is shop[0]
