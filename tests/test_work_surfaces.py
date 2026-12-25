"""BenchProcess-2, static WIR-C2 solids in local ENU metres."""

from copy import deepcopy

import pytest

from tests.test_furniture_brief import need, setup
from wb import components, furniture_brief, interiors, work_surfaces
from wb.common import Invalid
from wb.component_edit import preflight


@pytest.mark.parametrize("process", work_surfaces.PROCESSES)
@pytest.mark.parametrize("anchor", ["entrance", "east", "north", "south", "west"])
def test_mounted_process_fits_and_reopens(process, anchor):
    row = dict(need("workbench", anchor, count=2), mount=process, detail="台上材料")
    recipe = setup([row])
    c = components.restore(recipe)
    preflight(c)
    assert c.cells == components.restore(deepcopy(recipe)).cells
    check = furniture_brief.measure(c, [row])[0]
    assert check["detail"] == row["detail"]
    assert check["passed"] and len(check["matched"]) == 2
    probe = {"draft": "pencil", "plane": "planeGrip"}.get(process, "toolGrip")
    grip = next(v for v in c.cells if v[1] == probe)
    grip[5] += 0.1
    assert not furniture_brief.measure(c, [row])[0]["passed"]
    grip[5] -= 0.1
    grip[3] += 3
    assert not furniture_brief.measure(c, [row])[0]["passed"]
    grip[3] -= 3
    assert furniture_brief.measure(c, [row])[0]["passed"]
    for cell in c.cells:
        if cell[1] == "workpiece":
            cell[1] = "panel"
    assert not furniture_brief.measure(c, [row])[0]["passed"]


def test_different_processes_and_unoccupied_bench():
    recipe = setup([])
    row = [
        "工房",
        1,
        "oak",
        "paired",
        ["workbench"],
        [4],
        "wide",
        ["cut", "paint", "join", "none"],
    ]
    rooms = interiors.divide(
        1,
        "工房",
        dict(level=1, north=[row], south=[]),
        interiors.space(recipe["sizeM"], "east", 2),
        recipe["interiorStudy"],
    )
    rooms[0].update(compactBench=True, shortTop=True)
    recipe["subdivision"]["level1"] = rooms
    c = components.restore(recipe)
    preflight(c)
    assert [
        u.get("mount") for u in furniture_brief.units(c) if u["kit"] == "workbench"
    ] == ["cut", "paint", "join", None]


def test_workbench_detail_must_be_quoted_and_cannot_add_another_table():
    text = "工房设两张操作台，台面上摊着画纸和画笔。"
    bench = dict(
        noun="操作台",
        clause=1,
        kit="workbench",
        count=2,
        level=1,
        exact=True,
        room="工房",
        anchor="any",
    )
    named = dict(bench, mount="paint", detail="台面上摊着画纸和画笔")

    def read(items):
        def propose(run, role, action, guide, ctx, check, task, **opts):
            assert "paint" in ctx["benchProcesses"]
            return check(dict(items=deepcopy(items), unsupported=[]))

        return furniture_brief.extract(
            None, propose, None, text, "工房", ["工房"], interiors.KITS
        )[0]

    assert read([named])[0]["count"] == 2
    with pytest.raises(Invalid, match="逐字引用"):
        read([dict(named, detail="杜撰")])
    with pytest.raises(Invalid, match="重复占用"):
        read([bench, dict(named, clause=2, noun="画笔", count=1, exact=False)])
    with pytest.raises(Invalid, match="重复占用"):
        read([dict(named, clause=2, noun=k, count=1) for k in ("画纸", "画笔")])

    with pytest.raises(Invalid, match="重复占用"):
        read([bench, dict(bench, clause=2, noun="画纸", count=1, exact=False)])
    with pytest.raises(Invalid, match="布尔"):
        read([dict(bench, independent="true")])


def test_independent_benches_keep_distinct_locations_and_groups():
    row = need("workbench", "west", "主厅")
    extra = dict(row, exact=False, independent=True)
    rows = [row, extra, dict(row, exact=False, anchor="east")]
    furniture_brief.check_benches(rows)
    assert len(rows) == 3 and "independent" not in extra


def test_conflicting_room_quotes_are_retried_without_guessing_the_target():
    item = need("locker", "any", "带门的库房")
    room = dict(level=1, name="库房", quote="后部有带门的库房", separate=True)
    with pytest.raises(Invalid, match="同层 spaces"):
        furniture_brief.check_room_references([item], [room])
    furniture_brief.check_room_references([item], [dict(room, level=2)])
    furniture_brief.check_room_references([item], [room, dict(room, name=item["room"])])
    furniture_brief.check_room_references([dict(item, room="库房")], [room])
