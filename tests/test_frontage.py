"""Frontage-1, Roofline-1 and FloorLoad-2. Local ENU, metres, WIR-C2."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_architecture import BASE
from tests.test_furniture_brief import need, setup
from wb import components, floor_load, frontage, interiors
from wb import furniture_brief as brief
from wb.common import Invalid
from wb.component_edit import apply, preflight


def front(mode="retail", goods="cases", staging="tiered"):
    return dict(
        mode=mode,
        goods=goods,
        color="teal",
        shade="cloth",
        staging=staging,
        version=frontage.VERSION,
    )


@pytest.mark.parametrize("roof,height", [("monitor", 7.081), ("parapet", 6.581)])
@pytest.mark.parametrize("mode", ["work", "home", "retail"])
def test_narrow_bays_and_roof(roof, height, mode):
    c = components.restore(
        dict(
            plan=dict(BASE, bays=5, roof=roof),
            sizeM=[7.78, 10, height],
            streetFront=front(mode, "pots" if mode == "retail" else "none"),
        )
    )
    boxes = preflight(c)
    facts = frontage.measure(c)
    assert len(facts["openingsM"]) == 4
    assert facts["shadedBays"] == (1 if mode == "home" else 5)
    assert facts["displayParts"] == (4 if mode == "retail" else 0)
    assert sum(v[1] == "shutter" for v in c.cells) == (40 if mode == "home" else 0)
    assert max(hi[2] for lo, hi in boxes.values()) == pytest.approx(height)
    assert (
        min(lo[2] for path, (lo, hi) in boxes.items() if "/door1/valance" in path)
        >= 2.06 + 0.16 - 1e-6
    )
    if roof == "monitor":
        probes = [r for r in c.rays if r[0] == "clerestory"]
        assert len(probes) == c.counts["clerestory"] == 14
        assert sum(v[1] == "roofPost" for v in c.cells) == len(probes)
        assert not any(
            v[0] == "roof"
            and v[5] < height - 0.5
            and abs(v[3]) < v[6] / 2
            and abs(v[4]) < v[7] / 2
            for v in c.cells
        )
    else:
        assert sum(v[1] == "coping" for v in c.cells) == 5


@pytest.mark.parametrize("goods", ["cases", "dials", "frames", "folios", "pots"])
@pytest.mark.parametrize("staging", ["tiered", "row", "focus"])
def test_goods_and_counter(goods, staging):
    recipe = setup([need("altar", "any", "主厅")])
    legacy = components.restore(recipe)
    assert "displayCounter" not in {v[1] for v in legacy.cells}
    recipe.update(streetFront=front(goods=goods, staging=staging))
    c = components.restore(recipe)
    preflight(c)
    facts = frontage.measure(c)
    assert facts["openingsM"] == [3.6, 3.6]
    assert facts["indoorCounters"] == 1
    assert facts["displayParts"] > 0
    assert any(v[1] == "displayStep" for v in c.cells) == (staging != "row")
    assert any(v[1] == "reveal" for v in c.cells)
    assert not components.difference(c, components.restore(deepcopy(recipe)))


def test_local_edit_does_not_rebuild_other_bays():
    recipe = dict(plan=BASE, sizeM=[10, 10, 9], streetFront=front())
    before = components.restore(recipe)
    path = "structure/facade/south/level1/door1/fascia1"
    apply(recipe, path, dict(color="walnut"))
    after = components.restore(recipe)
    preflight(after)
    assert components.difference(before, after) == [path]
    assert frontage.measure(before) == frontage.measure(after)


@pytest.mark.parametrize("side", ["east", "west"])
def test_only_open_shop_gets_low_wall_and_measured_sightline(side):
    recipe = setup([need("altar", "any", "主厅")], reverse=True, stairs=side)
    recipe["streetFront"] = front(goods="none")
    room = next(r for r in recipe["subdivision"]["level1"] if r["northDoor"])

    def wall(c):
        return next(
            v
            for v in c.cells
            if v[0] == "level1" and v[1] == "partition" and abs(v[3]) == 0.9
        )

    assert wall(components.restore(recipe))[8] > 2
    room["opening"] = "open"
    c = components.restore(recipe)
    preflight(c)
    assert wall(c)[8] == 0.76
    facts = frontage.measure(c)
    assert facts["displayParts"] == 0 and facts["indoorCounters"] == 1
    sight = facts["entryView"]
    assert sight["eyeM"][2] == 1.71
    assert sight["counters"][0]["clearCorners"] > 0
    wall(c)[3:9] = [*sight["eyeM"], 0.1, 0.1, 0.1]
    assert frontage.measure(c)["entryView"]["counters"][0]["clearCorners"] == 0


@pytest.mark.parametrize("fixed", [True, False])
def test_before_confirmation_room_load(fixed):
    text = "宽12米，二楼有两间卧室和书房" if fixed else "二楼有两间卧室和书房"
    run = SimpleNamespace(
        model=SimpleNamespace(room_relations=True),
        intent={"partition": True},
        log=lambda *a, **kw: None,
    )

    def propose(*args, **kwargs):
        with pytest.raises(Invalid, match="roomLoad"):
            args[-1](dict(fixed="", front=[], rear=[]))
        return args[-1](
            dict(
                fixed="宽12米" if fixed else "",
                front=[],
                rear=[],
                roomLoad=[dict(level=2, count=3, quote="二楼有两间卧室和书房")],
            )
        )

    hint = floor_load.advise(run, propose, text)
    if fixed:
        assert hint is None
    else:
        assert hint == dict(widthM=15, depthM=10, roomsByLevel={"2": 3})
    assert floor_load.reserve_rooms(dict(widthM=21, depthM=18), {1: 5})["depthM"] == 18


def test_distinct_rooms_with_doors():
    text = "二楼设两间各自带门的卧室"
    rows = brief.spaces(
        [dict(name="卧室", quote=text, number="两", level=2, separate=True)], text, 2
    )
    assert interiors.min_width(dict(spaces=rows), 2, 6) == 2.8
    a = dict(id="level2/room1", name="卧室", opening="door")
    b = dict(a, id="level2/room2")
    for rooms in [[a], [a, a], [a, dict(b, opening="open")]]:
        assert not brief.space_checks({"level2": rooms}, rows)[0]["passed"]
    result = brief.space_checks({"level2": [a, b]}, rows)[0]
    assert result["passed"] and result["locations"] == [a["id"], b["id"]]


@pytest.mark.parametrize(
    "text,quote,raw",
    [
        ("二楼有卧室", "二楼有卧室", "二"),
        ("十二间卧室", "二间卧室", "二"),
        ("三间书房，卧室", "三间书房，卧室", "三"),
        ("卧室有两张床", "卧室有两张床", "两"),
    ],
)
def test_reject_wrong_room_numbers(text, quote, raw):
    with pytest.raises(Invalid):
        brief.spaces(
            [dict(name="卧室", quote=quote, number=raw, level=2, separate=True)],
            text,
            2,
        )
