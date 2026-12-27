"""FloorProof-1. Counts from final WIR-C2 indexed meshes, no planned quantities."""

import json
import re
from collections import Counter, defaultdict

from . import components
from .common import Invalid

# Ordered by their ability to distinguish the physical use of a room.
PARTS = (
    "sampleCase",
    "clasp",
    "tray",
    "displayStep",
    "productPack",
    "priceBand",
    "terminal",
    "keyboard",
    "display",
    "garment",
    "collar",
    "servingPan",
    "orderMenu",
    "servingRail",
    "projectionScreen",
    "speakerCase",
    "tableFelt",
    "cueShaft",
    "pocket",
    "fareTicket",
    "stageDeck",
    "stageFold",
    "backdrop",
    "book",
    "folio",
    "seatPad",
    "seat",
    "cup",
    "hob",
    "objectCard",
    "relicBase",
    "chalkFace",
    "stockCrate",
    "towel",
    "hook",
    "basin",
    "waterSurface",
    "instrument",
    "espresso",
    "shelf",
    "top",
    "slat",
)


def floor_proof(value, obj):
    """Summarize bound units by named room on each floor. Labels are context only."""
    if not obj.get("geometry", {}).get("architecture"):
        return {}
    ref = obj.get("assetRef")
    asset = value.assets.get(ref)
    if not asset or asset.id != ref:
        return {}
    mesh = asset.mesh
    tree = mesh.get("components")
    if not tree or not mesh.get("indices") or not mesh.get("positions"):
        return {}
    try:
        components.validate(tree, len(mesh["indices"]))
        count, extra = divmod(len(mesh["positions"]), 3)
        if extra or min(mesh["indices"]) < 0 or max(mesh["indices"]) >= count:
            return {}
    except (Invalid, KeyError, TypeError, ValueError):
        return {}
    nodes = {n["id"]: n for n in tree["nodes"]}
    units = defaultdict(set)
    parts = defaultdict(Counter)
    floors = {}
    for path in sorted(tree["spans"]):
        leaf = nodes[path]
        unit = nodes.get(leaf["parentId"])
        if not unit or unit["kind"] in ("fittings", "pendant"):
            continue
        room = nodes.get(unit["parentId"])
        if not room or room["kind"] != "room":
            continue
        level = re.fullmatch(r"level([1-9]\d*)", room["parentId"] or "")
        if not level:
            continue
        floor = int(level[1])
        label = re.sub(r"\s*·\s*\d+区$", "", room["name"])
        key = (floor, label, unit["kind"])
        floors.setdefault(floor, {})[key] = None
        units[key].add(unit["id"])
        parts[key][leaf["kind"]] += 1
    if not units:
        return {}
    result = dict(
        version="FloorProof-1",
        mesh=ref[:16],
        basis="终稿网格绑定统计。区名仅定位，器具按组，括号内为代表性实体部件数，不证明品牌或运营。",
        levels={},
    )
    names = dict(components.NAMES, waitingBench="等候长椅")
    for detail in (3, 2, 1, 0):
        for floor in sorted(floors):
            areas = defaultdict(list)
            for key in floors[floor]:
                _, room, kind = key
                text = names.get(kind, kind) + "×" + str(len(units[key]))
                found = [k for k in PARTS if parts[key][k]]
                if not found:
                    found = [k for k, _ in parts[key].most_common(2)]
                if detail:
                    text += (
                        "("
                        + "、".join(
                            names.get(k, k) + str(parts[key][k]) for k in found[:detail]
                        )
                        + ")"
                    )
                areas[room].append(text)
            result["levels"][f"{floor}F"] = "；".join(
                name.removesuffix("区") + "区 " + "、".join(rows)
                for name, rows in areas.items()
            )
        if len(json.dumps(result, ensure_ascii=False)) <= 1800:
            return result
    # Keep complete numbers even when a dense programme needs a shorter summary.
    for floor in floors:
        counts = Counter()
        for key in floors[floor]:
            counts[key[2]] += len(units[key])
        rows = counts.most_common(4)
        text = "、".join(names.get(k, k) + "×" + str(n) for k, n in rows)
        result["levels"][f"{floor}F"] = text + ("…" if len(counts) > 4 else "")
    return result if len(json.dumps(result, ensure_ascii=False)) <= 1800 else {}


def ground_groups(value, obj):
    """Exact equipment paths and their own children, without allocating neighbouring items."""
    mesh = value.assets[obj["assetRef"]].mesh
    tree = mesh["components"]
    nodes = {n["id"]: n for n in tree["nodes"]}
    groups = defaultdict(Counter)
    for path, (_, count) in tree["spans"].items():
        if not path.startswith("level1/") or count < 3:
            continue
        leaf = nodes[path]
        unit = nodes.get(leaf.get("parentId"))
        if not unit or unit["kind"] in ("fittings", "pendant"):
            continue
        room = nodes.get(unit["parentId"])
        if not room or room["kind"] != "room":
            continue
        groups[unit["id"]][leaf["kind"]] += 1
    rows = defaultdict(dict)
    for key, counts in sorted(groups.items()):
        owner = nodes[key]
        by_type = rows[owner["parentId"]]
        kind = owner["kind"]
        if kind not in by_type:
            by_type[kind] = dict(groups=1, sample=key, parts=dict(counts))
        else:
            row = by_type[kind]
            row["groups"] += 1
            # Report the common minimum, never multiply a single exemplar.
            row["parts"] = dict(Counter(row["parts"]) & counts)
    return dict(rows)


def reconsider(run, value, obj, record, text):
    """Resolve uncertain identification only. Never replace a visibility or accessibility check."""
    from . import storey_studio

    query = record.get("query", {})
    assessment = record.get("assessment", {})
    if (
        query.get("tool") != "parts"
        or assessment.get("decision") != "uncertain"
        or record.get("journeyIncomplete")
        or "journey" in record
        or "access" in record
        or record.get("revision") == 0
        or not getattr(run.model, "vision", False)
        or any(row.get("status") == "conflict" for row in assessment.get("checks", []))
        or any(
            row.get("status") == "conflict"
            for row in record.get("blindGaps", {}).get("objections", [])
        )
        or re.search(
            r"可见|看见|看到|视线|看清|一眼|走到|无障碍|可达|无遮挡|line of sight",
            text,
            re.I,
        )
    ):
        return None
    recipe = obj["geometry"].get("architecture", {})
    if (
        not recipe.get("landmark")
        or recipe.get("libraryOmissions")
        or not floor_proof(value, obj)
    ):
        return None
    rows = ground_groups(value, obj)
    target = query.get("target")
    if target not in rows or not 1 <= len(rows) <= 12:
        return None
    built = components.restore(recipe)
    if set(built.index.paths) != set(
        value.assets[obj["assetRef"]].mesh["components"]["spans"]
    ):
        return None
    # Include a plan and up to two room views. These reveal equipment hidden
    # behind the tall dividers from a single eye-level sample near the entry.
    images = []
    views = []
    seen = set()
    for room in [target, *rows]:
        primary = max(rows[room], key=lambda k: rows[room][k]["groups"])
        if primary in seen:
            continue
        seen.add(primary)
        photos, facts = storey_studio.observe(built, room)
        if not images:
            images.append(photos[0])
        images.append(photos[1])
        views.append(
            dict(
                room=room,
                visibleGroups=[k for k, n in facts["pixels"]["room"].items() if n > 0][
                    :16
                ],
            )
        )
        if len(images) == 3:
            break
    guide = '首层匿名抽查只取得扁平计数或单一门边视图，未能判明用途。请独立复核。图一为整层，随后按 views 顺序给出室内俯视。groups 是终稿同一房间的实物组，parts 仅统计该类每组共有的绑定构件数，sample 是其中一个真实路径。按原话判断已建实物与用途是否相符，禁止单凭房名或编号认定。未要求门口能看到的物件，结合俯视和构件核实，不能单凭门边看不见就推断缺少。每一间交一项 {"checks":[{"room":"编号","status":"supported","sample":"本室最有代表的实物组路径","reason":"简述该组的实物依据"}]}。证据仍不足给 uncertain，有冲突给 conflict。'
    reply = run.ask(
        "Q",
        "assess",
        guide,
        dict(intent=text, quote=query.get("quote"), groups=rows, views=views),
        images=images,
    )
    checks = reply.get("checks") if isinstance(reply, dict) else None
    if not isinstance(checks, list) or len(checks) != len(rows):
        return None
    results = {}
    for row in checks:
        room = row.get("room") if isinstance(row, dict) else None
        if (
            not isinstance(room, str)
            or room not in rows
            or room in results
            or row.get("status") != "supported"
        ):
            return None
        match = next(
            (
                item
                for item in rows[room].values()
                if item["sample"] == row.get("sample")
            ),
            None,
        )
        if (
            not match
            or not match["parts"]
            or not isinstance(row.get("reason"), str)
            or not row["reason"].strip()
        ):
            return None
        results[room] = dict(
            sample=row["sample"], observation=row["reason"][:120], parts=match["parts"]
        )
    return dict(
        version="FloorProof-1",
        source=obj["assetRef"],
        views=views,
        checks=results,
        limits="仅复核分室实物辨识。顶视示意不证明从门口可见或可达。",
    )
