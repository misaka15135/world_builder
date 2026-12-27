"""LandmarkMassing-1. Plate edges, court clearance and measured entrances, ENU m."""

import numpy as np
import pytest

from tests.test_architecture import BASE
from wb import components, landmark_skin
from wb.architecture import Construction, realize
from wb.component_edit import preflight
from wb.geometry import BlenderBuilder, detect


def construction(style, strategy, *, size=None, extra=3.6, court=None, roof="flat"):
    size = size or [64, 52, 22.48]
    light = ["open", "normal", "private", "controlled"]
    mass = landmark_skin.massing(size, 4, style, light, strategy=strategy)
    if extra:
        mass["extraRoofM"] = extra
    if court:
        mass.update(courtM=court, loopM=2.75, circulation="atrium")
    plan = dict(BASE, levels=4, bays=7, sides=6, roof=roof, rooms=["empty"] * 4)
    return Construction(
        plan,
        size,
        clearance=0.05,
        landmark_facade=style,
        landmark_daylight=light,
        landmark_massing=mass,
    ).make()


@pytest.mark.parametrize(
    "style,strategy",
    [
        ("glass", "podium"),
        ("terrace", "cascade"),
        ("civic", "pavilion"),
        ("frame", "cascade"),
        ("brick", "courtyard"),
        ("arcade", "podium"),
    ],
)
def test_actual_walls_slab_edges_and_terraces_agree(style, strategy):
    c = construction(style, strategy)
    boxes = preflight(c)
    extent = np.ptp(np.array(list(boxes.values())), axis=(0, 1))
    np.testing.assert_allclose(extent, c.size, atol=3e-6, rtol=0)
    offsets = c.landmark_massing["insetsM"]
    assert max(map(max, offsets)) <= c.size[1] * 0.205
    assert offsets[-1] != offsets[0]
    for level, (south, north) in enumerate(offsets, 1):
        slabs = [b for key, b in boxes.items() if key.startswith(f"level{level}/slab")]
        assert min(b[0][1] for b in slabs) == pytest.approx(-c.y + south)
        assert max(b[1][1] for b in slabs) == pytest.approx(c.y - north)
        for side, inset, sign in (("south", south, -1), ("north", north, 1)):
            prefix = f"structure/facade/{side}/level{level}/"
            window = boxes[prefix + "window1/jamb1"]
            assert window[0 if sign < 0 else 1][1] == pytest.approx(
                sign * (c.d - inset)
            )
            previous = offsets[level - 2][int(sign > 0)]
            if level > 1 and inset > previous:
                lo, hi = boxes[prefix + "terrace/slab1"]
                assert hi[1] - lo[1] == pytest.approx(inset - previous + 0.26)
                assert lo[2] == pytest.approx((level - 1) * c.pitch)
                assert any(key.startswith(prefix + "terrace/foliage") for key in boxes)
    heights = {
        round(hi[2], 3)
        for key, (_, hi) in boxes.items()
        if key.startswith("structure/roof/beam")
    }
    assert len(heights) >= 3 and max(heights) == pytest.approx(c.size[2])


def test_forecourt_paving_reaches_floor_at_actual_recessed_entry():
    c = construction("frame", "cascade", extra=0)
    bounds = preflight(c)
    door = "structure/facade/south/level1/door1/"
    left, right = bounds[door + "jamb1"], bounds[door + "jamb2"]
    assert left[1][0] < 0 < right[0][0]
    for lo, _ in (left, right):
        assert abs(lo[1] + c.size[1] / 2) < 0.6 and lo[2] == pytest.approx(0)
    low, high = bounds[door + "threshold1"], bounds[door + "threshold2"]
    floor = bounds["level1/slab1"]
    assert low[0][1] == pytest.approx(-c.size[1] / 2)
    assert low[1][1] == pytest.approx(high[0][1])
    assert high[1][1] == pytest.approx(floor[0][1])
    assert high[1][2] == pytest.approx(floor[1][2])


def test_replay_recreates_editable_edge_and_preserves_middle_light_well():
    c = construction("brick", "courtyard", court=[18, 9], roof="parapet")
    recipe = dict(
        plan=c.p,
        sizeM=c.size,
        clearanceM=c.clearance,
        landmarkFacade=c.landmark_facade,
        landmarkDaylight=c.landmark_daylight,
        landmarkMassing=c.landmark_massing,
    )
    copy = components.restore(recipe)
    assert copy.cells == c.cells and copy.index.paths == c.index.paths
    bounds = preflight(copy)
    # Check the real opening, accounting for offset roof and centred atrium.
    for path, (lo, hi) in bounds.items():
        if path.startswith("structure/roof/cornice") or path.startswith("level3/slab"):
            assert hi[0] <= -9 or lo[0] >= 9 or hi[1] <= -4.5 or lo[1] >= 4.5
    plant = next(p for p in bounds if "/terrace/foliage" in p)
    edited = components.restore(dict(recipe, overrides={plant: dict(color="jade")}))
    assert components.difference(c, edited) == [plant]


@pytest.mark.skipif(not detect(), reason="Local Blender unavailable")
def test_blender_stepped_shell_and_atrium_have_clear_openings():
    c = construction("glass", "podium", size=[94, 72, 25.88], court=[22, 11])
    asset, _, report = realize(c, BlenderBuilder(detect()), lambda: True)
    assert report["overlaps"] == report["blocked"] == 0
    assert report["probes"] == len(c.rays)
    assert len(components.binding(c, asset.mesh)["spans"]) == len(c.cells)
