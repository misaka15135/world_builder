"""C2.30. WIR-C2 static solids, local ENU metres. No model or display required."""

import random
from collections import Counter
from copy import deepcopy

import numpy as np
import pytest

from tests.test_furniture_brief import setup
from tests.test_spatial_land import area
from wb import components, interior_design, land_regions, open_land, terraced_land
from wb.common import Invalid
from wb.component_edit import preflight
from wb.parametric.kit import Mesh, World
from wb.scene import SceneCheck
from wb.urban import section, site, waterfront


def test_terraces_preserve_seams_and_level_water():
    pts = [
        (i * 12 + j * 1.2, j * 11, 1 + 4 * i + 0.2 * j)
        for j in range(3)
        for i in range(3)
    ]
    m = Mesh()
    stats, levels = terraced_land.terrace(
        m, random.Random(21), pts, area("paddy"), open_land.plant
    )
    assert len(levels) == 3 and min(levels) < max(levels)
    assert stats["pathCells"] and stats["channelLengthM"] > 45
    bed = m.blocks["sand"][0][0]
    for p in pts[:4] + pts[5:]:
        assert np.any(np.all(np.isclose(bed, p), axis=1))
    for rows in m.blocks.values():
        for vertices, triangles, _ in rows:
            _, welded = np.unique(vertices, axis=0, return_inverse=True)
            edges = Counter(
                tuple(sorted((a, b)))
                for face in welded.reshape(-1)[triangles]
                for a, b in zip(face, (*face[1:], face[0]))
            )
            assert set(edges.values()) == {2}
    for vertices, _, _ in m.blocks["water"]:
        assert len(np.unique(vertices[:, 2])) == 2


@pytest.mark.parametrize("axis", ["x", "y"])
def test_terrace_region_rebuild_cannot_move_neighbors(axis):
    areas = [area("paddy", "west", 0.32), area("forest", "east", 0.68)]
    plan = dict(
        size=[175, 202, 75], axis=axis, form="valley", water="stream", areas=areas
    )
    shape = dict(rise=0.5, width=0.08, bend=0.28)

    def render(rows, water="water"):
        model, state = land_regions.build(plan, shape, rows, 55, water)
        asset, _ = model.pack("terrain", "openland")
        components.validate(asset.mesh["components"], len(asset.mesh["indices"]))
        assert set(state["signatures"]) == {"water", "land1", "land2"}
        return state

    old = render(areas)
    evidence = old["measurements"]
    assert evidence["buildings"] == 0 and evidence["terraces"] >= evidence["fields"] > 0
    assert evidence["terraceReliefM"] > 1 and evidence["streamWanderM"] > 10
    assert evidence["pathCells"] == evidence["fields"] and evidence["pathLengthM"] > 0
    replacement = deepcopy(areas)
    replacement[0].update(use="meadow")
    new = render(replacement)
    land_regions.unchanged(old, new, "land1")
    assert not new["measurements"].get("fields")
    with pytest.raises(Invalid):
        land_regions.unchanged(old, new, "land2")
    with pytest.raises(Invalid):
        land_regions.unchanged(old, old, "land1")
    land_regions.unchanged(new, render(replacement, "navy"), "water")


@pytest.mark.parametrize("use", ["orchard", "sand"])
def test_dry_district_geometry(use):
    a = area(use)
    a["detail"].update(trees="palm", irrigation=True)
    open_land.check_detail(a["detail"])
    m, stats = open_land.district(a, 423, 90, 66)
    w = World("干旱地块", [90, 66, 10], "室外")
    w.define("land", m)
    w.put("land", [45, 33, 0], "world", kind="item_land")
    SceneCheck().run(w.scene())
    if use == "orchard":
        assert (
            stats["trees"] > 40
            and stats["channelLengthM"] > 90
            and stats["plantingRows"] == 6
        )
    else:
        assert stats["sandAreaM2"] == 90 * 66 and "water" not in m.blocks


def test_water_scope_and_crossing_ownership():
    water = dict(water="any", zone="free", items=[], adjacent=["商店"])
    assert not waterfront.needs_water(water)
    assert (
        site.base_choice(dict(waterfront=water, size=[130, 122, 42]), {})["kind"]
        == "plain"
    )
    span = dict(name="木桥", material="oak")
    request = dict(water, water="river", crossing=span)
    brief = waterfront.check(request, "河上有木桥和商店")
    assert waterfront.needs_water(brief)
    rows = [dict(name="木桥"), dict(name="木桥客栈")]
    assert waterfront.land_only(brief, rows) == rows[1:]
    waterfront.compatible(brief, rows[1:])
    with pytest.raises(Invalid):
        waterfront.compatible(brief, rows)
    with pytest.raises(Invalid):
        waterfront.check(request, "岸边有商店")


@pytest.mark.parametrize(
    "body,features",
    [("rect", ["highPoint", "court"]), ("stilt", ["highPoint"]), ("stilt", [])],
)
def test_building_section_fallback_preserves_requirements(body, features):
    brief = section.check(dict(reason="主厅", body=body, cap="hip", features=features))
    variants = section.fallback(brief)["variants"]
    section.enforce(variants, brief)
    wings = variants[0]["wings"]
    assert section.has_court(wings) == ("court" in features)
    assert section.has_tower(wings) == ("highPoint" in features)
    assert wings[0][-1] == body
    if features:
        with pytest.raises(Invalid):
            section.enforce([dict(wings=wings[:1])], brief)


def test_constrained_dining_preserves_seats_and_counter():
    recipe = setup([])
    r = recipe["subdivision"]["level1"][0]
    r.update(
        boundsM=[-3.617141, -1.105864, 0.217141, 2.575864],
        fixture="dining",
        suite=["reception"],
        quantities=[2, 1],
        opening="open",
        northDoor=False,
        arrangement="paired",
        capacityFirst=True,
        capacity=[dict(kit="dining", groups=2)],
        anchors=[["reception", "any"]],
    )
    for protected in [dict(r, anchors=[["reception", "north"]]), dict(r, capacity=[])]:
        interior_design.fit_service(protected)
        assert "serviceSlots" not in protected
    interior_design.fit_service(r)
    assert [row[0] for row in r["serviceSlots"]] == ["dining", "dining", "reception"]
    c = components.restore(recipe)
    preflight(c)
    assert sum("/dining" in p and "/seat" in p for p in c.index.paths) == 8
    assert any("/reception1/top" in p for p in c.index.paths)


def test_independent_space_must_be_delivered_as_a_room():
    from wb import furniture_brief

    text = "大厅旁有独立更衣室"
    row = dict(name="更衣室", level=1, separate=True, quote="独立更衣室")
    needs = furniture_brief.spaces([row], text, 1)
    room = dict(name="更衣室", opening="door", id="level1/room2")

    def passed(r):
        return furniture_brief.space_checks(dict(level1=[r]), needs)[0]["passed"]

    assert passed(room)
    assert not passed(dict(room, name="大厅兼更衣室"))
    assert not passed(dict(room, opening="open"))
    with pytest.raises(Invalid):
        furniture_brief.spaces([dict(row, name="厨房")], text, 1)


@pytest.mark.parametrize("horizontal", [True, False])
def test_opposite_river_banks_require_actual_water_and_bridge(horizontal):
    import shapely as sh

    from wb.urban.adjacency import opposite

    water = sh.box(-6, -80, 6, 80) if horizontal else sh.box(-80, -6, 80, 6)
    free = sh.box(-80, -80, 80, 80).difference(water.buffer(5))
    a, b = dict(size=[21, 10, 12]), dict(size=[11, 19, 15])
    span = dict(ends=[[-8, 0], [8, 0]] if horizontal else [[0, -8], [0, 8]], widthM=6)
    args = a, b, [(40, 40), (45, 45)], free, water
    assert opposite(*args, []) is None
    pads = opposite(*args, [span])
    assert pads and all(free.covers(pad) for _, pad in pads)
    assert sh.LineString([pos[1:3] for pos, _ in pads]).crosses(water)
