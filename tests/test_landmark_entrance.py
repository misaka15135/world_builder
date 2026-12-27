"""UrbanEntrance-1. WIR ENU metres, pavement projection only."""

import json
from types import SimpleNamespace

from wb.scene import trs
from wb.urban.landmarks import entrance_evidence


def test_entrance_requires_real_jambs_paving_and_road_edge():
    root = dict(id="root", parentId=None, kind="group", transform=trs([0, 0, 0]))
    obj = dict(
        id="building",
        name="图书馆",
        kind="item_landmark",
        parentId="root",
        geometry=dict(architecture=dict(version="Architecture-1")),
        assetRef="building",
        transform=trs([12, 10, 1]),
    )
    ground = dict(
        id="floor",
        kind="floor",
        parentId="root",
        assetRef="floor",
        transform=trs([0, 0, 0]),
    )
    access = dict(
        name=obj["name"],
        road=0,
        thresholdM=[12, 10],
        walkM=[11, 2, 13, 10],
        courtM=[8, 5, 16, 10],
        landingHeightM=1,
    )
    net = dict(
        approaches=[access], roads=[dict(pointsM=[[0, 0], [24, 0]], widthM=4, liftM=0)]
    )
    scene = dict(
        objects=[root, obj, ground],
        rootId="root",
        settings=dict(parametric=dict(relief=net)),
    )
    spans = {
        "structure/facade/south/level1/door1/jamb" + str(i + 1): [3 * i, 3]
        for i in range(2)
    }
    door = dict(
        positions=[-2, 0, 0, -1, 0, 0, -1, 0, 3, 1, 0, 0, 2, 0, 0, 1, 0, 3],
        indices=list(range(6)),
        components=dict(spans=spans),
    )
    terrain = dict(positions=[], indices=[], parts=[])
    for i, (name, a, b) in enumerate(
        [("asphalt", -2, 2), ("limestone", 2, 9.7), ("paving", 9.7, 12)]
    ):
        terrain["positions"].extend([8, a, 1, 16, a, 1, 16, b, 1, 8, b, 1])
        terrain["indices"].extend(4 * i + j for j in (0, 1, 2, 0, 2, 3))
        terrain["parts"].append(dict(first=i * 6, count=6, name=name))
    value = SimpleNamespace(
        data=scene,
        assets={
            "building": SimpleNamespace(mesh=door),
            "floor": SimpleNamespace(mesh=terrain),
        },
    )
    data = entrance_evidence(value, obj)
    assert len(json.dumps(data, ensure_ascii=False)) <= 650
    assert data["centerlineM"] == 8 and data["jambGapM"] == 2
    assert data["landingM"] == [12, 10, 1] and data["curbM"] == [12, 2]
    for part in terrain["parts"]:
        name = part["name"]
        part["name"] = "grass"
        assert entrance_evidence(value, obj) is None
        part["name"] = name
    spans.clear()
    assert entrance_evidence(value, obj) is None
