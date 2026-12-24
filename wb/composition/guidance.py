"""Composition design briefs. Site coordinates are ENU metres, zones are percentages."""

from wb.common import canonical, digest, uid
from wb.tasks import parallel
from wb.urban.handbook import Handbook

from .plan import LAYOUT, InsufficientSpace, fit_layout


def prepare(flow, p, text, specs):
    if not getattr(flow.run.model, "architecture_guides", False):
        return None
    keys = [k for k, item in specs.items() if "building" in item["features"]]
    if not keys:
        return None
    book = Handbook(flow, p, text)
    from wb.common import require
    from wb.parametric.kit import COLORS

    from .flow import propose

    def validate(r):
        if isinstance(r, dict):
            names = {v.lower(): k for k, v in COLORS.items()}
            r = {
                k: names.get(v.lstrip("#").lower(), v) if isinstance(v, str) else v
                for k, v in r.items()
                if v not in (None, "")
            }
        require(
            isinstance(r, dict)
            and all(
                k in ("roofColor", "wall", "accent")
                and isinstance(v, str)
                and v in COLORS
                for k, v in r.items()
            ),
            "仅允许共享屋面、墙面和线脚的色板编号",
        )
        return r

    book.data["sharedMaterials"] = propose(
        flow.run,
        "C",
        "propose",
        '仅按 {"roofColor":"slate","wall":"ivory","accent":"red"} 的键值格式返回部分或全部字段，值必须为英文材质名，禁止输出 colors 或嵌套对象。tile 是橙红色而 slate 是深青灰色。根据用户原意和已确认的场景风格提取所有建筑必须共用的明确颜色。只返回需要统一的字段，roofColor 为屋面、wall 墙身、accent 柱与线脚，值为 colors 中最接近的 sRGB 色号名称。无共用颜色返回空对象。不得推断未指定的色彩，若单体要求互异须省略该字段。',
        dict(intent=text, style=p["style"], colors=COLORS),
        validate,
        alternative=lambda _: {},
    )

    def draft(k):
        item = specs[k]
        return book.draft("建筑", item["name"] + " · " + item["detail"], book.scene)

    book.types = dict(zip(keys, parallel(draft, keys)))
    return book


def districts(book, p, site, specs, propose):
    if not book or not book.precise:
        return {}
    run = book.flow.run
    root = run.delegate(
        None, "组合场景分区规划", ["zones"], digest(canonical([p, site]))
    )
    regions = {}
    for k, item in specs.items():
        regions.setdefault(item["region"], {})[k] = item

    def design(pair):
        region, local = pair
        task = run.part(root, "zones", "area_" + region, "分区规划 · " + region)

        def check(reply):
            fit_layout(p, local, reply, run.check)
            return reply["zones"]

        from .recovery import zones

        def retry_local(exc):
            default = zones(local)
            try:
                return check(default)
            except InsufficientSpace as conflict:
                # Only D has the whole site and may request a change of bounds.
                run.log("defer_layout", region=region, reason=str(conflict))
                return default["zones"]

        result = propose(
            run,
            "E",
            "propose",
            LAYOUT
            + " 本轮仅独立安排本区 specs 的落点，不决定立面、层数、屋顶。其他分区由 D 协调。",
            dict(
                intent=book.text,
                site=site,
                sizeM=p["size"],
                region=region,
                specs=local,
                sceneGuide=book.scene,
                zoningGuide=book.zoning,
            ),
            check,
            task,
            alternative=retry_local,
        )
        run.deliver(task, task.brief(), {next(iter(task.scope)): result}, uid())
        return result

    result = {
        k: v for rows in parallel(design, regions.items()) for k, v in rows.items()
    }
    run.deliver(root, root.brief(), {"zones": result}, uid())
    return result


def jobs(specs, network):
    # Reserve one object writer each for planning, assembly and (if present) roads.
    capacity = 5 if network else 6
    ordered = sorted(
        specs,
        key=lambda k: ("building" not in specs[k]["features"], specs[k]["region"]),
    )
    groups = []
    for i, k in enumerate(ordered):
        if i < capacity:
            groups.append(dict(name=specs[k]["name"], ids=[]))
        groups[i % capacity]["ids"].append(k)
    return groups
