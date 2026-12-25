"""Hillside-1. Coupled house pads, approaches and path grades in local ENU metres."""

import numpy as np
import shapely as sh

from . import highland, terraces

VERSION = "Hillside-1"
SLOPE = 0.175


def lots(net):
    return [
        sh.Polygon(terraces.pad(x, y, a, w, d))
        for x, y, w, d, a in net["rural"]["lotsM"]
    ]


def grade(net, size, water):
    """Compute a common elevation field subject to fixed lowland reservations."""
    rural = net.get("rural")
    if (
        not rural
        or not net["terrain"]["hills"]
        or net["radiusM"]
        or rural.get("common")
        or net.get("aqueduct")
        or net.get("bankMargins")
    ):
        return
    plots = lots(net)
    if not plots:
        return
    fixed = [sh.box(*b) for b in [*net["plazas"], *net.get("openBlocksM", [])]]
    if not water.is_empty:
        fixed.append(water.buffer(6.5))
    x, y = np.array(rural["lotsM"])[:, :2].T
    natural = highland.Surface(size, net["terrain"], net["centerM"]).natural(x, y)
    limit = max(0, min(8.5, size[2] - 4))
    heights = np.clip(natural * 0.56, 0, limit)
    if fixed:
        heights = np.minimum(heights, sh.distance(plots, sh.union_all(fixed)) * SLOPE)
    # Propagate tighter bounds through close neighbours, even if a chain of
    # adjoining lots separates the first house from the fixed river bank.
    distances = sh.distance(np.array(plots)[:, None], np.array(plots)[None, :])
    costs = np.maximum(0, distances - 0.2) * SLOPE
    for _ in plots:
        revised = np.min(heights[None, :] + costs, axis=1)
        if np.array_equal(heights, revised):
            break
        heights = revised
    if np.max(heights) < 0.045:
        return
    rural["grade"] = dict(
        version=VERSION,
        padM=heights.round(4).tolist(),
        maxFieldGrade=SLOPE,
        rangeM=round(float(np.ptp(heights)), 4),
    )


class Field:
    def __init__(self, net):
        self.plots = lots(net)
        self.fields = [sh.box(*b) for b in net.get("openBlocksM", [])]
        self.heights = np.asarray(net["rural"]["grade"]["padM"])
        self.index = sh.STRtree(self.plots)
        self.radius = max(self.heights) / SLOPE + 0.1

    def __call__(self, x, y):
        x, y = np.broadcast_arrays(x, y)
        q = sh.points(x.ravel(), y.ravel())
        i, j = self.index.query(q, predicate="dwithin", distance=self.radius)
        z = np.zeros(len(q))
        np.maximum.at(
            z, i, self.heights[j] - SLOPE * sh.distance(q[i], self.index.geometries[j])
        )
        return z.reshape(x.shape)

    def ground(self, mesh, base, flat, pads, ways, tiles):
        # Use exact level tops. Never interpolate a hillside through a house.
        from . import civil

        for plot, height in zip(self.plots, self.heights, strict=True):
            civil.extrude(mesh, base, plot, -2, float(height))
        for field in self.fields:
            civil.extrude(mesh, base, field, -2, 0)
        banks = flat.difference(
            sh.union_all([*self.plots, *self.fields, pads, ways], grid_size=0.001),
            grid_size=0.001,
        )
        terraces.terrain_patch(mesh, base, banks, tiles, self, -2, 0)
