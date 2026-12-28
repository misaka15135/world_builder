"""LightingRecheck-1. Local ENU metres, HFOV degrees. No transfer of approvals."""

from copy import deepcopy

import numpy as np

from . import (
    architecture,
    components,
    lighting_material,
    lighting_surface,
    lighting_trials,
)
from .common import Invalid, canonical, digest, require
from .geometry import Asset

VERSION = "LightingRecheck-1"
INVALIDATED = (
    "room_observation",
    "anonymous_views",
    "recognition",
    "layout_trial",
    "content_trial",
    "support",
    "use_routes",
    "activityEvidence",
    "fixture",
    "sight",
    "access",
    "handoff",
    "cross_review",
    "journey",
    "floor_review",
    "floor_evidence",
    "scene_check",
    "F",
)


def _one(events, kind, **filters):
    matches = [
        e
        for e in events
        if e["event"] == kind and all(e.get(k) == v for k, v in filters.items())
    ]
    require(len(matches) == 1, "缺少唯一的光材试验记录 " + kind)
    return matches[0]


def _bounds(mesh, path):
    start, n = mesh["components"]["spans"][path]
    xyz = np.reshape(mesh["positions"], (-1, 3))[mesh["indices"][start : start + n]]
    return [xyz.min(axis=0).tolist(), xyz.max(axis=0).tolist()]


def _projection(mesh, leaves, survey):
    masks = lighting_surface.masks(
        mesh, leaves, survey["camera"], watch=survey.get("watch", [])
    )
    return {
        k: dict(px=int(core.sum()), maskHash=digest(np.packbits(core).tobytes()))
        for k, (core, _) in masks.items()
    }


def _survey(rows, text, rooms):
    initial = _one(rows, "lighting_call", stage="survey")
    survey = initial["reply"]
    require(isinstance(survey, dict) and "keep" not in survey, "调查已停止或无效")
    if any(
        e.get("stage") == "survey_retry" or e["event"] == "lighting_survey_rejected"
        for e in rows
    ):
        rejected = _one(rows, "lighting_survey_rejected")
        retry = _one(rows, "lighting_call", stage="survey_retry")
        issues = lighting_trials.survey_issues(survey, text, rooms)
        require(
            issues
            and rejected.get("issues") == issues
            and rows.index(initial)
            < rows.index(rejected)
            < rows.index(retry)
            < rows.index(_one(rows, "lighting_observed", name="base")),
            "调查重选原因或顺序不符",
        )
        survey = retry["reply"]
        require(isinstance(survey, dict), "调查重选无效")
    return survey


def local(before, after, events, *, task, owner, text, locked=()):
    """Verify the selected real pair. Events must come from one trusted review call."""
    source = lighting_material.binding(before)
    old, new = before[1][0], after[1][0]
    rows = [
        e
        for e in events
        if e.get("task") == task
        and e.get("owner") == owner
        and e.get("source") == source
        and e.get("sourceAsset") == old.id
    ]
    result = _one(rows, "lighting_result")
    key = result["selected"]
    require(
        key != "base" and result.get("asset") == new.id and old.id != new.id,
        "没有与选案匹配的新实物",
    )
    a = lighting_material.inspect(before)
    rooms = lighting_trials.inventory(a)
    survey = _survey(rows, text, rooms)
    plan = _one(rows, "lighting_call", stage="plan")["reply"]
    decisions = [
        e["reply"]
        for e in rows
        if e["event"] == "lighting_call" and e["stage"] == "compare"
    ]
    comparison = _one(rows, "lighting_comparison", name=key)
    require(
        decisions
        and decisions[-1].get("select") == key
        and plan["focus"] == comparison["focus"]
        and plan["reference"] == comparison["reference"]
        and result["trials"][key] == comparison["after"]
        and result["trials"]["base"] == comparison["before"],
        "采用稿与代理决定或对照记录不符",
    )
    change = comparison["after"]["change"]
    path, color = change["path"], change["color"]
    lighting_trials.validate_survey(survey, rooms, a, text)
    locked = tuple(locked)
    require(all(k in a.index.nodes for k in locked), "禁改路径已变")
    leaves = lighting_material.catalog(a, survey["groups"], text, locked)
    require(path in leaves and color in leaves[path]["choices"], "叶件不可写")
    b = lighting_material.inspect(after, expected_overrides={path: {"color": color}})

    def parameters(recipe):
        return {k: v for k, v in recipe.items() if k not in ("overrides", "evidence")}

    require(
        parameters(before[0]) == parameters(after[0])
        and components.difference(a, b) == [path]
        and old.mesh["components"]["nodes"] == new.mesh["components"]["nodes"],
        "建筑参数、构件关系或未选叶发生变化",
    )
    geometry = lighting_material.check_geometry(old, new)
    frames = [_one(rows, "lighting_observed", name=name) for name in ("base", key)]
    settings = frames[0]["settings"]
    require(
        settings.get("blender")
        and settings == frames[1]["settings"]
        and settings
        == dict(
            lighting_surface.conditions(survey["camera"]), blender=settings["blender"]
        ),
        "光材对照的机位、曝光或渲染参数不匹配",
    )
    projection = _projection(old.mesh, leaves, survey)
    require(
        projection == _projection(new.mesh, leaves, survey)
        and projection[path]["px"] >= 12,
        "试稿投影位置变化或实测像素不足",
    )
    for frame, asset, side in zip(frames, (old, new), ("before", "after")):
        require(
            frame["asset"] == asset.id
            and frame["surfaces"][plan["focus"]] == comparison[side]["focus"]
            and all(
                frame["surfaces"][k]["px"] == v["px"] for k, v in projection.items()
            ),
            "画面与实物或遮挡投影不匹配",
        )
    require(
        frames[1]["surfaces"][path] == comparison["after"]["changed"], "试改叶读数已变"
    )
    group = path.rpartition("/")[0]
    nearby = {
        k: dict(
            material=row["material"],
            boundsM=_bounds(old.mesh, k),
            medianY=[f["surfaces"][k].get("y10_50_90", [None] * 3)[1] for f in frames],
            **projection[k],
        )
        for k, row in leaves.items()
        if k != path and k.rpartition("/")[0] == group
    }
    return dict(
        version=VERSION,
        task=task,
        owner=owner,
        source=source,
        sourceAsset=old.id,
        trialAsset=new.id,
        selected=key,
        path=path,
        fromMaterial=leaves[path]["material"],
        toMaterial=color,
        boundsM=_bounds(new.mesh, path),
        siblings=nearby,
        geometryHash=digest(canonical(geometry)),
        leafCount=len(geometry),
        projectionHash=digest(canonical(projection)),
        target=projection[path],
        focus=plan["focus"],
        reference=plan["reference"],
        targetReadings=[e["surfaces"][path] for e in frames],
        settings=settings,
        imageHashes=[e["imageHash"] for e in frames],
        rgbHashes=[e.get("rgbHash") for e in frames],
        frame="building-local ENU m, HFOV deg, pixels",
        quotes=survey["quotes"],
        status="pending_floor_review",
        invalidated=list(INVALIDATED),
    )


def _draft(built):
    c, asset, slots, _ = built
    require(
        not (c.overrides or c.sheltered or c.sky_ports), "暂不叠加覆盖、敞廊或楼间端口"
    )
    # Only construction parameters. Prior review records must never enter the new draft.
    recipe = deepcopy(
        dict(
            version=architecture.VERSION,
            componentVersion=components.VERSION,
            plan=c.p,
            sizeM=c.size,
            clearanceM=c.clearance,
            fittings=c.fittings,
            strategy=dict(facade=c.motif, elevation=c.elevation),
            subdivision=c.subdivision,
            repeatLimits=c.repeat_limits,
            arrival=c.arrival,
            **(dict(publicFacade=c.public_profile) if c.public_profile else {}),
            streetFront=c.frontage,
            overrides={},
        )
    )
    require(digest(canonical(asset.mesh)) == asset.id, "首层原始网格已变化")
    bound = components.attach(c, asset)
    require("components" not in asset.mesh or asset.id == bound.id, "首层原稿绑定已变")
    return recipe, (bound, list(slots))


def before_floor(run, task, owner, text, built, builder, *, locked=()):
    """Called within the existing owner grant. Return None or (review input, local record)."""
    run.check()
    if (
        not getattr(run.model, "lighting_review", False)
        or not getattr(run.model, "floor_review", False)
        or getattr(run, "edit_target", None)
        or run.approved_changes
    ):
        return None
    try:
        require(
            run.tasks.get(task.id) is task
            and task.state == "active"
            and owner in task.scope - task.delegated,
            "首层试改写域已变",
        )

        def unreviewed(asset_id=None):
            require(
                not any(
                    e["event"] == "floor_evidence"
                    and (
                        e.get("task") == task.id
                        or (asset_id and e.get("assetHash") == asset_id)
                    )
                    for e in run.events
                ),
                "已有首层验收，不能后置套用",
            )

        unreviewed()
        original = _draft(built)
        unreviewed(original[1][0].id)
        locked = tuple(locked)
        start = len(run.events)
        calls = len(run.calls)
        trial = lighting_trials.review(
            run, task, owner, text, original, builder, locked=locked
        )
        run.check()
        for call in run.calls[calls:]:
            error = call.get("error", "")
            if call.get("task") == task.id and error.startswith(
                ("拒绝", "动作未获授权", "鉴权", "访问被拒")
            ):
                raise Invalid(error)
        if trial is original:
            return None
        record = local(
            original,
            trial,
            run.events[start:],
            task=task.id,
            owner=owner,
            text=text,
            locked=locked,
        )
        recipe, (asset, slots) = trial
        c = components.restore(deepcopy(recipe))
        # Match the unbound architecture.realize format consumed by floor_review.inspect.
        mesh = {k: v for k, v in asset.mesh.items() if k != "components"}
        raw = Asset(mesh, asset.tool, asset.parameters, asset.version)
        require(components.attach(c, raw).id == asset.id, "首层待验稿无法重绑")
        run.check()
        require(
            task.state == "active"
            and run.tasks.get(task.id) is task
            and owner in task.scope - task.delegated
            and lighting_material.binding(_draft(built)) == record["source"],
            "首层原稿已过期",
        )
        unreviewed(original[1][0].id)
        record.update(sourceRaw=built[1].id, trialRaw=raw.id)
        run.log("lighting_recheck", **record)
        return (c, raw, slots, recipe["evidence"]), record
    except (ValueError, KeyError, IndexError) as exc:
        run.check()
        if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
            raise
        run.log(
            "lighting_recheck",
            version=VERSION,
            task=task.id,
            owner=owner,
            status="rejected",
            reason=str(exc)[:200],
            **(
                {"geometryMismatch": exc.details}
                if isinstance(exc, lighting_material.GeometryMismatch)
                else {}
            ),
        )
        return None
