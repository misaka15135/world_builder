"""C2.27 indoor loads, edit finishes and mixed plots. WIR-C2, local ENU metres."""

from types import SimpleNamespace

import pytest

from wb import finish_brief, interiors, occupancy, open_land, room_relations
from wb.common import Invalid
from wb.interior_design import accessible, placements
from wb.parametric.kit import COLORS, World, surface
from wb.scene import SceneCheck
from wb.urban import site


def test_static_upgrade_separates_requested_words_from_design_advice(monkeypatch):
    from wb import architecture, inherited, object_edit, static_building

    text = "保留立面，在内部增加一张操作台"
    note = "一层有三张操作台，二层有六人会议室"
    size = [14, 12, 9]
    obj = dict(id="selected", name="工坊", materialSlots=["oak"])
    data = dict(objects=[], settings=dict(layoutRef="old"))
    flow = SimpleNamespace(
        builder=True,
        run=SimpleNamespace(delegate=lambda *_: None),
        confirm=lambda _: True,
    )
    monkeypatch.setattr(static_building, "envelope", lambda *_: (size, None, None))
    monkeypatch.setattr(
        inherited, "carve", lambda *_: (dict(coreM=size, materials=["oak"]), {})
    )
    monkeypatch.setattr(object_edit.composition, "propose", lambda *_: note)

    class Planned(Exception):
        pass

    def design(flow, intent, item, *args, **kwargs):
        assert intent == text
        assert note in item["detail"]
        raise Planned

    monkeypatch.setattr(architecture, "design", design)
    with pytest.raises(Planned):
        object_edit.upgrade(flow, text, data, obj, None)


@pytest.mark.parametrize("side", ["east", "west", "north", "south"])
def test_explicit_wall_rotates_additions_and_preserves_existing_parts(side):
    from tests.test_furniture_brief import setup
    from wb import components
    from wb.component_edit import apply, preflight

    recipe = setup([])
    before = components.restore(recipe)
    key = "level1/room1"
    apply(recipe, key, dict(add=[dict(kind="rack", color="oak", side=side)]), wall=side)
    c = components.restore(recipe)
    boxes = preflight(c)
    touched = components.difference(before, c)
    assert touched and all(k.startswith(key + "/extra1/") for k in touched)
    a, b, d, e = recipe["subdivision"]["level1"][0]["boundsM"]
    lo, hi = zip(*(boxes[k] for k in touched))
    x0, y0 = map(min, list(zip(*lo))[:2])
    x1, y1 = map(max, list(zip(*hi))[:2])
    assert dict(west=x0 - a, east=d - x1, south=y0 - b, north=e - y1)[
        side
    ] == pytest.approx(0.3 if side == "south" else 0.25)
    assert (x1 - x0 < y1 - y0) == (side in ("east", "west"))


def test_wall_constraints_are_optional_and_reject_conflicting_side():
    from wb.furnishing import extend, named_wall

    assert named_wall("在西侧墙增设书架，保留现有家具") == "west"
    assert named_wall("不要靠北墙") is None
    assert named_wall("东墙靠书架，靠南墙放椅子") is None
    before = dict(kind="rack", side="west", color="oak")
    room = {}
    extend(room, [before])
    assert room["extras"] == [before] and "wall" not in before
    with pytest.raises(Invalid):
        extend({}, [before], wall="east")


def test_edit_keeps_finish_family_and_metallic_response():
    text = "把把手换成深色黄铜，保留柜体"
    assert finish_brief.requested(text) == "dark_brass"
    assert finish_brief.requested("把台面改成浅色橡木") == "light_oak"
    assert finish_brief.requested("不要换成胡桃木") is None
    assert finish_brief.requested("桌面改成橡木，支架改成黄铜") is None
    with pytest.raises(Invalid):
        finish_brief.check(text, ["ebony"])
    dark, base, light = map(surface, ["dark_brass", "brass", "light_brass"])
    assert dark["metallic"] == base["metallic"] == light["metallic"] > 0
    assert all(
        a < b < c for a, b, c in zip(*(r["baseColor"][:3] for r in [dark, base, light]))
    )
    assert "dark_brass" not in COLORS


ROW = dict(
    quote="能让十八名学生同时读书",
    number="十八",
    unit="people",
    level=1,
    room="阅览室",
    kit="reading",
)
TEXT = "一层阅览室能让十八名学生同时读书，二楼有九张桌"


@pytest.mark.parametrize(
    "row",
    [
        dict(quote="没有的引文"),
        dict(quote="八名学生", number="八"),
        dict(quote="一层", number="一"),
        dict(quote="九", number="九"),
        dict(quote="二楼", number="二"),
        dict(room="讲堂"),
        dict(level=3),
    ],
)
def test_count_boundaries(row):
    with pytest.raises(Invalid):
        occupancy.parse(dict(needs=[dict(ROW, **row)]), TEXT, 2, interiors.KITS)


def test_reservation_and_audit_do_not_pool_capacity():
    needs = occupancy.parse(dict(needs=[ROW]), TEXT, 2, interiors.KITS)
    assert needs[0]["groups"] == 3
    room = dict(
        id="level1/room1",
        name="阅览室",
        fixture="archive",
        suite=["reading"],
        quantities=[1, 1],
    )
    occupancy.reserve([room], dict(capacity=needs), 1)
    assert room["fixture"] == "reading" and room["quantities"] == [3, 1]
    occupancy.reserve(
        [room],
        dict(capacity=[dict(needs[0], groups=6)], requirements=[dict(ROW, exact=True)]),
        1,
    )
    assert room["quantities"] == [3, 1]
    paths = [
        "level1/room1/reading1",
        "level1/room1/reading2",
        "level1/room1/reading3",
        "level1/room2/reading1",
    ]
    units = [dict(path=path, level=1, room="阅览室", kit="reading") for path in paths]
    c = SimpleNamespace(
        cells=[[None, "top"]] + [[None, "seat"]] * 6,
        index=SimpleNamespace(members=lambda path: range(6 if path == paths[1] else 7)),
    )
    checks = occupancy.audit(c, needs + [dict(needs[0], room="")], units)
    assert [r["actual"] for r in checks] == [17, 6]
    assert not checks[0]["passed"]
    stations = occupancy.audit(c, [dict(needs[0], unit="stations", amount=3)], units)
    assert stations[0]["actual"] == 2


def test_capacity_keeps_access_and_prioritizes_requested_groups():
    room = dict(
        boundsM=[0, 0, 5.2, 8],
        northDoor=False,
        arrangement="perimeter",
        fixture="dining",
        suite=["reading", "locker"],
        quantities=[4, 1, 1],
        capacity=[dict(kit="dining", groups=4)],
    )
    rows = placements(room, 16)
    assert sum(k == "dining" for k, *_ in rows) == 4
    assert accessible(5.2, 8, [room_relations.footprint(row) for row in rows])


def test_shallow_room_merge_keeps_uses_without_dropping_a_floor():
    spec = dict(
        level=1,
        north=[["主厅", 6, "oak", "paired", ["dining"]]],
        south=[["后厨", 3, "oak", "offset", ["kitchen"]]],
    )
    rooms = interiors.divide(1, "餐饮", spec, [-5, 0, 5, 9], dict(technology="modern"))
    assert [r["name"] for r in rooms] == ["主厅", "后厨"]
    assert all(not r["northDoor"] for r in rooms)
    with pytest.raises(Invalid):
        interiors.divide(1, "餐饮", spec, [-3, 0, 3, 9], dict(technology="modern"))


def test_river_port_does_not_imply_sea():
    p = dict(size=[540, 400, 108])
    choice = dict(kind="coast", river=True, axis="y", side="low", surface="grass")
    for text in ["内河港口，沿河码头", "不临海的小镇，运河边有仓库"]:
        with pytest.raises(Invalid):
            site.choose(choice, p, text, 41)
        assert site.choose(dict(choice, kind="plain"), p, text, 41)["waterM"] > 0
    assert site.choose(choice, p, "河流入海，海湾有渔港", 41)["site"]["kind"] == "coast"


@pytest.mark.parametrize("kind", ["empty", "rack", "stack", "table"])
def test_yard_geometry_stays_on_reserved_land(kind):
    mesh, report = open_land.district(
        dict(use="yard", detail=dict(paving="sand", equipment=kind, rows=4)), 32, 52, 31
    )
    w = World("用地", [52, 31, 8], "室外")
    w.define("open", mesh)
    w.put("open", [26, 15.5, 0], "world", kind="item_land")
    SceneCheck().run(w.scene())
    assert (report["units"] > 0) == (kind != "empty")
