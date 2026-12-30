"""C2 scene workflow. All actions use local, typed contracts."""

import json
import math
import re
import threading
from collections import Counter
from copy import deepcopy
from time import monotonic

from . import access, architecture, interior_design, object_edit, static_building
from .common import Invalid, canonical, digest, fields, number, require, uid, vector
from .composition import flow as composition
from .composition import passage, skywalk
from .composition.plan import GUIDE as COMPOSE_GUIDE
from .geometry import DEFAULT_RING, PALETTE, Asset, basic, check_input, material
from .library import WebSearch
from .model import safe_text
from .parametric import flow as detailed
from .parametric.kit import surface
from .parametric.plan import GUIDE, VERSION
from .scene import Conflict, Scene, SceneCheck, empty_object, table, trs
from .study import SKILL, SkillStudy, review
from .tasks import Scheduler, parallel

EXAMPLE = "设计 8 × 6 × 5 米研究室，南门正中留宽 2 米、深 4 米、净高 2.5 米的通道。三盏黄铜环灯，中心线半径 0.30 米、管半径 0.04 米、下垂 1.80 米、6 根肋。北墙两个书架，另放两张桌子、两把椅子。"
PLAN = dict(
    name="研究室",
    size=[8, 6, 5],
    aisle=[2, 4, 2.5],
    lampCount=3,
    ring=DEFAULT_RING,
    fixedDrop=True,
    furniture=[
        dict(tool="shelf", name="书架", count=2, size=[2, 0.42, 2.3], color="walnut"),
        dict(tool="desk", name="书桌", count=2, size=[1.5, 0.78, 0.78], color="oak"),
        dict(tool="chair", name="椅子", count=2, size=[0.55, 0.55, 0.92], color="teal"),
    ],
    problem="",
)
COLORS = list(PALETTE)
SLOTS = {
    "shelf": ["ink", "clay", "sage", "linen", "teal"],
    "desk": ["ink"],
    "chair": ["walnut"],
    "hanging_ring": ["bronze"],
}


def validate_plan(p, catalog):
    fields(p, "name size aisle lampCount ring fixedDrop furniture problem")
    require(p["problem"] == "", "要求冲突或超出能力 " + str(p["problem"]))
    require(
        isinstance(p["name"], str)
        and vector(p["size"], 3, 1, 100)
        and vector(p["aisle"], 3, 0, 100),
        "房间或通道尺寸无效",
    )
    require(all(a <= b for a, b in zip(p["aisle"], p["size"])), "通道大于房间")
    require(
        type(p["lampCount"]) is int
        and 0 <= p["lampCount"] <= 100
        and type(p["fixedDrop"]) is bool,
        "灯数或下垂限制无效",
    )
    check_input("hanging_ring", p["ring"])
    require(isinstance(p["furniture"], list), "陈设清单无效")
    for f in p["furniture"]:
        fields(f, "tool name count size color")
        require(
            isinstance(f["name"], str)
            and type(f["count"]) is int
            and 1 <= f["count"] <= 100
            and f["color"] in COLORS,
            "陈设规格错误",
        )
        if f["tool"] in catalog:
            require(
                catalog[f["tool"]]["parameters"].get("size") == f["size"],
                "命名资产尺寸固定",
            )
        else:
            require(
                f["tool"] in ("box", "desk", "chair", "shelf", "cylinder"), "未登记构件"
            )
            check_input(f["tool"], dict(size=f["size"]))


def attach(o, a, slots, recipes, trial=None):
    o.update(assetRef=a.id, materialSlots=slots)
    if trial:
        ref = "r" + digest(canonical([a.id, slots, trial]))[:16]
        recipes[ref] = dict(
            id=ref,
            skillRef=SKILL,
            tool=a.tool,
            toolVersion=a.version,
            parameters=a.parameters,
            material=slots[0],
            verificationRef=trial,
            resultAssetRef=a.id,
            segments=[96, 20],
            chordErrorM=a.parameters["ring_radius_m"] * (1 - math.cos(math.pi / 96)),
        )
        o["geometry"] = dict(type="recipe", ref=ref)
    elif a.tool in ("box", "cylinder"):
        o["geometry"] = dict(
            type="primitive", shape=a.tool, sizeM=a.parameters["size"], pivot="base"
        )
    else:
        o["geometry"] = dict(type="instance" if a.tool != "hanging_ring" else "mesh")


def templates(plan):
    w, d, h = plan["size"]
    count = plan["lampCount"]
    result = {}
    for j in range(count):
        i = f"lamp_{j + 1:02}"
        cols = min(count, max(3, math.ceil(math.sqrt(count))))
        x = w / 2 if j == 0 else (j % cols + 0.5) * w / cols
        if count == 3:
            x = [w * 0.5625, w * 0.235, w * 0.8][j]
        result[i] = dict(
            name="黄铜环灯",
            tool="hanging_ring",
            p=plan["ring"],
            color="brass",
            pos=[x, round(d * (j // cols + 0.58) / math.ceil(count / cols), 3), 0],
        )
    seq = Counter()
    for f in plan["furniture"]:
        tool = f["tool"]
        for j in range(f["count"]):
            seq[tool] += 1
            k = tool + "_" + str(seq[tool]).zfill(2)
            x = w * (j + 0.5) / f["count"]
            y = {
                "shelf": d - f["size"][1] / 2,
                "desk": d * 0.47,
                "chair": d * 0.31,
            }.get(tool, d * 0.72)
            result[k] = dict(
                name=f["name"],
                tool=tool,
                p=dict(size=f["size"]),
                color=f["color"],
                pos=[x, y, 0],
            )
    return result


class TimedBuilder:
    """Record actual tool invocations separately from planning and user approval."""

    def __init__(self, builder, timing):
        self.builder = builder
        self.timing = timing

    def __getattr__(self, name):
        return getattr(self.builder, name)

    def build(self, *args, **kwargs):
        with self.timing.measure("geometryMs"):
            return self.builder.build(*args, **kwargs)

    def architecture(self, *args, **kwargs):
        with self.timing.measure("geometryMs"):
            return self.builder.architecture(*args, **kwargs)


class CreationFlow:
    def __init__(
        self,
        project,
        lib,
        model,
        builder,
        confirm=lambda plan: True,
        web=False,
        *,
        asset_library=None,
    ):
        self.project = project
        self.asset_library = asset_library
        self.lib = lib
        self.run = Scheduler(model, project.base)
        self.builder = (
            TimedBuilder(builder, self.run.timing) if builder is not None else None
        )
        self.web = WebSearch(lambda: web and lib.data["web"] and self.run.active())
        self.study = SkillStudy(self)
        self.confirm = confirm
        self.catalog = {
            k: v
            for k, v in lib.data["assets"].items()
            if v.get("placement") == "base"
            or not v["tool"].startswith(("showcase.", "compose.", "game."))
        }
        self.assets = dict(project.value.assets) if project.value else {}
        self.cache_lock = threading.RLock()
        self.owners = {}

    def cancel(self):
        self.run.cancel()

    def execute(
        self,
        text,
        target=None,
        study=None,
        source=None,
        component=None,
        *,
        locate=False,
    ):
        require(
            not locate or not target and not component and study is None,
            "定位与明确目标不可混用",
        )
        self.component = component
        self.component_evidence = None
        run = self.run
        pr = self.project
        with pr.guard:
            require(
                not pr.running
                and pr.base == run.base
                and (
                    not pr.candidate
                    and source is None
                    or pr.candidate
                    and source == pr.candidate.id
                    and (target or locate)
                    and study is None
                ),
                "已有活动任务、候选或基准失效",
            )
            self.source = pr.candidate.value if source else None
            if self.source:
                self.assets = dict(self.source.assets)
                run.log("refine", candidate=source, target=target)
            pr.running = run.id
        try:
            run.check()
            run.approved_changes = None
            if study is not None:
                return self.study.ensure(study)
            require(0 < len(safe_text(text).strip()) <= 4000, "请输入 1 至 4000 个字符")
            if locate:
                from .locate import Unresolved, resolve

                try:
                    if self.source is None:
                        # Resolve and edit the same verified revision. Project.offer
                        # rechecks the disk even if this took several model turns.
                        self.source = pr.formal()[1]
                        self.assets = dict(self.source.assets)
                    choice = resolve(run, self.source, text, pr.candidate)
                except Unresolved as exc:
                    run.check()
                    run.log("unresolved", reason=str(exc))
                    run.conclusion = dict(
                        state="unchanged", changes=0, stage=run.stage, message=str(exc)
                    )
                    return None
                target, self.component = choice.owner, choice.component
            if target:
                run.edit_target = target
                from .finish_brief import AlreadyApplied

                try:
                    value, hard = self.edit(text, target)
                except AlreadyApplied as exc:
                    run.check()
                    run.log("unchanged", target=target, reason=str(exc))
                    run.conclusion = dict(
                        state="unchanged", changes=0, stage=run.stage, message=str(exc)
                    )
                    return None
                except (composition.KeepExisting, Invalid) as exc:
                    run.check()
                    if isinstance(exc, Invalid):
                        if not (run.choose and str(exc).startswith("责任 E 未通过")):
                            raise
                        run.alternative(
                            "责任审核未通过，未写入修改",
                            str(exc)[:240],
                            dict(keep="保留原场景与输入，返回调整要求"),
                        )
                    run.log("unchanged", target=target, reason=str(exc))
                    run.conclusion = dict(
                        state="unchanged", changes=0, stage=run.stage, message=str(exc)
                    )
                    return None
            else:
                if run.resume_home and run.choose:
                    from .checkpoint import Checkpoint

                    run.checkpoint = Checkpoint(run, text)
                from .external_scene import discover
                from .game_map import eligible

                if not eligible(text):
                    if not self.builder and re.search(
                        r"(?<!不)(?:使用|采用|借助|用)\s*Blender|(?:精细|高细节)建筑|真实(?:门窗|窗)洞口",
                        text,
                        re.I,
                    ):
                        raise Invalid("请先在配置中检测 Blender，再创建精细建筑或实物")
                    discover(self, text)
                value, hard = self.generate(text)
            if value.data["settings"].get("generator") == composition.VERSION:
                from .composition import surfaces

                prior = self.source.data if self.source else pr.doc["scene"]
                with run.timing.measure("resourceMs"):
                    surfaces.bind(value, prior if target else None)
            try:
                with run.timing.measure("geometryMs"):
                    evidence = SceneCheck().run(value)
            except Conflict as e:
                if (
                    not target
                    and value.data["settings"].get("generator") == composition.VERSION
                ):
                    value, evidence = composition.rearrange(run, value, e, text)
                else:
                    value = self.repair(value, e, target, hard)
                    with run.timing.measure("geometryMs"):
                        evidence = SceneCheck().run(value)
            external = None
            if not target and value.data["settings"].get("generator") != "GameMap-1":
                from .external_scene import integrate

                value, evidence, external = integrate(self, value, evidence, text)
            changes = value.diff(
                self.source.data if self.source else pr.doc["scene"], target
            )
            run.log("scene_check", evidence=evidence, changes=changes)
            if value.data["settings"].get("generator") in (
                VERSION,
                "Showcase-1",
                "Urban-1",
                "Habitat-1",
                "OpenLand-1",
                "GameMap-1",
                composition.VERSION,
            ):
                context = detailed.compact_review(value, evidence, changes, target)
                context.update(intent=text, target=target)
            else:
                context = dict(
                    intent=text,
                    target=target,
                    changes=changes,
                    evidence=evidence,
                    objects={
                        o["id"]: [o["name"], o["kind"], o["materialSlots"][:1]]
                        for o in value.data["objects"]
                    },
                    recipes={
                        o["id"]: value.assets[o["assetRef"]].parameters
                        for o in value.data["objects"]
                        if o["kind"] == "hanging_lamp"
                    },
                    reserved=value.data["constraints"],
                    settings=value.data["settings"],
                )
            # Verify the final triangles, not just the dimensions proposed by A.
            for obj in value.data["objects"]:
                architecture_data = obj["geometry"].get("architecture", {})
                if not architecture_data.get("landmarkMassing"):
                    continue
                from .landmark_proof import floor_proof
                from .section_proof import section_proof

                facts = section_proof(value, obj)
                if facts:
                    proof = (
                        context["evidence"]
                        .setdefault("landmarkProof", {})
                        .setdefault(obj["id"], {})
                    )
                    proof["section"] = facts
                    if "floors" not in proof:
                        proof["floors"] = floor_proof(value, obj)
                    if units := architecture_data["evidence"].get("stockUnits"):
                        proof["editableStockGroups"] = units
                    run.log(
                        "landmark_section_verified", object=obj["id"], measured=facts
                    )
            from . import assembly_faces

            for observed in assembly_faces.world_evidence(value):
                run.log("assembly_world", **observed)
            if external:
                if external.get("room"):
                    from .room_studio import inventory

                    context["roomReview"] = external["room"]
                    context["externalPlacement"] = inventory(external)
                else:
                    context["externalPlacement"] = external
            if self.component_evidence:
                context["componentEdit"] = self.component_evidence
            if target:
                from .finish_brief import retained

                if palette := retained(value, changes):
                    context["finishPalette"] = palette
            if not target and getattr(self, "fitted_set", False):
                from .composition.measured import observe

                if view := observe(run, value, evidence, text):
                    context["sceneView"] = view
            pending = []
            required_journey = []
            coverage = []
            if not target:
                from . import review_signals

                trail = review_signals.final_trail(run, value)
                if trail:
                    context["trailAccess"] = trail
                    pending.append("场地步道 · " + trail["limit"])
                live = {o["assetRef"] for o in value.data["objects"]}
                prior = {
                    m["priorMesh"]
                    for o in value.data["objects"]
                    for m in (o["geometry"].get("architecture") or {}).get(
                        "libraryOmissions", []
                    )
                }
                observations = []
                for event in run.events:
                    if (
                        event["event"] != "floor_evidence"
                        or event["assetHash"] not in live | prior
                    ):
                        continue
                    record = dict(event["review"])
                    if not run.approved_changes and context.get("evidence", {}).get(
                        "landmarkProof"
                    ):
                        from . import landmark_proof

                        obj = next(
                            (
                                o
                                for o in value.data["objects"]
                                if o["assetRef"] == event["assetHash"]
                                and o["name"] == event["building"]
                            ),
                            None,
                        )
                        if obj is not None:
                            try:
                                followup = landmark_proof.reconsider(
                                    run, value, obj, record, text
                                )
                            except (Invalid, OSError) as exc:
                                run.check()
                                if str(exc).startswith(
                                    ("拒绝", "鉴权", "访问被拒", "动作未获授权")
                                ):
                                    raise
                                run.log(
                                    "landmark_room_unresolved", reason=str(exc)[:180]
                                )
                                followup = None
                            if followup:
                                run.log("landmark_room_verification", **followup)
                                observations.append(
                                    dict(
                                        query=record["query"],
                                        building=event["building"],
                                        verifiedGroups=followup,
                                    )
                                )
                                continue
                    if not run.approved_changes:
                        for gap in review_signals.floor_gaps(record, text):
                            coverage.append(
                                dict(
                                    asset=event["assetHash"],
                                    building=event["building"],
                                    reason=gap,
                                )
                            )
                    quality = record.pop("assessment", {})
                    if record.get("revision") == 0 or quality.get("decision") in (
                        "uncertain",
                        "repair",
                    ):
                        reason = (
                            (
                                "试案未采纳，需复核入口至使用面的通行与观察"
                                if record.get("access")
                                else "试案未采纳，需复核入口视线"
                            )
                            if record.get("revision") == 0
                            else quality["reason"]
                        )
                        pending.append(
                            event["building"] + " · 首层抽查待复核 · " + reason[:320]
                        )
                    if event["assetHash"] in prior:
                        pending.append(
                            event["building"]
                            + " · 主体替换后原首层抽查已过期，不能证实新通行或视线。"
                        )
                        if event["assetHash"] not in live:
                            continue
                    observations.append(
                        dict(access.decision_input(record), building=event["building"])
                    )
                if observations:
                    from . import journey

                    required_journey = journey.failure(observations)
                    context["floorObservations"] = observations[:2]
                if coverage:
                    context["incompleteChecks"] = coverage
                    run.log("incomplete_checks", checks=coverage)
                if pending:
                    context["pendingReviews"] = list(pending)
            if run.warnings:
                context["confirmedAlternatives"] = list(run.warnings)
            while True:
                try:
                    assessment = review(run, context)
                    defects = context.get("roomReview", {}).get("problems", [])
                    require(not defects, "整室复测待解决 · " + "、".join(defects))
                    require(
                        not required_journey,
                        "空间复核未通过 " + "、".join(required_journey),
                    )
                    require(
                        not coverage,
                        "实物复核证据不完整 · "
                        + "、".join(g["reason"] for g in coverage),
                    )
                    if assessment.get("suggestions"):
                        run.log("review_suggestions", items=assessment["suggestions"])
                    break
                except Invalid as exc:
                    run.check()
                    if not run.choose or str(exc).startswith(
                        ("拒绝", "动作未获授权", "鉴权", "访问被拒")
                    ):
                        raise
                    decision = run.alternative(
                        "本地几何已通过，F 复核有待解决的问题",
                        str(exc)[:420],
                        dict(
                            retry="保留已构建的结果，重新复核",
                            draft="保留为带提示的候选，稍后继续修改",
                        ),
                    )
                    if decision == "draft":
                        assessment = {}
                        run.warnings.append("F 未通过或未完成：" + str(exc)[:360])
                        break
            with run.lock:
                run.check()
                run.warnings.extend(required_journey)
                run.warnings.extend(pending)
                run.warnings[:] = list(dict.fromkeys(run.warnings))
                run.stage = "校验候选与项目基准"
                candidate = pr.offer(
                    run.base, value, target, run.id, source, component=self.component
                )
                if run.checkpoint:
                    run.checkpoint.clear()
                if not target and getattr(run.model, "architecture_guides", False):
                    from .urban.handbook import remember

                    try:
                        remember(self, value)
                    except OSError:
                        run.warnings.append("项目技能缓存写入失败，方案仍保存在候选中")
                if assessment.get("suggestions"):
                    pr.candidate.evidence["suggestions"] = assessment["suggestions"]
                if run.warnings:
                    pr.candidate.evidence["warnings"] = list(run.warnings)
                run.conclusion = dict(
                    state="candidate",
                    id=candidate,
                    changes=len(changes),
                    **({"resolved": run.resolved} if locate else {}),
                )
                return candidate
        except Exception as exc:
            run.conclusion = dict(
                state="failed" if run.active() else "cancelled",
                stage=run.stage,
                error=str(exc)[:500],
            )
            raise
        finally:
            with pr.guard:
                pr.running = None

    def named_asset(self, item):
        with self.cache_lock, self.run.timing.measure("resourceMs"):
            asset = self.lib.load_asset(item)
            if item.get("materials"):
                self.assets.update(self.lib.load_textures(item))
            self.assets[asset.id] = asset
        self.run.log("named", asset=asset.id)
        return asset

    def _require_ring(self, parameters):
        require(
            self.builder is not None
            or any(
                a.tool == "hanging_ring" and a.parameters == parameters
                for a in self.assets.values()
                if isinstance(a, Asset)
            )
            or any(
                item["tool"] == "hanging_ring" and item["parameters"] == parameters
                for item in self.catalog.values()
            ),
            "新规格环灯需要 Blender，请先检测或选择已有灯具",
        )

    def resolve(self, tool, p, slots):
        with self.cache_lock:
            for a in self.assets.values():
                if isinstance(a, Asset) and (a.tool, a.parameters, a.version) == (
                    tool,
                    p,
                    "1.0",
                ):
                    self.run.log("reuse", asset=a.id)
                    trial = None
                    if tool == "hanging_ring":
                        # An independent WIR mesh is reusable without the library.
                        # A historical recipe alone is not current skill evidence.
                        receipt = self.study.cached(p)
                        if receipt:
                            trial = receipt["id"]
                    return a, trial
            for item in self.catalog.values():
                if (item["tool"], item["parameters"], item["version"]) == (
                    tool,
                    p,
                    "1.0",
                ):
                    return self.named_asset(item), None
            start = monotonic()
            trial = None
            if tool == "hanging_ring":
                require(self.builder is not None, "请先检测 Blender，以试做环灯")
                trial = self.study.ensure(p)
                a, info = self.builder.build(tool, p, self.run.active)
                self.run.log("blender", measurements=info, parameters=p)
            else:
                with self.run.timing.measure("geometryMs"):
                    a = Asset(basic(tool, p), tool, p)
            self.run.check()
            self.assets[a.id] = a
            self.run.log(
                "build",
                tool=tool,
                version=a.version,
                parameters=p,
                asset=a.id,
                seconds=round(monotonic() - start, 3),
            )
            return a, trial

    def generate(self, text):
        from .game_map import eligible
        from .urban import plan as urban

        if eligible(text):
            from .game_map.flow import generate

            return generate(self, text)

        run = self.run
        route = None
        if getattr(run.model, "plan_relations", False):
            from .intent import classify

            route = classify(run, text, composition.propose)
            if route == "gameMap":
                from .game_map.flow import generate

                return generate(self, text)
            if route == "landscape":
                from .open_land import generate

                return generate(self, text)
            if route == "compose" and run.intent["special"] == "habitat":
                from .composition.habitat import generate

                return generate(self, text)
            if route == "compose" and (
                run.intent.get("grounds")
                or (run.intent.get("interior") and run.intent.get("scope") == "object")
            ):
                require(
                    self.builder is not None, "请先在配置中检测 Blender，再规划建筑"
                )
        from . import landmark

        run.landmark_program = landmark.advise(run, composition.propose, text)
        if route == "urban" or (route is None and urban.eligible(text)):
            from .urban.flow import generate

            return generate(self, text)

        from . import floor_load, venue
        from .composition import grounds, public_space

        public = (run.intent or {}).get("special") == "plaza"

        estimate = (
            floor_load.advise(run, composition.propose, text)
            if route == "compose"
            else None
        )
        run.floor_load = estimate or getattr(run, "fixed_floor_load", None)

        river = route == "compose" and passage.applies(text, run.intent)
        campus = (
            (run.intent or {}).get("grounds")
            if route == "compose" and not river
            else None
        )
        street_count = (
            (run.intent or {}).get("frontageCount")
            if getattr(run.model, "street_life", False)
            else None
        )

        def plan_check(r):
            if route:
                require(
                    r.get("kind", "basic") == route,
                    f"当前需求选择 {route}，请按选定协议提交方案，不要切换模板",
                )
            if r.get("kind") == "compose":
                from .composition.plan import validate

                r.setdefault("problem", "")
                for it in r.get("items", []):
                    require(isinstance(it, dict), "原型须为对象")
                    if it.get("problem") == "":
                        it.pop("problem")
                interior_design.check_ownership(run.intent, r)
                if public:
                    require(r.get("publicSpace"), "请按步行场地协议填写 publicSpace")
                if (
                    getattr(run.model, "studio_design", False)
                    and (run.intent or {}).get("scope") == "object"
                    and run.intent.get("interior")
                    and (
                        run.intent.get("partition") or r.get("environment") != "indoor"
                    )
                ):
                    require(
                        r.get("environment") == "outdoor"
                        and len(r["items"]) == 1
                        and r["items"][0].get("features", {}).get("building") == 1
                        and r["items"][0].get("count") == 1,
                        "任务范围为完整单体及其室内，开敞内部仍需建筑外壳。仅提交一个 outdoor 场地中的 building，把所有室内用途写入该栋 detail。",
                    )

                # Do not turn an explicitly approximate site into a hard boundary
                # or invent a height restriction from a two-axis outdoor size.
                if r.get("fixedSite") is True and not re.search(
                    r"固定|不得|不超过|禁止|严格|限制|上限|边界|不可|不能|exact|fixed|within",
                    text,
                    re.I,
                ):
                    if re.search(
                        r"(?:约|大概|大致|近似|about|approx)\s*\d|\d\s*(?:米|m)?左右",
                        text,
                        re.I,
                    ):
                        r["fixedSite"] = False
                        run.log(
                            "site_policy", reason="用户指定近似尺寸，按实际占用分配场地"
                        )
                try:
                    if getattr(run.model, "plan_relations", False) and not (
                        river or skywalk.applies(run) or run.approved_changes
                    ):
                        changes = venue.reserve(r, text)
                        changes.extend(landmark.reserve(r, text, run.landmark_program))
                        if run.landmark_program:
                            chosen = landmark.owners(r, text, run.landmark_program)
                            for it in r["items"]:
                                if (
                                    isinstance(it.get("id"), str)
                                    and it["id"] in chosen
                                    and "detail" in it
                                ):
                                    it["detail"] = landmark.scope_text(
                                        it["detail"],
                                        text,
                                        chosen[it["id"]].get("section"),
                                    )
                        if changes:
                            run.log("venue_reservation", adjustments=changes)
                    if campus:
                        grounds.apply(r, run.intent, text)
                    validate({"problem": "", **r})
                    if public:
                        public_space.assigned(r, text)
                    floor_load.check_plan(r, text, run.floor_load)
                    if street_count:
                        built = sum(
                            o["count"]
                            for o in r["items"]
                            if "building" in o["features"]
                        )
                        require(
                            built == street_count,
                            f"沿街建筑总量应为{street_count}栋，当前{built}栋，重新核对总量与分项，去掉擅自添加的楼栋",
                        )
                    if river:
                        passage.brief(r, text)
                except Invalid as exc:
                    if (
                        not run.choose
                        or not r.get("fixedSite")
                        or "超出固定场地" not in str(exc)
                    ):
                        raise
                    from .composition.plan import size_site

                    relaxed = dict(r, problem="", fixedSite=False)
                    fitted = size_site(relaxed, validate(relaxed))
                    run.alternative(
                        "原型超出固定场地",
                        str(exc),
                        dict(
                            expand="保留原型，采用可扩展场地，起始尺寸 "
                            + " × ".join(map(str, fitted["size"]))
                            + " m"
                        ),
                    )
                    r = fitted
                if r.get("landscape"):
                    transferred = [
                        o
                        for o in r["items"]
                        if re.search(
                            r"(^|_)road(s)?(_|$)|大道|主干道|道路",
                            o["id"] + " " + o["name"],
                        )
                        and max(o["size"][:2]) >= min(r["size"][:2]) * 0.8
                        and o["size"][2] < 1
                    ]
                    if transferred and len(transferred) < len(r["items"]):
                        run.log(
                            "transfer",
                            owner="D",
                            items=[o["id"] for o in transferred],
                            reason="连续道路由跨区任务统一建模",
                        )
                        r["items"] = [o for o in r["items"] if o not in transferred]
                for obj in r["items"]:
                    require(
                        not (
                            obj["size"][:2] == r["size"][:2]
                            and obj["size"][2] < 0.3
                            and len(r["items"]) > 1
                        ),
                        "场地铺装由 B 实现，请移除独立的整场地面原型",
                    )
            return r

        p = composition.propose(
            run,
            "A",
            "propose",
            (
                f"已选定 {route}，本次仅允许此方案。basic 表示不带 kind 的常规室内。"
                if route
                else ""
            )
            + COMPOSE_GUIDE
            + (public_space.PLAN if public else "")
            + (
                " 已接入本地实物库。compose 的独立原型只能落地或吊装。放在其他实物上的单件仅在支承原型的 detail 记录原话、数量与相对位置，给底层 E 预留真实承托空间，禁止又列为落地原型。保留用户指定的功能和数量。"
                if getattr(self, "local_catalog", None) and not run.approved_changes
                else ""
            )
            + (
                f" 本次沿街建筑合计{street_count}栋。只交这些楼和明确要求的街具，连通的街道、街背货运巷、路边铺装均由 D 负责，禁止另建条形铺装原型。单层开放营业厅建议至少6.8×5.5米。各店只列自身经营必需的设备，明确设备类别与业务的关系。不要把其他店铺或参考案例的器具分配给该户。不要虚构用户未指定的独立房间、服务和数量。用户未给尺寸时按操作台每个约2.2米长、备料和顾客通行空间估算合适的尺寸。为小规模手作经营留够开窗和工位，避免单层少量设备占用过大厂房。"
                if street_count
                else ""
            )
            + (passage.GUIDE if river else "")
            + (skywalk.PLAN if skywalk.applies(run) else "")
            + (
                "沿街少量建筑的场景，由 D 统一安排街面、人行道、退界和后勤巷。各楼的院子、门廊等外部附体在 detail 说明，独立于楼体外廓，不另列原型。成组住宅用一个 building 原型和准确 count，逐户差异交分区代理。门外坐歇、带靠背长椅或花箱可由各门前场直接建造，在相应楼栋 detail 中注明，前退空间单计，不要另列原型。只有用户明确指定独立物件尺寸、特殊数量或位置时才单列这些物件。一处不限定尺寸与数量的临街小花园、街头休憩角由道路地块任务直接预留和建造，含坐凳和花池，不另列花园、凳子或花池原型。其他沿街设施按真实尺寸单列原型，路侧设施宽度沿街、深度垂街。没有点名的独立树、灯等配景合计不超过建筑数量，优先确保点名物件。"
                " 若仅描述一段普通小镇街道，未限定户数和规模，通常安排4至6栋低层房屋即可。重点店铺单列，明确街角等位置，未点名的背景建筑用同类原型复用，不虚构其他门店的室内功能。尺寸、层数、屋面和遮篷颜色等明确要求要逐栋写进 detail。"
                if not public
                and not campus
                and (run.intent or {}).get("scope") == "site"
                and getattr(run.model, "street_blocks", False)
                else ""
            )
            + architecture.PLAN_GUIDE
            + (grounds.PLAN if campus else "")
            + (
                " 这是一间独立的开敞室内，选择 environment=indoor，家具各列独立原型，无需外壳。靠窗时将相关原型安排在同侧，门口留空用 aisle。小面积空间按实际物件数量与通道估计合适尺度，避免大块无用途空地。双人沙发、茶几、地毯分别用 loveseat、coffee_table、area_rug 独立成品，茶几与地毯同时存在也不要省略或合并。"
                if (run.intent or {}).get("scope") == "room" and route == "compose"
                else ""
            )
            + (
                " 明确要求完整建筑、层数、立面或建筑外观时只列一栋 outdoor 的 building，家具和通道要求写在 detail，场外通道留零。只描述单间室内的家具摆设、窗边采光或通道时选择 indoor 并将家具分成多个原型。"
                if getattr(run.model, "studio_design", False)
                and (run.intent or {}).get("scope") == "object"
                and run.intent.get("interior")
                else ""
            )
            + (
                " floorLoad 估算入口、前后分区或同层分室所需外廓。roomsByLevel 为各层明确房间数，横向已考虑楼梯与侧廊。除非原文明确限制，单栋 items[0].size 的宽深分别不小于 floorLoad.widthM 和 depthM，场地要能容纳外廓。按净宽、排数与入口计算容量，每排上限8间，首层前排至多2间，全层至多12间。"
                if estimate
                else ""
            )
            + (
                ' spatialIntent.partition 为明确分室要求。只交一个 environment=outdoor 的 compose 场地，items 只含一栋 count=1 且 features={"building":1} 的楼，全部楼层、房间、陈设和使用人数仅写入该楼 detail。开放正面不等于取消分室。'
                if (run.intent or {}).get("partition")
                else ""
            )
            + GUIDE
            + f"""归纳室内场景。严格按照示例字段，按用户需要替换内容，示例不是额外要求。{json.dumps(PLAN, ensure_ascii=False)}
size 是宽深高，aisle 是南门居中通道宽深净高，不要求则取 [0,0,0]。fixedDrop 只在用户明确指定下垂时为 true。灯仅支持黄铜环形吊灯，未要求可为 0，仍保留默认 ring 参数。如需 namedLamps 中的灯，ring 必须取对应参数，填写 lampCount。家具 tool 可选 shelf, desk, chair, box, cylinder 或命名资产编号。颜色取 {COLORS}。数量准确。其他简单物品可用 box 表达。矛盾或不能满足的硬要求写入 problem。""",
            dict(
                intent=text,
                **(dict(grounds=campus) if campus else {}),
                **(
                    dict(
                        venueScale=venue.compact_catalog(),
                        landmark=run.landmark_program,
                    )
                    if route == "compose"
                    else {}
                ),
                **(
                    dict(
                        interiorExamples=interior_design.notes(),
                        interiorKitM=interior_design.SIZES,
                        **(dict(floorLoad=estimate) if estimate else {}),
                        spatialIntent=run.intent,
                    )
                    if run.intent and run.intent.get("interior")
                    else {}
                ),
                namedLamps=[
                    dict(id=k, name=a["name"], ring=a["parameters"])
                    for k, a in self.catalog.items()
                    if a["tool"] == "hanging_ring"
                ],
                assets=[
                    dict(id=k, name=a["name"], size=a["parameters"]["size"])
                    for k, a in self.catalog.items()
                    if "size" in a["parameters"]
                ],
            ),
            plan_check,
            recovery_title="A · 重新规划场景",
        )
        if p.get("kind") == "compose":
            return composition.generate(self, text, p)
        if "kind" in p:
            return detailed.generate(self, text, p)
        validate_plan(p, self.catalog)
        ring_matches = [
            (key, a)
            for key, a in self.catalog.items()
            if a["tool"] == "hanging_ring" and (a["name"] in text or key in text)
        ]
        if ring_matches:
            require(len(ring_matches) == 1, "多个命名灯具同时匹配，请指定唯一编号")
            key, ring = ring_matches[0]
            require(
                p["lampCount"] and p["ring"] == ring["parameters"], "命名灯具规格冲突"
            )
            p["lampAsset"] = key
        from .review import review

        if p["lampCount"]:
            self._require_ring(p["ring"])

        def check(draft):
            asset = draft.pop("lampAsset", None)
            validate_plan(draft, self.catalog)
            if asset:
                require(
                    asset == p.get("lampAsset") and draft["ring"] == p["ring"],
                    "命名灯具规格冲突",
                )
                draft["lampAsset"] = asset
            if draft["lampCount"]:
                self._require_ring(draft["ring"])
            return draft

        p, text = review(self, text, p, dict, check)
        w, d, h = p["size"]
        aw, ad, ah = p["aisle"]

        def prepare(role):
            if role == "B":
                ans = run.ask(
                    "B",
                    "propose",
                    '室内平地，返回 {"groundM":0,"extent":[宽,深]}，确认水平支撑。',
                    dict(size=p["size"]),
                )
                require(ans == dict(groundM=0, extent=[w, d]), "地面基准与确认值不符")
            else:
                ans = run.ask(
                    "C",
                    "propose",
                    '为房间选择协调的地板和墙面色，只返回 {"floor":"oak","wall":"linen"}，值取给定色表。',
                    dict(intent=text, plan=p, colors=COLORS),
                )
                fields(ans, "floor wall")
                require(all(k in COLORS for k in ans.values()), "风格颜色未登记")
            return ans

        ground, colors = parallel(prepare, "BC")
        specs = templates(p)
        if "lampAsset" in p:
            named = self.catalog[p["lampAsset"]]
            for spec in specs.values():
                if spec["tool"] == "hanging_ring":
                    spec["name"] = named["name"]
                    spec["color"] = named["slots"][0]
        example = {i: [round(x, 4) for x in s["pos"]] for i, s in specs.items()}
        layout = run.ask(
            "D",
            "propose",
            "返回 "
            + json.dumps(dict(positions=example))
            + " 格式。逐一核对并优化建议位置，值为 [x,y,绕Z旋转弧度]，灯为顶面挂点，其余是底面中心。西南原点、北墙 y=深，书架及桌椅正面朝南，椅子面向桌子。保留原本合理布局，检查边界，家具间留缝，通道上方满足净高可挂灯。",
            dict(intent=text, plan=p, ground=ground, style=colors),
        )
        fields(layout, "positions")
        pos = layout["positions"]
        require(
            pos.keys() == specs.keys() and all(vector(v) for v in pos.values()),
            "布局编号或坐标无效",
        )
        layout_id = digest(canonical(layout))
        run.log("layout", ref=layout_id, positions=pos)
        root = empty_object("lab", p["name"], "room", None, [0, 0, 0])
        ceiling = empty_object("ceiling", "顶面挂点", "ceiling", "lab", [0, 0, h])
        ceiling["anchors"] = {}
        objects = [
            root,
            ceiling,
            empty_object("lights", "照明", "group", "lab", [0, 0, 0]),
            empty_object("furniture", "陈设", "group", "lab", [0, 0, 0]),
        ]
        rel = []
        for k, name, xyz, size, color in [
            ("floor", "地面", [w / 2, d / 2, -0.12], [w, d, 0.12], colors["floor"]),
            ("north", "北墙", [w / 2, d + 0.06, 0], [w, 0.12, h], colors["wall"]),
            ("west", "西墙", [-0.06, d / 2, 0], [0.12, d, h], colors["wall"]),
        ]:
            o = empty_object(k, name, "floor" if k == "floor" else "wall", "lab", xyz)
            a, _ = self.resolve("box", dict(size=size), [color])
            attach(o, a, [color], {})
            objects.append(o)
        for i, s in specs.items():
            if s["tool"] == "hanging_ring":
                anchor = "hook_" + i[5:]
                ceiling["anchors"][anchor] = [*pos[i][:2], 0]
                rel.append(
                    dict(
                        id="mount_" + i,
                        type="mounted_on",
                        objectId=i,
                        hostId="ceiling",
                        anchor=anchor,
                    )
                )
        constraints = []
        if min(p["aisle"]) > 0:
            constraints = [
                dict(
                    id="aisle",
                    type="keep_clear",
                    frame="lab",
                    minM=[(w - aw) / 2, 0, 0],
                    maxM=[(w + aw) / 2, ad, ah],
                    required=True,
                    requirementId="route",
                )
            ]
        groups = {
            k: [i for i, s in specs.items() if (s["tool"] == "hanging_ring") == lamp]
            for k, lamp in [("照明", True), ("陈设", False)]
        }
        groups = {k: v for k, v in groups.items() if v}
        recipes = {}

        def build(task):
            ids = sorted(task.scope)
            children = {}
            if task.depth == 0:
                children = groups
            if task.depth == 1 and task.goal == "照明" and len(ids) > 1:
                children = {"单灯": ids[:1]}
            with run.slots[task.depth]:
                context = dict(
                    groups=children,
                    objects={k: specs[k] for k in ids if k in specs},
                    layout={i: pos[i] for i in ids if i in pos},
                    size=p["size"],
                    constraints=constraints,
                )
                if children:
                    action = run.ask(
                        "E",
                        "delegate",
                        '给各独立分组委派设计。只返回 {"groups":["分组名"]}，列出给定 groups 的全部键，每个恰好一次。',
                        context,
                        task,
                    )
                    fields(action, "groups")
                    require(
                        sorted(action["groups"]) == sorted(children), "无效委派目标"
                    )
                else:
                    action = run.ask(
                        "E",
                        "build",
                        '按任务书确认所需构建规格。只返回 {"tools":{"对象编号":"tool值"}}，逐一列出 objects 中的所有对象，保持已确认工具。',
                        context,
                        task,
                    )
                    require(
                        action
                        == {"tools": {i: specs[i]["tool"] for i in ids if i in specs}},
                        "构建动作越界或工具不符",
                    )
            jobs = [
                run.delegate(task, name, children[name], layout_id)
                for name in sorted(children)
            ]
            merged = []
            for result in parallel(build, jobs):
                merged.extend(result)
            token = task.brief()
            own = []
            with run.slots[task.depth]:
                for i in token["write_scope"]:
                    run.check()
                    if i not in specs:
                        continue
                    self.owners[i] = task
                    s = specs[i]
                    tool = s["tool"]
                    lamp = tool == "hanging_ring"
                    slots = [s["color"], *SLOTS.get(tool, [])]
                    if lamp and "lampAsset" in p:
                        item = self.catalog[p["lampAsset"]]
                        a = self.named_asset(item)
                        slots = item["slots"]
                        kind = item["kind"]
                        trial = None
                    elif tool in self.catalog:
                        item = self.catalog[tool]
                        a = self.named_asset(item)
                        slots = item["slots"]
                        trial = None
                        kind = item["kind"]
                    else:
                        kind = "hanging_lamp" if lamp else tool
                        a, trial = self.resolve(tool, s["p"], slots)
                    o = empty_object(
                        i, s["name"], kind, "lights" if lamp else "furniture", [0, 0, 0]
                    )
                    o["transform"] = trs([*pos[i][:2], h if lamp else 0], pos[i][2])
                    attach(o, a, slots, recipes, trial)
                    own.append(o)
            actual = {o["id"]: o["assetRef"] for o in own}
            if task.depth == 0:
                actual.update({o["id"]: o["assetRef"] for o in objects})
            run.deliver(task, token, actual, uid())
            require(
                {o["id"] for o in merged + own} == task.scope.intersection(specs),
                "子树未完整交付",
            )
            return merged + own

        task = run.delegate(
            None, p["name"], set(specs) | {o["id"] for o in objects}, layout_id
        )
        generated = build(task)
        objects.extend(generated)
        materials = {}
        for obj in objects:
            item = self.catalog.get(specs.get(obj["id"], {}).get("tool"))
            rich = (
                item
                and item.get("placement") == "base"
                and item["tool"].startswith(("showcase.", "compose.", "game."))
            )
            saved = {m["id"]: m for m in (item or {}).get("materials", [])}
            slots = []
            for key in obj["materialSlots"]:
                if rich:
                    # The basic and composed palettes have different linear PBR
                    # values even when a colour has the same display name.
                    target = "stock_" + key if key in PALETTE else key
                    definition = saved.get(key) or surface(key)
                    if target in materials and materials[target] != dict(
                        definition, id=target
                    ):
                        target = "stock_" + digest(canonical(definition))[:16]
                    materials[target] = dict(definition, id=target)
                else:
                    target = key
                    materials[target] = (
                        material(key) if key in PALETTE else surface(key)
                    )
                slots.append(target)
            obj["materialSlots"] = slots
        counts = Counter(o["kind"] for o in generated)
        require(counts["hanging_lamp"] == p["lampCount"], "灯具数量不符")
        data = dict(
            rootId="lab",
            settings=dict(
                sizeM=p["size"],
                counts=dict(counts),
                aisleM=p["aisle"],
                layoutRef=layout_id,
                requirements=sorted(counts),
                exclusions=[],
                shell="开放南面和东面",
            ),
            objects=objects,
            relations=rel,
            constraints=constraints,
            styles=[dict(id="interior", parentId=None, colors=colors)],
            recipes=list(recipes.values()),
            materials=[materials[k] for k in sorted(materials)],
        )
        return Scene(data, self.assets), p["fixedDrop"]

    def edit(self, text, target):
        old = self.source or self.project.formal()[1]
        data = deepcopy(old.data)
        require(target in table(data["objects"]), "未找到目标对象")
        o = table(data["objects"])[target]
        if (
            target == data["rootId"]
            and not self.component
            and data["settings"].get("generator") == composition.VERSION
        ):
            from .composition import insertion

            return insertion.add(self, text, data)
        if getattr(self, "asset_library", None) and not o["geometry"].get("external"):
            from .assetlib_primary import existing

            result = existing(self, old, text, target)
            if result is not None:
                return result
        if o["geometry"].get("external"):
            from .external_scene import integrate

            require(not self.component, "外部实例仅支持单件局改")
            new, _, receipt = integrate(self, old, None, text, target=target)
            if not receipt or not receipt.get("accepted"):
                raise composition.KeepExisting("未获外部改案或独立复核，保留原实例")
            require(self.confirm(dict(target=target, external=receipt)), "修改已取消")
            self.component_evidence = dict(external=receipt)
            return new, False
        if not self.component and data["settings"].get("generator") == "Urban-1":
            from . import land_regions

            owner = land_regions.district_owner(data, o)
            if owner:
                return land_regions.edit_district(self, text, data, o, *owner)
        if o["kind"] == "group" and not self.component:
            return object_edit.group(self, text, data, o)
        if (
            self.component
            and o["geometry"].get("landRegions")
            and data["settings"].get("generator") == "OpenLand-1"
        ):
            from . import land_regions

            return land_regions.edit(self, text, data, o, self.component)
        surface_only = (
            o["kind"] in ("wall", "floor")
            and data["settings"].get("generator") == "Compose-1"
            and not o["geometry"].get("landRegions")
        )
        require(
            o["assetRef"] and (surface_only or o["kind"] not in ("wall", "floor")),
            "请选择独立对象",
        )
        a = self.assets[o["assetRef"]]
        if o["geometry"].get("architecture"):
            from . import component_edit, relight
            from .retrofit import redesign_level

            if relight.requested(
                o["geometry"]["architecture"], text, getattr(self, "component", None)
            ):
                return relight.upgrade(self, text, data, o, a)
            if o["geometry"]["architecture"].get("infill") and (
                level := redesign_level(text, getattr(self, "component", None))
            ):
                return architecture.edit(self, text, data, o, only_level=level)

            path = component_edit.selected_path(
                o["geometry"]["architecture"], text, getattr(self, "component", None)
            )
            if path:
                return component_edit.edit(self, text, data, o, path)
            return architecture.edit(self, text, data, o)
        if self.component:
            return object_edit.finish_part(self, text, data, o, a, self.component)
        lamp = o["kind"] == "hanging_lamp"
        rich = a.tool.startswith(("showcase.", "compose.", "game."))
        if (
            rich
            and static_building.wants_interior(text)
            and static_building.building(o, data["settings"].get("generator"), text)
        ):
            return object_edit.upgrade(self, text, data, o, a)
        if rich or surface_only:
            return object_edit.edit(self, text, data, o, a)
        choices = COLORS
        base = dict(
            tool=a.tool,
            parameters=a.parameters,
            color=o["materialSlots"][0],
            position=o["transform"]["translationM"],
            fixedDrop=True,
            problem="",
        )
        plan = self.run.ask(
            "A",
            "propose",
            "只修改所选对象。按 current 的完整字段给出改后值，保留未指定属性。灯挂点不可移动，环半径指中心线。fixedDrop 表示下垂不可调整。不能满足或越权的请求填入 problem。",
            dict(intent=text, target=target, current=base, colors=choices),
        )
        fields(plan, "tool parameters color position fixedDrop problem")
        require(
            plan["problem"] == ""
            and plan["tool"] == a.tool
            and plan["color"] in choices
            and vector(plan["position"])
            and type(plan["fixedDrop"]) is bool,
            "修改范围或参数无效 " + str(plan["problem"]),
        )
        require(not lamp or plan["position"] == base["position"], "挂点只读")
        require(lamp or plan["position"][2] == base["position"][2], "不允许脱离支撑面")
        check_input(a.tool, plan["parameters"])
        if lamp and plan["parameters"] != a.parameters:
            self._require_ring(plan["parameters"])
        require(
            any(plan[k] != base[k] for k in ("position", "color", "parameters")),
            "无实际变化",
        )
        require(
            self.confirm(dict(target=target, before=base, after=plan)), "修改已取消"
        )
        task = self.run.delegate(
            None, "修改 " + target, [target], data["settings"]["layoutRef"]
        )
        self.owners[target] = task
        ans = self.run.ask(
            "E",
            "build",
            '仅返回 {"object_id":"所选编号","tool":"原工具","parameters":{...}}，逐项复制已确认的 after 参数。',
            dict(
                target=target, after=plan, original=base, read_only=data["constraints"]
            ),
            task,
        )
        require(
            ans == dict(object_id=target, tool=a.tool, parameters=plan["parameters"]),
            "目标或参数越界",
        )
        slots = [plan["color"], *o["materialSlots"][1:]]
        o["transform"]["translationM"] = plan["position"]
        if plan["parameters"] != a.parameters or slots != o["materialSlots"]:
            new, trial = self.resolve(a.tool, plan["parameters"], slots)
            recipes = table(data["recipes"])
            attach(o, new, slots, recipes, trial)
            data["recipes"] = list(recipes.values())
        if plan["color"] not in table(data["materials"]):
            data["materials"].append(material(plan["color"]))
        self.run.deliver(task, task.brief(), {target: o["assetRef"]}, uid())
        return Scene(data, self.assets), plan["fixedDrop"]

    def repair(self, value, error, target, hard):
        run = self.run
        detail = error.detail
        run.log("failure", diagnostic=detail)
        ids = detail["objects"]
        k = target or next((i for i in ids if i in self.owners), None)
        if not k or k not in ids or k not in self.owners:
            raise error
        data = value.data
        o = table(data["objects"])[k]
        lamp = o["kind"] == "hanging_lamp"
        if lamp and (hard or detail["code"] != "CLEARANCE_CONFLICT"):
            raise error
        task = self.owners[k]
        run.once("场景修正")
        with run.lock:
            run.check()
            task.state = "active"
            task.version += 1
        require(k in task.scope - task.delegated, "修正目标无写权")
        a = value.assets[o["assetRef"]]
        context = dict(
            target=k,
            failure=detail,
            current=a.parameters,
            positions={
                obj["id"]: obj["transform"]["translationM"] for obj in data["objects"]
            },
            constraints=data["constraints"],
            room=data["settings"]["sizeM"],
        )
        if lamp:
            ans = run.ask(
                "E",
                "build",
                '仅返回 {"drop_m":新下垂米数}，缩短至符合净高，优先 1.8 米。',
                context,
                task,
            )
            fields(ans, "drop_m")
            require(
                number(ans["drop_m"], 0.25, 10)
                and ans["drop_m"] < a.parameters["drop_m"],
                "修正无效",
            )
            new, trial = self.resolve(
                a.tool, {**a.parameters, **ans}, o["materialSlots"]
            )
            recipes = table(data["recipes"])
            attach(o, new, o["materialSlots"], recipes, trial)
            data["recipes"] = list(recipes.values())
        else:
            ans = run.ask(
                "E",
                "propose",
                '只允许移动目标底面中心，保持地面 z=0。返回 {"position":[x,y,0]}。',
                context,
                task,
            )
            fields(ans, "position")
            require(
                vector(ans["position"])
                and ans["position"][2] == 0
                and ans["position"] != o["transform"]["translationM"],
                "修正无效",
            )
            o["transform"]["translationM"] = ans["position"]
        run.deliver(
            task,
            task.brief(),
            {
                obj["id"]: dict(asset=obj["assetRef"], transform=obj["transform"])
                for obj in data["objects"]
                if obj["id"] in task.scope - task.delegated
            },
            uid(),
        )
        run.log("revise", task=task.id, changed=k, parameters=ans)
        return value
