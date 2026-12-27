"""Recovery, mixed-use buildings and period-dependent details in C2.48."""

import pytest

from tests.test_architecture import BASE
from tests.test_interior_design import SOURCE, entry
from tests.test_trade_floor import design
from wb import components, interiors, shop_program
from wb.common import Invalid
from wb.component_edit import preflight
from wb.composition import block
from wb.composition.flow import propose
from wb.tasks import Scheduler


@pytest.mark.parametrize("era", ["modern", "traditional"])
def test_period_service_room(era):
    size = [15, 14, 7.2]
    study = dict(SOURCE, technology=era)
    row = entry("washroom") + [[1], "door"]
    spec = dict(level=2, north=[row], south=[])
    rooms = interiors.divide(2, "起居", spec, interiors.space(size, "east"), study)
    recipe = dict(
        plan=dict(BASE, rooms=["hall", "hall"], roof="flat"),
        sizeM=size,
        subdivision=dict(level2=rooms),
    )
    built = components.restore(recipe)
    preflight(built)
    evidence = interiors.audit(built)["level2"]["spaces"][0]
    assert evidence["sanitaryParts"] == (
        {"bowl": 1, "showerHead": 1, "cistern": 1, "basin": 1}
        if era == "modern"
        else {"basin": 1, "washTub": 1, "ewer": 1}
    )
    row[-1] = "open"
    with pytest.raises(Invalid, match="门洞"):
        interiors.divide(2, "起居", spec, interiors.space(size, "east"), study)


@pytest.mark.parametrize("size", [[7, 7, 4], [10, 9, 4]])
def test_sparse_candidate_saved_before_escalation(size):
    class Planner:
        ready = True
        room_relations = True
        plan_relations = True

        def request(self, role, action, guide, ctx, rec):
            assert role == "E" and action == "delegate"
            if "precedents" in ctx:
                return dict(
                    purpose="库房",
                    study=SOURCE,
                    floors=[dict(name="整理", theme="hall")],
                )
            return dict(
                floors=[
                    dict(level=1, north=[entry("locker") + [[1], "door"]], south=[])
                ]
            )

    run = Scheduler(Planner(), {})
    task = run.delegate(None, "室内分配", ["test"], "site")
    p = dict(levels=1, stairs="east")
    item = dict(name="小屋", size=size)
    program = interiors.programme(run, propose, task, "一层", item, p, 4)
    floors = interiors.layout(run, propose, task, "test", "一层", item, p, program)
    room = floors["level1"][0]
    assert room["fixture"] == "locker"
    if size[0] == 7:
        # Compact bays still retain a sparse but usable candidate after review.
        assert len(run.calls) == 3 and len(run.warnings) == 1
        assert "仅设一柜" in run.warnings[0]
        assert len(interiors.groups(room, 16)) == 1
    else:
        # The larger storage room fits its own complementary shelving, without
        # a second proposal or an extra relationship request.
        assert len(run.calls) == 2 and not run.warnings
        assert {k for k, *_ in interiors.groups(room, 16)} == {"locker", "storageRack"}


def test_oblique_large_prop_gets_width_before_lots():
    specs = dict(
        h=dict(count=2, size=[10, 9, 5], features={"building": 1}),
        rest=dict(count=1, size=[4, 2.2, 2.6], features={"seat": 1}),
    )
    street = dict(
        kind="street",
        widthM=5,
        corner=False,
        service=False,
        deck="stone",
        riseM=0,
        driftM=-7,
        planting="pine",
        sides=dict(h="both", rest="left"),
        axis="x",
    )
    _, lines, props = block.distribute(street, specs, "")
    lots = []
    for rows in lines.values():
        lots.extend(
            block.decisions(
                dict(
                    lots=[
                        [
                            v["id"],
                            "retail",
                            "open",
                            "none",
                            "left",
                            2,
                            "flat",
                            3,
                            "tile",
                            "none",
                            "cloth",
                        ]
                        for v in rows
                    ]
                ),
                rows,
            )
        )
    b, _, poses = block.fit(
        dict(size=[30, 30, 8], fixedSite=False), specs, street, lots, props
    )
    x, y, _, _ = poses["rest"][0]
    for u in (x - 2, x + 2):
        edge = b["centerM"] + block.offset(b["path"], u) + 2.5
        assert y - 1.1 >= edge and y + 1.1 <= edge + b["vergeM"]


def test_old_trade_floor_paths_unchanged():
    r = design(["throw"], "clay", (11, 9, 4.2))
    updated = components.restore(r)
    assert {"wheelPlate", "potBody", "potLip"} <= updated.tools
    r["streetFront"]["fitout"]["version"] = "TradeFloor-2"
    old = components.restore(r)
    preflight(old)
    assert {"turntable", "vessel", "lip"} <= old.tools
    assert "wheelPlate" not in old.tools and "potBody" not in old.tools
    assert "level1/open/craftBench1/turntable1" in old.index.paths


def test_small_floor_precheck():
    from wb import floor_load

    rows = floor_load.room_demand([dict(level=2, count=2, quote="两间")], "两间")
    hint = floor_load.reserve_rooms(None, rows)
    assert hint["widthM"] == 12 and hint["roomsByLevel"] == {"2": 2}
    with pytest.raises(Invalid, match="净宽"):
        floor_load.check_plate(hint, [10, 8, 7.2])
    floor_load.check_plate(hint, [10.2, 8, 7.2])
    floor_load.check_plate(dict(hint, roomsByLevel={"1": 2}), [8, 8, 4])


def test_shop_capacity_protects_seated_lane():
    item = dict(name="小展厅")
    cap = dict(maxUnits=3, maxSeats=3, canIsland=True, canSeatedIsland=False)
    plan = dict(
        use="shop",
        line=["mirror"],
        counter="pickup",
        seats=1,
        samples="",
        side="right",
        island="sales",
    )
    with pytest.raises(Invalid, match="净宽"):
        shop_program.validate(plan, item, cap)
    plan["island"] = "open"
    assert shop_program.validate(plan, item, cap)["quote"] == item["name"]
    with pytest.raises(Invalid, match="引用本栋"):
        shop_program.validate(dict(plan, quote="另一栋"), item, cap)
