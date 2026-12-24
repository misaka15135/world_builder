"""C2.29. Check WIR ENU geometry in metres and local section contracts."""

import math
import random
from types import SimpleNamespace

import pytest
import shapely as sh

from tests.test_civic import brief
from tests.test_furniture_brief import setup
from tests.test_massing import proposal
from tests.test_massing import test_wing_solids as check_solids
from wb import components, interior_design, interiors
from wb.common import Invalid
from wb.component_edit import preflight
from wb.composition import flow, recovery
from wb.composition.plan import InsufficientSpace, fit_layout
from wb.room_relations import footprint
from wb.urban import adjacency, civic, envelope, section, waterfront


@pytest.mark.parametrize(
    "body,cap",
    [
        ("stage", "tiered"),
        ("stalls", "swept"),
        ("works", "saw"),
        ("frame", "monitor"),
        ("flue", "rim"),
        ("bell", "spire"),
        ("rake", "swept"),
        ("lancet", "vault"),
        ("rect", "swept"),
    ],
)
def test_section_solids_and_fallback(body, cap):
    target = section.check(dict(body=body, cap=cap, reason="活动和采光"))
    check_solids(body, cap)
    section.enforce(envelope.validate(section.fallback(target), True), target)
    rows = envelope.validate(
        proposal(dict(box=[50, 50, 100, 100, 100], body=body, cap=cap)), True
    )
    assert rows[0]["wings"][0] == [50, 50, 100, 100, 100, cap] + (
        [] if body == "rect" else [body]
    )


def test_sightline_and_assigned_forms():
    with pytest.raises(Invalid):
        section.check(dict(body="flue", cap="gable", reason="不兼容"))
    target = dict(body="stage", cap="tiered")
    main = [50, 60, 90, 80, 100, "tiered", "stage"]
    with pytest.raises(Invalid, match="视线"):
        section.enforce([dict(wings=[main, [50, 10, 50, 20, 33, "hip"]])], target)
    with pytest.raises(Invalid, match="重复"):
        section.enforce(
            [dict(wings=[main, [8, 92, 10, 10, 100, "rim", "flue"]])],
            target,
            [dict(body="flue")],
        )
    section.enforce([dict(wings=[main, [5, 90, 10, 10, 35, "hip"]])], target)


def test_facing_pair_keeps_intervening_land_free():
    p = brief(False, False)
    p["landmarks"] = [
        dict(p["landmarks"][0], name=name, size=[18, 11, 12], count=1)
        for name in ("A", "B")
    ]
    pair = dict(a="A", b="B", relation="facing", reason="相对")
    with pytest.raises(Invalid):
        adjacency.check(dict(pairs=[pair, pair]), adjacency.targets(p))
    out = []
    _, _, _, free = civic._place_landmarks(
        p, sh.box(0, 0, 320, 320), [], 0, random.Random(17), pairs=[pair], receipt=out
    )
    a, b = out[0]["centersM"]
    assert out[0]["gapM"] in (4, 8) and a[0] == b[0] and a[1] > b[1]
    assert out[0]["yawRad"] == [0, math.pi]
    assert not free.intersects(sh.LineString([a, b]))


def test_shore_without_boats():
    row = dict(water="river", zone="center", items=[], adjacent=["货栈"])
    assert waterfront.check(row, "沿河货栈") == row


@pytest.mark.parametrize("answer", ["expand", "use_plan"])
def test_single_building_fixed_boundary(answer):
    p = dict(size=[40, 26, 8], aisle=[3, 4, 3], fixedSite=True)
    specs = dict(
        hall=dict(
            count=1,
            size=[40, 26, 8],
            region="center",
            features={"building": 1},
            mount="floor",
        )
    )
    defaults = recovery.zones(specs)

    def choose(title, reason, options):
        assert set(options) == {"use_plan", "expand"}
        return answer

    run = SimpleNamespace(check=lambda: None, alternative=choose, warnings=[])
    with pytest.raises(InsufficientSpace) as error:
        fit_layout(p, specs, defaults, run.check)
    _, fitted, positions = flow.site_choices(run, p, specs, defaults, error.value)
    assert (
        run.warnings
        and positions
        and p["aisle"] == [3, 4, 3]
        and p["size"] == [40, 26, 8]
    )
    assert (fitted["size"] == p["size"]) == (answer == "use_plan")
    assert (fitted["aisle"] == p["aisle"]) == (answer == "expand")


@pytest.mark.parametrize("north", [True, False])
def test_activity_banks_respect_wall_constraints_and_door(north):
    room = dict(
        boundsM=[-15, -12, 15, 12],
        arrangement="perimeter",
        fixture="workbench",
        suite=[],
        quantities=[10],
        northDoor=north,
    )
    old = interior_design.placements(room, 16)
    room["activityBanks"] = True
    rows = interior_design.placements(room, 16)
    assert (
        rows != old and len(rows) == 10 and rows == interior_design.placements(room, 16)
    )
    assert len(set(y for _, _, y, _ in rows)) >= 3 and all(
        abs(x) > 1.65 for _, x, _, _ in rows
    )
    assert interior_design.accessible(
        30,
        24,
        [footprint((k, x + 15, 12 - y if north else y + 12, t)) for k, x, y, t in rows],
    )
    room["anchors"] = [["workbench", "north"]]
    assert interior_design.placements(room, 16) == interior_design.placements(
        dict(room, activityBanks=False), 16
    )


@pytest.mark.parametrize("equipment", ["frame", "spindles", "trays", "clamp"])
def test_mounted_workshop_tools(equipment):
    recipe = setup([])
    row = ["工作间", 4, "oak", "paired", ["workbench"], [4], "wide", equipment]
    rooms = interiors.divide(
        1,
        "实训",
        dict(level=1, north=[row], south=[]),
        interiors.space(recipe["sizeM"], "east", 2),
        recipe["interiorStudy"],
    )
    assert rooms[0]["equipment"] == equipment
    rooms[0]["activityBanks"] = True
    recipe["subdivision"]["level1"] = rooms
    c = components.restore(recipe)
    boxes = preflight(c)
    assert any("workbench1/" in k and v[1][2] > 1.1 for k, v in boxes.items())
    if equipment in ("frame", "spindles"):
        assert sum("/workbench1/bracket" in k for k in boxes) == 2
    if equipment == "spindles":
        assert sum("/workbench1/spindle" in k for k in boxes) == 4


@pytest.mark.parametrize("kind", ["rack", "desk", "bench"])
def test_compact_addition_preserves_prior_cells_and_rotates(kind):
    from wb.component_edit import apply
    from wb.furnishing import COMPACT

    recipe = setup([])
    room = recipe["subdivision"]["level1"][0]
    old = components.restore(recipe)
    apply(
        recipe,
        room["id"],
        dict(add=[dict(kind=kind, color="oak", side="east")]),
        wall="east",
    )
    room["extras"][-1]["compact"] = True
    new = components.restore(recipe)
    boxes = preflight(new)
    changes = components.difference(old, new)
    assert changes and all(path.startswith(room["id"] + "/extra1/") for path in changes)
    span = [
        max(boxes[p][1][axis] for p in changes)
        - min(boxes[p][0][axis] for p in changes)
        for axis in (1, 0)
    ]
    assert span == pytest.approx(COMPACT[kind])
    assert components.restore(recipe).cells == new.cells
