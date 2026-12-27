"""Request-scoped scheduler. Models never own task IDs, quotas or write grants."""

import secrets
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from . import VERSION
from .common import canonical, digest, require, uid
from .library import now
from .model import NETWORK_ERRORS


@dataclass
class Task:
    id: str
    parent: str | None
    goal: str
    scope: set
    depth: int
    layout: str
    instance: str = field(default_factory=uid)
    delegated: set = field(default_factory=set)
    virtual: bool = False
    version: int = 1
    state: str = "active"

    def brief(self):
        return dict(
            task_id=self.id,
            parent_id=self.parent,
            goal=self.goal,
            instance_id=self.instance,
            depth=self.depth,
            write_scope=sorted(self.scope - self.delegated),
            layout_ref=self.layout,
            brief_version=self.version,
        )


class Scheduler:
    def __init__(self, model, base):
        self.id = uid()
        self.model = model
        self.intent = None
        self.approved_changes = None
        self.site_seed = secrets.randbits(48)
        self.resume_home = self.checkpoint = None
        self.base = base
        self.lock = threading.RLock()
        self.stopped = threading.Event()
        self.calls = []
        self.events = []
        self.tasks = {}
        self.replays = {}
        self.slots = [threading.BoundedSemaphore(2) for _ in range(3)]
        self.used = set()
        self.stage = "准备"
        self.started = now()
        self.sequence = 0
        self.frame = None
        self.choose = None
        self.warnings = []
        self.conclusion = None
        self.repairs = 0
        self.retry_limit = 48
        self._choice_lock = threading.Lock()

    def alternative(self, title, reason, options, **info):
        self.check()
        require(self.choose is not None, reason)
        with self._choice_lock:
            self.check()
            answer = self.choose(
                dict(
                    kind="recovery", title=title, reason=reason, options=options, **info
                )
            )
            self.check()
            require(answer in options, "修复选择无效")
            self.log("recovery_choice", title=title, reason=reason, decision=answer)
            return answer

    def release(self, parent, before):
        """Retire only virtual descendants introduced by this failed attempt."""
        if not parent:
            return
        with self.lock:
            frontier = [parent.id]
            retired = []
            while frontier:
                owner = frontier.pop()
                for key, t in list(self.tasks.items()):
                    if t.virtual and t.parent == owner and key not in before:
                        if owner == parent.id:
                            parent.delegated.difference_update(t.scope)
                        frontier.append(key)
                        retired.append(key)
                        del self.tasks[key]
            if retired:
                self.log("branch_return", task=parent.id, retired=retired)

    def next_id(self):
        self.sequence += 1
        return "t" + str(self.sequence)

    def active(self):
        return not self.stopped.is_set()

    def check(self):
        require(self.active(), "任务已取消")

    def cancel(self):
        with self.lock:
            self.stopped.set()
            for t in self.tasks.values():
                if t.state == "active":
                    t.state = "cancelled"
            self.log("cancel")

    def log(self, event, **payload):
        with self.lock:
            self.events.append({"at": now(), "event": event, **payload})

    def once(self, kind):
        with self.lock:
            self.check()
            require(kind not in self.used, kind + " 额度已用完")
            self.used.add(kind)

    def delegate(self, parent, goal, scope, layout):
        with self.lock:
            self.check()
            scope = set(scope)
            depth = parent.depth + 1 if parent else 0
            require(
                scope
                and depth <= 2
                and sum(not t.virtual for t in self.tasks.values()) < 8
                and len(self.tasks) < 96,
                "E 深度、实例或范围超限",
            )
            if parent:
                require(
                    self.tasks.get(parent.id) is parent
                    and parent.state == "active"
                    and layout == parent.layout
                    and scope < parent.scope
                    and scope.isdisjoint(parent.delegated)
                    and not any(k.split("/", 1)[0] in scope for k in parent.delegated),
                    "重复或越界委派",
                )
                parent.delegated.update(scope)
            task = Task(
                self.next_id(),
                parent.id if parent else None,
                goal,
                scope,
                depth,
                layout,
            )
            self.tasks[task.id] = task
            self.log("delegate", **task.brief())
            return task

    def part(self, parent, owner, key, goal):
        """A virtual design scope never grants a second writer to a WIR object."""
        with self.lock:
            self.check()
            scope = owner + "/" + key
            require(
                self.tasks.get(parent.id) is parent
                and parent.state == "active"
                and owner in parent.scope - parent.delegated
                and key.isidentifier()
                and scope not in parent.delegated
                and parent.depth < 6
                and len(self.tasks) < 96,
                "子设计重复、越界或超出递归预算",
            )
            parent.delegated.add(scope)
            t = Task(
                self.next_id(),
                parent.id,
                goal,
                {scope},
                parent.depth + 1,
                parent.layout,
                virtual=True,
            )
            self.tasks[t.id] = t
            self.log("delegate", **t.brief())
            return t

    def deliver(self, t, token, changes, message):
        with self.lock:
            self.check()
            h = digest(canonical([token, changes]))
            if message in self.replays:
                require(self.replays[message] == h, "重复编号的回执内容不同")
                return
            require(
                self.tasks.get(t.id) is t
                and all(
                    c.state == "done" and c.layout == t.layout
                    for c in self.tasks.values()
                    if c.parent == t.id
                )
                and t.state == "active"
                and token == t.brief()
                and t.scope - t.delegated == set(changes),
                "回执过期或实际写集越界",
            )
            t.state = "done"
            self.replays[message] = h
            self.log(
                "propose", message=message, task=t.id, parent=t.parent, changes=changes
            )

    def ask(self, role, action, guide, context, task=None, retry=True, *, images=None):
        allowed = {
            "A": {"propose"},
            "B": {"propose"},
            "C": {"propose", "draft_skill"},
            "D": {"propose"},
            "E": {"build", "propose", "delegate"},
            "Q": {"assess"},
            "F": {"check"},
        }
        require(
            action in allowed.get(role, set()) and (role != "E" or task),
            "角色动作未授权",
        )
        ctx = dict(base=self.base, run_id=self.id, **context)
        if (
            getattr(self, "asset_scope", None)
            and not self.approved_changes
            and role in ("B", "D", "E")
            and "primary" not in ctx
            and "displays" not in ctx
            and not (role == "E" and "assigned" in ctx and "reviewBudget" in ctx)
        ):
            ctx["assetScope"] = self.asset_scope
            guide += " assetScope 仅供参考，不要回传此字段或其他只读上下文。"
            if self.asset_scope.get("local"):
                guide += (
                    " assetScope.local 是同任务底层 E 的单件分工。selected=true 表示已有复测实例待试放。"
                    "以 assigned.on 和 supportIds 定位预留区。建造时按 measured.sizeM 留出足够的水平实面与净空，避免用相同摆件占掉空位。"
                    "主体、指定数量和硬要求须保留，不得把待试放当作已经交付。其余条目仍由原建造任务负责。"
                )
            else:
                guide += " assetScope 是同一任务 E 提出的待查需求。仅作设计参考，不代表资产已到位，初稿须独立满足原话。"
        if self.intent and role in ("A", "B", "D", "F") and "thisLot" not in ctx:
            if role == "F":
                # Keep proposed connections out of the acceptance criteria.
                ctx["spatialPlan"] = {
                    k: v for k, v in self.intent.items() if k != "links"
                }
            else:
                ctx["spatialPlan"] = self.intent
                guide += " spatialPlan.links 是设计建议，按用户原文和最终确认要求取舍，不得把推断当作硬性验收条件。"
        if self.approved_changes:
            ctx["approvedChanges"] = self.approved_changes
            guide += (
                " approvedChanges 是用户确认的修改。fields 为最终改动字段，清单按名称或编号标识，null 表示删除。"
                "发生冲突时以最终确认字段为准，其次按 instructions 中较新的要求优先。"
                "仅保留原文和 spatialPlan 中未被修改的要求，不得因已替换的旧要求判定失败。"
            )
        if images:
            require(
                role == "Q" and getattr(self.model, "vision", False),
                "动作未获授权，图片只能发给质量代理",
            )
            ctx["imageHashes"] = [digest(data) for data in images]
        if task:
            ctx["brief"] = task.brief()
            require(role == "E" and task.state == "active", "无效 E 任务")
        with self.lock:
            self.check()
            require(self.model.ready, "模型未检测")
            rec = dict(
                action_id=uid(),
                task=task.id if task else role,
                role=role,
                action=action,
                usage=None,
                inputHash=digest(canonical(ctx)),
                at=now(),
            )
            self.calls.append(rec)
            self.stage = (
                role
                + " · "
                + (
                    task.goal
                    if task
                    else {
                        "A": "核对要求",
                        "B": "场地",
                        "C": "内容与风格",
                        "D": "空间规划",
                        "Q": "直接看图评估空间与美观",
                        "F": "证据复核",
                    }[role]
                )
            )
        try:
            if images:
                rec["imageHashes"] = ctx["imageHashes"]
            result = self.model.request(
                role, action, guide, ctx, rec, **({"images": images} if images else {})
            )
            self.check()
            rec["response"] = result
            return result
        except Exception as e:
            rec["error"] = str(e)
            if retry and str(e).startswith(
                (*NETWORK_ERRORS, "模型服务异常 HTTP 5", "模型响应被截断")
            ):
                self.log("request_retry", role=role, reason=str(e))
                if self.stopped.wait(0.5):
                    self.check()
                return self.ask(
                    role,
                    action,
                    guide + " 返回紧凑的完整 JSON，避免重复和截断。",
                    context,
                    task,
                    False,
                    images=images,
                )
            if retry and str(e) == "字段不匹配，要求 action arguments":
                return self.ask(
                    role,
                    action,
                    guide + " 上次外层字段缺失，严格使用双层 JSON。",
                    context,
                    task,
                    False,
                    images=images,
                )
            raise

    def report(self):
        return dict(
            version=VERSION,
            outcome=self.conclusion,
            warnings=list(self.warnings),
            run_id=self.id,
            model=self.model.model,
            provider=getattr(self.model, "host", None),
            base=self.base,
            started=self.started,
            calls=self.calls,
            events=self.events,
            cancelled=not self.active(),
        )


def parallel(function, items):
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(function, items))
