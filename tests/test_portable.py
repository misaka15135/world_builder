"""Portable-1 integration tests, WIR-C2 ENU metres."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_handoff import AUX, BAY, POINT
from tests.test_handoff import example as original
from wb import (
    access,
    architecture,
    components,
    handoff,
    portable,
    sample_review,
    shelf_stock,
)
from wb.common import Invalid, canonical

PARTS = [
    ["base", 0, "top", 0, 0, 0.18, 0.12, 0.12, "jade"],
    ["lip", 1, "front", 0, 0, 0.07, 0.04, 0.07, "steel"],
    ["cap", 1, "top", 0, 0, 0.08, 0.07, 0.04, "brass"],
]
PICKUP = BAY + "/shelf2"


@pytest.fixture(scope="module")
def example():
    return original.__wrapped__()


def choose(example):
    built, builder, _ = example
    log = []
    stream = iter(
        [
            dict(mode="assemble", site=1, reason="缺少结构"),
            dict(mounts=PARTS, roundParts=[], reason="支承关系"),
            dict(observed="方块", unknown="用途"),
            dict(tool="profile", draft=1, roundParts=[2, 3], reason="改变端部轮廓"),
            dict(observed="搭接", unknown="用途"),
            dict(tool="build", draft=1, reason="试建"),
        ]
    )

    def ask(role, act, guide, data, *args, **kwargs):
        if role == "Q":
            assert "level1" not in str(data) and "base" not in str(data)
            assert len(kwargs["images"]) == 2
        return next(stream)

    run = SimpleNamespace(
        ask=ask,
        model=SimpleNamespace(vision=True),
        active=lambda: True,
        check=lambda: None,
        log=lambda *a, **k: log.append(k),
    )
    model, proof = sample_review.choose(
        SimpleNamespace(run=run, builder=builder),
        SimpleNamespace(id="t1"),
        built,
        dict(intent="教学", plan={}),
        {},
        {},
        POINT,
    )
    assert proof["profiles"] == ["block", "cylinder-Y", "cylinder-Z"]
    assert proof["visible"] == [1, 2, 3]
    assert log[-2]["result"]["build"] == 1
    return model


def order(model):
    return {
        BAY: dict(
            version=shelf_stock.VERSION,
            rows=[
                dict(
                    shelf=2,
                    source=model["sourcePaths"][0],
                    sizeM=model["sizeM"],
                    material="jade",
                    across=2,
                    layers=1,
                    offset=0,
                )
            ],
        )
    }


@pytest.fixture(scope="module")
def pair(example):
    built, builder, _ = example
    c = built[0]
    old = canonical(c.subdivision)
    model = choose(example)
    base = portable.realize_source(c, model)
    stock = order(model)
    kit = portable.copies(model, stock, access.fronts(c))
    trial, diff = handoff.construct(base, AUX, stock, kit=kit)
    assert all(components.within(p, BAY) for p in diff)
    assert canonical(c.subdivision) == old
    return (trial, *architecture.realize(trial, builder, lambda: True)), model, kit


def test_two_orientations_and_leaf_addresses(pair):
    built, model, kit = pair
    measured, selected = portable.verify_pair(built, model, kit, PICKUP)
    assert len(measured) == 2 and len(set(selected)) == 6
    assert model["placements"][0]["front"] == "south"
    assert all(p["front"] == "east" for p in measured)
    assert all(p in built[0].index.nodes for p in selected)
    assert not any("stockUnit" in k for k in built[0].index.paths)
    assert set(selected).isdisjoint(model["sourcePaths"])


def test_query_refuses_rescale_or_stack(pair):
    built, model, kit = pair
    for fields in (
        dict(sizeM=[0.12, 0.12, 0.12]),
        dict(layers=2),
        dict(source="level1/fake"),
    ):
        stock = order(model)
        stock[BAY]["rows"][0].update(fields)
        with pytest.raises(Invalid):
            portable.copies(model, stock, access.fronts(built[0]))
    wrong = deepcopy(kit)
    wrong["placements"][1]["front"] = "north"
    with pytest.raises(Invalid):
        portable.verify_pair(built, model, wrong, PICKUP)


def test_station_uses_exact_instance_not_furniture(pair):
    built, model, kit = pair
    travel = handoff.travel(built, POINT, PICKUP, 0.60)
    assert not travel["verified"]
    _, selected = portable.verify_pair(built, model, kit, PICKUP)
    for role, paths in (("receive", model["sourcePaths"]), ("collect", selected)):
        view = handoff.station(
            SimpleNamespace(), SimpleNamespace(), built, travel, paths, role
        )
        if travel[role]["status"] != "reached":
            assert not view
        else:
            assert "primaryPx" in view
    # Isolate the camera attribution test from walkability in this blocked fixture.
    b = access.geometry(*built[:2])[POINT]
    camera = dict(
        receive=dict(
            status="reached",
            surface=POINT,
            surfaceBoxM=b,
            standingM=[(b[0] + b[3]) / 2, b[1] - 0.5],
        )
    )
    assert (
        handoff.station(
            SimpleNamespace(),
            SimpleNamespace(),
            built,
            camera,
            model["sourcePaths"],
            "receive",
        )["primaryPx"]
        > 0
    )
    with pytest.raises(Invalid):
        handoff.station(
            SimpleNamespace(), SimpleNamespace(), built, camera, selected, "receive"
        )


def test_one_leaf_local_override_and_displaced_support(pair):
    built, model, kit = pair
    c = built[0]
    key = next(portable.addresses(kit))[2][1]

    def apply(change):
        return architecture.Construction(
            c.p,
            c.size,
            c.clearance,
            c.fittings,
            deepcopy(c.subdivision),
            c.motif,
            {key: change},
        ).make()

    repainted = apply(dict(color="wine"))
    assert components.difference(c, repainted) == [key]
    assert all(k in repainted.index.paths for k in model["sourcePaths"])
    with pytest.raises(Invalid):
        apply(dict(moveM=[0, 0, 0.03]))
    with pytest.raises(Invalid):
        apply(dict(scale=[0.97, 1.0, 1.0]))


def test_rejects_curved_support_and_nonexistent_instances(pair):
    _, model, kit = pair
    with pytest.raises(Invalid):
        portable.validate_profiles(model["parts"], [1])
    for values in ([1, 1], [False], [10], ["2"]):
        with pytest.raises(Invalid):
            portable.validate_profiles(model["parts"], values)
    one = deepcopy(kit)
    one["placements"][0]["support"] = []
    with pytest.raises(Invalid):
        list(portable.addresses(one))


def test_feature_check_never_borrows_a_hidden_leaf():
    task = SimpleNamespace(id="t1")
    for ids in ([1], [], [2], [3], [True], [1, 1]):
        run = SimpleNamespace(
            ask=lambda *a, ids=ids: dict(checks=[dict(ids=ids, reason="几何")]),
            log=lambda *a, **kw: None,
        )

        def test(run=run):
            return sample_review.features(
                run, task, ["共享件"], dict(visible=[1]), ["this", "hidden"]
            )

        if ids in ([], [1]) and not any(isinstance(i, bool) for i in ids):
            assert test()[0]["paths"] == (["this"] if ids else [])
        else:
            with pytest.raises(Invalid):
                test()


def test_free_surface_uses_both_axes_and_clearance():
    boxes = {
        "top": [0, 0, 0, 1, 1, 0.8],
        "left": [0, 0, 0.80, 0.6, 1, 1.0],
        "near": [0.6, 0, 0.84, 1, 0.38, 1.2],
    }
    rects = portable.rects(boxes, "top", "east")
    assert len(rects) == 1
    assert rects["1"]["limitM"] == [0.596, 0.376, 0.37]
    assert rects["1"]["centerM"] == [0.8, 0.69, 0.8]
    assert not portable.rects(
        dict(boxes, cover=[0, 0, 0.90, 1, 1, 1.1]), "top", "north"
    )


def test_complex_sample_can_start_empty_but_single_cannot():
    offer = dict(samples=[], point=1, widthM=0.60, reason="需要新提案")
    points = {"1": dict(path=POINT)}
    assert handoff.contract(offer, {}, points, True) == ({}, POINT)
    with pytest.raises(Invalid):
        handoff.contract(offer, {}, points)


def test_scope_repairs_only_invalid_source_quotes():
    answer = dict(
        objectQuote="双舱载具", quotes=["载具", "双舱"], surroundings=["台面上"]
    )
    inputs = iter([dict(answer, surroundings=["桌面"]), answer])
    log = []
    run = SimpleNamespace(
        ask=lambda *args: next(inputs), log=lambda kind, **kw: log.append(kind)
    )
    result = sample_review.scope(
        run, SimpleNamespace(id="t2"), "台面上有双舱载具", dict(link="交接")
    )
    assert result == answer and log == ["sample_scope_invalid", "sample_scope"]
    with pytest.raises(Invalid):
        sample_review.check_scope(dict(answer, quotes=["台面上"]), "台面上有双舱载具")
    sample_review.check_scope(
        dict(objectQuote="", quotes=[], surroundings=["台面上"]), "台面上有双舱载具"
    )


def test_unmapped_check_is_split_and_missing_feature_stays_missing():
    answers = iter(
        [dict(checks=[]), dict(ids=[1], reason="可见"), dict(ids=[], reason="缺失")]
    )
    run = SimpleNamespace(ask=lambda *args: next(answers), log=lambda *a, **kw: None)
    result = sample_review.features(
        run, SimpleNamespace(id="t2"), ["主体", "附件"], dict(visible=[1]), ["a"]
    )
    assert [r["paths"] for r in result] == [["a"], []]


def test_saved_recipe_cannot_drop_or_move_individual_copy(pair):
    built, _, _ = pair
    c = built[0]
    for edit in ("drop", "move", "detach"):
        floors = deepcopy(c.subdivision)
        room = floors["level1"][1]
        if edit == "drop":
            del room["portableKit"]
        elif edit == "move":
            room["portableKit"]["placements"][0]["offsetM"][1] += 0.001
        else:
            room["portableKit"]["placements"].pop()
        with pytest.raises(Invalid):
            architecture.Construction(
                c.p, c.size, c.clearance, c.fittings, floors, c.motif
            ).make()


def test_existing_contact_chain_recovered_from_actual_mesh(example):
    built, builder, _ = example
    boxes = access.geometry(*built[:2])
    spot = portable.rects(boxes, POINT, "south")["1"]
    anchor = portable.anchor(POINT, "south", spot["centerM"], boxes[POINT])
    paths = [
        POINT.rpartition("/")[0] + "/portable1/module" + str(i) for i in range(1, 4)
    ]
    parts = [
        ["plate", 0, 0, 0, 0.18, 0.16, 0.08, "top", 0.04, "iron"],
        ["post", 1, 0, 0, 0.09, 0.09, 0.06, "top", 0.11, "ivory"],
        ["top", 2, 0, 0, 0.06, 0.06, 0.04, "top", 0.16, "steel"],
    ]
    model = portable.package(parts, paths, [anchor])
    source = portable.realize_source(built[0], model)
    actual = (source, *architecture.realize(source, builder, lambda: True))
    choices = portable.clusters(actual, POINT, "south", access.geometry(*actual[:2]))
    copied = next(v for v in choices.values() if v["sourcePaths"] == paths)
    assert copied["sizeM"] == model["sizeM"]
    assert [r[1] for r in copied["parts"]] == [0, 1, 2]
