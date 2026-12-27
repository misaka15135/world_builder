"""AssemblyContact-1. Isolated metre-scale proposals. No model or placement search."""

from math import hypot

import numpy as np
import pytest

from wb import (
    assembly,
    assembly_draft,
    geometry_contacts,
    geometry_support,
    portable,
    sample_tools,
)
from wb.common import Invalid, canonical

BASE = ["base", 0, "top", 0, 0, 0.20, 0.20, 0.05, "oak"]
LIMIT = [0.4, 0.4, 0.37]


def inspect(*rows):
    expanded, radial = sample_tools.expand([BASE, *rows], limit=LIMIT)
    state, parts, _ = assembly_draft.inspect(
        expanded, dict(limitM=LIMIT), assembly.MATERIALS
    )
    return state, parts, radial


def same_face(u, v):
    return inspect(
        ["a", 1, "top", -u, -v, 0.06, 0.05, "jade"],
        ["b", 1, "top", u, v, 0.06, 0.05, "jade"],
    )


@pytest.mark.parametrize("ratio", [0.30, 0.32])
def test_signed_circle_gap_does_not_override_box_rejection(ratio):
    state, parts, radial = same_face(ratio, -ratio)
    before = canonical([state, parts, radial])
    (pair,) = geometry_contacts.diagnose(state, parts, radial, compare=[[2, 3]])[
        "pairs"
    ]
    step = ratio * 0.14
    assert pair["boxConflict"] and not state["valid"]
    assert pair["deltaM"] == pytest.approx([step, -step, 0])
    assert pair["boxGapM"] == [-x for x in state["overlapsM"][0][2:]]
    section = pair["idealCylinders"]
    assert section["axis"] == "Z" and section["axialGapM"] == -0.05
    assert section["circleGapM"] == pytest.approx(hypot(step, step) - 0.06, abs=1e-9)
    assert (section["circleGapM"] > 0) == (ratio == 0.32)
    with pytest.raises(Invalid):
        assembly.positions(parts, LIMIT)
    assert canonical([state, parts, radial]) == before


@pytest.mark.parametrize("gap", [-2e-6, 0.0, 2e-6])
def test_same_face_small_gap(gap):
    result = same_face((0.06 + gap) / 0.14, 0)
    (pair,) = geometry_contacts.diagnose(*result, compare=[[2, 3]])["pairs"]
    assert pair["boxConflict"] == (gap < 0)
    assert result[0]["valid"] == (gap >= 0)
    assert pair["idealCylinders"]["circleGapM"] == pair["boxGapM"][0] == gap


def test_axial_separation_even_with_identical_sections():
    result = inspect(
        ["a", 1, "top", 0, 0, 0.06, 0.05, "jade"],
        ["b", 2, "top", 0, 0, 0.06, 0.012, "jade"],
        ["c", 3, "top", 0, 0, 0.06, 0.05, "jade"],
    )
    assert result[0]["valid"]
    portable.validate_profiles(*result[1:])
    assert geometry_contacts.diagnose(*result)["pairs"] == []
    report = geometry_contacts.diagnose(*result, compare=[[2, 3], [2, 4]])
    assert [p["idealCylinders"]["axialGapM"] for p in report["pairs"]] == [0, 0.012]
    assert all(p["idealCylinders"]["circleGapM"] == -0.06 for p in report["pairs"])
    assert all(not p["boxConflict"] for p in report["pairs"])
    assert report["parts"][3]["capOffsetM"] == [0, 0]


def test_both_off_axis_children_after_explicit_dimension_changes():
    rows = [
        BASE,
        ["cap", 1, "front", 0, 0, 0.14, 0.012, "jade"],
        ["a", 2, "front", -0.02, 0.02, 0.012, 0.008, "jade"],
        ["b", 2, "front", 0.03, 0.04, 0.010, 0.008, "jade"],
    ]
    with pytest.raises(sample_tools.DimensionError):
        sample_tools.expand(rows, limit=LIMIT)
    changes = dict(
        setM=[[3, 7, 0.012], [4, 6, 0.012], [4, 7, 0.012]], reason="boundary"
    )
    revised = sample_tools.resize(rows, sample_tools.limits(rows), changes)
    state, parts, radial = inspect(*revised[1:])
    report = geometry_contacts.diagnose(state, parts, radial)
    (pair,) = report["pairs"]
    assert pair["ids"] == [3, 4] and pair["boxConflict"]
    assert pair["boxGapM"] == [-0.0088, -0.012, -0.01072]
    assert pair["idealCylinders"]["axis"] == "Y"
    assert pair["idealCylinders"]["circleGapM"] == -0.008553495
    a, b = report["parts"][2:]
    assert [a["capOffsetM"], b["capOffsetM"]] == [
        [-0.00128, 0.00128],
        [0.00192, 0.00256],
    ]
    for child in (a, b):
        assert child["parent"] == 2 and child["normal"] == "-Y"
        assert child["axesUV"] == child["capAxes"] == "XZ"
        assert child["mountCenterM"][1] == -0.112
        assert "同轴" in child["capError"] and child["capToleranceM"] == 2e-6
        assert "meshContacts" not in child
    with pytest.raises(Invalid, match="同轴"):
        portable.validate_profiles(parts, radial)


def test_box_clear_does_not_imply_a_valid_cylinder_mount():
    state, parts, radial = inspect(
        ["a", 1, "top", 0, 0, 0.06, 0.05, "jade"],
        ["b", 2, "top", 0.1, 0, 0.04, 0.012, "jade"],
    )
    assert state["valid"]
    report = geometry_contacts.diagnose(state, parts, radial)
    assert report["pairs"] == []
    assert report["parts"][-1]["capOffsetM"] == [0.001, 0]
    assert "同轴" in report["parts"][-1]["capError"]
    with pytest.raises(Invalid, match="同轴"):
        portable.validate_profiles(parts, radial)


def test_all_pairs_reported_without_guessing_a_direction_at_zero_delta():
    result = inspect(*[[name, 1, "top", 0, 0, 0.06, 0.05, "jade"] for name in "abc"])
    pairs = geometry_contacts.diagnose(*result)["pairs"]
    assert [p["ids"] for p in pairs] == [[2, 3], [2, 4], [3, 4]]
    assert all(p["deltaM"] == [0, 0, 0] and p["boxConflict"] for p in pairs)


def test_mixed_profiles_or_different_axes_have_no_circle_verdict():
    result = inspect(
        ["a", 1, "top", 0, 0, 0.06, 0.05, "jade"],
        ["b", 1, "front", 0, 0, 0.04, 0.05, "jade"],
    )
    pairs = geometry_contacts.diagnose(*result, compare=[[1, 2], [2, 3]])["pairs"]
    assert len(pairs) == 2 and all("idealCylinders" not in p for p in pairs)
    for bad in [[1, 4], [3, 3], [True, 2]]:
        with pytest.raises(Invalid, match="编号"):
            geometry_contacts.diagnose(*result, compare=[bad])
    result[1][1][2] += 0.001
    with pytest.raises(Invalid, match="坐标"):
        geometry_contacts.diagnose(*result)


def test_face_centre_outside_triangle_or_detached_is_unconfirmed():
    tri = np.array([[[0, 0, 1], [1, 0, 1], [0, 1, 1]]], dtype=float)
    part = dict(path="child", attachedTo=[], face="top")
    paths = ["base", "child"]
    boxes = dict(base=[0, 0, 0, 1, 1, 1], child=[0, 0, 1, 1, 1, 2])
    triangles = dict(base=tri, child=tri[:, ::-1])

    def witness():
        return geometry_support._contacts(part, "north", paths, boxes, triangles)[0][
            "pointBuildingM"
        ]

    assert witness() == [0.5, 0.5, 1]
    triangles["base"] = tri + [0, 0, -0.00001]
    assert witness() is None
    triangles["base"] = tri * [0.8, 0.8, 1]
    assert witness() is None
    triangles["base"] = np.repeat(tri[:, :1], 3, axis=1)
    assert witness() is None
