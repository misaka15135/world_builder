"""C2.52. StandDesign-1, OrchardRows-1, GallerySites-1. WIR-C2 ENU metres."""

import random
from copy import deepcopy

import numpy as np
import pytest

from tests.test_district_program import style
from tests.test_spatial_land import area
from wb import (
    geometry,
    land_regions,
    open_land,
    orchard_rows,
    stand_design,
    terraced_land,
)
from wb.common import Invalid
from wb.parametric.kit import Mesh
from wb.scene import solids
from wb.urban import gallery


def cell(i, j, z=1):
    pts = [
        (10 * i + 5 * a, 12 * j + 6 * b, z + 0.5 * a)
        for b in range(3)
        for a in range(3)
    ]
    return (10 * i + 5, 12 * j + 6, pts, (i, j))


def recipe():
    return dict(
        zones=[[1, 7, 1.6], [2, 5, 0.5]],
        heightM=6,
        spread=0.55,
        layers=4,
        understory="fern",
        hue="cool",
        season="green",
        reason="上坡留出林窗",
    )


def test_measurements_and_focus_identity():
    rows = [cell(i, j) for i in range(8) for j in range(6)]
    sites = stand_design.survey(rows, {(4, 2): [1]}, 8, True)
    assert len(sites) == 20 and any(r[-2] for r in sites) and any(r[-1] for r in sites)
    plan = stand_design.check(recipe(), sites, False)
    assert (
        stand_design.value(plan, *sites[0][1:3]) > 1.4
        and stand_design.value(plan, *sites[1][1:3]) < 0.7
    )
    for patch in [
        dict(zones=[[1, 2, 0.4], [2, 5, 1.5]]),
        dict(zones=[[1, 6, 0.3], [1, 6, 1.1]]),
        dict(layers=True),
        dict(zones=[[1, 9, 0.3], [21, 4, 1.5]]),
        dict(zones=[[1, 8, 1.3], [2, 5, 1.1]]),
        dict(heightM=22),
        dict(hue="spring"),
    ]:
        with pytest.raises(Invalid):
            stand_design.check(dict(recipe(), **patch), sites, False)
    assert (
        stand_design.check(dict(recipe(), heightM=0), sites, False, treeless=True)[
            "heightM"
        ]
        == 8
    )
    with pytest.raises(Invalid):
        stand_design.check(dict(recipe(), run=1), sites, True)


def test_joins_skip_transverse_paths_but_stop_at_grade_breaks():
    rows = [cell(0, j) for j in range(3)] + [cell(0, 3, 4), cell(0, 5, 4)]
    segments = orchard_rows.allocate(rows, 2)
    assert segments[(0, 0)][:2] == (True, False)
    assert segments[(0, 1)][:2] == (False, True)
    assert all(segments[0, k][:2] == (True, True) for k in (2, 3, 5))
    assert segments[(0, 0)][-1] == segments[(0, 1)][-1]
    cells = {v[3]: v[2] for v in rows}
    assert terraced_land.trail_evidence(cells)[
        "pathLengthM"
    ] - terraced_land.trail_evidence(cells, {rows[1][2][1]})[
        "pathLengthM"
    ] == pytest.approx(np.hypot(10, 1), abs=0.001)
    plots = stand_design.survey(rows, {}, 8, False)
    orchard = area("orchard")
    orchard["detail"].update(trees="broad", irrigation=True)
    orchard["habitat"] = stand_design.check(
        dict(recipe(), run=2, season="fruit"), plots, True
    )
    mesh = Mesh()
    for _, _, pts, k in rows:
        stats, _ = orchard_rows.build(
            mesh, random.Random(7), pts, orchard, open_land.plant, segments[k], 0.9
        )
        assert stats["trees"] and stats["channelLengthM"] > 0
    asset, slots = mesh.pack("grove", "openland")
    solids(asset.mesh, geometry.validate_mesh(asset.mesh, len(slots)))


def test_edit_replays_only_owned_stand():
    rows = [area("forest", "west", 0.6), area("meadow", "east", 0.4)]
    for r in rows:
        r["detail"].update(path=False)
    plan = dict(
        size=[88, 84, 35], axis="y", form="valley", water="stream", areas=deepcopy(rows)
    )
    shape = dict(rise=0.3, width=0.08, bend=0.24, landDesign=stand_design.VERSION)
    surveyed = {}
    open_land.landscape(plan, shape, rows, 55, survey=surveyed)
    assert len(surveyed) == 2 and not set(
        tuple(s[1:3]) for s in surveyed[0]
    ).intersection(tuple(s[1:3]) for s in surveyed[1])
    for i, r in enumerate(rows):
        r["habitat"] = stand_design.check(recipe(), surveyed[i], False)

    def build(areas):
        model, state = land_regions.build(plan, shape, areas, 55)
        model.pack("terrain", "openland")
        return state

    old = build(rows)
    edited = deepcopy(rows)
    stand_design.revise(
        rows[0],
        edited[0],
        dict(heightM=11, hue="deep", zones=[[1, 12, 0.2], [2, 20, 1.7]]),
    )
    land_regions.unchanged(old, build(edited), "land1")
    assert edited[0]["habitat"]["centers"][1] == surveyed[0][1][1:3] + [20, 1.7]
    for growth in [
        dict(centers=[]),
        dict(run=3),
        dict(zones=[[3, 7, 0.2], [2, 11, 1.6]]),
        dict(heightM=50),
    ]:
        with pytest.raises(Invalid):
            stand_design.revise(rows[0], edited[0], growth)
    edited[0]["use"] = "rock"
    stand_design.revise(rows[0], edited[0], None)
    assert "habitat" not in edited[0]


@pytest.mark.parametrize("window", ["slats", "bay", "ribbon"])
@pytest.mark.parametrize("dims", [(11, 7, 9), (23, 16, 40)])
def test_landing_request_controls_geometry_without_obstructing_passage(window, dims):
    plots = [[1, 11.3, 12.1, 15, 9, 15], [2, 47, 21, 38, 30, 50]]
    req = dict(priority=[[1, window, "copper", 5]], reason="步行入口")
    siting = gallery.check_sites(req, plots, 1)
    rows = [(0, *a[1:], None, j) for j, a in enumerate(plots)]
    r = dict(style(), siting=siting)
    assert gallery.select(rows, [r], 1) == {0}
    assert gallery.select(rows, [style()], 1) == {1}
    with pytest.raises(Invalid):
        gallery.check_sites(dict(req, priority=req["priority"] * 2), plots, 2)
    detail = gallery.dimensions(r, *dims)
    detail["arrival"] = gallery.preference(r, *plots[0][1:3])[1]
    asset, slots = gallery.mesh(r, *dims, detail).pack("gallery", "compose")
    assert "copper" in slots and "work_light" in slots
    xyz = geometry.validate_mesh(asset.mesh, len(slots))
    solids(asset.mesh, xyz)
    assert np.abs(xyz[:, :2]).max() <= 0.5
    tri = xyz[np.asarray(asset.mesh["indices"]).reshape(-1, 3)] * dims
    radius = dims[0] * 0.48 - 0.2
    low = [-radius, -0.65, detail["deckM"] + 0.01]
    high = [radius, 0.65, detail["deckM"] + 2.12]
    assert not np.any(((tri.max(axis=1) > low) & (tri.min(axis=1) < high)).all(axis=1))


def test_rock_placement_independent_of_species_and_tree_height():
    pts = cell(1, 1)[2]
    samples = stand_design.survey([cell(1, 1), cell(1, 2)], {}, 8, False)
    plan = stand_design.check(recipe(), samples, False)
    stones = []
    for species, h in (("mixed", 7), ("pine", 14)):
        mesh = Mesh()
        data = stand_design.stand(
            mesh,
            pts,
            dict(trees=species, density=1, rocks=1),
            61,
            (1, 1),
            open_land.plant,
            dict(plan, heightM=h),
            1.2,
            "forest",
            14,
            30,
        )
        assert data["trees"] and data["rocks"] == 1
        stones.append(
            next(
                mesh.blocks[key][0][0]
                for key in ("stone", "slate", "gray")
                if key in mesh.blocks
            )
        )
    assert np.array_equal(*stones)


def test_multi_site_explanations_cannot_override_plot_selection():
    plots = [[1, 40, 30, 17, 12, 36], [2, 67, 30, 18, 12, 36]]
    response = dict(
        priority=[[2, "ribbon", "ivory", 3], [1, "slats", "teal", 2]],
        reason=["近地标", "西晒"],
    )
    result = gallery.check_sites(response, plots, 2)
    assert result["reason"] == "近地标。西晒"
    assert [v["centerM"] for v in result["choices"]] == [[67, 30], [40, 30]]
    for reason in ["", "字" * 601, ["缺少理由"], {}]:
        with pytest.raises(Invalid):
            gallery.check_sites(dict(response, reason=reason), plots, 2)


def test_optional_layers_survive_an_unrelated_growth_edit():
    samples = stand_design.survey([cell(0, 0), cell(0, 1)], {}, 8, False)
    current = area("orchard")
    current["detail"].update(irrigation=True, cover="shrubs")
    current["habitat"] = stand_design.check(dict(recipe(), run=3), samples, True)
    after = dict(current, detail=area("orchard")["detail"])
    stand_design.revise(current, after, dict(hue="warm"))
    assert after["detail"] == current["detail"]
    after["detail"].update(cover="none", irrigation=False)
    stand_design.revise(current, after, None)
    assert not after["detail"]["irrigation"] and after["detail"]["cover"] == "none"
