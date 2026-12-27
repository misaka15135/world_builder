"""Offline LocalPlacement-2. Real mounts, meshes, scene checks, independent reviewer roles."""

from types import SimpleNamespace

import pytest

from wb.common import Invalid, canonical
from wb.external_scene import discover, integrate
from wb.local_placement import LocalWork, slots
from wb.project import Project
from wb.scene import SceneCheck
from wb.tasks import Scheduler

from .test_mas_assetlib_mount import files, shared
from .test_mas_assetlib_scene import scene

mounted_library = shared


class Model:
    model = "offline"
    ready = True
    vision = False

    def __init__(self, veto=False):
        self.orders = {}
        self.veto = veto
        self.seen = []

    def request(self, role, action, guide, ctx, rec, *, images=None):
        if role != "E":
            assert ctx["placement"]["collision"] == "pass"
            self.seen.append(role)
            return {"pass": not (role == "F" and self.veto), "issues": []}
        if action == "delegate":
            return dict(
                jobs=[
                    dict(quote="独立放置", purpose="先试", sizeM=[0.2, 0.6, 0.4]),
                    dict(quote="独立放置", purpose="后试", sizeM=None),
                ],
                reason="比较",
            )
        key = ctx["target"]
        assert ctx["brief"]["write_scope"] == [key]
        assert ctx["reviewBudget"] is not None
        n = self.orders.get(key, 0)
        self.orders[key] = n + 1
        assert ctx["remaining"] == 22 - n

        def call(name, **params):
            return dict(tool=name, reason="模拟", **params)

        if ctx["purpose"] == "后试":
            if n == 0:
                return call("await_scene")
            if n == 1:
                assert ctx["phase"] == "scene"
            return call("browse") if n < 20 else call("keep")
        last = ctx["last"]
        assert "error" not in last, last
        if n == 0:
            return call("search", query="木质", max_size_m=[0.5, 0.8, 0.8])
        if n == 1:
            return call("inspect", ids=[last["hits"][0]["id"]])
        if n == 2:
            token = ctx["viewed"][0]
            return dict(tool="decide_reuse", selected=token, reasons={token: "比较"})
        if n == 3:
            assert ctx["observed"] and ctx["phase"] == "initial"
            return call("await_scene")
        if n == 4:
            assert ctx["selected"] and ctx["observed"]
            return call("surfaces", host="desk", path="part1")
        if n == 5:
            return call("place", site=last["items"][0]["site"], xy_m=[14, 4], yaw_rad=0)
        if n == 6:
            assert ctx["trial"]["objectId"] == key
            return call("submit")
        assert n == 7 and self.veto and last["rejected"]["F"]["passed"] is False
        return call("keep")


@pytest.mark.parametrize("veto", [False, True])
def test_prior_decision_into_same_owner_and_independent_reviews(
    tmp_path, mounted_library, veto
):
    origin, writer, mount = mounted_library
    source = files(origin.file.root)
    project = Project(tmp_path / "blank", create=True)
    model = Model(veto)
    run = Scheduler(model, project.base)
    flow = SimpleNamespace(run=run, project=project, asset_library=mount)
    text = "独立放置"
    discover(flow, text)
    ids = slots(flow)
    root = run.delegate(None, text, {"desk", *ids}, "ref")
    work = flow.local_work = LocalWork(flow, root, ids, text, {}, {}, 2)
    value = scene()
    before = canonical(value.data)
    work.save_parent({o["id"]: o for o in value.data["objects"]})
    result, _, report = integrate(flow, value, SceneCheck().run(value), text)
    assert model.seen == ["Q", "F"]
    assert canonical(value.data) == before
    assert report["accepted"] == (not veto)
    if veto:
        assert result is value and canonical(result.data) == before
    else:
        assert result.diff(value.data, None) == [ids[0]]
        cid = project.offer(project.base, result)
        project.accept(cid, project.base)
        assert canonical(Project(project.file.root).value.data) == canonical(
            result.data
        )
    assert report["placements"][1]["spent"] == 21
    assert report["placements"][1]["base"] == report["placements"][0]["retained"]
    assert all(t.state == "done" for t in run.tasks.values())
    assert files(origin.file.root) == source
    assert not project.candidate
    with pytest.raises(Invalid):
        work.jobs[0]["local"].handoff()


def test_mounted_creationflow_delegates_before_default_and_after_scene(
    mounted_library, tmp_path
):
    from wb.creation import CreationFlow
    from wb.library import Library

    from .test_composition import Synthetic

    class Dialogue(Synthetic):
        vision = False

        def __init__(self):
            super().__init__()
            self.orders = []
            self.actor = None

        def request(self, role, action, guide, ctx, rec, *, images=None):
            if role == "E" and "capacity" in ctx:
                assert action == "delegate" and ctx["capacity"] >= 2
                return dict(
                    reason="实物比较",
                    jobs=[dict(quote="陶瓷", purpose="比较", sizeM=None)],
                )
            if role == "E" and "assigned" in ctx:
                b = ctx["brief"]
                assert b["parent_id"] and b["write_scope"] == [ctx["target"]]
                self.actor = self.actor or b
                assert self.actor == b
                self.orders.append(ctx["phase"])
                if len(self.orders) == 1:
                    return dict(tool="search", query="木质", reason="比较")
                if len(self.orders) == 2:
                    assert len(ctx["last"]["hits"]) == 2
                    return dict(tool="await_scene", reason="核实支承")
                assert ctx["hosts"]["total"] and ctx["remaining"] == 20
                return dict(tool="keep", reason="尚不确定")
            if role == "E" and action == "build":
                assert self.orders == ["initial", "initial"]
            if role == "F":
                assert (
                    ctx["externalPlacement"]["placements"][0]["status"] == "unconfirmed"
                )
            return super().request(role, action, guide, ctx, rec)

    _, _, mount = mounted_library
    project = Project(tmp_path / "testproject", create=True)
    model = Dialogue()
    f = CreationFlow(project, Library(project), model, None, asset_library=mount)
    candidate = f.execute("陶瓷工作室")
    assert model.orders == ["initial", "initial", "scene"]
    assert all(t.state == "done" for t in f.run.tasks.values())
    project.accept(candidate, project.base)
    assert Project(project.file.root).doc == project.doc


class Orders(Model):
    def __init__(self, first, second):
        super().__init__()
        self.answers = iter([first, second])
        self.prompts = []
        self.owners = {}

    def request(self, role, action, guide, ctx, rec, *, images=None):
        assert role == "E"
        if action == "delegate":
            self.prompts.append(ctx)
            return next(self.answers)
        self.owners[ctx["target"]] = ctx["assigned"]
        return dict(tool="keep", reason="暂不添加")


def order(quote, purpose):
    return dict(quote=quote, purpose=purpose, sizeM=None)


def plan_run(mount, tmp_path, first, second, limit=3):
    project = Project(tmp_path / "blank", create=True)
    model = Orders(first, second)
    run = Scheduler(model, project.base)
    flow = SimpleNamespace(run=run, project=project, asset_library=mount)
    text = "墙上有镜子。台上放置梳子。开窗通风。"
    discover(flow, text)
    ids = slots(flow)
    root = run.delegate(None, text, {"desk", *ids}, "ref")
    work = LocalWork(flow, root, ids, text, {}, {}, limit)
    assert len(model.prompts) == 2
    assert all(
        task.session.task.scope == {task.target}
        for task in (w["local"] for w in work.jobs)
    )
    return ids, model, run


@pytest.mark.parametrize(
    "patch,expected",
    [
        ({"quote": 1}, "墙上有镜子"),
        ({"quote": "镜子"}, "镜子"),
        (None, None),
        ({"quote": True}, None),
        ({"quote": 0}, None),
        ({"quote": "规划中的挂钩"}, None),
        ({"quote": "镜子", "purpose": "擅改"}, None),
    ],
)
def test_field_repair_locks_siblings_and_slot_ids(
    mounted_library, tmp_path, patch, expected
):
    import copy

    first = dict(
        reason="分开核对",
        jobs=[
            order("后墙有镜子", "看镜面"),
            order("梳子", "看台面"),
            order("梳子", "看握柄"),
        ],
    )
    original = copy.deepcopy(first)
    changes = dict(
        repairs={
            "1": patch,
            "2": None,
            "3": {"purpose": "篡改"},
            "4": order("通风", "新建"),
        }
    )
    ids, model, run = plan_run(mounted_library[2], tmp_path, first, changes)
    assert first == original
    ctx = model.prompts[1]
    assert list(ctx["issues"]) == ["1"] and set(ctx["issues"]["1"]["fields"]) == {
        "quote"
    }
    assert "previous" not in ctx and "specs" not in ctx
    owners = {ids[1]: first["jobs"][1], ids[2]: first["jobs"][2]}
    if expected:
        owners[ids[0]] = dict(first["jobs"][0], quote=expected)
    assert model.owners == owners
    assert run.asset_scope["quotes"] == [owners[i]["quote"] for i in ids if i in owners]
    assert bool(run.warnings) == (patch is not None and expected is None)


def test_repeated_order_and_malformed_jobs_leave_other_targets(
    mounted_library, tmp_path
):
    first = dict(
        reason="分开核对", jobs=[None, order("镜子", "保留"), order("非原文", "待查")]
    )
    ids, model, run = plan_run(mounted_library[2], tmp_path, first, first)
    assert set(model.prompts[1]["issues"]) == {"1", "3"}
    assert model.owners == {ids[1]: first["jobs"][1]}
    assert len(run.warnings) == 2


def test_bad_envelope_cannot_extend_budget(mounted_library, tmp_path):
    first = dict(reason="越界", jobs=[order("镜子", "检查")] * 3)
    second = dict(
        reason="修正", jobs=[order("没引用", "不合法"), order("镜子", "保留")]
    )
    ids, model, run = plan_run(mounted_library[2], tmp_path, first, second, 2)
    assert model.owners == {ids[1]: second["jobs"][1]}
    assert len(run.warnings) == 1
