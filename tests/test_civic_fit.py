"""Placement recovery on preindustrial streets, metres in WIR ENU."""

import random

import pytest
import shapely as sh

from tests.test_civic import brief
from wb.common import Invalid
from wb.urban import civic, site, terraces


@pytest.mark.parametrize("axis,width,depth", [("x", 60, 150), ("y", 150, 60)])
def test_long_landmark_can_displace_a_median_lane(axis, width, depth):
    p = brief(False, False)
    p["size"] = [240, 240, 54]
    p["landmarks"][0].update(name="展厅", size=[width, depth, 20], zone="center")
    t = site.generate(
        dict(kind="plain", axis=axis, river=False, side="low", surface="grass"), p, 17
    )
    ds = [dict(center=[20, 50]), dict(center=[80, 50])]
    r = dict(spokes=6, interval=3, mainM=6, laneM=3, bridges=0)
    _, (net, _, fixed, lots) = civic.prepare(p, ds, t, r)
    [(spec, x, y, _)] = fixed
    assert spec["size"] == [width, depth, 20] and (x, y) == (120, 120)
    footprint = sh.box(x - width / 2, y - depth / 2, x + width / 2, y + depth / 2)
    for lane in net["roads"]:
        assert sh.LineString(lane["pointsM"]).distance(footprint) > lane["widthM"] / 2
    for (x, y, w, d, _), yaw in zip(lots, net["bearingRad"]):
        assert sh.Polygon(terraces.pad(x, y, yaw, w, d)).disjoint(footprint)


def test_allocate_largest_first_and_restore_approved_order():
    p = brief(False, False)
    small = p["landmarks"][0]
    small.update(zone="center", size=[12, 12, 10])
    p["landmarks"].extend(
        [
            dict(small, type="plaza", size=[14, 14, 0.1]),
            dict(small, name="车间", size=[58, 20, 10]),
        ]
    )
    blocks = sh.union_all(
        [
            sh.box(130, 149, 190.01, 171.01),
            sh.box(10, 10, 30, 30),
            sh.box(50, 20, 70, 40),
        ]
    )
    fixed, areas, squares, _ = civic._place_landmarks(
        p, blocks, [], 0, random.Random(1)
    )
    assert [a["name"] for a, *_ in fixed] == ["教堂", "车间"]
    assert squares == [1] and areas[1].area == pytest.approx(14 * 14)
    assert areas[2].bounds[0] >= 130 and all(blocks.covers(a) for a in areas)


def test_optional_forecourt_released_but_road_hole_never_occupied():
    p = brief(False, False)
    p["landmarks"][0].update(zone="west", size=[14, 14, 10], count=2)
    free = sh.box(82, 144, 118, 176)
    fixed, areas, *_ = civic._place_landmarks(p, free, [], 0, random.Random(1))
    assert len(fixed) == 2 and areas[0].distance(areas[1]) >= 2
    p["landmarks"][0].update(size=[30, 28, 10], count=1)
    with pytest.raises(Invalid, match="道路间距"):
        civic._place_landmarks(
            p, free.difference(sh.box(98, 158, 102, 162)), [], 0, random.Random(1)
        )
