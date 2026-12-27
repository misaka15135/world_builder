"""SupportFrame-1 and Assembly-2 previews, building ENU and site XYZ in metres."""

from copy import deepcopy

import pytest

from wb import (
    assembly,
    assembly_draft,
    assembly_layout,
    content_evidence,
    geometry_bridge,
    portable,
    sample_tools,
)
from wb.common import Invalid

POINT = "level1/room1/group1/top1"
BOX = [2.0, -3.0, 1.08, 3.0, -2.0, 1.17]
ROWS = [
    ["a", 0, "top", -0.8, 0, 0.025, 0.03, 0.07, "steel"],
    ["b", 0, "top", 0.8, 0, 0.025, 0.03, 0.07, "steel"],
    ["c", 2, "bridge", 1, 0.018, "oak"],
]


def preview(site, mounts=ROWS):
    limit = site["limitM"]
    rows, _ = sample_tools.expand(mounts, limit=limit)
    return assembly_layout.preview(rows, limit, assembly.MATERIALS, site)


@pytest.mark.parametrize("front", portable.WALL)
def test_reselected_rectangle_uses_its_top_and_local_parents(front):
    sites = portable.rects({POINT: BOX}, POINT, front)
    site = dict(sites["1"], wall=portable.WALL[front])
    before = deepcopy(site)
    _, view = preview(site)
    assert site == before and not view["outside"] and not view["overlapsM"]
    a, b, beam = view["boxesM"]
    assert [r["parent"] for r in (a, b, beam)] == [0, 0, 2]
    assert geometry_bridge.external(ROWS) == [3, 2, 1]
    assert a["buildingBoundsM"][2] == b["buildingBoundsM"][2] == BOX[5]
    assert beam["buildingBoundsM"][2::3] == pytest.approx([1.222, 1.24])
    assert beam["localBoundsM"][2::3] == pytest.approx([0.052, 0.07])
    axis = 0 if front in ("north", "south") else 1
    direction = 1 if front in ("south", "east") else -1
    for end, arm in enumerate((a, b)):
        edge = axis + 3 * (end if direction == 1 else 1 - end)
        assert beam["buildingBoundsM"][edge] == arm["buildingBoundsM"][(edge + 3) % 6]
    floor = dict(site, centerM=site["centerM"][:2])
    _, legacy = preview(floor)
    assert legacy["boxesM"][0]["buildingBoundsM"][2] == 0.16


def test_observation_only_site_is_not_a_preview_or_parent():
    site = dict(centerM=[2.5, -2.5, 1.17], limitM=[0.75, 0.45, 0.37], available=False)
    with pytest.raises(Invalid, match="观察位"):
        preview(site)
    rows, _ = sample_tools.expand(ROWS, limit=site["limitM"])
    with pytest.raises(Invalid, match="观察位"):
        assembly_draft.inspect(rows, site, assembly.MATERIALS)
    for parent in (POINT, 2, 9, True):
        invalid = deepcopy(ROWS)
        invalid[1][1] = parent
        with pytest.raises(Invalid):
            preview(dict(site, available=True), invalid)


def test_upper_leaf_excludes_space_even_without_direct_contact():
    boxes = {POINT: BOX}
    original = portable.rects(boxes, POINT, "south")
    boxes["upper"] = [2.3, -3.0, 1.38, 2.7, -2.0, 1.42]
    assert content_evidence.contacts(boxes, POINT) == []
    clipped = portable.rects(boxes, POINT, "south")
    assert len(clipped) == 2 and clipped["1"] != original["1"]
    for site in clipped.values():
        assert site["limitM"] == [0.276, 0.45, 0.37]
        assert abs(site["centerM"][0] - 2.5) >= 0.35 - 1e-6
    boxes["upper"] = [2.0, -3.0, 1.38, 3.0, -2.0, 1.42]
    assert portable.rects(boxes, POINT, "south") == {}
    boxes["upper"][2:] = [1.55, 3.0, -2.0, 1.59]
    assert portable.rects(boxes, POINT, "south") == original


@pytest.mark.parametrize("bad", [[0], [0, 0, True], [0, 0, None], [0, 0, 1, 2]])
def test_invalid_origin_rejected(bad):
    with pytest.raises(Invalid, match="原点"):
        preview(dict(wall="west", centerM=bad, limitM=[0.30, 0.20, 0.37]))
