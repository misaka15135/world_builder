"""Portable-2. Two explicit feet on one external top. ENU and local XYZ metres."""

from copy import deepcopy

import pytest

from tests.test_content_trials import POINT
from tests.test_layout_trials import fixture
from tests.test_mas_geometry_bridge import save_reopen
from tests.test_portable import order
from wb import (
    access,
    architecture,
    assembly,
    assembly_draft,
    assembly_faces,
    components,
    geometry,
    geometry_bridge,
    geometry_support,
    portable,
    sample_tools,
)
from wb.common import Invalid, canonical, decode

LIMIT = [0.44, 0.30, 0.37]
BOX = [-1, -1, 0.9, 1, 1, 1]


def rows(axis=0, reverse=False):
    arms = []
    for t in (-0.6, 0.6):
        uv = [0, 0]
        uv[axis] = t
        arms.append([str(t), 0, "top", *uv, 0.08, 0.05, 0.12, "steel"])
    a, b = (2, 1) if reverse else (1, 2)
    return [*arms, ["tie", a, "bridge", b, 0.024, "oak"]]


def compile_rows(mounts, limit=LIMIT):
    expanded, radial = sample_tools.expand(mounts, limit=limit)
    state, parts, _ = assembly_draft.inspect(
        expanded, dict(limitM=limit), assembly.MATERIALS
    )
    assert state["valid"] and not radial
    return parts


def pack(mounts, front, box=BOX, center=(0, 0), limit=LIMIT):
    group = POINT.rpartition("/")[0]
    paths = [f"{group}/portable1/module{i}" for i in range(1, len(mounts) + 1)]
    return portable.package(
        compile_rows(mounts, limit),
        paths,
        [portable.anchor(POINT, front, center, box)],
        support_bridge=geometry_bridge.external(mounts),
    )


@pytest.mark.parametrize("front", portable.WALL)
@pytest.mark.parametrize("axis", (0, 1))
@pytest.mark.parametrize("reverse", (False, True))
def test_two_contacts_and_unobstructed_aperture(front, axis, reverse):
    mounts = rows(axis, reverse)
    snapshot = canonical(mounts)
    kit = pack(mounts, front)
    assert canonical(mounts) == snapshot
    assert kit["version"] == "Portable-2"
    assert kit["supportBridge"] == ([3, 2, 1] if reverse else [3, 1, 2])
    assert kit["parts"][2][4 + axis] == pytest.approx([0.136, 0.10][axis])
    assert [p[1] for p in kit["parts"]] == [0, 0, mounts[2][1]]
    wall = portable.WALL[front]
    place, paths = kit["placements"][0], kit["sourcePaths"]
    boxes = {POINT: BOX}
    for path, row in zip(paths, kit["parts"]):
        x, y = assembly_faces.turn(wall, *row[2:4])
        w, d = assembly_faces.turn(wall, *row[4:6])
        boxes[path] = assembly_faces.bounds(
            [x, y, 1 + row[8]], [abs(w), abs(d), row[6]]
        )
    cells = portable.measure(kit, place, paths, boxes)
    contact = geometry_bridge.check_roots(kit["parts"], [], kit["supportBridge"], cells)
    assert contact["depthM"] == 0.096
    assert contact["contactBoundsM2"] == pytest.approx([[0.0012, 0.00192][axis]] * 2)
    # Fills the void without touching the three selected solids.
    boxes["other"] = [-0.01, -0.01, 1.0, 0.01, 0.01, 1.03]
    with pytest.raises(Invalid, match="孔隙"):
        portable.measure(kit, place, paths, boxes)


def test_site_width_is_required_and_recomputed():
    with pytest.raises(Invalid, match="limitM"):
        sample_tools.expand(rows())
    assert compile_rows(rows(), [0.39, 0.30, 0.37])[2][4] == pytest.approx(0.106)
    with pytest.raises(Invalid, match="中心距.*净跨"):
        compile_rows(rows(), [0.20, 0.30, 0.37])
    # Fractional alignment may put the two centres on opposite rounding boundaries.
    mounts = rows()
    mounts[0][3], mounts[1][3] = -0.52734, 0.73542
    parts = compile_rows(mounts)
    assert parts[2][4] == pytest.approx(parts[1][2] - parts[0][2] - 0.08, abs=1e-9)


def test_no_implicit_bridge_or_extra_root():
    parts = compile_rows(rows())
    with pytest.raises(Invalid, match="显式"):
        portable.package(parts, [], [])
    ordinary = [*rows()[:2], ["bar", 1, "right", 0, 1, 0.136, 0.05, 0.024, "oak"]]
    assert geometry_bridge.external(ordinary) is None
    with pytest.raises(Invalid, match="显式"):
        pack(ordinary, "south")
    with pytest.raises(Invalid, match="两个零号"):
        compile_rows(rows() + [["third", 0, "top", 0, 1, 0.02, 0.02, 0.02, "oak"]])


def test_wrong_face_parent_round_obstruction_and_overlap():
    for i, j, value in [
        (0, 2, "bottom"),
        (1, 1, 1),
        (1, 4, 0.2),
        (1, 7, 0.14),
        (2, 4, 0.11),
    ]:
        mounts = rows()
        mounts[i][j] = value
        with pytest.raises(Invalid):
            compile_rows(mounts)
    both = rows()
    both[0][2] = both[1][2] = "front"
    with pytest.raises(Invalid, match="只提供 top"):
        compile_rows(both)
    cylinder = rows()
    del cylinder[1][6]
    with pytest.raises(Invalid, match="长方体"):
        compile_rows(cylinder)
    for op in (
        ["fill", 1, "right", 0, -1, 0.02, 0.02, 0.02, "oak"],
        ["overlap", 3, "left", 0, 0, 0.04, 0.04, 0.02, "oak"],
    ):
        with pytest.raises(Invalid, match="孔隙|重叠"):
            expanded, _ = sample_tools.expand(rows() + [op], limit=LIMIT)
            state, parts, _ = assembly_draft.inspect(
                expanded, dict(limitM=LIMIT), assembly.MATERIALS
            )
            assert not state["valid"]
            assembly.positions(parts, LIMIT)


def test_external_reopen_and_reject_detached_second_end(tmp_path):
    exe = geometry.detect()
    if not exe:
        pytest.skip("Blender required")
    floors, build = fixture()
    c = build(floors)
    builder = geometry.BlenderBuilder(exe)
    base = c, *architecture.realize(c, builder, lambda: True)
    selected = geometry_support.select(base, POINT, "6")
    mounts = rows(1, True)
    # Exercise a genuine sub-10-micrometre remainder on the contact planes.
    mounts[0][4], mounts[1][4] = -0.601234, 0.601234
    kit = pack(
        mounts,
        selected["front"],
        selected["supportBoxM"],
        selected["siteOriginM"],
        selected["limitM"],
    )
    trial = portable.realize_source(c, kit)
    asset, slots, report = architecture.realize(trial, builder, lambda: True)
    assert report["overlaps"] == 0
    recipe = dict(plan=c.p, sizeM=c.size, subdivision=deepcopy(trial.subdivision))
    saved = save_reopen(tmp_path, recipe, trial, components.attach(trial, asset), slots)
    evidence = geometry_support.feedback(saved, decode(canonical(selected)))
    assert [p["touchesSupport"] for p in evidence["parts"]] == [True, True, False]
    assert evidence["parts"][2]["attachedTo"] == [2, 1]
    ends = evidence["parts"][2]["meshContacts"]
    assert [end["parent"] for end in ends] == [2, 1]
    assert all(end["pointBuildingM"] for end in ends)
    for root in evidence["parts"][:2]:
        (contact,) = root["meshContacts"]
        assert contact["parent"] == 0
        assert contact["pointBuildingM"][2] == pytest.approx(
            selected["siteOriginM"][2], abs=3e-6
        )
    assert evidence["bridges"][0]["spanM"] == pytest.approx(
        kit["parts"][2][5], abs=1e-6
    )
    assert (
        evidence["bridges"]
        == geometry_support.feedback(saved, selected, mounts)["bridges"]
    )
    assert set(components.difference(c, saved[0])) == set(kit["sourcePaths"])
    boxes = access.geometry(*saved[:2])
    sources = portable.clusters(saved, POINT, selected["front"], boxes)
    matching = [
        group
        for group in sources.values()
        if set(group["sourcePaths"]) & set(kit["sourcePaths"])
    ]
    assert matching == [kit]
    with pytest.raises(Invalid, match="正面"):
        portable.clusters(saved, POINT, portable.WALL[selected["front"]], boxes)
    stock = order(matching[0])
    copies = portable.copies(matching[0], stock, {next(iter(stock)): "west"})
    assert copies["supportBridge"] == [3, 2, 1]
    assert copies["parts"] == kit["parts"] and len(copies["placements"]) == 2
    for change in (
        dict(version="Portable-1"),
        dict(supportBridge=None),
        dict(supportBridge=[3, 1, 2]),
        dict(roundParts=[1]),
    ):
        bad = deepcopy(recipe)
        bad["subdivision"]["level1"][0]["portableKit"].update(change)
        with pytest.raises(Invalid):
            components.restore(bad)
    # Shorten the beam while leaving the first declared end in contact.
    parts = recipe["subdivision"]["level1"][0]["portableKit"]["parts"]
    parts[2][5] -= 0.006
    parts[2][3] += 0.003
    assembly.positions(parts, kit["sizeM"])
    with pytest.raises(Invalid, match="贴合"):
        components.restore(recipe)
