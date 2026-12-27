"""SampleTools-1. Raw row indices start at one. Local XYZ, metres."""

from copy import deepcopy

import pytest

from tests.test_mas_geometry_bridge import ROWS as INTERNAL
from tests.test_mas_geometry_preview import ROWS as EXTERNAL
from wb import assembly, assembly_layout, geometry_bridge, sample_tools
from wb.common import Invalid, canonical

LIMIT = [0.75, 0.45, 0.37]
ROWS = [
    ["base", 0, "top", 0, 0, 0.20, 0.15, 0.012, "steel"],
    ["body", 1, "top", 0, 0, 0.15, 0.10, 0.18, "oak"],
    ["disc", 2, "front", 0, 0, 0.12, 0.012, "steel"],
]


def errors(rows):
    original = deepcopy(rows)
    with pytest.raises(sample_tools.DimensionError) as caught:
        sample_tools.expand(rows, limit=LIMIT)
    assert rows == original
    exc = caught.value
    assert isinstance(exc, Invalid) and len(str(exc)) <= 240
    assert exc.violations == sample_tools.limits(rows)
    assert all(
        x["units"] == "m" and x["rangeM"] == [0.012, 1.95] for x in exc.violations
    )
    canonical(exc.violations)
    return exc


def test_multiple_fields_single_diameter_and_partial_edit():
    rows = deepcopy(ROWS) + [
        ["end", 3, "front", 0, 0, 0.012, 0.008, "oak"],
        ["pin", 3, "front", 0, 0, 0.010, 0.008, "steel"],
    ]
    failure = errors(rows)
    assert [
        (e["part"], e["field"], e["parameter"], e["axes"]) for e in failure.violations
    ] == [
        (4, 7, "lengthM", "Y"),
        (5, 6, "diameterM", "XZ"),
        (5, 7, "lengthM", "Y"),
    ]
    assert "0.012" in str(failure) and "diameterM(XZ)" in str(failure)
    same = deepcopy(rows)
    same[3][0] = "other name"
    assert errors(same).violations == failure.violations
    changed = deepcopy(rows)
    changed[3][6] = 0.012
    assert errors(changed).violations == failure.violations[1:]
    assert rows[3][6] == 0.008


@pytest.mark.parametrize(
    "face,axis,plane",
    [
        ("left", "X", "YZ"),
        ("right", "X", "YZ"),
        ("front", "Y", "XZ"),
        ("back", "Y", "XZ"),
        ("top", "Z", "XY"),
        ("bottom", "Z", "XY"),
    ],
)
def test_cylinder_uses_face_normal_and_flat_edges_do_not_rotate(face, axis, plane):
    rows = deepcopy(ROWS)
    rows[1][2], rows[1][5:8] = face, [0, 2, 0.011]
    rows[2][2], rows[2][5:7] = face, [2, 0.011]
    issues = errors(rows).violations
    assert [e["axes"] for e in issues] == ["X", "Y", "Z", plane, axis]
    assert [e["parameter"] for e in issues[:3]] == ["widthM", "depthM", "heightM"]
    assert [e["cause"] for e in issues[3:]] == ["aboveMaximum", "belowMinimum"]
    assert [e["profile"] for e in issues] == ["block"] * 3 + ["cylinder"] * 2


@pytest.mark.parametrize("source,part,normal", [(INTERNAL, 4, "Y"), (EXTERNAL, 3, "Z")])
def test_bridge_thickness_is_not_the_span_or_second_arm(source, part, normal):
    rows = deepcopy(source)
    rows[part - 1][4] = 0.008
    (issue,) = errors(rows).violations
    assert (issue["parameter"], issue["field"], issue["axes"]) == (
        "thicknessM",
        5,
        normal,
    )
    fixed = sample_tools.resize(
        rows, [issue], dict(setM=[[part, 5, 0.012]], reason="test")
    )
    expanded, _ = sample_tools.expand(fixed, limit=LIMIT)
    assert expanded[part - 1][5 + "XYZ".index(normal)] == 0.012
    assert geometry_bridge.external(fixed) == geometry_bridge.external(source)
    rows[part - 1][3] = 9
    assert errors(rows).violations[0]["axes"] == ""


def test_legacy_thin_rows_and_old_dimension_resize():
    rows = deepcopy(ROWS)
    assert sample_tools.limits(rows) == []
    expanded, radial = sample_tools.expand(rows, limit=LIMIT)
    assert (expanded, radial) == sample_tools.expand(rows)
    assert expanded[2][5:8] == [0.12, 0.012, 0.12]
    assembly_layout.preview(expanded, LIMIT, assembly.MATERIALS)
    rows[1][5] = 1.95
    assert not sample_tools.limits(rows)  # Site-fit is a separate decision.
    assert assembly_layout.preview(rows[:2] + expanded[2:], LIMIT, assembly.MATERIALS)[
        1
    ]["outside"]
    rows[1][5] = 0.01
    assert sample_tools.expand(rows)[1] == [3]
    old = [dict(part=2, field=6, value=0.01, rangeM=[0.012, 1.95])]
    answer = dict(setM=[[2, 6, 0.15]], reason="test")
    assert sample_tools.resize(rows, old, answer) == ROWS
    with pytest.raises(Invalid):
        sample_tools.resize(rows, old, dict(answer, setM=[[2, 6, 0.01]]))
    with pytest.raises(Invalid):
        sample_tools.resize(ROWS, old, answer)
    with pytest.raises(Invalid):
        sample_tools.resize(ROWS, [], dict(answer, setM=[]))


def test_full_batch_fits_reason_budget_without_losing_fields():
    rows = [deepcopy(ROWS[0]) for _ in range(5)]
    for row in rows:
        row[5:8] = [0.00000012345, 2.001, False]
    failure = errors(rows)
    assert len(failure.violations) == 15
    assert all(
        f"{e['part']}.{e['parameter']}({e['axes']})" in str(failure)
        for e in failure.violations
    )
    rows[0][5:8] = [None, "0.02", float("nan")]
    assert all(v["cause"] == "invalid" for v in errors(rows).violations[:3])


@pytest.mark.parametrize("value", [0.011999, 0.012, 1.95, 1.950001])
def test_dimension_check_agrees_with_assembly_layout(value):
    rows = deepcopy(ROWS)
    rows[2][6] = value
    expanded, _ = sample_tools.expand(rows)
    try:
        assembly_layout.preview(expanded, LIMIT, assembly.MATERIALS)
    except Invalid:
        assert errors(rows).violations[0]["parameter"] == "lengthM"
    else:
        assert sample_tools.expand(rows, limit=LIMIT)[0] == expanded


def test_axis_change_invalidates_the_old_resize_receipt():
    rows = deepcopy(ROWS)
    rows[2][6] = 0.006
    receipt = sample_tools.limits(rows)
    rows[2][2] = "left"
    with pytest.raises(Invalid, match="当前稿"):
        sample_tools.resize(rows, receipt, dict(setM=[[3, 7, 0.012]], reason="test"))
