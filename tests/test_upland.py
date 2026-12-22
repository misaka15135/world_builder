"""Site-1 and Bank-1: ENU metres, shared placement and surface constraints."""

import numpy as np

from wb.composition import landscape, upland
from wb.geometry import validate_mesh
from wb.scene import solids


def test_seeded_upland():
    p = dict(environment="outdoor", size=[100, 120, 48], aisle=[0, 0, 0])
    choice = dict(kind="mountain", river=False, axis="x", side="low", surface="grass")
    specs = dict(tree=dict(name="松树", region="free", size=[3, 3, 9]))
    assert upland.applies(p, "山林，无河流")
    assert not upland.applies(p, "山林，有河流")

    def run(seed):
        t = upland.select(choice, p, "山林", seed)["upland"]
        pos = dict(tree=[[10, 10 + i * 4, 0, 0] for i in range(21)])
        grid = upland.grade(p, t, specs, pos)
        x, y, z = grid
        for a, b, c, _ in pos["tree"]:
            i = x[0].searchsorted(a)
            j = y[:, 0].searchsorted(b)
            assert np.all(z[j - 1 : j + 1, i - 1 : i + 1] == c) and 0 <= c <= 39
        assert np.ptp([v[2] for v in pos["tree"]]) > 3
        return grid, pos

    grid, pos = run(85)
    assert pos == run(85)[1] and pos != run(86)[1]
    asset, slots = upland.mesh(grid, "grass").pack("ground", "compose")
    solids(asset.mesh, validate_mesh(asset.mesh, len(slots)))


def test_seeded_banks():
    site = dict(terrain=dict(axis="y", center=50, waterM=9, reliefM=6))
    a, b = [landscape.seed_banks(site, s) for s in (41, 42)]
    assert a == landscape.seed_banks(site, 41) and a != b
    assert "bankProfile" not in site["terrain"]

    def reserve(value):
        return list(landscape.reserved(dict(**value, size=[160, 120, 24], routes=[])))

    assert reserve(a)[0] != reserve(b)[0] and reserve(a)[2] == reserve(b)[2]
