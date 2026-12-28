"""Infill-1. Fit a programme inside a retained WIR shell, local ENU metres."""

import re

import numpy as np

from . import interiors, static_building
from .common import Invalid, require
from .occupancy import count


def requested_levels(text):
    """Highest floor explicitly named, never inferred from a furniture count."""
    named = re.findall(
        r"(?<![\d.])([0-9一二两三四五六七八九十]+)\s*(?:层(?!架|板)|楼(?!梯)|storeys?\b|floors?\b)",
        text,
        re.I,
    )
    return max(
        (count(n) for n in named),
        default=1 if re.search(r"首层|底层|ground floor", text, re.I) else 0,
    )


def redesign_level(text, path=None):
    """Distinguish changing a storey's use from moving or repainting its contents."""
    if not re.search(
        r"重新(?:设计|规划|分室|布局|划分)|改(?:成|为|造为)|重做|重排|改建|重划|重新布置|redesign|convert",
        text,
        re.I,
    ):
        return None
    if re.search(
        r"整栋|全楼|每层|所有楼层|各楼层|地板|地砖|材质|颜色|改色|换色|楼梯|墙面|外观|立面|只改.{0,5}房间|改名|名称",
        text,
    ):
        return None
    floor = r"(?:第\s*)?([一二两三四五六七八九十\d]+)\s*[层楼]"
    hit = re.findall(floor, text)
    if len(hit) > 1 or path and not re.fullmatch(r"level\d+", path):
        return None
    if hit:
        if not (
            re.search(
                floor
                + r"\s*(?:整体|的?内部|的?布局|的?用途|的?功能|这一层)?\s*(?:重新|改|重做|重排|重划)",
                text,
            )
            or re.search(
                r"(?:重新(?:设计|规划|布置|划分|分室|布局)|重做|重排|重划)\s*"
                + floor
                + r"(?:[。，,\s]|内部|布局|$)",
                text,
            )
        ):
            return None
        selected = count(hit[0])
        require(
            not path or selected == int(path[5:]),
            "文字中的楼层与选中楼层不同，请核对后再提交。",
        )
        return selected
    if path and re.search(
        r"(?:本层|这层|当前楼层|这一层|整层|此层|^)(?:整体)?(?:改成|改为|改造为|重新设计|重做|重新规划|重新分室)",
        text,
    ):
        return int(path[5:])
    return None


def storey_program(run, propose, task, item, prior, text, n):
    """Replan one measured floor while retaining the rest of the approved WIR."""
    from .architecture import validate

    plan = prior["plan"]
    uses = [
        dict(name=(rooms[0].get("purpose") or rooms[0]["name"]), theme=theme)
        for i, theme in enumerate(plan["rooms"], 1)
        for rooms in [prior["subdivision"][f"level{i}"]]
    ]
    item["detail"] = f"只重设第 {n} 层的用途和陈设。其余各层原样保留。现有用途 {uses}。"
    programme = interiors.programme(
        run, propose, task, text, item, plan, validate(plan, item["size"], infill=True)
    )
    uses[n - 1] = programme["floors"][n - 1]
    programme.update(floors=uses, onlyLevel=n, purpose=prior["purpose"])
    study = programme.get("study", {})
    for key in ("requirements", "spaces", "capacity"):
        for record in study.get(key, []):
            record["level"] = n
    return programme


def merge_study(previous, current, level):
    """Keep floor-specific inventory and activity references outside this edit."""
    result = dict(previous)
    result.setdefault("levelDecisions", {})
    result["levelDecisions"] = dict(
        result["levelDecisions"], **{f"level{level}": current.get("decision", "")}
    )
    for key in ("requirements", "spaces", "capacity"):
        if key in previous or key in current:
            result[key] = [
                r for r in previous.get(key, []) if r["level"] != level
            ] + current.get(key, [])
    activities = dict(previous.get("activityKits", {}))
    key = f"level{level}"
    activities.pop(key, None)
    if key in current.get("activityKits", {}):
        activities[key] = current["activityKits"][key]
    result["activityKits"] = activities
    return result


def levels(size):
    from .architecture import stair_geometry

    if not interiors.can_partition(size, 1, infill=True) or size[2] < 2.8:
        return []
    result = [1]
    if interiors.can_partition(size, 2, infill=True):
        for n in range(2, 17):
            pitch = size[2] / n
            if pitch < 2.8:
                break
            if stair_geometry(size[1] - 0.06, pitch)[2] >= 0.20:
                result.append(n)
    return result


def map_room(data, obj, asset, scale, text="", use=None):
    """Read actual shell geometry. Visual or open props cannot host a floor."""
    from .game_map import chambers

    precinct = obj["kind"].startswith("item_precinct")
    if precinct or chambers.supports(obj, asset):
        if precinct:
            from .game_map import precinct_rooms

            row = precinct_rooms.measure(data, obj, asset, scale, text)
        else:
            row = chambers.measure(data, obj, asset, text, use, scale=scale)
        if not row:
            return None
        lo, hi = np.asarray(row["boundsM"], dtype=float)
        size = (hi - lo - [0.28, 0.28, 0.18]).round(6)
        pivot = (lo + hi) * 0.5
        pivot[2] = lo[2] + 0.04
        purpose = row["use"]
        preferred = row["levels"]
        skin = 0.14
    elif obj["kind"].startswith("item_zone"):
        from .game_map import bespoke_rooms

        record = bespoke_rooms.lookup(data, obj, asset)
        row = record and bespoke_rooms.envelope(
            record, scale, mesh=asset.mesh, text=text, use=use
        )
        if not row:
            return None
        pivot = np.asarray(row["originM"], dtype=float)
        size = np.asarray(row["sizeM"], dtype=float)
        purpose = row["purpose"]
        preferred = row["recommended"]
        skin = 0
    else:
        return None
    return inset(size, pivot, purpose, preferred, text, row, skin)


def inset(size, pivot, purpose, preferred, text, row, skin=0):
    """Use the same storey and doorway checks across static generators."""
    options = levels(size)
    recommended = min(options, key=lambda n: (abs(n - preferred), n), default=None)
    door_x = float(row.get("doorX", 0))
    width = min(float(row.get("doorWidthM", 1.32)), size[0] - 2 * abs(door_x) - 0.12)
    sealed = re.search(
        r"(?:不要|不许|禁止|无需|不)(?:开门|开洞|打通|改动?门窗)|保留(?:原有)?封闭",
        text,
    )
    entrance = bool(row.get("entrance") and width >= 0.90 and not sealed)
    room = dict(
        version="Infill-1",
        coreM=size.tolist(),
        originM=pivot.tolist(),
        use=purpose,
        levels=options,
        recommended=recommended,
        entrance=entrance,
    )
    if entrance:
        room.update(
            doorX=door_x,
            doorWidthM=float(width),
            entranceDepthM=float(row.get("entranceDepthM", 0.65)) + skin,
        )
    if text:
        requested = requested_levels(text)
        require(
            options and (not requested or requested in options),
            limitation(room, requested),
        )
        room["selected"] = requested or recommended
    return room


def limitation(room, requested=0):
    if not room:
        return "没有找到可安全开腔的封闭主体。请选有完整墙体、屋顶和地面的建筑。"
    dims = " × ".join(f"{v:.2f}" for v in room["coreM"])
    if not room["levels"]:
        return f"实测净区 {dims} 米，单层分室至少需要 3.70 × 4.04 × 2.80 米。"
    allowed = "、".join(map(str, room["levels"]))
    return f"实测净区 {dims} 米，无法按 {requested} 层布置楼梯和房间。可选层数为 {allowed}。"


def walking(obj):
    """Local landing search seeds on the approach aisle, above each slab."""
    recipe = obj["geometry"].get("architecture", {})
    if not recipe.get("infill"):
        return {}
    room = recipe["retained"]["infill"]
    w, d, _ = recipe["sizeM"]
    doors = []
    for n in range(1, recipe["plan"]["levels"] + 1):
        entries = []
        for r in recipe.get("subdivision", {}).get(f"level{n}", []):
            if "entrySlots" in r or "boundsM" not in r:
                continue
            a, b, x, y = r["boundsM"]
            reverse = r.get("northDoor")
            # Rank public and occupied rooms ahead of back-of-house bays.
            # A single service room can span a whole row on small plates.
            service = r.get("fixture") in {
                "washroom",
                "locker",
                "storageRack",
                "kitchen",
            }
            entries.append(
                (
                    (not service, (x - a) * (y - b)),
                    [(a + x) / 2, y if reverse else b, -1 if reverse else 1],
                )
            )
        doors.append([entry for _, entry in sorted(entries, reverse=True)])
    return dict(
        interior=dict(
            version="Infill-1",
            levels=recipe["plan"]["levels"],
            pitchM=recipe["evidence"]["pitchM"],
            widthM=w,
            depthM=d,
            entrance=room["entrance"],
            entryXM=room.get("doorX", 0),
            entriesM=doors,
            windowsM=room.get("windowsM", []),
        )
    )


def lining(recipe, room):
    """Dry lining inside the retained 40 mm perimeter gap, local metres.

    Stop every course at the measured door. Keep the entire slab, stairs and
    furniture inside the 30 mm setback, including on a subsequent room edit.
    """
    from .architecture import split_layers
    from .parametric.kit import Mesh

    mesh = Mesh()
    w, d, h = recipe["sizeM"]
    count_levels = recipe["plan"]["levels"]
    pitch = h / count_levels
    traditional = recipe.get("interiorStudy", {}).get("technology") == "traditional"
    wall, base, edge = (
        ("cream", "oak", "walnut") if traditional else ("ivory", "slate", "bronze")
    )
    door = room.get("doorM")
    for axis, direction in ((0, -1), (0, 1), (1, -1), (1, 1)):
        span, depth = (w, d) if axis == 0 else (d - 0.06, w)
        length = span / 2

        def course(
            col,
            a,
            b,
            low,
            high,
            inset,
            thick,
            *,
            direction=direction,
            depth=depth,
            axis=axis,
        ):
            if b - a < 0.004 or high - low < 0.004:
                return
            u = (a + b) / 2
            v = direction * (depth / 2 - inset - thick / 2)
            pos = (u, v) if axis == 0 else (v, u)
            size = (b - a, thick) if axis == 0 else (thick, b - a)
            mesh.box(col, (*pos, (low + high) / 2), (*size, high - low))

        for i in range(count_levels):
            z, top = pitch * i, pitch * (i + 1)
            segments = [(-length, length)]
            if door and not i and not axis and direction == -1:
                left, right = door[0][0] - 0.004, door[1][0] + 0.004
                segments = [(-length, left), (right, length)]
                course(wall, left, right, door[1][2] + 0.002, top, 0, 0.011)
                course(
                    edge,
                    left,
                    right,
                    door[1][2] + 0.002,
                    door[1][2] + 0.078,
                    0.012,
                    0.012,
                )
            for a, b in segments:
                course(wall, a, b, z, top, 0, 0.011)
                course(base, a, b, z + 0.02, z + 0.98, 0.012, 0.008)
                course(edge, a, b, z + 0.975, z + 1.025, 0.021, 0.006)
                course(edge, a, b, top - 0.14, top - 0.01, 0.012, 0.012)
                n = max(1, round((b - a) / 2.55))
                for j in range(1, n):
                    x = a + (b - a) * j / n
                    course(
                        edge, x - 0.024, x + 0.024, z + 0.17, z + 0.975, 0.021, 0.005
                    )
    # Material names can span multiple disjoint groups. Number each span
    # so it can be restored without losing a subsequent paint selection.
    raw, slots = mesh.buffers()
    for i, part in enumerate(raw["parts"]):
        part["name"] = f"outer/lining_{i}_{slots[part['slot']]}"
    return [
        (*part, slots[p["slot"]])
        for part, p in zip(split_layers(raw)["outer"], raw["parts"])
    ]


def offers(scene, objects, snapshot):
    """Annotate only workbench rows. Neither shared prototypes nor WIR change."""
    from .inherited import survey

    data = scene.data
    generator = data["settings"].get("generator")
    matrices = {r["objectId"]: r["worldMatrix"] for r in snapshot["objects"]}
    parents = {o["parentId"] for o in objects}
    surveys = {}
    for obj in objects:
        geo = obj["geometry"]
        if (
            not obj.get("assetRef")
            or geo.get("architecture")
            or geo.get("external")
            or not static_building.building(obj, generator)
        ):
            continue
        asset = scene.assets[obj["assetRef"]]
        if not asset.tool.startswith(("showcase.", "compose.", "game.")):
            continue
        if obj["id"] in parents:
            obj["interiorOffer"] = dict(
                available=False, reason="该建筑已挂接其他对象，请选独立建筑。"
            )
            continue
        matrix = np.asarray(matrices[obj["id"]]).reshape(4, 4).T
        scale = np.linalg.norm(matrix[:3, :3], axis=0)
        try:
            basis = matrix[:3, :3] / scale
            require(
                np.allclose(basis.T @ basis, np.eye(3), atol=1e-7, rtol=0)
                and np.allclose(basis[:, 2], [0, 0, 1], atol=1e-7, rtol=0),
                "倾斜或剪切的建筑需要先校正变换。",
            )
            if generator != "GameMap-1":
                offer = dict(
                    available=True, use=static_building.original_use(data, obj, asset)
                )
                programme = static_building.landmark(data, obj)
                key = (asset.id, tuple(scale.round(8)), bool(programme))
                # Avoid eagerly decomposing thousands of individual legacy
                # meshes on every state read. Unmeasured offers report no count.
                if key not in surveys and (len(surveys) < 24 or programme):
                    try:
                        surveys[key] = survey(data, obj, asset, scale)
                    except Invalid as exc:
                        surveys[key] = dict(available=False, reason=str(exc))
                if key in surveys:
                    offer.update(surveys[key])
                    if offer.get("levels") == []:
                        offer.update(
                            available=False,
                            reason="实测主楼放不下分室和通道，请选择其他建筑。",
                        )
                obj["interiorOffer"] = offer
                continue
            room = map_room(data, obj, asset, scale)
            obj["interiorOffer"] = (
                dict(
                    available=True,
                    **{
                        k: room[k]
                        for k in ("use", "coreM", "levels", "recommended", "entrance")
                    },
                )
                if room and room["levels"]
                else dict(available=False, reason=limitation(room))
            )
        except Invalid as exc:
            obj["interiorOffer"] = dict(available=False, reason=str(exc))
