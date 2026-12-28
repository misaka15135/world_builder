"""Portable-1/2. Assembly-2 samples on actual surfaces. Local +X right, -Y front, +Z up, metres."""

from copy import deepcopy

from . import access, assembly, assembly_faces, components, geometry_bridge, shelf_stock
from .common import Invalid, fields, require, vector

VERSION = "Portable-1"
BRIDGED = "Portable-2"
CAP_TOLERANCE_M = 2e-6
WALL = dict(south="north", north="south", west="east", east="west")


def rects(boxes, support, front):
    """Maximal free rectangles for a .37 m high object; do not choose a placement."""
    x, y, z, u, v, t = boxes[support]
    free = {(x + 0.012, y + 0.012, u - 0.012, v - 0.012)}
    for a, b, c, d, e, f in boxes.values():
        if f <= t + 1e-5 or c >= t + 0.37:
            continue
        a, b, d, e = a - 0.012, b - 0.012, d + 0.012, e + 0.012
        pieces = set()
        for i, j, k, l in free:
            if k <= a or i >= d or l <= b or j >= e:
                pieces.add((i, j, k, l))
                continue
            for p, q, r, s in ((i, j, a, l), (d, j, k, l), (i, j, k, b), (i, e, k, l)):
                if min(r - p, s - q) >= 0.10:
                    pieces.add((p, q, r, s))
        require(len(pieces) <= 256, "可测台面片区过多")
        free = {
            p
            for p in pieces
            if not any(
                u != p
                and u[0] <= p[0]
                and u[1] <= p[1]
                and u[2] >= p[2]
                and u[3] >= p[3]
                for u in pieces
            )
        }
    result = {}
    for n, (i, j, k, l) in enumerate(sorted(free), 1):
        w, d = assembly_faces.turn(WALL[front], k - i, l - j)
        result[str(n)] = dict(
            centerM=[round((i + k) / 2, 6), round((j + l) / 2, 6), t],
            limitM=[round(min(0.75, abs(w)), 6), round(min(0.45, abs(d)), 6), 0.37],
        )
    return result


def centered(parts):
    """Pack the actual occupied extent. Keep parent references and all internal offsets."""
    cells = assembly.positions(parts, [1.7, 0.45, 0.37])
    lo = [min(c[i] - c[i + 3] / 2 for c in cells) for i in range(3)]
    hi = [max(c[i] + c[i + 3] / 2 for c in cells) for i in range(3)]
    size = [round(b - a, 6) for a, b in zip(lo, hi)]
    rows = deepcopy(parts)
    for row in rows:
        for k in (0, 1):
            row[k + 2] = round(row[k + 2] - (lo[k] + hi[k]) / 2, 6)
    assembly.positions(rows, size, assembly.VERSION)
    return rows, size


def validate_profiles(rows, round_parts):
    require(
        isinstance(round_parts, list)
        and all(type(i) is int and 1 <= i <= len(rows) for i in round_parts)
        and len(set(round_parts)) == len(round_parts),
        "旋转体编号须为不重复的实有零件",
    )
    for i, row in enumerate(rows, 1):
        if row[1] in round_parts:
            check_cap(rows, i)


def check_cap(rows, i):
    """Check one authored attachment whose parent is a cylinder."""
    row = rows[i - 1]
    parent = rows[row[1] - 1]
    _, _, a, b = assembly_faces.AXES[parent[7]]

    def center(v):
        return (*v[2:4], v[8])

    require(
        row[7] == parent[7]
        and all(
            abs(center(row)[k] - center(parent)[k]) <= CAP_TOLERANCE_M for k in (a, b)
        ),
        f"第{i}件只能同轴贴在第{row[1]}件的外端盖，曲面不可承托",
    )


def profile(row, wall):
    nx, _, nz = assembly_faces.normal(wall, row[7])
    if nz:
        return "moduleVertical"
    return "moduleRoundSide" if nx else "moduleRound"


def package(parts, source, placements, round_parts=None, *, support_bridge=None):
    require(3 <= len(parts) <= 12, "样件需3至12件")
    parts, size = centered(parts)
    round_parts = [] if round_parts is None else round_parts
    validate_profiles(parts, round_parts)
    kit = dict(
        version=VERSION,
        sourcePaths=source,
        parts=parts,
        roundParts=round_parts,
        sizeM=size,
        placements=placements,
    )
    geometry_bridge.check_roots(
        parts,
        round_parts,
        support_bridge,
        assembly.positions(parts, size, assembly.VERSION),
    )
    if support_bridge is not None:
        kit.update(version=BRIDGED, supportBridge=list(support_bridge))
    return kit


def support_origin(box):
    return [(box[0] + box[3]) / 2, (box[1] + box[4]) / 2, box[5]]


def anchor(point, front, center, box):
    cx, cy, _ = support_origin(box)
    return dict(
        support=point,
        front=front,
        offsetM=[round(center[0] - cx, 6), round(center[1] - cy, 6)],
    )


def origin(place, box):
    """Invert anchor. offsetM is building XY even for rotated samples."""
    x, y, z = support_origin(box)
    return [x + place["offsetM"][0], y + place["offsetM"][1], z]


def addresses(kit):
    from collections import Counter

    counts = Counter()
    for item in kit["placements"]:
        fields(item, "support front offsetM")
        require(
            isinstance(item["support"], str) and isinstance(item["front"], str),
            "支承面或朝向无效",
        )
        parent = item["support"].rpartition("/")[0]
        counts[parent] += 1
        root = f"{parent}/portable{counts[parent]}"
        yield root, item, [f"{root}/module{i}" for i in range(1, len(kit["parts"]) + 1)]


def _binding(kit):
    """Do not downgrade a two-foot source or infer a joint from touching boxes."""
    binding = kit.get("supportBridge")
    require(
        (kit["version"] == VERSION and "supportBridge" not in kit)
        or (kit["version"] == BRIDGED and binding is not None),
        "便携装配版本与零号桥接引用不符",
    )
    return binding


def _check_sources(kit, count):
    paths = kit.get("sourcePaths")
    require(
        3 <= count <= 12
        and isinstance(paths, list)
        and len(paths) == count
        and all(isinstance(p, str) and p.startswith("level1/") for p in paths)
        and len(set(paths)) == count,
        "样件来源或根件无效",
    )


def build(c, room):
    kit = room["portableKit"]
    dual = isinstance(kit, dict) and kit.get("version") == BRIDGED
    fields(
        kit,
        "version sourcePaths parts sizeM placements roundParts"
        + (" supportBridge" if dual else ""),
    )
    require(
        vector(kit["sizeM"], 3, 0.012, 1.7)
        and isinstance(kit["placements"], list)
        and 1 <= len(kit["placements"]) <= 16,
        "便携装配范围无效",
    )
    cells = assembly.positions(kit["parts"], kit["sizeM"], assembly.VERSION)
    _check_sources(kit, len(cells))
    validate_profiles(kit["parts"], kit["roundParts"])
    geometry_bridge.check_roots(kit["parts"], kit["roundParts"], _binding(kit), cells)
    index = c.index
    index.start_room(room)
    first = len(c.cells)
    existing = dict(zip(index.paths, c.cells))
    for root, place, _ in addresses(kit):
        fields(place, "support front offsetM")
        support = place["support"]
        require(
            support in existing
            and components.within(support, room["id"])
            and place["front"] in WALL
            and vector(place["offsetM"], 2, -2, 2),
            "承托面或朝向无效",
        )
        wall = WALL[place["front"]]
        base = existing[support]
        x, y = place["offsetM"]
        index.unit = index.numbered(support.rpartition("/")[0], "portable", "组合样件")
        require(index.unit == root, "样件实例编号错位")
        for n, (row, (u, v, z, w, d, h)) in enumerate(zip(kit["parts"], cells), 1):
            dx, dy = assembly_faces.turn(wall, u, v)
            if wall in ("east", "west"):
                w, d = d, w
            c.box(
                profile(row, wall) if n in kit["roundParts"] else "module",
                row[-1],
                base[3] + x + dx,
                base[4] + y + dy,
                base[5] + base[8] / 2 + z,
                w,
                d,
                h,
                0.002,
            )
            index.nodes[index.paths[-1]]["name"] = row[0]
    c.room_parts[room["id"]].extend(range(first, len(c.cells)))
    index.room = index.unit = None


def measure(kit, place, paths, boxes, colors=None):
    """Validate every transformed child and its support, including collisions with other groups."""
    require(
        place in kit["placements"]
        and place["support"] in boxes
        and len(paths) == len(kit["parts"])
        and (
            (
                len(kit["placements"]) == 1
                and paths == kit["sourcePaths"]
                and all(
                    components.within(p, place["support"].rpartition("/")[0])
                    for p in paths
                )
            )
            or any(p == place and ids == paths for _, p, ids in addresses(kit))
        ),
        "样件须绑定完整的同一实例和承托面",
    )
    base = boxes[place["support"]]
    center = origin(place, base)
    wall = WALL[place["front"]]
    local = []
    for path, row in zip(paths, kit["parts"]):
        require(path in boxes, "实例零件缺失")
        b = boxes[path]
        cell = [(b[i] + b[i + 3]) / 2 for i in range(3)] + [
            b[i + 3] - b[i] for i in range(3)
        ]
        dims = assembly_faces.local_cell(cell, dict(centerM=center, wall=wall), base[5])
        actual = [*row[2:4], row[8], *row[4:7]]
        require(
            max(abs(a - v) for a, v in zip(dims, actual)) < 3e-5,
            "样件相对位置或尺度已变",
        )
        require(
            all(
                base[i] - 2e-5 <= b[i] and b[i + 3] <= base[i + 3] + 2e-5
                for i in (0, 1)
            ),
            "样件越出支承面",
        )
        if colors is not None:
            require(colors[path] == row[-1], "副本材质与来源不同")
        assembly.check_mount(row, dims, local)
        local.append(dims)
        for k, other in boxes.items():
            if k != path and all(
                min(b[i + 3], other[i + 3]) - max(b[i], other[i]) > 2e-5
                for i in range(3)
            ):
                raise Invalid(f"样件与实物相交 {path} / {k}")
    joint = geometry_bridge.check_roots(
        kit["parts"], kit["roundParts"], _binding(kit), local
    )
    if joint:
        # Check the physical aperture against neighbours outside the kit too.
        void = joint["voidBoundsM"]
        corners = [assembly_faces.turn(wall, *pair) for pair in (void[:2], void[3:5])]
        lower = [center[k] + min(p[k] for p in corners) for k in (0, 1)] + [
            base[5] + void[2]
        ]
        upper = [center[k] + max(p[k] for p in corners) for k in (0, 1)] + [
            base[5] + void[5]
        ]
        for path, b in boxes.items():
            if path not in paths and all(
                min(b[k + 3], upper[k]) - max(b[k], lower[k]) > 2e-5 for k in range(3)
            ):
                raise Invalid(f"外部桥接孔隙被占用 {path}")
    # A centre between two micrometre mesh planes can fall on a half step.
    # Rounding each centre and extent to 10 µm can break a verified 3 µm joint.
    return [[round(v, 7) for v in row] for row in local]


def _same_source(model, kit):
    """Match the stored design, leaving per-leaf overrides to the instance."""
    return _binding(model) == _binding(kit) and all(
        kit[k] == model[k] for k in ("sourcePaths", "parts", "sizeM", "roundParts")
    )


def verify(c):
    rooms = [r for r in c.subdivision.get("level1", []) if "portableKit" in r]
    if not rooms:
        return
    boxes = {
        p: assembly_faces.bounds(cell[3:6], cell[6:9])
        for p, cell in zip(c.index.paths, c.cells)
    }
    frames = access.fronts(c)
    for room in rooms:
        kit = room["portableKit"]
        stock = room.get("shelfStock", {})
        if stock:
            if kit["version"] == BRIDGED:
                # A matching shelf order identifies only the first foot. Verify
                # the complete ordered source independently of the copy recipe.
                require(
                    sum(
                        _same_source(r["portableKit"], kit)
                        for r in rooms
                        if not r.get("shelfStock")
                    )
                    == 1,
                    "外部桥接副本缺少唯一完整的主样件或其双端引用已变",
                )
            require(
                all(v["version"] == shelf_stock.GROUP for v in stock.values())
                and all(k in frames for k in stock),
                "层架与样件类型不符",
            )
            expected = copies(kit, deepcopy(stock), frames)
            require(
                sorted(
                    expected["placements"],
                    key=lambda v: v["support"].rpartition("/")[0],
                )
                == sorted(
                    kit["placements"], key=lambda v: v["support"].rpartition("/")[0]
                ),
                "层位与副本地址错位",
            )
        else:
            require(
                len(kit["placements"]) == 1
                and kit["sourcePaths"] == next(addresses(kit))[2],
                "主区装配来源地址错误",
            )
        for _, place, paths in addresses(kit):
            require(
                frames.get(place["support"].rpartition("/")[0]) == place["front"],
                "样件朝向与实际使用方向不符",
            )
            measure(kit, place, paths, boxes)


def copies(model, stock, frames):
    if model.get("version") == BRIDGED:
        _check_sources(model, len(model["parts"]))
        geometry_bridge.check_roots(
            model["parts"],
            model["roundParts"],
            _binding(model),
            assembly.positions(model["parts"], model["sizeM"], assembly.VERSION),
        )
    places = []
    for group, recipe in stock.items():
        recipe["version"] = shelf_stock.GROUP
        total = 0
        for row in recipe["rows"]:
            require(
                row["layers"] == 1
                and row["source"] == model["sourcePaths"][0]
                and row["sizeM"] == model["sizeM"],
                "组合样件不可堆叠、缩放或换源",
            )
            front = frames[group]
            for _, x, y, *_ in shelf_stock.cells([row]):
                places.append(
                    dict(
                        support=group + "/shelf" + str(row["shelf"]),
                        front=front,
                        offsetM=list(assembly_faces.turn(WALL[front], x, y + 0.04)),
                    )
                )
                total += len(model["parts"])
        require(total <= shelf_stock.MAX_UNITS, "单柜组合构件超出预算")
    require(1 <= len(places) <= 16, "副本实例总数超限")
    return dict(deepcopy(model), placements=places)


def clusters(built, point, front, boxes):
    """Keep recorded external bridges whole. Infer only unambiguous single roots."""
    c = built[0]
    base = boxes[point]
    group = point.rpartition("/")[0]
    spans = components.binding(c, built[1].mesh)["spans"]
    result = {}
    reserved = set()
    for room in c.subdivision.get("level1", []):
        model = room.get("portableKit", {})
        if model.get("version") != BRIDGED:
            continue
        for _, place, paths in addresses(model):
            if place["support"] != point:
                continue
            reserved.update(paths)
            if len(model["placements"]) != 1 or paths != model["sourcePaths"]:
                continue
            require(place["front"] == front, "已存桥接样件正面不符")
            measure(model, place, paths, boxes)
            silhouettes(built, model, paths, place)
            result[str(len(result) + 1)] = deepcopy(model)
    candidates = []
    for i in c.index.members(group):
        key = c.index.paths[i]
        if key in reserved:
            continue
        b = boxes[key]
        if (
            b[2] < base[5] - 1e-6
            or b[5] > base[5] + 0.37
            or not all(base[j] <= b[j] and b[j + 3] <= base[j + 3] for j in (0, 1))
        ):
            continue
        if (
            spans[key][1] not in (132, 324)
            or c.cells[i][10] != 1
            or min(c.cells[i][6:9]) < 0.012
        ):
            continue
        candidates.append((b[2], key, c.cells[i]))
    groups = []
    for _, path, cell in sorted(candidates):
        if abs(boxes[path][2] - base[5]) <= 1e-6:
            groups.append([(path, cell, 0, "top")])
            continue
        links = []
        for branch in groups:
            for k, (parent, other, _, _) in enumerate(branch, 1):
                if other[5] >= cell[5]:
                    continue
                try:
                    assembly_faces.check_contact(cell[3:9], other[3:9])
                    links.append((branch, k))
                except Invalid:
                    continue
        if len(links) == 1:
            branch, k = links[0]
            branch.append((path, cell, k, "top"))
    for branch in groups:
        if not 3 <= len(branch) <= 12:
            continue
        paths = [k for k, *_ in branch]
        low = [min(boxes[k][i] for k in paths) for i in (0, 1)]
        high = [max(boxes[k][i + 3] for k in paths) for i in (0, 1)]
        center = [(u + v) / 2 for u, v in zip(low, high)]
        site = dict(wall=WALL[front], centerM=center)
        rows = []
        for idx, (_, cell, on, face) in enumerate(branch, 1):
            x, y, z, w, d, h = assembly_faces.local_cell(cell[3:9], site, base[5])
            rows.append([str(idx), on, x, y, w, d, h, face, z, cell[2]])
        try:
            kit = package(rows, paths, [anchor(point, front, center, base)])
            measure(kit, kit["placements"][0], paths, boxes)
            result[str(len(result) + 1)] = kit
        except Invalid:
            continue
    return result


def realize_source(c, kit):
    from .architecture import Construction

    floors = deepcopy(c.subdivision)
    key = kit["placements"][0]["support"].rsplit("/", 2)[0]
    room = next(r for r in floors["level1"] if r["id"] == key)
    require("portableKit" not in room, "已有组合实例，不允许覆盖")
    room["portableKit"] = kit
    trial = Construction(
        c.p,
        c.size,
        c.clearance,
        c.fittings,
        floors,
        c.motif,
        deepcopy(c.overrides),
        c.elevation,
        dict(c.repeat_limits),
        entry_design=c.arrival,
        public_profile=c.public_profile,
        street_front=c.frontage,
    ).make()
    require(
        set(components.difference(c, trial)) == set(kit["sourcePaths"]),
        "台面试建越出新样件",
    )
    return trial


def silhouettes(built, kit, paths, place):
    """Check the radial contour on the bound Blender spans, never on material/name."""
    import numpy as np

    c, asset = built[:2]
    spans = components.binding(c, asset.mesh)["spans"]
    if "components" in asset.mesh:
        stored = asset.mesh["components"]["spans"]
        require(
            all(
                p in spans and stored.get(p) == spans[p]
                for p in [place["support"], *paths]
            ),
            "支承面或样件的已存网格绑定与实物不符",
        )
    xyz = np.asarray(asset.mesh["positions"]).reshape(-1, 3)
    result = []
    for i, path in enumerate(paths, 1):
        start, count = spans[path]
        if i not in kit["roundParts"]:
            require(count in (132, 324), "样件方体网格不符")
            result.append("block")
            continue
        axis = assembly_faces.AXES[kit["parts"][i - 1][7]][0]
        wall = WALL[place["front"]]
        building = 1 - axis if axis != 2 and wall in ("east", "west") else axis
        vertices = xyz[asset.mesh["indices"][start : start + count]]
        size = np.ptp(vertices, axis=0)
        coords = (vertices - vertices.min(axis=0)) / size * 2 - 1
        radius = np.linalg.norm(np.delete(coords, building, axis=1), axis=1)
        require(
            count == 576
            and radius.max() < 1.001
            and np.count_nonzero(np.abs(radius - 1) < 0.001) >= 240,
            "旋转体网格与端面不符",
        )
        result.append("cylinder-" + "XYZ"[axis])
    return result


def verify_pair(built, model, kit, pickup):
    c, asset = built[:2]
    boxes = access.geometry(c, asset)
    colors = {p: t[2] for p, t in zip(c.index.paths, c.cells)}
    frames = access.fronts(c)
    require(_same_source(model, kit), "来源和副本装配不一致")
    point = model["placements"][0]
    require(
        frames.get(point["support"].rpartition("/")[0]) == point["front"],
        "主件朝向变化",
    )
    measure(model, point, model["sourcePaths"], boxes, colors)
    original = silhouettes(built, model, model["sourcePaths"], point)
    measured = []
    selected = []
    for root, item, paths in addresses(kit):
        require(
            frames.get(item["support"].rpartition("/")[0]) == item["front"],
            "副本朝向不符",
        )
        measure(kit, item, paths, boxes, colors)
        require(silhouettes(built, kit, paths, item) == original, "轮廓不符")
        measured.append(
            dict(
                instance=root,
                shelf=item["support"],
                front=item["front"],
                count=len(paths),
                first=paths[0],
                last=paths[-1],
            )
        )
        if item["support"] == pickup:
            selected.extend(paths)
    require(selected, "指定层无可复查副本")
    return measured, selected
