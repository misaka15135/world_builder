"""Simultaneous indoor activities. WIR-C2 evidence is derived from actual furniture."""

import math
import re
from collections import Counter

from .common import fields, require

# Number of independently usable places in one delivered group.
PLACES = dict(
    desk=1,
    screen=1,
    workbench=1,
    lab=1,
    pair=2,
    meeting=4,
    dining=4,
    reading=6,
    bed=1,
    audienceRow=4,
    audienceBank=8,
    billiardTable=2,
    boothDining=4,
    pew=3,
    waitingBench=3,
    changingBench=3,
    examBed=1,
    rinseStation=2,
)
GUIDE = """单独从 intent 识别本栋要求同时服务的人数、座位数、独立工位或并行活动组数，只返回 {"needs":[{"quote":"连续原文","number":"原文中的数字","unit":"people","level":1,"room":"原文房名","kit":"工具键"}]}。
原文没有明确服务量就返回空数组。楼层、房间、家具数量、形状、时代、尺寸不能当服务量。不自行假设人数。楼层取实际正整数，room 有房名时逐字摘录房间名，不加数字和楼层，无房名用空串。number 必须为原文中表示服务量的完整阿拉伯或中文数字字符串。
unit 选 people 表示同时使用的人数或座位数，stations 表示需要独立使用的组数或工作位数。每一场独立桌面活动占一组设施，不要把组数乘以参与人数。根据用途选最合适的 kit，优先双人对坐的独立小桌、个人手工操作台或符合活动的多座成套家具，不得用书桌数代替人数。每项仅填一个主工具。仅提及物件不构成服务量，重复描述合为一项。"""


def count(raw):
    if raw.isdecimal() and len(raw) <= 3:
        return int(raw)
    raw = raw.replace("两", "二")
    digits = "零一二三四五六七八九"
    if raw == "二百":
        return 200
    if raw.startswith("一百"):
        tail = raw[2:]
        if not tail:
            return 100
        if re.fullmatch("零[一二三四五六七八九]", tail):
            return 100 + digits.index(tail[1])
        if re.fullmatch("[一二三四五六七八九]十[一二三四五六七八九]?", tail):
            return 100 + count(tail)
        return 0
    if not re.fullmatch(
        "[一二三四五六七八九]?十[一二三四五六七八九]?|[一二三四五六七八九]", raw
    ):
        return 0
    if "十" not in raw:
        return digits.index(raw)
    left, right = raw.split("十")
    return 10 * (digits.index(left) if left else 1) + (
        digits.index(right) if right else 0
    )


def quoted_number(text, quote, number):
    # A quote may itself have clipped a digit or a unit from the source.
    digits = "0-9零一二三四五六七八九十百两"
    pattern = re.compile(
        rf"(?<![{digits}]){re.escape(number)}(?![{digits}]|\s*(?:层|楼|米|间|平方米|栋|年|世纪|张|把|套|件|盆|株|棵|盏|扇|幅|块|台(?!位)))"
    )
    return any(
        match and match.end() <= span.end()
        for span in re.finditer(re.escape(quote), text)
        for match in [pattern.search(text, span.start())]
    )


def parse(reply, text, levels, kits):
    fields(reply, "needs")
    rows = reply["needs"]
    require(
        isinstance(rows, list) and len(rows) <= 12, "容量需求必须为数组且至多十二项"
    )
    result = []
    seen = set()
    for r in rows:
        fields(
            r,
            "quote number unit level room kit"
            + (" singleRow" if "singleRow" in r else ""),
        )
        require(type(r.get("singleRow", False)) is bool, "singleRow 必须是布尔值")
        q, n, unit, level, room, k = (
            r[f] for f in ("quote", "number", "unit", "level", "room", "kit")
        )
        require(
            isinstance(room, str) and room in text,
            "room 必须逐字出现于 intent，不能从楼层方案补写房名，无准确原文填空串",
        )
        require(
            isinstance(q, str) and q in text,
            "quote 必须是 intent 中连续的原文，保留数字和单位，不得改写",
        )
        require(
            isinstance(n, str) and quoted_number(text, q, n),
            "number 须逐字出自 quote 和 numberOptions。尺寸、楼层及家具件数由其他任务核对，从 needs 删除这些项。没有明确人数、座位或独立工位数量时返回空数组",
        )
        require(
            0 < len(q) <= 160
            and 1 <= count(n) <= 200
            and unit in ("people", "stations")
            and type(level) is int
            and 1 <= level <= levels
            and len(room) <= 36
            and isinstance(k, str)
            and k in kits
            and k in PLACES,
            "按原文给出连续引文、完整数字、房间及楼层，工具须有确定容量",
        )
        require((level, room, k, unit) not in seen, "同室相同设施容量请合为一项")
        seen.add((level, room, k, unit))
        amount = count(n)
        result.append(
            dict(
                r,
                amount=amount,
                groups=math.ceil(amount / PLACES[k]) if unit == "people" else amount,
            )
        )
    return shared_tables(result)


def shared_tables(rows):
    """When two numbers describe the same tables, bind seats and groups once."""
    table_kits = {"pair", "meeting", "dining", "reading", "boothDining"}
    remaining = list(rows)
    for people in rows:
        if people["unit"] != "people" or people["kit"] not in table_kits:
            continue
        matches = [
            r
            for r in remaining
            if r["unit"] == "stations"
            and r["kit"] in table_kits
            and r["room"] == people["room"]
            and r["level"] == people["level"]
            and (r["quote"] in people["quote"] or people["quote"] in r["quote"])
            and r["amount"] >= people["groups"]
        ]
        if len(matches) == 1:
            groups = matches[0]
            remaining.remove(groups)
            people.update(
                groups=groups["amount"],
                tableCount=groups["amount"],
                tableQuote=groups["quote"],
            )
    require(
        len({(r["level"], r["room"], r["kit"]) for r in remaining}) == len(remaining),
        "同室相同设施的容量与组数无法同时满足，请核对整组人数和每桌人数",
    )
    return remaining


def extract(run, propose, task, text, name, floors, kits):
    # Do not ask the reviewer to interpret counts the validator must reject.
    numbers = [
        n
        for n in re.findall(r"[0-9零一二三四五六七八九十百两]+", text)
        if count(n) and quoted_number(text, text, n)
    ]
    if not numbers:
        return []
    seats = {k: dict(use=kits[k], places=n) for k, n in PLACES.items() if k in kits}

    def fallback(exc):
        run.log("occupancy_incomplete", reason=str(exc)[:160])
        run.warnings.append("未能独立核对本栋的服务人数或工位要求")
        return []

    return propose(
        run,
        "E",
        "delegate",
        GUIDE
        + " 影厅与剧院同时容纳超过60人时优先使用八连座 audienceBank，较小厅优先用四连座 audienceRow。四人餐饮卡座用 boothDining。双人对局台球桌用 billiardTable。"
        + " 若原话明确要求多个工位并排成单行，在对应项添加 singleRow=true，quote 包含排列原话。其余不加。"
        + " 同一活动既规定人数又规定分桌组数时，提交两项，分别用 people 和 stations，二者使用相同的完整引文、房间、楼层和能满足每桌人数的同一个工具。禁止将分桌数另算成额外的小桌。"
        + " number 必须逐字取自 numberOptions，严禁改写。room 只从 intent 摘录，不能照抄规划的楼层用途，未给房名用空串。",
        dict(
            intent=text, building=name, floors=floors, kits=seats, numberOptions=numbers
        ),
        lambda reply: parse(reply, text, len(floors), kits),
        task,
        alternative=fallback,
    )


def reserve(rooms, study, level):
    """Keep existing named furniture and explicit counts. Never add users twice."""
    assigned = set()
    for req in sorted(study.get("capacity", []), key=lambda v: not v["room"]):
        if req["level"] != level:
            continue
        k = req["kit"]
        candidates = [
            r
            for r in rooms
            if req["room"] in r["name"] and (r["id"], k) not in assigned
        ]
        if not candidates:
            # A failed room binding must not discard all built floors. Audit reports zero.
            continue
        room = max(
            candidates,
            key=lambda r: (
                r["name"] == req["room"],
                k in [r["fixture"], *r["suite"]],
                r["fixture"] == k,
            ),
        )
        assigned.add((room["id"], k))
        room.setdefault("capacity", []).append(req)
        if room.get("anchors"):
            room["capacityFirst"] = True
        kinds = [room["fixture"], *room["suite"]]
        counts = dict(zip(kinds, room["quantities"]))
        if any(
            r["kit"] == k
            and r["level"] == level
            and r.get("exact")
            and r.get("room", "") in room["name"]
            for r in study.get("requirements", [])
        ):
            continue
        if len(kinds) >= 4 and k not in counts:
            continue
        max_groups = 16 - sum(n for name, n in counts.items() if name != k)
        if max_groups <= 0:
            continue
        counts[k] = min(
            max_groups,
            req["groups"]
            if req.get("tableCount")
            else max(req["groups"], counts.get(k, 0)),
        )
        order = [k] + [v for v in counts if v != k]
        room.update(fixture=k, suite=order[1:], quantities=[counts[v] for v in order])


def audit(c, needs, units):
    """Count actual seats or work surfaces; never pool spare places from unrelated rooms."""
    checks = []
    used = set()
    capacities = {}
    for u in units:
        k = u["kit"]
        if k not in PLACES:
            continue
        parts = [c.cells[i] for i in c.index.members(u["path"])]
        components = Counter(part[1] for part in parts)
        if k in ("pew", "waitingBench", "changingBench"):
            # The nominal three places require actual uninterrupted seating width.
            width = max(
                (max(p[6:8]) for p in parts if p[1] in ("seat", "seatRail")), default=0
            )
            seats = int(width / 0.60)
        elif k in ("audienceRow", "audienceBank"):
            seats = min(components["seat"], components["seatBack"])
        elif k == "billiardTable":
            if not components["tableFelt"] or components["pocket"] != 6:
                continue
            seats = min(components["cueTip"], components["cueShaft"])
        elif k == "rinseStation":
            seats = min(components["basin"], components["tap"])
        elif k == "examBed":
            seats = int(components["frame"] and components["seatPad"] >= 2)
        else:
            seats = (
                components["seat"]
                if k
                in (
                    "desk",
                    "screen",
                    "pair",
                    "meeting",
                    "reading",
                    "dining",
                    "boothDining",
                )
                else 1
            )
            if not components["bed" if k == "bed" else "top"]:
                continue
        capacities[u["path"]] = min(seats, PLACES[k])
    for req in sorted(needs, key=lambda r: not r["room"]):
        groups = {}
        for u in units:
            key = u["path"]
            if (
                key in used
                or u["kit"] != req["kit"]
                or u["level"] != req["level"]
                or req["room"] not in u["room"]
            ):
                continue
            if capacities.get(key) and (
                req["unit"] == "people" or capacities[key] == PLACES[req["kit"]]
            ):
                groups.setdefault(key.rsplit("/", 1)[0], {})[key] = (
                    capacities[key] if req["unit"] == "people" else 1
                )
        room = max(groups, key=lambda k: sum(groups[k].values()), default="")
        matched = groups.get(room, {})
        used.update(matched)
        actual = sum(matched.values())
        aligned = True
        if req.get("singleRow") and req["groups"] > 1:
            from .furniture_brief import in_line

            aligned = in_line([v for v in units if v["path"] in matched])
        checks.append(
            dict(
                req,
                **(dict(rowAligned=aligned) if req.get("singleRow") else {}),
                location=room,
                actual=actual,
                matched=list(matched),
                passed=aligned
                and actual >= req["amount"]
                and len(matched) == req.get("tableCount", len(matched)),
            )
        )
    return checks
