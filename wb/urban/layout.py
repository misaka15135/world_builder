"""Allocate complete blocks first. All parcels use outer support dimensions in metres."""

import math
import random

from wb.common import require

from .scale import HOUSE_M


def split(rect, box):
    x, y, u, v = rect
    a, b, c, d = box
    return [
        r
        for r in [(x, y, a, v), (c, y, u, v), (a, y, c, b), (a, d, c, v)]
        if r[2] - r[0] >= 3 and r[3] - r[1] >= 3
    ]


def reserve(p, blocks):
    w, d, _ = p["size"]
    space = [(x + 3, y + 3, u - 3, v - 3) for x, y, u, v in blocks]
    fixed = []
    requests = [(a, j) for a in p["landmarks"] for j in range(a["count"])]
    for a, j in sorted(requests, key=lambda t: -math.prod(t[0]["size"][:2])):
        zone = a["zone"]
        target = {
            "north": (0.5, 0.83),
            "south": (0.5, 0.17),
            "west": (0.15, (j + 1) / (a["count"] + 1)),
            "east": (0.85, (j + 1) / (a["count"] + 1)),
            "center": (0.5, 0.5),
            "flanks": (0.18 if j % 2 == 0 else 0.82, 0.28 if j % 4 < 2 else 0.72),
        }.get(zone, ((0.23 + j * 0.618) % 1, (0.4 + j * 0.382) % 1))
        tx, ty = target[0] * w, target[1] * d
        width, depth, _ = a["size"]
        anchor = a["name"] in p.get("anchorNames", ())
        margin = 1 if a["type"] == "building" else 0.4
        dx, dy = width / 2 + margin, depth / 2 + margin
        candidates = []
        for rect in space:
            x, y, u, v = rect
            if u - x < dx * 2 or v - y < dy * 2:
                continue
            cx, cy = min(u - dx, max(x + dx, tx)), min(v - dy, max(y + dy, ty))
            if anchor:
                if y < 3.01 or not any(abs(y - b - 3) < 1e-6 for _, b, _, _ in blocks):
                    continue
                cy = min(v - dy, y + dy + 4)
            if (
                (zone == "north" and cy < d * 0.64)
                or (zone == "south" and cy > d * 0.36)
                or (zone == "flanks" and abs(cx - tx) > 0.23 * w)
                or (zone == "east" and cx < w * 0.64)
                or (zone == "west" and cx > w * 0.36)
                or (zone == "center" and max(abs(cx - tx) / w, abs(cy - ty) / d) > 0.22)
            ):
                continue
            score = ((cx - tx) / w) ** 2 + ((cy - ty) / d) ** 2
            candidates.append((score, cx, cy, rect))
        require(
            candidates,
            f"{zone} 区域放不下 {a['name']}，请调整道路，该处街坊净宽至少{width + 8}米、净深至少{depth + 8}米",
        )
        _, cx, cy, rect = min(candidates)
        space.remove(rect)
        space.extend(
            split(rect, (cx - dx, rect[1] if anchor else cy - dy, cx + dx, cy + dy))
        )
        fixed.append((a, cx, cy, j))
    return fixed, space


def nearest(ds, x, y, p):
    return min(
        range(len(ds)),
        key=lambda i: (
            (x * 100 / p["size"][0] - ds[i]["center"][0]) ** 2
            + (y * 100 / p["size"][1] - ds[i]["center"][1]) ** 2
        ),
    )


def parcels(space, p, ds):
    lots = []
    pitch = max(p["lotM"], math.sqrt(math.prod(p["size"][:2]) / 200))
    for a, b, c, d in space:
        if min(c - a, d - b) < 8:
            continue
        i = nearest(ds, (a + c) / 2, (b + d) / 2, p)
        target = pitch * ds[i]["plot"]
        nx, ny = [
            min(8, max(1, min(round(length / target), int(length / (HOUSE_M + 1.1)))))
            for length in (c - a, d - b)
        ]
        dx, dy = (c - a) / nx, (d - b) / ny
        for k in range(nx):
            for j in range(ny):
                x, y = a + (k + 0.5) * dx, b + (j + 0.5) * dy
                lots.append((x, y, dx, dy, nearest(ds, x, y, p)))
    require(len(lots) <= 600, "街区超出600个普通地块，请增大地块面宽")
    return lots


def buildings(p, ds, fixed, lots, adjust, seed):
    w, d, h = p["size"]
    rng = random.Random(seed)
    for a, x, y, j in fixed:
        if a["type"] == "building":
            yield (nearest(ds, x, y, p), x, y, *a["size"], a, j)
    area = sum(dx * dy for _, _, dx, dy, _ in lots)
    base = sum(math.prod(a["size"][:2]) for a, *_ in fixed if a["type"] == "building")
    ratio = math.sqrt(max(0.15, (w * d * p["coverage"] - base) / max(area, 1)))
    for x, y, dx, dy, i in lots:
        low, high = ds[i]["heightM"]
        center = ds[i]["center"]
        r = math.hypot(x / w - center[0] / 100, y / d - center[1] / 100)
        weight = max(0, min(1, 0.91 - 1.4 * r + rng.uniform(-0.43, 0.28)))
        z = low + (high - low) * weight
        z *= 1 + (adjust["front"] - 1) * max(0, 1 - 1.5 * y / d)
        influence = max(
            (
                1
                - math.hypot(x - cx, y - cy)
                / max(2 * max(a["size"][:2]), a["size"][2] * 1.2)
                for a, cx, cy, _ in fixed
                if a["type"] == "building"
            ),
            default=0,
        )
        z *= 1 - (1 - adjust.get("focusScale", 1)) * max(0, influence)
        width, depth = [
            min(
                length - 1.1,
                max(HOUSE_M, length * ratio * rng.uniform(0.82, 1.06) * adjust["fill"]),
            )
            for length in (dx, dy)
        ]
        if adjust.get("districtFill"):
            width, depth = [
                min(
                    length - 1.2,
                    max(
                        HOUSE_M,
                        length * adjust["districtFill"] * rng.uniform(0.955, 1.045),
                    ),
                )
                for length in (dx, dy)
            ]
        yield (
            i,
            x,
            y,
            round(width, 4),
            round(depth, 4),
            round(min(h, max(4, z)), 3),
            None,
            0,
        )


def fit_roads(r, p):
    """Project proposed cuts onto feasible intervals, merging minor streets last."""
    from wb.common import Invalid, fields, vector

    from .plan import streets

    fields(r, "x y")

    def candidates(axis):
        length = p["size"][axis]
        rows = r["xy"[axis]]
        require(
            isinstance(rows, list)
            and 1 <= len(rows) <= 10
            and all(vector(a, 2, 0, 100) and 5 <= a[1] <= 20 for a in rows),
            "道路位置或宽度无效",
        )
        rows = sorted(rows)
        yield rows
        while rows:
            if len(rows) == 1 and p.get("anchorNames"):
                # With one through street there is no middle block. Put the
                # road below the entrance, leaving a real block on both sides.
                width = rows[0][1]
                span = max(
                    a["size"][axis]
                    for a in p["landmarks"]
                    if a["name"] in p["anchorNames"]
                )
                edge = max(24.01, (length - span) / 2 - (8 if axis else 4) - width)
                yield [[100 * (edge + width / 2) / length, width]]
            # Keep the widest through routes, return remaining space in proportion
            # to the original relative spacing. No uniform grid is substituted.
            gaps = []
            edge = 0
            for pct, width in rows:
                pos = pct * length / 100
                gaps.append(max(0, pos - width / 2 - edge))
                edge = pos + width / 2
            gaps.append(max(0, length - edge))
            lower = [24.001] * len(gaps)
            for a in p["landmarks"]:
                zone = a["zone"]
                indexes = [max(range(len(gaps)), key=gaps.__getitem__)]
                if zone == "center":
                    indexes = [len(gaps) // 2]
                if zone == ("west", "south")[axis]:
                    indexes = [0]
                if zone == ("east", "north")[axis]:
                    indexes = [-1]
                if zone == "flanks":
                    indexes = (
                        [0, -1] if not axis else [len(gaps) // 4, len(gaps) * 3 // 4]
                    )
                for i in indexes:
                    extra = 4 if axis and a["name"] in p.get("anchorNames", ()) else 0
                    lower[i] = max(lower[i], a["size"][axis] + 8.1 + extra)
            spare = length - sum(v for _, v in rows) - sum(lower)
            if spare >= 0:
                weights = [max(1, gap - size) for gap, size in zip(gaps, lower)]
                a = 0
                adjusted = []
                for (_, width), weight, minimum in zip(rows, weights, lower):
                    a += minimum + spare * weight / sum(weights)
                    adjusted.append([round((a + width / 2) * 100 / length, 6), width])
                    a += width
                yield adjusted
            rows.pop(
                min(range(len(rows)), key=lambda i: (rows[i][1], min(gaps[i : i + 2])))
            )

    options = [dict(x=x, y=y) for x in candidates(0) for y in candidates(1)]
    options.sort(key=lambda o: -(len(o["x"]) + len(o["y"])))
    reason = "地标或道路无法布置"
    best = None
    for proposal in options:
        try:
            blocks = streets(proposal, p)
            fixed, space = reserve(p, blocks)
            buildable = sum(
                (c - a - 1.1) * (d - b - 1.1)
                for a, b, c, d in space
                if min(c - a, d - b) >= 8
            )
            buildable += sum(
                math.prod(a["size"][:2]) for a, *_ in fixed if a["type"] == "building"
            )
            gap = max(0, p["coverage"] - buildable / math.prod(p["size"][:2]))
            penalty = gap + 0.014 * (
                len(r["x"]) + len(r["y"]) - len(proposal["x"]) - len(proposal["y"])
            )
            if best is None or penalty < best[0]:
                best = (penalty, (proposal, blocks, fixed, space))
            if gap == 0:
                break
        except Invalid as exc:
            reason = str(exc)
    if best:
        return best[1]
    raise Invalid(reason)
