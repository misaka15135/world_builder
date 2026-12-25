"""Compare the proposed, approved and constructed urban inventories."""

from collections import Counter

from wb.common import canonical, require


def water_evidence(value, source):
    """Separate river width from coastal extent and actual water mesh parts."""
    from .site import sea

    net = source.get("settlement") or source.get("relief") or {}
    terrain = net.get("terrain", {})
    width, depth = source["plan"]["size"][:2]
    triangles = sum(
        part["count"] // 3
        for obj in value.data["objects"]
        if obj["kind"] == "floor" and obj["assetRef"]
        for part in value.assets[obj["assetRef"]].mesh["parts"]
        if obj["materialSlots"][part["slot"]] == "water"
    )
    return dict(
        riverWidthM=terrain.get("waterM", 0),
        coastalAreaM2=round(sea(terrain, width, depth).area, 2),
        terrainWaterTriangles=triangles,
    )


def preserve(initial, reviewed):
    """The second planning pass can supplement, but cannot replace the first."""

    def identity(a):
        return a["name"], a["type"], tuple(a["size"]), a["zone"], a["finish"]

    remaining = [r["count"] for r in reviewed]
    for original in initial:
        needed = original["count"]
        # Prefer explicit matches over replies which omitted optional fields.
        optional = ("use", "nearby")
        matches = [
            i
            for i, r in enumerate(reviewed)
            if identity(r) == identity(original)
            and all(
                k not in original or k not in r or original[k] == r[k] for k in optional
            )
        ]
        matches.sort(
            key=lambda i: -sum(k in reviewed[i] and k in original for k in optional)
        )
        for i in matches:
            take = min(needed, remaining[i])
            if not take:
                continue
            for k in optional:
                if k in original:
                    reviewed[i].setdefault(k, original[k])
            remaining[i] -= take
            needed -= take
            if not needed:
                break
        require(
            not needed,
            "复核应保留原条目的名称、类型、尺寸、方位、饰面、用途与数量："
            + original["name"],
        )


def verify(plan, objects, town):
    """Compare actual object instances and reserved open squares before preview."""

    def key(name, kind, size):
        return name, kind, tuple(round(v, 6) for v in size)

    expected = Counter()
    for a in plan["landmarks"]:
        square = a["type"] == "plaza"
        expected[key("" if square else a["name"], a["type"], a["size"])] += a["count"]
    actual = Counter()
    for obj in objects:
        kind = obj["kind"]
        if kind == "item_landmark":
            kind = "building"
        elif kind.startswith("item_focus_"):
            kind = kind.removeprefix("item_focus_")
        else:
            continue
        size = obj["transform"]["scale"]
        if recipe := obj.get("geometry", {}).get("architecture"):
            require(size == [1, 1, 1], "米制建筑不可再按街区单位立方体缩放")
            size = recipe["sizeM"]
        actual[key(obj["name"], kind, size)] += 1
    if town:
        for i in town.get("squares", []):
            x, y, u, v = town["plazas"][i]
            actual[key("", "plaza", (u - x, v - y, 0.1))] += 1
    if actual != expected:
        name, kind, size = next(iter((expected - actual) or (actual - expected)))
        require(False, f"建造结果与确认清单的数量或尺寸不符：{name or kind} {size}")


def compact_landmarks(rows):
    """Group matching instances only in F's copy, retaining every ID and position."""
    groups = {}
    for row in rows:
        shared = {k: v for k, v in row.items() if k not in ("id", "centerM")}
        entry = groups.setdefault(
            canonical(shared), dict(shared, count=0, instances=[])
        )
        entry["instances"].append([row["id"], *row["centerM"]])
        entry["count"] += 1
    return list(groups.values())


def compact_view(view):
    lines = view.get("sightlines", [])
    if len(lines) <= 8:
        return view

    # Keep detailed obstruction evidence for the most difficult sightlines.
    def visibility(row):
        return max((v["visible"] for v in row["views"]), default=0)

    return dict(
        view, sightlines=sorted(lines, key=visibility)[:8], sightlineCount=len(lines)
    )
