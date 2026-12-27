"""Render-2. Exact urban pixel centres, shadow depth and visible landmark masks."""

import numpy as np

from wb.urban import observer


def test_large_landmark_preserves_subpixel_details_and_covered_pixels():
    rng = np.random.default_rng(17)
    h, w = 60, 90
    # Dense interior meshes contain narrow, oblique triangles and thin strips
    # spanning many pixels, in addition to subpixel fittings and roof panels.
    tri = rng.uniform(-10, 105, (1700, 3, 3))
    tri[:1200, 2] = tri[:1200, :2].mean(axis=1) + rng.normal(0, 0.02, (1200, 3))
    tri[:4] = [
        [[0, 0, 1], [80, 0, 1], [80, 0.00001, 1]],
        [[89, 59, 7], [89, 0, 7], [90, 59, 7]],
        [[3.2, 4.2, 1], [3.6, 4.2, 1], [3.4, 4.5, 1]],
        [[0, 0, 3], [0, 4, 3], [0, 6, 3]],
    ]
    tri = np.concatenate((tri, np.repeat(tri[2:3], 33000, axis=0)))
    mesh = tri.reshape(-1, 3)
    faces = np.arange(len(mesh)).reshape(-1, 3)
    keep = observer._sampled_faces(mesh, faces, w, h)
    assert keep[:2].tolist() == [0, 1] and not np.isin([2, 3], keep).any()
    assert len(keep) < 1700
    colors = rng.integers(256, size=(len(tri), 3), dtype=np.uint8)
    lit = rng.random(len(tri)) < 0.12

    def raster(rows, *, optimized=False, cover=False, shade=True):
        z = np.full((h, w), -np.inf)
        if cover:
            z[:, : w // 2] = 200
        ids = np.zeros((h, w), np.int32)
        glow = np.zeros((h, w), bool)
        rgb = np.zeros((h, w, 3), np.uint8)
        mask = np.zeros_like(glow)
        observer.paint(
            tri[rows],
            colors[rows] if shade else None,
            8,
            z,
            rgb,
            ids,
            glow,
            lit[rows],
            coverage=mask if optimized else None,
            spans=optimized,
        )
        return z, ids, glow, rgb, mask

    old = raster(slice(None), cover=True)
    new = raster(keep, optimized=True, cover=True)
    for a, b in zip(old[:-1], new[:-1], strict=True):
        np.testing.assert_array_equal(a, b)
    solo, ids, *_ = raster(slice(None))
    np.testing.assert_array_equal(new[-1], ids != 0)
    np.testing.assert_array_equal(raster(keep, optimized=True, shade=False)[0], solo)
