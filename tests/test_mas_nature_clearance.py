"""TrailProbe-1. ENU metres, actual pavement and deliberately missed obstacles."""

from copy import deepcopy

import numpy as np
import pytest

from tests.test_mas_nature_path import slabs
from tests.test_mas_nature_trail import inspect
from wb import nature_clearance, nature_path, nature_space, nature_trail, nature_views
from wb.common import canonical, decode


def fixture():
    layers, stats, size = slabs()
    access, lines = nature_path.survey(layers, stats, size)
    layer = layers["land1"]
    # The segment runs west. Right shoulder is north, 0.03 m above the centre.
    for vertices, _, _ in layer.blocks["sand"]:
        top = vertices[:, 2] > 0
        vertices[top, 2] += (vertices[top, 1] - 6) * 0.1
    # Keep the measured centreline, but place an obstacle between old probes.
    layer.box("leaf", [4.5, 6, 2.1], [0.11, 0.11, 0.2])
    layer.box("leaf", [4.5, 6.3, 2.1], [0.11, 0.11, 0.2])
    layer.box("leaf", [4.5, 6, 2.8], [0.1, 0.1, 0.2])
    layer.verge_trees = {
        "0.0.0": nature_space.Tree((4.5, 7, 1), 4, 0.4, (("leaf", 0), ("leaf", 1)))
    }
    return layers, access, lines, size


def test_actual_slope_and_first_owner_between_sparse_probes():
    layers, access, lines, _ = fixture()
    items = list(nature_views.meshes(layers, None, {}))
    old = nature_path.overhead(items, lines)
    assert old["hits"] == [] and old["status"] == "legacy_sparse"
    report = nature_path.overhead(items, lines, layers=layers)
    assert report["centerHits"] == 1 and report["hitCount"] == 2
    assert report["maxStepM"] <= 0.30 and report["passage"] == "unverified"
    assert report["unsupported"] == 0
    shoulder, centre = report["hits"]
    assert shoulder == [
        0,
        5,
        0.97,
        -0.3,
        4.5,
        6.3,
        1.03,
        "land1/leaf",
        "verge/0.0.0",
        1,
    ]
    assert centre == [0, 5, 1.0, 0.0, 4.5, 6.0, 1.0, "land1/leaf", "verge/0.0.0", 1]
    result = nature_path.request(
        dict(hit=1, reason="核实低枝"), access, dict(overhead=report)
    )
    assert result["segmentReceipt"] == dict(report["segmentReceipts"])[0]
    assert result["receipt"] == report["receipt"] and result["applied"] is False


def test_agent_segment_rechecks_matching_witness_and_tracks_actual_change():
    layers, _, lines, size = fixture()
    baseline = nature_clearance.scan(layers, lines, 2.3)
    request = inspect(0, None)
    del request["station"]
    request.update(segment=0)
    spec = nature_trail.setup(
        request, layers, size, [[0, "land1", 6, 6, 1]], 0, "保留步道", lines=lines
    )
    spec = decode(canonical(spec))

    def measure():
        return nature_trail.measure(layers, spec)["protection"]["clearance"]

    check = measure()
    assert check["hits"] == baseline["hits"]
    assert check["segmentReceipts"] == baseline["segmentReceipts"]
    vertices = layers["land1"].blocks["leaf"][1][0]
    vertices[:, 2] += 0.1
    changed = measure()
    assert changed["hits"][0][2] == 1.07
    assert changed["segmentReceipts"] != baseline["segmentReceipts"]


def test_missing_shoulder_cannot_be_counted_as_clear_or_supported_by_another_region():
    layers, _, lines, _ = fixture()
    layer = layers["land1"]
    # Shrink only the slab width around the centre, leaving its two edges intact.
    layers["land2"].blocks["ochre"].extend(deepcopy(layer.blocks["sand"]))
    for v, _, _ in layer.blocks["sand"]:
        v[:, 1] = 6 + (v[:, 1] - 6) * 0.1
    report = nature_clearance.scan(layers, lines[:1])
    assert report["status"] == "partial" and report["unsupported"] > 0
    assert report["centerHits"] == report["hitCount"] == 1
    assert {r[1] for r in report["missing"]} == {-0.3, 0.3}


def test_unrelated_paint_and_suspended_sand_are_not_pavement():
    layers, _, lines, _ = fixture()
    layers["land1"].box("ochre", [0, 0, 1], [0.1, 0.1, 2])
    layers["land1"].box("sand", [4.5, 6, 1.25], [0.11, 0.11, 0.1])
    report = nature_clearance.scan(layers, lines[:1])
    assert report["unsupported"] == 0
    assert report["hits"][1][2:9] == [0.2, 0, 4.5, 6, 1, "land1/sand", None]


def test_taller_limit_adds_shoulder_without_changing_center_or_duplicating_joint():
    layers, _, lines, _ = fixture()
    layer = layers["land1"]
    layer.box("leaf", [3, 5.7, 3.2], [0.1, 0.1, 0.2])
    layer.box("bark", [6, 6, 2.5], [0.1, 0.1, 0.2])
    low = nature_clearance.scan(layers, lines, 2)
    high = nature_clearance.scan(layers, lines, 2.3)
    assert low["centerHits"] == high["centerHits"] == 2
    assert low["hitCount"] == 3 and high["hitCount"] == 4
    assert high["receipt"] != low["receipt"]
    assert [0, 10, 2.13, 0.3, 3, 5.7, 0.97, "land1/leaf", None, 1] in high["hits"]
    assert sum(row[-1] for row in high["hits"]) == high["hitCount"] + 1


def test_context_references_require_equal_evidence_and_leave_event_records_intact():
    layers, _, lines, _ = fixture()
    baseline = nature_clearance.scan(layers, lines)
    layers["land1"].blocks["leaf"][1][0][:, 2] += 0.1
    changed = nature_clearance.scan(layers, lines)
    reports = {
        key: dict(overhead=deepcopy(value))
        for key, value in zip(
            ("draft", "A", "B", "C"),
            (baseline, baseline, changed, changed),
            strict=True,
        )
    }
    observed = nature_path.observations(reports)
    assert observed["A"]["overhead"] == {"sameAs": "draft"}
    assert observed["C"]["overhead"] == {"sameAs": "B"}
    assert observed["B"]["overhead"]["hits"] != observed["draft"]["overhead"]["hits"]
    assert reports["A"]["overhead"] == baseline


@pytest.mark.parametrize("dz", [-1.0, 2.3002])
def test_batched_vertical_first_contact_matches_existing_segment_intersection(dz):
    layers, _, _, _ = fixture()
    tri, _, _ = nature_clearance.geometry(layers)
    rng = np.random.default_rng(192)
    pts = rng.uniform([0, 0, 0.5], [28, 12, 2.8], (300, 3))
    reference = nature_trail.hits(tri, pts, pts + [0, 0, dz])
    actual = nature_clearance.vertical(
        tri, tri.min(axis=1).T, tri.max(axis=1).T, np.arange(len(tri)), pts, dz
    )
    assert actual == reference
