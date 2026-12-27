"""LightingTrial-1. One Architecture-1 leaf per trial, local ENU metres."""

import re
from copy import deepcopy

import numpy as np

from . import architecture, components
from .common import Invalid, canonical, digest, require
from .parametric.kit import EDIT_COLORS, FINISH_NAMES, surface

MAX_LEAVES = 96


def _choices(cell, text):
    """Return the existing choices and the actual rule limiting this leaf."""
    _, tool, key = cell[:3]
    if tool in ("opal", "shade") and key in ("opal", "work_light"):
        match = re.search(r"灯|发光|照明|乳白|opal|work_light|lamp|light", text, re.I)
        if match:
            return [], dict(lightMention=match.group())
        return ["work_light" if key == "opal" else "opal"], {}
    family = key.removeprefix("light_").removeprefix("dark_")
    if family not in FINISH_NAMES:
        return [], dict(noToneFamily=key)
    label = FINISH_NAMES[family]
    for token in (label, family, {"ebony": "黑檀", "walnut": "胡桃"}.get(family)):
        if token and token in text.lower():
            return [], dict(finishMention=token)
    return [k for k in (family, "light_" + family, "dark_" + family) if k != key], {}


def options(cell, text):
    return _choices(cell, text)[0]


def binding(result):
    recipe, (asset, slots) = result
    return digest(canonical([recipe, asset.id, slots]))


def _indexed(mesh):
    idx = np.asarray(mesh["indices"])
    vertices = np.column_stack(
        [np.reshape(mesh[k], (-1, 3)) for k in ("positions", "normals")]
    )
    vertices = vertices.astype(np.float64, copy=False)
    # Canonical WIR JSON emits -0.0 as 0. Preserve every nonzero bit.
    vertices[vertices == 0] = 0
    return vertices, idx


def geometry(mesh):
    """Compare actual triangles per leaf, independent of material batch ordering."""
    vertices, idx = _indexed(mesh)
    return {
        path: digest(vertices[idx[start : start + n]].tobytes())
        for path, (start, n) in mesh["components"]["spans"].items()
    }


class GeometryMismatch(Invalid):
    """Retain a bounded witness even when the rejected mesh is discarded."""

    def __init__(self, details):
        self.details = details
        super().__init__(
            f"改材质时实物几何或法线发生变化 · {details['kind']} · {details['firstLeaf']}"
        )


def _faces(corners):
    # Diagnostic only. Ignore face listing order and cyclic rotations, never winding.
    faces = []
    for triangle in corners.reshape(-1, 3, corners.shape[1]):
        a, b, c = map(tuple, triangle)
        faces.append(min((a, b, c), (b, c, a), (c, a, b)))
    return sorted(faces)


def check_geometry(old, new):
    """The strict ordered digest is the sole gate. Classify only after rejection."""
    before, after = geometry(old.mesh), geometry(new.mesh)
    if before == after:
        return before
    changed = sorted(
        k for k in before.keys() | after.keys() if before.get(k) != after.get(k)
    )
    path = changed[0]
    details = dict(
        version="LightingMismatch-1",
        sourceAsset=old.id,
        trialAsset=new.id,
        changedLeaves=len(changed),
        firstLeaf=path,
        sourceDigest=before.get(path),
        trialDigest=after.get(path),
        kind="membership",
    )
    if path in before and path in after:

        def corners(mesh):
            v, idx = _indexed(mesh)
            start, n = mesh["components"]["spans"][path]
            return v[idx[start : start + n]]

        a, b = corners(old.mesh), corners(new.mesh)
        details.update(cornerCounts=[len(a), len(b)])
        if len(a) != len(b):
            details["kind"] = "count"
        else:
            i = int(np.flatnonzero(np.any(a != b, axis=1))[0])
            details.update(firstCorner=i, xyzMNormal=[a[i].tolist(), b[i].tolist()])
            if _faces(a) == _faces(b):
                details["kind"] = "order"
            elif _faces(a[:, :3]) == _faces(b[:, :3]):
                details["kind"] = "normals"
            elif set(map(tuple, a[:, :3])) == set(map(tuple, b[:, :3])):
                details["kind"] = "triangles"
            else:
                details["kind"] = "vertices"
    raise GeometryMismatch(details)


def inspect(result, *, expected_overrides=None):
    recipe, (asset, slots) = result
    mesh = asset.mesh
    require(
        recipe.get("version") == architecture.VERSION
        and "components" in mesh
        and recipe.get("overrides", {}) == (expected_overrides or {})
        and "uv0" not in mesh
        and set(slots) <= EDIT_COLORS
        and digest(canonical(mesh)) == asset.id,
        "要求已绑定的纯色建筑且覆盖与本次操作相符",
    )
    c = components.restore(deepcopy(recipe))
    require(
        components.binding(c, mesh) == mesh["components"]
        and set(c.index.paths) == mesh["components"]["spans"].keys()
        and all(p["name"].endswith("/" + slots[p["slot"]]) for p in mesh["parts"]),
        "建筑配方、材质槽或构件实物已变化",
    )
    return c


def rebuild(result, path, color, builder, active):
    """Rebuild only a checked proposal from the original result. Never mutate it."""
    recipe, (old, _) = result
    updated = deepcopy(recipe)
    before = components.restore(updated)
    require(
        not updated.get("overrides") and path in before.index.paths, "需要原稿叶构件"
    )
    cell = before.cells[before.index.paths.index(path)]
    require(color in options(cell, ""), "不能替换材料种类或非灯具发光")
    updated["overrides"] = {path: dict(color=color)}
    c = components.restore(updated)
    require(components.difference(before, c) == [path], "饰面修改越界")
    asset, slots, report = architecture.realize(c, builder, active)
    asset = components.attach(c, asset)
    check_geometry(old, asset)
    require(
        asset.id != old.id
        and color in slots
        and all(
            p["name"].endswith("/" + slots[p["slot"]]) for p in asset.mesh["parts"]
        ),
        "改动未落实到网格",
    )
    # A pre-review draft has no prior evidence. Supply its fresh construction report.
    if "evidence" in updated:
        updated["evidence"]["layers"] = report["layers"]
    else:
        updated["evidence"] = report
    return updated, (asset, slots)


def catalog(c, groups, text, locked):
    result = {}
    for path, cell in zip(c.index.paths, c.cells):
        if path.rpartition("/")[0] not in groups:
            continue
        protected = [k for k in locked if components.within(path, k)]
        choices, restrictions = _choices(cell, text)
        if protected:
            restrictions["lockedPaths"] = protected
        result[path] = dict(
            material=cell[2],
            centerM=cell[3:6],
            choices=[] if protected else choices,
            restrictions=restrictions,
        )
    require(0 < len(result) <= MAX_LEAVES, f"请缩小观察范围至 1 至 {MAX_LEAVES} 个构件")
    return result


def palette(catalog):
    return {
        k: surface(k)
        for k in sorted(
            {m for row in catalog.values() for m in [row["material"], *row["choices"]]}
        )
    }
