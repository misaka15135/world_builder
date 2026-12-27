"""MapRidges-1. Verify actual local meshes against map grades and clearances."""

import numpy as np
import pytest
import shapely as sh

from wb.game_map.fabric import Districts
from wb.game_map.ridges import build
from wb.geometry import validate_mesh
from wb.scene import solids


def valley(size, water, seed):
    anchors = dict(town="saloon", mine="mine", ranch="barn")
    districts = [dict(role=role, name=role) for role in anchors]
    recipe = dict(
        plan=dict(
            size=size,
            name="Red Valley",
            density="balanced",
            water=water,
            theme="frontier",
            districts=districts,
        ),
        site=dict(wave=[-4, 1, -3, 1, 4, -1, 3], riseM=31, skew=0.6, seed=seed),
        traffic=dict(
            avenueM=7, order=list(anchors), turn=0.85, loopName="Loop", cutName="Pass"
        ),
        art=dict(trees="pine", surface="sand", accent="clay"),
        zones={
            k: dict(anchor=name, variant=1, name=k, signature="red")
            for k, name in anchors.items()
        },
    )
    f = Districts(recipe)
    f.terrain()
    f.landmarks()
    return f


@pytest.mark.parametrize(
    "size,water,seed",
    [
        ([320, 320], "coast", 732),
        ([1600, 1600], "river", 127),
        ([360, 900], "dry", 913),
    ],
)
def test_ridge_clearance_and_grade(size, water, seed):
    f = valley(size, water, seed)
    n = f.net
    existing = set(f.units)
    build(f)
    entries = set(f.units) - existing
    assert entries
    boxes = {k: sh.box(*obj["bounds"]) for k, obj in f.units.items()}
    all_ids = list(boxes)
    occupied = sh.STRtree(list(boxes.values()))
    count = 0
    frontage = [0.0, 0.0]
    banks = ramps = 0
    for k in entries:
        obj, key, _ = f.data.specs[k]
        box = boxes[k]
        assert [all_ids[i] for i in occupied.query(box)] == [k]
        assert n.bounds.contains(box)
        assert not n.reserved.intersects(box)
        assert not any(path.intersects(box) for path in f.paths)

        mesh, colors = f.data.catalog[key].buffers()
        xyz = validate_mesh(mesh, len(colors))
        assert solids(mesh, xyz)
        size_m = f.models[key]
        np.testing.assert_allclose(np.ptp(xyz, axis=0), size_m, atol=0.00001)
        count += len(mesh["indices"]) // 3

        world = xyz + obj["transform"]["translationM"]
        ground = np.interp(world[:, 1], n.levels, [n.height(y) for y in n.levels])
        clearance = world[:, 2] - ground
        # Every foot follows the same slope as the ground, to within 1 mm.
        assert clearance.min() >= 0
        base = world[clearance < 0.001]
        assert len(base) > 3
        assert np.ptp(base[:, 1]) >= size_m[1] - 0.001
        if np.ptp(base[:, 2]) > 1:
            ramps += 1
        if "loam" in colors:
            banks += 1
        if {"sand", "rust"} <= set(colors):
            frontage[int(world[:, 0].mean() > n.w / 2)] += size_m[1]
    assert 0 < count < 50_000
    assert min(frontage) > n.d * 0.5
    assert ramps >= 2
    assert bool(banks) == (water != "dry")


def test_custom_strata_use_the_specified_site_palette():
    f = valley([460, 440], "river", 187)
    f.plan.update(theme="custom")
    colors = dict(rock="gray", soil="stone", ground="turf", cap="snow")
    f.art.update(colors)
    existing = set(f.models)
    build(f)
    used = set()
    for key in set(f.models) - existing:
        mesh, entries = f.data.catalog[key].buffers()
        assert solids(mesh, validate_mesh(mesh, len(entries)))
        used.update(entries)
    assert used == set(colors.values())
