"""WIR-C2 user-requested furniture. Local ENU in metres, component solids."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_architecture import BASE
from wb import components, interiors
from wb import furniture_brief as brief
from wb.common import Invalid
from wb.component_edit import apply as apply_edit
from wb.component_edit import preflight, selected_children
from wb.urban import vernacular


def need(kit, anchor, room="", level=1, count=1):
    return dict(
        kit=kit,
        anchor=anchor,
        count=count,
        exact=True,
        room=room,
        level=level,
        noun="物件",
        quote="摆指定物件",
    )


def space(room, kind):
    return [room, 1, "oak", "perimeter", [kind], [1], "door"]


def setup(rows, level=1, reverse=False, size=(19, 17, 9), stairs="east"):
    study = dict(technology="traditional", requirements=rows)
    limits = interiors.space(size, stairs, 2)
    bounds, entry = brief.entrance(study, limits) if level == 1 else (limits, None)
    main, other = space("主厅", "desk"), space("客室", "lounge")
    spec = dict(
        level=level, north=[other if reverse else main], south=[main] if reverse else []
    )
    rooms = interiors.divide(level, "活动室", spec, bounds, study)
    brief.assign(rooms, rows, level)
    if entry:
        rooms.append(dict(entry, placement=interiors.VERSION, purpose="活动室"))
    return dict(
        plan=dict(BASE, stairs=stairs, rooms=["hall", "hall"], roof="flat"),
        subdivision={"level" + str(level): rooms},
        sizeM=list(size),
        interiorStudy=study,
        evidence={},
    )


@pytest.mark.parametrize("reverse", [True, False])
@pytest.mark.parametrize("wall", ["west", "east", "north", "south"])
def test_wall_in_both_rows(wall, reverse):
    rows = [need("archive", wall, "主厅", 2, 2)]
    recipe = setup(rows, level=2, reverse=reverse)
    c = components.restore(recipe)
    preflight(c)
    assert c.cells == components.restore(deepcopy(recipe)).cells
    assert brief.measure(c, rows)[0]["passed"]
    opposite = dict(west="east", east="west", north="south", south="north")
    assert not brief.measure(c, [dict(rows[0], anchor=opposite[wall])])[0]["passed"]
    assert not brief.measure(c, [dict(rows[0], room="客室")])[0]["passed"]
    assert not brief.measure(c, [dict(rows[0], level=1)])[0]["passed"]
    assert len([u for u in brief.units(c) if u["kit"] == "archive"]) == 2


@pytest.mark.parametrize("kind", ["locker", "divider", "stage", "reception", "garden"])
@pytest.mark.parametrize("stairs", ["west", "east"])
def test_reserved_entry_uses_solids_and_is_not_a_partition(kind, stairs):
    rows = [need(kind, "entrance", count=2)]
    recipe = setup(rows, stairs=stairs)
    c = components.restore(recipe)
    preflight(c)
    assert "level1/entry" in c.index.nodes
    assert not any(path.startswith("level1/entry/fittings") for path in c.index.paths)
    assert brief.measure(c, rows)[0]["passed"]
    dup = brief.measure(c, [dict(rows[0], count=1)])[0]
    assert not dup["passed"] and dup["excess"] == 1
    entry = recipe["subdivision"]["level1"][-1]
    assert recipe["subdivision"]["level1"][0]["boundsM"][1] - entry["boundsM"][
        3
    ] == pytest.approx(1.65)
    recipe["overrides"] = {"level1/entry/" + kind + "1": dict(moveM=[0, 1, 0])}
    moved = components.restore(recipe)
    assert not brief.measure(moved, rows)[0]["passed"]


def test_no_double_spend_or_silent_downgrade():
    rows = [need("locker", "east", "主厅", count=2)]
    recipe = setup(rows)
    c = components.restore(recipe)
    assert brief.measure(c, rows)[0]["passed"]
    assert not all(
        r["passed"] for r in brief.measure(c, rows + [dict(rows[0], anchor="any")])
    )
    recipe["repeatLimits"] = dict(level1=1)
    run = SimpleNamespace(warnings=[])
    brief.report(components.restore(recipe), recipe, run)
    assert not recipe["evidence"]["furnitureChecks"][0]["passed"]
    assert len(run.warnings) == 1
    small = setup([need("meeting", "entrance")], size=(11, 8, 9))
    brief.report(components.restore(small), small, run)
    assert not small["evidence"]["furnitureChecks"][0]["passed"]
    assert len(run.warnings) == 2


def test_literal_clauses_and_scope():
    row = dict(
        clause=2,
        noun="接待台",
        kit="reception",
        anchor="entrance",
        room="",
        level=2,
        exact=True,
        count=1,
    )

    def run(reply):
        def propose(_, role, action, guide, ctx, check, task, **kwargs):
            assert ctx["clauses"]["2"] == "正门旁放一个接待台"
            return check(dict(items=[deepcopy(reply), deepcopy(reply)], unsupported=[]))

        return brief.extract(
            None,
            propose,
            None,
            "两层工作室，正门旁放一个接待台。",
            "工作室",
            ["大厅", "二楼"],
            interiors.KITS,
        )[0]

    assert run(row) == [
        dict(need("reception", "entrance"), noun="接待台", quote="正门旁放一个接待台")
    ]
    for change in (
        dict(noun="花架"),
        dict(clause=1),
        dict(level=0),
        dict(room="仓库"),
        dict(kit="unknown"),
        dict(count=True),
        dict(anchor="up"),
    ):
        with pytest.raises(Invalid):
            run(dict(row, **change))


def test_long_bench_and_table_do_not_collapse_to_one_dining_group():
    def propose(_, role, action, guide, ctx, check, task, **kwargs):
        rows = [
            dict(
                clause=1,
                noun=name,
                kit="dining",
                room="",
                level=1,
                count=1,
                exact=False,
                anchor="any",
            )
            for name in ("长桌", "长凳")
        ]
        return check(dict(items=rows, unsupported=[]))

    rows, missing = brief.extract(
        None, propose, None, "摆放长桌和长凳", "大厅", ["首层"], interiors.KITS
    )
    assert not missing
    assert [(r["noun"], r["kit"]) for r in rows] == [
        ("长桌", "dining"),
        ("长凳", "waitingBench"),
    ]


def test_mobility_evidence_and_actual_instances():
    for kind, quote in [
        ("pedestrian", "以马车通勤"),
        ("motor", "高速公路"),
        ("unknown", ""),
    ]:
        row = dict(mobility=kind, quote=quote)
        assert vernacular.mobility(row, "城镇" + quote) == row
    with pytest.raises(Invalid):
        vernacular.mobility(dict(mobility="motor", quote="有汽车"), "有机械工坊")
    with pytest.raises(Invalid):
        vernacular.mobility(dict(mobility="pedestrian", quote=""), "有机械工坊")
    for kind, slots in [
        ("item_car", ["brick"]),
        ("item_bench", ["oak"]),
        ("floor", ["asphalt"]),
        ("item_tower", ["neon_gold"]),
    ]:
        with pytest.raises(Invalid):
            vernacular.check_street([dict(id="bad", kind=kind, materialSlots=slots)])
    vernacular.check_street([dict(id="good", kind="floor", materialSlots=["stone"])])


def test_select_only_direct_children_and_unique_room():
    items = [
        dict(id="group/" + k, kind=k.rstrip("12"), name=k)
        for k in ("top", "leg1", "leg2")
    ]
    assert selected_children(
        "group", items, "", dict(childKind="leg", color="wine")
    ) == ["group/leg1", "group/leg2"]
    assert selected_children(
        "level2",
        [dict(id="level2/room1", name="卧房", kind="room")],
        "给卧房加灯",
        dict(add=[]),
    ) == ["level2/room1"]
    for patch in [
        dict(child=["group/leg1", "other"]),
        dict(child=["group/leg1"] * 2),
        dict(childKind="leg", add=[]),
        dict(childKind="top", child="group/top"),
        dict(childKind="unknown"),
    ]:
        with pytest.raises(Invalid):
            selected_children("group", items, "", patch)


def test_near_existing_item_and_extra_count():
    rows = [need("bed", "east", "主厅")]
    recipe = setup(rows)
    key = "level1/room1"
    before = components.restore(recipe)
    add = dict(near=key + "/bed1", color="brass", side="free", kind="lamp")
    with pytest.raises(Invalid):
        apply_edit(
            deepcopy(recipe), key, dict(add=[dict(add, near="level1/room2/bed1")])
        )
    apply_edit(recipe, key, dict(add=[add]))
    after = components.restore(recipe)
    boxes = preflight(after)
    assert all(
        p.startswith(key + "/extra1/") for p in components.difference(before, after)
    )

    def bounds(prefix):
        import numpy as np

        vals = [v for k, v in boxes.items() if k.startswith(prefix + "/")]
        return np.min([v[0] for v in vals], axis=0)[:2], np.max(
            [v[1] for v in vals], axis=0
        )[:2]

    l, r = bounds(key + "/bed1")
    a, b = bounds(key + "/extra1")
    assert max(*(l - b), *(a - r)) < 0.48
    apply_edit(recipe, key, dict(add=[dict(kind="bed", color="oak", side="west")]))
    changed = components.restore(recipe)
    preflight(changed)
    assert brief.measure(changed, rows)[0]["excess"] == 1


def test_high_fixtures_only_use_floor_if_low():
    from wb.furnishing import place

    class Floor:
        index = SimpleNamespace(paths=["room/lamp1/shade1"], group=lambda *args: "lamp")
        cells = [["level1", "shade", "opal", 1.7, 2.8, 3.0, 1.1, 0.8, 0.3]]

        def box(self, *args):
            self.added = True

    room = dict(
        boundsM=[0, 0, 3.4, 4.3],
        id="room",
        extras=[dict(kind="bed", color="oak", side="free")],
    )
    c = Floor()
    place(c, room, 0, 0)
    assert c.added
    c.cells = deepcopy(c.cells)
    c.cells[0][5] = 1
    with pytest.raises(Invalid, match="无空位"):
        place(c, room, 0, 0)


def test_mobility_does_not_confuse_design_and_transport():
    original = dict(activity="造船", historic="仿古", shore="沿海")
    motor = vernacular.resolve_mobility(original, dict(mobility="motor", quote="当代"))
    assert motor == dict(activity="造船", shore="沿海")
    early = vernacular.resolve_mobility(
        motor, dict(mobility="pedestrian", quote="马车时代")
    )
    assert early == dict(activity="造船", shore="沿海", historic="马车时代")
    assert (
        vernacular.resolve_mobility(original, dict(mobility="unknown", quote=""))
        == original
    )
    assert original["historic"] == "仿古"


def test_approach_respects_both_door_directions():
    from wb.furnishing import reachable

    room = dict(boundsM=[0, 0, 8, 8])
    assert reachable(room, [(1, 1, 2, 2), (4, 6, 5, 7)])
    assert not reachable(room, [(0.2, 3, 7.8, 4), (4, 6, 5, 7)])
    assert reachable(dict(room, northDoor=True), [(0.2, 3, 7.8, 4), (4, 6, 5, 7)])


def test_partial_preserves_first_requested_type_and_needs_review(monkeypatch):
    from wb import component_edit
    from wb.tasks import Scheduler

    recipe = setup([], size=(10, 10, 9))
    key = "level1/room1"
    obj = dict(id="building", assetRef="asset", geometry=dict(architecture=recipe))
    old = deepcopy(recipe)
    decisions = []

    class Model:
        ready = True
        n = 0

        def request(self, role, action, guide, ctx, rec):
            if role == "A":
                self.n += 1
                kind = "bed" if self.n == 1 else "chair"
                return dict(
                    change=dict(add=[dict(kind=kind, color="oak", side="free")] * 8)
                )
            assert role == "E" and "partial" in ctx
            assert 0 < len(ctx["change"]["add"]) < 8
            assert {r["kind"] for r in ctx["change"]["add"]} == {"bed"}
            return dict(approved=False, reason="模拟拒绝")

    run = Scheduler(Model(), {})
    run.choose = lambda row: decisions.append(row) or "partial"
    monkeypatch.setattr(components, "binding", lambda c, m: {})
    flow = SimpleNamespace(
        builder=object(), run=run, assets=dict(asset=SimpleNamespace(mesh={}))
    )
    with pytest.raises(Invalid, match="责任 E 未通过"):
        component_edit.edit(
            flow, "新增八张床", dict(settings=dict(layoutRef="test")), obj, key
        )
    assert len(decisions) == 1 and "床" in decisions[0]["options"]["partial"]
    assert recipe == old
