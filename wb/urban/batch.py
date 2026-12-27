"""Group independent E proposals in transit. Only validated rows reach their owners."""

from copy import deepcopy

from wb.common import Invalid, uid
from wb.composition.recovery import recoverable
from wb.model import NETWORK_ERRORS
from wb.tasks import parallel

INSTRUCTIONS = """
本次有多个独立目标。逐个读取 targets 中的目标并按上述单项协议设计，所有单项对象放入 results，键严格使用对应目标编号。只返回 {"results":{"编号一":单项对象,"编号二":单项对象}}。不要合并编号、使用名称代替编号或额外解释。"""


def collect(run, root, group, guide, common, targets, validate):
    if len(targets) < 2 or not getattr(run.model, "plan_relations", False):
        return {}
    keys = list(targets)
    guide += INSTRUCTIONS

    def request(start):
        subset = {k: targets[k] for k in keys[start : start + 4]}
        if len(subset) == 1:
            return {}
        scope = group + str(start)
        task = run.part(root, "world", scope, "分组设计 · " + "、".join(subset))
        ctx = dict(common, targets=subset)
        cp = run.checkpoint
        key = cp.identity("E", "build", guide, ctx, task) if cp else None
        reply = cp.take(key) if cp else None
        reused = reply is not None
        if not reused:
            try:
                reply = run.ask("E", "build", guide, ctx, task, retry=False)
            except Invalid as exc:
                run.check()
                if not recoverable(exc) or str(exc).startswith(
                    (*NETWORK_ERRORS, "模型服务异常")
                ):
                    raise
                reply = {}
        results = reply.get("results") if isinstance(reply, dict) else None
        if not isinstance(results, dict):
            results = {}
        accepted = {}
        for k in subset:
            run.check()
            if not isinstance(results.get(k), dict):
                continue
            try:
                accepted[k] = validate(k, deepcopy(results[k]))
            except (Invalid, TypeError, KeyError, IndexError):
                run.check()
        # Save partial successes, including an empty response when all work
        # fell back to independent proposals. Those have their own checkpoints.
        if cp:
            cp.save(key, {"results": {k: results[k] for k in accepted}})
        status = dict(
            accepted=list(accepted), fallback=[k for k in subset if k not in accepted]
        )
        run.log("batch_validation", scope=scope, reused=reused, **status)
        run.deliver(task, task.brief(), {next(iter(task.scope)): status}, uid())
        return accepted

    return {
        k: v
        for chunk in parallel(request, range(0, len(keys), 4))
        for k, v in chunk.items()
    }
