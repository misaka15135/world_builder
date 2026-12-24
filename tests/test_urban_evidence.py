"""Cross-check confirmed objects, independent of how real model replies are ordered."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_urban import PLAN
from wb.common import Invalid
from wb.urban import evidence, plan


def test_shoreline_without_river_and_unused_material():
    terrain = dict(
        axis="y",
        waterM=0,
        site=dict(kind="coast", side="low", shorePct=[20] * 9),
    )
    source = dict(plan=dict(size=[100, 50, 10]), settlement=dict(terrain=terrain))
    obj = dict(kind="floor", assetRef="land", materialSlots=["stone", "water"])
    parts = [dict(slot=0, count=60)]
    scene = SimpleNamespace(
        data=dict(objects=[obj]),
        assets={"land": SimpleNamespace(mesh=dict(parts=parts))},
    )
    assert evidence.water_evidence(scene, source)["terrainWaterTriangles"] == 0
    parts.append(dict(slot=1, count=12))
    assert evidence.water_evidence(scene, source) == dict(
        riverWidthM=0, coastalAreaM2=1000, terrainWaterTriangles=4
    )


@pytest.mark.parametrize(
    "edit",
    [
        dict(name="楼"),
        dict(type="lamp"),
        dict(zone="free"),
        dict(finish="glass"),
        dict(size=[21, 20, 48]),
        dict(count=1),
    ],
)
def test_review_cannot_substitute(edit):
    original = dict(PLAN["landmarks"][0], count=2)
    with pytest.raises(Invalid, match="北塔"):
        evidence.preserve(
            [original], [dict(original, **edit), dict(original, name="仓库", count=8)]
        )


def test_optional_fields_counts_and_extras():
    row = PLAN["landmarks"][0]
    reviewed = [dict(row, name="展厅"), deepcopy(row), deepcopy(row)]
    original = dict(row, use="keep", nearby="shop", count=2)
    evidence.preserve([original], reviewed)
    assert all(
        r.get("use") == "keep" and r.get("nearby") == "shop" for r in reviewed[1:]
    )
    with pytest.raises(Invalid):
        evidence.preserve([original, row], reviewed)
    with pytest.raises(Invalid):
        evidence.preserve([original], [dict(row, use="shop", count=2)])


def test_limit_error_is_actionable():
    with pytest.raises(Invalid, match="13行，最多12行"):
        plan.brief(dict(PLAN, landmarks=PLAN["landmarks"] * 13))


def test_verify_counts_sizes_and_squares():
    row = PLAN["landmarks"][0]
    p = dict(
        landmarks=[
            row,
            dict(row, type="sign"),
            dict(row, type="plaza", size=[22, 25, 0.1]),
        ]
    )
    town = dict(plazas=[[1.2, 4, 23.2, 29]], squares=[0])
    obj = dict(
        name=row["name"], kind="item_landmark", transform=dict(scale=list(row["size"]))
    )
    objs = [obj, dict(obj, kind="item_focus_sign"), dict(obj, kind="item_tower")]
    evidence.verify(p, objs, town)
    for items, net in [
        (objs + [obj], town),
        (objs[1:], town),
        (objs, None),
        (objs, dict(town, plazas=[[0, 0, 25, 22]])),
    ]:
        with pytest.raises(Invalid):
            evidence.verify(p, items, net)
    obj["transform"]["scale"][0] += 1
    with pytest.raises(Invalid):
        evidence.verify(p, objs, town)


def test_grouping_retains_instances_and_worst_views():
    rows = [
        dict(
            id=str(i),
            name="公寓",
            size=[10, 10, 12],
            centerM=[i * 15, 60],
            finish="brick" if i else "stone",
            form=["gable"],
        )
        for i in range(64)
    ]
    copy = deepcopy(rows)
    groups = evidence.compact_landmarks(rows)
    assert [a["count"] for a in groups] == [1, 63]
    assert groups[1]["instances"][-1] == ["63", 945, 60] and rows == copy
    view = dict(
        sightlines=[dict(id=i, views=[dict(visible=1 - i / 64)]) for i in range(64)],
        hiddenLandmarks=[63],
    )
    summary = evidence.compact_view(view)
    assert summary["sightlineCount"] == 64 and len(view["sightlines"]) == 64
    assert len(summary["sightlines"]) == 8 and summary["sightlines"][0]["id"] == 63
    assert summary["hiddenLandmarks"] == [63]
