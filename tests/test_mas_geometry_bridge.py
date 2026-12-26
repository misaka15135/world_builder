"""Bridge-1, Portable-1, WIR-C2. Offline fixtures, local XYZ and building ENU, m."""

from copy import deepcopy

import numpy as np
import pytest

from tests import test_portable as cases
from tests.test_handoff import AUX, POINT
from wb import (
    access,
    architecture,
    assembly,
    assembly_draft,
    assembly_faces,
    component_edit,
    components,
    content_trials,
    geometry_bridge,
    handoff,
    portable,
    sample_tools,
    scene,
)
from wb.common import Invalid
from wb.parametric.kit import surface
from wb.project import Project

ROWS = [
    ["core", 0, "top", 0, 0, 0.10, 0.12, 0.17, "jade"],
    ["low", 1, "front", 0, -0.8, 0.04, 0.14, 0.024, "brass"],
    ["high", 1, "front", 0, 0.8, 0.04, 0.14, 0.024, "brass"],
    ["span", 2, "bridge", 3, 0.024, "brass"],
    ["end", 1, "back", 0, 0, 0.085, 0.065, "copper"],
]


@pytest.mark.parametrize("face", assembly_faces.AXES)
@pytest.mark.parametrize("tangent", [0, 1])
@pytest.mark.parametrize("reverse", [False, True])
def test_six_faces_both_axes_and_arm_orders(face, tangent, reverse):
    k, sign, a, b = assembly_faces.AXES[face]
    axis = (a, b)[tangent]
    # Lift the parent for bottom mounts.
    rows = [
        ["foot", 0, "top", 0, 0, 0.02, 0.02, 0.10, "iron"],
        ["base", 1, "top", 0, 0, 0.16, 0.16, 0.16, "jade"],
    ]
    size = [0.02] * 3
    size[k] = 0.08
    for i in (-1, 1):
        uv = [0.8, 0.8]
        uv[tangent] = i * 0.75
        rows.append([str(i), 2, face, *uv, *size, "brass"])
    first, second = (4, 3) if reverse else (3, 4)
    rows.append(["bar", first, "bridge", second, 0.02, "oak"])
    before = deepcopy(rows)
    expanded, radial = sample_tools.expand(rows)
    assert before == rows and len(expanded) == 5 and not radial
    limit = [0.75, 0.45, 0.37]
    state, parts, _ = assembly_draft.inspect(
        expanded, dict(limitM=limit), assembly.MATERIALS
    )
    assert state["valid"]
    cells = assembly.positions(parts, limit)
    assert cells[-1][axis + 3] == pytest.approx(0.085)
    assert cells[-1][k] - cells[1][k] == pytest.approx(sign * 0.15)
    info = geometry_bridge.measure(cells, 5, first, second, face, parts[-1][7])
    assert info["depthM"] == 0.06
    assert info["contactBoundsM2"] == [0.0004, 0.0004]


@pytest.mark.parametrize(
    "part,field,value",
    [
        (3, 1, True),
        (3, 2, "other"),
        (3, 3, 2),
        (3, 3, 5),
        (3, 4, 0.011),
        (3, 4, 0.13),
        (3, 4, float("nan")),
        (1, 1, 0),
        (1, 2, "left"),
        (1, 3, 0.1),
        (1, 4, 0.7),
        (1, 4, -2),
        (1, 6, 0.15),
        (2, 7, False),
        (0, 5, 0.02),
    ],
)
def test_invalid_links(part, field, value):
    rows = deepcopy(ROWS)
    rows[part][field] = value
    with pytest.raises(Invalid):
        sample_tools.expand(rows)


def test_radial_support_filled_gap_and_intrusion():
    for key in (0, 1, 2):
        rows = deepcopy(ROWS)
        del rows[key][6]
        with pytest.raises(Invalid, match="长方体"):
            sample_tools.expand(rows)
    rows = deepcopy(ROWS)
    rows[-1] = ["fill", 1, "front", 0, 0, 0.02, 0.03, 0.02, "iron"]
    with pytest.raises(Invalid, match="孔隙"):
        sample_tools.expand(rows)
    rows[-1] = rows[1].copy()
    expanded, _ = sample_tools.expand(rows)
    state, _, _ = assembly_draft.inspect(
        expanded, dict(limitM=[0.75, 0.45, 0.37]), assembly.MATERIALS
    )
    assert not state["valid"] and state["overlapsM"][0][:2] == [2, 5]


def test_row_count_dimension_diagnostic_and_single_edit():
    with pytest.raises(Invalid):
        sample_tools.expand(ROWS + [ROWS[0]])
    bad = deepcopy(ROWS)
    bad[3][4] = 0.004
    limits = sample_tools.limits(bad)
    assert [(v["part"], v["field"]) for v in limits] == [(4, 5)]
    assert (
        sample_tools.resize(bad, limits, dict(setM=[[4, 5, 0.024]], reason="厚度"))
        == ROWS
    )
    changed = ROWS[3].copy()
    changed[4] = 0.03
    reply = content_trials.single(
        dict(mounts=ROWS), dict(key="A", part=4, row=changed, reason="梁厚")
    )
    old, ids = sample_tools.expand(ROWS)
    new, revised_ids = sample_tools.expand(reply["mounts"])
    assert ids == revised_ids == [5]
    assert [i for i, (a, b) in enumerate(zip(old, new), 1) if a != b] == [4]
    assert new[3][6] == 0.03


def test_measure_requires_two_contacts_and_clear_outer_edge():
    rows, _ = sample_tools.expand(ROWS)
    limit = [0.75, 0.45, 0.37]
    _, parts, _ = assembly_draft.inspect(rows, dict(limitM=limit), assembly.MATERIALS)
    cells = [list(c) for c in assembly.positions(parts, limit)]
    with pytest.raises(Invalid, match="件号"):
        geometry_bridge.measure(cells, 4, 2, 0, "front", "top")
    cells[2][2] += 0.001
    with pytest.raises(Invalid, match="贴合"):
        geometry_bridge.measure(cells, 4, 2, 3, "front", "top")
    cells[2][2] -= 0.001
    cells[3][1] += 0.005
    with pytest.raises(Invalid, match="齐平"):
        geometry_bridge.measure(cells, 4, 2, 3, "front", "top")


def save_reopen(tmp_path, recipe, construction, asset, slots):
    size = list(construction.size)
    root = scene.empty_object("root", "root", "group", None, [0, 0, 0])
    obj = scene.empty_object(
        "item", "item", "item", "root", [size[0] / 2, size[1] / 2, 0]
    )
    obj.update(
        assetRef=asset.id,
        materialSlots=slots,
        geometry=dict(type="instance", architecture=recipe),
    )
    data = dict(
        rootId="root",
        objects=[root, obj],
        styles=[dict(id="interior")],
        materials=[surface(k) for k in slots],
        recipes=[],
        relations=[],
        constraints=[],
        settings=dict(sizeM=size, counts=dict(item=1)),
    )
    project = Project(tmp_path / "WIR", True)
    value = scene.Scene(data, {asset.id: asset})
    project.accept(project.offer(project.base, value), project.base)
    reopened = Project(project.file.root).value
    loaded = scene.table(reopened.data["objects"])["item"]
    return components.restore(loaded["geometry"]["architecture"]), reopened.assets[
        loaded["assetRef"]
    ]


def test_actual_contacts_rotation_copy_and_wir(tmp_path):
    built, builder, _ = cases.example.__wrapped__()
    boxes = access.geometry(*built[:2])
    site = portable.rects(boxes, POINT, "south")["1"]
    model = content_trials.assemble(
        dict(mounts=ROWS, reason="桥接"), site, "south", POINT, boxes[POINT], {}
    )
    source = portable.realize_source(built[0], model)
    stock = cases.order(model)
    copies = portable.copies(model, stock, access.fronts(source))
    trial, _ = handoff.construct(source, AUX, stock, kit=copies)
    asset, slots, report = architecture.realize(trial, builder, lambda: True)
    assert report["overlaps"] == 0
    recipe = dict(
        plan=trial.p, sizeM=trial.size, subdivision=deepcopy(trial.subdivision)
    )
    saved = save_reopen(tmp_path, recipe, trial, components.attach(trial, asset), slots)
    assert saved[0].cells == trial.cells
    measured, paths = portable.verify_pair(saved, model, copies, cases.PICKUP)
    assert len(paths) == 10 and [m["front"] for m in measured] == ["east", "east"]
    boxes = access.geometry(*saved)
    for kit in (model, copies):
        for _, place, leaves in portable.addresses(kit):
            cells = portable.measure(kit, place, leaves, boxes)
            joint = geometry_bridge.measure(cells, 4, 2, 3, "front", "top")
            assert (joint["spanM"], joint["depthM"]) == (0.0928, 0.116)
            # Both flat end faces survive the Blender bevel and share a patch
            # with the opposing planar face, including on the rotated copies.
            mesh = saved[1].mesh
            for arm, end in ((leaves[1], 2), (leaves[2], 5)):
                plane = boxes[leaves[3]][end]
                patches = []
                for leaf in (arm, leaves[3]):
                    start, count = mesh["components"]["spans"][leaf]
                    xyz = np.asarray(mesh["positions"]).reshape(-1, 3)
                    triangles = xyz[mesh["indices"][start : start + count]].reshape(
                        -1, 3, 3
                    )
                    xy = triangles[
                        np.all(abs(triangles[:, :, 2] - plane) < 3e-6, axis=1), :, :2
                    ]
                    patches.append((xy.min((0, 1)), xy.max((0, 1))))
                lo, hi = zip(*patches)
                assert (np.min(hi, 0) - np.max(lo, 0)).min() > 0.019
    leaf = paths[3]
    component_edit.apply(recipe, leaf, dict(color="wine"))
    assert components.difference(saved[0], components.restore(recipe)) == [leaf]
    recipe["overrides"][leaf] = dict(moveM=[0, 0, 0.005])
    with pytest.raises(Invalid):
        components.restore(recipe)
