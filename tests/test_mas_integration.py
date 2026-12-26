"""Compatibility at MAS boundaries. Local assembly XYZ metres, angles in radians."""

from copy import deepcopy

import pytest

from wb import content_mounts, content_trials, portable, sample_tools
from wb.common import Invalid, canonical


def test_existing_mixed_mount_rows_survive_portable_packaging():
    rows = [
        ["base", 0, "top", 0, 0, 0.20, 0.16, 0.03, "oak"],
        ["body", 1, "top", 0, 0, 0.08, 0.08, "brass"],
        ["end", 2, "top", 0, 0, 0.04, 0.02, "iron"],
    ]
    original = deepcopy(rows)
    expanded, round_parts = sample_tools.expand(rows)
    assert round_parts == [2, 3]
    assert expanded[1][5:8] == [0.08, 0.08, 0.08]
    assert expanded[2][5:8] == [0.04, 0.04, 0.02]
    site = dict(centerM=[0, 0, 1], limitM=[0.75, 0.45, 0.37])
    assert content_mounts.inspect(rows, site["limitM"])["valid"]
    point = "level1/room1/desk1/top1"
    kit = content_trials.assemble(
        dict(mounts=rows, reason="fixture"),
        site,
        "south",
        point,
        [-0.75, -0.45, 0.92, 0.75, 0.45, 1],
        {},
    )
    assert rows == original
    assert kit["roundParts"] == round_parts
    assert kit["sizeM"] == pytest.approx([0.20, 0.16, 0.13])
    assert kit["placements"][0]["support"] == point
    assert next(portable.addresses(kit))[2] == kit["sourcePaths"]
    bad = deepcopy(rows)
    bad[2][2] = "left"
    with pytest.raises(Invalid):
        content_mounts.inspect(bad, site["limitM"])


def test_observation_summary_keeps_measured_route_and_per_part_occlusion():
    proof = dict(
        route=dict(status="reached", observedFrom="east", standingM=[1, 2], lengthM=3),
        frontRoute=dict(status="blocked"),
        neighbors={"near": True},
        support="level1/room1/desk1/top1",
        touch=["level1/room1/desk1/portable1/module1"],
        views=dict(
            station=dict(supportPx=400, partPx=[30, 0, 20]),
            high=dict(supportPx=200, partPx=[60, 0, 12]),
        ),
        blind=dict(observed="两个色块", unknown="第二件不可辨认"),
        extra={"unrelated": True},
    )
    original = canonical(proof)
    report = content_trials.describe(proof)
    assert report["frontStatus"] == "blocked" and report["route"] == "reached"
    assert report["observedFrom"] == "east"
    assert report["views"] == {
        "station": [400, [30, 0, 20]],
        "high": [200, [60, 0, 12]],
    }
    assert report["blind"] == proof["blind"]
    assert canonical(proof) == original


def test_bridge_revision_measures_authored_joint_and_preserves_old_draft():
    from tests.test_mas_geometry_bridge import ROWS
    from wb import assembly

    site = dict(centerM=[0, 0, 1], limitM=[0.75, 0.45, 0.37])

    def check(draft):
        kit = content_trials.assemble(
            draft, site, "south", "level1/room1/desk1/top1", [-1, -1, 0, 1, 1, 1], {}
        )
        cells = assembly.positions(kit["parts"], kit["sizeM"], assembly.VERSION)
        result = dict(
            parts=[
                dict(localM=list(cell[:6]), face=row[7])
                for cell, row in zip(cells, kit["parts"])
            ]
        )
        content_trials.measure_bridges(draft, result)
        return result["bridges"][0]

    draft = dict(mounts=deepcopy(ROWS), reason="fixture")
    first = check(draft)
    row = deepcopy(ROWS[3])
    row[4] += 0.01
    changed = content_trials.single(
        draft, dict(key="A", part=4, row=row, reason="thickness")
    )
    second = check(changed)
    assert first["arms"] == second["arms"] == [2, 3]
    assert first["depthM"] - second["depthM"] == pytest.approx(0.01)
    assert first["spanM"] == second["spanM"]
    assert draft["mounts"] == ROWS


def test_visibility_veto_reaches_design_summary_without_changing_control():
    proof = dict(
        route=dict(status="reached", front="south", standingM=[1, 2], lengthM=3),
        neighbors={},
        support="s",
        touch=["x"],
        views={"station": dict(supportPx=300, partPx=[120, 0])},
        blind=dict(observed="单块可见", unknown="其他结构未知"),
        vision=dict(
            structured=True,
            controlCommon=[1],
            pairCommon=[1, 2],
            direct=[1],
            features=[dict(state="seen", kind="outline", ids=[2])],
        ),
    )
    snapshot = canonical(proof)
    assert content_trials.describe(proof)["vision"]["eligible"] is False
    assert canonical(proof) == snapshot
    proof["vision"]["features"][0]["ids"] = [1]
    assert content_trials.describe(proof)["vision"]["eligible"] is True
