"""SupportFrame-1, Portable-2. Building ENU and visitor-local XYZ, metres."""

from copy import deepcopy

import pytest

from tests.test_mas_geometry_preview import POINT, ROWS
from wb import (
    assembly,
    assembly_draft,
    assembly_faces,
    assembly_layout,
    geometry_bridge,
    portable,
    sample_tools,
)
from wb.common import Invalid, canonical


@pytest.fixture(params=[(1.11, 0.1165, 0.356, 0.801), (1.20, 0.75, 0.106, 0.8007)])
def case(request):
    z, width, depth, ratio = request.param
    center = [-2.3, 1.4, z]
    site = dict(centerM=center, wall="west", limitM=[width, depth, 0.37])
    rows = deepcopy(ROWS)
    rows[0][3], rows[1][3] = -ratio, ratio
    expanded, radial = sample_tools.expand(rows, limit=site["limitM"])
    parts, view = assembly_layout.preview(
        expanded, site["limitM"], assembly.MATERIALS, site
    )
    base = [-3, 0.7, z - 0.08, -1.6, 2.1, z]
    place = portable.anchor(POINT, "east", center, base)
    paths = [POINT.rpartition("/")[0] + f"/portable1/module{i}" for i in range(1, 4)]
    kit = portable.package(
        parts, paths, [place], radial, support_bridge=geometry_bridge.external(rows)
    )
    boxes = {POINT: base}
    for path, body in zip(paths, view["boxesM"]):
        boxes[path] = body["buildingBoundsM"]
    return site, expanded, kit, place, paths, boxes


def test_measured_bridge_must_still_touch_after_coordinate_round_trip(case):
    site, _, kit, place, paths, boxes = case
    prior = canonical(case)
    local = portable.measure(kit, place, paths, boxes)
    joint = geometry_bridge.check_roots(kit["parts"], [], kit["supportBridge"], local)
    assert joint["spanM"] == pytest.approx(kit["parts"][2][4], abs=1e-6)
    for cell, path in zip(local, paths):
        lo, hi = boxes[path][:3], boxes[path][3:]
        xyz = [(a + b) / 2 for a, b in zip(lo, hi)]
        assert assembly_faces.local_point(
            xyz, site["centerM"], site["wall"]
        ) == pytest.approx(cell[:3], abs=1e-6)
    assert canonical(case) == prior


def test_raised_solid_detachment_and_site_limit(case):
    site, expanded, kit, place, paths, boxes = case
    z = site["centerM"][2]
    # Occupies the clear aperture without touching the table or entering the beam.
    intrusion = [-2.31, 1.39, z + 0.02, -2.29, 1.41, z + 0.03]
    with pytest.raises(Invalid, match="孔隙"):
        portable.measure(kit, place, paths, dict(boxes, raised=intrusion))
    for path in paths:
        raised = deepcopy(boxes)
        raised[path][2] += 0.0005
        raised[path][5] += 0.0005
        with pytest.raises(Invalid):
            portable.measure(kit, place, paths, raised)
    too_wide = deepcopy(expanded)
    too_wide[0][5] = site["limitM"][0] + 0.001
    state, parts, _ = assembly_draft.inspect(too_wide, site, assembly.MATERIALS)
    assert not state["valid"] and state["outside"][0][0] == 1
    with pytest.raises(Invalid, match="超出可用空间"):
        assembly.positions(parts, site["limitM"])
