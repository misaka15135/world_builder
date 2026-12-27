"""LowDensity-1. Independent clump budgets on surveyed WIR-C2 stands, ENU m."""

import hashlib
import random
from collections import Counter
from dataclasses import dataclass, replace

import numpy as np

from . import land_fittings, watershed
from .common import canonical, digest, fields, number, require
from .terraced_land import FARMS

VERSION = "LowDensity-1"
LAYERS = ("cover", "understory")
SELECT = """先按原话圈定修改层，提交 {"layer":"层名","direction":"方向","quote":"原文片段","reason":"说明要改变和保留什么"}。
仅调现有低矮植被疏密时必须选 cover（detail.cover 的灌丛、花草）、understory（habitat.understory 伴生草蕨）或 both（两者），方向 increase 或 decrease。不允许用共享 zones、乔木 density 或更换种类代替。可用层见 lowLayers，所需层缺失、不能隔离或意图不明时选 unsupported。
其他明确要求如变更用途、植被种类、乔木或整片群落设计才选 region。region 和 unsupported 的方向填 none。"""
EDIT = """仅在锁定层内决定新疏密。只返回目标层的数值，键名见 targets。每项是相对初始采样预算的绝对倍率，范围 0.25 至 2，1 为恢复初值。结合 currentScale、实测丛数和用户要求决定幅度。按地格取整，实测无变化需调整。保留非目标层、树木、水路和其余分区。"""


def available(area, plan, shape, version):
    t, h = area["detail"], area.get("habitat") or {}
    river = plan["water"] == "stream" and shape.get("watershed") in (
        watershed.BASE,
        watershed.VERSION,
    )
    if not (
        version == "LandRegions-2"
        and shape.get("landDesign") == "StandDesign-1"
        and (plan["water"] in ("none", "pond") or river)
        and area["use"] in ("forest", "meadow", "park", "wild")
        and t.get("path") is False
        and (
            (t.get("trees") in ("pine", "broad", "mixed") and t.get("density", 0) > 0)
            or (river and t.get("trees") == "none")
        )
        and t.get("cover", "none") in ("none", "shrubs", "grass", "flowers")
        and h.get("version") == "StandDesign-1"
        and h.get("profile") == "Stand-3"
        and h.get("understory") in ("none", "grass", "fern", "rush")
    ):
        return []
    return [
        k
        for k, v in (("cover", t.get("cover", "none")), ("understory", h["understory"]))
        if v != "none"
    ]


def limitation(area, plan, shape):
    if area["detail"].get("path"):
        return "选区含步道，当前不能隔离路缘种植"
    if plan["water"] == "stream" and shape.get("watershed") not in (
        watershed.BASE,
        watershed.VERSION,
    ):
        return "缺少受支持的河岸采样版本，无法核对岸物"
    if area["use"] not in ("forest", "meadow", "park", "wild"):
        return "该用途的低层与地形或作物采样尚未分离"
    if (
        area["detail"].get("cover", "none") == "none"
        and (area.get("habitat") or {}).get("understory", "none") == "none"
    ):
        return "没有可调节疏密的现有地被或伴生草"
    return "当前分区版本或林分缺少可核验的逐格实物索引"


def selection(row, text):
    fields(row, "layer direction quote reason")
    low = row["layer"] in (*LAYERS, "both")
    require(
        (low and row["direction"] in ("increase", "decrease"))
        or (row["layer"] in ("region", "unsupported") and row["direction"] == "none"),
        "请明确修改层和方向",
    )
    require(
        all(isinstance(row[k], str) and row[k].strip() for k in ("quote", "reason"))
        and row["quote"] in text,
        "请引用原话并说明修改范围",
    )
    return row


def scales(area):
    spec = area["habitat"].get(
        "lowDensity", dict(version=VERSION, cover=1, understory=1)
    )
    fields(spec, "version cover understory")
    require(
        spec["version"] == VERSION and all(number(spec[k], 0.25, 2) for k in LAYERS),
        "不支持的低层密度版本或倍率",
    )
    return {k: spec[k] for k in LAYERS}


def revise(area, row, targets, direction):
    require(
        isinstance(row, dict) and set(row) == set(targets),
        "已锁定低层，仅允许提交倍率 "
        + "、".join(targets)
        + "。use、detail、growth 会越出本次权限。",
    )
    current = scales(area)
    for key, value in row.items():
        require(
            number(value, 0.25, 2)
            and (
                value > current[key]
                if direction == "increase"
                else value < current[key]
            ),
            f"{key} 当前倍率 {current[key]}，新倍率须在 0.25 至 2，且符合锁定方向 {direction}",
        )
    current.update(row)
    habitat = dict(area["habitat"])
    if all(v == 1 for v in current.values()):
        habitat.pop("lowDensity", None)
    else:
        habitat["lowDensity"] = dict(version=VERSION, **current)
    return dict(area, habitat=habitat)


@dataclass(frozen=True)
class Budget:
    """Transient build arguments. Never accepted from a WIR as a runtime hook."""

    index: int
    size: list
    cover: str
    ratios: dict
    river_size: int = 0


def prepare(areas, plan, shape, version, audit):
    result = list(areas)
    for i, area in enumerate(areas):
        h = area.get("habitat") or {}
        if "lowDensity" not in h and i != audit:
            continue
        allowed = available(area, plan, shape, version)
        require(allowed, "本区无法独立复现低层。" + limitation(area, plan, shape))
        ratios = scales(area)
        require(
            all(k in allowed or v == 1 for k, v in ratios.items()),
            "本区无法独立复现该低层，请保留原稿",
        )
        t = area["detail"]
        n = 0
        if plan["water"] == "stream":
            # Same grid as open_land.landscape. Replay verifies every sampled block.
            n = 14 if any(a["use"] in FARMS for a in plan.get("areas", areas)) else 24
        budget = Budget(i, plan["size"], t.get("cover", "none"), ratios, n)
        # Watershed.fringe reads the original cover to choose reeds or pebbles.
        result[i] = dict(
            area,
            habitat=dict(h, _lowBudget=budget),
            detail=dict(t, cover="none") if not n and ratios["cover"] != 1 else t,
        )
    return result


def cursor(mesh):
    return {c: len(rows) for c, rows in mesh.blocks.items()}


def mark(mesh, layer, start):
    if not hasattr(mesh, "low_blocks"):
        mesh.low_blocks = {}
    for color, rows in mesh.blocks.items():
        for i in range(start.get(color, 0), len(rows)):
            mesh.low_blocks[color, i] = layer


def cover(mesh, budget, pts, seed, key, q, n):
    """Replay open_land's triangle stream with a separate per-cell cover budget."""
    w, d = budget.size[:2]
    step = min(w, d) / n
    rng = random.Random(f"{seed}:cover:{budget.index}:{key}")
    count = 0
    for _ in range(round(q * min(6, 1 + int(step / 3)) * budget.ratios["cover"])):
        i = rng.choice((0, 1, 3, 4))
        edge = rng.choice((i + 1, i + 3))
        a, b = rng.random(), rng.random()
        if a + b > 1:
            a, b = 1 - a, 1 - b
        a, b = 0.08 + 0.76 * a, 0.08 + 0.76 * b
        anchor = tuple(
            (1 - a - b) * v + a * s + b * t
            for v, s, t in zip(pts[i], pts[i + 4], pts[edge])
        )
        margin = min(anchor[0], w - anchor[0], anchor[1], d - anchor[1])
        if margin >= 0.4:
            land_fittings.tuft(
                mesh, rng, budget.cover, anchor, min(1.4, margin, step * 0.22)
            )
            count += 1
    return count


def river_cover(mesh, area, seed, measurements):
    """Identify the interleaved shore and cover by exact local replay, before relocation."""
    from .parametric.kit import Mesh
    from .stand_design import value

    habitat = area["habitat"]
    budget = habitat["_lowBudget"]
    n, kind = budget.river_size, budget.cover
    row = measurements["regions"][budget.index]
    cells = getattr(mesh, "river_cells", {})
    require(len(cells) == row["cells"], "溪岸格索引不全，无法隔离地被")
    original = replace(budget, ratios=dict(cover=1))
    revised = Mesh()
    old_count = new_count = 0
    for key, (pts, start) in cells.items():
        expected = Mesh()
        watershed.fringe(expected, pts, key, n, seed, area["use"], area["detail"])
        shore = cursor(expected)
        if kind != "none":
            q = value(habitat, *pts[4][:2])
            old_count += cover(expected, original, pts, seed, key, q, n)
            if budget.ratios["cover"] != 1:
                new_count += cover(revised, budget, pts, seed, key, q, n)
        for color, rows in expected.blocks.items():
            actual = mesh.blocks.get(color, ())
            for offset, block in enumerate(rows):
                j = start.get(color, 0) + offset
                require(
                    j < len(actual)
                    and (color, j) not in mesh.low_blocks
                    and all(
                        np.array_equal(a, b)
                        for a, b in zip(actual[j], block, strict=True)
                    ),
                    f"溪岸格 {key} 的岸物或地被与实物不符，保留原稿",
                )
                mesh.low_blocks[color, j] = (
                    "shore" if offset < shore.get(color, 0) else "cover"
                )
    field = kind + "Clumps"
    require(old_count == row.get(field, 0), "溪岸地被丛数无法复现")
    if budget.ratios["cover"] == 1:
        return

    # Remove only verified cover. Preserve all other solids and rebase their indices.
    refs = {}
    for color, rows in mesh.blocks.items():
        kept = []
        for i, block in enumerate(rows):
            if mesh.low_blocks.get((color, i)) != "cover":
                refs[color, i] = color, len(kept)
                kept.append(block)
        mesh.blocks[color] = kept
    mesh.low_blocks = {refs[r]: k for r, k in mesh.low_blocks.items() if k != "cover"}
    for key, tree in getattr(mesh, "stand_trees", {}).items():
        require(all(r in refs for r in tree.blocks), "溪岸地被与乔木索引重叠")
        mesh.stand_trees[key] = replace(
            tree, blocks=tuple(refs[r] for r in tree.blocks)
        )
    start = cursor(mesh)
    for color, rows in revised.blocks.items():
        mesh.blocks[color].extend(rows)
    mark(mesh, "cover", start)
    for color in list(mesh.blocks):
        if not mesh.blocks[color]:
            del mesh.blocks[color]
    row[field] = new_count
    measurements[field] = measurements.get(field, 0) + new_count - old_count


def measure(model, index):
    """Fingerprint actual solids by role, independent of shifted mesh offsets."""
    mesh = model.layers[f"land{index + 1}"]
    row = model.state["measurements"]["regions"][index]
    trees = getattr(mesh, "stand_trees", {})
    area = model.state["areas"][index]
    cells = "river_cells" if area["detail"]["trees"] == "none" else "stand_cells"
    require(
        len(trees) == row.get("trees", 0)
        and len(getattr(mesh, cells, {})) == row["cells"]
        and hasattr(mesh, "low_blocks"),
        "缺少完整的本区乔木或低层实物索引",
    )
    hashes = {k: hashlib.sha256() for k in (*LAYERS, "fixed")}
    if hasattr(mesh, "river_cells"):
        hashes["shore"] = hashlib.sha256()
    blocks = {}
    counts = Counter()
    for color, rows in sorted(mesh.blocks.items()):
        for i, block in enumerate(rows):
            role = mesh.low_blocks.get((color, i), "fixed")
            counts[role] += 1
            sig = hashlib.sha256(color.encode())
            for array in block:
                sig.update(str((array.shape, array.dtype)).encode())
                sig.update(array.tobytes())
            hashes[role].update(sig.digest())
            if role == "fixed":
                blocks[color, i] = sig.hexdigest()
    poses, crowns = {}, {}
    for key, tree in trees.items():
        require(
            tree.blocks and all(r in blocks for r in tree.blocks),
            "乔木索引缺失或与低层重叠",
        )
        poses[key] = [list(tree.root), tree.height, tree.spread]
        crowns[key] = sorted(blocks[r] for r in tree.blocks)
    cover_type = area["detail"].get("cover", "none")
    require(
        counts["shore"] == row.get("shoreStems", 0) + row.get("shoreStones", 0),
        "岸草、岸石与实物不符，拒绝修改",
    )
    # LandFittings-1 flowers have a mound and three florets. A Stand-3 tuft
    # has five blades. Reject partial or unaccounted solids in the traced spans.
    clumps = dict(
        cover=row.get(cover_type + "Clumps", 0),
        understory=row.get("understoryClumps", 0),
    )
    require(
        counts["cover"] == clumps["cover"] * (4 if cover_type == "flowers" else 1)
        and counts["understory"] == clumps["understory"] * 5,
        "低层实物与丛数不符，拒绝修改",
    )
    return dict(
        trees=len(trees),
        ids=digest(canonical(sorted(trees))),
        poses=digest(canonical(poses)),
        treeMeshes=digest(canonical(crowns)),
        blocks={k: h.hexdigest() for k, h in hashes.items()},
        clumps=clumps,
    )


def verify(before, after, targets, direction):
    require(
        before["blocks"].get("shore") == after["blocks"].get("shore"),
        "岸边实物发生变化，拒绝修改",
    )
    for key in ("trees", "ids", "poses", "treeMeshes"):
        require(before[key] == after[key], f"非目标乔木实物发生变化 {key}，拒绝修改")
    for key in (*LAYERS, "fixed"):
        same = before["blocks"][key] == after["blocks"][key]
        delta = after["clumps"].get(key, 0) - before["clumps"].get(key, 0)
        if key in targets:
            require(
                not same and (delta > 0 if direction == "increase" else delta < 0),
                f"{key} 实测变化 {delta} 丛，不符合 {direction}，请重新指定倍率",
            )
        else:
            require(same and not delta, f"非目标层 {key} 发生变化，拒绝修改")
