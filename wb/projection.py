"""Projection-1. ENU metres, horizontal FOV in degrees, opaque mesh ID buffer."""

import numpy as np

from .urban.observer import paint


def clip(tri, colors, near=0.17):
    """Cut crossing faces at the near plane without losing the triangles underfoot."""
    mask = tri[:, :, 2] >= near
    keep = mask.all(axis=1)
    pieces = []
    tint = []
    for i in np.flatnonzero(mask.any(axis=1) & ~keep):
        polygon = []
        for j in range(3):
            a, b = tri[i, j - 1], tri[i, j]
            if mask[i, j - 1] != mask[i, j]:
                polygon.append(a + (b - a) * ((near - a[2]) / (b[2] - a[2])))
            if mask[i, j]:
                polygon.append(b)
        for j in range(2, len(polygon)):
            pieces.append([polygon[0], polygon[j - 1], polygon[j]])
            tint.append(colors[i])
    if not pieces:
        return tri[keep], colors[keep]
    return np.concatenate((tri[keep], pieces)), np.concatenate((colors[keep], tint))


def raster(meshes, eye, aim, width=720, hfov=78, span=None):
    height = round(width * 0.60)
    ids = np.zeros((height, width), dtype=np.int32)
    depth = np.full_like(ids, -np.inf, dtype=float)
    glow = np.zeros_like(ids, dtype=bool)
    rgb = np.empty((height, width, 3), dtype=np.uint8)
    rgb[:] = [184, 214, 235]
    direction = np.subtract(aim, eye, dtype=float)
    direction /= np.linalg.norm(direction)
    right = np.cross(direction, [0, 0, 1])
    if np.linalg.norm(right) < 1e-7:
        right = np.array([1.0, 0.0, 0.0])
    right /= np.linalg.norm(right)
    basis = np.stack([right, np.cross(right, direction), direction], axis=1)
    for i, (_, tri, colors) in enumerate(meshes, 1):
        frame = (tri - eye) @ basis
        if span:
            frame[:, :, :2] *= width / span
            frame[:, :, 2] *= -1
        else:
            frame, colors = clip(frame, colors)
            if not len(frame):
                continue
            frame[:, :, 2] = 1 / frame[:, :, 2]
            frame[:, :, :2] *= (
                frame[:, :, 2:] * width / (2 * np.tan(np.radians(hfov / 2)))
            )
        frame[:, :, :2] += [width / 2, height / 2]
        paint(frame, colors, i, depth, rgb, ids, glow, np.zeros(len(colors), bool))
    return rgb[::-1], ids[::-1]


def view(meshes, eye, aim, width=720, hfov=78, span=None):
    rgb, ids = raster(meshes, eye, aim, width, hfov, span)
    counts = np.bincount(ids.ravel())
    return rgb, {
        meshes[i - 1][0]["id"]: int(counts[i]) for i in np.flatnonzero(counts) if i
    }


def shade(tri, rgb):
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    diffuse = np.maximum(
        0,
        n
        @ np.array([-0.42, -0.55, 0.72])
        / np.maximum(np.linalg.norm(n, axis=1), 1e-9),
    )
    lit = np.clip(rgb * (0.55 + 0.72 * diffuse[:, None]), 0, 1)
    return ((lit ** (1 / 2.2)) * 255).astype(np.uint8)
