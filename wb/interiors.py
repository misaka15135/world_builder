"""Interior-1. Functional floor programmes and room layouts in local ENU metres."""

import re
from collections import Counter

from .common import canonical, digest, fields, number, require, uid
from .parametric.kit import COLORS

VERSION = "Interior-1"
THEMES = ("hall", "council", "banquet", "library", "bedroom")
KITS = {
    "desk": "工作台与台灯",
    "archive": "藏书架",
    "bed": "寝具与床头柜",
    "altar": "展品与展台",
    "lounge": "沙发茶几",
    "dining": "餐桌餐椅",
    "meeting": "会议桌椅",
    "lab": "实验台仪器",
    "reception": "接待柜台",
    "screen": "显示终端",
    "garden": "室内种植池",
    "fitness": "健身器材",
    "kitchen": "操作台与灶具",
    "locker": "储物柜",
    "stage": "演讲台",
}


def requested(text, plan, size, *, existing=False):
    if re.search(
        r"仅外观|不要内部|不改动?(?:现有|原有)?(?:内部|室内)|保留(?:原有|现有)?(?:内部|室内)|(?:内部|室内)(?:保持)?不变",
        text,
    ):
        return False
    if re.search(
        r"只改.{0,6}(房间|楼层)|(?:第|仅|只改|调整)\s*[一二三四五六七八九十\d]+[层楼]",
        text,
    ) and not re.search(r"整栋|全部楼层|所有楼层|逐层|每层", text):
        return False
    global_scope = re.search(
        r"各层|每层|逐层|整栋|全楼|所有楼层|全部楼层|每一层|各楼层|楼层功能|楼层重复",
        text,
    )
    inside = re.search(
        r"内部|室内|内饰|内装|分区|分室|房间|楼层布局|楼层功能|interior", text, re.I
    )
    if (
        existing
        and plan["rooms"]
        and not (
            global_scope
            and re.search(
                r"设计|改造|重做|重建|重排|划分|规划|布局|分区|功能|布置|重新装修|避免重复",
                text,
            )
        )
    ):
        return False
    return bool(
        inside
        and (
            global_scope
            or plan["levels"] >= 3
            and re.search(
                r"自行设计|自主|自动|规划|添加内部|生成内部|设计内部|精细|精美|丰富|多层|避免重复",
                text,
            )
        )
        and size[0] >= 8
        and size[1] >= 8
    )


def space(size, stairs):
    x, y = (size[0] - 1.16) / 2, (size[1] - 1.16) / 2
    # Leave a continuous lateral passage beyond the stair rail even after setback.
    left, right = -x + 0.12, x - 0.12
    if stairs == "west":
        left += 3.05
    else:
        right -= 3.05
    return [round(v, 6) for v in (left, -y + 1.65, right, y - 0.18)]


def programme(run, propose, task, text, item, p, pitch):
    bounds = space(item["size"], p["stairs"])
    a, b, d, e = bounds
    count = p["levels"]
    require(d - a >= 3.4 and e - b >= 4.8, "自主分室需要至少 3.4 × 4.8 米净区")

    def check(data):
        fields(data, "purpose floors")
        rows = data["floors"]
        require(
            isinstance(data["purpose"], str) and 0 < len(data["purpose"].strip()) <= 64,
            "请明确建筑用途",
        )
        require(
            isinstance(rows, list) and len(rows) == count,
            f"从底向上恰好提交 {count} 层",
        )
        duplicates = []
        names = set()
        for i, r in enumerate(rows, 1):
            fields(r, "name theme")
            name = r["name"]
            require(
                isinstance(name, str)
                and 0 < len(name.strip()) <= 32
                and r["theme"] in THEMES,
                "每层都须有实际用途和非空主题",
            )
            key = re.sub(r"第?[0-9一二三四五六七八九十]+[层楼区号]?|\s+", "", name)
            if not key or key in names:
                duplicates.append(i)
            else:
                names.add(key)
        return duplicates, dict(
            version=VERSION, purpose=data["purpose"], floors=rows, regionM=bounds
        )

    duplicates, program = propose(
        run,
        "E",
        "delegate",
        '你是整栋建筑的室内总设计师。根据建筑用途、原始需求、净区以及垂直交通规划完整功能链。返回 {"purpose":"建筑用途","floors":[{"name":"具体功能名","theme":"hall"}]}。'
        "floors 按从下到上顺序，长度严格等于 levels。name 描述每层独立功能，禁止用楼层编号冒充差异。theme 只是兼容分类，用 hall 公共、council 会议工作、banquet 餐饮、library 学习研究、bedroom 住宿五类之一，可重复。"
        "首层考虑接待，顶层结合景观。不要机械复制住宅或空层，不指定房间布局，由下级 E 细化。明确要求的楼层用途优先。",
        dict(
            intent=text,
            building=item["name"],
            detail=item.get("detail", ""),
            sizeM=item["size"],
            levels=count,
            regionM=bounds,
            usableM2=round((d - a) * (e - b), 2),
            clearHeightM=round(pitch - 0.16, 4),
            stairs=p["stairs"],
        ),
        check,
        task,
    )
    if duplicates:

        def repair(reply):
            fields(reply, "replacements")
            replacements = reply["replacements"]
            require(
                isinstance(replacements, list) and len(replacements) == len(duplicates),
                "只替换指定重复层，保持顺序",
            )
            rows = list(program["floors"])
            for i, entry in zip(duplicates, replacements):
                rows[i - 1] = entry
            remaining, updated = check(dict(purpose=program["purpose"], floors=rows))
            require(not remaining, f"第{remaining}层功能仍重复，必须分配不同服务")
            return updated

        program = propose(
            run,
            "E",
            "propose",
            '只重设计 replaceLevels 指定的重复楼层，其余层已锁定。按该顺序返回 {"replacements":[{"name":"具体新用途","theme":"hall"}]}。'
            "为目标层提供整栋尚无的互补功能，不得改编号凑数。theme 仅用 hall、council、banquet、library、bedroom。",
            dict(
                intent=text,
                purpose=program["purpose"],
                uses=[r["name"] for r in program["floors"]],
                replaceLevels=duplicates,
            ),
            repair,
            task,
        )
        run.log("floor_repair", levels=duplicates, task=task.id)
    return program


def divide(level, title, spec, bounds):
    fields(spec, "level north south")
    require(type(spec["level"]) is int and spec["level"] == level, f"需要第 {level} 层")
    a, b, d, e = bounds
    north, south = spec["north"], spec["south"]
    maximum = min(4, int((d - a + 1e-6) / 3.4))
    require(
        isinstance(north, list)
        and isinstance(south, list)
        and 1 <= len(north) <= maximum
        and len(south) <= maximum
        and len(north) + len(south) <= 5,
        "核对每排房间上限，每层至少一间且最多五间",
    )
    require(not south or level > 1 and e - b >= 11.4, "首层或浅进深只可设置北排")
    middle = (b + e) / 2
    rooms = []
    for row, lo, hi, reverse in [
        (north, middle + 0.9 if south else b, e, False),
        (south, b, middle - 0.9, True),
    ]:
        for entry in row:
            require(
                isinstance(entry, list) and len(entry) == 5,
                "每间按名称、权重、材质、布置、家具数组提交",
            )
            name, weight, col, layout, kits = entry
            if isinstance(kits, list):
                unknown = [k for k in kits if not isinstance(k, str) or k not in KITS]
                require(
                    not unknown,
                    f"第 {level} 层 {name} 的家具 {str(unknown)[:100]} 不可用，只能从 {list(KITS)} 选择，材质不能充当家具",
                )
            require(
                isinstance(col, str) and col in COLORS,
                f"第 {level} 层 {name} 的材质 {str(col)[:50]} 不在 colors 中",
            )
            require(
                isinstance(name, str)
                and 0 < len(name.strip()) <= 32
                and number(weight, 1, 10)
                and isinstance(col, str)
                and col in COLORS
                and layout in ("axial", "paired", "offset")
                and isinstance(kits, list)
                and 1 <= len(kits) <= 4
                and all(isinstance(k, str) and k in KITS for k in kits),
                f"第 {level} 层房间名称、权重、材质或家具工具无效，核对清单",
            )
        start = a
        for index, (name, weight, col, layout, kits) in enumerate(row):
            end = (
                d
                if index + 1 == len(row)
                else round(
                    start
                    + 3.4
                    + (d - a - 3.4 * len(row)) * weight / sum(t[1] for t in row),
                    6,
                )
            )
            rooms.append(
                dict(
                    id=f"level{level}/room{len(rooms) + 1}",
                    name=name,
                    purpose=title,
                    boundsM=[start, round(lo, 6), end, round(hi, 6)],
                    color=col,
                    fixture=kits[0],
                    suite=kits[1:],
                    arrangement=layout,
                    northDoor=reverse,
                    firstInRow=index == 0,
                )
            )
            start = end
    return rooms


def signature(rooms):
    # Labels and paint alone are not evidence of spatial variety.
    return tuple(
        (
            tuple(round(x, 1) for x in r["boundsM"]),
            r["fixture"],
            tuple(r["suite"]),
            r["arrangement"],
        )
        for r in rooms
    )


def layout(run, propose, task, owner, text, item, p, program):
    result = {}
    previous = set()
    a, b, d, e = program["regionM"]
    rows = program["floors"]
    for off in range(0, len(rows), 4):
        assigned = {
            str(i + 1): r["name"] for i, r in enumerate(rows) if off <= i < off + 4
        }
        t = run.part(
            task,
            owner,
            "band" + str(off + 1),
            f"{item['name']} · {off + 1}–{off + len(assigned)} 层空间与陈设",
        )

        def check(data, assigned=assigned):
            fields(data, "floors")
            batch = data["floors"]
            require(
                isinstance(batch, list) and len(batch) == len(assigned),
                "提交本组所有楼层，按分配的层号顺序",
            )
            output = {}
            seen = previous.copy()
            for (level, name), spec in zip(assigned.items(), batch):
                rooms = divide(int(level), name, spec, program["regionM"])
                sig = signature(rooms)
                require(
                    sig not in seen,
                    f"第{level}层重复已有布局，请改变房间宽度、功能或陈设组合",
                )
                seen.add(sig)
                output["level" + level] = rooms
            return output

        batch = propose(
            run,
            "E",
            "delegate",
            '你是分区室内设计师。根据本组 assigned 的每层用途、实际宽深、楼梯和人流，为各层选择不同的分区比例和家具组合。只返回 {"floors":[{"level":1,"north":[["接待",4,"walnut","axial",["reception","lounge","garden"]]],"south":[]}]}。'
            "层号为整数，按 assigned 顺序。每排由西到东，north 必有，south 可空；设置南排时中间留1.8米走廊。首层或 doubleRow=false 不设南排。每排最多 maxPerRow 间，每层合计不超过5间。大进深交替使用整厅和双排房间，按用途变化。"
            "每间严格五项数组：房间名、宽度权重1至10、材质、排列(axial纵列/paired双列/offset错列)、1至4个工具组成的数组。依次为主家具和配套家具，优先多样组合，禁止只改配色或名称。工具和材质只能使用清单英文键。",
            dict(
                intent=text,
                purpose=program["purpose"],
                assigned=assigned,
                allUses=[r["name"] for r in rows],
                stairs=p["stairs"],
                netWidthM=round(d - a, 3),
                netDepthM=round(e - b, 3),
                maxPerRow=min(4, int((d - a + 1e-6) / 3.4)),
                doubleRow=e - b >= 11.4,
                kits=KITS,
                colors=list(COLORS),
                previous=[[r["fixture"] for r in group] for group in result.values()],
            ),
            check,
            t,
        )
        previous.update(signature(group) for group in batch.values())
        result.update(batch)
        run.deliver(
            t, t.brief(), {next(iter(t.scope)): digest(canonical(batch))}, uid()
        )
    return result


def redistribute(build, current, floors, limits, run, on_limit):
    """Use spare capacity on floors with the most free area per group."""
    if not limits or not floors:
        return current
    area = {
        k: sum(
            (x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in (r["boundsM"] for r in rooms)
        )
        for k, rooms in floors.items()
    }
    used = {
        k: sum(len(list(positions(r, limits[k]))) for r in floors[k])
        for k in floors
        if k in limits
    }
    average = sum(area.values()) / current.counts["furnitureGroups"]
    for k in sorted(used, key=lambda k: -area[k] / used[k]):
        if current.cell_limit - len(current.cells) < 64:
            break
        goal = min(16, round(area[k] / (average * len(floors[k]))))
        if goal <= limits[k]:
            continue
        run.check()
        trial = dict(limits, **{k: goal})
        try:
            result = build(trial)
        except on_limit:
            continue
        # Preserve reserve for the stair setback and small follow-up edits.
        if len(current.cells) < len(result.cells) <= current.cell_limit - 48:
            run.log(
                "interior_density",
                level=k,
                areaM2=round(area[k], 2),
                before=used[k],
                after=used[k]
                + result.counts["furnitureGroups"]
                - current.counts["furnitureGroups"],
            )
            limits[k] = goal
            current = result
    return current


def positions(room, cap):
    a, b, d, e = room["boundsM"]
    w, h = d - a, e - b
    mode = room["arrangement"]
    # 2.1 m furniture envelopes, doorway landing and a continuous side or centre passage.
    wide = w >= 6.2
    columns = min(4, int((w - 1.3) / 2.35)) if wide else 1
    if mode == "axial" and columns > 2:
        columns = 2
    rows = max(1, min(7, int((h - 1.6) / 2.65)))
    total = min(cap, columns * rows)
    row_count = (total + columns - 1) // columns
    for i in range(total):
        j, k = divmod(i, columns)
        n = min(columns, total - j * columns)
        if n == 1:
            x = (a + d) / 2 + (
                0.38
                if w < 4.7
                else (w - 2.8) * 0.26 * (-1) ** j
                if mode == "offset"
                else 0
            )
        else:
            x = a + 0.22 + (w - 1.52) * (k + 0.5) / n + (1.08 if k >= n // 2 else 0)
        t = (j + 0.5) / row_count
        if mode == "offset" and row_count >= 2:
            t += 0.05 * (-1) ** k / row_count
        dist = 1.35 + (h - 1.6) * t
        yield x, (e - dist if room["northDoor"] else b + dist)


def furnish(c, room, z):
    """Compose bounded groups, each with a local 2.1 by 2.2 metre footprint."""
    kinds = [room["fixture"], *room["suite"]]
    require(all(k in KITS for k in kinds), "室内陈设工具未登记")
    col = room["color"]
    points = list(positions(room, c.repeat_limits.get(c.layer, 16)))
    # Spread primary and accessory groups evenly after a density adjustment.
    for i, (x, y) in enumerate(points):
        kind = kinds[i % len(kinds)]
        c.index.item(kind)
        c.counts["furnitureGroups"] += 1
        sign = -1 if room["northDoor"] else 1

        def block(tool, mat, dx, dy, bottom, w, d, h, x=x, y=y, sign=sign):
            c.box(tool, mat, x + dx, y + sign * dy, z + bottom + h / 2, w, d, h)

        if kind in ("meeting", "dining", "desk", "lab", "screen", "reception"):
            bar = kind in ("reception", "lab")
            ht = 0.96 if bar else 0.76
            block("top", col, 0, 0, ht, 1.86, 0.86, 0.08)
            for s in (-1, 1):
                block("leg", "walnut", s * 0.79, 0, 0, 0.13, 0.74, ht)
            if bar:
                block("panel", "steel", 0, -0.31, 0.08, 1.44, 0.08, ht - 0.08)
                block("binding", "brass", 0, -0.36, ht - 0.18, 1.44, 0.02, 0.04)
            if kind in ("dining", "meeting"):
                for s in (-1, 1):
                    for t in (-1, 1):
                        block("chair", "walnut", s * 0.47, t * 0.78, 0, 0.40, 0.4, 0.44)
                        block(
                            "seat", "linen", s * 0.47, t * 0.78, 0.44, 0.48, 0.48, 0.065
                        )
                        block(
                            "backrest", col, s * 0.47, t * 1.00, 0.505, 0.48, 0.04, 0.38
                        )
                        block(
                            "tableware" if kind == "dining" else "folio",
                            "ivory",
                            s * 0.47,
                            t * 0.22,
                            ht + 0.08,
                            0.32,
                            0.24,
                            0.025,
                        )
            elif kind == "lab":
                for k in range(5):
                    block(
                        "instrument",
                        ("teal", "steel", "glass")[k % 3],
                        k * 0.24 - 0.6,
                        0,
                        ht + 0.08,
                        0.16,
                        0.24,
                        0.22 + 0.08 * (k % 3),
                    )
                block("instrument", "ivory", 0.65, 0, ht + 0.08, 0.32, 0.6, 0.42)
            else:
                block("seat", "ink", 0, 0.8, 0, 0.5, 0.46, 0.48)
                block("backrest", col, 0, 1, 0.48, 0.5, 0.06, 0.45)
                block("folio", "paper", -0.38, 0, ht + 0.08, 0.48, 0.32, 0.032)
                block("base", "brass", 0.41, 0.1, ht + 0.08, 0.3, 0.24, 0.04)
                block("stem", "bronze", 0.41, 0.1, ht + 0.12, 0.05, 0.05, 0.30)
                if kind == "desk":
                    block("shade", "opal", 0.41, 0.1, ht + 0.42, 0.46, 0.3, 0.18)
                else:
                    block("frame", "ink", 0.41, 0.1, ht + 0.42, 0.84, 0.1, 0.48)
                    block("display", "sky", 0.41, 0.16, ht + 0.42, 0.76, 0.02, 0.4)
        elif kind == "lounge":
            block("base", "walnut", 0, 0.48, 0, 1.96, 0.88, 0.29)
            block("backrest", col, 0, 0.82, 0.29, 1.96, 0.2, 0.68)
            for s in (-1, 1):
                block("seat", "linen", s * 0.4, 0.37, 0.29, 0.78, 0.66, 0.19)
                block("armrest", col, s * 0.89, 0.37, 0.29, 0.18, 0.66, 0.38)
                block("pillow", "teal", s * 0.53, 0.61, 0.48, 0.38, 0.19, 0.35)
                block("leg", "brass", s * 0.56, -0.56, 0, 0.08, 0.42, 0.36)
            block("top", col, 0, -0.56, 0.36, 1.38, 0.56, 0.06)
            block("folio", "paper", 0.32, -0.56, 0.42, 0.38, 0.26, 0.03)
        elif kind == "bed":
            block("bed", col, 0, 0, 0, 1.4, 2, 0.38)
            block("linen", "ivory", 0, 0, 0.38, 1.38, 1.98, 0.20)
            block("quilt", "teal", 0, -0.34, 0.58, 1.38, 1.26, 0.09)
            for s in (-1, 1):
                block("pillow", "linen", s * 0.34, 0.67, 0.58, 0.60, 0.43, 0.16)
                block("chest", col, s * 0.89, 0.7, 0, 0.32, 0.44, 0.51)
                block("shade", "opal", s * 0.89, 0.7, 0.51, 0.24, 0.24, 0.30)
            block("backrest", col, 0, 1.04, 0, 1.44, 0.08, 1.0)
        elif kind in ("archive", "locker"):
            block("case", col, 0, 0.24, 0, 1.86, 0.08, 2.06)
            for s in (-1, 1):
                block("case", col, s * 0.89, -0.04, 0, 0.08, 0.48, 2.06)
            if kind == "archive":
                for k in range(5):
                    block("shelf", col, 0, -0.04, 0.08 + 0.46 * k, 1.7, 0.48, 0.07)
                    if k < 4:
                        for j in range(6):
                            block(
                                "book",
                                ("teal", "wine", "honey", "navy")[(j + k) % 4],
                                (j - 2.5) * 0.27,
                                -0.04,
                                0.15 + 0.46 * k,
                                0.25,
                                0.34,
                                0.28 + 0.04 * ((j + k) % 3),
                            )
            else:
                for j in range(4):
                    block("panel", col, (j - 1.5) * 0.42, -0.04, 0.06, 0.4, 0.48, 1.96)
                    block(
                        "handle",
                        "brass",
                        (j - 1.5) * 0.42 + 0.11,
                        -0.31,
                        0.86,
                        0.04,
                        0.06,
                        0.29,
                    )
            block("cornice_cap", "brass", 0, 0, 2.06, 1.92, 0.63, 0.07)
        elif kind == "garden":
            block("planter", "stone", 0, 0, 0, 1.94, 1.12, 0.43)
            block("soil", "walnut", 0, 0, 0.43, 1.8, 1, 0.05)
            for k in range(5):
                ht = 0.28 + 0.12 * (k % 3)
                block("stem", "walnut", (k - 2) * 0.34, 0, 0.48, 0.055, 0.06, ht)
                block(
                    "foliage",
                    ("leaf", "pine", "jade")[k % 3],
                    (k - 2) * 0.34,
                    0,
                    0.48 + ht,
                    0.33,
                    0.68,
                    0.47,
                )
        elif kind == "fitness":
            block("base", "iron", 0, 0, 0, 1.02, 2.06, 0.17)
            block("belt", "ink", 0, -0.12, 0.17, 0.78, 1.72, 0.025)
            for s in (-1, 1):
                block("post", "steel", s * 0.45, 0.83, 0.17, 0.08, 0.12, 1.05)
                block("handrail", col, s * 0.45, 0.5, 1.22, 0.08, 0.8, 0.08)
            block("display", "night", 0, 0.83, 1.02, 0.82, 0.14, 0.2)
        elif kind == "kitchen":
            block("case", col, 0, 0, 0, 1.86, 0.92, 0.90)
            block("top", "ivory", 0, 0, 0.9, 1.96, 1.02, 0.09)
            for s in (-1, 1):
                block("panel", "walnut", s * 0.46, -0.48, 0.06, 0.88, 0.04, 0.82)
                block("handle", "brass", s * 0.46, -0.52, 0.76, 0.46, 0.04, 0.04)
                for t in (-1, 1):
                    block("hob", "iron", s * 0.46, t * 0.23, 0.99, 0.38, 0.38, 0.04)
        else:
            block("plinth", "stone", 0, 0, 0, 1.82, 1.35, 0.14)
            block("display_dais", col, 0, 0, 0.14, 0.92, 0.74, 0.85)
            block("binding", "brass", 0, 0, 0.99, 1.12, 0.94, 0.07)
            if kind == "stage":
                block("folio", "paper", 0, 0, 1.06, 0.42, 0.36, 0.05)
                block("stem", "iron", 0.42, 0, 1.06, 0.04, 0.04, 0.4)
                block("microphone", "ink", 0.42, 0, 1.46, 0.06, 0.2, 0.06)
            else:
                for k in range(3):
                    block(
                        "exhibit",
                        ("patina", "gold", "bronze")[k],
                        (k - 1) * 0.29,
                        0,
                        1.06,
                        0.26,
                        0.38,
                        0.48 + 0.28 * (k % 2),
                    )
    c.index.item("pendant")
    x = (room["boundsM"][0] + room["boundsM"][2]) / 2
    y = (room["boundsM"][1] + room["boundsM"][3]) / 2
    ceiling = z + c.pitch - 0.16
    c.box("stem", "bronze", x, y, ceiling - 0.09, 0.05, 0.05, 0.18)
    c.box("shade", col, x, y, ceiling - 0.24, 1.06, 0.42, 0.12)
    c.box("opal", "opal", x, y, ceiling - 0.34, 0.94, 0.36, 0.08)


def audit(c):
    rows = {}
    seen = set()
    for level, rooms in c.subdivision.items():
        if not any("suite" in r for r in rooms):
            continue
        counts = Counter()
        for r in rooms:
            ids = c.room_parts[r["id"]]
            units = {c.index.paths[i][len(r["id"]) + 1 :].split("/")[0] for i in ids}
            groups = [
                u.rstrip("0123456789") for u in units if u.rstrip("0123456789") in KITS
            ]
            if "suite" in r:
                require(groups, "室内缺少实体家具 " + r["id"])
            counts.update(groups)
        # Compare actual layer-local shapes, independent of paint, name and elevation.
        geometry = [
            (v[1], v[3], v[4], *v[6:9])
            for v in c.cells
            if v[0] == level
            and v[1]
            not in ("slab", "stair", "landing", "rail", "baluster", "handrail", "post")
        ]
        key = digest(canonical(geometry))
        rows[level] = dict(
            use=rooms[0].get("purpose", ""), groups=dict(counts), unique=key not in seen
        )
        seen.add(key)
    return rows
