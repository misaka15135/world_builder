"""MapSurvey-1. Measure the delivered court and approach in final WIR ENU metres."""

import numpy as np
import shapely as sh

from wb.common import require, vector


def survey(value, vertices, game):
    cfg = value.data["settings"]
    program = cfg.get("mapProgram")
    if not program:
        return {}
    require(
        isinstance(program, dict) and program.get("version") == "MapProgram-1",
        "地图实建计划版本无效",
    )
    recipe = cfg.get("parametric", {})
    plan = recipe.get("plan", {})
    spec = plan.get("compound")
    actual = program.get("court")
    require(bool(spec) == bool(actual), "主建筑群未落实到地块")
    if not spec:
        return {}
    role = spec["role"]
    zone = recipe["zones"][role]["precinct"]
    require(
        isinstance(actual, dict)
        and actual.get("role") == role
        and spec["style"] == zone["style"]
        and spec["courts"] == zone["courts"],
        "建筑群与审批的分区、形制或进深不一致",
    )
    objects = {o["id"]: o for o in value.data["objects"]}
    ids = actual.get("parts")
    parts = zone["parts"]
    require(
        isinstance(ids, list)
        and len(ids) == len(parts)
        and len(set(ids)) == len(ids)
        and all(
            key in vertices
            and objects[key]["kind"] == "item_precinct" + part["kind"].title()
            and objects[key]["parentId"] == "group_" + role
            for key, part in zip(ids, parts)
        ),
        "组团构件缺失或不在指定分区",
    )
    halls = [i for i in ids if objects[i]["kind"] == "item_precinctHall"]
    gates = [i for i in ids if objects[i]["kind"] == "item_precinctGate"]
    require(
        len(halls) == 1 and len(gates) == spec["courts"], "主建筑或通行门数与方案不符"
    )
    vertices_list = [vertices[k] for k in ids]
    lo = np.min([p.min(0) for p in vertices_list], axis=0)
    hi = np.max([p.max(0) for p in vertices_list], axis=0)
    hall = vertices[halls[0]]
    entry = next((p for p in game["places"] if p["id"] == role), None)
    walk = next((r for r in game["routes"] if r["id"] == "walk"), None)
    axis = actual.get("axisM")
    require(
        entry
        and entry["object"] == halls[0]
        and walk
        and isinstance(axis, list)
        and len(axis) == len(gates) * 2
        and all(vector(p) for p in axis),
        "主楼、连续步行路线或庭院轴线缺失",
    )
    approach = actual.get("approachM", [])
    require(
        isinstance(approach, list) and all(vector(p) for p in approach),
        "建筑群坡道坐标无效",
    )
    chain = np.array([entry["pointM"], *approach, *axis])
    path = np.array(walk["pointsM"])
    require(
        any(
            np.allclose(path[i : i + len(chain)], chain, atol=0.01, rtol=0)
            for i in np.flatnonzero(np.linalg.norm(path - chain[0], axis=1) < 0.01)
            if i + len(chain) <= len(path)
        ),
        "主路线未按顺序进入院落",
    )
    previous = entry["pointM"][1]
    for key, point, arrival in zip(gates, axis[::2], axis[1::2], strict=True):
        bottom, top = vertices[key].min(0), vertices[key].max(0)
        mid = (bottom + top) / 2
        require(
            np.linalg.norm(mid[:2] - point[:2]) < 0.1
            and previous < bottom[1]
            and top[1] < arrival[1] < hall[:, 1].min()
            and abs(arrival[0] - mid[0]) < 0.1,
            "门洞不在主路上或路线未到达门后庭院",
        )
        previous = arrival[1]
    require(
        sh.box(*lo[:2], *hi[:2]).contains(sh.Point(axis[-1][:2])),
        "步行终点未抵达主楼前院",
    )
    ascent = round(float(lo[2] - min(z for y, z in game["verticalProfileM"])), 3)
    if spec["high"]:
        require(ascent > 0, "未落实地标高地")
    return dict(
        court=dict(
            version="MapSurvey-1",
            role=role,
            components=len(ids),
            style=spec["style"],
            courts=len(gates),
            gateObjects=gates,
            mainObject=halls[0],
            sizeM=(hi - lo).round(3).tolist(),
            mainSizeM=np.ptp(hall, axis=0).round(3).tolist(),
            ascentM=ascent,
            arrivalM=axis[-1],
            limits="按实建门楼、主楼外廓和已验步行轨迹检查进院顺序。未验证任意视点的遮挡或引擎寻路。",
        )
    )
