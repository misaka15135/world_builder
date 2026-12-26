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
