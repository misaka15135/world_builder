"""PrecinctParts-1 geometry checks. Local ENU metres, -Y street frontage."""

import manifold3d as mf
import numpy as np
import pytest

from wb.common import Invalid
from wb.game_map.precinct_parts import build, section
from wb.geometry import validate_mesh
from wb.scene import solids

_STYLES = ("fortified", "cloister", "palace", "campus")


@pytest.mark.parametrize("style", _STYLES)
@pytest.mark.parametrize(
    "kind,size",
    [
        ("gate", (9, 3, 7)),
        ("gate", (17.5, 7, 14)),
        ("wall", (1, 0.6, 1.5)),
        ("wall", (46, 3.8, 8.5)),
        ("tower", (4, 4, 7)),
        ("tower", (12, 10, 28)),
        ("hall", (34, 17, 23.5)),
        ("wing", (7, 7, 5.5)),
    ],
)
def test_precinct_wir_solids_exact_bounds_and_passage(kind, size, style):
    w, d, h = size
    asset, slots = build(kind, size, style).pack(
        "precinct" + kind.title() + "_0", "game"
    )
    xyz = validate_mesh(asset.mesh, len(slots))
    bodies = solids(asset.mesh, xyz)
    assert all(not body.is_empty() and body.volume() > 0 for body in bodies)
    assert np.allclose(xyz.min(0), [-w / 2, -d / 2, 0])
    assert np.allclose(xyz.max(0), [w / 2, d / 2, h])
    if kind == "gate":
        passage = mf.Manifold.cube([4.6, d + 0.1, 4.6]).translate(
            [-2.3, -d / 2 - 0.05, 0]
        )
        assert all((body ^ passage).is_empty() for body in bodies)
    if kind in {"hall", "wing"}:
        eave, levels = section(size, style)
        assert 1 <= levels <= 16 and eave < h
        cavity = mf.Manifold.cube([w - 1.48, d - 1.48, eave - 0.18]).translate(
            [-(w - 1.48) / 2, -(d - 1.48) / 2, 0.04]
        )
        assert any((cavity - body).is_empty() for body in bodies)


@pytest.mark.parametrize(
    "kind,size,style",
    [
        ("gate", (8, 4, 10), "fortified"),
        ("gate", (10, 2, 10), "fortified"),
        ("gate", (10, 4, 6), "fortified"),
        ("hall", (17, 17, 12), "other"),
        ("prop", (17, 17, 12), "palace"),
    ],
)
def test_invalid_precinct_dimensions_and_roles(kind, size, style):
    with pytest.raises(Invalid):
        build(kind, size, style)
