"""LandmarkShell-1. Local metric geometry, retained shells and Blender apertures."""

import numpy as np
import pytest

from tests.test_architecture import BASE
from wb import components, inherited, landmark, landmark_skin, static_building
from wb.architecture import Construction, realize
from wb.component_edit import preflight
from wb.geometry import Asset, BlenderBuilder, detect, validate_mesh
from wb.scene import candidate_pairs, trs
from wb.urban import envelope


def construct(style, size, levels):
    plan = dict(
        BASE, levels=levels, bays=7, sides=6, roof="flat", rooms=["empty"] * levels
    )
    return Construction(plan, size, landmark_facade=style, clearance=0.05).make()


@pytest.mark.parametrize("style", landmark_skin.STYLES)
@pytest.mark.parametrize("roof,cap", [("flat", 0.28), ("parapet", 0.98)])
def test_landmark_crown_keeps_extent_and_lantern_clear(roof, cap, style):
    c = Construction(dict(BASE, roof=roof), [56, 44, 12], landmark_facade=style)
    z = c.pitch * c.p["levels"]
    c.layer = "roof"
    assert landmark_skin.crown(c, z)
    bounds = np.array(list(preflight(c).values()))
    np.testing.assert_allclose(np.ptp(bounds, axis=(0, 1)), [56, 44, cap], atol=2e-6)
    assert {"curb", "coping", "roofPost", "transomBar", "fin"} <= c.tools
    assert all(v[2] != "tile" for v in c.cells)
    assert sum(v[2] == "display_glass" for v in c.cells) == 1
    # No full slab below the skylight, even on a shallow flat cover.
    for layer, tool, _, x, y, _, w, d, *_ in c.cells:
        assert layer == "roof"
        if tool == "cornice":
            assert abs(x) >= w / 2 or abs(y) >= d / 2


def test_standard_roofs_and_retained_shells_use_the_original_builder():
    for style, roof in (
        (None, "flat"),
        ("retained", "parapet"),
        ("glass", "monitor"),
        ("frame", "hip"),
    ):
        c = Construction(dict(BASE, roof=roof), [36, 30, 12], landmark_facade=style)
        assert not landmark_skin.crown(c, c.pitch * c.p["levels"])
        assert not c.cells


@pytest.mark.parametrize("style", landmark_skin.STYLES)
def test_native_skin_edit_preserves_openings_and_other_parts(style):
    c = construct(style, [36, 30, 13.78], 3)
    preflight(c)
    assert c.counts["door"] == 1
    assert c.counts["window"] == 2 * (7 + 6) * 3 - 1
    for kind in ("door", "window"):
        assert sum(ray[0] == kind for ray in c.rays) == 2 * c.counts[kind]
    assert {"mullion", "transom", "glazing", "course", "canopy"} <= c.tools
    key = next(
        path
        for path, cell in zip(c.index.paths, c.cells)
        if path.startswith("structure/facade/east/level2/") and cell[1] == "mullion"
    )
    recipe = dict(plan=c.p, sizeM=c.size, clearanceM=c.clearance, landmarkFacade=style)
    assert components.restore(recipe).cells == c.cells
    edited = components.restore(dict(recipe, overrides={key: dict(color="copper")}))
    preflight(edited)
    assert components.difference(c, edited) == [key]
    assert c.rays == edited.rays


@pytest.mark.skipif(not detect(), reason="Local Blender unavailable")
@pytest.mark.parametrize(
    "style,size,levels", [("glass", [94, 72, 22.28], 4), ("arcade", [44, 36, 18], 3)]
)
def test_real_blender_apertures_and_editable_components(style, size, levels):
    c = construct(style, size, levels)
    preflight(c)
    asset, slots, report = realize(c, BlenderBuilder(detect()), lambda: True)
    assert report["blocked"] == report["overlaps"] == 0
    assert "display_glass" in slots
    assert len(components.binding(c, asset.mesh)["spans"]) == len(c.cells)


@pytest.mark.parametrize("style", landmark_skin.STYLES)
def test_city_facades_fit_normalised_envelope_and_leave_unbroken_core(style):
    spec = dict(sizeM=[64, 52, 21], levels=4, facade=style)
    recipe = envelope.landmark_recipe(spec)
    model = envelope.budgeted(recipe, 4, False, 3000000)
    assert {"wall", "window", "pane"} <= set(model.blocks)
    assert len(model.blocks["wall"]) == 1
    bounds = {}
    for rows in model.blocks.values():
        for vertices, _, _ in rows:
            bounds[len(bounds)] = vertices.min(0), vertices.max(0)
    assert 1000 < len(bounds) * 12 < 50000
    np.testing.assert_allclose(
        np.min(list(bounds.values()), axis=(0, 1)), [-0.5, -0.5, 0]
    )
    np.testing.assert_allclose(
        np.max(list(bounds.values()), axis=(0, 1)), [0.5, 0.5, 1]
    )
    for i, j in candidate_pairs(bounds):
        a, b = bounds[i], bounds[j]
        assert min(np.minimum(a[1], b[1]) - np.maximum(a[0], b[0])) <= 1e-7
    asset, _ = model.pack("city_test", "compose")
    xyz = np.reshape(asset.mesh["positions"], (-1, 3)) * spec["sizeM"]
    assert landmark_skin.measured_core(asset.mesh, xyz) is not None
    xyz[-1, 2] += 0.10
    assert landmark_skin.measured_core(asset.mesh, xyz) is None


def test_activity_controls_aperture_area_independent_of_style_or_floor_index():
    uses = [
        dict(level=i, activities=[dict(kit=kit, areaM2=650)])
        for i, kit in enumerate(("reading", "proscenium", "examBed"), 1)
    ]
    spec = dict(sizeM=[36, 26, 15], levels=3, facade="frame", floors=uses)
    before = envelope.landmark_recipe(spec)
    assert before["daylight"] == ["open", "controlled", "private"]
    assert before == envelope.landmark_recipe(before)
    model = envelope.build(before, 3, False)
    # Measure the first two upper floors' actual window heights, excluding
    # the glazing on the roof lantern.
    panes = [v for key in ("pane", "window") for v, _, _ in model.blocks[key]]
    heights = [
        max(np.ptp(v[:, 2]) for v in panes if lo < v[:, 2].mean() < hi)
        for lo, hi in ((0, 0.3), (0.3, 0.6), (0.6, 0.95))
    ]
    assert heights[1] < heights[2] < heights[0]
    uses[0]["level"], uses[1]["level"] = 2, 1
    assert envelope.landmark_recipe(spec)["daylight"] == [
        "controlled",
        "open",
        "private",
    ]


def test_large_arcade_keeps_floor_count_under_city_detail_budget():
    size = [140, 115, 45.28]
    recipe = envelope.landmark_recipe(
        dict(sizeM=size, levels=9, facade="arcade", daylight=["controlled"] * 9)
    )
    model = envelope.budgeted(recipe, 4, True, 3_000_000)
    assert sum(12 * len(v) for v in model.blocks.values()) <= 50_000
    panes = [v for key in ("pane", "window") for v, _, _ in model.blocks[key]]
    assert len({v[:, 2].mean().round(5) for v in panes}) == 9
    asset, _ = model.pack("city_large", "compose")
    xyz = np.reshape(asset.mesh["positions"], (-1, 3)) * size
    lo, hi = landmark_skin.measured_core(asset.mesh, xyz)
    assert 9 in inherited.partition_levels(hi - lo - [0.28, 0.28, 0.18])["flat"]


def test_retained_shell_keeps_scheduled_levels_and_rotated_exterior():
    brief = landmark.brief(
        "设计一个大型商场，一层奢侈品、超市，二层服装，3层餐厅，4层电影院和台球厅"
    )
    asset, slots = landmark_skin.build(brief).pack("city_test", "compose")
    colors = dict(wall="stone", window="glass", pane="midglass", trim="limestone")
    obj = dict(
        id="item_landmark_0003",
        name="中心地标",
        parentId="root",
        kind="item_landmark",
        geometry={},
        materialSlots=[colors.get(k, k) for k in slots],
        transform=dict(trs([22, 15, 1], 0.4), scale=brief["sizeM"]),
    )
    data = dict(
        settings=dict(parametric=dict(landmarkPrograms={obj["id"]: brief})),
        rootId="root",
        objects=[dict(id="root", parentId=None, transform=trs([0, 0, 0])), obj],
    )
    assert static_building.landmark(data, obj) == brief
    assert static_building.landmark(data, dict(obj, id="item_landmark_0002")) is None
    size, metric, before = static_building.envelope(data, obj, asset)
    assert size == brief["sizeM"]
    meta, layers = inherited.carve(data, obj, asset, metric)
    assert brief["levels"] in inherited.partition_levels(meta["coreM"])["flat"]
    assert np.prod(meta["coreM"][:2]) > 0.9 * np.prod(size[:2])
    inside = Asset(
        dict(
            positions=[],
            normals=[],
            indices=[],
            parts=[],
            components=dict(nodes=[], spans={}, version=components.VERSION),
        ),
        "fixture",
        {},
    )
    recipe = {}
    outer, slots = inherited.join(inside, [], recipe, meta, layers)
    validate_mesh(outer.mesh, len(slots))
    obj.update(
        transform=metric, geometry=dict(architecture=recipe), materialSlots=slots
    )
    _, _, after = static_building.envelope(data, obj, outer)
    assert static_building.verify(before, after) < 1e-7


@pytest.mark.parametrize("style", landmark_skin.STYLES)
def test_native_programme_controls_clerestories_and_does_not_block_entrance(style):
    brief = landmark.brief("大型公共建筑，一层餐厅，二层病房，三层影厅")
    daylight = landmark_skin.daylight_plan(brief, 3)
    assert daylight == ["open", "private", "controlled"]
    recipe = dict(
        plan=dict(BASE, levels=3, bays=7, sides=6, roof="parapet", rooms=[]),
        sizeM=[54, 36, 16.9],
        clearanceM=0.05,
        landmarkFacade=style,
        landmarkDaylight=daylight,
    )
    c = components.restore(recipe)
    preflight(c)
    paths = [p for p, v in zip(c.index.paths, c.cells) if v[1] == "cladding"]
    assert len(paths) == 26
    assert all("/level3/" in p for p in paths)
    assert c.counts["door"] == 1 and c.counts["window"] == 77
