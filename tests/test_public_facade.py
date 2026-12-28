"""PublicFacade-1. Local ENU metres. Tests cover replay and actual aperture probes."""

from copy import deepcopy

import numpy as np
import pytest

from wb import architecture, components, public_facade
from wb.common import Invalid
from wb.geometry import BlenderBuilder, detect
from wb.scene import candidate_pairs

PLAN = dict(
    levels=3,
    bays=9,
    sides=3,
    door=True,
    windows=True,
    trim="classic",
    roof="parapet",
    wall="ivory",
    accent="oak",
    roofColor="tile",
    floor="oak",
    stairs="east",
    rooms=[],
)
NAMES = {
    "教学楼": "work",
    "科技园研究中心": "research",
    "城市图书馆": "hall",
    "北岸学生宿舍": "housing",
    "职工餐厅": "commons",
    "室内体育馆": "sport",
}


def _recipe(name, *, rooms=False, elevation="plain"):
    item = dict(
        name=name, publicSite="现代公共园区", detail="与南侧宿舍和食堂之间有一条步道"
    )
    plan = deepcopy(PLAN)
    if rooms:
        plan["rooms"] = ["empty"] * plan["levels"]
    spec = public_facade.select(item, "", plan)
    plan["roofColor"] = public_facade.roof_color(spec, item, "", plan)
    return dict(
        version=architecture.VERSION,
        plan=plan,
        publicFacade=spec,
        sizeM=[30, 12, 12],
        strategy=dict(elevation=elevation),
        clearanceM=0.3,
    )


@pytest.mark.parametrize("name,role", NAMES.items())
def test_independent_programmes_replay_without_touching_inside(name, role):
    recipe = _recipe(name, rooms=True)
    assert recipe["publicFacade"]["role"] == role
    rebuilt = components.restore(recipe)
    assert rebuilt.cells == components.restore(deepcopy(recipe)).cells
    original = components.restore(
        {k: v for k, v in recipe.items() if k != "publicFacade"}
    )
    for c in (rebuilt, original):
        assert c.counts["door"] == 1 and c.counts["window"] == 71
    assert original.index.links == rebuilt.index.links
    assert [cell for cell in rebuilt.cells if cell[0].startswith("level")] == [
        cell for cell in original.cells if cell[0].startswith("level")
    ]
    assert any("/door1/canopy" in path for path in rebuilt.index.paths)
    assert any("/window1/trim" in path for path in rebuilt.index.paths)
    assert rebuilt.cells != original.cells


@pytest.mark.parametrize("elevation", ["plain", "pilasters", "fins", "illuminated"])
def test_all_elevations_stay_in_reserved_envelope(elevation):
    for name in NAMES:
        recipe = _recipe(name, elevation=elevation)
        c = components.restore(recipe)
        bounds = {
            i: (
                np.array(row[3:6]) - np.array(row[6:9]) / 2,
                np.array(row[3:6]) + np.array(row[6:9]) / 2,
            )
            for i, row in enumerate(c.cells)
        }
        assert np.min(list(bounds.values()), axis=(0, 1)) == pytest.approx(
            [-15, -6, 0], abs=2e-6
        )
        assert np.max(list(bounds.values()), axis=(0, 1)) == pytest.approx(
            [15, 6, 12], abs=2e-6
        )
        for i, j in candidate_pairs(bounds):
            q, s = bounds[i], bounds[j]
            assert min(np.minimum(q[1], s[1]) - np.maximum(q[0], s[0])) <= 3e-6


def test_preserves_restricted_styles_and_explicit_roof_colors():
    item = dict(name="实验小学教学楼", publicSite="当代", detail="采光走廊")
    for text in ("维多利亚建筑", "全部纯色", "不要雨棚"):
        assert public_facade.select(item, text, PLAN) is None
    assert public_facade.select(dict(item, publicSite=""), "", PLAN) is None
    assert public_facade.select(item, "", dict(PLAN, windows=False)) is None
    spec = public_facade.select(item, "", PLAN)
    assert spec["role"] == "work"
    assert public_facade.roof_color(spec, item, "必须使用红瓦", PLAN) == "tile"
    assert public_facade.roof_color(spec, item, "", dict(PLAN, roof="hip")) == "tile"
    assert public_facade.roof_color(spec, item, "", PLAN) != "tile"
    with pytest.raises(Invalid):
        components.restore(
            dict(
                _recipe("教学楼"),
                publicFacade=dict(version=public_facade.VERSION, role="unknown"),
            )
        )


def test_shared_palette_overrides_role_tones_and_roof_defaults():
    item = dict(name="教学楼", publicSite="现代公共园区")
    shared = dict(accent="oak", roofColor="tile")
    spec = public_facade.select(item, "", PLAN, shared)
    assert public_facade.roof_color(spec, item, "", PLAN, shared) == "tile"
    recipe = _recipe("教学楼")
    recipe["plan"].update(shared)
    c = components.restore(dict(recipe, publicFacade=spec))
    assert not any(row[2] == "cobalt" for row in c.cells)
    assert any(row[2] == "cobalt" for row in components.restore(recipe).cells)


@pytest.mark.skipif(not detect(), reason="requires Blender")
def test_real_building_shell_keeps_probes_and_replays_editable_parts():
    recipe = _recipe("教学楼", rooms=True, elevation="fins")
    c = components.restore(recipe)
    asset, slots, report = architecture.realize(
        c, BlenderBuilder(detect()), lambda: True
    )
    assert report["probes"] == len(c.rays) > 144
    assert report["blocked"] == report["overlaps"] == 0
    bound = components.attach(c, asset)
    assert bound.mesh["components"]["spans"]
    assert set(slots) >= {"cobalt", "oak", "glass", "ivory"}
