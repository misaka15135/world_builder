"""Standard city groups retain per-item validation, scopes and recovery."""

from copy import deepcopy

import pytest

from tests.test_handbook import setup_flow
from tests.test_urban import PLAN
from wb.checkpoint import Checkpoint
from wb.common import Invalid, uid
from wb.tasks import Scheduler
from wb.urban import batch, handbook


class Model:
    ready = plan_relations = True
    model = "fixture"

    def request(self, role, action, guide, ctx, rec):
        assert set(ctx["targets"]) == {"b0", "b1", "b2", "b3"}
        return dict(results=dict(b2=dict(n=3), b1={}, b0=dict(n=1), extra=dict(n=9)))


def collect(run):
    root = run.delegate(None, "城市", ["world"], "layout")
    rows = batch.collect(
        run,
        root,
        "forms",
        "独立设计",
        {},
        {"b" + str(i): {} for i in range(5)},
        lambda _, r: r.pop("n"),
    )
    run.deliver(root, root.brief(), {"world": rows}, uid())
    return rows


def test_order_partial_resume(tmp_path):
    for i in range(2):
        run = Scheduler(Model(), {})
        run.resume_home = tmp_path
        run.choose = lambda _: "resume"
        run.checkpoint = Checkpoint(run, "城镇")
        assert collect(run) == {"b0": 1, "b2": 3}
        assert len(run.calls) == 1 - i
        status = next(e for e in run.events if e["event"] == "batch_validation")
        assert status["fallback"] == ["b1", "b3"] and status["reused"] == bool(i)
        assert all(t.state == "done" for t in run.tasks.values())


@pytest.mark.parametrize(
    "reason",
    ["余额不足", "鉴权失败", "DeepSeek 通信失败或超时", "服务限流", "任务已取消"],
)
def test_no_expansion_after_failure(reason):
    class Failing(Model):
        def request(self, *args):
            raise Invalid(reason)

    run = Scheduler(Failing(), {})
    with pytest.raises(Invalid, match=reason):
        collect(run)
    assert len(run.calls) == 1


@pytest.mark.parametrize("precise", [True, False])
def test_only_retry_invalid_envelopes(tmp_path, precise):
    flow = setup_flow(tmp_path)
    run = flow.run
    book = handbook.Handbook(flow, deepcopy(PLAN), "市区", precise=precise)
    ds = [dict(name=name) for name in ("甲", "乙", "丙")]
    book.buildings(ds)

    class Mixed(Model):
        def request(self, role, action, guide, ctx, rec):
            if "targets" in ctx:
                assert not precise
                return dict(
                    results=dict(
                        b2=dict(variants=[]),
                        b1=dict(variants=[{}]),
                        b0=dict(variants=[]),
                    )
                )
            assert precise or ctx["target"]["name"] == "乙"
            return dict(variants=[])

    run.model = Mixed()
    root = run.delegate(None, "城市", ["world"], "layout")
    count = len(run.calls)
    assert book.envelopes(root, ds, [], None, [dict(walls=["stone"])] * 3) == [
        [],
        [],
        [],
    ]
    assert len(run.calls) - count == (3 if precise else 2)
    run.deliver(root, root.brief(), {"world": {}}, uid())
