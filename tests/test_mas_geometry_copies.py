"""Portable-2, WIR-C2. Isolated Blender meshes in building ENU metres."""

from copy import deepcopy

import numpy as np
import pytest

from tests import test_portable as cases
from tests.test_handoff import AUX, POINT
from tests.test_mas_geometry_bridge import save_reopen
from tests.test_mas_geometry_external import compile_rows, rows
from wb import (
    access,
    architecture,
    component_edit,
    components,
    geometry_bridge,
    handoff,
    portable,
)
from wb.common import Invalid, canonical, decode, digest


def surface_hash(triangles, normals):
    """Ignore face order and cyclic starts only. Preserve multiplicity and winding."""
    faces = np.concatenate([triangles, normals], axis=2).astype("<f8")
    keys = []
    for face in faces:
        a, b, c = (vertex.tobytes() for vertex in face)
        keys.append(min(a + b + c, b + c + a, c + a + b))
    return digest(b"".join(sorted(keys)))


def contact(triangles, left, right, axis):
    """Intersect two opposing, planar rectangular patches after bevel."""
    plane = triangles[left][:, :, axis].max()
    assert abs(plane - triangles[right][:, :, axis].min()) <= 3e-6
    patches = []
    for path in (left, right):
        faces = triangles[path]
        flat = faces[np.all(abs(faces[:, :, axis] - plane) < 3e-6, axis=1)]
        xy = np.delete(flat, axis, axis=2)
        lo, hi = xy.min((0, 1)), xy.max((0, 1))
        area = np.abs(np.linalg.det(xy[:, 1:] - xy[:, :1])).sum() / 2
        assert area == pytest.approx(np.prod(hi - lo))
        patches.append((lo, hi))
    low, high = zip(*patches)
    size = np.min(high, 0) - np.max(low, 0)
    assert min(size) > 0
    return round(float(np.prod(size)), 9)


def snapshot(folder, builder, recipe, model, kit):
    construction = components.restore(deepcopy(recipe))
    asset, slots, report = architecture.realize(construction, builder, lambda: True)
    assert report["overlaps"] == 0
    saved = save_reopen(
        folder, recipe, construction, components.attach(construction, asset), slots
    )
    measured, picked = portable.verify_pair(saved, model, kit, cases.PICKUP)
    assert [item["front"] for item in measured] == ["east", "east"]
    assert len(set(picked)) == 6
    mesh = saved[1].mesh
    xyz = np.asarray(mesh["positions"]).reshape(-1, 3)
    triangles = {
        path: xyz[mesh["indices"][start : start + n]].reshape(-1, 3, 3)
        for path, (start, n) in mesh["components"]["spans"].items()
    }
    assert set(triangles) == set(saved[0].index.paths)
    normals = np.asarray(mesh["normals"]).reshape(-1, 3)
    hashes = {}
    for path, (start, count) in mesh["components"]["spans"].items():
        indices = mesh["indices"][start : start + count]
        hashes[path] = surface_hash(triangles[path], normals[indices].reshape(-1, 3, 3))
    boxes = access.geometry(*saved)
    instances = []
    for source in (model, kit):
        for root, place, paths in portable.addresses(source):
            cells = portable.measure(source, place, paths, boxes)
            joint = geometry_bridge.check_roots(
                source["parts"], [], source["supportBridge"], cells
            )
            assert joint["arms"] == [2, 1]
            assert (joint["spanM"], joint["depthM"]) == (0.1336, 0.096)
            # Local +X points east on the table and north on the shelf.
            axis = 0 if place["front"] == "south" else 1
            a, b, link = paths
            feet = [contact(triangles, place["support"], p, 2) for p in (a, b)]
            ends = [
                contact(triangles, a, link, axis),
                contact(triangles, link, b, axis),
            ]
            instances.append(
                dict(root=root, place=place, joint=joint, feetM2=feet, endsM2=ends)
            )
    proof = dict(
        version=portable.BRIDGED,
        blender=report["blender"],
        assetHash=saved[1].id,
        axes="building ENU, joint local XYZ",
        units="m",
        overlaps=report["overlaps"],
        instances=instances,
        rawPositionsHash={k: digest(v.tobytes()) for k, v in triangles.items()},
        surfaceHash=hashes,
    )
    (folder / "mesh.json").write_bytes(canonical(proof))
    return saved, proof


@pytest.fixture(scope="module")
def pair(tmp_path_factory):
    folder = tmp_path_factory.mktemp("copies")
    built, builder, _ = cases.example.__wrapped__()
    boxes = access.geometry(*built[:2])
    site = portable.rects(boxes, POINT, "south")["1"]
    mounts = rows(reverse=True)
    parent = POINT.rpartition("/")[0]
    model = portable.package(
        compile_rows(mounts, site["limitM"]),
        [f"{parent}/portable1/module{i}" for i in range(1, 4)],
        [portable.anchor(POINT, "south", site["centerM"], boxes[POINT])],
        support_bridge=geometry_bridge.external(mounts),
    )
    source = portable.realize_source(built[0], model)
    stock = cases.order(model)
    kit = portable.copies(model, stock, access.fronts(source))
    trial, _ = handoff.construct(source, AUX, stock, kit=kit)
    recipe = dict(plan=trial.p, sizeM=trial.size, subdivision=trial.subdivision)
    return folder, builder, decode(canonical(recipe)), model, kit


def test_reopen_change_only_one_copied_beam(pair):
    folder, builder, recipe, model, kit = pair
    before, old = snapshot(folder / "original", builder, recipe, model, kit)
    changed = deepcopy(recipe)
    leaf = next(portable.addresses(kit))[2][2]
    component_edit.apply(changed, leaf, dict(bevelM=0.004))
    after, current = snapshot(folder / "edited", builder, changed, model, kit)
    assert components.difference(before[0], after[0]) == [leaf]
    x, y = old["surfaceHash"], current["surfaceHash"]
    assert x.keys() == y.keys() and [k for k in x if x[k] != y[k]] == [leaf]
    a, b = old["instances"], current["instances"]
    assert a[0] == b[0] and a[2] == b[2]
    assert a[1]["joint"] == b[1]["joint"] and a[1]["feetM2"] == b[1]["feetM2"]
    assert all(0 < v < u for u, v in zip(a[1]["endsM2"], b[1]["endsM2"]))
    assert "overrides" not in recipe


@pytest.mark.parametrize(
    "damage", ["no-source", "missing", "foreign", "order", "changed", "no-joint"]
)
def test_reopen_rejects_broken_source(pair, damage):
    _, _, recipe, _, _ = pair
    trial = deepcopy(recipe)
    main, aux = trial["subdivision"]["level1"]
    kit = aux["portableKit"]
    if damage == "no-source":
        del main["portableKit"]
    elif damage == "missing":
        kit["sourcePaths"][1] = "level1/missing/module2"
    elif damage == "foreign":
        kit["sourcePaths"][1] = POINT
    elif damage == "order":
        kit["sourcePaths"][1:] = reversed(kit["sourcePaths"][1:])
    elif damage == "changed":
        kit["parts"][1][-1] = "wine"
    else:
        del kit["supportBridge"]
    with pytest.raises(Invalid, match="主样件|supportBridge"):
        components.restore(trial)


def test_dangling_copy_and_independent_recipe(pair):
    _, _, recipe, model, kit = pair
    original = canonical(model)
    clone = portable.copies(model, cases.order(model), {cases.BAY: "east"})
    clone["supportBridge"].pop()
    clone["parts"][0][0] = "other"
    assert canonical(model) == original
    with pytest.raises(Invalid):
        portable.copies(clone, cases.order(model), {cases.BAY: "east"})
    for paths in (None, [], model["sourcePaths"][:1]):
        with pytest.raises(Invalid, match="来源"):
            portable.copies(
                dict(model, sourcePaths=paths), cases.order(model), {cases.BAY: "east"}
            )
    for leaf in next(portable.addresses(kit))[2]:
        trial = deepcopy(recipe)
        component_edit.apply(trial, leaf, dict(moveM=[0, 0, 0.004]))
        with pytest.raises(Invalid):
            components.restore(trial)
