"""SectionProof-1. Factual evidence from WIR geometry only, local ENU metres."""

from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

from wb import components
from wb.architecture import realize
from wb.common import canonical
from wb.geometry import Asset, BlenderBuilder, detect
from wb.section_proof import _plate, section_proof

from .test_landmark_atrium import build


def measure(asset, **mass):
    value = SimpleNamespace(assets={asset.id: asset})
    obj = dict(
        assetRef=asset.id, geometry=dict(architecture=dict(landmarkMassing=mass))
    )
    return section_proof(value, obj)


@pytest.fixture(scope="module")
def final():
    blender = detect()
    if not blender:
        pytest.skip("requires Blender")
    c = build(23, 10, 4.2)
    asset, _, _ = realize(c, BlenderBuilder(blender), lambda: True)
    return components.attach(c, asset)


def shifted(asset, path, delta):
    mesh = deepcopy(asset.mesh)
    vertices = np.reshape(mesh["positions"], (-1, 3))
    start, count = mesh["components"]["spans"][path]
    vertices[np.unique(mesh["indices"][start : start + count])] += delta
    mesh["positions"] = vertices.ravel().tolist()
    return Asset(mesh, asset.tool, asset.parameters)


def test_ignore_conflicting_recipe_when_measuring_finished_storeys(final):
    proof = measure(final, courtM=[4, 6], circulation="gallery")
    assert len(canonical(proof)) < 1100
    assert "1F地坪承接中庭" in proof["atrium"] and "2F至4F" in proof["atrium"]
    assert proof["upDown"] == {"1F-2F": [1, 1], "2F-3F": [1, 1], "3F-4F": [1, 1]}
    floors = [
        dict(zip(proof["columns"], v, strict=True)) for v in proof["levels"].values()
    ]
    assert [f["toNext"] for f in floors] == [2, 2, 2, 0]
    assert [f["headM"] for f in floors] == [4.04, 4.04, 4.04, None]
    assert [f["guardM"] for f in floors] == [0, 60.56, 60.56, 63.28]
    assert floors[0]["mainM2"] == 29 * 16
    for f in floors[1:]:
        assert (f["voidX"], f["voidY"]) == (23, 10)
        assert f["mainM2"] == 29 * 16 - 23 * 10
        assert f["sideM2"] == 0


def test_an_interrupted_tread_does_not_count_as_a_through_flight(final):
    asset = shifted(final, "level1/atrium/escalatorUp/stepPlate2", [0, 0.18, 0])
    proof = measure(asset, circulation="escalators")
    assert [v[-2] for v in proof["levels"].values()] == [1, 2, 2, 0]
    assert proof["upDown"]["1F-2F"] == [0, 1]


def test_atrium_requires_the_ground_plate_and_a_clear_common_opening(final):
    lifted = shifted(final, "level1/slab1", [5, 0, 0])
    assert "atrium" not in measure(lifted, courtM=[23, 10])
    mesh = final.mesh
    path = "level2/atrium/guards/guardPier2"
    i, n = mesh["components"]["spans"][path]
    vertices = np.reshape(mesh["positions"], (-1, 3))[mesh["indices"][i : i + n]]
    x, y, _ = (vertices.min(0) + vertices.max(0)) / 2
    blocked = shifted(final, path, [-x, -y, 0])
    assert "atrium" not in measure(blocked, courtM=[23, 10])


@pytest.mark.parametrize("ends,expected", [(1, [0, 1]), (2, [0, 2])])
def test_direction_tracks_arrow_geometry_instead_of_lane_name(final, ends, expected):
    mesh = deepcopy(final.mesh)
    points = np.reshape(mesh["positions"], (-1, 3))
    for landing in range(ends):
        ids = []
        for number in range(1 + 4 * landing, 5 + 4 * landing):
            path = f"level1/atrium/escalatorUp/directionMark{number}"
            i, n = mesh["components"]["spans"][path]
            ids.extend(mesh["indices"][i : i + n])
        ids = np.unique(ids)
        x = points[ids, 0]
        points[ids, 0] = x.min() + x.max() - x
    mesh["positions"] = points.ravel().tolist()
    proof = measure(Asset(mesh, final.tool, {}), circulation="escalators")
    assert proof["upDown"]["1F-2F"] == expected
    assert proof["levels"]["1F"][-2] == 2


def test_low_overhead_geometry_reduces_measured_clearance(final):
    mesh = final.mesh
    vertices = np.reshape(mesh["positions"], (-1, 3))

    def bounds(path):
        start, count = mesh["components"]["spans"][path]
        v = vertices[mesh["indices"][start : start + count]]
        return v.min(0), v.max(0)

    src = "level2/atrium/guards/guardPier2"
    a, b = bounds(src)
    l, r = bounds("level1/atrium/escalatorUp/stepPlate10")
    delta = (l + r - a - b) / 2
    delta[2] = r[2] + 1.4 - a[2]
    proof = measure(shifted(final, src, delta), circulation="escalators")
    assert proof["levels"]["1F"][-1] == 1.4
    assert proof["levels"]["2F"][-3] < 60.56


def test_absent_or_stale_bindings_do_not_supply_evidence(final):
    assert measure(final) is None
    mesh = deepcopy(final.mesh)
    mesh["components"]["spans"].pop("level1/slab1")
    assert measure(Asset(mesh, final.tool, {}), courtM=[23, 10]) is None


def test_separate_the_structural_plate_from_edge_strips_and_stair_landings():
    slabs = [[-8, -5, 4, 8, 7, 4.16], [-10, -5, 4, -9.95, 7, 4.16]]
    landings = [
        [-9.95, -5, 4, -8, -2, 4.16],
        [-9.95, 1, 4, -8, 7, 4.16],
        [-9.95, -5, 8, -8, 7, 8.16],
    ]
    z, plate, hole, sides = _plate(slabs, landings)
    assert z == 4.16 and hole is None
    assert plate.bounds == (-8, -5, 8, 7)
    assert plate.area == 16 * 12
    assert sides == pytest.approx(1.95 * 9 + 0.05 * 12)


@pytest.mark.skipif(not detect(), reason="requires Blender")
def test_small_unpowered_atrium_keeps_a_complete_perimeter():
    c = build(12, 6, 3.2, levels=3, escalators=False)
    asset, _, report = realize(c, BlenderBuilder(detect()), lambda: True)
    assert report["blocked"] == report["overlaps"] == 0
    proof = measure(components.attach(c, asset), circulation="escalators")
    assert proof["levels"]["2F"][-5:] == [12, 6, 36, 0, None]
    assert "upDown" not in proof and "atrium" in proof


def test_structural_requests_need_measured_proof_and_a_bare_noun(final):
    from wb.furniture_brief import verified_section

    facts = measure(final, circulation="escalators")
    assert verified_section("通高中庭", facts)
    assert verified_section("上下行自动扶梯", facts)
    assert not verified_section("上下行自动扶梯", None)
    assert not verified_section("通高中庭", dict(facts, atrium=None))
    assert not verified_section("双向扶梯", dict(facts, upDown={"1F-2F": [1, 1]}))
    assert not verified_section(
        "双向扶梯", dict(facts, upDown={k: [0, 2] for k in facts["upDown"]})
    )
    for quote in (
        "扶梯靠墙",
        "在东边增加自动扶梯",
        "中庭宽40米",
        "不要中庭",
        "中央书桌",
    ):
        assert not verified_section(quote, facts)
