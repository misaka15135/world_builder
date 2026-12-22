"""Site-1 dry composition surface. Right-handed ENU, metres."""

import re

import numpy as np

from wb.common import require
from wb.parametric.kit import Mesh
from wb.urban import highland, site


def flat_site(p, text):
    return (
        p["environment"] == "outdoor"
        and bool(re.search(r"平地|平坦|平整地面|flat (?:site|ground)", text, re.I))
        and not re.search(
            r"山坡|丘陵|起伏|山地|山脊|河|湖|溪|路|桥|水道|river|road|bridge",
            text,
            re.I,
        )
    )


def applies(p, text):
    if p["environment"] != "outdoor" or min(p["size"][:2]) < 30 or any(p["aisle"]):
        return False
    if flat_site(p, text):
        return False
    intent = re.sub(
        r"(?:没有|不要|无需|无|不设)(?:河流|河道|道路|公路|桥梁|水面|高架|河|桥|路)",
        "",
        text,
    )
    return not re.search(
        r"河|江|湖|水面|水道|溪|海|港|路|桥|高架|立交|river|water|road|bridge|coast|lake|ocean",
        intent,
        re.I,
    ) and bool(
        p.get("landscape")
        or re.search(
            "山|林|丘陵|草原|平原|荒野|地形|森林|forest|mountain|plain|hill",
            intent,
            re.I,
        )
    )


def select(reply, p, text, seed):
    require(reply["kind"] != "coast" and reply["river"] is False, "旱地不含水域")
    if re.search("山林|山地|高山|mountain", text, re.I):
        require(reply["kind"] == "mountain", "山地需要山地生成器")
    t = site.generate(reply, p, seed)
    return dict(surface=t["surface"], wall="none", upland=t)


def grade(p, t, specs, positions):
    """Merge touching grid supports before levelling to avoid cracks or floating items."""
    w, d, h = p["size"]
    nx, ny = [int(np.clip(np.ceil(v / 1.5), 40, 112)) for v in (w, d)]
    x, y = np.linspace(0, w, nx + 1), np.linspace(0, d, ny + 1)
    xx, yy = np.meshgrid(x, y)
    surface = highland.Surface(p["size"], t, [(0, 0), (w, d)])
    surface.h = h * 4
    z = surface.natural(xx, yy)
    z *= min(1, h * 0.62 / max(0.001, float(z.max())))
    scatter(p, t, specs, positions)
    limits = []
    parent = []
    owner = np.full(z.shape, -1, dtype=int)

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for key, rows in positions.items():
        a, b, c = specs[key]["size"]
        for row in rows:
            u, v, _, yaw = row
            dx, dy = (b, a) if abs(np.sin(yaw)) > 0.5 else (a, b)

            def cover(axis, m, length):
                return slice(
                    max(0, int(axis.searchsorted(m - length / 2, "right")) - 1),
                    int(axis.searchsorted(m + length / 2)) + 1,
                )

            patch = cover(y, v, dy), cover(x, u, dx)
            i = len(parent)
            parent.append(i)
            for j in np.unique(owner[patch]):
                if j >= 0:
                    parent[root(int(j))] = i
            owner[patch] = i
            limits.append((row, patch, max(0, h - c)))
    levels = {}
    for i, (_, patch, ceiling) in enumerate(limits):
        k = root(i)
        levels[k] = min(levels.get(k, h), ceiling, float(z[patch].mean()))
    for i, (row, patch, _) in enumerate(limits):
        row[2] = round(levels[root(i)], 6)
        z[patch] = row[2]
    for _ in range(6):
        ext = np.pad(z, 1, mode="edge")
        avg = (
            ext[:-2, 1:-1] + ext[2:, 1:-1] + ext[1:-1, :-2] + ext[1:-1, 2:] + 4 * z
        ) / 8
        z = np.where(owner < 0, avg, z)
    return xx, yy, z


def mesh(grid, color):
    x, y, z = grid
    ids = np.arange(z.size).reshape(z.shape)
    a, b, c, d = [
        v.ravel() for v in (ids[:-1, :-1], ids[:-1, 1:], ids[1:, 1:], ids[1:, :-1])
    ]
    rim = np.concatenate([ids[0, :-1], ids[:-1, -1], ids[-1, :0:-1], ids[:0:-1, 0]])
    top = np.column_stack([v.ravel() for v in grid])
    bottom = top[rim].copy()
    bottom[:, 2] = -0.4
    edge = np.arange(len(rim)) + len(top)
    nxt = np.roll(edge, -1)
    center = len(top) + len(edge)
    faces = np.vstack(
        [
            np.column_stack(f)
            for f in [
                (a, b, c),
                (a, c, d),
                (rim, edge, nxt),
                (rim, nxt, np.roll(rim, -1)),
                (nxt, edge, np.full_like(edge, center)),
            ]
        ]
    )
    m = Mesh()
    m.add(color, np.vstack([top, bottom, [x.mean(), y.mean(), -0.4]]), faces)
    return m


def scatter(p, t, specs, positions):
    """Disperse free vegetation and stones, respecting reserved objects and actual sizes."""
    import random

    rng = random.Random(t["site"]["seed"])
    w, d, _ = p["size"]
    occupied = []
    free = []
    for key, rows in positions.items():
        item = specs[key]
        for row in rows:
            a, b = item["size"][:2]
            if abs(np.sin(row[3])) > 0.5:
                a, b = b, a
            if (
                item["region"] == "free"
                and len(rows) > 1
                and re.search(
                    "树|松|杉|林|灌木|岩石|石块|草丛|tree|rock|pine|bush",
                    item["name"],
                    re.I,
                )
            ):
                free.append((row, a, b))
            else:
                occupied.append((row[0], row[1], a, b))
    results = []
    for row, a, b in sorted(free, key=lambda e: -e[1] * e[2]):
        best = None
        for _ in range(36):
            x = rng.uniform(a / 2, w - a / 2)
            y = rng.uniform(b / 2, d - b / 2)
            gap = min(
                (
                    max(abs(x - u) - (a + c) / 2, abs(y - v) - (b + e) / 2)
                    for u, v, c, e in occupied
                ),
                default=w + d,
            )
            if gap < 0.3:
                continue
            score = min(gap, 5) - 0.035 * np.hypot(x - row[0], y - row[1])
            if best is None or score > best[0]:
                best = (score, x, y)
        if best is None:
            return
        _, x, y = best
        occupied.append((x, y, a, b))
        results.append((row, x, y))
    for row, x, y in results:
        row[:2] = round(x, 5), round(y, 5)
