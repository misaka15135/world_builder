"""SupportFrame-1. Isolated table, WIR-C2 ENU m, local X right Y back Z up."""

from copy import deepcopy

import pytest

from tests.test_content_trials import POINT
from tests.test_layout_trials import fixture
from tests.test_mas_geometry_bridge import ROWS, save_reopen
from wb import (
    access,
    architecture,
    assembly_faces,
    components,
    content_trials,
    geometry,
    geometry_support,
    portable,
)
from wb.common import Invalid, canonical, decode


def design():
    rows = deepcopy(ROWS[:4])
    rows[0][3:5] = [0.28, -0.1]
    return rows


def build(north, rows):
    exe = geometry.detect()
    if not exe:
        pytest.skip("Blender required")
    floors, construct = fixture()
    floors["level1"][0]["northDoor"] = north
    initial = construct(floors)
    builder = geometry.BlenderBuilder(exe)
    base = (initial, *architecture.realize(initial, builder, lambda: True))
    selected = geometry_support.select(base, POINT, "1")
    site = dict(centerM=selected["siteOriginM"], limitM=selected["limitM"])
    kit = content_trials.assemble(
        dict(mounts=rows, reason="offset"),
        site,
        selected["front"],
        POINT,
        selected["supportBoxM"],
        {},
    )
    c = portable.realize_source(initial, kit)
    return base, selected, (c, *architecture.realize(c, builder, lambda: True))


@pytest.fixture(scope="module")
def example():
    return build(True, design())


@pytest.mark.parametrize(
    "front,normal,delta",
    [
        ("north", [0, 1, 0], [-0.04, 0.07]),
        ("south", [0, -1, 0], [0.04, -0.07]),
        ("east", [1, 0, 0], [0.07, 0.04]),
        ("west", [-1, 0, 0], [-0.07, -0.04]),
    ],
)
def test_anchor_inverse_quarter_turns(front, normal, delta):
    box = [2, 3, 0.9, 4, 4, 1]
    center = [3 + delta[0], 3.5 + delta[1], 1]
    place = portable.anchor(POINT, front, center, box)
    assert portable.origin(place, box) == pytest.approx(center)
    wall = portable.WALL[front]
    assert assembly_faces.normal(wall, "front") == normal
    assert assembly_faces.local_point(center, [3, 3.5, 1], wall) == pytest.approx(
        [0.04, -0.07, 0]
    )
    assert assembly_faces.turn(wall, 0.04, -0.07) == pytest.approx(delta)


def test_reopen_reverse_and_attachment_evidence(example, tmp_path):
    _, selection, built = example
    c, asset, slots, report = built
    assert report["overlaps"] == 0
    source = canonical(selection)
    result = geometry_support.feedback(built, selection, design())
    assert canonical(selection) == source
    assert result["front"] == "north"
    assert result["supportOriginM"] == pytest.approx([2.51, 1.035, 1])
    assert result["siteOriginM"] == pytest.approx([1.735, 1.035, 1])
    assert result["siteInSupportM"] == pytest.approx([0.775, 0, 0])
    assert result["sampleInSiteM"] == pytest.approx([0.02604, -0.0865, 0])
    assert result["sampleOriginM"] == pytest.approx([1.70896, 1.1215, 1])
    assert result["parts"][0]["siteBoundsM"][0] == pytest.approx(-0.02396)
    assert [p["touchesSupport"] for p in result["parts"]] == [True, False, False, False]
    link = result["parts"][3]
    assert (link["operation"], link["face"], link["attachedTo"]) == (
        "bridge",
        "top",
        [2, 3],
    )
    assert result["bridges"][0]["spanM"] == 0.0928
    assert result["bridges"][0]["depthM"] == 0.116
    assert all(
        hit["pointBuildingM"] for p in result["parts"] for hit in p["meshContacts"]
    )
    low, high = link["meshContacts"]
    assert [low["parent"], high["parent"]] == [2, 3]
    assert high["pointBuildingM"][2] - low["pointBuildingM"][2] == pytest.approx(
        0.0928, abs=3e-6
    )
    recipe = dict(plan=c.p, sizeM=c.size, subdivision=deepcopy(c.subdivision))
    saved = save_reopen(tmp_path, recipe, c, components.attach(c, asset), slots)
    loaded = geometry_support.feedback(saved, decode(source), design())
    assert loaded == dict(result, assetHash=saved[1].id)
    # A box touching a second arm never supplies a missing operation.
    unbound = geometry_support.feedback(saved, decode(source))
    assert unbound["bridges"] == []
    assert unbound["parts"][3]["operation"] is None
    assert unbound["parts"][3]["attachedTo"] == [2]
    assert unbound["parts"][3]["meshContacts"] == [low]
    # Swapping the persisted component spans must not rebind to a namesake.
    mesh = deepcopy(saved[1].mesh)
    spans = mesh["components"]["spans"]
    other = POINT.replace("desk2", "desk1")
    spans[POINT], spans[other] = spans[other], spans[POINT]
    swapped = geometry.Asset(mesh, saved[1].tool, saved[1].parameters)
    with pytest.raises(Invalid, match="网格绑定"):
        geometry_support.feedback((saved[0], swapped), selection, design())


def test_one_end_is_not_a_bridge():
    rows = design()
    rows[3] = ["span", 2, "top", 0, -1, 0.04, 0.024, 0.04, "brass"]
    _, selected, built = build(False, rows)
    result = geometry_support.feedback(built, selected, rows)
    assert result["front"] == "south"
    assert result["sampleOriginM"] == pytest.approx([1.76104, 0.3485, 1])
    assert result["siteInSupportM"] == pytest.approx([-0.775, 0, 0])
    assert not result["bridges"]
    link = result["parts"][3]
    assert link["attachedTo"] == [2] and link["operation"] == "block"
    with pytest.raises(Invalid, match="选区坐标"):
        geometry_support.feedback(built, selected, design())


def test_cylinder_cap_and_close_sibling_reopen(tmp_path):
    ratio = 0.060002 / 0.14
    rows = [
        ["base", 0, "top", 0, 0, 0.20, 0.20, 0.05, "oak"],
        ["a", 1, "top", -ratio, 0, 0.06, 0.05, "jade"],
        ["b", 1, "top", ratio, 0, 0.06, 0.05, "jade"],
        ["c", 2, "top", 0, 0, 0.04, 0.012, "brass"],
    ]
    _, selection, built = build(True, rows)
    c, asset, slots, report = built
    assert report["overlaps"] == 0
    recipe = dict(plan=c.p, sizeM=c.size, subdivision=deepcopy(c.subdivision))
    saved = save_reopen(tmp_path, recipe, c, components.attach(c, asset), slots)
    parts = geometry_support.feedback(saved, selection, rows)["parts"]
    assert all(p["profile"] == "cylinder-Z" for p in parts[1:])
    a, b, cap = [p["meshContacts"][0] for p in parts[1:]]
    assert [p["parent"] for p in (a, b, cap)] == [1, 1, 2]
    x, y, z = a["pointBuildingM"]
    assert cap["pointBuildingM"] == pytest.approx([x, y, z + 0.05], abs=1e-6)
    assert b["pointBuildingM"] == pytest.approx([x - 0.060002, y, z], abs=1e-6)


def test_mixed_origin_stale_area_or_replacement(example):
    base, selected, built = example
    for key in (1, "99", "existing"):
        with pytest.raises(Invalid):
            geometry_support.select(base, POINT, key)
    for patch in (
        dict(front="south"),
        dict(siteOriginM=selected["supportOriginM"]),
        dict(limitM=[0.75, 0.45, 0.37]),
        dict(contextHash="expired"),
        dict(sourceAssetHash="0" * 64),
        dict(support=POINT.replace("desk2", "desk1")),
    ):
        with pytest.raises(Invalid):
            geometry_support.feedback(built, dict(selected, **patch))
    # Another genuine rectangle on the same leaf, still on the table.
    wrong = geometry_support.select(base, POINT, "7")
    with pytest.raises(Invalid, match="越出所选空区"):
        geometry_support.feedback(built, wrong)
    shifted = design()
    shifted[0][3] = 0
    with pytest.raises(Invalid, match="选区坐标"):
        geometry_support.feedback(built, selected, shifted)
    # Same path, label and bounds, different cell within the group.
    c = deepcopy(built[0])
    sibling = next(
        i
        for i in c.index.members(POINT.rpartition("/")[0])
        if c.index.paths[i] != POINT and "/portable" not in c.index.paths[i]
    )
    c.cells[sibling][9] *= 0.9
    with pytest.raises(Invalid, match="源场景"):
        geometry_support.feedback((c, built[1]), selected)


def test_no_partial_or_reordered_instance(example):
    _, _, built = example
    kit = built[0].subdivision["level1"][0]["portableKit"]
    paths = kit["sourcePaths"]
    place = kit["placements"][0]
    boxes = access.geometry(*built[:2])
    for wrong in (paths[:-1], paths[::-1], paths + paths[:1]):
        with pytest.raises(Invalid):
            portable.measure(kit, place, wrong, boxes)
    with pytest.raises(Invalid):
        portable.measure(kit, dict(place, front="south"), paths, boxes)
