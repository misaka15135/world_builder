"""Ferry-1. Static paired river landings and one unpowered scow per crossing."""

import math

import numpy as np
import shapely as sh

from wb.parametric.kit import Mesh


def count(waterfront):
    return sum(
        i["count"] for i in (waterfront or {}).get("items", []) if i["kind"] == "ferry"
    )


def allocate(plan, network, net, graph):
    """Keep road approaches. A ferry occupies a crossing instead of a road deck."""
    f = plan.get("waterfront")
    n = count(f)
    if not n or net.get("radiusM"):
        return
    routes = net["bridges"][:n]
    net.update(ferryRoutes=routes, bridges=net["bridges"][len(routes) :])
    graph["ferryCrossings"] = len(routes)
    network.update(ferries=len(routes), bridges=len(net["bridges"]))


def models(ends, width, water, recipe):
    start, end = np.array(ends, dtype=float)
    mid = (start + end) / 2
    distance = float(np.linalg.norm(end - start))
    u = (end - start) / distance
    v = np.array([-u[1], u[0]])
    yaw = math.atan2(u[1], u[0])
    beam = min(2.75, width - 0.25, recipe["beamM"])
    if beam < 1.2:
        return
    full = distance / 2
    # Sample the wet part across the entire vessel beam. Include pile clearance.
    for inset in (2.7, 3.2, 3.75, 4.5, 5.4):
        wet = full - inset
        if wet < 1.70:
            return
        if water.covers(
            sh.Polygon(
                [
                    mid + i * wet * u + j * (beam / 2 + 0.12) * v
                    for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))
                ]
            )
        ):
            break
    else:
        return
    length = min(2 * wet - 0.58, recipe["lengthM"], 8.5)
    if length < 2.65:
        return
    dock = Mesh()
    boat = Mesh()
    wood = recipe["body"]
    for side in (-1, 1):
        # z=0 is water, shore at +0.4 m, lane at +0.895 m.
        inner = wet - 0.11
        outer = full + 0.31
        deck = outer - inner
        x = side * (inner + outer) / 2
        dock.box("walnut", (x, 0, 0.929), (deck, beam, 0.061))
        n = math.ceil(deck / 0.25)
        for i in range(n):
            dock.box(
                wood,
                (side * (inner + (i + 0.5) * deck / n), 0, 0.983),
                (deck / n - 0.009, beam, 0.05),
            )
        for t in (-1, 1):
            y = t * (beam / 2 - 0.11)
            dock.rod(
                "walnut",
                (side * (wet - 0.005), y, 0),
                (side * (wet - 0.005), y, 1.42),
                0.097,
                8,
            )
            dock.rod(
                "oak",
                (side * (wet - 0.005), y, 1.42),
                (side * (wet - 0.005), y, 1.49),
                0.123,
                8,
            )
            for p in (0.37, 0.68, 0.95):
                dock.box(
                    wood, (side * (inner + deck * p), y, 1.418), (0.095, 0.095, 0.82)
                )
            dock.box(
                wood,
                (side * (inner + deck * 0.65), y, 1.8),
                (deck * 0.63, 0.087, 0.082),
            )
            dock.box(
                "burr",
                (side * (inner + deck * 0.65), y, 1.41),
                (deck * 0.63, 0.075, 0.061),
            )
    boat.box("walnut", (0, 0, 0.14), (length, beam * 0.79, 0.28))
    boat.box(wood, (0, 0, 0.405), (length, beam, 0.25))
    for i in range(8):
        boat.box(
            "oak" if i % 3 else "burr",
            (0, beam * ((i + 0.5) / 8 - 0.5), 0.56),
            (length, beam / 8 - 0.012, 0.06),
        )
    for t in (-1, 1):
        y = t * (beam / 2 - 0.07)
        for i in range(5):
            boat.box(wood, (length * (i - 2) * 0.21, y, 0.98), (0.09, 0.09, 0.78))
        boat.box(wood, (0, y, 1.37), (length * 0.91, 0.09, 0.09))
        boat.box(recipe["accent"], (0, y, 0.92), (length * 0.91, 0.05, 0.055))
    # Mooring posts and a folded ramp, separated from the landing.
    boat.box("burr", (-length * 0.46, 0, 0.98), (0.075, beam * 0.79, 0.78))
    for y in (-beam * 0.28, beam * 0.28):
        boat.box("walnut", (-length * 0.46, y, 0.97), (0.117, 0.09, 0.74))
        boat.rod("iron", (length * 0.34, y, 0.59), (length * 0.34, y, 0.89), 0.062, 8)
    position = mid + u * (-inner + 0.24 + length / 2)
    return [
        (dock, mid, distance + 0.62, beam, yaw),
        (boat, position, length, beam, yaw),
    ]


def place(world, rows, net, water, evidence, source):
    routes = net.get("ferryRoutes", [])
    for j, (row, route) in enumerate(zip(rows, routes)):
        if source.get("excludedBanksM") and any(
            math.dist(pos, np.mean(route["ends"], axis=0)) < math.dist(*route["ends"])
            for pos in source["excludedBanksM"]
        ):
            continue
        pair = models(route["ends"], route["widthM"], water, row)
        if not pair:
            continue
        parent = world.group(f"group_ferry{j}", row["name"])
        pier = None
        for kind, (mesh, pos, l, b, angle) in zip(
            ("pier", "vessel"), pair, strict=True
        ):
            key = f"ferry_{kind}_{j}"
            world.define(key, mesh)
            ident = world.put(
                key,
                [*pos.tolist(), evidence["waterlineM"] + 0.00001],
                parent,
                yaw=angle,
                name=row["name"] + (" · 两岸" if not pier else " · 渡船"),
                kind="item_" + kind,
            )
            info = dict(
                id=ident,
                kind=kind,
                name=row["name"],
                form="scow" if pier else "paired",
                lengthM=round(l, 4),
                beamM=b,
                originM=pos.tolist(),
                bearingRad=angle,
                route=j,
            )
            if pier:
                info["pierId"] = pier
            else:
                pier = ident
                info.update(access="street", endsM=route["ends"], landings=2)
            evidence["instances"].append(info)


def verify(pier, net, water, vertices, records, footprints):
    """Test each actual bank separately. The hull across both would hide the gap."""
    from wb.common import require
    from wb.scene import Conflict

    index = pier["route"]
    routes = net.get("ferryRoutes", [])
    require(type(index) is int and 0 <= index < len(routes), "缺少渡运线路")
    start, end = np.asarray(routes[index]["ends"], dtype=float)
    center = (start + end) / 2
    proj = (vertices[:, :2] - center) @ (end - start)
    key = pier["id"]
    vessels = [
        v["id"]
        for v in records.values()
        if v.get("pierId") == key and v.get("form") == "scow"
    ]
    require(len(vessels) == 1, "两岸渡点需有配套渡船")
    gap = math.inf
    for part, point in ((vertices[proj < 0], start), (vertices[proj > 0], end)):
        hull = sh.convex_hull(sh.multipoints(part[:, :2]))
        if (
            hull.is_empty
            or not hull.buffer(0.02).covers(sh.Point(point))
            or not hull.intersects(water)
            or water.covers(hull)
        ):
            raise Conflict("FERRY_BANK", [key])
        gap = min(gap, hull.distance(footprints[vessels[0]]))
    if gap > 1:
        raise Conflict("FERRY_GAP", [key, vessels[0]])
