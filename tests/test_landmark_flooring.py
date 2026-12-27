"""Landmark-1. Ground contact on structural slabs and public finishes. ENU m."""

import pytest

from wb import components, interiors
from wb.common import Invalid
from wb.component_edit import preflight

from .test_landmark_fixtures import recipe


@pytest.mark.parametrize(
    "kits, anchored",
    [
        (dict(desk=3), "desk"),
        (dict(bed=2, locker=1), "bed"),
        (dict(chalkboard=1, desk=3), "desk"),
    ],
)
def test_slab_anchor_in_main_or_secondary_fixtures(kits, anchored):
    spec = recipe(dict(reading=2))
    spec["subdivision"]["level1"] = interiors.divide(
        1,
        "公共空间",
        dict(
            level=1,
            north=[
                ["房间", 5, "oak", "paired", list(kits), list(kits.values()), "door"],
                ["阅览", 5, "oak", "paired", ["reading"], [2], "wide"],
            ],
            south=[],
        ),
        interiors.space(spec["sizeM"], "east", 1),
        dict(technology="modern"),
    )
    for room in spec["subdivision"]["level1"]:
        room["publicBay"] = True
    c = components.restore(spec)
    boxes = preflight(c)
    assert "level1/room1/fittings/pavingStone1" not in boxes
    assert boxes["level1/room2/fittings/pavingStone1"][1][2] == pytest.approx(0.175)
    address = "level1/room1/" + anchored + "1/"
    bottom = min(lo[2] for path, (lo, _) in boxes.items() if path.startswith(address))
    assert bottom == pytest.approx(0.16)
    for path, cell in zip(c.index.paths, c.cells, strict=True):
        if path.startswith(address):
            cell[5] += 0.015
    with pytest.raises(Invalid, match="家具底面须与楼板对齐"):
        preflight(c)
