"""StandMoves-1. Rigid translations of existing Stand-3 trees on ENU terrain (m)."""

import math
from copy import copy
from dataclasses import dataclass, replace

import numpy as np

from .common import Invalid, fields, require, vector
from .watershed import surface

VERSION = "StandMoves-1"
MARGIN = 0.09


class CellMargin(Invalid):
    """The terrain is plantable but the requested point fails the inset."""


@dataclass(frozen=True)
class Tree:
    root: tuple
    height: float
    spread: float
    blocks: tuple


def register(mesh, key, pts, n):
    """Transient index on one LandRegions layer. Excludes water, paths and fields."""
    if not hasattr(mesh, "stand_cells"):
        mesh.stand_cells = {}
        mesh.stand_trees = {}
        mesh.stand_size = n
    mesh.stand_cells[key] = pts


def trace(mesh, key, index, xyz, height, spread, start, *, verge=False):
    refs = tuple(
        (color, i)
        for color, rows in mesh.blocks.items()
        for i in range(start.get(color, 0), len(rows))
    )
    trees = mesh.verge_trees if verge else mesh.stand_trees
    trees[f"{key[0]}.{key[1]}.{index}"] = Tree(xyz, height, spread, refs)


def locate(cells, xy):
    """Invert the same eight affine triangles as open_land.patch and watershed.surface."""
    x, y = xy
    for key, pts in cells.items():
        if not (
            min(p[0] for p in pts) <= x <= max(p[0] for p in pts)
            and min(p[1] for p in pts) <= y <= max(p[1] for p in pts)
        ):
            continue
        for i in (0, 1, 3, 4):
            for edge in (i + 1, i + 3):
                a, b, c = (np.asarray(pts[j][:2]) for j in (i, edge, i + 4))
                s, t = np.linalg.solve(np.column_stack((b - a, c - a)), xy - a)
                if min(s, t, 1 - s - t) < -1e-8:
                    continue
                u = (i % 3 + t + (s if edge == i + 1 else 0)) / 2
                v = (i // 3 + t + (s if edge == i + 3 else 0)) / 2
                return key, float(u), float(v)
    raise Invalid("落点须在所选区可种植坡面内，不得移入步道、水面或其他分区")


def anchor(cells, xy):
    key, u, v = locate(cells, xy)
    if min(u, v, 1 - u, 1 - v) < MARGIN:
        raise CellMargin("落点太靠近格边，请核对地格局部轴和留边")
    return tuple(map(float, surface(cells[key], u, v)))


def relocate(layer, moves, size):
    """Copy only the moved blocks. A proposal is atomic and always relative to the draft."""
    fields(moves, "version trees")
    rows = moves["trees"]
    require(
        moves["version"] == VERSION and isinstance(rows, list) and 1 <= len(rows) <= 8,
        "只支持 StandMoves-1 的 1 至 8 处移植",
    )
    trees = getattr(layer, "stand_trees", {})
    roots = {k: t.root for k, t in trees.items()}
    changed = {}
    for row in rows:
        fields(row, "id fromM toXYM")
        key, xy = row["id"], row["toXYM"]
        require(
            isinstance(key, str)
            and key in trees
            and key not in changed
            and vector(row["fromM"])
            and vector(xy, 2)
            and math.dist(row["fromM"], trees[key].root) <= 1e-5,
            "树号重复、坐标无效或原树已变化，请重新测量",
        )
        root = anchor(layer.stand_cells, xy)
        require(math.dist(root[:2], roots[key][:2]) >= 0.25, "移植平距须至少 0.25 米")
        changed[key] = np.subtract(root, roots[key])
        roots[key] = root
    result = copy(layer)
    result.blocks = {c: blocks.copy() for c, blocks in layer.blocks.items()}
    result.stand_trees = trees.copy()
    for key, shift in changed.items():
        tree = trees[key]
        result.stand_trees[key] = replace(tree, root=roots[key])
        for other, pt in roots.items():
            if other != key:
                require(
                    math.dist(roots[key][:2], pt[:2])
                    >= 0.18 * (tree.height + trees[other].height) * tree.spread,
                    f"{key} 与 {other} 株距不足",
                )
        for color, index in tree.blocks:
            v, f, n = layer.blocks[color][index]
            moved = np.round(v + shift, 6)
            require(
                np.all(moved >= 0) and np.all(moved <= size), "移植树冠或树干越出场地"
            )
            result.blocks[color][index] = moved, f, n
    return result, {key: list(roots[key]) for key in changed}
