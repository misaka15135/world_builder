"""Inspect the retained Compose-1 mesh and placement, in world ENU metres."""

from collections import Counter, defaultdict

import numpy as np

from wb.common import Invalid, digest, require
from wb.scene import points, table, world

from . import fixtures


def complete(specs, plan):
    """A matched set must not lose members to independent stock replacements."""
    known = set(fixtures.TOOLS)
    if plan.get("publicSpace"):
        known.update(("tree", "streetlight", "fountain"))
    elif plan["environment"] == "indoor":
        known.add("plant")
        if not any(
            known.intersection(s["features"]) - {"plant"} for s in specs.values()
        ):
            return False
    else:
        return False
    return all(
        len(s["features"]) == 1
        and next(iter(s["features"])) in known
        and next(iter(s["features"].values())) == 1
        for s in specs.values()
    )


def retained_floors(mesh):
    """Summarize bound triangle ranges, including edits and omitted groups."""
    tree = mesh.get("components") or {}
    if not tree.get("spans"):
        return {}
    nodes = {n["id"]: n for n in tree["nodes"]}
    xyz = np.asarray(mesh["positions"]).reshape(-1, 3)
    indices = np.asarray(mesh["indices"]).reshape(-1)
    rooms = {}
    stair_x = []
    faces = {"east": [], "west": []}
    for path, (start, length) in tree["spans"].items():
        if not length:
            continue
        kind = nodes[path]["kind"]
        pieces = path.split("/")
        if (
            len(pieces) >= 4
            and pieces[0].startswith("level")
            and pieces[1].startswith("room")
        ):
            parent = nodes.get(nodes[path].get("parentId"), {})
            address = parent.get("parentId")
            key = (
                address
                if nodes.get(address, {}).get("kind") == "room"
                else "/".join(pieces[:2])
            )
            # Some Component-1 files bind leaves directly to a level. A path
            # prefix is still useful, but it need not be a named parent node.
            room = rooms.setdefault(
                key,
                dict(
                    name=nodes.get(key, {}).get("name", key), groups={}, parts=Counter()
                ),
            )
            unit = path[len(key) + 1 :].partition("/")[0]
            group = key + "/" + unit
            if nodes.get(group, {}).get("kind", unit) != "fittings":
                room["groups"][unit] = nodes.get(group, {}).get("name", unit)
                room["parts"][kind] += 1
        if kind == "stair" and path.startswith("structure/stairs/"):
            xs = xyz[indices[start : start + length], 0]
            stair_x.append([xs.min(), xs.max()])
        elif (
            kind in ("wall", "jamb")
            and path.startswith("structure/facade/")
            and pieces[2] in faces
        ):
            side = pieces[2]
            xs = xyz[indices[start : start + length], 0]
            faces[side].append(xs.min() if side == "east" else xs.max())
    result = dict(rooms=rooms)
    if stair_x:
        side = "east" if np.mean(stair_x) > 0 else "west"
        stairs = dict(side=side, steps=len(stair_x))
        if faces[side]:
            limit = float(np.median(faces[side]))
            edge = float(np.max(stair_x) if side == "east" else np.min(stair_x))
            stairs["wallGapM"] = round(abs(limit - edge), 5)
        result["stairs"] = stairs
    return result


def summarize_buildings(evidence):
    """Send F measured activities, not repeated geometry and component lists."""
    retained = evidence.pop("retainedFloors", {})
    for building in evidence["buildings"].values():
        measured = building["measured"]
        measured.pop("tools", None)
        if "interiorLevels" in measured:
            measured["interiorLevels"] = {
                level: {
                    key: row[key]
                    for key in (
                        "use",
                        "groups",
                        "seats",
                        "independentSeats",
                        "estimatedSeats",
                        "seatsByKit",
                    )
                    if key in row
                }
                for level, row in measured["interiorLevels"].items()
            }
    if retained:
        evidence["retainedFloors"] = {
            owner: dict(
                roomCount=len(data["rooms"]),
                groups=sum(len(r["groups"]) for r in data["rooms"].values()),
                stairs=data.get("stairs"),
            )
            for owner, data in retained.items()
        }


def facts(value, source, bounds=None):
    transforms = world(value.data)
    grouped = defaultdict(list)
    parts = {}
    names = {}
    for obj in value.data["objects"]:
        key = obj["kind"].removeprefix("item_")
        if (
            not obj["assetRef"]
            or key not in source.get("programs", {})
            or not obj["kind"].startswith("item_")
        ):
            continue
        grouped[key].append(obj["id"])
        asset = value.assets[obj["assetRef"]]
        if not asset.tool.startswith("compose.shape_") or not isinstance(
            source["programs"][key], list
        ):
            continue
        labels = list(dict.fromkeys(p["name"] for p in asset.mesh["parts"]))
        names[obj["id"]] = labels
        if key not in parts and any(
            any(ord(c) > 127 for c in label) for label in labels
        ):
            parts[key] = dict(instance=obj["id"], present=labels[:30])
    info = {}
    if parts:
        info["meshParts"] = parts
    if source["plan"].get("environment") == "indoor":
        info["southFront"] = "南侧开敞，无封闭外墙及实体门扇。入口留空见 spaces。"
        for o in value.data["objects"]:
            if o["kind"] != "wall" or not o["assetRef"]:
                continue
            mesh = value.assets[o["assetRef"]].mesh
            indices = [
                i
                for part in mesh["parts"]
                if part["name"] == "窗玻璃"
                for i in mesh["indices"][part["first"] : part["first"] + part["count"]]
            ]
            if indices:
                xyz = points(
                    transforms[o["id"]],
                    np.asarray(mesh["positions"]).reshape(-1, 3)[indices],
                )
                info["windowSide"] = source["site"]["window"]
                info["glazing"] = dict(
                    boundsM=np.array([xyz.min(0), xyz.max(0)]).round(4).tolist(),
                    paneTriangles=len(indices) // 3,
                    framed=any(p["name"] == "窗框" for p in mesh["parts"]),
                )
        nodes = table(value.data["objects"])
        for rel in value.data["relations"]:
            if rel["id"] == "rug_support":
                surface = nodes[rel["hostId"]]
                info["tableOnRug"] = dict(
                    table=rel["objectId"],
                    rug=surface["id"],
                    supportPointM=points(
                        transforms[surface["id"]], surface["anchors"][rel["anchor"]]
                    )
                    .round(6)
                    .tolist(),
                )
    placements = {}
    for key, ids in grouped.items():
        centers = [transforms[o][:3, 3] for o in ids]
        placements[key] = dict(
            count=len(ids),
            minCenterM=np.min(centers, axis=0).round(6).tolist(),
            maxCenterM=np.max(centers, axis=0).round(6).tolist(),
        )
        if len(ids) <= 12 and (
            source["plan"].get("publicSpace")
            or source["plan"].get("environment") == "indoor"
        ):
            placements[key]["centersXY_M"] = np.array(centers)[:, :2].round(3).tolist()
            placements[key]["frontXY"] = [
                (-transforms[o][:2, 1]).round(3).tolist() for o in ids
            ]
            if (
                source["plan"].get("environment") == "indoor"
                and bounds
                and all(o in bounds for o in ids)
            ):
                w, d = value.data["settings"]["sizeM"][:2]
                placements[key]["boundaryGapM"] = [
                    dict(
                        west=round(lo[0], 4),
                        east=round(w - hi[0], 4),
                        north=round(d - hi[1], 4),
                    )
                    for lo, hi in (bounds[o] for o in ids)
                ]
    seating = []
    for link in source.get("design", {}).get("seating", []):
        tables, seats = grouped[link["table"]], grouped[link["seat"]]
        if not tables or not seats:
            continue
        for i, t in enumerate(tables):
            neighbors = []
            for k in seats[i * link["each"] : (i + 1) * link["each"]]:
                to = transforms[t][:2, 3] - transforms[k][:2, 3]
                front = -transforms[k][:2, 1]
                distance = np.linalg.norm(to)
                known = any("椅背" in tag for tag in names.get(k, []))
                aligned = (
                    round(
                        float(to @ front / max(1e-9, distance * np.linalg.norm(front))),
                        4,
                    )
                    if known
                    else None
                )
                neighbors.append(
                    dict(
                        id=k,
                        centerDistanceM=round(float(distance), 4),
                        facingCosine=aligned,
                    )
                )
            seating.append(dict(table=t, seats=neighbors))
    if seating:
        info["seating"] = seating[:30]
    return dict(arrangement=placements, **info)


def observe(run, value, evidence, text):
    """Obtain one final independent view after any late external placements."""
    from wb.local_placement import fatal
    from wb.primary_layout import inspect, observed

    if not getattr(run.model, "vision", False):
        return None
    config = value.data["settings"]
    size = config["sizeM"]
    plan = config["parametric"]["plan"]
    items = {
        o["id"]: dict(
            boundsM=evidence["bounds"][o["id"]], site=dict(boundsXY_M=[0, 0, *size[:2]])
        )
        for o in value.data["objects"]
        if o["assetRef"] and o["kind"].startswith("item_")
    }
    if not items or len(items) > 64:
        return None
    try:
        views = inspect(value, items, views=("top", "iso"))
        guide = "独立检查当前实物的俯视与东南斜视。两图按比例显示基础色，剖去了墙体和屋顶，未模拟光源、水流和昼夜。仅凭可见形状描述功能、配套、遮挡和问题。不可据裁去部分臆测门窗缺失。不要把自拟陈设当作用户要求。只返回 observation 字符串。"
        reply = run.ask(
            "Q",
            "assess",
            guide,
            dict(request=text, environment=plan["environment"]),
            images=views,
        )
        observation = observed(reply)
        require(observation, "未收到实物观察")
        result = dict(
            observation=observation, limits="俯视、斜视基础色，切除墙顶，未模拟光照"
        )
        run.log("composition_observation", images=list(map(digest, views)), **result)
        return result
    except (Invalid, OSError) as exc:
        fatal(run, exc)
        run.log("composition_observation_unavailable", reason=str(exc)[:180])
        run.warnings.append("未完成独立实物图复核，已保留网格与净空检查")
        return None
