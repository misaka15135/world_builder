"""Grounds-1. Plan shared outdoor uses before approving a multi-building site.

WIR-C2, ENU metres. Clearance envelopes guide horizontal arrangement only.
The generated courts and routes are illustrative, not a capacity simulation.
"""

import re
from math import ceil, sqrt

from wb import public_wings
from wb.common import fields, require

from . import sports

INTENT = """
若用户要的是围绕同一机构或用途、自行设计完整场地的设施群（例如教育校园、医疗院区、科研园区、训练基地、度假村），即使只说机构名称，也取 site、special=none，并额外提交
"grounds":{"quote":"指明场所的逐字原文","activity":"服务对象、合理规模、主要活动及最能辨识场所的户外功能","sports":[],"green":true,"boundary":true,"furniture":true,"fitout":true}。
这是设计建议，不能改写用户条件。按实际活动选配绿化、院界与入口、室外街具、楼内分室陈设。interior 记录用户是否明确要求室内，fitout 独立决定是否设计室内，默认 true。仅用户限制为外景、禁止室内或只需概念体量时 fitout=false，且在 grounds 增加 exteriorOnly 摘录明确限制的原文。体育教学、训练或学生课间锻炼应按规模选择田径场和球场，sports 数组用 athletics_track（含足球内场）、football_pitch、basketball_court、tennis_court、volleyball_court 的合适子集。无运动需求、禁用或场地受限不适用时留空。园内步行联系不等于城市路网。
若只要求单栋、室内、道具、沿街、复杂地形、桥梁或列明有限对象不要求增添环境，不要增加 grounds。不可因楼名、周边或风格擅自扩展。"""

PLAN = """
按正常同时使用人数估算每栋的主体净区。先安排班组、分区、开间、采光与辅助空间，再确定楼层和外形。多班授课应有多个普通教学单元，公共就餐需成组座席。适合时在 detail 描述双翼围合、单侧伸出或紧凑主厅，主楼与配楼不要同时采用孤立的长方体。size 报主体楼身尺寸，系统按实际需要在确认前另计可用楼翼及内院。无明确需要勿强制统一饰面、檐口、屋顶颜色。场馆和剧院要为单层通高主厅留足高度。
本次是同一机构的完整场所。grounds 是场地策划，用户明确的范围、数量、尺寸、禁用项优先。按日常活动和使用人数组织主次建筑、支持设施与独立室外活动区。首个 building 是主体。先定人和器材所需面积，再定各栋外廓与场地尺寸。无指定规模时一般 3–5 种互补功能的建筑，主楼足以并排容纳多个使用单元，注意走廊、采光和楼梯。服务小建筑可较小。内部按栋在 detail 交代用途和主要活动，不凭空承诺特殊设备或精确间数。层高含楼板和屋面宜留4米以上。各栋形体、开间、屋顶、入口和色彩有主次变化，避免仅复制主楼。fitout=false 时只做外观。
场地为 outdoor 平地，landscape=false。步行路网、入口集散、院界、树木及休憩街具由场地设计师按 grounds 统一交付，不重复列入 items，用户点名的独立物件除外。主体面向开敞前场，场内动静分区。非指定方位用 free。运动设施逐项落实 grounds.sports，活动区不得用一块薄板代替。为整体保留场界退距、建筑间距和前场，避免闲置空地。不要回传 grounds 字段。
"""

LAYOUT = """
本次为共用园地。南边入口优先对准主楼，主楼朝南，楼前留宽阔的步行轴线，其他建筑入口面向共享内院或主路，避免朝向围墙、背对园内或正对紧邻的楼体。将大面积场地作为有独立出入口的侧翼，长边沿X时朝south，沿Y时可转向east或west。核对旋转后的米制占地和方位，楼间距至少8米，退界6米。避免大面积零碎空地。"""


def intent(brief, text):
    fields(
        brief,
        "quote activity sports green boundary furniture fitout"
        + (
            " exteriorOnly"
            if isinstance(brief, dict) and "exteriorOnly" in brief
            else ""
        ),
    )
    require(
        isinstance(brief["quote"], str)
        and 0 < len(brief["quote"].strip()) <= 96
        and brief["quote"] in text
        and isinstance(brief["activity"], str)
        and 0 < len(brief["activity"].strip()) <= 200,
        "请逐字引用场所名称并给出简短的使用规模与活动依据",
    )
    selected = brief["sports"]
    require(
        isinstance(selected, list)
        and len(selected) <= len(sports.TOOLS)
        and all(isinstance(k, str) and k in sports.TOOLS for k in selected)
        and len(set(selected)) == len(selected),
        "运动设施只用不重复的成套工具名",
    )
    require(
        all(
            type(brief[k]) is bool for k in ("green", "boundary", "furniture", "fitout")
        ),
        "园区选项请用布尔值",
    )
    cue = brief.get("exteriorOnly", "")
    require(
        isinstance(cue, str) and len(cue) <= 96 and cue in text,
        "exteriorOnly 需逐字引用外观范围",
    )
    exclude = re.search(
        r"(?:仅|只|光).{0,8}(?:外观|外景|外壳|外部|体量|轮廓)|(?:无须|不必|无需|不要|禁止|不做|不含|不建|省略).{0,8}(?:室内|内部|内装)|exterior only|(?:no|without) interiors?",
        text,
        re.I,
    )
    return dict(brief, fitout=not (exclude or (not brief["fitout"] and cue.strip())))


def apply(plan, scope, text):
    """Translate a checked brief into editable options before user review."""
    brief = scope["grounds"]
    buildings = [v for v in plan["items"] if "building" in v["features"]]
    require(buildings, "请将场所主体作为独立 building，不能只交配景")
    missing = [
        k for k in brief["sports"] if not any(k in v["features"] for v in plan["items"])
    ]
    require(not missing, "请补全规划中的独立室外设施 " + "、".join(missing))
    # A's invented compass preferences must not lock D into a corner. Keep
    # user-provided directions, including diagonals, and all later plan edits.
    if not re.search(
        r"东|西|南|北|居中|中间|中心|中央|两[侧翼]|左右|east|west|north|south|cent(?:er|re)|flanks",
        text,
        re.I,
    ):
        for v in plan["items"]:
            v["region"] = "free"
    plan["grounds"] = dict(
        main=buildings[0]["id"],
        network=scope["network"] != "forbidden",
        **{k: brief[k] for k in ("green", "boundary", "furniture", "fitout")},
    )
    if not scope.get("interior") and brief["fitout"]:
        wings = public_wings.reserve(plan, buildings, text)
        if wings:
            plan["grounds"]["wings"] = wings


def validate(plan, specs):
    g = plan["grounds"]
    fields(
        g,
        "main network green boundary furniture fitout"
        + (" wings" if "wings" in g else ""),
    )
    if "wings" in g:
        public_wings.validate_brief(g["wings"], specs)
    require(
        plan["environment"] == "outdoor"
        and not plan.get("landscape")
        and not any(k in plan for k in ("riverService", "publicSpace"))
        and isinstance(g["main"], str)
        and "building" in specs.get(g["main"], {}).get("features", {})
        and all(
            type(g[k]) is bool
            for k in ("network", "green", "boundary", "furniture", "fitout")
        ),
        "公共园地需要室外平地、有效主楼与布尔型配套选项",
    )


def brief(plan, specs):
    return dict(
        **plan["grounds"],
        sports=[
            k for k, v in specs.items() if sports.TOOLS.keys() & v["features"].keys()
        ],
    )


def reserve(size, specs):
    """Account for frontage, perimeter and the sum of all repeated footprints."""
    area = 0
    w, d, h = size
    for item in specs.values():
        a, b, _ = item["size"]
        area += (a + 8) * (b + 8) * item["count"]
        if (a > b) != (w > d):
            a, b = b, a
        w, d = max(w, a + 12), max(d, b + 12)
    scale = max(1.0, sqrt(area / (0.74 * w * d)))
    require(max(w, d) * scale <= 1_000_000, "园区面积超出 WIR 坐标范围")
    return [ceil(w * scale), ceil(d * scale), h]


def options(plan, specs, layout):
    """Keep D's secondary zones. Compare orientations for large obstructions."""
    g = plan.get("grounds")
    if not g or not g["network"] or any(plan["aisle"]) or plan.get("fixedSite"):
        return
    main = g["main"]
    if main not in specs or specs[main]["count"] != 1 or len(specs) < 2:
        return
    zones = layout["zones"]
    if not isinstance(zones, dict) or zones.keys() != specs.keys():
        return
    for row in zones.values():
        if (
            not isinstance(row, list)
            or len(row) != 6
            or not all(type(v) in (int, float) and 0 <= v <= 100 for v in row[:4])
        ):
            return
    if zones[main][-1] != "south":
        return
    yield layout
    w, d, _ = plan["size"]
    largest = max(
        (k for k in specs if k != main),
        key=lambda k: specs[k]["size"][0] * specs[k]["size"][1],
    )
    item = specs[largest]
    a, b, _ = item["size"]
    if item["count"] != 1 or max(a, b) < 0.36 * min(w, d):
        return
    # Put long freestanding spaces along either edge, leaving a clear
    # sightline and a compact forecourt in front of the primary entrance.
    field = bool(sports.TOOLS.keys() & item["features"].keys())
    for east in (zones[largest][0] >= 50, zones[largest][0] < 50):
        for turn in (
            (a > b, a <= b) if field else (zones[largest][-1] in ("east", "west"),)
        ):
            width, depth = (b, a) if turn else (a, b)
            if width + specs[main]["size"][0] + 20 > w or depth + 12 > d:
                continue
            cx = (width / 2 + 6) / w
            axis = (1 - (width + 8) / w) / 2
            preferred = dict(zones)
            if specs[main]["region"] in ("north", "free"):
                preferred[main] = [
                    100 * (axis if east else 1 - axis),
                    zones[main][1],
                    0,
                    0,
                    1,
                    "south",
                ]
            facing = ("west" if east else "east") if turn else "south"
            preferred[largest] = [
                100 * (1 - cx if east else cx),
                max(50, zones[largest][1]),
                0,
                0,
                1,
                facing if field else zones[largest][-1],
            ]
            yield dict(layout, zones=preferred)
