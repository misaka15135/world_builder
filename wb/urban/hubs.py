"""DistrictProgram-1. Resolve street structures and occupied urban landmarks, ENU m."""

from wb import architecture
from wb.common import Invalid, canonical, digest, fields, require, uid
from wb.composition import recovery
from wb.parametric.kit import COLORS

VERSION = "DistrictProgram-1"

GUIDE = """A 独立核对空间从属。区分街区背景、可进入的独立建筑与楼内各房间。只交 {"buildings":[{"name":"原话建筑名","quote":"含楼名及其室内要求的连续原话","rooms":["原话房名或功能"],"levels":1}],"gallery":"","links":0}。
buildings 只列明确要进门、分室或建造内部的建筑，最多3种。原话中同一栋楼的各用途列在该行 rooms，不得拆成多座地标。name、quote、各房名须逐字摘自原文。rooms 只列明确独立的房间或要求分开的用途，最多10个，无具体房间用空数组。levels 是该栋层数，未指定优先一层解决，单层建议至多四间。中庭、楼梯、扶梯、天窗、退台、屋顶花园属于公共空间或建筑构件，不能列为独立 rooms。不要把背景楼层算入主楼。只做外观时 buildings=[]。
当楼群有地面之上的走廊联系（包括只表达上层廊道而未点名两端建筑的情形），gallery 必须摘录含位置的相应原文，links 只填用户指定的跨数，未指定填0。不要把地面骑楼、长廊、室内走廊、公路桥、高架车道当楼间连廊。无此项时 gallery 为空字符串，links=0。不凭题材猜测需求。"""


def validate(r, text):
    fields(r, "buildings gallery links")

    def quoted(s):
        return isinstance(s, str) and bool(s.strip()) and s in text

    require(
        isinstance(r["buildings"], list)
        and len(r["buildings"]) <= 3
        and (r["gallery"] == "" or quoted(r["gallery"]))
        and type(r["links"]) is int
        and 0 <= r["links"] <= 64
        and (r["gallery"] or not r["links"]),
        "核对楼间连廊引文、数量和楼内要求",
    )
    seen = set()
    for row in r["buildings"]:
        fields(row, "name quote rooms levels")
        name = row["name"]
        require(
            quoted(name)
            and name not in seen
            and quoted(row["quote"])
            and name in row["quote"]
            and type(row["levels"]) is int
            and 1 <= row["levels"] <= 16
            and isinstance(row["rooms"], list)
            and len(row["rooms"]) <= 10
            and all(quoted(s) and s != name for s in row["rooms"])
            and len(set(row["rooms"])) == len(row["rooms"]),
            "每楼只列一行，楼名须在引文中，楼名与房名必须是原文摘录，层数1至16",
        )
        seen.add(name)
    return dict(r, version=VERSION) if seen or r["gallery"] else None


def identify(run, text, propose):
    if not getattr(run.model, "district_programs", False):
        return None

    def skip(exc):
        run.warnings.append("未能核对街区内的楼层从属，暂按外部清单规划")
        return None

    result = propose(
        run,
        "A",
        "propose",
        GUIDE,
        dict(intent=text),
        lambda r: validate(r, text),
        alternative=skip,
    )
    if not (result and result["gallery"]) and any(
        r.get("mode") in ("walk", "span") for r in (run.intent or {}).get("links", [])
    ):

        def elevated(row):
            fields(row, "gallery links")
            return validate(
                dict(row, buildings=(result or {}).get("buildings", [])), text
            )

        result = propose(
            run,
            "A",
            "propose",
            '仅核对原文中地面以上的步行联系。上层、高处或空中的步行廊道可由楼群侧楼承接，不要求用户另外明确两个端点。只返回 {"gallery":"高处通道的连续原文","links":0}。links 为原话明确的跨数，无具体数量填0。地面巷道、汽车高架、楼内走廊、未要求这种联系时 gallery 填空字符串。',
            dict(intent=text),
            elevated,
            alternative=lambda _: result,
        )
    if result:
        run.log("district_program", program=result)
    return result


def site_briefs(run, text, specs, propose):
    """Keep other buildings' private room requests out of each site E brief."""
    intent = run.intent or {}
    buildings = {k: v["name"] for k, v in specs.items() if "building" in v["features"]}
    if not (
        len(buildings) > 1
        and intent.get("scope") == "site"
        and intent.get("interior")
        and getattr(run.model, "district_programs", False)
    ):
        return {}
    program = identify(run, text, propose)
    if not program:
        return {}
    if program["gallery"]:
        run.warnings.append(
            "设施群只按落地清单布置，未验证空中步廊的标高与端点，不能视为连通"
        )
    owners = {}
    for b in program["buildings"]:
        key = b["name"]
        quote = b["quote"]
        matches = [k for k, v in buildings.items() if v == key]
        if (
            len(matches) != 1
            or text.count(quote) != 1
            or not b["rooms"]
            or any(name in quote for name in buildings.values() if name != key)
            or any(room not in quote for room in b["rooms"])
        ):
            continue
        owners[matches[0]] = b
    if not owners:
        return {}
    run.log("site_ownership", owners={k: b["quote"] for k, b in owners.items()})
    out = {}
    for k in buildings:
        local = text
        for owner, b in owners.items():
            if owner != k:
                local = local.replace(b["quote"], b["name"])
        out[k] = (local, owners.get(k, {}).get("rooms", []))
    return out


def instruction(program):
    if not program:
        return ""
    return (
        """ 下列建筑必须各自作为 building，name 完全沿用，各功能是其内部房间，严禁再拆成其他地标。levels 是本栋计划层数，没有指定高度的单层地标总高通常5至7米，避免虚高。多层总高按每层3.6至5米另加屋面。若无指定外廓，按室内人数与活动留净区，单层约3间时宽宜17至24米、深13至19米。若有 gallery，由分区独立建造楼间高空步廊，严禁再列 arcade 或建筑。不要把背景小店和上层住宅拆成地标。高密街区未指定尺度时宜控制在约220至300米，适合步行。这里只给从属依据，禁止输出额外字段。"""
        + canonical(program).decode()
    )


def verify(plan, program):
    if not program:
        return
    rows = plan["landmarks"]
    if program["gallery"]:
        require(
            not any(
                r["type"] == "arcade" and r["name"] in program["gallery"] for r in rows
            ),
            "楼间连廊由分区建造，不得再占地",
        )
    for b in program["buildings"]:
        owners = [r for r in rows if r["name"] == b["name"] and r["type"] == "building"]
        require(len(owners) == 1, "仅保留一行含内部的整栋 building，name=" + b["name"])
        require(
            not any(
                r["name"] in b["rooms"]
                or (
                    r["name"].startswith(b["name"])
                    and r["name"] != b["name"]
                    and any(q in r["name"] for q in b["rooms"])
                )
                for r in rows
            ),
            "楼内分室不得占用额外地块",
        )


def prepare(flow, root, text, program, plan, book, propose, *, planned=None):
    """Compile before visual trials. Only keep ephemeral meshes outside the WIR."""
    run = flow.run
    result = {}
    for index, b in enumerate(program["buildings"]):
        exterior = b.get("exteriorOnly", False)
        target = next(
            (
                a
                for a in plan["landmarks"]
                if a["type"] == "building" and a["name"] == b["name"]
            ),
            None,
        )
        if not target:
            continue
        name = b["name"]
        assert name not in result
        branch = "occupied" + str(index)
        size = target["size"]
        before = set(run.tasks)
        task = run.part(
            root,
            "world",
            branch,
            name + (" · 逐层外观" if exterior else " · 内外联合建造"),
        )
        owner = next(iter(task.scope))
        item = dict(
            id=branch,
            name=name,
            size=size,
            count=target["count"],
            districtLevels=b["levels"],
            districtRooms=b["rooms"],
            requireInterior=not exterior,
            landmarkExterior=exterior,
            detail=b["quote"],
        )
        if name in (planned or {}):
            item["landmark"] = planned[name]
        try:
            require(flow.builder is not None, "未检测到 Blender")
            require(
                min(size[:2]) >= 7 and size[2] >= 2.8 * b["levels"] + 0.28,
                "已确认的外廓不足以分室",
            )
            guide = (
                dict(
                    scene=book.scene,
                    zoning=book.zoning,
                    building=book.types[name],
                    sharedMaterials={"wall": target["finish"]}
                    if target["finish"] in COLORS
                    else {},
                )
                if book
                else None
            )
            recipe, pair = architecture.design(
                flow, text, item, task, propose, owner=owner, guidance=guide
            )
            if not exterior:
                require(recipe.get("interiorVersion"), "未取得可核对的分室结果")
            run.deliver(
                task,
                task.brief(),
                {owner: digest(canonical([recipe["plan"], pair[0].id]))},
                uid(),
            )
            result[name] = recipe, pair
            run.log(
                "occupied_built",
                name=name,
                task=task.id,
                asset=pair[0].id,
                rooms=recipe["evidence"].get("interiorLevels"),
            )
        except Invalid as exc:
            run.check()
            if not recovery.recoverable(exc):
                raise
            run.release(root, before)
            reason = (
                "精建立面未通过，使用街区外观" if exterior else "分室未通过，暂保留外观"
            )
            run.warnings.append(name + " · " + reason + " · " + str(exc)[:144])
            run.log("occupied_deferred", name=name, reason=str(exc)[:220])
    return result


def place(world, name, entry, position, group, yaw):
    recipe, pair = entry
    key = "occupied_" + pair[0].id
    if key not in world.ready:
        world.define(key, None)
        world.ready[key] = pair
    return world.put(key, position, group, yaw=yaw, name=name, kind="item_landmark")


def measure(objects):
    out = []
    for o in objects:
        if o["kind"] != "item_landmark" or not (a := o["geometry"].get("architecture")):
            continue
        out.append(
            dict(
                instance=o["id"],
                name=o["name"],
                sizeM=a["sizeM"],
                levels=a["plan"]["levels"],
                doors=a["evidence"]["counts"].get("door", 0),
                rooms=[
                    dict(path=r["id"], name=r["name"], opening=r.get("opening", "door"))
                    for floor in a["subdivision"].values()
                    for r in floor
                ],
            )
        )
    return out
