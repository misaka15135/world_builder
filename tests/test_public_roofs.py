"""PublicRoof-1. Local ENU metres. Actual openings and replayable roof sections."""

from copy import deepcopy

import numpy as np
import pytest

from wb import architecture, components, public_facade, public_roofs, roofline
from wb.geometry import BlenderBuilder, detect
from wb.scene import candidate_pairs

SAMPLES = {
    "教学楼": ("pavilion", 3),
    "实验楼": ("sheds", 3),
    "图书馆": ("lantern", 3),
    "学生宿舍": ("ridges", 3),
    "体育馆": ("span", 1),
    "餐厅": ("terrace", 2),
}


def _recipe(
    name, *, text="", size=(30, 16, 12), roof="parapet", levels=None, rooms=True
):
    n = levels or SAMPLES[name][1]
    item = dict(name=name, publicSite="当代建筑、有女儿墙和高侧窗")
    p = dict(
        levels=n,
        bays=7,
        sides=4,
        door=True,
        windows=True,
        trim="classic",
        roof=roof,
        wall="ivory",
        accent="oak",
        roofColor="slate",
        floor="oak",
        stairs="east",
        rooms=["empty"] * n if rooms else [],
    )
    spec = public_facade.select(item, text, p)
    public_roofs.reserve(spec, item, text, p, size, 2.8)
    return dict(
        version=architecture.VERSION,
        plan=p,
        publicFacade=spec,
        sizeM=list(size),
        strategy=dict(elevation="plain"),
        clearanceM=0.30,
    )


@pytest.mark.parametrize("name", SAMPLES)
@pytest.mark.parametrize("roof", ["parapet", "monitor"])
def test_roof_has_real_enclosed_volume_and_transmits_light(name, roof):
    recipe = _recipe(name, roof=roof)
    shape = recipe["publicFacade"]["roof"]
    assert shape["form"] == SAMPLES[name][0]
    c = components.restore(recipe)
    assert c.pitch >= (6.5 if name == "体育馆" else 3.25)
    assert c.pitch * c.p["levels"] + shape["riseM"] == pytest.approx(c.size[2])
    assert c.counts["clerestory"] >= 8 and c.counts["roofOpening"] >= 1
    assert (
        c.counts["window"] and c.counts["door"] and c.counts["levels"] == c.p["levels"]
    )
    assert "structure/roof/span1" in c.index.nodes
    assert any(cell[1] == "roofPost" and cell[8] > 0.26 for cell in c.cells)
    shell = deepcopy(recipe)
    shell["plan"].update(rooms=[], stairs="west")
    other = components.restore(shell)
    assert [row for row in c.cells if row[0] == "roof"] == [
        row for row in other.cells if row[0] == "roof"
    ]
    bounds = {
        i: (
            np.array(row[3:6]) - np.array(row[6:9]) / 2,
            np.array(row[3:6]) + np.array(row[6:9]) / 2,
        )
        for i, row in enumerate(c.cells)
    }
    assert np.min(list(bounds.values()), axis=(0, 1)) == pytest.approx(
        [-15, -8, 0], abs=3e-6
    )
    assert np.max(list(bounds.values()), axis=(0, 1)) == pytest.approx(
        [15, 8, 12], abs=3e-6
    )
    for i, j in candidate_pairs(bounds):
        a, b = bounds[i], bounds[j]
        assert min(np.minimum(a[1], b[1]) - np.maximum(a[0], b[0])) <= 3e-6


def test_hard_roof_requests_low_headroom_and_old_recipes():
    for text in ("教学楼用平顶", "统一单坡屋面", "四米层高", "flat roof"):
        assert "roof" not in _recipe("教学楼", text=text)["publicFacade"]
    assert "roof" not in _recipe("教学楼", size=(30, 16, 10.95))["publicFacade"]
    assert "roof" not in _recipe("体育馆", size=(30, 16, 7.6))["publicFacade"]
    assert "roof" not in _recipe("剧院", size=(30, 16, 6.2), levels=1)["publicFacade"]
    legacy = _recipe("教学楼")
    del legacy["publicFacade"]["roof"]
    old = components.restore(legacy)
    assert old.pitch == pytest.approx((12 - 0.98) / 3)
    assert not old.counts["roofOpening"]
    changed = _recipe("教学楼")
    changed["plan"]["roof"] = "gable"
    assert not components.restore(changed).counts["roofOpening"]


def test_displaced_monitor_pendant_measures_the_actual_slab_and_cap():
    c = components.restore(_recipe("实验楼", roof="monitor"))
    c.wings = {"projectionM": 12}
    c.projection = 12
    c.size[1] += 12
    for row in c.cells:
        if row[0] == "roof":
            row[4] += 6
    ceiling = c.pitch * 3
    assert roofline.suspension(c, ceiling, 0, -1, 0.016, 0.016) == pytest.approx(
        0, abs=2e-6
    )
    high = roofline.suspension(c, ceiling, 0, 8, 0.016, 0.016)
    assert high >= 1.08
    assert roofline.suspension(c, c.pitch, 0, 8, 0.016, 0.016) == 0
    assert any(
        cell[0] == "roof" and abs(cell[5] - cell[8] / 2 - ceiling - high) < 2e-6
        for cell in c.cells
    )


@pytest.mark.skipif(not detect(), reason="requires Blender")
@pytest.mark.parametrize("name", ["实验楼", "图书馆", "体育馆"])
def test_blender_validates_the_clear_openings_and_selectable_roof(name):
    recipe = _recipe(name, roof="monitor")
    c = components.restore(recipe)
    asset, _, report = architecture.realize(c, BlenderBuilder(detect()), lambda: True)
    assert report["blocked"] == report["overlaps"] == 0
    assert report["probes"] == len(c.rays)
    bound = components.attach(c, asset)
    assert any(
        path.startswith("structure/roof/span1/")
        for path in bound.mesh["components"]["spans"]
    )
    recipe["overrides"] = {"structure/roof/span1": {"color": "zinc"}}
    edited = components.restore(recipe)
    assert all(
        edited.cells[i][2] == "zinc"
        for i in edited.index.members("structure/roof/span1")
    )
