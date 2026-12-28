"""User furniture requirements and measured placements. Building-local XY in metres."""

import re
from collections import Counter, defaultdict

from . import occupancy, work_surfaces
from .common import Invalid, fields, require
from .interior_design import SIZES

GUIDE = """只依据原话 intent，独立核对本栋用户明确要求的实物。不可从房间用途或常识推断物品。只返回
{"items":[{"clause":1,"noun":"实物原文","kit":"工具英文键","count":1,"exact":true,"level":1,"room":"","anchor":"any"}],"unsupported":[]}。
clause 是 clauses 中包含该物件的分句编号。noun 逐字摘录实物名，不含数量。禁止把建筑、房间、功能、风格当成家具。
若 kits 含 waitingBench，独立的普通长凳、长椅、条凳用 waitingBench。桌子和长凳同时点名时分别列出，不要把长凳重复标成餐桌或列为不支持。更衣凳、礼拜长椅按专门用途选择。
楼梯、门窗、沿街橱窗属于建筑构造，不列入家具。按 kits 精确区分收银台 checkout、接待台 reception、带咖啡机的吧台 coffeeBar、独立落地灯 floorLamp 和带台灯的书桌 desk。桌椅选 pair、reading、meeting 或 dining，不能因同时要求灯而改成 desk。“几张”“多组”等明确复数按至少两件，count=2 且 exact=false。几张桌椅至少两张桌，每张桌是一组，不能按单桌座位数折算。
每个独立落地的实物一行。washroom 按成套盥洗设施计数，现代版每套自带一套洗手台、淋浴和坐便器。多部件属于同一组时合并成一条，noun 选同句中一个代表部件，count 不累加部件数。若指定不同数量或不同墙面而无法用成套设备表达，须把冲突要求逐字列入 unsupported。手工具、台上物品、在制品不能独立占用一行 items，同属一张工作台时仅返回一行工作台，将附具归入该行。原话有明确数量时 exact=true，至少、若干或未指定数量为 false，count 填组数或下限，默认1。
level 从1起，结合上下文的楼层和房间确定。room 填指明的房间名原文，无指定用空串。anchor 仅限 any、east、west、north、south（靠对应墙）、entrance（建筑总入口旁，首层，room 为空）。
未指定位置填 any。工具不支持、无法表达的相对关系和特殊位置在 unsupported 逐条摘录原文，不能假称已实现。只提到房间名或要求丰富陈设，不代表有点名物件。无要求时两个数组都为空。"""


GUIDE += """ 若点名机械附具可直接在 kit 字段选 gears（机械传动、齿轮或指针表盘的实物展示）、winch（卷筒及手柄）。这些专用工具由工作台承载，每组配一台，非机械展品才用 altar。只要求普通工作台时不填 mount，若另提到机器，与空台分开计数。
原话明确说明工作台上的材料、在制件或手工具时，按 benchProcesses 选择能表达该工序的键，在同一条 kit=workbench 上加 mount 和 detail（逐字引用描述台上物品的原话，可跨分句）。noun 和 count 仍按工作台填写，禁止为台上物品另建工作台、展台或柜子。只说手工工具或画具等类别时，选与本业最相符的 benchProcesses 并将这段原话填入 detail。原文同一批工作台按多种活动分组时，数量按总数记录一次，不要把某一种附具强加给全部工作台，交给房间设计逐台安排。台上方照明由建筑吊灯提供，不要加桌子。不支持的具体器具仍列入 unsupported。"""


DEPTH = """ 若原话要求某个物件或具名空间处在本层前区或后区，在对应的 items 或 spaces 项中另加 band（front 靠主入口的前区、rear 靠后部）。同一分句中并列的物件按实际要求分别填。只对明确指定本层前后分区的项目填写，quote 要包含方位依据。楼层次序不代表本层前后关系，首层、底层、顶层等位置只填 level。禁止推断。不代表靠墙、房间内部相对位置、某件家具之前或之后。不等同于紧挨大门，anchor 仍可为 any。前后分区不列入 unsupported。"""


def band_fields(row):
    if "band" not in row:
        return ""
    require(
        row["band"] in ("front", "rear"), "前后分区 band 仅取 front 或 rear，无要求省略"
    )
    return " band"


def separated(study, level):
    rows = study.get("requirements", []) + study.get("spaces", [])
    return {v.get("band") for v in rows if v["level"] == level} >= {"front", "rear"}


def in_band(room, req):
    if not req.get("band"):
        return True
    _, b, _, e = room["boundsM"]
    return b + e < 0 if req["band"] == "front" else b + e > 0


SPACES = """ 另加 spaces 数组，用户明确要求的本栋各具名房间各一行 {"name":"房名原文","level":1,"separate":true,"quote":"连续原文"}。name 仅摘录房间名词，不带数量、方位或独立等形容词。separate 仅当明确要求独立分室、带门或私密时为 true，quote 包含相关原话。若原话明确说房间在前区或后区，该房间的 spaces 项也必须写 band=front 或 rear，即使没有家具。只列有明确房名的房间，不把整栋、家具、活动、共用区域或推测空间当成房间。未要求返回 []。"""


SPACES += """ 同层明确多间同名房时只报一行，增加 number 字符串逐字摘录表示间数的数字，quote 含该数量。禁止把楼层号、人数、家具数或多种房间总数当作同名房间数。"""
SPACES += """ 修饰语支配一组并列房间时，每项 quote 均摘录含修饰语和完整并列项的同一原文，separate 按整个并列范围判断。出现新修饰语、转折或明确例外时分别判断，不要把同层所有房间都视为同一组。"""


def review_separation(run, task, text, rows):
    """Resolve mixed separation flags without dropping existing or named constraints."""
    if len({r["separate"] for r in rows}) < 2:
        return
    reply = run.ask(
        "A",
        "propose",
        '依据原话独立核对修饰范围。只交 {"extend":[{"index":1,"quote":"完整连续原文"}],"uncertain":[]}。'
        "仅当并列结构中同一个独立分隔要求明确覆盖了 separate 为 false 的其他房间，才在 extend 补上对应序号。"
        "quote 必须覆盖修饰语和完整并列组，禁止把相邻、不同分句、普通并置或例外误作共同要求。仅含糊时把相关原文放入 uncertain 字符串数组，不修改。不需要改动时两个数组均为空。",
        dict(intent=text, rooms=[dict(index=i, **r) for i, r in enumerate(rows, 1)]),
    )
    fields(reply, "extend uncertain")
    updates, uncertain = reply["extend"], reply["uncertain"]
    require(
        isinstance(updates, list)
        and len(updates) <= len(rows)
        and isinstance(uncertain, list)
        and len(uncertain) <= len(rows)
        and all(
            isinstance(q, str) and 0 < len(q) <= 180 and q in text for q in uncertain
        ),
        "分隔范围须有原文依据",
    )
    changes = {}
    for update in updates:
        fields(update, "index quote")
        i, q = update["index"], update["quote"]
        require(
            type(i) is int and 1 <= i <= len(rows) and i not in changes,
            "分隔范围序号无效",
        )
        room = rows[i - 1]
        require(
            not room["separate"]
            and isinstance(q, str)
            and q in text
            and len(q) <= 180
            and room["name"] in q
            and room.get("number", "") in q
            and (not room.get("band") or room["quote"] in q)
            and any(
                r["level"] == room["level"]
                and r["separate"]
                and r["name"] in q
                and r["name"] not in room["name"]
                for r in rows
            ),
            "新增分隔要求须与已确认的同层分室共同引用",
        )
        changes[i] = q
    run.log(
        "separation_review", task=task.id, original=[dict(r) for r in rows], **reply
    )
    for i, q in changes.items():
        rows[i - 1].update(quote=q, separate=True)
    for q in uncertain:
        run.warnings.append("请核对分室修饰范围 · " + q)


def quoted_rooms(text, quote, name, raw):
    # Check digit boundaries in the source, even when the quote clips a digit.
    pattern = re.compile(
        r"(?<![0-9零一二三四五六七八九十百两])"
        + re.escape(raw)
        + r"(?:\s*[间个座处]|\s+(?=[a-zA-Z]))[^，。；,;、]{0,24}?"
        + re.escape(name),
        re.I,
    )
    return any(
        pattern.search(text, span.start(), span.end())
        for span in re.finditer(re.escape(quote), text)
    )


def spaces(rows, text, levels):
    require(isinstance(rows, list) and len(rows) <= 40, "具名空间清单最多40项")
    seen = set()
    for row in rows:
        fields(
            row,
            "level name separate quote"
            + band_fields(row)
            + (" number" if "number" in row else ""),
        )
        name, level, quote = row["name"], row["level"], row["quote"]
        require(
            isinstance(name, str)
            and 0 < len(name.strip()) <= 24
            and isinstance(quote, str)
            and name in quote
            and len(quote) <= 180
            and quote in text
            and type(level) is int
            and 1 <= level <= levels
            and type(row["separate"]) is bool
            and (level, name) not in seen,
            "房名须摘录自需求引文，不可由用途推测，同层同名合为一项",
        )
        seen.add((level, name))
        if "number" in row:
            raw = row["number"]
            require(
                isinstance(raw, str)
                and 1 <= occupancy.count(raw) <= 40
                and quoted_rooms(text, quote, name, raw),
                "同名房间的 number 须逐字摘录 quote 中的间数，未指明多间就省略",
            )
            row["count"] = occupancy.count(raw)
    return rows


def space_checks(subdivision, requirements):
    # One room cannot satisfy two different requests just by combining names.
    checks = []
    for req in requirements:
        key = "level" + str(req["level"])
        if key not in subdivision:
            continue
        matches = [
            r
            for r in subdivision[key]
            if r["name"] == req["name"] and not r.get("entrySlots") and in_band(r, req)
        ]
        valid = [
            r["id"]
            for r in matches
            if not req["separate"] or r.get("opening") == "door"
        ]
        valid = list(dict.fromkeys(valid))
        ok = len(valid) >= req.get("count", 1)
        checks.append(
            dict(
                req,
                location=matches[0]["id"] if matches else None,
                passed=ok,
                **(dict(locations=valid) if "count" in req else {}),
            )
        )
    return checks


def check_room_references(items, rooms):
    """Resolve inconsistent references before using the brief to size rooms."""
    for item in items:
        name = item["room"]
        if not name:
            continue
        floor = [r for r in rooms if r["level"] == item["level"]]
        if any(name == r["name"] for r in floor):
            continue
        candidates = [
            r["name"] for r in floor if r["name"] in name and name in r["quote"]
        ]
        require(
            not candidates,
            f"「{item['noun']}」的 room={name} 与同层 spaces 的 {candidates} 名称不一致。"
            "同一房间使用完全相同的名词，修饰语只保留在 quote。若确实为不同房间请分别列入 spaces。",
        )


def apply_reservations(rows, reserved):
    """Carry over a matched entrance reservation only for an unanchored item."""
    for item in reserved:
        hits = [
            r
            for r in rows
            if r["level"] == 1
            and not r["room"]
            and r["kit"] == item["kit"]
            and r["count"] == item["count"]
            and (r["quote"] in item["quote"] or item["quote"] in r["quote"])
        ]
        if (
            len(hits) == 1
            and hits[0]["anchor"] == "any"
            and hits[0].get("band") != "rear"
        ):
            hits[0]["anchor"] = "entrance"


def resolve_groups(rows):
    """Keep disjoint allocations when the same cited total was also returned."""
    for total in rows[:]:
        if (
            total["kit"] != "workbench"
            or not total["exact"]
            or total.get("mount")
            or total["anchor"] != "any"
            or total.get("singleRow")
        ):
            continue
        group = [
            r
            for r in rows
            if r is not total
            and r.get("detail")
            and r["exact"]
            and all(
                r.get(k) == total.get(k)
                for k in ("level", "room", "kit", "quote", "noun", "band")
            )
        ]
        if (
            len(group) >= 2
            and len({r["detail"] for r in group}) == len(group)
            and sum(r["count"] for r in group) == total["count"]
        ):
            rows.remove(total)


def check_benches(rows):
    """Ask E to distinguish loose tools from additional furniture before sizing."""
    by_location = defaultdict(list)
    for row in rows:
        if row["kit"] == "workbench":
            by_location[
                row["level"], row["room"], row["anchor"], row.get("band")
            ].append(row)
        else:
            require("independent" not in row, "independent 只可用在独立工作台上")
    for group in by_location.values():
        quoted = set()
        for r in group:
            if "detail" in r:
                key = (r["mount"], r["detail"])
                require(
                    key not in quoted,
                    "同一批台面物品重复占用工位。在原工作台条目合并 mount 与 detail，保留工作台数量",
                )
                quoted.add(key)
            if r.pop("independent", False):
                continue
            if (
                len(group) > 1
                and not r["exact"]
                and ("mount" not in r or r["noun"] in r.get("detail", ""))
            ):
                raise Invalid(
                    f"「{r['noun']}」与同一位置的其他工作台可能重复占用工位。当前 noun 为 {[row['noun'] for row in group][:5]}。同一工位只返回一行，删除附具对应的整行。"
                    "台上物品只作为原工作台条目的 mount 和 detail，保留工作台原词与数量。"
                    "从 benchProcesses 选择工序，不支持的器具列入 unsupported。"
                    "若原文确实另需一张未定数量的独立操作台，才在该项填 independent=true。"
                )


def check_ownership(scope, named, items):
    """Reject a sibling's building label read as a room inside this shop."""
    for name in [r["name"] for r in named] + [r["room"] for r in items]:
        if len(name) < 2 or name in scope["owner"] or name in scope["scope"]:
            continue
        require(
            not any(o.endswith(name) for o in scope["others"]),
            f"「{name}」是独立邻栋，不得列入本栋房间。只列本栋内部原话具名空间。",
        )


def check_group_counts(rows):
    """Return ambiguous duplicate unquantified kit requests to E for clarification."""
    seen = {}
    for row in rows:
        if row["exact"] or row["count"] != 1 or row.get("independent"):
            continue
        key = tuple(
            row.get(k)
            for k in (
                "level",
                "room",
                "quote",
                "kit",
                "anchor",
                "band",
                "mount",
                "detail",
                "singleRow",
            )
        )
        if key in seen:
            raise Invalid(
                f"「{seen[key]}」与「{row['noun']}」同句同室同位置，重复申请 {row['kit']}。"
                "如为同一组合的部件，只保留一行；确需多组时合并为一行并按原文填写组数。不能表达的独立物件列入 unsupported。"
            )
        seen[key] = row["noun"]


def extract(
    run,
    propose,
    task,
    text,
    name,
    floors,
    kits,
    *,
    requested_spaces=None,
    street_front=None,
    street_scope=None,
):
    if street_scope and "inside" in street_scope:
        # Narrow only the furniture task. Overall design and final review retain the full request.
        scope = street_scope["inside"]
        require(all(q in text for q in scope), "室内归属引文与场景不一致")
        run.log("interior_scope", task=task.id, owner=name, inside=scope)
        if not scope:
            return [], []
        text = "。".join(scope)
    source, reserved = getattr(run, "entry_reservation", (None, []))
    if source != text:
        reserved = []
    clauses = {
        str(i): s
        for i, s in enumerate(
            (v.strip() for v in re.split(r"[，,。；;！？\n]", text) if v.strip()), 1
        )
    }

    def check(data):
        fields(data, "items unsupported" + (" spaces" if "spaces" in data else ""))
        omitted = data["unsupported"]
        require(
            isinstance(omitted, list)
            and len(omitted) <= 24
            and all(
                isinstance(s, str) and 0 < len(s) <= 200 and s in text for s in omitted
            ),
            "未支持项须逐字摘录",
        )
        rows = data["items"]
        require(isinstance(rows, list) and len(rows) <= 24, "实物最多24项")
        found = []
        for row in rows:
            fields(
                row,
                "clause noun kit count exact level room anchor"
                + (" singleRow" if "singleRow" in row else "")
                + (" mount" if "mount" in row else "")
                + (" detail" if "detail" in row else "")
                + (" independent" if "independent" in row else "")
                + band_fields(row),
            )
            require(type(row.get("singleRow", False)) is bool, "singleRow 只允许布尔值")
            require(
                type(row.get("independent", False)) is bool, "independent 必须为布尔值"
            )
            clause = clauses.get(str(row["clause"]), "")
            noun, room, anchor = row["noun"], row["room"], row["anchor"]
            require(
                isinstance(noun, str) and 0 < len(noun.strip()) <= 48 and noun in text,
                "noun 须为 intent 中逐字出现的实物名称，不得摘录设计说明或楼层用途",
            )
            if noun not in clause and getattr(
                getattr(run, "model", None), "studio_design", False
            ):
                matches = [s for s in clauses.values() if noun in s]
                if (
                    len(matches) == 1
                    and not row.get("band")
                    and not row.get("singleRow")
                ):
                    clause = matches[0]
                    run.log("fixture_reference", noun=noun, clause=clause)
            require(
                noun in clause,
                f"物件「{noun}」不在所选分句，请从 {[i for i, s in clauses.items() if noun in s]} 中选择对应 clause",
            )
            require(
                isinstance(room, str) and len(room) <= 32 and room in text,
                f"物件「{noun}」的 room 必须逐字摘录 intent 中的房间名，不能复制 floors 中补充的用途。用户未指定则填空串",
            )
            if row["kit"] in ("gears", "winch"):
                require(
                    row.get("mount", row["kit"]) == row["kit"], "台面附具类型不一致"
                )
                row = dict(row, mount=row["kit"], kit="workbench")
            if (
                "waitingBench" in kits
                and row["kit"] in ("dining", "meeting", "pair", "reading")
                and re.fullmatch(
                    r"(?:木制|木质|木)?(?:长椅|条凳|长凳)|(?:wooden )?bench(?:es)?",
                    noun,
                    re.I,
                )
            ):
                row = dict(row, kit="waitingBench")
            require(
                isinstance(row["kit"], str) and row["kit"] in kits,
                f"物件「{noun}」请从 kits 选择工具键，不支持的物件改填 unsupported",
            )
            require(
                type(row["count"]) is int
                and 1 <= row["count"] <= 200
                and type(row["exact"]) is bool
                and type(row["level"]) is int
                and 1 <= row["level"] <= len(floors)
                and anchor in ("entrance", "any", "east", "west", "north", "south"),
                f"物件「{noun}」按 floors 确定 level（整数 1 至 {len(floors)}），核对 anchor、整数 count 与 exact 布尔值",
            )
            if anchor == "entrance":
                row.update(level=1, room="")
            # A space can imply a service capacity without naming a piece of furniture.
            # Reject the inference locally without losing valid items from the same reply.
            if re.search(
                r"(?:室|区|房|车间|厅|讲堂|仓库|workshop|room|hall|area)$", noun, re.I
            ) and (noun == room or not room):
                if run is not None and hasattr(run, "log"):
                    run.log("space_not_fixture", noun=noun, level=row["level"])
                continue
            if "mount" in row:
                require(
                    row["kit"] == "workbench"
                    and row["mount"] in ("gears", "winch", *work_surfaces.PROCESSES),
                    "附具只用于 workbench，选 gears、winch 或 benchProcesses 中的键",
                )
            if row.get("mount") in work_surfaces.PROCESSES or "detail" in row:
                detail = row.get("detail")
                require(
                    row.get("mount") in work_surfaces.PROCESSES
                    and isinstance(detail, str)
                    and 0 < len(detail.strip()) <= 200
                    and detail in text,
                    "手工工序须用 mount 选 benchProcesses 中的键，detail 逐字引用台上物品原文",
                )
            if noun == room:
                row["room"] = ""
            row.pop("clause")
            if dict(row, quote=clause) not in found:
                found.append(dict(row, quote=clause))
        if getattr(getattr(run, "model", None), "floor_review", False):
            check_group_counts(found)
        suites = [
            (r["level"], r["room"], r["quote"]) for r in found if r["kit"] == "washroom"
        ]
        require(
            len(set(suites)) == len(suites),
            "同一句同一房间内 washroom 的内含设施合为一项，按成套数量计数。无法同时满足的单项数量或方位请摘录到 unsupported",
        )
        if getattr(getattr(run, "model", None), "studio_design", False):
            resolve_groups(found)
        check_benches(found)
        apply_reservations(found, reserved)
        if requested_spaces is not None:
            named = spaces(data.get("spaces", []), text, len(floors))
            if street_scope:
                check_ownership(street_scope, named, found)
            check_room_references(found, named)
            requested_spaces[:] = named
        return found, omitted

    def incomplete(exc):
        run.log("furniture_brief_incomplete", task=task.id, reason=str(exc)[:180])
        return [], ["未取得可核对的实物清单，请检查室内陈设"]

    return propose(
        run,
        "E",
        "delegate",
        GUIDE.replace(
            "无法表达的相对关系和特殊位置", "无法表达的特殊位置（垂直叠放等）"
        )
        + " 同类多件明确要求并排成一行或一列时在对应物件增加 singleRow=true，同时保留靠墙方位。不要把同行列为 unsupported。其余不加。 同室两件不同工具间的相邻、分离、并排、对齐、面向、正前方由后续专人复核，均列入 items，anchor 按实际墙面要求或 any，禁止写入 unsupported。楼层一直沿用至出现新楼层。房间本身和活动人数、座位数、并行组数由其他任务负责，不能作为家具 noun 或 count。noun 不可和 room 相同。未明确所在房间的柜台等只填 noun，room 为空。"
        + " doorReservations 是先前入口试排时抽取的原话与件数，同一批实物保持 anchor=entrance。若明确要求入口两边分别设置，应分别标记 entrance；不要把入口关系写入 unsupported。"
        + DEPTH
        + (
            " streetFront 是外立面工序。沿街橱窗、雨篷、招牌、外窗、门套等外侧建筑构造不得列入室内物件或 unsupported。明确点名的室内陈列柜、展柜才用 altar，不能因临街面已有陈列忽略室内柜。"
            if street_front
            else ""
        )
        + (SPACES if requested_spaces is not None else "")
        + (
            " streetScope 列出本栋与邻栋的边界，仅处理 owner 楼内的原话要求。others 的楼名、设备及内部要求不属于本栋，楼名本身不是楼内房名。scope 用于辨认归属，不得从中补造原话引文。共同要求仍适用。只返回 items、unsupported、spaces 三个字段，不提交 streetScope 或推理。"
            if street_scope
            else ""
        )
        if getattr(getattr(run, "model", None), "room_relations", False)
        else GUIDE,
        dict(
            intent=text,
            doorReservations=reserved,
            **({"streetScope": street_scope} if street_scope else {}),
            toolingRule="台上工具或在制品与台位可以在原文相邻分句。若用途明确并有适合的 benchProcesses，原工作台一行填写 mount 与 detail，detail 引用工具原词，不重复列入 unsupported。只在确实不能表达时列入缺项。",
            benchProcesses=work_surfaces.PROCESSES,
            streetFront=street_front or {},
            building=name,
            clauses=clauses,
            floors=floors,
            kits={**kits, "gears": "传动及表盘展示工位", "winch": "卷扬及手柄工位"}
            if "workbench" in kits and isinstance(kits, dict)
            else kits,
        ),
        check,
        task,
        alternative=incomplete,
    )


def entrance(study, bounds):
    """Reserve a strip beside the main door, leaving the original gallery behind."""
    a, b, d, e = bounds
    slots = []
    mounts = []
    standing = False
    free = {-1: -a - 1.55, 1: d - 1.55}
    depth = 0
    needs = [r for r in study.get("requirements", []) if r.get("anchor") == "entrance"]
    # The stair-side bay can be narrower. Give the wider kit first choice.
    for row in sorted(needs, key=lambda r: -SIZES[r["kit"]][0]):
        kind = row["kit"]
        width, h = SIZES[kind]
        if e - b - h - 0.30 < 4.8:
            # In shallow halls keep the same cross passage behind a standing
            # counter. The original front strip has to be a full 1.65 m.
            from .interior_design import SMALL

            if kind != "reception" or e - b < 3.80:
                continue
            width, h = SMALL[kind]
            standing = True
        for _ in range(min(2, row["count"])):
            if not free or width > max(free.values()):
                break
            side = max(free, key=free.get)
            x = side * (1.55 + width / 2)
            slots.append([kind, x, b - 1.41 + h / 2, 2])
            if kind == "workbench":
                mounts.append(row.get("mount", "none"))
            del free[side]
            depth = max(depth, h + 0.30)
    if not slots:
        return bounds, None
    kinds = Counter(s[0] for s in slots)
    return [a, round(b + depth, 6), d, e], dict(
        id="level1/entry",
        name="入口两侧",
        boundsM=[a, b - 1.65, d, b - 1.65 + depth],
        opening="open",
        color="walnut",
        fixture=slots[0][0],
        suite=list(kinds)[1:],
        quantities=list(kinds.values()),
        northDoor=False,
        arrangement="perimeter",
        entrySlots=slots,
        **(dict(equipment=mounts) if any(m != "none" for m in mounts) else {}),
        **(dict(standingCounter=True) if standing else {}),
        technology=study["technology"],
    )


def omit_reserved_rooms(spec, entry, study, text):
    """Omit only optional rooms whose entire inventory is already at the door."""
    if not entry or not isinstance(spec, dict):
        return spec
    rows = study.get("requirements", [])
    reserved = Counter(k for k, *_ in entry["entrySlots"])
    exclusive = {
        r["kit"]
        for r in rows
        if r.get("anchor") == "entrance"
        and r.get("exact")
        and reserved[r["kit"]] >= r["count"]
    }
    exclusive.difference_update(r["kit"] for r in rows if r.get("anchor") != "entrance")
    protected = [s["name"] for s in study.get("spaces", [])]
    protected += [r["room"] for r in rows + study.get("capacity", []) if r.get("room")]

    def redundant(room):
        return (
            isinstance(room, list)
            and len(room) >= 5
            and isinstance(room[0], str)
            and room[0] not in text
            and not any(name in room[0] for name in protected)
            and isinstance(room[4], list)
            and room[4]
            and all(isinstance(k, str) and k in exclusive for k in room[4])
        )

    if not exclusive or any(
        not isinstance(spec.get(k), list) for k in ("north", "south")
    ):
        return spec
    sides = {
        side: [r for r in spec[side] if not redundant(r)] for side in ("north", "south")
    }
    return dict(spec, **sides) if sides["north"] else spec


def entry_duplicates(study, rooms, level):
    """Report proposed duplicates without discarding a separate room request."""
    needs = study.get("requirements", [])
    reserved = {
        r["kit"] for r in needs if r.get("anchor") == "entrance" and r.get("exact")
    }
    if not reserved:
        return {}
    excess = Counter()
    for room in rooms:
        if "entrySlots" in room:
            continue
        for kind, amount in zip([room["fixture"], *room["suite"]], room["quantities"]):
            if kind in reserved:
                excess[kind] += amount
    for r in needs:
        if (
            r.get("level") == level
            and r.get("anchor") != "entrance"
            and r.get("kit") in excess
        ):
            excess[r["kit"]] -= r["count"]
    return +excess


def assign(rooms, rows, level):
    """Reserve requested groups first. Keep independent uses of a kit in other rooms."""
    scoped = [v for v in rows if "anchor" in v]
    exclusive = {r["kit"] for r in scoped if r["exact"] and r["anchor"] == "entrance"}
    wants = defaultdict(list)
    for r in scoped:
        if r["level"] != level or r["anchor"] == "entrance":
            continue
        candidates = [room for room in rooms if r["room"] in room["name"]]
        if candidates:
            target = max(
                candidates,
                key=lambda x: (
                    in_band(x, r),
                    x["name"] == r["room"],
                    r["kit"] in [x["fixture"], *x["suite"]],
                    sum(
                        v
                        for k, v in zip([x["fixture"], *x["suite"]], x["quantities"])
                        if k == r["kit"]
                    )
                    if r["kit"] == "workbench"
                    else 0,
                ),
            )
            wants[target["id"]].append(r)
    for room in rooms:
        needed = wants[room["id"]]
        if not needed and not exclusive:
            continue
        current = Counter()
        for k, n in zip([room["fixture"], *room["suite"]], room["quantities"]):
            if k not in exclusive:
                current[k] += n
        counts = Counter()
        anchors = []
        mounts = []
        for r in needed:
            counts[r["kit"]] += r["count"]
            anchors.extend([[r["kit"], r["anchor"]]] * min(16, r["count"]))
            if r["kit"] == "workbench":
                mounts.extend([r.get("mount")] * min(16, r["count"]))
        locked = {r["kit"] for r in needed if r["exact"]}
        for k, n in current.items():
            if k not in locked:
                counts[k] = max(counts[k], n)
        if not counts:
            # Preserve a usable draft when the designer specified nothing else.
            continue
        if len(counts) > 4 or sum(counts.values()) > 16:
            continue
        room.update(
            fixture=next(iter(counts)),
            suite=list(counts)[1:],
            quantities=list(counts.values()),
        )
        if any(mounts):
            old = room.get("equipment", "none")
            slots = counts["workbench"]
            prev = old if isinstance(old, list) else [old] * slots
            room["equipment"] = [
                (mounts[i] if i < len(mounts) else None)
                or (prev[i] if i < len(prev) and prev[i] not in mounts else "none")
                for i in range(slots)
            ]
        if anchors:
            room["anchors"] = anchors
        for r in needed:
            if r.get("singleRow") and r["count"] > 1:
                room.setdefault("singleRow", []).append(r["kit"])


def units(c):
    """Recompute group bounds from built components including local overrides."""
    for level, rooms in c.subdivision.items():
        for room in rooms:
            groups = defaultdict(list)
            for i in c.room_parts.get(room["id"], ()):
                # Older recipes may index a furniture support under structural
                # guards. It remains an obstacle but is not an addressable room group.
                suffix = c.index.paths[i].removeprefix(room["id"] + "/")
                if suffix == c.index.paths[i]:
                    continue
                key = suffix.split("/")[0]
                groups[key].append(c.cells[i])
            a, b, d, e = room["boundsM"]
            for key, parts in groups.items():
                x, y = [min(v[j] - v[j + 3] / 2 for v in parts) for j in (3, 4)]
                u, v = [max(t[j] + t[j + 3] / 2 for t in parts) for j in (3, 4)]
                kind = key.rstrip("0123456789")
                if kind == "extra":
                    kind = c.index.nodes[room["id"] + "/" + key]["kind"]
                    if kind == "rack":
                        kind = "archive"
                tools = {v[1].removesuffix("Side") for v in parts}
                mechanism = (
                    "gears"
                    if {"dial", "cog"} <= tools
                    else "winch"
                    if {"roller", "flange"} <= tools
                    else work_surfaces.measured(tools, parts)
                )
                yield dict(
                    **(dict(mount=mechanism) if mechanism else {}),
                    path=room["id"] + "/" + key,
                    kit=kind,
                    level=int(level[5:]),
                    room=room["name"],
                    centerM=[(x + u) / 2, (y + v) / 2],
                    gaps=dict(west=x - a, east=d - u, north=e - v, south=y - b),
                    entrance=level == "level1"
                    and "entrySlots" in room
                    and y + c.y <= 0.55
                    and 1.45 <= min(abs(x), abs(u)) <= 2
                    and x * u > 0,
                )


def in_line(items):
    """Measure a single axis-aligned row of actual furniture in the same room."""
    if len(items) < 2 or len({v["path"].rsplit("/", 1)[0] for v in items}) > 1:
        return False
    return any(
        max(axis) - min(axis) <= 0.08 for axis in zip(*(v["centerM"] for v in items))
    )


def measure(c, rows):
    """Match one physical group at most once, most specific requirements first."""
    rows = [r for r in rows if "anchor" in r]
    actual = list(units(c)) if rows else []
    used = set()
    checks = []
    for r in sorted(
        rows,
        key=lambda row: ("mount" not in row, row["anchor"] == "any", not row["room"]),
    ):
        kind, anchor = r["kit"], r["anchor"]
        all_units = [
            v
            for v in actual
            if v["kit"] == kind and (not r.get("mount") or r["mount"] == v.get("mount"))
        ]
        in_scope = [
            v for v in all_units if v["level"] == r["level"] and r["room"] in v["room"]
        ]
        matches = [
            v["path"]
            for v in in_scope
            if v["path"] not in used
            and (
                not r.get("band")
                or (
                    v["centerM"][1] < 0 if r["band"] == "front" else v["centerM"][1] > 0
                )
            )
            and (
                anchor == "any"
                or (anchor == "entrance" and v["entrance"])
                or v["gaps"].get(anchor, 99) <= 0.4
            )
        ]
        hits = matches[: r["count"]]
        used.update(hits)
        limit = sum(
            t["count"]
            for t in rows
            if t["kit"] == kind
            and (not r.get("mount") or t.get("mount") == r["mount"])
            and (
                anchor == "entrance"
                or t["level"] == r["level"]
                and t["room"] == r["room"]
            )
        )
        count = len(all_units if anchor == "entrance" else in_scope)
        aligned = not r.get("singleRow") or in_line(
            [v for v in in_scope if v["path"] in hits]
        )
        checks.append(
            dict(
                **(dict(rowAligned=aligned) if r.get("singleRow") else {}),
                quote=r["quote"],
                **(dict(detail=r["detail"]) if "detail" in r else {}),
                **(
                    dict(
                        band=r["band"],
                        centersYM=[
                            round(v["centerM"][1], 3)
                            for v in in_scope
                            if v["path"] in hits
                        ],
                    )
                    if r.get("band")
                    else {}
                ),
                **(dict(mount=r["mount"]) if r.get("mount") else {}),
                kit=kind,
                level=r["level"],
                room=r["room"],
                anchor=anchor,
                count=r["count"],
                matched=hits,
                total=len(all_units),
                excess=max(0, count - limit) if r["exact"] else 0,
                passed=aligned
                and len(hits) == r["count"]
                and (not r["exact"] or count <= limit),
            )
        )
    return checks


def verified_section(note, facts):
    """Resolve only unconstrained structural nouns against the bound mesh."""
    if not facts:
        return False
    if re.fullmatch(r"(?:通高|贯通|挑空|中央)?中庭", note):
        return bool(facts.get("atrium"))
    if not re.fullmatch(
        r"(?:上下行|上行和下行|双向|成对)?(?:自动扶梯|扶梯|滚梯)", note
    ):
        return False
    pairs = facts.get("upDown", {})
    count = len(facts["levels"])
    return count >= 2 and all(
        min(pairs.get(f"{i}F-{i + 1}F", [0, 0])) > 0 for i in range(1, count)
    )


def report(c, recipe, run, *, asset=None):
    relations = []
    if any(r.get("relations") for rows in c.subdivision.values() for r in rows):
        from .room_relations import audit

        relations = audit(c, units(c))
        recipe["evidence"]["relationChecks"] = relations
        for link in relations:
            if link["quote"] and not link["passed"]:
                run.warnings.append("未满足室内关系 · " + link["quote"])
    study = recipe.get("interiorStudy", {})
    if study.get("spaces"):
        checks = space_checks(c.subdivision, study["spaces"])
        recipe["evidence"]["spaceChecks"] = checks
        for row in checks:
            if not row["passed"]:
                run.warnings.append(
                    f"第{row['level']}层具名空间缺失或分隔不符 · {row['quote']}"
                )
    if study.get("capacity"):
        from .occupancy import audit

        capacity = audit(c, study["capacity"], list(units(c)))
        recipe["evidence"]["capacityChecks"] = capacity
        for row in capacity:
            if (
                not row["passed"]
                and row.get("rowAligned") is False
                and row["actual"] >= row["amount"]
            ):
                run.warnings.append("未排成单行 · " + row["quote"])
            elif not row["passed"]:
                run.warnings.append(
                    f"同时使用容量不足 · {row['quote']} · 实际 {row['actual']}/{row['amount']}"
                )
    checks = measure(c, study.get("requirements", []))
    if checks:
        recipe["evidence"]["furnitureChecks"] = checks
    for row in checks:
        if row.get("rowAligned") is False and len(row["matched"]) == row["count"]:
            run.warnings.append("未排成单行 · " + row["quote"])
        elif not row["passed"]:
            run.warnings.append(
                f"原要求「{row['quote']}」位置或数量有偏差，符合 {len(row['matched'])}/{row['count']} 组，全栋同类 {row['total']} 组"
            )
    notes = dict.fromkeys(
        [*study.get("unsupported", []), *study.get("relationUnsupported", [])]
    )
    facts = None
    if notes and asset and c.landmark_massing:
        from .section_proof import asset_proof

        facts = asset_proof(asset)
    for note in notes:
        if verified_section(note, facts):
            run.log("section_requirement_verified", quote=note, mesh=facts["mesh"])
            continue
        matched = [r for r in checks if r["quote"] == note]
        wall_only = (
            note in study.get("relationUnsupported", [])
            and note not in study.get("unsupported", [])
            and len(matched) == 1
            and (
                matched[0]["anchor"] in ("east", "west", "north", "south")
                or (
                    matched[0].get("rowAligned")
                    and not re.search(
                        r"邻|隔|对面|面对|旁|距离|米|靠近|adjacent|opposite|apart|near|beside",
                        note,
                        re.I,
                    )
                )
            )
            and matched[0]["passed"]
            and all(
                v["passed"]
                for v in recipe["evidence"].get("spaceChecks", [])
                if v["quote"] == note
            )
        )
        if wall_only or any(r["quote"] == note and r["passed"] for r in relations):
            continue
        run.warnings.append("未能核对室内要求 · " + note)
