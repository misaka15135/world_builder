"""AssetDemand-1. Scoped design decisions and measured callbacks before final assembly."""

from copy import deepcopy

import numpy as np
from shapely import MultiPoint

from .assetlib_bridge import convert
from .assetlib_observe import observe as existing_view
from .assetlib_scene import (
    EVIDENCE_GUIDE,
    PlacementTools,
    _clearance,
    _local,
    _nearby,
    _position,
    _region,
    evidence,
    stamp,
    trial,
)
from .assetlib_tools import AssetTools, _candidate_view, _reason
from .common import AXES, UNITS, Invalid, canonical, digest, fields, require, uid
from .geometry import Asset, material, validate_mesh
from .parametric.kit import surface
from .scene import Scene, SceneCheck, empty_object, points, table, world

VERSION = "AssetDemand-1"
READ = {
    "nodes",
    "measure_nodes",
    "look_nodes",
    "compare",
    "recall",
    "browse",
    "search",
    "inspect",
    "look",
    "retry_look",
    "hosts",
    "surfaces",
    "headroom",
    "zones",
    "leaves",
    "scene_view",
}


def _geometry(xyz):
    low, high = xyz.min(axis=0), xyz.max(axis=0)
    hull = MultiPoint(xyz[:, :2]).convex_hull
    return dict(
        boundsM=[low.tolist(), high.tolist()],
        sizeM=(high - low).tolist(),
        projectedHullM2=hull.area,
        centerXY_M=((low[:2] + high[:2]) / 2).tolist(),
    )


def measure(value, target):
    """World extent, horizontal projection and inherited heading of a real object."""
    obj = table(value.data["objects"]).get(target)
    require(obj and obj["assetRef"] in value.assets, "对象尚无实物")
    asset = value.assets[obj["assetRef"]]
    require(digest(canonical(asset.mesh)) == obj["assetRef"], "场景网格已变化")
    pose = world(value.data)[target]
    xyz = points(pose, np.reshape(asset.mesh["positions"], (-1, 3)))
    g = obj["geometry"]
    return dict(
        target=target,
        meshId=asset.id,
        scene=stamp(value),
        units=UNITS,
        axes=AXES,
        parent=obj["parentId"],
        matrix=pose.flatten("F").tolist(),
        yawRad=float(np.arctan2(pose[1, 0], pose[0, 0]))
        if np.linalg.norm(pose[:2, 0]) > 1e-10
        else None,
        triangles=len(asset.mesh["indices"]) // 3,
        support=deepcopy(g.get("external", g.get("demand", {})).get("support")),
        **_geometry(xyz),
    )


def _generated(value, packet, output, site, xy_m, yaw_rad, clearances):
    asset, _, materials, _ = output
    key = packet["target"]
    region = _region(value, site)
    pose, xyz, footprint = _position(asset, site, region, xy_m, yaw_rad)
    checked = _clearance(xyz.min(0), xyz.max(0), clearances)
    data = deepcopy(value.data)
    obj = table(data["objects"]).get(key)
    replacing = obj is not None
    require(key != site["host"], "目标不能承托自身")
    if replacing:
        require(
            obj["geometry"]["type"] in ("instance", "mesh")
            and set(obj["geometry"]) <= {"type", "demand"}
            and not any(o["parentId"] == key for o in data["objects"]),
            "禁止覆盖复合、自带配方或外部实例",
        )
    else:
        obj = empty_object(key, "建模工具实物", "item_built", site["host"], [0, 0, 0])
        obj["styleRef"] = None
        data["objects"].append(obj)
    transform = _local(world(data)[obj["parentId"]], pose)
    mats = table(data["materials"])
    for mat in materials:
        mid = mat["id"]
        require(mid not in mats or mats[mid] == mat, "禁止覆盖已有材质")
        if mid not in mats:
            data["materials"].append(mat)
            mats[mid] = mat
    binding = dict(
        version=VERSION,
        id=packet["id"],
        owner=packet["owner"],
        support=dict(
            host=site["host"],
            assetRef=site["assetRef"],
            path=site["path"],
            patch=site["patch"],
            xyM=xy_m,
            zM=site["zM"],
            yawRad=yaw_rad,
        ),
    )
    obj.update(
        assetRef=asset.id,
        materialSlots=[m["id"] for m in materials],
        transform=transform,
        geometry=dict(type="instance", demand=binding),
    )
    assets = value.assets.copy()
    if asset.id in assets:
        require(
            assets[asset.id].record() == asset.record(), "禁止以新建来源覆盖共享网格"
        )
    assets[asset.id] = asset
    candidate = Scene(data, assets)
    require(
        candidate.diff(value.data, key if replacing else None) == [key],
        "试稿越过授权对象",
    )
    evidence = SceneCheck().run(candidate)
    return candidate, dict(
        site=site,
        collision=evidence["collision"],
        clearances=checked,
        supportGapM=float(xyz[:, 2].min() - site["zM"]),
        footprintM2=footprint.area,
        adjacent=_nearby(value, site, xyz.min(0), xyz.max(0), key),
        **measure(candidate, key),
    )


def _built_output(result):
    require(
        isinstance(result, (list, tuple)) and len(result) == 2,
        "自建回调须返回 Asset 和材质槽",
    )
    asset, slots = result
    require(
        type(asset) is Asset
        and not asset.tool.startswith("external.")
        and "externalRef" not in asset.mesh
        and asset.record()["license"] == "project-generated",
        "自建回调不得返回外部来源或文字",
    )
    require(
        isinstance(slots, (list, tuple))
        and slots
        and all(isinstance(k, str) for k in slots),
        "材质槽需提供实际标识",
    )
    try:
        lookup = (
            surface if asset.tool.startswith(("compose.", "showcase.")) else material
        )
        mats = [lookup(key) for key in slots]
    except (KeyError, ValueError):
        raise Invalid("自建材质须为实际工具调色板中的键") from None
    return (
        asset,
        {},
        mats,
        dict(origin="project-generated", tool=asset.tool, version=asset.version),
    )


class DesignSession:
    """One active E, multiple target IDs. No candidate commit or hidden model invocation."""

    def __init__(self, run, task, text, *, catalog=None, value=None, clearances=()):
        self.run, self.task, self.text = run, task, text
        self.owner = deepcopy(task.brief())
        self.base = deepcopy(run.base)
        require(
            catalog is None or catalog.project_id == self.base["projectId"],
            "资产库不属于本项目",
        )
        self.catalog = catalog
        self.clearances = deepcopy(tuple(clearances))
        self.value = self.scene = None
        self.packets = {}
        self.receipts = {}
        self.outputs = {}
        self.latest = {}
        self.placements = {}
        self.draft_scenes = {}
        self.draft_views = []
        self.trials = {}
        self._check()
        self.vision = None
        if getattr(run.model, "vision", False):
            self.vision = lambda views, images: _candidate_view(run, views, images)
        self.reader = AssetTools(catalog, vision=self.vision)
        if value is not None:
            self.bind(value)

    def _check(self):
        self.run.check()
        require(
            self.run.tasks.get(self.task.id) is self.task
            and self.task.state == "active"
            and self.owner == self.task.brief()
            and self.run.base == self.base,
            "负责人、授权或项目版本已失效",
        )
        require(
            self.value is None or stamp(self.value) == self.scene,
            "试建场景已变化，须重测",
        )

    def bind(self, value):
        self._check()
        require(self.value is None, "一份会话只绑定一份试建场景")
        reader = self._viewer(value)
        reader.node_views = deepcopy(self.reader.node_views)
        reader.inherit(self.reader)
        self.reader = reader
        self.value = value
        self.scene = stamp(value)
        self.run.log(
            "assetlib_discovery_bound",
            task=self.task.id,
            scene=self.scene,
            discovery=reader.discovery(),
            visual=deepcopy(reader.visual),
        )
        return self.scene

    def _viewer(self, value):
        return PlacementTools(
            self.catalog,
            value,
            self.clearances,
            self.vision,
            observer=lambda source, **kw: existing_view(
                source, self.run, self.task, **kw
            ),
        )

    def menu(self):
        self._check()
        allowed = {k: v for k, v in self.reader.menu().items() if k in READ}
        if self.catalog is None:
            allowed.pop("search", None)
            allowed.pop("browse", None)
        if self.value:
            allowed["measure"] = (
                "target 为已有对象编号，返回实际世界外廓、朝向与支承记录"
            )
            if self.placements:
                if "compare" in allowed:
                    allowed["compare"] += (
                        "。可用 trial_id 填当前外部试放编号代替 candidate 与 yaw_rad。"
                    )
                for name in ("hosts", "measure", "leaves", "scene_view"):
                    allowed[name] += (
                        "。可选 draft 为本任务试放或组合稿编号，省略只看基础场景"
                    )
        return allowed

    def read(self, order):
        """Read-only. Images to Q only on explicit look or scene_view."""
        name = order.get("tool") if isinstance(order, dict) else None
        require(isinstance(name, str) and name in self.menu(), "仅能执行本阶段只读操作")
        params = order.copy()
        reader = self.reader
        source = self.value
        draft = params.pop("draft", None)
        if "draft" in order:
            require(
                name in ("hosts", "measure", "leaves", "scene_view")
                and isinstance(draft, str),
                "仅允许按有效稿号观察已有实物",
            )
            source = self.candidate(draft)
            reader = self._viewer(source)
        if name == "compare" and "trial_id" in params:
            params.pop("tool")
            _reason(params.pop("reason", None), "compare.reason")
            key = params.pop("trial_id")
            require(
                isinstance(key, str) and key in self.trials, "trial_id 需要单件试放编号"
            )
            row = self.trials[key]
            receipt = self.receipts[row["demand"]]
            latest = receipt["trial"]
            require(
                self.latest[row["target"]] == row["demand"]
                and latest["id"] == key
                and receipt["track"] in ("R", "A"),
                "仅可对照当前外部试放稿",
            )
            result = reader.compare_pair(
                params, (self.candidate(key), latest["measurement"])
            )
        elif name == "measure":
            fields(params, "tool reason target")
            _reason(params["reason"], "measure.reason")
            require(isinstance(params["target"], str), "measure.target 需要实例编号")
            result = measure(source, params["target"])
        else:
            result = reader.call(params)
        self._check()
        if draft:
            result.update(draft=draft, scene=self.draft_scenes[draft])
            if name == "scene_view":
                self.draft_views.append(
                    dict(reader.scene_views[-1], draft=draft, scene=result["scene"])
                )
        self.run.log(
            "assetlib_design_read",
            version=VERSION,
            task=self.task.id,
            scene=self.draft_scenes.get(draft, self.scene),
            order=deepcopy(order),
            result=deepcopy(result),
        )
        return deepcopy(result)

    def _packet(self, order):
        self._check()
        require(isinstance(order, dict), "需求应为对象")
        required = {"target", "action", "quotes", "assumptions", "reason", "brief"}
        require(
            required
            <= order.keys()
            <= required | {"parent", "selected", "reasons", "edit", "inputs"},
            "需求字段错误",
        )
        target = order["target"]
        action = order["action"]
        require(
            target in self.owner["write_scope"] and isinstance(target, str),
            "目标不在本负责人写域",
        )
        require(action in ("reuse", "adapt", "keep", "build"), "未知设计选择")
        for k in ("reason", "brief"):
            _reason(order[k], k)
        quotes, assumptions = order["quotes"], order["assumptions"]
        require(
            isinstance(quotes, list)
            and isinstance(assumptions, list)
            and all(
                isinstance(q, str) and q.strip() and q in self.text for q in quotes
            ),
            "硬约束必须逐字引用用户原话",
        )
        for assumption in assumptions:
            _reason(assumption, "assumptions")
        parent = order.get("parent")
        require(parent == self.latest.get(target), "修订未引用当前目标上次交接")
        require(
            "inputs" not in order
            or action == "build"
            and isinstance(order["inputs"], dict),
            "inputs 仅用于建模实参",
        )
        require(
            ("selected" in order) == (action in ("reuse", "adapt"))
            and ("edit" in order) == (action == "adapt"),
            "选择与实物或改造字段不一致",
        )
        require(len(canonical(order)) <= 16000, "交接实参超限")
        if parent:
            prev = self.packets[parent]["order"]
            require(
                action == "keep"
                or any(
                    order.get(k) != prev.get(k)
                    for k in ("action", "brief", "inputs", "selected", "edit")
                ),
                "再次试建须改变设计或工具实参",
            )
        return dict(
            version=VERSION,
            id=uid(),
            run=self.run.id,
            owner=self.task.id,
            taskVersion=self.owner["brief_version"],
            base=self.base,
            scene=self.scene,
            target=target,
            units=UNITS,
            axes=AXES,
            request=self.text,
            order=deepcopy(order),
            previous=self.receipts.get(parent),
        )

    def _save(self, packet, status, **facts):
        key = packet["id"]
        receipt = dict(
            id=key,
            version=VERSION,
            owner=self.task.id,
            target=packet["target"],
            parent=packet["order"].get("parent"),
            status=status,
            units=UNITS,
            axes=AXES,
            **facts,
        )
        self.packets[key] = deepcopy(packet)
        self.receipts[key] = deepcopy(receipt)
        self.latest[packet["target"]] = key
        self.run.log(
            "assetlib_design",
            task=self.task.id,
            packet=deepcopy(packet),
            receipt=deepcopy(receipt),
        )
        return deepcopy(receipt)

    def _store(self, packet, output, track):
        self._check()
        asset, images, mats, binding = output
        require(
            asset.data == canonical(asset.mesh) and digest(asset.data) == asset.id,
            "实物摘要不符",
        )
        xyz = validate_mesh(asset.mesh, len(mats))
        key = packet["id"]
        # A new slot identifier alone is not evidence of a different physical draft.
        shape_hash = digest(
            canonical(
                [
                    asset.id,
                    [{k: v for k, v in mat.items() if k != "id"} for mat in mats],
                ]
            )
        )
        previous = packet.get("previous") or {}
        require(previous.get("shapeHash") != shape_hash, "回传与上稿实物相同")
        if track == "G":
            require(
                not self.value or asset.id not in self.value.assets, "自建没有新增网格"
            )
        self.outputs[key] = deepcopy(output)
        return self._save(
            packet,
            "materialized",
            track=track,
            meshId=asset.id,
            shapeHash=shape_hash,
            textureIds=sorted(images),
            origin=binding["origin"],
            triangles=len(asset.mesh["indices"]) // 3,
            local=_geometry(xyz),
            tool=asset.tool,
            toolVersion=asset.version,
        )

    def receive(self, key, result):
        self._check()
        packet = self.packets.get(key)
        require(
            packet
            and packet["scene"] == self.scene
            and self.latest[packet["target"]] == key
            and self.receipts[key]["status"] == "build_requested",
            "回传过期、重复或非本任务",
        )
        try:
            return self._store(packet, _built_output(result), "G")
        except Invalid as exc:
            self._check()
            return self._save(packet, "failed", error=str(exc)[:500])

    def execute(self, order, *, build=None):
        """Callback is provided by the application, never by model data."""
        packet = self._packet(order)
        action = order["action"]
        try:
            selected = order.get("selected")
            reasons = order.get("reasons", {})
            require(
                isinstance(reasons, dict)
                and reasons.keys() <= self.reader.viewed.keys(),
                "理由只能引用已查看编号",
            )
            if action in ("reuse", "adapt"):
                require(
                    isinstance(selected, str) and selected in reasons,
                    "选用前必须查看实物并说明理由",
                )
            if reasons:
                refs = self.reader.results
                decision = self.catalog.decide(
                    {refs[k]: v for k, v in reasons.items()}, refs.get(selected)
                )
                packet["decision"] = decision
            if action == "keep":
                return self._save(
                    packet, "kept", verification="unconfirmed", **evidence(self.reader)
                )
            if action == "build":
                receipt = self._save(packet, "build_requested")
                if build is None:
                    return receipt
                return self.receive(packet["id"], build(deepcopy(packet)))
            row = self.catalog.reuse(decision["decision"])
            if action == "adapt":
                edit = order["edit"]
                require(
                    isinstance(edit, dict)
                    and edit.keys() <= {"size_m", "material", "uniform"},
                    "改造字段越界",
                )
                row = self.catalog.revise(row["instance"], row["version"], **edit)
            output = convert(self.catalog, row["instance"], row["version"])
            return self._store(packet, output, row["track"])
        except Invalid as exc:
            self._check()
            return self._save(packet, "failed", error=str(exc)[:500])

    def output(self, key):
        self._check()
        require(key in self.outputs, "没有可交接的已核实物")
        return deepcopy(self.outputs[key])

    def place(self, key, *, site, xy_m, yaw_rad, reason):
        self._check()
        _reason(reason, "place.reason")
        require(
            self.value is not None and isinstance(key, str) and key in self.outputs,
            "需绑定试建场景及实物",
        )
        packet = self.packets[key]
        target = packet["target"]
        require(self.latest[target] == key, "该实物已有后续稿")
        require(
            isinstance(site, str) and site in self.reader.sites,
            "需要本场景实测支承编号",
        )
        anchor = self.reader.sites[site]
        output = self.output(key)
        pose = dict(site=anchor, xy_m=xy_m, yaw_rad=yaw_rad)
        previous = self.receipts[key].get("trial")
        require(
            not previous or previous["pose"] != pose, "重试必须改变支承、位置或朝向"
        )
        trial_id = uid()
        report = dict(
            id=trial_id,
            pose=pose,
            reason=reason,
            baseScene=self.scene,
            parent=previous and previous["id"],
        )
        try:
            if self.receipts[key]["track"] == "G":
                candidate, info = _generated(
                    self.value, packet, output, anchor, xy_m, yaw_rad, self.clearances
                )
            else:
                row = output[3]["revision"]
                candidate, info = trial(
                    self.catalog,
                    self.value,
                    instance=row["instance"],
                    version=row["version"],
                    clearances=self.clearances,
                    object_id=target,
                    **pose,
                )
            self._check()
            report.update(verified=True, measurement=info, scene=stamp(candidate))
            self.placements[trial_id] = candidate
            self.draft_scenes[trial_id] = report["scene"]
            self.trials[trial_id] = dict(
                demand=key, target=target, scene=report["scene"], site=deepcopy(anchor)
            )
        except Invalid as exc:
            self._check()
            report.update(
                verified=False, conflict=getattr(exc, "detail", str(exc)[:500])
            )
        self.receipts[key]["trial"] = deepcopy(report)
        self.run.log(
            "assetlib_design_trial",
            task=self.task.id,
            target=target,
            demand=key,
            trial=deepcopy(report),
        )
        return report

    def candidate(self, trial_id):
        self._check()
        require(
            isinstance(trial_id, str) and trial_id in self.placements,
            "没有通过几何检查的试稿",
        )
        require(
            stamp(self.placements[trial_id]) == self.draft_scenes[trial_id],
            "试稿内容已变化",
        )
        return deepcopy(self.placements[trial_id])

    def combine(self, trial_ids, *, reason):
        """Merge only the owner's explicitly named trials. No winner, fallback or commit."""
        self._check()
        _reason(reason, "combine.reason")
        require(
            isinstance(trial_ids, list)
            and trial_ids
            and all(isinstance(i, str) and i in self.trials for i in trial_ids),
            "仅能合成当前负责人的有效试放稿",
        )
        selected = [self.trials[i] for i in trial_ids]
        targets = [x["target"] for x in selected]
        require(len(set(targets)) == len(targets), "同一目标不能同时采用多稿")
        report = dict(
            id=uid(),
            version=VERSION,
            units=UNITS,
            axes=AXES,
            owner=self.task.id,
            sourceScene=self.scene,
            targets=targets,
            trials=list(trial_ids),
            reason=reason,
        )
        candidate = Scene(deepcopy(self.value.data), self.value.assets.copy())
        try:
            original = table(self.value.data["objects"])
            members = table(candidate.data["objects"])
            materials = table(candidate.data["materials"])
            for trial_id, row in zip(trial_ids, selected):
                source = self.placements[trial_id]
                require(stamp(source) == row["scene"], "试稿内容已变化")
                target = row["target"]
                require(
                    row["site"]["host"] not in targets,
                    "同批修改了支承物，必须在新实物上重测",
                )
                obj = table(source.data["objects"])[target]
                if target in original:
                    members[target].update(deepcopy(obj))
                else:
                    candidate.data["objects"].append(deepcopy(obj))
                for mat in source.data["materials"]:
                    mid = mat["id"]
                    require(
                        mid not in materials or materials[mid] == mat, "合成材质冲突"
                    )
                    if mid not in materials:
                        materials[mid] = deepcopy(mat)
                        candidate.data["materials"].append(materials[mid])
                for ref, asset in source.assets.items():
                    if ref in candidate.assets:
                        require(
                            candidate.assets[ref].data == asset.data, "合成资源冲突"
                        )
                    else:
                        require(digest(asset.data) == ref, "试稿资产摘要不符")
                        candidate.assets[ref] = asset
            require(
                set(candidate.diff(self.value.data)) == set(targets), "合成超出授权目标"
            )
            matrices = world(candidate.data)
            for tid, key in zip(trial_ids, targets):
                require(
                    np.allclose(
                        matrices[key],
                        world(self.placements[tid].data)[key],
                        atol=1e-8,
                        rtol=0,
                    ),
                    "合成改变物件世界变换",
                )
            checked = SceneCheck().run(candidate)
            self._check()
            report.update(
                verified=True,
                scene=stamp(candidate),
                collision=checked["collision"],
                objects=[measure(candidate, key) for key in targets],
            )
            self.placements[report["id"]] = candidate
            self.draft_scenes[report["id"]] = report["scene"]
        except Invalid as exc:
            self._check()
            report.update(
                verified=False, conflict=getattr(exc, "detail", str(exc)[:500])
            )
        for row in selected:
            self.receipts[row["demand"]]["assembly"] = dict(
                id=report["id"],
                verified=report["verified"],
                conflict=report.get("conflict"),
            )
        self.run.log(
            "assetlib_design_combine", task=self.task.id, report=deepcopy(report)
        )
        return report

    def turn(self, *, build=None, capability=""):
        """Ask this owner for one operation. The caller controls its own task budget."""
        self._check()
        require(
            isinstance(capability, str) and len(capability) <= 2000, "建模能力说明过长"
        )
        guide = (
            """按用户原话和现有授权自主决定如何设计。一次返回一个工具，字段平铺。所有只读工具都写 reason。
design 需一个 order 对象，含 target（本任务授权的物件编号）、action、quotes（原话逐段数组）、
assumptions（假设数组）、reason、brief。keep 保留，reuse 直接复用，adapt 局部改造，build 请求上游建模。
reuse 或 adapt 必须先 inspect，填 selected 编号和逐项 reasons 字典。adapt 的 edit 可含 uniform
（axis 为 X/Y/Z，target_m 为单轴米制目标）或 size_m 三轴尺寸，以及 material 槽位修改。build 的 inputs
只传建模接口接受的数据。修订同一目标要以 parent 指明当前需求编号。失败时可换做法、改位置、保留或停止。
place 填 key 需求编号、site 面编号、xy_m 世界底部中心、yaw_rad 水平弧度、reason。
combine 填 trial_ids 拟合并的试放编号数组和 reason。不自动采用最新稿，不用单件通过代替合并验收。
stop 填 reason。未收到实物不得称为已建成，未通过完整场景检查不得声称交付。"""
            + EVIDENCE_GUIDE
        )
        tools = dict(self.menu(), design="提出一份需求", stop="结束本次设计对话")
        if self.value and self.outputs:
            tools["place"] = "指定实物试放"
        if self.trials:
            tools["combine"] = "合并指定的各目标试放稿"
        ctx = dict(
            request=self.text,
            tools=tools,
            scene=self.scene,
            buildCapability=capability,
            last=getattr(self, "last", {}),
            viewed=list(self.reader.viewed),
            current=self.latest.copy(),
            trials={k: v["target"] for k, v in self.trials.items()},
            drafts=list(self.draft_scenes),
            draftEvidence=deepcopy(self.draft_views[-3:]),
            **evidence(self.reader),
        )
        earlier = self.reader.context()
        ctx.update(
            {
                name: earlier[name]
                for name in (
                    "discovery",
                    "measurements",
                    "visual",
                    "pendingLook",
                    "nodeEvidence",
                )
            }
        )
        if self.value:
            ctx["sites"] = earlier["availableSites"]
        action = self.run.ask("E", "propose", guide, ctx, self.task)
        self._check()
        try:
            require(
                isinstance(action, dict)
                and isinstance(action.get("tool"), str)
                and action["tool"] in tools,
                "操作不在当前菜单",
            )
            name = action["tool"]
            args = {k: v for k, v in action.items() if k != "tool"}
            if name == "design":
                fields(args, "order")
                response = self.execute(args["order"], build=build)
            elif name == "place":
                fields(args, "key site xy_m yaw_rad reason")
                response = self.place(**args)
            elif name == "combine":
                fields(args, "trial_ids reason")
                response = self.combine(**args)
            elif name == "stop":
                fields(args, "reason")
                _reason(args["reason"], "stop.reason")
                response = dict(status="stopped", reason=args["reason"])
            else:
                response = self.read(action)
        except Invalid as exc:
            self._check()
            response = dict(error=str(exc)[:500], previous=action)
        self.last = deepcopy(response)
        self.run.log(
            "assetlib_design_turn",
            task=self.task.id,
            order=deepcopy(action),
            response=deepcopy(response),
        )
        return response
