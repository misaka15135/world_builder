"""Interior-1 geometry, planning, recovery and compatibility checks."""

from copy import deepcopy

import pytest

from tests.test_architecture import BASE
from wb import components, interiors, venue_fixtures
from wb.architecture import realize
from wb.common import Invalid
from wb.component_edit import preflight
from wb.composition.flow import propose
from wb.geometry import BlenderBuilder, detect
from wb.tasks import Scheduler

SIZE = [26, 26, 58]


def test_scope():
    before = dict(BASE, levels=16)
    assert interiors.requested(
        "据实际空间，设计标志性外立面，添加内部，自行设计", before, SIZE, existing=True
    )
    current = dict(before, rooms=["bedroom"] * 16)
    assert interiors.requested("按实际空间逐层设计内部", current, SIZE, existing=True)
    for edit in ("修改第3层的房间", "整栋外墙改色，保留内部", "只改室内的台灯"):
        assert not interiors.requested(edit, current, SIZE, existing=True)


def test_isolate_duplicate_floor_and_reject_renamed_layout():
    class Planner:
        ready = True

        def request(self, role, action, guide, ctx, rec):
            assert role == "E"
            if action == "propose":
                assert ctx["replaceLevels"] == [3]
                return dict(replacements=[dict(name="国际路演", theme="hall")])
            assert ctx["usableM2"] > 450 and ctx["stairs"] == "west"
            return dict(
                purpose="城市展馆",
                floors=[
                    dict(name=name, theme="hall")
                    for name in ("接待", "展览1区", "展览2区")
                ],
            )

    run = Scheduler(Planner(), {})
    task = run.delegate(None, "展馆", ["exhibit"], "site")
    program = interiors.programme(
        run,
        propose,
        task,
        "自主设计",
        dict(size=SIZE, name="展馆"),
        dict(levels=3, stairs="west"),
        4,
    )
    assert [f["name"] for f in program["floors"]] == ["接待", "展览1区", "国际路演"]
    assert len(run.calls) == 2
    entry = ["汇报厅", 2, "oak", "axial", ["stage", "meeting"]]
    spec = dict(level=2, north=[entry], south=[entry])
    rooms = interiors.divide(2, "展厅", spec, program["regionM"])
    assert rooms[0]["boundsM"][1] - rooms[1]["boundsM"][3] == pytest.approx(1.8)
    different = deepcopy(rooms)
    different[0].update(name="培训", color="teal")
    assert interiors.signature(rooms) == interiors.signature(different)
    with pytest.raises(Invalid):
        interiors.divide(1, "入口", dict(spec, level=1), program["regionM"])
    with pytest.raises(Invalid):
        interiors.divide(
            2, "无家具", dict(spec, north=[[*entry[:4], []]]), program["regionM"]
        )


def all_kits():
    size = [26, 26, 24]
    p = dict(BASE, levels=5, rooms=["hall"] * 5, roof="flat")
    subs = {}
    for j in range(5):
        entries = [
            [k, 3, "walnut", "offset", [k]]
            for k in list(interiors.KITS)[j * 3 : j * 3 + 3]
        ]
        spec = dict(
            level=j + 1,
            north=entries if not j else entries[:2],
            south=[] if not j else entries[2:],
        )
        subs[f"level{j + 1}"] = interiors.divide(
            j + 1, "用途" + str(j), spec, interiors.space(size, "east")
        )
    return dict(
        plan=p, sizeM=size, subdivision=subs, repeatLimits={key: 2 for key in subs}
    )


def test_furniture_groups_and_rebuild():
    recipe = all_kits()
    c = components.restore(recipe)
    preflight(c)
    assert c.counts["rooms"] == 15 and c.counts["furnitureGroups"] == 30
    assert c.cells == components.restore(deepcopy(recipe)).cells
    measured = interiors.audit(c)
    assert all(row["unique"] for row in measured.values())
    assert {
        k for row in measured.values() for k in row["groups"]
    } == interiors.KITS.keys() - {
        *venue_fixtures.KITS,
        "reading",
        "divider",
        "workbench",
        "pair",
        "washroom",
        "floorLamp",
        "checkout",
        "coffeeBar",
    }  # Interior-1 fixtures
    assert c.index.nodes["level1"]["name"].endswith("用途0")
    recipe["subdivision"]["level3"] = deepcopy(recipe["subdivision"]["level2"])
    for r in recipe["subdivision"]["level3"]:
        r.update(
            id=r["id"].replace("level2", "level3"), color="ivory", purpose="另一用途"
        )
    assert not interiors.audit(components.restore(recipe))["level3"]["unique"]


@pytest.mark.skipif(not detect(), reason="requires Blender")
def test_interior_blender_binding():
    c = components.restore(all_kits())
    asset, _, e = realize(c, BlenderBuilder(detect()), lambda: True)
    assert not e["blocked"] and not e["overlaps"] and len(e["interiorLevels"]) == 5
    tree = components.binding(c, asset.mesh)
    components.validate(tree, len(asset.mesh["indices"]))


def test_binding_rounding_at_bucket_boundary():
    from types import SimpleNamespace

    c = SimpleNamespace(
        cells=[
            [
                "level3",
                "stem",
                "bronze",
                5.55,
                -4.50275,
                8.405,
                0.05,
                0.05,
                0.30,
                0.008333,
                1,
            ]
        ],
        index=SimpleNamespace(paths=["level3/lamp/stem"], nodes={}),
    )
    mesh = dict(
        positions=[5.525, -4.52775, 8.255, 5.575, -4.47775, 8.555],
        indices=[0, 1] * 66,
        parts=[dict(name="level3/bronze", first=0, count=132)],
    )
    assert components.binding(c, mesh)["spans"] == {"level3/lamp/stem": [0, 132]}
    mesh["positions"][0] -= 0.002
    with pytest.raises(Invalid, match="网格与配方不匹配"):
        components.binding(c, mesh)


def test_large_hall_reuses_spare_budget():
    from wb.architecture import CellBudgetExceeded

    recipe = all_kits()
    recipe["subdivision"]["level1"] = interiors.divide(
        1,
        "大堂",
        dict(
            level=1,
            north=[["大堂", 1, "oak", "axial", ["lounge", "reception"]]],
            south=[],
        ),
        interiors.space(recipe["sizeM"], "east"),
    )
    run = Scheduler(None, {})
    initial = components.restore(recipe)
    final = interiors.redistribute(
        lambda limits: components.restore(dict(recipe, repeatLimits=limits)),
        initial,
        recipe["subdivision"],
        recipe["repeatLimits"],
        run,
        CellBudgetExceeded,
    )
    assert run.events[0]["level"] == "level1"
    assert run.events[0]["before"] < run.events[0]["after"]
    assert len(initial.cells) < len(final.cells) <= final.cell_limit
    assert components.restore(recipe).cells == final.cells
