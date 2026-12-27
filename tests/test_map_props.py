"""MapProps-1. Static WIR geometry in local east/north/up metres."""

import json

import numpy as np
import pytest

from wb.game_map.props import SIZES, prop
from wb.geometry import validate_mesh
from wb.parametric.kit import COLORS, World
from wb.scene import solids


def _connected_to_ground(mesh):
    # Test each relief, leaf, wheel and panel individually. WIR validates
    # grouped materials, which alone cannot catch a detached part.
    components = []
    for blocks in mesh.blocks.values():
        for xyz, triangles, _ in blocks:
            indices = triangles.ravel()
            parts = [dict(first=0, count=len(indices), name="component")]
            components.extend(solids(dict(parts=parts, indices=indices), xyz))
    boxes = np.array([c.bounding_box() for c in components])
    low, high = boxes[:, :3], boxes[:, 3:]
    eps = 0.0001
    touch = (
        np.minimum(high[:, None], high) + eps >= np.maximum(low[:, None], low)
    ).all(2)
    reached = low[:, 2] <= eps
    while not reached.all():
        before = reached.copy()
        for i, j in np.argwhere(touch & reached[:, None] & ~reached[None, :]):
            if components[i].min_gap(components[j], 0.01) <= eps:
                reached[j] = True
            else:
                touch[i, j] = False
        assert (reached != before).any(), boxes[~reached]


@pytest.mark.parametrize("kind", list(SIZES))
def test_two_distinct_meshes_at_planned_size(kind):
    positions = []
    for variant in (0, 1):
        mesh, size = prop(kind, variant)
        asset, colors = mesh.pack("test")
        assert set(colors) <= COLORS.keys()
        assert len(colors) <= 8
        assert 80 <= len(asset.mesh["indices"]) // 3 <= 1000
        xyz = validate_mesh(asset.mesh, len(colors))
        width, depth, height = SIZES[kind]
        assert size == list(SIZES[kind])
        np.testing.assert_allclose(xyz.min(0), [-width / 2, -depth / 2, 0], atol=1e-6)
        np.testing.assert_allclose(
            xyz.max(0), [width / 2, depth / 2, height], atol=1e-6
        )
        _connected_to_ground(mesh)
        positions.append(asset.mesh["positions"])
    assert positions[0] != positions[1]


def test_props_round_trip_wir_and_export_glb(tmp_path):
    world = World("MapProps-1", [500, 500, 50], "Static specimen grid, ENU metres")
    for i, kind in enumerate(SIZES):
        for variant in (0, 1):
            key = f"prop{i}_{variant}"
            mesh, _ = prop(kind, variant)
            world.define(key, mesh)
            world.put(
                key,
                [i % 5 * 50 + 25, (i // 5 * 2 + variant) * 35 + 17, 0],
                "world",
                kind="item_prop",
            )
    folder = tmp_path / "gallery"
    world.build(folder)
    report = json.loads((folder / "report.json").read_bytes())
    assert report["assets"] == report["counts"]["item_prop"] == len(SIZES) * 2
    assert report["collision"] == "pass"
    assert (folder / "gallery.glb").read_bytes()[:4] == b"glTF"
