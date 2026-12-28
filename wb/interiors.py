"""Interior-2. Functional floor programmes and room layouts in local ENU metres."""

import re
from collections import Counter

from . import (
    frontage,
    furniture_brief,
    interior_plan,
    landmark_layout,
    landmark_section,
    occupancy,
    seating,
    venue,
    venue_fixtures,
    venue_layout,
    work_surfaces,
)
from . import interior_design as space_design
from .common import Invalid, canonical, digest, fields, number, require, uid
from .finish_brief import contrasting
from .parametric.kit import COLORS, FINISH_NAMES

VERSION = "Interior-2"
THEMES = ("hall", "council", "banquet", "library", "bedroom")
KITS = {
    "desk": "办公书桌与台灯",
    "archive": "藏书架",
    "bed": "寝具与床头柜",
    "altar": "普通小型展品与展台，无法体现机械细节",
    "lounge": "沙发茶几",
    "dining": "餐桌餐椅",
    "meeting": "会议桌椅",
    "lab": "实验台仪器",
    "reception": "接待柜台",
    "screen": "电子显示终端，仅限现代设备",
    "garden": "室内种植池",
    "fitness": "健身器材",
    "kitchen": "带灶具的备餐台，仅限烹饪",
    "locker": "储物柜，仅收纳，不表示其他设施",
    "stage": "演讲台",
    "reading": "六座共用长桌与读写席",
    "divider": "落地屏风、视线隔断",
    "pair": "独立双人对坐小桌，适合一对一交流和桌面活动",
    "workbench": "手工或机械操作台，可装在制件与工具或机械附具，带置物层和抽屉，无厨具或电子设备",
    "washroom": "独立盥洗间组合，现代含洗手台、坐便器和淋浴位，传统为盆架、水壶和木浴桶，须留门保证私密",
    "checkout": "收银台，带收银终端和键盘",
    "coffeeBar": "咖啡吧台，带双头咖啡机和杯具",
    "floorLamp": "独立落地灯，带灯杆和灯罩",
    **venue_fixtures.KITS,
}


MOUNTS = (
    "none",
    "frame",
    "spindles",
    "clamp",
    "trays",
    "winch",
    "gears",
    *work_surfaces.PROCESSES,
)


def check_mounts(value, kits, counts):
    if value == "none":
        return
    require("workbench" in kits, "只有 workbench 可加装台面附具")
    if isinstance(value, list):
        require(
            isinstance(counts, list)
            and len(kits) == len(counts)
            and len(value)
            == sum(
                q for k, q in zip(kits, counts) if k == "workbench" and type(q) is int
            ),
            "附具清单的长度须与 workbench 总数一致",
        )
    require(
        all(k in MOUNTS for k in (value if isinstance(value, list) else [value])),
        "台面附具选 " + "/".join(MOUNTS),
    )


def reconcile_mounts(run, task, text, spec, answers):
    """Ask the floor author for an indexed replacement of a mismatched list only."""
    if not isinstance(spec, dict) or getattr(run, "approved_changes", None):
        return spec
    revised = dict(spec)
    for side in ("north", "south"):
        if not isinstance(spec.get(side), list) or len(spec[side]) > 5:
            continue
        revised[side] = spec[side].copy()
        for index, row in enumerate(spec[side]):
            if not (
                isinstance(row, list) and len(row) == 8 and isinstance(row[7], list)
            ):
                continue
            kits, counts = row[4:6]
            if not (
                isinstance(kits, list)
                and isinstance(counts, list)
                and 1 <= len(kits) == len(counts) <= 4
                and all(type(q) is int and 1 <= q <= 16 for q in counts)
                and sum(counts) <= 16
            ):
                continue
            count = sum(q for k, q in zip(kits, counts) if k == "workbench")
            if not count or len(row[7]) == count:
                continue
            slots = [str(i + 1) for i in range(count)]
            context = dict(
                intent=text,
                level=spec.get("level"),
                side=side,
                room=index + 1,
                proposal=row,
                stationIds=slots,
                received=len(row[7]),
                allowed=list(MOUNTS),
                processes=work_surfaces.PROCESSES,
            )
            key = digest(canonical(context))
            if key not in answers:
                reply = run.ask(
                    "E",
                    "propose",
                    '你负责本层。工作台数量和附具清单长度不符，保持房间、数量、其他陈设和尺寸不变。依据原话为每个 stationIds 编号分派且只分派一个 allowed 中的附具或工序。仅交 {"byStation":{"1":"工序代号"},"reason":"逐台分工依据"}。不可用标签替代工序。若必须重新规划，请交 {"replan":"原因"}。',
                    context,
                    task,
                )
                run.log(
                    "mount_conflict",
                    task=task.id,
                    version="MountConflict-1",
                    context=context,
                    choice=reply,
                )
                answers[key] = reply
            reply = answers[key]
            if isinstance(reply, dict) and set(reply) == {"replan"}:
                raise Invalid("工作台分工需要重新规划 · " + str(reply["replan"])[:130])
            fields(reply, "byStation reason")
            values = reply["byStation"]
            require(
                isinstance(values, dict)
                and set(values) == set(slots)
                and isinstance(reply["reason"], str)
                and 0 < len(reply["reason"].strip()) <= 400,
                "必须逐一指定实有工作台的台面分工并给出依据",
            )
            mounts = [values[i] for i in slots]
            check_mounts(mounts, kits, counts)
            revised[side][index] = [*row[:7], mounts]
    return revised


def available(study):
    if study and study["technology"] == "traditional":
        return {
            k: v
            for k, v in KITS.items()
            if k
            not in (
                "screen",
                "fitness",
                "checkout",
                "coffeeBar",
                "badmintonCourt",
                "tableTennis",
                "weightBench",
                "treadmill",
                "bleachers",
            )
        }
    return KITS


def requirements(rows, text, count, study):
    """Only literal excerpts can promote a furnishing to a floor obligation."""
    if not isinstance(rows, list):
        return []
    valid = []
    for r in rows[:24]:
        if not isinstance(r, dict) or set(r) != {"level", "quote", "kit", "count"}:
            continue
        if (
            type(r["level"]) is int
            and 1 <= r["level"] <= count
            and type(r["count"]) is int
            and 1 <= r["count"] <= 200
            and isinstance(r["quote"], str)
            and 0 < len(r["quote"].strip()) <= 100
            and r["quote"] in text
            and isinstance(r["kit"], str)
            and r["kit"] in available(study)
            and r not in valid
        ):
            valid.append(r)
    return valid


def unfulfilled(study, level, actual):
    needed = Counter()
    for r in study.get("requirements", []):
        if "level" + str(r["level"]) == level:
            needed[r["kit"]] += r["count"]
    return dict(needed - Counter(actual))


def requested(text, plan, size, *, existing=False, adaptive=False, infill=False):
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
            or (
                not existing
                and plan["rooms"]
                and re.search(r"室内|内部|家具|陈设", text)
            )
            or adaptive
            and existing
            and not plan["rooms"]
            and re.search(
                r"生成|设计|补充|改造|增加|添加|布置|建造|完善|展开|细化|打造|interior",
                text,
                re.I,
            )
            or plan["levels"] >= 3
            and re.search(
                r"自行设计|自主|自动|规划|添加内部|生成内部|设计内部|精细|精美|丰富|多层|避免重复",
                text,
            )
        )
        and can_partition(size, plan["levels"], infill=infill)
    )


def space(size, stairs, levels=None, *, sheltered=False, landmark=False, infill=False):
    margin = 0.06 if infill or (sheltered and levels == 1) else 1.16
    x, y = (size[0] - margin) / 2, (size[1] - margin) / 2
    # Leave a continuous lateral passage beyond the stair rail even after setback.
    left, right = -x + 0.12, x - 0.12
    if levels == 1:
        # No stair landing on a single storey. Retain a continuous front passage
        # in shallow shells, then check the actual kit approach in placements.
        passage = max(1.04, min(1.65, 2 * y - 0.18 - 3.4))
        return [round(v, 6) for v in (left, -y + passage, right, y - 0.18)]
    if landmark and min(size[:2]) >= 30:
        # Separate approach on each side, before allocating any named room.
        left += 3.05
        right -= 3.05
    elif stairs == "west":
        left += 3.05
    else:
        right -= 3.05
    return [round(v, 6) for v in (left, -y + 1.65, right, y - 0.18)]


def can_partition(size, levels, *, infill=False):
    """Measured single-row minimum with the corridor and stair already removed."""
    a, b, d, e = space(size, "east", levels, infill=infill)
    return d - a + 1e-6 >= 3.4 and e - b + 1e-6 >= (2.76 if levels == 1 else 3.4)


def programme(run, propose, task, text, item, p, pitch, *, street_front=None):
    reference = venue.for_item(item, text)
    programme_ref = item.get("landmark")
    bounds = space(
        item["size"],
        p["stairs"],
        p["levels"],
        sheltered=item.get("sheltered", False),
        infill=item.get("infill", False),
        landmark=bool(programme_ref),
    )
    if wing := item.get("publicWings"):
        bounds[1] += wing["projectionM"]
    a, b, d, e = bounds
    count = p["levels"]
    require(
        can_partition(item["size"], count, infill=item.get("infill", False)),
        "自主分室净宽至少 3.4 米，单层净深至少 2.76 米，多层至少 3.4 米",
    )

    def check(data, prior_study=None):
        requested_kits = data.pop("requirements", [])
        fields(data, "purpose floors study" if "study" in data else "purpose floors")
        rows = data["floors"]
        purpose = data["purpose"]
        require(isinstance(purpose, str) and purpose.strip(), "建筑用途须为非空文字")
        if len(purpose) > 64:
            # Keep the complete per-floor brief and user intent. A verbose
            # display label alone must not make the parent discard a building.
            run.log("interior_short_title", task=task.id, characters=len(purpose))
            purpose = item["name"][:64]
        require(
            isinstance(rows, list) and len(rows) == count,
            f"从底向上恰好提交 {count} 层，floors 为数组，每层仅一项，不能按房间拆项。本次收到 "
            + (f"{len(rows)} 项" if isinstance(rows, list) else "非数组"),
        )
        duplicates = []
        names = set()
        activities = {}
        roles = {}
        for i, r in enumerate(rows, 1):
            if isinstance(r, dict) and "zones" in r:
                roles["level" + str(i)] = r.pop("zones")
            if isinstance(r, dict) and "anchors" in r:
                anchors = r.pop("anchors")
                if (
                    isinstance(anchors, list)
                    and 1 <= len(anchors)
                    and all(isinstance(k, str) and k in KITS for k in anchors)
                ):
                    activities["level" + str(i)] = list(dict.fromkeys(anchors))[:3]
            fields(r, "name theme")
            name = r["name"]
            require(
                isinstance(name, str)
                and 0 < len(name.strip()) <= 32
                and r["theme"] in THEMES,
                "每层都须有实际用途和非空主题",
            )
            if programme_ref and i <= len(programme_ref["floors"]):
                row = programme_ref["floors"][i - 1]
                if row.get("quote"):
                    r["name"] = name = row["name"]
            key = re.sub(r"第?[0-9一二三四五六七八九十]+[层楼区号]?|\s+", "", name)
            if not key or key in names:
                # Repeated use is legitimate for storeys with a complete
                # programme. Require an explicit designation and function,
                # not just a new floor number or the word "standard".
                standard = re.search(r"标准层|typical floor", name, re.I)
                if not (
                    standard
                    and len(re.sub(r"标准层|typicalfloor|\W", "", key, flags=re.I)) >= 2
                ) and not (
                    programme_ref
                    and i <= len(programme_ref["floors"])
                    and programme_ref["floors"][i - 1].get("quote")
                ):
                    duplicates.append(i)
            else:
                names.add(key)
        result = dict(version=VERSION, purpose=purpose, floors=rows, regionM=bounds)
        if prior_study:
            result["study"] = prior_study
        elif "study" in data or getattr(run.model, "plan_relations", False):
            try:
                result["study"] = space_design.study(data.get("study"))
            except Invalid as exc:
                # The annotation is optional. Never discard valid floors or
                # fabricate a reference because a note exceeded its contract.
                run.log("interior_reference_omitted", task=task.id, reason=str(exc))
                # An unrecognised citation must not change a modern building
                # into a pre-industrial one. Never carry the unverified text
                # or links into the accepted programme.
                note = data.get("study")
                technology = (
                    "modern"
                    if isinstance(note, dict) and note.get("technology") == "modern"
                    else "traditional"
                )
                result["study"] = dict(
                    sources=[],
                    technology=technology,
                    decision="未取得可核对的案例说明，按用户需求和各层净区分配。",
                )
            result["study"]["requirements"] = requirements(
                requested_kits, text, count, result["study"]
            )
        if programme_ref:
            result.setdefault(
                "study",
                dict(
                    sources=[],
                    technology="modern",
                    decision="按确认的分层活动核对主次净区。",
                ),
            )
            result["study"]["landmark"] = programme_ref
            if item.get("districtRooms"):
                result["study"]["districtRooms"] = item["districtRooms"]
        if "study" in result:
            study = result["study"]
            for floor, choices in roles.items():
                if zones := interior_plan.roles(choices, available(study)):
                    result.setdefault("floorRoles", {})[floor] = zones
            for floor, choices in activities.items():
                if allowed := [k for k in choices if k in available(study)]:
                    study.setdefault("activityKits", {})[floor] = allowed
        return duplicates, result

    duplicates, program = propose(
        run,
        "E",
        "delegate",
        "你是整栋建筑的室内总设计师。根据建筑用途、原始需求、净区以及垂直交通规划完整功能链。返回单一对象，层次如下 "
        '{"purpose":"建筑用途","floors":[{"name":"具体功能名","theme":"hall","anchors":["desk"],"zones":[["main","活动名称",["desk"]]]}],"study":{"sources":[],"decision":"布局依据","technology":"modern"}}。'
        "purpose 仅写建筑用途短标题，最多64字，具体决策写入 study。floors 按从下到上顺序，长度严格等于 levels。name 在32字内描述每层独立功能，禁止用楼层编号冒充差异。theme 只是兼容分类，用 hall 公共、council 会议工作、banquet 餐饮、library 学习研究、bedroom 住宿五类之一，可重复。"
        f"本楼只交 {count} 个楼层对象。同层所有房间合成一个功能标题，房间清单由下一步单独设计。按 landmark.floors 逐层核对 quote 中的用户原话、主要活动和使用面积，允许明确指定的重复用途。同一层可以有多种活动，不能拆成不同楼栋或不同楼层。明确要求的楼层用途优先。study 在 floors 数组外只出现一次，decision 在150字内简述主次面积、邻接、私密动线与家具位置。"
        "判断建筑服务的是同一使用者还是多户、多班、多组使用者。功能反复出现时使用标准层，在 name 中写具体功能和“标准层”，可同名重复。"
        "按实际同时使用的人员和家具考虑空间，正面外伸的楼翼已独立预留，regionM 为剩余楼身。各主要楼层优先保留足量重复单元与服务空间。"
        "楼层及分区标题只写实际有对应工具的活动。不得将室外设施计入室内，室内球类可选羽毛球或乒乓球，篮球场仅可在室外建造。用户明确要求但无法表达的内容在决策中单独说明。"
        "每个标准层要有完整的主活动和必要服务，非必要不拆到不同楼层。多户住宅每层安排卧室、起居餐厨与独立盥洗，避免把整座高楼当成一户。"
        "从 precedents 中选0至2个有用案例，只借鉴空间原理，不照搬用途、设备和层数。无合适案例用空数组，自行推断。technology 按场景时代选择，现代建筑选 modern，历史建筑选 traditional。手工制作或使用木材本身不能说明是历史年代，结合学校、社区和原话指定时代选择设施。只按现有工具 capabilities 规划陈设，不要承诺无法交付的设备。由下级 E 决定具体分室。"
        "先根据原建筑和用户改造意图辨识实际用途，再按入口至主要活动、附属服务、后勤的顺序分配楼层。venue 给出该用途的参考动线与代表性实物，结合可用面积在楼层名和决策中指出主活动在哪层。公共浴场须体现更衣、冲洗、浸浴，避免用普通盥洗间代替浴池。"
        "即使 venue 为空也要思考使用者的真实活动。各 floors 对象可另加 anchors 数组，选 capabilities 中最能识别该层活动的1至3个工具键，优先检验这些实物的摆放与可达性。没有合适工具可省略。不能把参考实物当用户要求，明确要求优先。"
        "每层可另给 zones 为至多4个 [角色,活动名,[1至3个工具键]]。按真实到访顺序组织 arrival 迎候、main 核心活动、service 备料后勤、private 隐私活动。只选有依据的角色。zones 代表活动，可在同室共享，不增加指定房数。"
        "核对 floorSite 的净区、首层入口横坐标及潜在采光面。上层从楼梯抵达。决定谁需要临窗、谁要独立隔间、谁应相邻，避免把多个不相容活动塞进一个大房间。主次区域面积须与工具占地、人数相称。",
        dict(
            intent=text,
            building=item["name"],
            landmark=programme_ref,
            venue=reference,
            detail=item.get("detail", ""),
            sizeM=item["size"],
            levels=count,
            precedents=space_design.notes(),
            capabilities=KITS,
            streetFront=street_front or {},
            **({"streetScope": item["streetScope"]} if item.get("streetScope") else {}),
            regionM=bounds,
            floorSite=interior_plan.context(item, p, bounds),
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
            remaining, updated = check(
                dict(purpose=program["purpose"], floors=rows), program.get("study")
            )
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
    if "study" in program:
        if reference or (
            not item.get("publicSite")
            and (reference := venue.brief(program["purpose"]))
        ):
            program["study"]["venue"] = reference
        if street_front:
            program["study"]["streetFront"] = street_front
        if not item.get("siteOverview") and getattr(
            run.model, "furniture_brief", False
        ):
            study = program["study"]
            requested_spaces = []
            study["requirements"], study["unsupported"] = furniture_brief.extract(
                run,
                propose,
                task,
                text,
                item["name"],
                program["floors"],
                available(study),
                requested_spaces=requested_spaces,
                street_front=street_front,
                street_scope=item.get("streetScope"),
            )
            if requested_spaces:
                if getattr(run.model, "floor_review", False):
                    try:
                        furniture_brief.review_separation(
                            run, task, text, requested_spaces
                        )
                    except Invalid as exc:
                        run.check()
                        if str(exc).startswith(
                            ("拒绝", "动作未获授权", "鉴权", "访问被拒")
                        ):
                            raise
                        run.warnings.append("分隔范围复核未完成 · " + str(exc)[:120])
                study["spaces"] = requested_spaces
        if not item.get("siteOverview") and getattr(
            run.model, "occupancy_brief", False
        ):
            study = program["study"]
            needs = occupancy.extract(
                run,
                propose,
                task,
                text,
                item["name"],
                program["floors"],
                available(study),
            )
            if needs:
                study["capacity"] = needs
        run.log("interior_references", task=task.id, **program["study"])
    return program


def min_width(study, level, span):
    spaces = [row for row in (study or {}).get("spaces", []) if row["level"] == level]
    required = sum(r.get("count", 1) for r in spaces)
    # An unlabelled main activity can still need space next to a named
    # service room. Permit (but do not force) a second room in this case.
    if (
        required == 1
        and spaces[0].get("separate")
        and any(
            req["level"] == level
            and req.get("room") != spaces[0]["name"]
            and spaces[0]["name"] not in req.get("quote", "")
            for req in [*study.get("capacity", []), *study.get("requirements", [])]
        )
    ):
        required += 1
    return (
        2.8 if 2 <= required <= 4 and 2.8 * required <= span < 3.4 * required else 3.4
    )


def divide(level, title, spec, bounds, study=None, *, entry_x=None):
    fields(spec, "level north south" + (" northShare" if "northShare" in spec else ""))
    require(type(spec["level"]) is int and spec["level"] == level, f"需要第 {level} 层")
    a, b, d, e = bounds
    north, south = spec["north"], spec["south"]
    closed = {
        r["name"]
        for r in (study or {}).get("spaces", [])
        if r["level"] == level and r["separate"]
    }
    minimum = min_width(study, level, d - a)
    limits = venue_layout.budget(bounds, level, study, minimum)
    maximum = limits["maxPerRow"]
    if study:
        adjusted = venue_layout.reflow(spec, limits, study, level)
        north, south = adjusted["north"], adjusted["south"]
    require(
        isinstance(north, list)
        and isinstance(south, list)
        and 1 <= len(north) <= maximum
        and len(south) <= maximum
        and len(north) + len(south) <= limits["maxRooms"],
        f"第{level}层净区{d - a:.2f}×{e - b:.2f}米，北排1至{maximum}间，南排最多{limits['maxSouth']}间，合计最多{limits['maxRooms']}间。保留点名空间，合并未要求独立的附属活动。",
    )
    share = spec.get(
        "northShare", space_design.depth_share(north, south) if study else 0.5
    )
    require(number(share, 0.2, 0.8), "北排进深比例 northShare 取0.2至0.8")
    floor_min = limits["minDepthM"]
    threshold = round(floor_min * 2 + 1.8, 2)
    if study and south and e - b < threshold and len(north) + len(south) <= maximum:
        # One accessible row can still retain every proposed room and furnishing.
        north, south = north + south, []
    require(
        not south or e - b >= threshold and (level > 1 or study),
        f"第{level}层净深{e - b:.2f}米，双排要求至少{threshold}米且首层须支持双排。仅提交 north，至多{maximum}间，south 为空",
    )
    gallery, spine = landmark_layout.gallery(bounds, study)
    middle = (
        b
        + gallery / 2
        + max(
            floor_min, min(e - b - gallery - floor_min, (e - b - gallery) * (1 - share))
        )
    )
    ring = landmark_section.ranges((study or {}).get("section"))
    if ring:
        # A shared, unobstructed loop remains between the opening and both
        # wings, even when the model proposes a single deep room.
        middle, gallery = 0, 2 * ring
        require(min(e, -b) - ring >= floor_min, f"第{level}层中庭外的可用进深不足")
    rooms = []
    spans = [(north, middle + gallery / 2 if south or ring else b, e, False, a, d)]
    if south and level == 1:
        # Keep a direct connection between the outside door and cross passage.
        axis = 0.0
        if (
            entry_x is not None
            and study
            and not any(
                study.get(k) for k in ("streetFront", "landmark", "journey", "section")
            )
        ):
            # Offset doors in retained shells can face a wall when the spine
            # is centred blindly. Stop at the nearest feasible two-wing split.
            clearance = spine / 2 + (3.4 if len(south) == 2 else 0)
            if d - a >= clearance * 2:
                axis = max(a + clearance, min(d - clearance, entry_x))
                if len(south) == 1 and max(axis - a, d - axis) < spine / 2 + 3.4:
                    axis = 0
        sides = [
            (x, y)
            for x, y in ((a, axis - spine / 2), (axis + spine / 2, d))
            if y - x >= 3.4 - 1e-6
        ]
        require(
            len(south) <= limits["maxSouth"]
            and (len(south) <= len(sides) or len(sides) == 2 and spine > 1.8),
            "入口两侧可容纳的南排房间不足，请减少南排或只设北排",
        )
        if len(south) == 1:
            sides = [max(sides, key=lambda ab: ab[1] - ab[0])]
        split = (len(south) + 1) // 2
        for wing, (x, y) in zip((south[:split], south[split:]), sides):
            spans.append((wing, b, middle - gallery / 2, True, x, y))
    elif south:
        spans.append((south, b, middle - gallery / 2, True, a, d))
    for row, lo, hi, reverse, left, right in spans:
        for entry in row:
            require(
                isinstance(entry, list) and len(entry) in (5, 6, 7, 8),
                "每间按名称、权重、材质、布置、家具数组、各组数量、开口提交",
            )
            name, weight, col, layout, kits = entry[:5]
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
                isinstance(name, str) and 0 < len(name.strip()) <= 32,
                f"第{level}层房名用1至32字",
            )
            require(
                number(weight, 1, 10),
                f"第{level}层 {name} 第二项为1至10数字权重，不填面积，当前 {str(weight)[:28]}",
            )
            require(
                layout in ("axial", "paired", "offset", "perimeter"),
                f"第{level}层 {name} 第四项排列只能是 axial、paired、offset、perimeter，当前 {str(layout)[:28]}",
            )
            require(
                isinstance(kits, list) and 1 <= len(kits) <= 4,
                f"第{level}层 {name} 第五项须用含1至4个家具工具的数组，纯通道留给系统，不要提交空房。",
            )
            if study and study["technology"] == "traditional":
                require(
                    set(kits) <= available(study).keys(),
                    "历史室内不可用显示终端或电动器械。屏风和视线隔断请用 divider，其他工具见 kits。",
                )
            if len(entry) == 8:
                check_mounts(entry[7], kits, entry[5])
            if len(entry) >= 7:
                require(
                    entry[6] in ("door", "open", "wide"), "开口只选 door、wide 或 open"
                )
                require(
                    not {"bed", "singleBed", "washroom"}.intersection(kits)
                    or entry[6] == "door",
                    "寝居、盥洗空间须保留分隔与常规门洞",
                )
            if len(entry) >= 6:
                counts = entry[5]
                require(
                    isinstance(counts, list)
                    and len(counts) == len(kits)
                    and all(type(n) is int and 1 <= n <= 16 for n in counts)
                    and sum(counts) <= 16,
                    "每种工具对应一个正整数数量，每间总计最多16组",
                )
        start = left
        widths = space_design.widths(row, right - left, minimum)
        for index, (name, weight, col, layout, kits, *amounts) in enumerate(row):
            end = right if index + 1 == len(row) else round(start + widths[index], 6)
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
                    **(
                        dict(
                            placement=VERSION,
                            technology=study["technology"] if study else "modern",
                            quantities=amounts[0] if amounts else [1] * len(kits),
                            # Apply the confirmed separation before testing furniture
                            # access, so a wide opening cannot pass as a private room.
                            opening=amounts[1]
                            if len(amounts) > 1 and name not in closed
                            else "door",
                            **(
                                dict(equipment=amounts[2])
                                if len(amounts) > 2 and amounts[2] != "none"
                                else {}
                            ),
                        )
                        if study
                        or amounts
                        or layout == "perimeter"
                        or "reading" in kits
                        else {}
                    ),
                )
            )
            start = end
    if (study or {}).get("landmark"):
        landmark_layout.connect(rooms)
        if (study.get("section") or {}).get("gallery") == "Gallery-1":
            for room in rooms:
                room["galleryLayout"] = True
    return rooms


def repeated_use(study, level):
    rows = (study.get("landmark") or {}).get("floors", [])
    if not 1 < level <= len(rows):
        return False
    quote = rows[level - 1].get("quote")
    return bool(quote and any(r.get("quote") == quote for r in rows[: level - 1]))


def signature(rooms):
    # Labels and paint alone are not evidence of spatial variety.
    return tuple(
        (
            tuple(round(x, 1) for x in r["boundsM"]),
            r["fixture"],
            tuple(r["suite"]),
            tuple(r.get("quantities", ())),
            r.get("opening", "door"),
            r["arrangement"],
        )
        for r in rooms
    )


def contrast(rooms, floor, text):
    """Keep the finish family. Record tone only for new, unconstrained plans."""
    if floor not in FINISH_NAMES:
        return
    if any(
        s in text.lower()
        for s in (
            "同色",
            "一样的颜色",
            "相同颜色",
            "统一色",
            "深色",
            "浅色",
            "same color",
            "same colour",
        )
    ):
        return
    for room in rooms:
        if room["color"] == floor:
            room["contrastFloor"] = floor


def sparse_storage(rooms, text):
    if interior_plan.RESTRICTED.search(text) or interior_plan.AMOUNT.search(text):
        return []
    result = []
    for room in rooms:
        x0, y0, x1, y1 = room["boundsM"]
        area = (x1 - x0) * (y1 - y0)
        if (
            room["name"] not in text
            and room["fixture"] == "locker"
            and not room["suite"]
            and sum(room["quantities"]) == 1
            and area > 20
        ):
            result.append(f"{room['id']} {room['name']} {area:.1f}平方米")
    return result


def compact_room(spec, level, study, limits):
    """Resolve one-room overflow without merging explicit spaces or named equipment."""
    if not (
        limits["maxRooms"] == 1
        and study
        and isinstance(spec, dict)
        and spec.get("level") == level
        and all(isinstance(spec.get(side), list) for side in ("north", "south"))
    ):
        return spec
    entries = spec["north"] + spec["south"]
    if not entries or any(
        not isinstance(r, list)
        or not 5 <= len(r) <= 7
        or not isinstance(r[4], list)
        or not all(isinstance(k, str) and k in KITS for k in r[4])
        for r in entries
    ):
        return spec
    named = [
        r["name"]
        for r in study.get("spaces", [])
        if r["level"] == level
        for _ in range(r.get("count", 1))
    ]
    required = [
        r
        for r in study.get("requirements", [])
        if r["level"] == level and r.get("anchor") != "entrance"
    ]
    pinned = set(named) | {r["room"] for r in required if r.get("room")}
    if len(named) > 1 or len(pinned) > 1 or any(r.get("band") for r in required):
        return spec
    priority = [r["kit"] for r in required]
    anchor = max(
        entries, key=lambda r: (r[0] in pinned, len(set(r[4]).intersection(priority)))
    )
    if len(entries) == 1 and 1 <= len(anchor[4]) <= 4:
        if (
            len(anchor) == 7
            and {"washroom", "bed", "singleBed"}.intersection(anchor[4])
            and anchor[6] != "door"
        ):
            return dict(spec, north=[[*anchor[:6], "door"]], south=[])
        return spec
    quantities = {}
    for row in [anchor, *[r for r in entries if r is not anchor]]:
        amounts = row[5] if len(row) > 5 else [1] * len(row[4])
        if (
            not isinstance(amounts, list)
            or len(amounts) != len(row[4])
            or any(type(n) is not int or not 1 <= n <= 16 for n in amounts)
        ):
            return spec
        for k, n in zip(row[4], amounts):
            quantities[k] = max(n, quantities.get(k, 0))
    if not quantities or len(set(priority)) > 4:
        return spec
    kits = list(dict.fromkeys([*priority, *quantities]))[:4]
    if "washroom" in kits and len(entries) > 1 and "washroom" not in priority:
        kits.remove("washroom")
    if not kits or ("washroom" in kits and {"bed", "singleBed"}.intersection(kits)):
        return spec
    door = (
        "door"
        if {"washroom", "bed", "singleBed"}.intersection(kits) or named
        else "open"
    )
    row = [
        next(iter(pinned), anchor[0]),
        *anchor[1:4],
        kits,
        [quantities.get(k, 1) for k in kits],
        door,
    ]
    return dict(spec, north=[row], south=[])


def fit_activity(room, study, level, text):
    """Use actual activity footprints, leaving all explicit counts and anchors intact."""
    if any(
        key in room
        for key in (
            "entrySlots",
            "equipment",
            "capacity",
            "stations",
            "lineSlots",
            "serviceSlots",
        )
    ):
        return
    fixed = any(
        r.get("exact") or r.get("count", 1) > 1
        for r in study.get("requirements", [])
        if r["level"] == level
    )
    spatial = room.get("spatialPlan")
    if re.search(
        r"稀疏|留白|空旷|留空|不增加|只要|仅放|只放|空地|尽量少|空出|empty|sparse|minimal",
        text,
        re.I,
    ):
        return
    kinds = [room["fixture"], *room["suite"]]
    units = list(room.get("quantities", []))
    if len(units) != len(kinds):
        return
    if spatial:
        if (
            fixed
            or study.get("unsupported")
            or interior_plan.AMOUNT.search(text)
            or interior_plan.RESTRICTED.search(text)
            or interior_plan.complement(room, study, level)
            or {"bed", "singleBed", "washroom"}.intersection(kinds)
        ):
            return
    # Choose among equipment the room designer has already specified. Unique
    # installations, beds, stages, kitchen units and counters never multiply.
    repeatable = {
        "waitingBench",
        "reading",
        "desk",
        "archive",
        "displayCase",
        "pew",
        "storageRack",
        "locker",
        "marketStall",
        "boothDining",
        "garmentRail",
        "merchandiseRack",
        "audienceRow",
        "changingBench",
        "prayerRug",
        "fitness",
        "examBed",
        "pair",
        "lounge",
        "boutiqueDisplay",
    }
    if spatial:
        repeatable.update(("dining", "lab", "merchandiseRack"))
    x, y, u, v = room["boundsM"]
    area = (u - x) * (v - y)
    if area < 27:
        return
    # No migration of saved rooms. A new room opts into the mixed-use aisle
    # solver, even if the designer already supplied the desired group count.
    room["galleryLayout"] = "Aisles-1"
    if fixed:
        return
    expandable = [i for i, k in enumerate(kinds) if k in repeatable]
    if not expandable:
        return

    def has_aisles(counts):
        if spatial and interior_plan.aisles(
            tuple(room["boundsM"]),
            room["northDoor"],
            tuple(zip(kinds, counts, strict=True)),
            16,
            tuple(spatial["daylightEdges"]),
        ):
            return True
        return bool(
            space_design.infill_rows(
                tuple(room["boundsM"]),
                room["northDoor"],
                tuple(zip(kinds, counts, strict=True)),
                16,
            )
        )

    original = Counter(k for k, *_ in groups(room, 16))
    if sum(original.values()) < sum(units):
        return
    goal = min(14, round(area / 15))
    if spatial:
        # Include both the furniture and working clearance in the allowance.
        cost = sum(
            n * (space_design.SIZES[k][0] + 1.1) * (space_design.SIZES[k][1] + 1.25)
            for k, n in zip(kinds, units, strict=True)
        ) / sum(units)
        goal = min(16, round(area * 0.58 / max(5.8, cost)))
    if sum(units) >= goal:
        return
    possible = units.copy()
    best = original
    preserve_aisles = has_aisles(units)
    while sum(possible) < goal and expandable:
        i = min(expandable, key=lambda i: possible[i] / units[i])
        trial = possible.copy()
        trial[i] += 1
        # Extra seating or shelving is optional. Never lose the aisle or push
        # every desk back against a wall just to reach a density target.
        organized = has_aisles(trial)
        if preserve_aisles and not organized:
            expandable.remove(i)
            continue
        layout = dict(room, quantities=trial)
        actual = Counter(k for k, *_ in groups(layout, 16))
        if best < actual and sum(actual.values()) == sum(trial):
            best, possible = actual, trial
            preserve_aisles = organized
        else:
            expandable.remove(i)
    if possible != units:
        room.update(quantities=possible)


def refine_floor(rooms, bounds, level, title, study, item, p, zones, text, entry=None):
    """Trial a functional partition locally, preserving all confirmed room boundaries."""
    if not study or study.get("landmark") or study.get("section"):
        return rooms
    interior_plan.mark(rooms, bounds, item, p)
    if (
        (
            item.get("infill")
            or item.get("siteOverview")
            and not study.get("spaces")
            and not study.get("unsupported")
            and not interior_plan.PROTECT.search(text)
        )
        and len(rooms) > 1
        and not entry
        and not study.get("journey")
        and not item.get("districtRooms")
        and not re.search(r"(?:米|[mM]²|平米|等宽|均分|比例|对半|各占|原样)", text)
    ):
        for r in rooms:
            x, y, u, v = r["boundsM"]
            if (u - x) * (v - y) < 48:
                r["spatialPlan"]["balance"] = True
    if (
        len(rooms) != 1
        or entry
        or not interior_plan.can_split(item, study, level, text)
    ):
        return rooms
    room = rooms[0]
    for candidate in interior_plan.subdivisions(
        room, bounds, level, item, zones, min_width(study, level, bounds[2] - bounds[0])
    ):
        try:
            trial = divide(level, title, candidate, bounds, study)
            interior_plan.mark(trial, bounds, item, p)
            if all(
                (rows := groups(r, 16)) and not missing_groups(r, [k for k, *_ in rows])
                for r in trial
            ):
                return trial
        except Invalid:
            # A hint cannot invalidate a complete primary room.
            continue
    return rooms


def measured_example(profile, level, title, bounds, study, limits):
    """Fit optional reference groups before showing the model a floor example."""
    spec = (
        landmark_layout.reference
        if profile and profile["kind"] == "landmark"
        else venue_layout.reference
    )(profile, bounds, limits, level)
    if not spec:
        return None
    try:
        rooms = divide(level, title, spec, bounds, study)
        for room, entry in zip(rooms, spec["north"] + spec["south"], strict=True):
            venue_layout.orient_optional_rows(profile, room, entry)
            actual = Counter(k for k, *_ in groups(room, 16))
            keep = [k for k in entry[4] if actual[k]]
            if not keep:
                return None
            pools = {"plungePool", "bathPool"}
            if pools.intersection(entry[4]) and not pools.intersection(keep):
                if "rinseStation" not in keep:
                    return None
                entry[0] = "紧凑冲洗间"
            entry[4:6] = [keep, [actual[k] for k in keep]]
        # Recheck after pruning only optional defaults. User items never enter here.
        for room in divide(level, title, spec, bounds, study):
            if missing_groups(room, [k for k, *_ in groups(room, 16)]):
                return None
    except Invalid:
        return None
    return spec


def layout(run, propose, task, owner, text, item, p, program):
    result = {}
    previous = set()
    rows = program["floors"]
    step = 1 if program.get("study") or program.get("onlyLevel") else 4
    for off in range(0, len(rows), step):
        if program.get("onlyLevel") and off + 1 != program["onlyLevel"]:
            continue
        bounds, entry = program["regionM"], None
        study = program.get("study", {})
        section = study.get("section")
        bounds = landmark_section.bounds(bounds, section, off + 1)
        if off == 0:
            bounds, entry = furniture_brief.entrance(study, bounds)
        a, b, d, e = bounds
        assigned = {
            str(i + 1): r["name"] for i, r in enumerate(rows) if off <= i < off + step
        }
        t = run.part(
            task,
            owner,
            "band" + str(off + 1),
            f"{item['name']} · 第 {off + 1} 层空间与陈设"
            if step == 1
            else f"{item['name']} · {off + 1}–{off + len(assigned)} 层空间与陈设",
        )

        feasible = []
        mount_answers = {}
        limits = venue_layout.budget(
            bounds, off + 1, study, min_width(study, off + 1, d - a)
        )
        profile = (
            landmark_layout.profile(study, text, rows, off + 1)
            if study.get("landmark")
            else venue_layout.guidance(study, text, item, rows, off + 1)
        )
        example = None
        if profile:
            example = measured_example(
                profile, off + 1, rows[off]["name"], bounds, study, limits
            )

        def check(
            data,
            assigned=assigned,
            feasible=feasible,
            bounds=bounds,
            entry=entry,
            study=study,
            floor_task=t,
            mount_answers=mount_answers,
            example=example,
            limits=limits,
        ):
            fields(data, "floors")
            batch = data["floors"]
            require(
                isinstance(batch, list) and len(batch) == len(assigned),
                "提交本组所有楼层，按分配的层号顺序",
            )
            output = {}
            seen = previous.copy()
            for (level, name), spec in zip(assigned.items(), batch):
                repaired = interior_plan.normalize_openings(
                    spec, study, text, site_overview=item.get("siteOverview", False)
                )
                if repaired is not spec:
                    run.log(
                        "room_draft_repair",
                        task=floor_task.id,
                        level=level,
                        before=spec,
                        after=repaired,
                    )
                    spec = repaired
                if level == "1":
                    spec = furniture_brief.omit_reserved_rooms(spec, entry, study, text)
                if getattr(run.model, "draft_conflicts", False):
                    spec = reconcile_mounts(run, floor_task, text, spec, mount_answers)
                if item.get("infill") and step == 1:
                    adjusted = compact_room(spec, int(level), study, limits)
                    if adjusted != spec:
                        run.log(
                            "compact_room",
                            task=floor_task.id,
                            level=level,
                            before=spec,
                            after=adjusted,
                        )
                    spec = adjusted
                rooms = divide(
                    int(level),
                    name,
                    spec,
                    bounds,
                    program.get("study"),
                    entry_x=item.get("entryXM") if not entry else None,
                )
                rooms = refine_floor(
                    rooms,
                    bounds,
                    int(level),
                    name,
                    study,
                    item,
                    p,
                    program.get("floorRoles", {}).get("level" + level, ()),
                    text,
                    entry,
                )
                if item.get("infill") and limits["maxRooms"] == 1:
                    rooms[0]["compactEntry"] = True
                if len(rows) == 1 and item.get("districtRooms"):
                    distinct_rooms(rooms, item["districtRooms"])
                contrast(rooms, p.get("floor"), text)
                if getattr(getattr(run, "model", None), "room_relations", False):
                    check_room_names(
                        rooms,
                        study.get("requirements", []),
                        spaces=study.get("spaces", []),
                        level=int(level),
                    )
                furniture_brief.assign(rooms, study.get("requirements", []), int(level))
                occupancy.reserve(rooms, study, int(level))
                for room in rooms:
                    if max(room.get("quantities", [0])) >= 4:
                        room["activityBanks"] = True
                    space_design.fit_service(room)
                    if study and (
                        item.get("infill")
                        or room.get("spatialPlan")
                        and not study.get("journey")
                        and not study.get("streetFront")
                        and not item.get("districtRooms")
                        and not item.get("streetScope")
                    ):
                        # Reserve the row and dormitory solvers' furniture budgets.
                        # A loose desk or a sofa can otherwise consume a whole row.
                        dedicated = bool(
                            {
                                "studyRow",
                                "studyBank",
                                "diningRow",
                                "readingRow",
                                "chalkboard",
                                "bed",
                                "singleBed",
                            }
                            & {room["fixture"], *room["suite"]}
                        )
                        if not (item.get("siteOverview") and dedicated):
                            fit_activity(
                                room,
                                study,
                                int(level),
                                interior_plan.inventory_text(
                                    text, item.get("siteOverview")
                                ),
                            )
                if study.get("capacity") or any(
                    space_design.line_kinds(r)
                    or r.get("spatialPlan", {}).get("balance")
                    for r in rooms
                ):
                    space_design.recover_width(rooms)
                if (
                    item.get("infill")
                    and not entry
                    and interior_plan.can_split(item, study, int(level), text)
                    and not interior_plan.AMOUNT.search(text)
                ):
                    for r in rooms:
                        if adjusted := interior_plan.fit_repetitions(r):
                            run.log(
                                "optional_repeat_fit",
                                task=floor_task.id,
                                level=level,
                                **adjusted,
                            )
                sig = signature(rooms)
                require(
                    sig not in seen or repeated_use(study, int(level)),
                    f"第{level}层重复已有布局，请改变房间宽度、功能或陈设组合",
                )
                seen.add(sig)
                if entry and level == "1":
                    rooms.append(dict(entry, placement=VERSION, purpose=name))
                output["level" + level] = rooms
            if program.get("study"):
                shortfalls = {}
                required_missing = 0
                for need in furniture_brief.space_checks(
                    output, study.get("spaces", [])
                ):
                    if not need["passed"]:
                        required_missing += 1
                        shortfalls[
                            "房名须逐字为「"
                            + need["name"]
                            + "」，不得加后缀，按要求分隔"
                        ] = {
                            "door" if need["separate"] else "room": need.get("count", 1)
                            - len(need.get("locations", []))
                        }
                for floor, rooms in output.items():
                    actual = Counter()
                    for req in study.get("requirements", []):
                        if (
                            req.get("band")
                            and "level" + str(req["level"]) == floor
                            and not any(
                                req["room"] in room["name"]
                                and req["kit"] in [room["fixture"], *room["suite"]]
                                and furniture_brief.in_band(room, req)
                                for room in rooms
                            )
                        ):
                            required_missing += req["count"]
                            shortfalls[
                                "前区应在 south，后区应在 north · " + req["quote"]
                            ] = {req["kit"]: req["count"]}
                    for req in study.get("capacity", []):
                        if "level" + str(req["level"]) == floor and not any(
                            req in r.get("capacity", []) for r in rooms
                        ):
                            required_missing += req["groups"]
                            shortfalls["缺少指定空间 " + req["room"]] = {
                                req["kit"]: req["groups"]
                            }
                    for room in rooms:
                        placement = groups(room, 16)
                        actual.update(k for k, *_ in placement)
                        for kit in space_design.line_misses(room, placement):
                            shortfalls[room["id"] + " 需同一行排列 " + kit] = {kit: 1}
                            required_missing += 1
                        for req in room.get("capacity", []):
                            missing_groups_count = req["groups"] - sum(
                                k == req["kit"] for k, *_ in placement
                            )
                            if missing_groups_count > 0:
                                required_missing += missing_groups_count
                                shortfalls[
                                    room["id"] + " 同时使用容量不足 " + req["quote"]
                                ] = {req["kit"]: missing_groups_count}
                        require(
                            placement,
                            room["name"]
                            + " 无可通行的家具布置，请调整比例或改用紧凑家具",
                        )
                        missing = missing_groups(room, [k for k, *_ in placement])
                        if missing:
                            shortfalls[room["id"] + " " + room["name"]] = dict(missing)
                    for kit, extra in furniture_brief.entry_duplicates(
                        study, rooms, int(floor[5:])
                    ).items():
                        shortfalls["入口已经安排，不要在普通房间重复建造 " + kit] = {
                            kit: extra
                        }
                        required_missing += extra
                    required = unfulfilled(program["study"], floor, actual)
                    if required:
                        shortfalls[floor + " 用户点名家具缺失"] = required
                        required_missing += sum(required.values())
                    activity = study.get("activityKits", {}).get(floor)
                    if activity and not example and not actual.keys() & set(activity):
                        shortfalls[
                            floor
                            + " 缺少能体现本层用途的设施，至少选择一种 "
                            + str(activity)
                        ] = {"设施": 1}
                sparse = (
                    sparse_storage(
                        [
                            r
                            for rooms in output.values()
                            for r in rooms
                            if "entrySlots" not in r
                        ],
                        text,
                    )
                    if getattr(run.model, "room_relations", False)
                    else []
                )
                if getattr(run.model, "studio_design", False):
                    for level, rooms in output.items():
                        specified = [
                            r
                            for r in study.get("requirements", [])
                            if r["kit"] == "workbench"
                            and level == "level" + str(r.get("level"))
                        ]
                        if (
                            level == "level1"
                            and len(rows) == 1
                            and specified
                            and not entry
                        ):
                            front = [r for r in rooms if r["northDoor"]]
                            if len(front) == 1:
                                x, y, u, v = front[0]["boundsM"]
                                vacant = (bounds[2] - bounds[0] - (u - x) - 1.8) * (
                                    v - y
                                )
                                if vacant >= 24 and not feasible and not shortfalls:
                                    feasible.append(((0, 0, 1), output))
                                    require(
                                        False,
                                        f"入口另一侧有约{vacant:.1f}平方米未分配。请复核是否应改为一个完整大开间，或用两侧前区分别容纳点名用途。允许保留具有明确用途的留白。",
                                    )
                        wanted = sum(s["count"] for s in specified)
                        actual = sum(
                            k == "workbench" for r in rooms for k, *_ in groups(r, 16)
                        )
                        if (
                            specified
                            and all(r["exact"] for r in specified)
                            and actual > wanted
                        ):
                            shortfalls[
                                f"{level} 操作台实际 {actual} 组，指定仅 {wanted} 组。未指名房间时应集中于同一个主室，不能在另一排再次放置"
                            ] = {"workbench": actual - wanted}
                            required_missing += actual - wanted
                if shortfalls or sparse:
                    feasible.append(
                        (
                            (
                                required_missing,
                                sum(sum(row.values()) for row in shortfalls.values()),
                                len(sparse),
                            ),
                            output,
                        )
                    )
                    if sparse and not shortfalls:
                        require(
                            len(feasible) >= 2,
                            "仅一个柜子不应独占大房间 "
                            + str(sparse)
                            + "。检查本层用途。将收纳放到使用它的房间，或补上该空间本身的主要活动与对应家具。保留指定房间和明确数量。",
                        )
                    require(
                        len(feasible) >= (3 if required_missing else 2),
                        "分室后保留通道无法放入 "
                        + str(shortfalls)
                        + "，请调整房间比例、家具朝向或非必要数量，保留用户要求。单行安排时优先扩大对应方向净宽，窄房间可减少可选陈设，不可取消具名房间。容量不足时合并未点名的附属空间，减少分室，为主要房间留出两列设备和中间通道。",
                    )
                    return min(feasible, key=lambda v: v[0])[1]
            return output

        def fallback(exc, feasible=feasible):
            if not feasible:
                raise exc
            return min(feasible, key=lambda v: v[0])[1]

        def review(data, check=check, example=example, profile=profile, floor_task=t):
            if not example:
                return check(data)
            try:
                proposed = check(data)
            except Invalid as exc:
                over_budget = profile[
                    "kind"
                ] == "landmark" and "每间总计最多16组" in str(exc)
                if (
                    not over_budget
                    and not str(exc).startswith(
                        ("第", "入口两侧", "提交本组", "分室后", "结构化")
                    )
                    and "无可通行" not in str(exc)
                ):
                    raise
                proposed = None
            recognize = (
                landmark_layout.recognizable
                if profile["kind"] == "landmark"
                else venue_layout.recognizable
            )
            if proposed and recognize(profile, proposed, example):
                return proposed
            resolved = check({"floors": [example]})
            if item.get("siteOverview") and profile["kind"] in ("gym", "fitness"):
                # A repaired layout may host a different sport. Keep the
                # generated floor title in sync with the replacement room.
                title = example["north"][0][0]
                for key, group in resolved.items():
                    for room in group:
                        room["purpose"] = title
                    program["floors"][int(key[5:]) - 1]["name"] = title
            run.log(
                "venue_floor_repair",
                task=floor_task.id,
                kind=profile["kind"],
                reason="主活动设施不足" if proposed else "原布置超出实测净区",
            )
            return resolved

        batch = propose(
            run,
            "E",
            "delegate",
            '你只负责 assigned 指定的楼层。若有 streetScope，原话中属于 others 各栋的需求不得加入本栋。先逐一复制 study.spaces 中本层每个 name 作为精确房名，不得在名称前后加字，separate 为 true 时必须用 door。必须把 study.requirements 中本层的物件列入指定房间，房名保留 room 原文，按数量和靠墙方向留空间。建筑总入口 entrance 物件由系统在入口两侧专门布置，reservedAtEntry 中的成品已经落位，分室清单不要再重复这些物件。只有入口负责的功能无需另建同用途的分室。其他楼层的任务和已完成的空间见 allUses 与 completed。只返回 {"floors":[{"level":1,"north":[["功能名",4,"walnut","perimeter",["archive","reading"],[4,1],"wide"]],"south":[]}]}。'
            '有 workbench 的房间提交八项，如 ["作业区",5,"oak","paired",["workbench"],[4],"open","frame"]。第八项按真实工艺选台面附具：clamp 夹具、frame 立架、spindles 纱线锭架、trays 分类料盒、winch 卷筒与手摇柄、gears 齿轮组和指针表盘（参考镂空钟的金属传动与可读刻度面关系）、none 空台。机械展示优先 workbench 和可见附具，不能只用展台和房名代替。不同工位各有分工时第八项按台逐一写成数组，长度须与操作台总数相同，例如一个卷绕设备与两张空台共用三个位，附具各只安装一次。保留台面前部操作空间。'
            "首层南排只用半幅，单独放一间会让另一半空置。多班、多户、多人分组的独立活动按净宽重复分室，每间配齐独立器材和门，普通教室每间约70到120平方米，黑板和课桌同室，避免把整层做成一个班。仅对单间工坊或通高主厅，无强制前后分区时优先只用 north 一间 open，把讲解和收纳设备留在同室。另需独立库房时宜同排并列在 north，主活动区至少占净面积六成，工作台及台上附具跟着使用者，不要分配给库房。若必须双排，可在南排两侧分组布置。工作台若要求同一室内多个方向，集中到同一个 north 房间，定向交给室内分组设计，禁止在 south 重复建造。小型制作间勿额外增加会议桌、阅览桌，独立库房只存放材料和工具。"
            "核对 confirmedDetail 中本层约定的房间、门洞和家具。已确认带门的房间用 door。与用户原话冲突时优先用户原话。"
            "区分物件组数与实际席数。普通公共教学、培训每室通常30到40席，选 chalkboard 与 studyBank（每组四张学生桌椅）或 studyRow（每组两张），留出讲授区和走道。个人办公才用 desk。集中阅读可选 readingRow 四席，公共就餐可选 diningRow 六席。小组交流、个别辅导和私用房按实际服务人数减量。"
            "第八项也可选 benchProcesses 中的工序键。按原文区分备料、加工、完成品展示，已指定 mount 的工位须匹配，台上材料与手工具随工序建造，不另计为展台。未要求空台且工艺适合时，按工序分配工位。"
            "若 study.streetFront.mode=retail，首层临街对客空间优先放在 south。开放展示区优先用 open，使临入口一侧为低墙。外侧橱窗与篷由立面负责。要求室内展示时必须为展品保留 altar 陈列柜，goods 非 none 会随柜台建出对应展品。收银用 checkout，接待用 reception，咖啡机与吧台合用 coffeeBar，落地灯用 floorLamp。先落实点名物件再放可选陈设。"
            "以本栋主入口为南，south 是前区（band=front），north 是后区（band=rear）。有明确前后分区且 doubleRow=true 时必须分两排。把入口附近的陈设组合成同一前室，前区不要求封闭时可用 open。实际最低进深见 minDepthM，优先给后区大跨度，勿因楼层用途摘要而忽略原话。"
            "层号为整数，按 assigned 顺序。每排由西到东，north 必有，south 可空。doubleRow=false 时只能使用北排。双排中间留1.8米走廊，可加 northShare 指北排占可用进深比例0.2到0.8，每排至少 minDepthM 米。首层南排受入口影响最多 entranceRooms 间。北排最多 maxPerRow 间，南排最多 maxSouth 间，每层合计不超过 maxRooms 间。走廊、楼梯和入口通道已经预留，不要再为它们分室。收纳柜优先与实际使用空间合设，不得仅为一个柜子新增超过20平方米的独立房间。按实际进深选择单双排，避免长条小隔间。"
            "若有 study.journey，遵守 zones 逐室名称和方位，roomLabels 给出了引用别名时保留其对应的 spaces 房名，否则与 zones.name 一致。shared 仅为共享通道，不得另建同名房间。via 的 cross 要在双排间保留真实通行空间。遇到不相容要求保留硬约束并记录缺口。"
            '服从用户及 study 的空间决策。每间前七项：房间名、面积权重1至10、材质、排列(perimeter沿墙向内/axial中央聚焦/paired中部通道/offset错列)、1至4种工具组成的数组、对应数量数组（正整数，合计至多16组）、面向通道的开口（开放公共空间选open、较宽门洞选wide、寝居和私密房间选door）。盥洗与卫生用途的示例结尾为 ["washroom"],[1],"door"，washroom 只写在第五项工具数组，不以柜子替代（门型字段只能是 door、wide、open）。按服务人数、实用面积与家具尺寸合理选择数量，保留活动余地。小办公室或私用空间不应复制大量工位。工具按重要程度排序。主空间权重要大于后勤小室，单间最小宽度以 minRoomWidthM 为准。优先把各独立空间排在同一排。若一大一小只有两间，优先放同排，主厅和小室按实际面积需求分配宽度。长桌选reading。工具和材质只能使用清单英文键。历史空间禁用现代器件。',
            dict(
                intent=text,
                confirmedDetail=item.get("detail", ""),
                **(
                    {"streetScope": item["streetScope"]}
                    if item.get("streetScope")
                    else {}
                ),
                purpose=program["purpose"],
                benchProcesses=work_surfaces.PROCESSES,
                capacityRule="study.capacity 若存在，必须在指定 level 和房间放入至少 groups 组对应 kit。与点名实物共用，不要二次累加。按人数和同时活动组数分配面积，先保障工位和通行再考虑装饰。",
                spaceRule="study.spaces 每项在指定层各占一间，若有 count 则分成 count 间。重复的房名也严格使用同一个 name，不加方位或序号，房间编号由系统生成。separate=true 必须用 door。若只命名了独立后勤房且点名物品或容量指向另一主活动，同排另列主活动区，主活动区优先用 open。点名家具优先与使用它的具名空间合设，禁止为柜台等挤掉必需房间。若容量与具名房间同层，应把每个名称原样列入对应分区。同一活动的分桌与人数共用一套桌椅，不能放入额外活动组。小空间公共活动可用 open。",
                **(
                    dict(
                        separateRooms=item["districtRooms"],
                        roomRule="本栋每个 separateRooms 词须原样包含在一个独立房名，禁止多项合成一间，结合接待与作业方向安排前后位置。",
                    )
                    if item.get("districtRooms")
                    else {}
                ),
                finishRule="除非用户要求同色，家具与地面要有明度差，避免桌面融入地面。",
                floorFinish=p.get("floor"),
                assigned=assigned,
                floorSite=interior_plan.context(item, p, bounds, off + 1),
                zones=program.get("floorRoles", {}).get("level" + str(off + 1), []),
                zoningRule=(
                    "先锁定点名房间、数量、方位、设备与分隔。结合 zones 和 floorSite 复核实际活动。"
                    "沿入口或楼梯到主活动留 approachM 米通路，接待靠近来向并留排队区，后勤从同一通廊独立进入。"
                    "有 activityM2 时是主活动区建议面积范围。按家具实际包络和使用人数分配面积，主要用途占大头。"
                    "先按两排实际宽深估计各室面积。盥洗、储藏等小辅助间与其他房间并列，避免单独占用整排，除非主用途或用户要求如此。"
                    "大空间有不同活动时，公共与辅助空间可并列并面向通廊，安静私密、备餐、洁污区按用途设门隔开。"
                    "大房间按使用动作成组配齐，寝居有床、衣物收纳、读写与坐憩，教学有面向讲解的桌席和教具收纳，后勤有物料架及工具柜。按实际用途取舍，不复制主要设备填充空地。"
                    "独立开间可用多组工具形成活动岛，不为凑数量多分室。defaultGroups 是全层陈设组数的初估范围，不覆盖点名数量和容量。小净区先满足主用途，每间优先一至两类实物，先放负责实际业务的设备再考虑等候或装饰。"
                    "daylightEdges 是可能采光的外墙。阅读、书写、精细作业靠窗侧采光，高柜靠内隔墙或成排垂直于外窗，不遮住整面窗。"
                ),
                activityKits=study.get("activityKits", {}).get(
                    "level" + str(off + 1), []
                ),
                reservedAtEntry=entry["entrySlots"] if entry else [],
                completed={
                    k: [r["name"] for r in group] for k, group in result.items()
                },
                study=program.get("study"),
                **limits,
                **(
                    dict(
                        compactRule="本层只容纳一个房间，north 仅一项，south 为空。合并未指定的用区，保留点名家具，工具最多四类。含 bed、singleBed 或 washroom 必须用 door。"
                    )
                    if limits["maxRooms"] == 1
                    else {}
                ),
                measuredExample=example,
                floorProgram=profile
                if profile and profile["kind"] == "landmark"
                else None,
                venueRule="有 floorProgram 时以本层的活动和净面积为准，按规模分配多个使用区并保留共享通道，主要设施和服务区需相互配合。参考 study.venue.flow 组织入口与主活动。以真实使用者的动作决定邻接、干湿与私密分隔。measuredExample 若有，是本层按净区试排的参考方案，保留有辨识度的主要设备，结合用途调整规模、方位与陈设。公共浴场优先 bathPool，面积受限时用 plungePool，配 changingBench 和 rinseStation。盥洗间 washroom 不代表浴池。不要将同一活动的附属物件各自分室。若用户另有要求，以原话为准。",
                allUses=[r["name"] for r in rows],
                stairs=p["stairs"],
                **(
                    dict(
                        wingDepthM=dict(
                            north=round(e - landmark_section.ranges(section), 2),
                            south=round(-b - landmark_section.ranges(section), 2),
                        ),
                        circulationRule="有中庭，南北两排由连续环廊联系，中央挑空不可布置房间。以 wingDepthM 的真实单翼进深为准，优先同时设计两排并面向中庭开口，入口南排宜为偶数分区。",
                    )
                    if landmark_section.ranges(section)
                    else {}
                ),
                netWidthM=round(d - a, 3),
                netDepthM=round(e - b, 3),
                **(
                    dict(
                        activityAreaM2=round((d - a) * (e - b), 2),
                        roomRule="先保留用户指定数量。按净面积与操作距离分配陈设，活动区每组家具约占 8–16 平米，避免大房间只摆一两个物件。小房间集中主功能，少加未要求的附属物。寝室、后勤间不占主厅面积。",
                    )
                    if item.get("infill") or item.get("siteOverview")
                    else {}
                ),
                kits=available(program.get("study")),
                furnitureM={
                    k: space_design.SIZES[k] for k in available(program.get("study"))
                },
                colors=list(COLORS),
                previous=[[r["fixture"] for r in group] for group in result.values()],
            ),
            review,
            t,
            alternative=fallback,
        )
        if off == 0 and study.get("journey"):
            from . import journey

            try:
                batch = journey.recheck_layout(run, t, study["journey"], batch, check)
            except (Invalid, KeyError, TypeError, IndexError) as exc:
                run.check()
                if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
                    raise
                journey.log(
                    run, t, "resolution", decision="decline", reason=str(exc)[:200]
                )
        if study and item.get("siteOverview"):
            from . import lodging_layout

            for change in lodging_layout.refine(batch, study, text, item, p):
                run.log("lodging_layout", task=t.id, **change)
        if study and getattr(run.model, "room_relations", False):
            sparse = sparse_storage(
                [r for group in batch.values() for r in group if "entrySlots" not in r],
                text,
            )
            if sparse:
                run.log("sparse_floor", task=t.id, rooms=sparse)
                run.warnings.append(
                    item["name"] + " · 复案后仍有大间仅设一柜，请核对 " + str(sparse)
                )
            from .room_relations import design

            design(
                run,
                propose,
                t,
                text,
                batch,
                study,
                site_overview=item.get("siteOverview", False),
            )
        if study:
            from . import seating_layout

            for change in seating_layout.refine(batch, study, text):
                run.log("seating_layout", task=t.id, **change)
        if study and getattr(run.model, "station_design", False):
            from . import workroom

            workroom.design(run, propose, t, text, batch, study)
        if p.get("windows") and not (item.get("sheltered") or item.get("infill")):
            for group in batch.values():
                for room in group:
                    room["perimeter"] = "Facade-1"
        previous.update(signature(group) for group in batch.values())
        result.update(batch)
        run.deliver(
            t, t.brief(), {next(iter(t.scope)): digest(canonical(batch))}, uid()
        )
    return result


def distinct_rooms(rooms, required):
    # Bipartite assignment prevents a joint label from satisfying two rooms.
    claimed = {}

    def match(word, seen):
        for room in rooms:
            key = room["id"]
            if key in seen or word.casefold() not in room["name"].casefold():
                continue
            seen.add(key)
            if key not in claimed or match(claimed[key], seen):
                claimed[key] = word
                return True
        return False

    require(
        all(match(word, set()) for word in required),
        "须把指定功能分别落实到不同房间，房名逐字保留 "
        + str(required)
        + "。实际房名 "
        + str([r["name"] for r in rooms]),
    )
    return claimed


def check_room_names(rooms, requirements, *, spaces=(), level=None):
    """A named object alone is not a room. A confirmed enclosed use can share its name."""
    items = {r["noun"] for r in requirements if r.get("noun")}
    explicit = {s["name"] for s in spaces if s["level"] == level and s["separate"]}
    for room in rooms:
        name = room["name"].strip()
        if name in items and name in explicit and room.get("opening") == "door":
            kits = {room["fixture"], *room.get("suite", [])}
            require(
                any(
                    r.get("level") == level
                    and r.get("noun") == name
                    and r.get("kit") in kits
                    for r in requirements
                ),
                name + " 同时指定为独立房间和物件，请保留 door 并在本室放入对应家具",
            )
            continue
        require(
            name not in items,
            room["name"] + " 是点名家具，请合入本层实际使用它的功能房间，不可独立分室",
        )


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
        k: sum(len(groups(r, limits[k])) for r in floors[k])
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


def groups(room, cap):
    if room.get("placement") == VERSION:
        return space_design.placements(room, cap)
    # Existing projects must rebuild with the original coordinates and paths.
    kinds = [room["fixture"], *room["suite"]]
    return [
        (kinds[i % len(kinds)], x, y, 0)
        for i, (x, y) in enumerate(positions(room, cap))
    ]


def machinery(block, equipment, side):
    """Static table mechanisms in metres. Axes follow the station facing."""
    if equipment == "winch":
        suffix = "" if side else "Side"
        block("base", "walnut", 0, 0.1, 0.95, 1.54, 0.67, 0.075)
        for sign in (-1, 1):
            block("bracket", "iron", sign * 0.64, 0.1, 1.025, 0.1, 0.24, 0.51)
            block("flange" + suffix, "bronze", sign * 0.53, 0.1, 1.115, 0.12, 0.6, 0.6)
        block("roller" + suffix, "oak", 0, 0.1, 1.21, 0.94, 0.41, 0.41)
        block("handle", "bronze", 0.735, 0.1, 1.37, 0.09, 0.09, 0.36)
        block("handle", "walnut", 0.89, 0.1, 1.64, 0.22, 0.09, 0.09)
    else:
        suffix = "Side" if side else ""
        block("base", "walnut", 0, 0.15, 0.95, 1.66, 0.43, 0.075)
        block("frame", "walnut", 0, 0.29, 1.025, 1.56, 0.1, 0.83)
        for x, h, d, mat in (
            (-0.45, 1.47, 0.61, "brass"),
            (0.02, 1.29, 0.32, "bronze"),
        ):
            block("cog" + suffix, mat, x, 0.18, h - d / 2, d, 0.12, d)
            block("binding", "iron", x, 0.09, h - 0.035, 0.07, 0.06, 0.07)
        block("dial" + suffix, "ivory", 0.45, 0.18, 1.19, 0.51, 0.12, 0.51)
        block("pointer", "iron", 0.45, 0.10, 1.43, 0.026, 0.04, 0.21)
        block("pointer", "iron", 0.527, 0.10, 1.43, 0.128, 0.04, 0.028)


def service_counter(block, kind, color):
    """Nominal spans in metres. The customer side faces local -Y before rotation."""
    width = 1.76 if kind == "checkout" else 2.06
    block("base", "bronze", 0, 0, 0, width - 0.24, 0.56, 0.09)
    block("case", color, 0, 0, 0.09, width - 0.12, 0.66, 0.84)
    block("binding", "brass", 0, -0.34, 0.75, width - 0.16, 0.02, 0.034)
    block("top", "walnut", 0, 0, 0.93, width, 0.76, 0.07)
    if kind == "checkout":
        block("base", "ink", 0.38, -0.08, 1, 0.32, 0.2, 0.035)
        block("stem", "steel", 0.38, -0.08, 1.035, 0.065, 0.065, 0.115)
        block("terminal", "ink", 0.38, -0.08, 1.15, 0.42, 0.064, 0.27)
        block("display", "sky", 0.38, -0.04, 1.17, 0.38, 0.016, 0.23)
        block("keyboard", "ink", 0.38, 0.2, 1, 0.36, 0.15, 0.032)
        block("folio", "paper", -0.45, 0.04, 1, 0.36, 0.27, 0.028)
    else:
        block("base", "steel", 0.25, 0, 1, 0.86, 0.49, 0.06)
        block("case", "ink", 0.25, -0.14, 1.06, 0.82, 0.2, 0.24)
        block("espresso", "steel", 0.25, 0, 1.30, 0.86, 0.49, 0.17)
        block("binding", "brass", 0.25, -0.255, 1.35, 0.8, 0.02, 0.036)
        for x in (0.06, 0.44):
            block("nozzle", "brass", x, 0.105, 1.24, 0.1, 0.1, 0.06)
            block("cup", "ivory", x, 0.105, 1.06, 0.09, 0.09, 0.10)
        for x in (-0.72, -0.49):
            block("cup", "ivory", x, 0, 1, 0.11, 0.11, 0.126)


def furnish(c, room, z):
    """Place furniture around each room's functional anchors."""
    kinds = [room["fixture"], *room["suite"]]
    require(all(k in KITS for k in kinds), "室内陈设工具未登记")
    col = room["color"]
    if room.get("contrastFloor") == col == c.p.get("floor"):
        col = contrasting(col)
    updated = room.get("placement") == VERSION
    mounts = room.get("equipment")
    assigned = iter(mounts) if isinstance(mounts, list) else None
    bench_index = 0
    bench_no = 0
    finish = venue_fixtures.wet_floor(c, room, z, kinds)
    if not finish and room.get("publicBay"):
        finish = landmark_layout.finish(c, room, z)
    base = z + finish
    for kind, x, y, turn in groups(room, c.repeat_limits.get(c.layer, 16)):
        small = ("serviceSlots" in room and kind in space_design.SMALL) or (
            kind == "reception" and room.get("standingCounter", False)
        )
        c.index.item(kind)
        c.counts["furnitureGroups"] += 1
        sign = -1 if room["northDoor"] else 1

        def block(
            tool,
            mat,
            dx,
            dy,
            bottom,
            w,
            d,
            h,
            x=x,
            y=y,
            sign=sign,
            turn=turn,
            kind=kind,
            small=small,
        ):
            if kind == "workbench" and room.get("compactBench"):
                scale = 0.53 if room.get("shortTop") else 0.61
                dx, w = dx * scale, w * scale
                dy, d = dy * 0.75, d * 0.75
            if updated:
                if kind in ("desk", "reception", "screen") and not small:
                    dy -= 0.30
                if turn == 2:
                    dx, dy = -dx, -dy
                elif turn:
                    dx, dy, w, d = -turn * dy, turn * dx, d, w
            c.box(tool, mat, x + dx, y + sign * dy, base + bottom + h / 2, w, d, h)

        stock = getattr(c, "fixture_stock", {}).get(kind)
        if (
            stock
            and not small
            and not mounts
            and not room.get("portableKit")
            and not room.get("compactBench")
            and updated
            and c.index.unit in stock["slots"]
        ):
            for cell in stock["cells"]:
                block(*cell)
            c.stock_used[kind] += 1
            continue
        if kind in venue_fixtures.KITS:
            venue_fixtures.furnish(
                block, kind, col, pitch=c.pitch, room=room, pose=(x, y, turn)
            )
        elif kind == "floorLamp":
            block("base", "bronze", 0, 0, 0, 0.36, 0.36, 0.054)
            block("stem", "brass", 0, 0, 0.054, 0.04, 0.04, 1.316)
            block("binding", "brass", 0, 0, 1.37, 0.44, 0.44, 0.024)
            block("shade", "opal", 0, 0, 1.394, 0.43, 0.43, 0.30)
            block("binding", "brass", 0, 0, 1.694, 0.44, 0.44, 0.022)
        elif kind in ("checkout", "coffeeBar"):
            service_counter(block, kind, col)
        elif small and kind == "reception":
            block("case", col, 0, 0, 0, 1.22, 0.57, 0.96)
            block("top", "walnut", 0, 0, 0.96, 1.30, 0.70, 0.08)
            block("binding", "brass", 0, -0.30, 0.82, 1.14, 0.03, 0.048)
            block("folio", "paper", -0.26, 0, 1.04, 0.44, 0.32, 0.035)
        elif kind == "pair":
            block("top", col, 0, 0, 0.73, 1.04, 0.86, 0.07)
            block("leg", "walnut", 0, 0, 0.06, 0.15, 0.15, 0.67)
            block("base", "walnut", 0, 0, 0, 0.67, 0.6, 0.06)
            for side in (-1, 1):
                block("chair", "walnut", 0, side * 0.76, 0, 0.4, 0.4, 0.44)
                block("seat", "linen", 0, side * 0.76, 0.44, 0.48, 0.48, 0.065)
                block("backrest", col, 0, side * 0.98, 0.505, 0.48, 0.04, 0.38)
        elif kind in (
            "meeting",
            "dining",
            "desk",
            "lab",
            "screen",
            "reception",
            "reading",
        ):
            bar = kind in ("reception", "lab")
            ht = 0.96 if bar else 0.76
            length = 1.30 if small else 3.12 if kind == "reading" else 1.86
            block("top", col, 0, 0, ht, length, 0.76 if small else 0.86, 0.08)
            for s in (-1, 1):
                block(
                    "leg",
                    "walnut",
                    s * (0.53 if small else 1.42 if kind == "reading" else 0.79),
                    0,
                    0,
                    0.13,
                    0.74,
                    ht,
                )
            if bar:
                block("panel", "steel", 0, -0.31, 0.08, 1.44, 0.08, ht - 0.08)
                block("binding", "brass", 0, -0.36, ht - 0.18, 1.44, 0.02, 0.04)
            if kind in ("dining", "meeting", "reading"):
                for s in (-2, 0, 2) if kind == "reading" else (-1, 1):
                    seat_x = s * (0.33 if small else 0.47)
                    for t in (-1, 1):
                        seat_y = t * (0.68 if small else 0.78)
                        block("chair", "walnut", seat_x, seat_y, 0, 0.40, 0.4, 0.44)
                        block("seat", "linen", seat_x, seat_y, 0.44, 0.48, 0.48, 0.065)
                        block(
                            "backrest",
                            col,
                            seat_x,
                            t * (0.90 if small else 1.00),
                            0.505,
                            0.48,
                            0.04,
                            0.38,
                        )
                        block(
                            "tableware" if kind == "dining" else "folio",
                            "ivory",
                            seat_x,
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
                if kind == "desk" or (updated and kind == "reception"):
                    block("shade", "opal", 0.41, 0.1, ht + 0.42, 0.46, 0.3, 0.18)
                else:
                    block("frame", "ink", 0.41, 0.1, ht + 0.42, 0.84, 0.1, 0.48)
                    block("display", "sky", 0.41, 0.16, ht + 0.42, 0.76, 0.02, 0.4)
        elif kind == "divider":
            for s in (-1, 1):
                block("base", col, s * 0.88, 0, 0, 0.14, 0.56, 0.10)
                block("frame", col, s * 0.88, 0, 0.10, 0.10, 0.12, 1.82)
            for height in (0.23, 1.76):
                block("frame", col, 0, 0, height, 1.66, 0.10, 0.08)
            block("panel", "linen", 0, 0, 0.31, 1.66, 0.036, 1.45)
            for side in (-1, 1):
                for i in range(-2, 3):
                    block(
                        "binding", col, i * 0.30, side * 0.031, 0.31, 0.038, 0.026, 1.45
                    )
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
            stock = room.get("shelfStock", {}).get(c.index.unit)
            if stock is not None:
                from . import shelf_stock

                shelf_stock.furnish(c, stock, col, block)
            elif kind == "archive":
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
        elif kind == "workbench":
            bench_no += 1
            block("top", col, 0, 0, 0.86, 2.1, 1, 0.09)
            for s in (-1, 1):
                for t in (-1, 1):
                    block("leg", "walnut", s * 0.91, t * 0.38, 0, 0.12, 0.12, 0.86)
                block("case", col, s * 0.4, 0, 0.61, 0.77, 0.82, 0.25)
                block("handle", "bronze", s * 0.4, -0.445, 0.71, 0.29, 0.07, 0.045)
            block("panel", "oak", 0, 0, 0.2, 1.68, 0.8, 0.065)
            if room.get("workroom"):
                for rail in (-0.32, 0.32):
                    block("binding", "walnut", 0, rail, 0.112, 1.70, 0.082, 0.088)
                for j in range(3):
                    block(
                        "reserveStock",
                        "maple" if j % 2 else "oak",
                        -0.30,
                        0.23 - j * 0.20,
                        0.265,
                        1.02 - j * 0.13,
                        0.16,
                        0.073,
                    )
                block("case", "slate", 0.55, 0.08, 0.265, 0.42, 0.52, 0.26)
                block("handle", "brass", 0.55, -0.20, 0.40, 0.14, 0.04, 0.042)
            equipment = next(assigned, "none") if assigned is not None else mounts
            if equipment in work_surfaces.PROCESSES:
                piece = room.get("workroom", {}).get("piece", {})
                stage = piece.get("stages", {}).get(str(bench_no))
                if stage:
                    from . import bench_piece

                    bench_piece.build(block, equipment, bench_index, piece, stage)
                else:
                    work_surfaces.build(block, equipment, bench_index)
                bench_index += 1
            elif equipment in ("winch", "gears"):
                machinery(block, equipment, abs(turn) == 1)
            elif equipment in ("frame", "spindles"):
                for x0 in (-0.78, 0.78):
                    block("bracket", "walnut", x0, 0.31, 0.95, 0.09, 0.12, 0.72)
                block("panel", col, 0, 0.31, 1.67, 1.68, 0.14, 0.09)
                if equipment == "spindles":
                    for x0 in (-0.54, -0.18, 0.18, 0.54):
                        block("hanger", "bronze", x0, 0.31, 1.43, 0.04, 0.04, 0.24)
                        block("spindle", "linen", x0, 0.31, 1.11, 0.22, 0.22, 0.32)
            elif equipment == "clamp":
                block("base", "iron", -0.73, 0.16, 0.95, 0.48, 0.42, 0.09)
                for x0 in (-0.88, -0.58):
                    block("panel", "iron", x0, 0.16, 1.04, 0.1, 0.42, 0.21)
                block("handle", "bronze", -0.965, 0.16, 1.11, 0.07, 0.55, 0.05)
            elif equipment == "trays":
                for x0 in (-0.6, 0, 0.6):
                    block("case", "walnut", x0, 0.26, 0.95, 0.54, 0.36, 0.14)
                    block("panel", "linen", x0, 0.26, 1.09, 0.43, 0.25, 0.02)
        elif kind == "washroom":
            from .washroom import build

            build(block, col, room.get("technology") == "modern")
        elif kind == "kitchen":
            block("case", col, 0, 0, 0, 1.86, 0.92, 0.90)
            block("top", "ivory", 0, 0, 0.9, 1.96, 1.02, 0.09)
            for s in (-1, 1):
                block("panel", "walnut", s * 0.46, -0.48, 0.06, 0.88, 0.04, 0.82)
                block("handle", "brass", s * 0.46, -0.52, 0.76, 0.46, 0.04, 0.04)
                for t in (-1, 1):
                    block("hob", "iron", s * 0.46, t * 0.23, 0.99, 0.38, 0.38, 0.04)
        elif (
            kind == "altar"
            and c.layer == "level1"
            and c.frontage.get("mode") == "retail"
        ):
            block("plinth", "walnut", 0, 0, 0, 1.66, 0.82, 0.12)
            block("case", col, 0, 0, 0.12, 1.74, 0.88, 0.72)
            block("displayCounter", "linen", 0, 0, 0.84, 1.82, 0.96, 0.08)
            for j in range(3):
                block(
                    "panel", "walnut", (j - 1) * 0.56, -0.458, 0.19, 0.52, 0.036, 0.58
                )
                block(
                    "handle", "brass", (j - 1) * 0.56, -0.50, 0.61, 0.18, 0.048, 0.036
                )
                frontage.merchandise(
                    block, c.frontage["goods"], (j - 1) * 0.56, 0.92, j
                )
        else:
            block("plinth", "stone", 0, 0, 0, 1.82, 1.35, 0.14)
            block("display_dais", col, 0, 0, 0.14, 0.92, 0.74, 0.85)
            block("binding", "brass", 0, 0, 0.99, 1.12, 0.94, 0.07)
            if kind == "stage":
                block("folio", "paper", 0, 0, 1.06, 0.42, 0.36, 0.05)
                if not updated or room["technology"] == "modern":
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
    if "exchangeSite" in room:
        from . import shelf_stock

        shelf_stock.rack(c, room, z)
    if room.get("workroom"):
        from . import workroom

        workroom.build(c, room, z)
        if room["workroom"]["lights"]:
            return
    c.index.item("pendant")
    x = (room["boundsM"][0] + room["boundsM"][2]) / 2
    y = (room["boundsM"][1] + room["boundsM"][3]) / 2
    ceiling = z + c.pitch - 0.16
    c.box("stem", "bronze", x, y, ceiling - 0.09, 0.05, 0.05, 0.18)
    c.box("shade", col, x, y, ceiling - 0.24, 1.06, 0.42, 0.12)
    c.box("opal", "opal", x, y, ceiling - 0.34, 0.94, 0.36, 0.08)


def missing_groups(room, actual):
    requested = Counter()
    for kind, n in zip(
        [room["fixture"], *room["suite"]], room.get("quantities", [1] * 4)
    ):
        requested[kind] += n
    return requested - Counter(actual)


def audit(c):
    rows = {}
    seen = set()
    for level, rooms in c.subdivision.items():
        if not any("suite" in r for r in rooms):
            continue
        counts = Counter()
        seats = Counter()
        spaces = []
        for r in rooms:
            ids = c.room_parts[r["id"]]
            units = {c.index.paths[i][len(r["id"]) + 1 :].split("/")[0] for i in ids}
            groups = [
                u.rstrip("0123456789") for u in units if u.rstrip("0123456789") in KITS
            ]
            if "suite" in r:
                require(groups, "室内缺少实体家具 " + r["id"])
            counts.update(groups)
            by_kit = seating.measure(c, ids)
            seats.update(by_kit)
            if r.get("placement") == VERSION and "suite" in r:
                a, b, d, e = r["boundsM"]
                missing = missing_groups(r, groups)
                stations = {}
                if "washroom" in groups:
                    stations["sanitaryParts"] = dict(
                        Counter(
                            c.cells[i][1]
                            for i in ids
                            if c.cells[i][1]
                            in (
                                "basin",
                                "showerHead",
                                "cistern",
                                "bowl",
                                "washTub",
                                "ewer",
                            )
                            and "/washroom" in c.index.paths[i]
                        )
                    )
                if "workbench" in groups:
                    by_bench = {}
                    for i in ids:
                        unit = c.index.paths[i][len(r["id"]) + 1 :].split("/")[0]
                        if unit.startswith("workbench"):
                            by_bench.setdefault(unit, []).append(c.cells[i])
                    processes = Counter()
                    for parts_on_table in by_bench.values():
                        tools = {v[1] for v in parts_on_table}
                        if process := work_surfaces.measured(tools, parts_on_table):
                            processes[process] += 1
                    if processes:
                        stations["supportedProcesses"] = dict(processes)
                    if r.get("workroom", {}).get("version") == "Studio-1":
                        from . import studio

                        stations["benchLocations"] = studio.measure(r, by_bench)
                if "workroom" in r:
                    stations.update(
                        supplyRacks=sum(u.startswith("supply") for u in units),
                        taskLights=sum(u.startswith("taskLight") for u in units),
                    )
                spaces.append(
                    dict(
                        **stations,
                        roomId=r["id"],
                        room=r["name"],
                        opening=r.get("opening", "door"),
                        partitionCells=sum(
                            c.cells[i][1] == "partition"
                            for i in c.index.members(r["id"])
                        ),
                        areaM2=round((d - a) * (e - b), 2),
                        seats=sum(by_kit.values()),
                        seatsByKit=dict(by_kit),
                        placed=dict(Counter(sorted(groups))),
                        missing=dict(missing),
                        **(
                            {"mechanisms": dict(parts)}
                            if (
                                parts := Counter(
                                    c.cells[i][1].removesuffix("Side")
                                    for i in ids
                                    if c.cells[i][1].removesuffix("Side")
                                    in ("cog", "dial", "roller", "flange")
                                )
                            )
                            else {}
                        ),
                    )
                )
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
            use=rooms[0].get("purpose", ""),
            groups=dict(counts),
            seats=sum(seats.values()),
            seatsByKit=dict(seats),
            unique=key not in seen,
        )
        if spaces:
            rows[level]["spaces"] = spaces
        seen.add(key)
    return rows
