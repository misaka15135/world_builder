"""C2.32 outdoor spaces and covered work floors. WIR-C2 local ENU metres."""

from copy import deepcopy

import numpy as np
import pytest
import shapely as sh

from tests.test_civic import brief, layout
from tests.test_furniture_brief import setup
from tests.test_spatial_land import area
from wb import (
    components,
    inherited,
    interior_design,
    interiors,
    land_regions,
    open_land,
)
from wb.common import Invalid
from wb.component_edit import preflight
from wb.parametric.kit import World
from wb.scene import SceneCheck
from wb.urban import civic, vernacular


@pytest.mark.parametrize("gate", ["south", "north", "east", "west"])
@pytest.mark.parametrize("edge", ["rail", "wall"])
def test_clear_gate_and_no_fabricated_equipment(edge, gate):
    a = area("yard")
    t = a["detail"]
    t.update(paving="grass", edge=edge, gate=gate, equipment="empty", cover="grass")
    open_land.check_yard(t)
    m, receipt = open_land.district(a, 17, 30, 25)
    assert receipt["units"] == 0 and receipt["posts"] > 12
    assert receipt["gateClearM"] >= 3.4 and receipt["grassClumps"] > 0
    i = 0 if gate in ("east", "west") else 1
    sign = 1 if gate in ("east", "north") else -1
    for color in ("stone", "limestone") if edge == "wall" else ("oak", "walnut"):
        for v, _, _ in m.blocks[color]:
            if (v[:, i] * sign).max() > [14, 11.5][i]:
                assert v[:, 1 - i].min() >= 1.7 or v[:, 1 - i].max() <= -1.7
    w = World("场地", [30, 25, 8], "室外")
    w.define("open", m)
    w.put("open", [15, 12.5, 0], "world", kind="item_land")
    SceneCheck().run(w.scene())


def test_site_measurement_and_gate_validation():
    a = area("yard", share=0.28)
    a.update(quote="院落")
    areas, _, _ = open_land.ownership(
        dict(buildings=[], coast="", limits=[dict(name="yard", areaM2=400)]),
        [a],
        {},
        "院落",
    )
    blocks, _ = open_land.blocks(
        sh.box(0, 0, 320, 230), dict(size=[320, 230, 18], openAreas=areas)
    )
    assert sh.box(*blocks[0]).area == pytest.approx(400)
    assert "targetM2" not in a
    with pytest.raises(Invalid):
        open_land.check_detail(dict(a["detail"], edge="rail", gate="none"))


def test_understory_does_not_move_other_regions():
    areas = [area("meadow", share=0.48), area("rock", share=0.52)]
    for a in areas:
        a["detail"].update(path=False, trees="none")
    p = dict(size=[100, 90, 32], areas=areas, axis="x", form="valley", water="stream")
    shape = dict(rise=0.48, bend=0.32, width=0.08)
    before, state = land_regions.build(p, shape, areas, 55)
    before.pack("terrain", "openland")
    changed = deepcopy(areas)
    changed[0]["detail"]["cover"] = "flowers"
    after, new = land_regions.build(p, shape, changed, 55)
    after.pack("terrain", "openland")
    assert new["measurements"]["flowersClumps"] > 0
    land_regions.unchanged(state, new, "land1")
    assert state["signatures"]["land1"] != new["signatures"]["land1"]


def test_mixed_wetland_has_reeds_and_a_nonrectangular_margin():
    a = area("wetland")
    a["detail"].update(path=False, trees="none", cover="shrubs")
    m, receipt = open_land.district(a, 275, 96, 60)
    assert receipt["pools"] >= 2 and receipt["reedClumps"] >= 16
    assert (
        receipt["shrubsClumps"] > 0 and 0.5 * 96 * 60 < receipt["surfaceM2"] < 96 * 60
    )
    w = World("湿地", [96, 60, 8], "室外")
    w.define("open", m)
    w.put("open", [48, 30, 0], "world", kind="item_land")
    SceneCheck().run(w.scene())


def test_saved_site_owned_by_one_member_only():
    g = dict(id="group_land0", kind="group", parentId="world")
    o = dict(
        id="item_land_0001",
        kind="item_land",
        parentId=g["id"],
        geometry=dict(
            districtLand=dict(area={"use": "yard"}, measured={"gate": "east"})
        ),
    )
    src = dict(
        openAreas=[{"use": "meadow"}],
        openEvidence=[dict(objectId=o["id"], plots=1)],
        settlement=dict(openBlocksM=[[2, 3, 24, 32]]),
    )
    data = dict(objects=[g, o], settings=dict(parametric=src))
    assert land_regions.district_owner(data, g)[-1] == {"gate": "east"}
    assert land_regions.district_owner(data, o)[-2] == {"use": "yard"}
    data["objects"].append(dict(o, id="item_land_0002"))
    assert land_regions.district_owner(data, g) is None


def test_low_roof_or_obstructed_slab_cannot_be_fitted():
    slab = np.array([[0, 0, 0], [12, 10, 0.2]])
    roof = np.array([[-1, -1, 4.2], [13, 11, 5.8]])
    pillar = np.array([[8, 0, 0], [9, 10, 4.2]])
    dims, pivot = inherited.deck_space([slab, roof, pillar])
    assert pivot[2] == pytest.approx(0.2) and pivot[0] + dims[0] / 2 < 8
    assert pivot[2] + dims[2] < 4.2
    assert inherited.deck_space([slab, roof - [0, 0, 1]]) is None
    assert (
        inherited.deck_space([slab, roof, np.array([[2, 0, 0], [10, 10, 4]])]) is None
    )


def test_deck_restores_open_exterior_and_compact_workstations():
    room = dict(
        name="作业区",
        id="level1/room1",
        boundsM=[-2.98, -2.44, 0.19, 3.91],
        fixture="workbench",
        suite=[],
        quantities=[4],
        opening="open",
        northDoor=False,
        color="oak",
        arrangement="paired",
        placement=interiors.VERSION,
        equipment="clamp",
        capacity=[dict(kit="workbench", groups=4)],
    )
    interior_design.fit_service(room)
    assert room["compactBench"] and len(room["serviceSlots"]) == 4
    assert len({v[1] for v in room["serviceSlots"]}) == 1
    study = dict(
        spaces=[dict(level=1, name="独立小室", separate=True)],
        capacity=[dict(level=1, room="", quote="四个操作位")],
    )
    assert interiors.min_width(study, 1, 5.98) == 2.8
    recipe = setup([])
    recipe.update(
        sizeM=[6.28, 8.25, 3.1],
        sheltered=True,
        deckInsetM=0.03,
        subdivision=dict(level1=[room]),
        fittings=[[]],
    )
    recipe["plan"].update(levels=1, bays=1, sides=1, roof="flat", rooms=["hall"])
    c = components.restore(recipe)
    preflight(c)
    assert {v[0] for v in c.cells} == {"level1"}
    assert c.counts["furnitureGroups"] == 4


def test_rural_spacing_and_intact_through_path():
    sites = []
    for pattern in ("grouped", "scattered"):
        rural = vernacular.rural(
            dict(
                quote="坡村", clusters=1, homes=12, pattern=pattern, nearLand="meadow"
            ),
            "坡村",
        )
        p = dict(
            brief(False, False),
            landmarks=[],
            rural=rural,
            openAreas=[area("meadow", "center", 0.25)],
        )
        _, (net, _, _, lots) = layout(p, "y", "hills", 55)
        assert len(lots) == 12
        sites.append(net["rural"]["medianNearestM"])
        paths = [sh.LineString(row["pointsM"]) for row in net["roads"]]
        assert paths[0].length >= 320
        assert all(
            path.distance(sh.union_all(paths[:i])) < 0.001
            for i, path in enumerate(paths)
            if i
        )
        assert len(net["openBlocksM"]) == 1
    assert sites[1] > sites[0]


def test_only_active_street_constraints_are_checked():
    r = dict(pavement="ochre", groves=0.8, towers=0, wallHeightM=1.2, bridge="none")
    civic.street(r, fortress=False, crossing=False)
    with pytest.raises(Invalid):
        civic.street(r, fortress=True, crossing=False)
    with pytest.raises(Invalid):
        civic.street(r, fortress=False, crossing=True)
