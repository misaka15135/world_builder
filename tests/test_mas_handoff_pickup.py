"""PickupReview-1. Real Portable-1 mesh; scripted owner, Q and walk input, ENU m."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests import test_portable as fixture
from wb import access, handoff, portable
from wb import handoff_pickup as pickup
from wb.common import Invalid, canonical, digest
from wb.tasks import Scheduler

example = fixture.example
pair = fixture.pair
TEXT = "从架上取下带顶盖的样件，送到另一室的桌面。"


def walk_input(text, built, source, target, stands, length):
    """Interface fixture only. Never infer a real walk from the endpoint test."""
    c, a = built[:2]
    boxes = access.geometry(c, a)
    frames = access.fronts(c)
    version = "LayoutTransfer-1"
    key = digest(
        canonical(
            [version, text, a.id, c.index.paths, c.cells, c.subdivision["level1"]]
        )
    )[:16]
    return dict(
        version=version,
        localENU="m",
        assetHash=a.id,
        cellsHash=digest(canonical(c.cells)),
        walkingVerified=True,
        activityVerified=False,
        lengthM=length,
        pathM=deepcopy(stands),  # Interface stand-ins, not a measured route.
        request=dict(
            sourceRef=key,
            start=source,
            end=target,
            widthM=0.75,
            basis="quoted",
            quote=text,
        ),
        ends=[
            dict(
                surface=p,
                surfaceBoxM=boxes[p],
                room=p.rsplit("/", 2)[0],
                front=frames[p.rpartition("/")[0]],
                standingM=pos,
                status="reached",
            )
            for p, pos in zip((source, target), stands)
        ],
    )


@pytest.fixture
def bound(pair, monkeypatch):
    built, model, kit = pair
    monkeypatch.setattr(
        handoff, "travel", lambda *a, **kw: pytest.fail("unexpected walk measurement")
    )
    walk = walk_input(
        TEXT, built, fixture.PICKUP, fixture.POINT, [[1.3, 3.6], [-5.5, 2.6]], 1.0
    )
    root, _, paths = list(portable.addresses(kit))[1]
    return built, walk, model, root, paths


def run_case(
    built,
    walk,
    target,
    *,
    missing=False,
    mode="submit",
    text=TEXT,
    previous=None,
    body_id=1,
):
    run = Scheduler(SimpleNamespace(vision=True), {})
    owner = run.delegate(None, "原责任人", {"item"}, "offline")
    calls = []
    original = canonical([built[0].cells, built[0].subdivision, walk])

    def ask(role, action, guide, data, task=None, **kw):
        calls.append((role, deepcopy(data)))
        if role == "E":
            assert task is owner
            if "evidence" in data:
                return dict(mode=mode, reason="复核取送条件")
            return dict(
                mode="select",
                root=target,
                quotes=["样件", "顶盖"],
                reason="核对第二个实例",
            )
        assert role == "Q" and task is None
        if "quotes" in data:
            return dict(
                checks=[
                    dict(ids=[body_id], reason="主体"),
                    dict(ids=[] if missing else [3], reason="上部"),
                ]
            )
        assert "level1" not in str(data) and text not in str(data)
        return dict(observed="上方有盖的组合件", unknown="质量未知")

    run.ask = ask
    result = pickup.inspect(run, owner, text, built, walk, previous=previous)
    assert original == canonical([built[0].cells, built[0].subdivision, walk])
    assert not owner.delegated and len(run.tasks) == 1
    assert not result["activityVerified"] and not result["carryVerified"]
    review = access.decision_input(dict(transfer=walk, pickup=result))
    assert review["transfer"] == walk and review["pickup"] == result
    return result, calls


def test_complete_second_instance_and_endpoint_probes_go_to_owner(bound):
    built, walk, model, root, paths = bound
    record, calls = run_case(built, walk, root)
    assert record["status"] == "submit", record["gaps"]
    assert [r for r, _ in calls] == ["E", "Q", "Q", "E"]
    returned = calls[-1][1]["evidence"]
    assert returned["item"]["paths"] == paths
    assert returned["item"]["sourcePaths"] == model["sourcePaths"]
    assert returned["item"]["roots"] == paths[:1]
    assert returned["features"][1]["paths"] == paths[2:]
    assert returned["start"] == fixture.PICKUP and returned["end"] == fixture.POINT
    check = returned["clearance"]
    assert check["pickupClear"] and check["placementClear"]
    assert check["boxM"][2] == 0.77 and check["landingM"][2] == pytest.approx(1.08)


def test_no_room_furniture_attachment_or_other_copy_as_substitute(bound):
    built, walk, model, root, paths = bound
    for target in (
        fixture.BAY,
        fixture.PICKUP,
        paths[1],
        model["sourcePaths"][0],
        root.rsplit("/", 1)[0],
    ):
        record, calls = run_case(built, walk, target)
        assert record["status"] == "reject" and record["gaps"]
        assert [r for r, _ in calls] == ["E", "E"]
        assert calls[-1][1]["evidence"]["selection"]["root"] == target


@pytest.mark.parametrize(
    "mode,expected", [("requestChange", "requestChange"), ("submit", "reject")]
)
def test_missing_independent_feature_stays_open(bound, mode, expected):
    built, walk, _, root, _ = bound
    record, calls = run_case(built, walk, root, missing=True, mode=mode)
    assert record["status"] == expected and "顶盖" in calls[-1][1]["evidence"]["gaps"]


def test_parent_and_walk_binding_cannot_drift(bound):
    built, walk, _, root, paths = bound
    for key in ("assetHash", "cellsHash"):
        record, calls = run_case(built, dict(walk, **{key: "stale"}), root)
        assert not calls and not record["walkingVerified"]
    bad = deepcopy(walk)
    bad["request"]["end"] = fixture.PICKUP
    assert not run_case(built, bad, root)[1]
    assert not run_case(built, dict(walk, pathM=list(reversed(walk["pathM"]))), root)[1]
    c = deepcopy(built[0])
    c.index.nodes[paths[1]]["parentId"] = fixture.BAY
    with pytest.raises(Invalid, match="父组"):
        pickup.whole(
            (c, *built[1:]),
            root,
            dict(pickup.instances(c, fixture.PICKUP))[root],
            access.geometry(*built[:2]),
        )


def test_prior_uncertainty_and_accessory_only_do_not_authorize_delivery(bound):
    built, walk, _, root, _ = bound
    prior = dict(
        assetHash=built[1].id,
        choice=dict(path=fixture.BAY, quote=TEXT),
        verdict=dict(status="uncertain", reason="只见局部"),
    )
    record, calls = run_case(built, walk, root, previous=prior)
    assert (
        record["status"] == "reject"
        and calls[-1][1]["evidence"]["priorCheck"]["verdict"] == prior["verdict"]
    )
    assert record["walkingVerified"] and len(calls) == 2
    record, calls = run_case(built, walk, root, body_id=3)
    assert record["status"] == "reject" and "附属" in record["gaps"][0]


def test_bad_observation_reference_returns_gap_to_owner(bound):
    built, walk, _, root, _ = bound
    record, calls = run_case(built, walk, root, body_id=99, mode="requestChange")
    assert record["status"] == "requestChange" and "features" not in record
    assert calls[-1][0] == "E" and "可见实物" in calls[-1][1]["evidence"]["gaps"][0]


def test_cannot_lift_or_place_even_if_walking_is_clear(bound):
    built, walk, _, _, paths = bound
    start, end = walk["ends"]
    boxes = access.geometry(*built[:2])
    boxes["above"] = [0.6, 3.55, 0.93, 0.8, 3.77, 1.0]
    report = pickup.clearance(boxes, paths, start, end)
    assert not report["pickupClear"] and report["pickupBlocked"]["obstacle"] == "above"
    del boxes["above"]
    boxes["covered"] = [-7.07, 3.05, 1.0, -3.95, 3.91, 1.25]
    report = pickup.clearance(boxes, paths, start, end)
    assert (
        report["pickupClear"]
        and not report["placementClear"]
        and not report["landingM"]
    )
