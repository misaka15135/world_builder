"""Atrium-1. Static access, gallery edge closure and actual BMesh, local ENU m."""

from collections import defaultdict
from math import ceil

import numpy as np
import pytest

from wb import components
from wb import landmark_atrium as atrium
from wb.architecture import Construction, realize
from wb.common import Invalid
from wb.component_edit import preflight
from wb.geometry import BlenderBuilder, detect
from wb.parametric.kit import surface

from .test_architecture import BASE


def build(width=23, depth=10, pitch=4.2, levels=4, escalators=True):
    plan = dict(BASE, levels=levels, rooms=["hall"] * levels, roof="flat")
    c = Construction(
        plan, [width + 6, depth + 6, pitch * levels + 0.28], landmark_facade="glass"
    )
    for j in range(levels):
        c.layer = "level" + str(j + 1)
        c.index.floor = c.index.group(c.layer, kind="level")
        slab = j * c.pitch + 0.08
        if not j:
            c.box("slab", "oak", 0, 0, slab, width + 6, depth + 6, 0.16)
        else:
            for s in (-1, 1):
                c.box("slab", "oak", 0, s * (depth + 3) / 2, slab, width + 6, 3, 0.16)
                c.box("slab", "oak", s * (width + 3) / 2, 0, slab, 3, depth, 0.16)
        atrium.build(c, j, width, depth, escalators)
        assert c.index.unit is None
    c.layer = "roof"
    c.box("cornice", "stone", 0, 0, pitch * levels + 0.14, width + 6, depth + 6, 0.28)
    return c


@pytest.mark.parametrize(
    "width,depth,pitch", [(12, 8, 3.2), (16, 8, 5.5), (23, 10, 4.2), (28, 14, 6.8)]
)
def test_stacked_pairs_provide_two_continuous_paths(width, depth, pitch):
    c = build(width, depth, pitch)
    boxes = preflight(c)
    assert c.counts["escalators"] == 6
    assert not c.counts["flights"]
    groups = defaultdict(list)
    for p, box in boxes.items():
        if "/escalator" in p:
            groups[p.rsplit("/", 1)[0]].append((p.rsplit("/", 1)[1], *box))
    assert len(groups) == 6
    for group, parts in groups.items():
        j = int(group.split("/")[0][5:]) - 1
        direction = 1 if j % 2 == 0 else -1
        steps = [b for k, a, b in parts if k.startswith("stepPlate")]
        assert len(steps) == 2 * ceil(pitch / 0.39)
        assert np.all(np.diff([v[0] for v in steps]) * direction > 0.28)
        assert np.allclose(np.diff([v[2] for v in steps]), pitch / len(steps))
        decks = [(a, b) for k, a, b in parts if k.startswith("entryDeck")]
        assert len(decks) == 2
        for i, (a, b) in enumerate(decks):
            assert b[0] - a[0] >= 1.60 - 1e-6
            assert (b[0] if direction == 2 * i - 1 else -a[0]) == pytest.approx(
                width / 2
            )
            assert b[2] == pytest.approx(
                (j + i) * pitch + (0.176 if i + j == 0 else 0.16)
            )
        assert steps[-1][2] == pytest.approx(decks[-1][1][2])
    # At grade the entrance axis can split toward either end under no low overhang.
    for path, (a, b) in boxes.items():
        if "/atrium/" in path and a[2] < 2.26:
            assert a[1] > 0


@pytest.mark.parametrize("enabled", [True, False])
def test_only_the_real_platforms_interrupt_the_glass_perimeter(enabled):
    c = build(escalators=enabled)
    boxes = preflight(c)
    assert ("gardenSeat" in c.tools) != enabled
    assert all(surface(color) for color in {cell[2] for cell in c.cells})
    for level in (1, 2, 3):
        z = 0.16 + level * c.pitch
        for end in (-1, 1):
            intervals = []
            for path, (a, b) in boxes.items():
                if (
                    "/guardShoe" in path
                    and abs(a[2] - z) < 1e-6
                    and a[0] <= end * 11.58 <= b[0]
                ):
                    intervals.append((a[1], b[1]))
                elif (
                    "/entryDeck" in path
                    and abs(b[2] - z) < 1e-6
                    and a[0] <= end * 11.49 <= b[0]
                ):
                    intervals.append((a[1], b[1]))
            segments = sorted(
                (max(-5, x), min(5, y)) for x, y in intervals if x < 5 and y > -5
            )
            assert segments[0][0] == pytest.approx(-5)
            assert segments[-1][1] == pytest.approx(5)
            assert all(abs(a[1] - b[0]) < 2e-6 for a, b in zip(segments, segments[1:]))


def test_undersized_opening_fails_before_placing_a_partial_flight():
    assert not atrium.fits(5.5, 12, 9)
    assert not atrium.fits(4.2, 20, 7.9)
    with pytest.raises(Invalid, match="平台不足"):
        build(12, 9, 5.5)


@pytest.mark.skipif(not detect(), reason="requires Blender")
@pytest.mark.parametrize("enabled", [True, False])
def test_edited_atrium_binds_and_passes_native_clearance_rays(enabled):
    c = build(18, 9, 5.5, levels=3, escalators=enabled)
    asset, _, report = realize(c, BlenderBuilder(detect()), lambda: True)
    assert not report["overlaps"] and not report["blocked"]
    if enabled:
        assert report["probes"] >= c.counts["escalators"] * 30
        assert {"riseBar", "fallBar"} <= c.tools
    tree = components.binding(c, asset.mesh)
    components.validate(tree, len(asset.mesh["indices"]))
    assert set(tree["spans"]) == set(c.index.paths)
