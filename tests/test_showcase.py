"""Regression coverage for large layouts and per-instance finishes."""

import struct
from itertools import combinations

import numpy as np

from wb.common import decode
from wb.parametric.kit import Mesh, World
from wb.scene import candidate_pairs, overlap


def test_sweep_matches_exhaustive_order():
    rng = np.random.default_rng(42)
    bounds = {}
    for i in range(150):
        low = rng.integers(0, 20, 3).astype(float)
        bounds[str(i)] = low, low + rng.integers(1, 10, 3)
    bounds["thin"] = np.ones(3), np.array([1.00000001, 12, 15])
    expected = [
        (a, b) for a, b in combinations(bounds, 2) if overlap(bounds[a], bounds[b])
    ]
    assert list(candidate_pairs(bounds)) == expected


def test_material_variants_reuse_geometry(tmp_path):
    model = World("变体", [6, 3, 4], "测试")
    mesh = Mesh()
    mesh.box("cream", (0, 0, 1), (1, 1, 2))
    model.define("house", mesh)
    model.put("house", (1, 1, 0), "world")
    model.put("house", (4, 1, 0), "world", colors={"cream": "rose"})
    model.build(tmp_path / "Town")
    data = (tmp_path / "Town/Town.glb").read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    g = decode(data[20 : 20 + length])
    first, second = (m["primitives"][0] for m in g["meshes"])
    assert first["attributes"] == second["attributes"]
    assert first["indices"] == second["indices"]
    assert first["material"] != second["material"]
