"""C2.122 fault-tolerant state machine: stage gates, root-cause backtrack & degradation."""

from copy import deepcopy
from dataclasses import dataclass, field
from time import perf_counter

import numpy as np

from .common import canonical, digest, require, uid
from .geometry import Asset, basic
from .library import now

STAGES = ("A_INTENT", "B_SITE", "D_LAYOUT", "E_BUILD", "F_REVIEW")

# Map structural error codes to the upstream stage responsible for fixing the root cause.
OWNER_STAGE = {
    "INVALID_DIMENSIONS": "A_INTENT",
    "IMPOSSIBLE_REQUIREMENT": "A_INTENT",
    "WATER_LAND_CONFLICT": "B_SITE",
    "SLOPE_TOO_STEEP": "B_SITE",
    "PLOT_OVERFLOW": "D_LAYOUT",
    "FOOTPRINT_OVERLAP": "D_LAYOUT",
    "CORRIDOR_BLOCKED": "D_LAYOUT",
    "OUTSIDE_ENVELOPE": "D_LAYOUT",
    "CLEARANCE_VIOLATION": "E_BUILD",
    "OSCILLATION_LOOP": "D_LAYOUT",
    "RETRY_BUDGET_EXHAUSTED": "E_BUILD",
}

PLACEHOLDER_MATERIAL = "conflict_placeholder"


@dataclass
class ConflictCounterexample:
    code: str
    stage: str
    owner_stage: str
    object_ids: list[str]
    summary: str
    measured: dict = field(default_factory=dict)
    limit: dict = field(default_factory=dict)
    suggested_actions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "stage": self.stage,
            "ownerStage": self.owner_stage,
            "objectIds": list(self.object_ids),
            "summary": self.summary,
            "measured": deepcopy(self.measured),
            "limit": deepcopy(self.limit),
            "suggestedActions": list(self.suggested_actions),
        }


@dataclass
class StageGateResult:
    stage: str
    passed: bool
    checks: list[str]
    counterexamples: list[ConflictCounterexample] = field(default_factory=list)
    duration_ms: float = 0.0

    def to_dict(self) -> dict:
        return {
            "stage": self.stage,
            "passed": self.passed,
            "checks": list(self.checks),
            "counterexamples": [c.to_dict() for c in self.counterexamples],
            "durationMs": round(self.duration_ms, 3),
        }


@dataclass
class EscalationDecision:
    level: str  # L1_RETRY | L2_BACKTRACK | L3_DEGRADE_PLACEHOLDER
    from_stage: str
    target_stage: str
    locked_ids: list[str]
    reason: str
    counterexample: ConflictCounterexample
    placeholder_spec: dict | None = None

    def to_dict(self) -> dict:
        return {
            "level": self.level,
            "fromStage": self.from_stage,
            "targetStage": self.target_stage,
            "lockedIds": list(self.locked_ids),
            "reason": self.reason,
            "counterexample": self.counterexample.to_dict(),
            "placeholder": deepcopy(self.placeholder_spec),
        }


@dataclass
class StageSnapshot:
    snapshot_id: str
    stage: str
    locked_ids: list[str]
    payload_digest: str
    payload: dict
    created_at: str

    def meta(self) -> dict:
        return {
            "snapshotId": self.snapshot_id,
            "stage": self.stage,
            "lockedIds": list(self.locked_ids),
            "digest": self.payload_digest,
            "at": self.created_at,
        }


def _rect_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float], eps: float = 1e-4) -> bool:
    return (
        min(a[2], b[2]) - max(a[0], b[0]) > eps
        and min(a[3], b[3]) - max(a[1], b[1]) > eps
    )


class GateValidator:
    """Zero-LLM deterministic invariant checks between MAS stages."""

    @staticmethod
    def check_intent_gate(plan: dict) -> StageGateResult:
        t0 = perf_counter()
        checks = ["site_dimensions", "aisle_bounds", "required_items", "budget_bounds"]
        issues: list[ConflictCounterexample] = []

        size = plan.get("size") or plan.get("sizeM")
        if (
            not isinstance(size, (list, tuple))
            or len(size) != 3
            or not all(isinstance(v, (int, float)) and 0.5 <= float(v) <= 2000.0 for v in size)
        ):
            issues.append(
                ConflictCounterexample(
                    code="INVALID_DIMENSIONS",
                    stage="A_INTENT",
                    owner_stage="A_INTENT",
                    object_ids=["site"],
                    summary="场地或房间尺寸超出合法物理范围 (0.5m–2000m)",
                    measured={"sizeM": size},
                    limit={"minM": 0.5, "maxM": 2000.0},
                    suggested_actions=["在方案确认中修正场地三维尺寸"],
                )
            )
        else:
            aisle = plan.get("aisle")
            if isinstance(aisle, (list, tuple)) and len(aisle) == 3:
                if any(float(a) > float(s) for a, s in zip(aisle, size)):
                    issues.append(
                        ConflictCounterexample(
                            code="IMPOSSIBLE_REQUIREMENT",
                            stage="A_INTENT",
                            owner_stage="A_INTENT",
                            object_ids=["aisle"],
                            summary="预留通道尺寸大于房间净尺寸，需求自身矛盾",
                            measured={"aisleM": list(aisle)},
                            limit={"roomSizeM": list(size)},
                            suggested_actions=["缩小通道尺寸", "扩大房间净尺寸"],
                        )
                    )
            items = plan.get("items") or plan.get("furniture") or []
            total_area = 0.0
            for idx, item in enumerate(items):
                dims = item.get("size") or item.get("sizeM")
                count = int(item.get("count", 1))
                if count <= 0 or count > 200:
                    issues.append(
                        ConflictCounterexample(
                            code="IMPOSSIBLE_REQUIREMENT",
                            stage="A_INTENT",
                            owner_stage="A_INTENT",
                            object_ids=[str(item.get("id") or item.get("name") or f"item_{idx}")],
                            summary="对象数量超出单场景安全上限",
                            measured={"count": count},
                            limit={"min": 1, "max": 200},
                            suggested_actions=["减少同类对象数量或拆分为多个分区"],
                        )
                    )
                if isinstance(dims, (list, tuple)) and len(dims) >= 2:
                    total_area += float(dims[0]) * float(dims[1]) * max(count, 1)
            site_area = float(size[0]) * float(size[1])
            if site_area > 0 and total_area > site_area * 0.95:
                issues.append(
                    ConflictCounterexample(
                        code="PLOT_OVERFLOW",
                        stage="A_INTENT",
                        owner_stage="A_INTENT",
                        object_ids=["site"],
                        summary=f"所需建筑/陈设总占地 {total_area:.1f} m² 超出场地可用面积 {site_area * 0.95:.1f} m²",
                        measured={"requiredAreaM2": round(total_area, 2)},
                        limit={"usableAreaM2": round(site_area * 0.95, 2)},
                        suggested_actions=["扩大场地面积", "减少建筑或陈设数量", "缩小部分对象占地"],
                    )
                )

        return StageGateResult(
            stage="A_INTENT",
            passed=not issues,
            checks=checks,
            counterexamples=issues,
            duration_ms=(perf_counter() - t0) * 1000.0,
        )

    @staticmethod
    def check_layout_gate(layout: dict) -> StageGateResult:
        """Check D_LAYOUT against B_SITE terrain/water/corridors and footprint fits."""
        t0 = perf_counter()
        checks = ["site_bounds", "plot_capacity", "water_land_separation", "corridor_clearance", "footprint_non_overlap"]
        issues: list[ConflictCounterexample] = []

        site_w, site_d = map(float, layout.get("siteSizeM", [100.0, 100.0])[:2])
        water_zones = [tuple(map(float, z[:4])) for z in layout.get("waterZones", [])]
        corridors = [tuple(map(float, c[:4])) for c in layout.get("corridors", [])]
        placements = layout.get("placements", [])

        rects: list[tuple[str, tuple[float, float, float, float]]] = []
        for p in placements:
            oid = str(p["id"])
            x, y = float(p["x"]), float(p["y"])
            w, d = float(p["w"]), float(p["d"])
            rect = (x, y, x + w, y + d)
            allow_water = bool(p.get("allowWater", False))
            plot_w = p.get("plotW")
            plot_d = p.get("plotD")

            if plot_w is not None and plot_d is not None:
                if w > float(plot_w) + 1e-4 or d > float(plot_d) + 1e-4:
                    issues.append(
                        ConflictCounterexample(
                            code="PLOT_OVERFLOW",
                            stage="D_LAYOUT",
                            owner_stage="D_LAYOUT",
                            object_ids=[oid],
                            summary=f"对象 {oid} 占地 {w:.1f}×{d:.1f}m 超出分配地块 {float(plot_w):.1f}×{float(plot_d):.1f}m",
                            measured={"widthM": w, "depthM": d},
                            limit={"plotWidthM": float(plot_w), "plotDepthM": float(plot_d)},
                            suggested_actions=["扩大该地块边界", "缩小对象占地", "降级为白模占位待人工调整"],
                        )
                    )

            if rect[0] < -1e-4 or rect[1] < -1e-4 or rect[2] > site_w + 1e-4 or rect[3] > site_d + 1e-4:
                issues.append(
                    ConflictCounterexample(
                        code="OUTSIDE_ENVELOPE",
                        stage="D_LAYOUT",
                        owner_stage="D_LAYOUT",
                        object_ids=[oid],
                        summary=f"对象 {oid} 越出场地边界 [0..{site_w:.1f}, 0..{site_d:.1f}]",
                        measured={"rect": [round(v, 3) for v in rect]},
                        limit={"siteSizeM": [site_w, site_d]},
                        suggested_actions=["将对象向场地内平移", "扩大场地范围"],
                    )
                )

            if not allow_water:
                for wz in water_zones:
                    if _rect_overlap(rect, wz):
                        issues.append(
                            ConflictCounterexample(
                                code="WATER_LAND_CONFLICT",
                                stage="D_LAYOUT",
                                owner_stage="B_SITE",
                                object_ids=[oid],
                                summary=f"陆地对象 {oid} 落入水域/禁建区 {wz}",
                                measured={"rect": [round(v, 3) for v in rect]},
                                limit={"waterZone": [round(v, 3) for v in wz]},
                                suggested_actions=["退回 B_SITE 调整岸线或平台落点", "将对象迁至有效陆地地块", "改为浮台/水上构筑物"],
                            )
                        )
                        break

            for cr in corridors:
                if _rect_overlap(rect, cr):
                    issues.append(
                        ConflictCounterexample(
                            code="CORRIDOR_BLOCKED",
                            stage="D_LAYOUT",
                            owner_stage="D_LAYOUT",
                            object_ids=[oid],
                            summary=f"对象 {oid} 侵占预留通道/道路 {cr}",
                            measured={"rect": [round(v, 3) for v in rect]},
                            limit={"corridor": [round(v, 3) for v in cr]},
                            suggested_actions=["平移对象避开通道", "在 D_LAYOUT 重规划道路走向"],
                        )
                    )
                    break

            for other_id, other_rect in rects:
                if _rect_overlap(rect, other_rect):
                    issues.append(
                        ConflictCounterexample(
                            code="FOOTPRINT_OVERLAP",
                            stage="D_LAYOUT",
                            owner_stage="D_LAYOUT",
                            object_ids=[other_id, oid],
                            summary=f"对象 {oid} 与已落位对象 {other_id} 占地重叠",
                            measured={"rectA": [round(v, 3) for v in other_rect], "rectB": [round(v, 3) for v in rect]},
                            limit={"minSeparationM": 0.0},
                            suggested_actions=["重排重叠对象", "缩小次要对象占地", "对冲突对象降级占位"],
                        )
                    )
            rects.append((oid, rect))

        return StageGateResult(
            stage="D_LAYOUT",
            passed=not issues,
            checks=checks,
            counterexamples=issues,
            duration_ms=(perf_counter() - t0) * 1000.0,
        )

    @staticmethod
    def check_build_gate(built_items: list[dict], layout: dict) -> StageGateResult:
        """Check E_BUILD outputs against assigned envelopes and vertical clearances."""
        t0 = perf_counter()
        checks = ["envelope_containment", "vertical_clearance", "required_coverage"]
        issues: list[ConflictCounterexample] = []

        expected = {str(p["id"]): p for p in layout.get("placements", [])}
        built_by_id = {str(b["id"]): b for b in built_items}
        corridors_3d = layout.get("clearances3d", [])

        for oid, p in expected.items():
            if oid not in built_by_id:
                issues.append(
                    ConflictCounterexample(
                        code="RETRY_BUDGET_EXHAUSTED",
                        stage="E_BUILD",
                        owner_stage="E_BUILD",
                        object_ids=[oid],
                        summary=f"必需对象 {oid} 未能完成构建",
                        measured={"built": False},
                        limit={"required": True},
                        suggested_actions=["单件重试", "退回规划缩小规格", "生成白模占位保留其余场景"],
                    )
                )
                continue
            b = built_by_id[oid]
            bw, bd, bh = float(b["w"]), float(b["d"]), float(b.get("h", 3.0))
            pw, pd = float(p["w"]), float(p["d"])
            max_h = float(p.get("maxH", 100.0))
            if bw > pw + 1e-4 or bd > pd + 1e-4 or bh > max_h + 1e-4:
                issues.append(
                    ConflictCounterexample(
                        code="OUTSIDE_ENVELOPE",
                        stage="E_BUILD",
                        owner_stage="D_LAYOUT",
                        object_ids=[oid],
                        summary=f"对象 {oid} 实建包络 {bw:.2f}×{bd:.2f}×{bh:.2f}m 超出分配空间 {pw:.2f}×{pd:.2f}×{max_h:.2f}m",
                        measured={"builtSizeM": [bw, bd, bh]},
                        limit={"envelopeSizeM": [pw, pd, max_h]},
                        suggested_actions=["退回 D_LAYOUT 扩大分配空间", "缩短构件尺寸", "降级白模占位"],
                    )
                )
            bx, by, bz = float(b.get("x", p["x"])), float(b.get("y", p["y"])), float(b.get("z", 0.0))
            b_lo = (bx, by, bz)
            b_hi = (bx + bw, by + bd, bz + bh)
            for clr in corridors_3d:
                c_lo = tuple(map(float, clr["minM"]))
                c_hi = tuple(map(float, clr["maxM"]))
                if all(min(b_hi[i], c_hi[i]) - max(b_lo[i], c_lo[i]) > 1e-4 for i in range(3)):
                    issues.append(
                        ConflictCounterexample(
                            code="CLEARANCE_VIOLATION",
                            stage="E_BUILD",
                            owner_stage="E_BUILD",
                            object_ids=[oid],
                            summary=f"对象 {oid} 侵入三维净空通道 {clr.get('id', 'corridor')}",
                            measured={"objectBoundsM": [list(b_lo), list(b_hi)]},
                            limit={"clearanceBoundsM": [list(c_lo), list(c_hi)]},
                            suggested_actions=["抬高或缩短悬挂/突出构件", "横向移出通道范围"],
                        )
                    )

        return StageGateResult(
            stage="E_BUILD",
            passed=not issues,
            checks=checks,
            counterexamples=issues,
            duration_ms=(perf_counter() - t0) * 1000.0,
        )


class ResilienceController:
    """Bounded L1/L2/L3 escalation controller with stage snapshots & loop guard."""

    def __init__(self, *, max_l1_retries: int = 2, max_l2_backtracks: int = 2):
        self.max_l1_retries = max_l1_retries
        self.max_l2_backtracks = max_l2_backtracks
        self.gates: list[StageGateResult] = []
        self.decisions: list[EscalationDecision] = []
        self.snapshots: dict[str, StageSnapshot] = {}
        self.snapshot_history: list[dict] = []
        self.placeholders: list[dict] = []
        self._l1_counts: dict[tuple[str, str], int] = {}
        self._l2_counts: dict[tuple[str, str], int] = {}
        self._signatures: dict[tuple[str, str], list[str]] = {}
        self.saved_llm_calls: int = 0

    def record_gate(self, result: StageGateResult, *, prevented_downstream_calls: int = 0) -> StageGateResult:
        self.gates.append(result)
        if not result.passed:
            self.saved_llm_calls += max(0, int(prevented_downstream_calls))
        return result

    def save_snapshot(self, stage: str, payload: dict, locked_ids: list[str] | None = None) -> StageSnapshot:
        require(stage in STAGES, f"未知阶段 {stage}")
        copied = deepcopy(payload)
        snap = StageSnapshot(
            snapshot_id="snap_" + uid()[:10],
            stage=stage,
            locked_ids=sorted(set(locked_ids or [])),
            payload_digest=digest(canonical(copied)),
            payload=copied,
            created_at=now(),
        )
        self.snapshots[stage] = snap
        self.snapshot_history.append(snap.meta())
        return snap

    def rollback_to(self, stage: str) -> dict | None:
        snap = self.snapshots.get(stage)
        return deepcopy(snap.payload) if snap else None

    def decide(
        self,
        issue: ConflictCounterexample,
        *,
        locked_ids: list[str] | None = None,
        fallback_bounds: dict | None = None,
    ) -> EscalationDecision:
        primary_obj = issue.object_ids[0] if issue.object_ids else "scene"
        locked = sorted(set(locked_ids or []) - set(issue.object_ids))
        key = (issue.stage, primary_obj)
        sig = f"{issue.code}:{canonical(issue.measured).decode('ascii', 'ignore')}"

        seen_sigs = self._signatures.setdefault(key, [])
        oscillating = sig in seen_sigs
        seen_sigs.append(sig)

        l1_used = self._l1_counts.get(key, 0)
        owner = issue.owner_stage or OWNER_STAGE.get(issue.code, issue.stage)
        upstream_differs = owner in STAGES and STAGES.index(owner) < STAGES.index(issue.stage)

        # L1: bounded same-stage self-repair if not oscillating and local-owned
        if not oscillating and not upstream_differs and l1_used < self.max_l1_retries:
            self._l1_counts[key] = l1_used + 1
            decision = EscalationDecision(
                level="L1_RETRY",
                from_stage=issue.stage,
                target_stage=issue.stage,
                locked_ids=locked,
                reason=f"第 {l1_used + 1}/{self.max_l1_retries} 次同层受限自愈 ({issue.code})",
                counterexample=issue,
            )
            self.decisions.append(decision)
            return decision

        # L2: root-cause upstream backtrack with locked passed items
        bt_key = (owner, primary_obj)
        l2_used = self._l2_counts.get(bt_key, 0)
        if upstream_differs and l2_used < self.max_l2_backtracks:
            self._l2_counts[bt_key] = l2_used + 1
            decision = EscalationDecision(
                level="L2_BACKTRACK",
                from_stage=issue.stage,
                target_stage=owner,
                locked_ids=locked,
                reason=(
                    f"{'检测到重复振荡，' if oscillating else ''}"
                    f"按根因 {issue.code} 回退至 {owner}（第 {l2_used + 1}/{self.max_l2_backtracks} 次），"
                    f"锁定已通过的 {len(locked)} 个对象"
                ),
                counterexample=issue,
            )
            self.decisions.append(decision)
            return decision

        # L3: circuit breaker -> graceful degradation to conflict placeholder
        placeholder = {
            "version": "Placeholder-1",
            "objectId": primary_obj,
            "code": issue.code,
            "stage": issue.stage,
            "ownerStage": owner,
            "summary": issue.summary,
            "bounds": deepcopy(fallback_bounds or {"x": 0.0, "y": 0.0, "z": 0.0, "w": 2.0, "d": 2.0, "h": 2.4}),
            "suggestedActions": list(issue.suggested_actions or ["手动调整尺寸或删除占位", "修改需求后重跑该局部"]),
        }
        self.placeholders.append(placeholder)
        self.saved_llm_calls += 3  # avoids futile extra retry/review cycles
        decision = EscalationDecision(
            level="L3_DEGRADE_PLACEHOLDER",
            from_stage=issue.stage,
            target_stage="F_REVIEW",
            locked_ids=locked,
            reason=(
                f"触发熔断（{'重复振荡' if oscillating else '重试/回退已达上限'}）："
                f"将 {primary_obj} 降级为白模冲突占位，保留其余 {len(locked)} 个已通过对象"
            ),
            counterexample=issue,
            placeholder_spec=placeholder,
        )
        self.decisions.append(decision)
        return decision

    def summary(self) -> dict:
        level_counts = {"L1_RETRY": 0, "L2_BACKTRACK": 0, "L3_DEGRADE_PLACEHOLDER": 0}
        for d in self.decisions:
            level_counts[d.level] = level_counts.get(d.level, 0) + 1
        return {
            "version": "Resilience-1",
            "gatesTotal": len(self.gates),
            "gatesBlocked": sum(not g.passed for g in self.gates),
            "escalations": level_counts,
            "placeholders": deepcopy(self.placeholders),
            "snapshots": list(self.snapshot_history),
            "savedLlmCallsEstimate": self.saved_llm_calls,
            "gateHistory": [g.to_dict() for g in self.gates],
            "decisionHistory": [d.to_dict() for d in self.decisions],
        }


def attach_placeholder_to_scene(scene_data: dict, assets: dict, placeholder_spec: dict) -> dict:
    """Materialize an L3 conflict placeholder as a valid closed WIR-C2 box object."""
    bounds = placeholder_spec["bounds"]
    w = max(0.2, float(bounds.get("w", 2.0)))
    d = max(0.2, float(bounds.get("d", 2.0)))
    h = max(0.2, float(bounds.get("h", 2.4)))
    x = float(bounds.get("x", 0.0)) + w / 2.0
    y = float(bounds.get("y", 0.0)) + d / 2.0
    z = float(bounds.get("z", 0.0))

    # Clamp inside scene settings.sizeM if present so SceneCheck stays valid.
    extent = scene_data.get("settings", {}).get("sizeM")
    if isinstance(extent, (list, tuple)) and len(extent) == 3:
        w = min(w, max(0.2, float(extent[0]) - 0.05))
        d = min(d, max(0.2, float(extent[1]) - 0.05))
        h = min(h, max(0.2, float(extent[2]) - 0.05))
        x = float(np.clip(x, w / 2.0 + 0.01, float(extent[0]) - w / 2.0 - 0.01))
        y = float(np.clip(y, d / 2.0 + 0.01, float(extent[1]) - d / 2.0 - 0.01))
        z = float(np.clip(z, 0.0, max(0.0, float(extent[2]) - h - 0.01)))

    existing_mats = {m["id"] for m in scene_data.get("materials", [])}
    if PLACEHOLDER_MATERIAL not in existing_mats:
        scene_data.setdefault("materials", []).append(
            {
                "id": PLACEHOLDER_MATERIAL,
                "baseColor": [0.95, 0.48, 0.12, 0.85],
                "metallic": 0.0,
                "roughness": 0.65,
                "emissive": [0.35, 0.12, 0.02],
            }
        )

    mesh = basic("box", {"size": [w, d, h]})
    asset = Asset(mesh, "box", "1.0", {"size": [w, d, h]})
    assets[asset.id] = asset

    oid = str(placeholder_spec["objectId"])
    if not oid.startswith("placeholder_"):
        oid = f"placeholder_{oid}"
    existing_ids = {o["id"] for o in scene_data.get("objects", [])}
    if oid in existing_ids:
        oid = f"{oid}_{uid()[:4]}"

    obj = {
        "id": oid,
        "name": f"[冲突占位] {placeholder_spec['objectId']}",
        "kind": "item_placeholder",
        "parentId": scene_data["rootId"],
        "transform": {
            "translationM": [round(x, 4), round(y, 4), round(z, 4)],
            "rotationXyzw": [0.0, 0.0, 0.0, 1.0],
            "scale": [1.0, 1.0, 1.0],
        },
        "geometry": {
            "type": "primitive",
            "shape": "box",
            "sizeM": [w, d, h],
            "pivot": "base",
            "placeholder": deepcopy(placeholder_spec),
        },
        "assetRef": asset.id,
        "materialSlots": [PLACEHOLDER_MATERIAL],
        "styleRef": scene_data["styles"][0]["id"] if scene_data.get("styles") else None,
        "requirementIds": ["conflict_placeholder"],
    }
    scene_data.setdefault("objects", []).append(obj)
    return obj
