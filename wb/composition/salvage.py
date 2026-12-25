"""Validated alternatives. They stay local until confirmed and reviewed."""

from wb.common import Invalid, require

from . import recovery


def envelope(item):
    """A stepped facade with a plinth, piers, windows and recessed entrance."""
    w, d, h = item["size"]
    floors = min(12, max(1, round(h / 3.8)))
    cols = min(8, max(1, round(w / 4)))
    rows = [
        ["box", "stone", 50, 50, 3, 100, 100, 6],
        ["box", "limestone", 50, 53, 49, 96, 90, 86],
        ["box", "slate", 50, 50, 96, 100, 100, 8],
        ["panel", "bronze", 50, 5, 11, 15, 10, 16],
        ["frame", "brass", 50, 3, 11, 18, 6, 18],
        ["box", "stone", 50, 5, 20, 22, 10, 2],
    ]
    for i in range(cols):
        x = (i + 0.5) * 100 / cols
        unit = ["facade", "cobalt", x, 7, 23 + 31 / floors, 68 / cols, 2, 56 / floors]
        if floors > 1:
            unit.append(["z", floors, 62 / floors])
        rows.append(unit)
    return rows


def substitute(flow, item, compile_group, exc, *, open_floor=None):
    run = flow.run
    k = item["id"]
    if not run.choose or not recovery.recoverable(exc):
        raise exc
    is_house = "building" in item["features"]
    alternatives = {}
    plans = {}
    options = {}
    if is_house and open_floor:
        try:
            alternative = open_floor()
        except Invalid as error:
            run.check()
            if not recovery.recoverable(error):
                raise
        else:
            options["use_plan"] = (
                f"保留已试建的 {alternative[0]['plan']['levels']} 层住宅和楼板，采用逐层开放内部，不保留独立分室及原家具要求"
            )
            alternatives["use_plan"] = alternative
            plans["use_plan"] = item["features"]
    if is_house:
        proposals = [
            (
                "shell",
                "保留尺寸，改用有窗格、基座和门廊的外观模型，暂不生成内部",
                envelope(item),
                {"box": 1},
            )
        ]
    else:
        proposals = [
            (
                "simplify",
                "保留尺寸、数量和关键工具，采用简化装配",
                recovery.fallback_shape(item),
                item["features"],
            )
        ]
    proposals.append(
        (
            "mass",
            "保留尺寸、数量与位置，仅以带饰边的体块占位",
            [
                ["box", "stone", 50, 50, 50, 96, 96, 96],
                ["box", "iron", 50, 50, 1, 100, 100, 2],
                ["frame", "brass", 50, 50, 99, 100, 100, 2],
            ],
            {"box": 1},
        )
    )
    for code, description, ops, features in proposals:
        try:
            plan, pairs = compile_group(
                dict(parts=ops), {k: dict(item, features=features)}, run.check
            )
        except Invalid:
            run.check()
            continue
        options[code] = description
        alternatives[code] = (plan[k], pairs[k])
        plans[code] = features
    require(alternatives, str(exc))
    decision = run.alternative(
        item["name"] + " · 局部修复",
        str(exc)[:300],
        dict(options, retry="保留其他进度，重新委派本项"),
        sizeM=item["size"],
    )
    if decision == "retry":
        return None
    run.warnings.append(item["name"] + " · " + options[decision])
    run.log(
        "substitution",
        prototype=k,
        mode=decision,
        required=item["features"],
        effective=plans[decision],
    )
    return alternatives[decision]
