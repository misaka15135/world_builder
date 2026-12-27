"""LocalAssets-1. Tool surface for one target in an existing E task. No model loop."""

from copy import deepcopy

from .assetlib_bridge import convert
from .assetlib_contact import UnverifiedContact
from .assetlib_design import DesignSession
from .assetlib_scene import stamp
from .assetlib_tools import DEFAULT_ASSET_BUDGET, PBR_NOTE, _reason
from .common import AXES, UNITS, canonical, digest, require, uid, vector

VERSION = "LocalAssets-1"
GUIDE = (
    """这是已分派目标的可选静态资产工具。每次操作平铺 tool 和参数，除 decide 和 decide_reuse 外写单行 reason。
用途与尺寸仅作参照。可分别 search 不同用途，按需填三轴 min_size_m、max_size_m，单次多词取交集。
可用 split 和 indices 拆分零命中的查询。自主 inspect 比较、look 看图或拒用。decide 逐项给出理由，selected=null 为全部拒绝。
A/B/C 是已用槽位的贴图覆盖级别，不能证明质量优劣。可用 nodes、measure_nodes、look_nodes 核查源节点组，明确复用整件后另用 branch_nodes 建立分支。
可缩放当前实例和修改已用材质因子，不能任意切割网格或替换贴图。
当前实例请 observe 复测。试放结果只在当前稿有效，未通过不等于实际穿插。不得将试用当作正式交付。"""
    + PBR_NOTE
)


def _limits(facts, size):
    actual = facts["sizeM"]
    channels = facts["quality"]
    return dict(
        quality=deepcopy(channels),
        uniformAxes=[a for a, x in zip("XYZ", actual) if x > 0],
        independentXYZ=min(actual) > 0,
        sizeDeltaM=[x - y for x, y in zip(actual, size)] if size is not None else None,
        materialFactors=["baseColorFactor", "metallicFactor", "roughnessFactor"],
        slotMaps=[
            dict(slot=i, maps=sorted(facts["materials"][i]["maps"]))
            for i in channels["usedSlots"]
        ],
    )


class LocalAssets:
    """Host owns invocation and delivery. Never accept task identities or grants from E."""

    def __init__(
        self,
        run,
        task,
        *,
        target,
        catalog,
        size_m=None,
        purpose=None,
        clearances=(),
        budget=DEFAULT_ASSET_BUDGET,
    ):
        require(
            isinstance(target, str) and target in task.scope - task.delegated,
            "目标不在当前任务写域",
        )
        require(
            size_m is None or vector(size_m, 3, 1e-6, 1e5), "局部参考尺寸须为三轴正数米"
        )
        if purpose is not None:
            _reason(purpose, "purpose")
        require(type(budget) is int and 1 <= budget <= 24, "局部工具轮数需要 1 至 24")
        self.remaining = budget
        self.target = target
        self.size = deepcopy(size_m)
        self.purpose = purpose
        self.session = DesignSession(
            run, task, task.goal, catalog=catalog, clearances=clearances
        )
        self.session.reader.namespace = uid()[:12] + "_"
        self.closed = False
        self.last_feedback = None
        self.last_contact = None
        self._token = None
        self._run_id = run.id
        if getattr(run, "approved_changes", None):
            self.session.vision = self.session.reader.vision = None

    def _check(self):
        s = self.session
        s._check()
        require(
            not self.closed
            and s.run.id == self._run_id
            and self.target in s.owner["write_scope"],
            "局部工具已结束或任务不符",
        )
        reader = s.reader
        reader.refresh()
        return reader

    def _allowed(self, menu):
        if self.session.catalog is None:
            for k in ("browse", "search"):
                menu.pop(k, None)
        for k in ("submit", "request_build"):
            menu.pop(k, None)
        return menu

    def context(self, *, remaining=None):
        reader = self._check()
        if remaining is not None:
            require(
                type(remaining) is int and 0 <= remaining <= self.remaining,
                "宿主只能收紧剩余轮数",
            )
            self.remaining = remaining
        ctx = deepcopy(reader.context())
        self._allowed(ctx["tools"])
        if not self.remaining:
            ctx["tools"] = {}
        for k, facts in reader.viewed.items():
            ctx["measurements"][k].update(_limits(facts, self.size))
        return dict(
            ctx,
            version=VERSION,
            units=UNITS,
            axes=AXES,
            target=self.target,
            referenceSizeM=deepcopy(self.size),
            purpose=self.purpose,
            feedback=deepcopy(self.last_feedback),
            remaining=self.remaining,
            reviewBudget=reader.review_budget(self.remaining, handoff=True)
            if self.session.catalog
            else None,
            contact=deepcopy(self.last_contact)
            if reader.current
            and self.last_contact
            and self.last_contact["revision"] == reader.current["version"]
            else None,
        )

    def call(self, order, *, remaining_after=None):
        reader = self._check()
        require(self.remaining > 0, "局部工具预算已用完")
        if remaining_after is None:
            remaining_after = self.remaining - 1
        require(
            type(remaining_after) is int and 0 <= remaining_after < self.remaining,
            "剩余轮数不能超出授权",
        )
        self.remaining = remaining_after
        name = order.get("tool") if isinstance(order, dict) else None
        require(
            isinstance(name, str) and name in self._allowed(reader.menu()),
            "操作超出当前局部工具范围",
        )
        if self.session.value is None:
            result = reader.call(order)
        else:
            if name == "place":
                self.last_contact = None
                self._token = None
            try:
                result = reader.call(order, remaining_after=remaining_after)
            except UnverifiedContact as exc:
                self._check()
                self.last_contact = deepcopy(exc.detail)
                self.session.run.log(
                    "assetlib_local_contact",
                    task=self.session.task.id,
                    target=self.target,
                    contact=deepcopy(exc.detail),
                )
                raise
        self._check()
        if name == "inspect":
            for facts in result.values():
                facts["limits"] = _limits(facts, self.size)
        if (
            name == "search"
            and self.session.catalog is not None
            and reader.searches
            and reader.searches[-1]["offset"] == 0
        ):
            alternatives = reader.scaled_options()
            if alternatives:
                result["scaledOptions"] = alternatives
                result["scaleNote"] = (
                    "原尺寸不符合。未改变检索词和其他过滤条件。仅在允许等比调整时参照 uniformFactor 倍率区间，原件尺寸单位米。未修改或选中任何实物。"
                )
        if name in (
            "decide",
            "decide_reuse",
            "branch_nodes",
            "reuse",
            "revise",
            "undo",
            "place",
            "stop",
            "keep",
        ):
            self._token = None
        self.closed = name in ("stop", "keep")
        self.session.run.log(
            "assetlib_local",
            version=VERSION,
            task=self.session.task.id,
            target=self.target,
            order=deepcopy(order),
            result=deepcopy(result),
        )
        return deepcopy(result)

    def bind(self, value):
        """Continue with the same owner on one scene. No overwrite of an existing object."""
        prior = self._check()
        scene = self.session.bind(value)
        reader = self._check()
        reader.output_id = self.target
        self._token = None
        if prior.decision and prior.decision["selected"] is not None:
            require(
                prior.decision["selected"]
                in {reader.results[k] for k in reader.viewed},
                "已选来源失效，请重查",
            )
            if prior.current:
                row, _, model = self.session.catalog.resolve(prior.current["instance"])
                require(
                    prior.current == row and row["ref"] == prior.decision["selected"],
                    "交接实例版本已变",
                )
                if prior.observation:
                    require(
                        digest(canonical(model.doc)) == prior.observation["gltfSHA256"],
                        "交接量测已过期",
                    )
                reader.current = deepcopy(row)
                reader.observation = deepcopy(prior.observation)
                reader.current_visual = deepcopy(prior.current_visual)
            reader.decision = deepcopy(prior.decision)
        return scene

    def _receipt(self):
        reader = self._check()
        row = reader.current
        require(row and reader.observation, "需要当前实例和 observe 复验")
        latest, _, model = self.session.catalog.resolve(row["instance"])
        require(
            latest == row
            and digest(canonical(model.doc)) == reader.observation["gltfSHA256"],
            "实例版本已变",
        )
        key = next((k for k in reader.viewed if reader.results[k] == row["ref"]), None)
        require(
            key and reader.decision and reader.decision["decision"] == row["decision"],
            "实物未绑定本次选择",
        )
        trial = getattr(reader, "report", None)
        if trial:
            require(
                trial["scene"] == stamp(reader.offer)
                and trial["objectId"] == self.target
                and trial["revision"] == row["version"],
                "试放稿过期或越界",
            )
        return dict(
            version=VERSION,
            units=UNITS,
            axes=AXES,
            target=self.target,
            candidate=key,
            recordSHA256=reader.bindings[key],
            sourceRef=row["ref"],
            decision=row["decision"],
            instance=row["instance"],
            revision=row["version"],
            track=row["track"],
            baseline=self.session.scene,
            trialScene=trial and trial["scene"],
            sizeM=deepcopy(reader.observation["sizeM"]),
            nodeSelection=deepcopy(row.get("nodeSelection")),
            quality=deepcopy(reader.observation["quality"]),
            candidateViews=deepcopy([f for f in reader.visual if f["id"] == key]),
            sourceNodeViews=deepcopy(
                [
                    v
                    for v in reader.node_views.views
                    if v["id"] == key
                    and row.get("nodeSelection", {}).get("selection") == v["selection"]
                ]
            ),
            revisionViews=deepcopy(
                [f for f in reader.current_visual if f["version"] == row["version"]]
            ),
        )

    def handoff(self):
        receipt = self._receipt()
        self._token = digest(canonical([self._run_id, self.session.owner, receipt]))
        return dict(receipt, token=self._token)

    def _verify(self, token):
        require(self._token and token == self._token, "回执未签发、跨任务或已失效")
        receipt = self._receipt()
        require(
            token == digest(canonical([self._run_id, self.session.owner, receipt])),
            "回执内容已变化",
        )
        return receipt

    def output(self, token):
        """For the trusted host only. Raw provenance and files must stay out of E context."""
        r = self._verify(token)
        return convert(self.session.catalog, r["instance"], r["revision"])

    def trial(self, token):
        require(self._verify(token)["trialScene"], "回执没有试放稿")
        return deepcopy(self.session.reader.offer)

    def feedback(self, token, reason):
        r = self._verify(token)
        _reason(reason, "feedback")
        self.last_feedback = dict(
            revision=r["revision"], trialScene=r["trialScene"], reason=reason
        )
        self.session.run.log(
            "assetlib_local_feedback",
            task=self.session.task.id,
            target=self.target,
            **self.last_feedback,
        )
