"""ContentExisting-1. Synthetic decisions, WIR-C2 ENU metres, no service calls."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_content_trials import POINT, ROWS
from tests.test_layout_trials import fixture
from tests.test_mas_content_delivery import relook_proof
from wb import content_existing as ex
from wb import content_trials as t
from wb import geometry
from wb.common import Invalid, canonical, digest


def scene():
    proof = relook_proof()
    paths = [POINT.rpartition("/")[0] + "/part" + str(i) for i in range(1, 4)]
    boxes = {POINT: [0, 0, 0, 2, 1, 1]}
    for i, path in enumerate(paths):
        boxes[path] = [0.25 * i, 0.2, 1, 0.25 * i + 0.1, 0.3, 1.2]
    above = "level1/room1/other/frame"
    boxes[above] = [0.9, 0.4, 2, 1.1, 0.7, 2.2]
    boxes["level1/room2/other/frame"] = boxes[above]
    boxes["level1/room1/other/far"] = [3, 0, 2, 4, 1, 3]
    shots = dict(
        station=[[0, -1, 1.6], [1, 0.5, 1], 86], high=[[1, 1, 2], [1, 0.5, 1], 60]
    )
    for name, v in proof["views"].items():
        v.update(cameraMdeg=shots[name], partPx=[10, 20, 30], supportPx=20)
    base = (SimpleNamespace(cells=[1]), SimpleNamespace(id=proof["assetHash"]))
    del proof["paths"]
    proof.update(
        cellsHash=digest(canonical(base[0].cells)),
        boxM=boxes[POINT],
        touch=paths,
        contactPaths=paths,
        blind=dict(observed="可见三块", unknown="用途不明"),
    )
    return dict(
        task=None,
        base=base,
        point=POINT,
        proof=proof,
        shots=shots,
        scope=dict(
            focus=dict(support=POINT), intent="样件", confirmedDetail="全部要求"
        ),
        sites=t.portable.rects(boxes, POINT, "south"),
        front="south",
        baseline=dict(blind=proof["blind"]),
        boxes=boxes,
        log=lambda *a, **k: None,
    )


def decide(state, *replies):
    responses = iter(replies)

    def ask(role, action, guide, data, task, **kwargs):
        assert role == "E" and data["confirmedDetail"] == "全部要求"
        assert data["aboveOther"] == ["level1/room1/other/frame"]
        item = next(responses)
        return item(data) if callable(item) else item

    return ex.reconsider(run=SimpleNamespace(ask=ask), **state)


def inspect(data):
    return dict(
        site="inspect",
        leaf=data["direct"][2],
        reason="核对补看",
        relookRef=next(iter(data["relookRefs"])),
    )


def test_measure_existing_then_retain_or_reselect_without_mutating_base():
    state = scene()
    before = deepcopy(state["proof"])

    def confirm(data):
        assert data["measurement"]["relook"]["reason"] == "末端是方块"
        assert data["measurement"]["partPx"] == {"station": 30, "high": 30}
        return dict(site="existing", reason="提交独立复核")

    _, site, measurement = decide(state, inspect, confirm)
    assert site is None and measurement["part"] == 3
    _, site, measurement = decide(
        state,
        dict(site="inspect", leaf="level1/room1/other/frame", reason="核对另组"),
        dict(site="1", evidence="用途不明", reason="另补"),
    )
    assert site == state["sites"]["1"]
    assert measurement["gapZM"] == 1 and not measurement["touching"]
    assert measurement["part"] is None and not measurement["partPx"]
    assert state["proof"] == before


@pytest.mark.parametrize(
    "bad",
    [
        "wrong_leaf",
        "stale_ref",
        "repeated",
        "foreign",
        "empty",
        "resized",
        "invented",
        "refer",
        "changed_during",
    ],
)
def test_reject_unbound_evidence_and_implicit_writes(bad):
    state = scene()

    def choose(data):
        if bad == "wrong_leaf":
            return dict(inspect(data), leaf=data["direct"][0])
        if bad == "stale_ref":
            return dict(inspect(data), relookRef="base-old")
        if bad == "repeated":
            return inspect(data)
        if bad == "foreign":
            return dict(site="inspect", leaf="level1/room2/other/frame", reason="跨室")
        if bad == "refer":
            return dict(site="refer", reason="无证据")
        if bad == "changed_during":
            state["base"][0].cells.append(2)
        return dict(
            site="1", evidence="虚构" if bad == "invented" else "可见三块", reason="试"
        )

    if bad == "empty":
        state["sites"] = {}
    if bad == "resized":
        state["sites"]["1"]["limitM"][0] += 1
    with pytest.raises(Invalid):
        decide(state, choose, choose)


@pytest.mark.parametrize(
    "bad", ["asset", "point", "camera", "contact", "relook", "target"]
)
def test_reject_stale_existing_before_any_request(bad):
    state = scene()
    proof = state["proof"]
    if bad == "asset":
        proof["assetHash"] = "old"
    if bad == "point":
        state["scope"]["focus"]["support"] = "other"
    if bad == "camera":
        proof["views"]["high"]["cameraMdeg"] = []
    if bad == "contact":
        proof["contactPaths"] = proof["contactPaths"][::-1]
    if bad == "relook":
        proof["visionSelection"]["candidates"]["side"]["hash"] = "old"
    if bad == "target":
        proof["visionSelection"]["target"] = 1
    with pytest.raises(Invalid):
        decide(state)


def test_existing_then_selected_site_builds_two_meshes_and_keeps_old_objects():
    exe = geometry.detect()
    if not exe:
        pytest.skip("Blender required")
    floors, build = fixture()
    original = deepcopy(floors)
    events = []

    def ask(role, action, guide, data, task=None, **kw):
        if guide == t.SCOPE:
            return dict(
                mode="inspect",
                quote="样件",
                support=POINT,
                content="样件",
                reason="核查",
            )
        if guide == t.PICK:
            return dict(site="existing", reason="先检查原物")
        if guide == t.ANGLE:
            return dict(view="right", reason="侧看")
        if guide == t.BLIND:
            assert role == "Q" and "intent" not in data and "source" not in data
            return dict(observed="模拟看见块体", unknown="顶端不清")
        if guide.startswith(ex.DECIDE):
            assert role == "E" and kw["retry"] is False
            assert data["source"]["support"] == POINT
            assert data["baseline"]["blind"]["unknown"] == "顶端不清"
            return dict(site="6", evidence="顶端不清", reason="模拟独立摆件，不动原物")
        if guide == t.ASSESS:
            assert data["selectedSite"] == next(
                e["sites"]["6"] for e in events if e["stage"] == "site"
            )
            return dict(
                mode="trial",
                reason="模拟试建",
                features=["样件"],
                plans=dict(A="直立", B="前伸"),
            )
        if guide == t.DESIGN:
            assert data["limitM"] == data["selectedSite"]["limitM"]
            rows = deepcopy(ROWS)
            if data["draft"] == "B":
                rows[2][2] = "front"
            return dict(mounts=rows, reason="模拟构造")
        if guide.startswith(t.REFINE):
            return dict(stop="模拟止改")
        assert guide == t.DECIDE and set(data["trials"]) == {"A", "B"}
        return dict(choice="base", reason="模拟拒绝两稿")

    run = SimpleNamespace(
        ask=ask,
        log=lambda name, **kw: events.append(kw),
        check=lambda: None,
        active=lambda: True,
        warnings=[],
    )
    flow = SimpleNamespace(run=run, builder=geometry.BlenderBuilder(exe))
    audit = {}
    assert (
        t.rehearse(flow, SimpleNamespace(id="e"), "样件", "", floors, build, audit)
        is None
    )
    assert [s["key"] for s in events if s["stage"] == "measured"] == [
        "base",
        "A",
        "B",
    ], run.warnings
    for item in events:
        if item["stage"] == "built":
            assert set(item["changes"]) == set(item["kit"]["sourcePaths"])
            assert item["kit"]["placements"][0]["support"] == POINT
    assert events[-1]["stage"] == "declined" and floors == original
    assert audit["handoff"]["delivery"]["status"] == "pending"
