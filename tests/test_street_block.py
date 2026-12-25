"""StreetBlock-1 contracts. WIR-C2, ENU metres, angles in radians."""

from math import pi
from types import SimpleNamespace

import numpy as np
import pytest

from tools.street_views import clip, road_height, surfaces
from wb import architecture, components, geometry, intent
from wb.common import Invalid
from wb.component_edit import preflight
from wb.composition import block, courts
from wb.parametric.kit import World
from wb.scene import SceneCheck


def fixture(axis="x"):
    specs = {
        "houses": dict(
            count=5, size=[9, 9, 7], features={"building": 1}, mount="floor"
        ),
        "shop": dict(count=1, size=[8, 6, 5], features={"building": 1}, mount="floor"),
        "trees": dict(count=4, size=[2, 2, 5], features={"tree": 1}, mount="floor"),
    }
    p = dict(environment="outdoor", aisle=[0, 0, 0], size=[60, 60, 12], fixedSite=False)
    street = dict(
        kind="street",
        axis=axis,
        widthM=6,
        corner=True,
        service=True,
        riseM=4,
        deck="road",
        sides=dict.fromkeys(specs, "both"),
    )
    _, lines, props = block.distribute(street, specs, "")
    lots = []
    for line in lines.values():
        rows = []
        for i, r in enumerate(line):
            row = [
                r["id"],
                "home",
                ["wall", "hedge", "picket"][i],
                ["porch", "bay", "pergola"][i],
                "left",
                3.5,
                "gable",
                3,
                "teal",
                "none",
                "hood",
            ]
            if r["key"] == "shop":
                row[1:4] = ["retail", "open", "none"]
                row[9] = "drums"
            rows.append(row)
        lots.extend(block.decisions(dict(lots=rows), line))
    return p, specs, street, lots, props


@pytest.mark.parametrize("axis", ["x", "y"])
def test_graded_corridors_entrances_and_support(axis):
    case = fixture(axis)
    b, q, poses = block.fit(*case)
    assert all("gatePose" not in row for row in case[3])
    assert b["riseM"] == 0.75 and len(list(block.corridors(b))) == 4
    assert len(poses["trees"]) == 4 and all(poses["trees"])
    w = World("street", q["size"], "sample")
    network = courts.add(w, b, dict(surface="grass"))
    assert network["rearLanesM"] == 4 and network["crossStreet"]
    val = w.scene()
    SceneCheck().run(val)
    meshes = list(surfaces(val))
    for lot in b["lots"]:
        x, y, z, yaw = poses[lot["key"]][lot["index"]]
        assert z == pytest.approx(road_height(meshes, np.array([x, y])))
        direction = np.array([-np.sin(yaw), np.cos(yaw)])
        front = np.array([x, y]) - direction * (lot["sizeM"][1] / 2 + lot["setbackM"])
        assert np.allclose(front, lot["gatePose"][:2])
        assert yaw == (0 if lot["side"] == 1 else pi) + (pi / 2 if axis == "y" else 0)
        assert lot["rearDepthM"] >= 1
        back = np.array([x, y]) + direction * (
            lot["sizeM"][1] / 2 + lot["rearDepthM"] + 2
        )
        assert z == pytest.approx(road_height(meshes, back))
    assert len({r["courtId"] for r in b["lots"]}) == 6


def test_no_silent_resize_overfill_or_wrong_axis():
    p, specs, street, lots, props = fixture()
    assert (
        block.fit(
            dict(p, size=[11, 12, 15], fixedSite=True), specs, street, lots, props
        )
        is None
    )
    assert block.fit(p, specs, street, lots, props * 6) is None
    assert block.distribute({"kind": "free"}, specs, "") is None
    with pytest.raises(Invalid):
        block.distribute(street, specs, "南北向公路")
    b, q, _ = block.fit(
        dict(p, size=[60, 60, 7]), specs, dict(street, riseM=0.22), lots, props
    )
    assert b["riseM"] == 0.125
    assert q["size"][2] >= b["shelves"][-1][2] + 7


def test_dry_sites_only_and_exact_scope():
    p, specs, street, lots, props = fixture()
    run = SimpleNamespace(
        model=SimpleNamespace(street_blocks=True), intent=dict(scope="site")
    )
    assert block.eligible(run, p, {}, specs, "")
    assert not block.eligible(run, p, {}, specs, "不要道路")
    assert not block.eligible(run, p, dict(terrain=dict(waterM=6)), specs, "")
    assert not block.eligible(run, dict(p, aisle=[1, 2, 3]), {}, specs, "")
    assert not block.eligible(run, p, {}, dict(trees=specs["trees"]), "")
    run.intent.update(scope="district")
    assert not block.eligible(run, p, {}, specs, "")
    msg = dict(kind="frontage", quote="三栋楼", count=3)
    assert intent.verify_scope(msg, "一条街有三栋楼") == msg
    for bad in [dict(msg, count=True), dict(msg, count=17), dict(msg, quote="五栋楼")]:
        with pytest.raises(Invalid):
            intent.verify_scope(bad, "一条街有三栋楼")
    assert intent.verify_scope(dict(kind="district"), "全城") is None


def test_reject_foreign_lot_and_bad_equipment():
    lot = fixture()[3][0]
    for key, mode, goods in [
        ("neighbor", "home", "none"),
        (lot["id"], "home", "drums"),
        (lot["id"], "work", "cases"),
    ]:
        with pytest.raises(Invalid):
            block.decisions(
                dict(
                    lots=[
                        [
                            key,
                            mode,
                            "open",
                            "none",
                            "right",
                            3.5,
                            "hip",
                            3,
                            "oak",
                            goods,
                            "none",
                        ]
                    ]
                ),
                [lot],
            )


def recipe():
    return dict(
        sizeM=[9, 9, 7],
        plan=dict(
            levels=2,
            bays=3,
            sides=2,
            door=True,
            windows=True,
            trim="simple",
            roof="flat",
            wall="cream",
            accent="stone",
            floor="oak",
            roofColor="tile",
            stairs="east",
            rooms=[],
        ),
    )


@pytest.mark.skipif(not geometry.detect(), reason="Blender is required")
@pytest.mark.parametrize("roof", ["gable", "crossGable", "lowHip"])
def test_front_and_rear_bvh_and_exact_binding(roof):
    b, _, _ = block.fit(*fixture())
    lot = next(r for r in b["lots"] if r["key"] == "shop")
    original = recipe()
    revised = block.variant(original, dict(lot, roof=roof), dict(name="shop", count=1))
    assert original == recipe() and revised["streetFront"]["goods"] == "none"
    c = components.restore(revised)
    preflight(c)
    asset, _, report = architecture.realize(
        c, geometry.BlenderBuilder(geometry.detect()), lambda: True
    )
    assert report["counts"]["door"] == 2 and not report["blocked"]
    assert len(components.binding(c, asset.mesh)["spans"]) == len(c.cells)
    if roof != "lowHip":
        assert report["tools"].count("ridge") == 1
        ridge = next(r for r in c.cells if r[1] == "ridge")
        assert (ridge[6] < ridge[7]) == (roof == "gable")


def test_occupied_variants_retain_room_contract():
    b, _, _ = block.fit(*fixture())
    lot = next(r for r in b["lots"] if r["key"] == "houses")
    prior = recipe()
    prior["plan"]["rooms"] = ["hall", "bedroom"]
    revised = block.variant(prior, dict(lot, bays=5), dict(name="house", count=5))
    assert revised["plan"]["roof"] == "gable"
    assert revised["plan"]["bays"] == 3
    assert revised["plan"]["rooms"] == prior["plan"]["rooms"]
    level = dict(unique=True, groups={"chair": 1}, spaces=[])
    evidence = dict(interiorLevels={"level1": level})
    block.check_rooms(evidence, evidence)
    with pytest.raises(Invalid):
        block.check_rooms(
            evidence, dict(interiorLevels={"level1": dict(level, groups={})})
        )


def test_near_clip_splits_partial_faces():
    tri = np.array(
        [[[1, 1, 1], [0, 1, 1], [0, 0, -1]], [[0, 0, -2], [0, 2, -2], [1, 0, -1]]],
        float,
    )
    pieces, tint = clip(tri, np.array([[8, 9, 1], [1, 2, 3]]), 0.2)
    assert pieces.shape == (2, 3, 3) and np.all(pieces[:, :, 2] >= 0.199999)
    assert tint.tolist() == [[8, 9, 1], [8, 9, 1]]


@pytest.mark.parametrize("kind", ["broadleaf", "pine", "palm"])
def test_tree_pits_leave_gates_and_stops_clear(kind):
    p, specs, street, lots, props = fixture("y")
    b, q, poses = block.fit(p, specs, dict(street, planting=kind), lots, props)
    assert 0 < len(b["trees"]) <= 6
    for tree in b["trees"]:
        x, y = tree["pose"][:2]
        assert all(np.hypot(x - u, y - v) > 2.4 for u, v, _, _ in poses["trees"])
        assert all(abs(y - r["gatePose"][1]) >= 2.25 for r in b["lots"])
    w = World("street", q["size"], "sample")
    courts.add(w, b, dict(surface="grass"))
    SceneCheck().run(w.scene())


@pytest.mark.parametrize("axis", ["x", "y"])
def test_rear_lane_allocation(axis):
    p, specs, street, lots, extras = fixture(axis)
    for i, lot in enumerate(lots):
        lot["yard"] = "loading" if lot["key"] == "shop" else ("arbor", "drying")[i % 2]
    b, q, _ = block.fit(p, specs, street, lots, extras)
    w = World("rear", q["size"], "sample")
    courts.add(w, b, dict(surface="grass"))
    SceneCheck().run(w.scene())
    for r in b["lots"]:
        assert r["rearDepthM"] >= 3.6
        first = r["sizeM"][1] + r["setbackM"]
        for group in courts.court(r).blocks.values():
            for points, _, _ in group:
                if (
                    points[:, 1].min() > first
                    and points[:, 2].min() < 2.1
                    and points[:, 2].max() > 0.15
                ):
                    assert points[:, 0].min() >= 0.8 or points[:, 0].max() <= -0.8
