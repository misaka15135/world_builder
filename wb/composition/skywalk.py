"""Skywalk-1. Flat-site links between separate buildings, right-handed ENU metres."""

from copy import deepcopy
from math import ceil, pi

import numpy as np

from wb import architecture
from wb.common import fields, require
from wb.parametric.kit import Mesh

VERSION = "Skywalk-1"
PORT_OFFSET = 1.38
LIP = 0.16
DECK = 0.32

PLAN = """ 如有楼间架空步行联系，按实际端点拆分，每栋楼和每跨桥各是一项 count=1，切勿把同款楼合并。仅处理平地，明确的多排分别规划，同一排按相邻楼间各一跨安排，同排楼高和层高宜一致。空中步廊逐跨独列，id 依次用 walkspan_1、walkspan_2 等短编号，楼用 b1、b2 等，name 明确写出两栋楼名，features={"box":1}，mount 暂填 floor，后续按两楼板标高抬升。桥的 size 严格按净跨、桥宽、含板总高顺序，未指定时约 12 至 20 米、3 至 4 米、3.4 至 4 米。端楼宽深宜各至少 14 米，留足室内楼梯空间。明确所有相邻楼需要连接时每排跨数为本排楼数减一。若无明确跨数和相邻关系，同类多楼只连接相邻两栋，避免新增地面步道原型。不要自行添加其他联系或无关单体。"""
GUIDE = """你是跨楼连接设计师 D。A 已提交架空步廊原文引据。按 inventory 内的整数序号 no 设计相接次序、楼层和构造。交 {"axis":"x","order":[1,3,2],"profiles":[[1,3,"parapet",["房名"]],[2,3,"flat",[]]],"spans":[[3,2,"truss","steel",2.4]]}。
order 每排是楼、桥、楼交替的整数序列，按西至东 x 或南至北 y。相邻楼可接力，链内有 2 至 5 栋楼。多排请用嵌套数组，每一排各交一个数组。x 轴时先南排后北排；y 轴时先东排后西排。同一栋或同一跨不能重复。不要跨排相接。无关的楼不得加入 order。bridgeNos 为已确定的桥序号，必须逐个放入 order 的桥位和 spans 的第一列，切勿用端楼编号或桥的相对序号代替。buildingNos 是楼的序号，只放在 profiles 和 order 的楼位。
profiles 列全部建筑含独立楼，不含桥。每栋仅一行 [no,清单层数,屋面,独有分室要求]。屋面选 flat 或 parapet，同排宜同层高。独有分室要求只含原文逐字列出的本栋独立房名，提取最小完整名称，不要把数量、独立、楼层、方位定语包含在房名中，原文没有点名的用 []，不得把其他楼的房间复制过来。
spans 每跨一行 [no,连接层,桥型,骨架材质,框架间距米]。连接层至少2。桥型 truss 有顶斜撑、canopy 有顶框架、open 无顶。材质 steel、slate、bronze 或 stone。间距1.6到3.8。序号、层数仅用整数，不使用清单 id 或楼名代替。"""


def unpack(data, specs, program, text):
    fields(data, "axis order profiles spans")
    ids = list(specs)

    def key(n):
        require(type(n) is int and 1 <= n <= len(ids), "使用 inventory 的 no 整数序号")
        return ids[n - 1]

    buildings = {}
    links = {}
    for row in data["profiles"]:
        require(isinstance(row, list) and len(row) == 4, "楼型每行四项")
        n, levels, roof, rooms = row
        k = key(n)
        require(
            k not in buildings and isinstance(rooms, list), "每栋仅列一次，房名为数组"
        )
        require(
            all(isinstance(v, str) and v and v in text for v in rooms),
            "房名只摘自 intent 原话，未点名用 []",
        )
        buildings[k] = dict(
            levels=levels, roof=roof, rooms=rooms, brief=text if rooms else ""
        )
    for row in data["spans"]:
        require(isinstance(row, list) and len(row) == 5, "步廊每行五项")
        n, level, style, frame, pitch = row
        require(key(n) not in links, "每跨仅列一次")
        links[key(n)] = dict(level=level, type=style, frame=frame, pitch=pitch)
    order = data["order"]
    require(isinstance(order, list) and order, "按每排楼、桥、楼交替列出序号")
    declared = [k for k in specs if k.startswith("walkspan_")]
    require(
        set(declared) <= links.keys(),
        f"spans 各行第一项须包括桥编号 {[ids.index(k) + 1 for k in declared]}。请对照 bridgeNos，不用楼号",
    )
    if isinstance(order[0], list):
        require(all(isinstance(row, list) for row in order), "多排分别提交序号数组")
        groups = [[key(n) for n in row] for row in order]
    else:
        groups = [[]]
        for n in order:
            k = key(n)
            if groups[-1] and groups[-1][-1] not in links and k not in links:
                groups.append([])
            groups[-1].append(k)
    chain = [k for row in groups for k in row]
    bridge_ids = {k for row in groups for k in row[1::2]}
    require(
        bridge_ids == links.keys() and all(len(row) in (3, 5, 7, 9) for row in groups),
        "每排楼桥交替，以楼起止，所有跨须在 spans 和 order 中一一对应",
    )
    for k in links:
        # A bridge in both lists is still just a bridge if its chain slot agrees.
        if k in bridge_ids:
            buildings.pop(k, None)
    for k in list(buildings):
        if "building" not in specs[k]["features"] and k not in chain:
            buildings.pop(k)
    require(
        not program["links"] or program["links"] == len(links), "核对原话指定的步廊数量"
    )
    return check(
        dict(
            quote=program["gallery"],
            axis=data["axis"],
            chain=chain,
            buildings=buildings,
            links=links,
        ),
        text,
        specs,
        explicit=groups if len(groups) > 1 else None,
    )


def applies(run):
    intent = run.intent or {}
    return bool(
        getattr(run.model, "skywalks", False)
        and intent.get("scope") == "site"
        and any(l.get("mode") in ("span", "walk") for l in intent.get("links", []))
    )


def check(reply, text, specs, *, explicit=None):
    fields(reply, "quote axis chain buildings links")
    if reply["quote"] == "":
        require(
            not any(reply[k] for k in ("chain", "buildings", "links")),
            "请补充原文中架空连接的依据",
        )
        return None
    q = reply["quote"]
    line = reply["chain"]
    buildings, links = reply["buildings"], reply["links"]
    require(isinstance(line, list), "order 须提交编号数组")
    groups = explicit if explicit is not None else [line]
    require(
        1 <= len(groups) <= 4
        and all(len(group) in (3, 5, 7, 9) for group in groups)
        and [k for group in groups for k in group] == line
        and sum(len(group) // 2 for group in groups) <= 4,
        "仅支持最多四跨、每排二至五栋楼",
    )
    span_ids = [k for group in groups for k in group[1::2]]
    require(
        isinstance(q, str) and q.strip() and q in text and reply["axis"] in ("x", "y"),
        "联系引文或轴向错误",
    )
    require(
        isinstance(line, list)
        and all(isinstance(k, str) and k in specs for k in line)
        and len(set(line)) == len(line),
        "一排须按原型 id 交替列出两至五栋楼和楼间步廊，不得重复",
    )
    target = [
        k for k, v in specs.items() if "building" in v["features"] and k not in span_ids
    ]
    require(
        isinstance(links, dict) and isinstance(buildings, dict),
        "buildings 和 links 为按 id 索引的对象",
    )
    require(
        all(k in links for k in specs if k.startswith("walkspan_")),
        "所有 walkspan_ 跨必须落实到独立连接",
    )
    require(
        set(links) == set(span_ids),
        f"links 键必须是 {span_ids}，实际 {list(links)}",
    )
    require(
        set(buildings) == set(target),
        f"buildings 的键必须是 {target}，实际 {list(buildings)}。楼名只用于读取原话，键使用 id。",
    )
    require(
        set(line) - set(span_ids) <= set(buildings),
        f"chain 顺序须为楼、桥、楼交替，chain 现为 {line}，楼为 {target}",
    )
    require(all(v["count"] == 1 for v in specs.values()), "楼间步廊须逐栋逐跨独立列项")
    altitudes = {}
    for key, b in buildings.items():
        fields(b, "levels roof rooms brief")
        w, d, h = specs[key]["size"]
        n = b["levels"]
        brief = b["brief"]
        rooms = b["rooms"]
        require(
            type(n) is int and 1 <= n <= 16 and b["roof"] in ("parapet", "flat"),
            "核对各楼层数及屋顶",
        )
        require(
            isinstance(brief, str)
            and brief in text
            and isinstance(rooms, list)
            and len(rooms) <= 10
            and all(isinstance(r, str) and r.strip() and r in brief for r in rooms)
            and len(rooms) == len(set(rooms)),
            key + " 的独立房名须在本楼 brief 原文中，没指定填 []",
        )
        pitch = (h - architecture.roof_caps([w, d, h])[b["roof"]]) / n
        altitudes[key] = pitch
    for key in links:
        fields(links[key], "level type frame pitch")
        require(type(links[key]["level"]) is int, "连接层为整数")
    if explicit is not None:
        for line in groups:
            for j, k in enumerate(line[1::2]):
                endpoints = set(line[2 * j : 2 * j + 3 : 2])
                for label in (specs[k]["name"], specs[k].get("detail", "")):
                    names = {n for n in buildings if specs[n]["name"] in label}
                    if len(names) == 2 and len({specs[n]["name"] for n in names}) == 2:
                        require(names == endpoints, k + " 的具名端楼必须与分排相符")
                        break
        rows = groups
    else:
        rows = anchored_rows(reply, specs)
    for a, key, b in (r[i - 1 : i + 2] for r in rows for i in range(1, len(r), 2)):
        for end in (a, b):
            w, d, _ = specs[end]["size"]
            pitch = altitudes[end]
            require(
                min(w, d) >= 9
                and pitch >= 2.8
                and d - 1.16 - ceil(pitch / 0.185) * 0.295 >= 3.2,
                end + " 的端楼进深、层高或楼梯前场不足，核对层数",
            )
        link = links[key]
        n = link["level"]
        require(
            type(n) is int
            and 2 <= n <= min(buildings[a]["levels"], buildings[b]["levels"]),
            key + " 的两端均需具备指定楼层",
        )
        require(
            link["type"] in ("truss", "canopy", "open")
            and link["frame"] in ("steel", "slate", "bronze", "stone")
            and type(link["pitch"]) in (float, int)
            and 1.6 <= link["pitch"] <= 3.8,
            "核对步廊构造、材质和间距",
        )
        length, width, height = specs[key]["size"]
        require(
            3 <= length <= 60
            and 1.8 <= width <= 8
            and (height >= 2.9 or (link["type"] == "open" and height >= 1.5)),
            key + " 的桥长、宽度或净高不足",
        )
        require(
            abs(altitudes[a] - altitudes[b]) * (n - 1) <= length * 0.12,
            "端点高差超过现有跨长可调范围，核对两端楼层及屋顶",
        )
    result = deepcopy(reply)
    result["rows"] = rows
    return result


def anchored_rows(choice, specs):
    """Use unambiguous named anchors, preserving D's order for unnamed pairs."""
    chain = choice["chain"]
    nodes = choice["buildings"]
    graph = {}
    rank = {k: n for n, k in enumerate(chain[::2])}
    for j, k in enumerate(chain[1::2]):
        assumed = chain[2 * j : 2 * j + 3 : 2]
        ends = assumed
        for label in (specs[k]["name"], specs[k].get("detail", "")):
            matches = [key for key in nodes if specs[key]["name"] in label]
            if len(matches) == 2 and len({specs[key]["name"] for key in matches}) == 2:
                ends = sorted(matches, key=lambda key: label.index(specs[key]["name"]))
                break
        a, b = ends
        for end, other in ((a, b), (b, a)):
            graph.setdefault(end, []).append((k, other))
            require(len(graph[end]) <= 2, "同一楼上的跨楼联系不可分叉")
            require(
                nodes[end]["levels"] >= choice["links"][k]["level"],
                "具名端楼缺少连接层",
            )
    order = sorted(graph, key=lambda key: rank.get(key, len(rank)))
    rows = []
    used = set()
    for start in order:
        if start in used or len(graph[start]) != 1:
            continue
        path = [start]
        used.add(start)
        while True:
            step = next(
                ((span, k) for span, k in graph[path[-1]] if k not in used), None
            )
            if not step:
                break
            path.extend(step)
            used.add(step[1])
        rows.append(path)
    require(
        sum(len(line) // 2 for line in rows) == len(choice["links"]),
        "步廊需组成无环的直线段，不支持闭环或重合桥跨",
    )
    return rows


def decide(run, p, text, specs, propose):
    if not (
        applies(run)
        and p["environment"] == "outdoor"
        and not p.get("landscape")
        and not any(p["aisle"])
        and sum("building" in v["features"] for v in specs.values()) >= 2
    ):
        return None

    from wb.urban import hubs

    program = propose(
        run,
        "A",
        "propose",
        '只核对原文是否明确要求楼间高架步行联系。只返回 {"gallery":"说明架空步行连接的连续原文","links":0}。未要求、室内走道、车行桥及地面长廊均取空字符串。links 是明确指定的跨数，未指定为 0。',
        dict(intent=text),
        lambda r: hubs.validate(dict(buildings=[], **r), text),
        alternative=lambda _: None,
    )
    if not program or not program["gallery"]:
        return None

    def skip(exc):
        run.warnings.append("无法确认跨楼连接，保留常规落地布局 · " + str(exc)[:105])
        return None

    def validate(row):
        decision = unpack(row, specs, program, text)
        if decision:
            layout(p, specs, decision)
        return decision

    return propose(
        run,
        "D",
        "propose",
        GUIDE,
        dict(
            intent=text,
            quote=program["gallery"],
            requestedSpans=program["links"],
            bridgeNos=[i for i, k in enumerate(specs, 1) if k.startswith("walkspan_")],
            buildingNos=[
                i
                for i, v in enumerate(specs.values(), 1)
                if "building" in v["features"]
            ],
            inventory=[
                dict(
                    no=i + 1,
                    name=v["name"],
                    sizeM=v["size"],
                    detail=v["detail"],
                    features=v["features"],
                )
                for i, v in enumerate(specs.values())
            ],
        ),
        validate,
        alternative=skip,
    )


def layout(p, specs, choice):
    """Pack the linked row against a shared facade datum, then the secondary row."""
    rows = choice.get("rows", [choice["chain"]])
    chain = [k for line in rows for k in line]
    vertical = choice["axis"] == "y"
    yaw = pi / 2 if vertical else 0
    rest = [k for k in specs if k not in chain]
    sizes = {k: o["size"] for k, o in specs.items()}
    widths = [sum(sizes[k][0] for k in line) for line in rows]
    depths = [max(sizes[k][1] for k in line[::2]) for line in rows]
    width = max(widths)
    back = sum(depths) + 8 * (len(rows) - 1)
    extra = sum(sizes[k][0] + 3 for k in rest) - 3
    depth = max((sizes[k][1] for k in rest), default=0)
    a, b, h = p["size"]
    if vertical:
        a, b = b, a
    small = [
        max(width, extra) + 2,
        back + (depth + 7 if rest else 0) + (5 if p["fixedSite"] else 13),
    ]
    a, b = max(a, small[0]), max(b, small[1])
    front = (b - back + (depth + 7 if rest else 0)) / 2
    positions = {}
    nodes = deepcopy(choice["buildings"])
    bridges = {}
    for k, o in nodes.items():
        o["brief"] = specs[k].get("detail", o["brief"])

    def put(key, x, y, z):
        positions[key] = [[b - y, x, z, yaw] if vertical else [x, y, z, yaw]]

    first = front
    for chain, width, row_depth in zip(rows, widths, depths, strict=True):
        x = (a - width) / 2
        for i, k in enumerate(chain):
            w, d, t = sizes[k]
            if i % 2:
                ends = [chain[i - 1], chain[i + 1]]
                link = choice["links"][k]
                n = link["level"]
                deck = []
                for end, side in zip(ends, ["east", "west"]):
                    o = nodes[end]
                    o.setdefault("ports", {})[side] = n
                    floor = (
                        sizes[end][2] - architecture.roof_caps(sizes[end])[o["roof"]]
                    ) / o["levels"]
                    deck.append((n - 1) * floor + LIP)
                require(
                    abs(deck[0] - deck[1]) <= w * 0.12, "具名端楼高差超出步廊可调范围"
                )
                z = min(deck) - DECK
                put(k, x + w / 2, front + PORT_OFFSET, z)
                bridges[k] = dict(link, ends=ends, deckM=deck, sizeM=sizes[k])
                h = max(h, max(deck) - DECK + t)
            else:
                put(k, x + w / 2, front + d / 2, 0)
            x += w
        front += row_depth + 8
    front = first
    x = (a - extra) / 2
    for k in rest:
        w, d, t = sizes[k]
        put(k, x + w / 2, front - 7 - d / 2, 0)
        x += w + 3
    size = [b, a, h] if vertical else [a, b, h]
    require(not p["fixedSite"] or size == p["size"], "固定场地不足以按原跨度并列布楼")
    require(max(size) <= 1_000_000, "连廊场地超出坐标范围")
    return (
        dict(
            version=VERSION,
            axis=choice["axis"],
            quote=choice["quote"],
            rows=rows,
            buildings=nodes,
            bridges=bridges,
        ),
        dict(p, size=size),
        positions,
    )


def describe(p, decision, summary):
    out = summary(p)
    if not decision:
        return out
    labels = out["description"]
    for i, v in enumerate(p["items"], 1):
        k = v["id"]
        if k in decision["links"]:
            r = decision["links"][k]
            label = f"{i} · {v['name']}"
            labels[label] = labels[label].replace("落地", f"第{r['level']}层架空")
    names = {v["id"]: v["name"] for v in p["items"]}
    labels["跨楼次序"] = (
        ("由南至北" if decision["axis"] == "y" else "由西至东")
        + " · "
        + " / ".join(" → ".join(names[k] for k in row) for row in decision["rows"])
    )
    labels["步廊尺寸"] = (
        "清单 floor 为原型占位，架空实例按楼面放置。尺寸顺序为净跨、桥宽、构造高，坡度另计。"
    )
    return out


def assign(run, network, specs, text, propose):
    """Separate user-specified rooms and objects from generated port details."""
    nodes = network["buildings"]
    owners = {
        k: dict(name=specs[k]["name"], rooms=v["rooms"]) for k, v in nodes.items()
    }

    def check(r):
        fields(r, "inside")
        quotes = r["inside"]
        require(
            isinstance(quotes, dict) and quotes.keys() == owners.keys(),
            "逐栋列出室内原话，无明确要求填空数组",
        )
        for key, words in quotes.items():
            require(
                isinstance(words, list)
                and len(words) <= 16
                and all(
                    isinstance(q, str) and q.strip() and len(q) <= 200 and q in text
                    for q in words
                ),
                key + " 需要用户连续引文",
            )
            require(
                all(any(name in q for q in words) for name in nodes[key]["rooms"]),
                key + " 的原文引语缺少已确认分室",
            )
        return quotes

    quotes = propose(
        run,
        "D",
        "propose",
        "只分配原话明确要求的各栋楼内空间、家具、使用活动、数量及方位，保留楼层与分室限定。返回 inside 对象，用 owners 中每个 id 为键，值为该楼的连续原话短句数组。共同要求逐栋引用，只给有室内要求的楼摘录。跨楼接口、连接楼层、楼名、楼栋数量、建筑方位、外部要求不属室内，无要求交空数组。不要推测家具或附加尺寸。",
        dict(intent=text, owners=owners),
        check,
        alternative=lambda exc: None,
    )
    if quotes is None:
        run.log("link_scope_deferred")
        return
    for key, words in quotes.items():
        nodes[key]["inside"] = words
    run.log("link_scope", quotes=quotes)


def brief(text, key, network):
    b = network["buildings"][key]
    local = (
        b["brief"] + "。本栋指定房名：" + "、".join(b["rooms"])
        if b["brief"]
        else "本栋要求：" + "、".join(b["rooms"])
    )
    if "inside" in b:
        local = "。".join(b["inside"])
    return local, dict(
        districtRooms=b["rooms"],
        districtLevels=b["levels"],
        requireInterior=True,
        skyPorts=b.get("ports", {}),
        skyRoof=b["roof"],
    )


def construct(key, row):
    """Build a framed ramp. Shear in Z keeps the posts vertical."""
    m = Mesh()
    length, width, h = row["sizeM"]
    left, right = row["deckM"]
    frame = row["frame"]
    n = max(2, round(length / row["pitch"]))
    step = (length - 0.24) / n
    covered = row["type"] != "open"

    def box(color, x, y, z, a, b, c):
        m.box(color, (x, y, z + c / 2), (a, b, c))

    box("paving", 0, 0, 0.16, length, width, 0.16)
    # Tie each post pair into the edge beams. Leave the walking surface flush.
    for j in range(n + 1):
        x = -length / 2 + 0.12 + j * step
        box(frame, x, 0, 0.026, 0.16, width - 0.46, 0.134)
        if j < n:
            for side in (-1, 1):
                y = side * (width / 2 - 0.43)
                box("slate", x + step / 2, y, 0.092, step - 0.16, 0.16, 0.068)
                box("opal", x + step / 2, y, 0.057, step * 0.67, 0.085, 0.035)
    for side in (-1, 1):
        y = side * (width / 2 - 0.12)
        box(frame, 0, y, 0, length, 0.22, 0.16)
        box("brass", 0, y, DECK + 1.04, length, 0.095, 0.08)
        box(frame, 0, y, DECK + 0.09, length, 0.075, 0.08)
        if covered:
            box(frame, 0, y, h - 0.33, length, 0.19, 0.17)
        for j in range(n + 1):
            x = -length / 2 + 0.12 + j * step
            box(frame, x, y, DECK, 0.12, 0.14, h - 0.16 - DECK if covered else 1.04)
            if j < n:
                for t in range(1, 6):
                    box(frame, x + t * step / 6, y, DECK + 0.17, 0.032, 0.032, 0.87)
                if row["type"] == "truss":
                    m.beam(
                        frame,
                        [x, y, DECK + 1.12 if j % 2 else h - 0.33],
                        [x + step, y, h - 0.33 if j % 2 else DECK + 1.12],
                        0.10,
                    )
                if covered:
                    box(
                        "opal",
                        x + step / 2,
                        y - side * 0.10,
                        h - 0.34,
                        step * 0.82,
                        0.08,
                        0.08,
                    )
    if covered:
        box("slate", 0, 0, h - 0.16, length, width, 0.16)
        for j in range(n + 1):
            box(
                frame,
                -length / 2 + 0.12 + j * step,
                0,
                h - 0.32,
                0.14,
                width - 0.24,
                0.16,
            )
    slope = (right - left) / length
    for parts in m.blocks.values():
        for v, _, normal in parts:
            v[:, 2] += v[:, 0] * slope + abs(right - left) / 2
            normal[:, 0] -= normal[:, 2] * slope
            normal /= np.linalg.norm(normal, axis=1, keepdims=True)
    pair = m.pack("sky_" + key, "compose")
    return dict(
        version=VERSION,
        design=row,
        evidence=dict(tools=["skywalk"], bays=n, slope=slope),
    ), pair


def doorway(c, side, panel, point, step, z):
    """Replace one side bay with a jamb pair, header and flush sill to the bridge."""
    require(step >= 2.25, "接口开间需至少 2.25 米")
    direction = 1 if side == 1 else -1
    center = PORT_OFFSET - 0.58

    def local(x):
        return direction * (x - c.y)

    mat = c.p["wall"]
    rim = c.p["accent"]
    radius = 0.62
    top = LIP + 2.28
    for a, b in ((0, center - radius), (center + radius, step)):
        panel(
            "jamb",
            mat,
            local((a + b) / 2),
            -0.16,
            z + c.pitch / 2,
            b - a,
            0.32,
            c.pitch,
        )
    panel(
        "wall",
        mat,
        local(center),
        -0.16,
        z + (top + c.pitch) / 2,
        radius * 2,
        0.32,
        c.pitch - top,
    )
    panel(
        "landing",
        c.p["floor"],
        local(center),
        -0.03,
        z + LIP / 2,
        radius * 2,
        0.58,
        LIP,
        0.005,
    )
    for j in (-1, 1):
        panel(
            "trim",
            rim,
            local(center + j * (radius + 0.053)),
            0.073,
            z + top / 2,
            0.106,
            0.146,
            top,
        )
        c.rays.append(
            [
                "door",
                point(local(center + j * 0.27), c.w + 0.3, z + 1.36),
                point(local(center + j * 0.27), c.w - 0.34, z + 1.36),
            ]
        )
    panel("lintel", rim, local(center), 0.073, z + top + 0.08, 1.54, 0.146, 0.16)
    c.counts["door"] += 1
    c.tools.add("door")


def inspect(scene):
    """Measure portal alignment and a central prism on the delivered geometry."""
    from wb.scene import points, world

    design = scene.data["settings"]["parametric"]["design"]
    table = {
        o["kind"][5:]: o for o in scene.data["objects"] if o["kind"].startswith("item_")
    }
    matrices = world(scene.data)
    reports = []
    for k, row in sorted(design["bridges"].items()):
        bridge = table[k]
        ref = bridge["id"]
        inverse = np.linalg.inv(matrices[ref])
        length, width, height = row["sizeM"]
        left, right = row["deckM"]
        slope = (right - left) / length
        datum = DECK + abs(right - left) / 2
        report = dict(
            instance=ref,
            level=row["level"],
            ends=[],
            undersideM=round(float(matrices[ref][2, 3]), 5),
            spanM=length,
            clear=True,
            passageM=[1.0, 2.10],
            type=row["type"],
        )
        for j, key in enumerate(row["ends"]):
            o = table[key]
            arch = o["geometry"].get("architecture")
            side = "east" if not j else "west"
            end = dict(instance=o["id"], side=side)
            report["ends"].append(end)
            if not arch or arch.get("skyPorts", {}).get(side) != row["level"]:
                report["clear"] = False
                continue
            pitch = architecture.validate(arch["plan"], arch["sizeM"])
            x, y, _ = arch["sizeM"]
            landing = [
                (1 if not j else -1) * x / 2,
                PORT_OFFSET - y / 2,
                LIP + (row["level"] - 1) * pitch,
            ]
            a = points(matrices[o["id"]], np.array([landing]))[0]
            b = points(
                matrices[ref],
                np.array(
                    [[(j - 0.5) * length, 0, DECK + row["deckM"][j] - min(left, right)]]
                ),
            )[0]
            error = float(np.linalg.norm(a - b))
            end.update(positionM=list(a), gapM=round(error, 6))
            if error > 0.002:
                report["clear"] = False
        # Test the inclined deck and both level side-wall openings separately.
        for key in [k, *row["ends"]]:
            o = table[key]
            mesh = scene.assets[o["assetRef"]].mesh
            v = points(
                inverse @ matrices[o["id"]],
                np.asarray(mesh["positions"]).reshape(-1, 3),
            )
            v[:, 2] -= datum + (
                v[:, 0] * slope
                if key == k
                else (left if key == row["ends"][0] else right) - (left + right) / 2
            )
            t = v[np.asarray(mesh["indices"]).reshape(-1, 3)]
            lo = [-length / 2 - 0.76, -0.50, 0.02]
            hi = [length / 2 + 0.76, 0.50, 2.12]
            if np.any(((t.max(axis=1) > lo) & (t.min(axis=1) < hi)).all(axis=1)):
                report["clear"] = False
                report.setdefault("intrusions", []).append(o["id"])
        reports.append(report)
    return reports
