"""Rollback scope, ReviewLink-5. No providers or generated objects."""

from types import SimpleNamespace as NS

import pytest

from wb import design_review, lighting_recheck
from wb.common import Invalid
from wb.tasks import Scheduler


@pytest.mark.parametrize(
    "outcome", ["retry", "incomplete", "later", "accept", "deny", "lost"]
)
def test_reject_only_retires_trial_children(monkeypatch, outcome):
    run = Scheduler(NS(lighting_review=True), "base")
    parent = run.delegate(None, "原授权", {"item", "other"}, "layout")
    delegate = run.delegate(parent, "其他实权", {"other"}, "layout")
    sibling = run.part(delegate, "other", "assemblyRevision", "其他任务")
    prior = run.part(parent, "item", "frontage", "原有工作")
    run.deliver(prior, prior.brief(), {next(iter(prior.scope)): "done"}, "front")
    old_tasks = dict(run.tasks)
    original = (None, NS(id="original"))
    trial = (None, NS(id="trial"))
    record = dict(task=parent.id, trialRaw="trial", trialAsset="lit", sourceAsset="raw")
    monkeypatch.setattr(
        lighting_recheck, "before_floor", lambda *a, **kw: (trial, record)
    )
    invoked = []
    trial_tasks = []

    def inspect(built):
        invoked.append(built)
        if built is original:
            assert set(run.tasks) == set(old_tasks)
            assert (
                run.tasks[sibling.id] is sibling and run.tasks[delegate.id] is delegate
            )
            assert parent.delegated == {"item/frontage", "other"}
            assert run.warnings == ["试稿待核"]
            assert run.repairs == 1
        child = run.part(parent, "item", "assemblyRevision", "实物核对")
        if built is original:
            assert child.id not in trial_tasks
            if outcome == "later":
                raise Invalid("原稿复验失败")
            return built, dict(valid=True)
        leaf = run.part(child, next(iter(child.scope)), "detail", "细部")
        trial_tasks.extend([child.id, leaf.id])
        if outcome == "deny":
            raise Invalid("鉴权失败")
        if outcome == "lost":
            parent.delegated.add("item")
            raise Invalid("写域失效")
        if outcome != "accept":
            run.warnings.append("试稿待核")
            run.repairs += 1
        if outcome == "incomplete":
            raise Invalid("量测失败")
        run.deliver(leaf, leaf.brief(), {next(iter(leaf.scope)): "ok"}, "leaf")
        run.deliver(child, child.brief(), {next(iter(child.scope)): "trial"}, "child")
        return built, dict(valid=outcome == "accept")

    def check(record, owner, before, after, review, study):
        if not review["valid"]:
            raise Invalid("不同稿")

    monkeypatch.setattr(design_review, "checked_light", check)

    def execute():
        return design_review.floor(
            NS(run=run, builder=None),
            parent,
            "item",
            "原话",
            {},
            original,
            inspect,
            enabled=True,
            locked=(),
        )

    if outcome in ("deny", "lost"):
        with pytest.raises(Invalid, match="鉴权|写域"):
            execute()
        assert invoked == [trial]
        assert "item/assemblyRevision" in parent.delegated
        return
    if outcome == "accept":
        assert execute() == (trial, dict(valid=True), record)
        assert invoked == [trial] and all(i in run.tasks for i in trial_tasks)
        assert "item/assemblyRevision" in parent.delegated
        assert not any(e["event"] == "branch_return" for e in run.events)
        return
    if outcome == "later":
        with pytest.raises(Invalid, match="原稿复验失败"):
            execute()
    else:
        assert execute() == (original, dict(valid=True), None)
    assert invoked == [trial, original]
    assert "item/assemblyRevision" in parent.delegated
    assert set(trial_tasks).isdisjoint(run.tasks)
    assert [set(e["retired"]) for e in run.events if e["event"] == "branch_return"] == [
        set(trial_tasks)
    ]
    assert run.tasks[prior.id] is prior and prior.state == "done"
