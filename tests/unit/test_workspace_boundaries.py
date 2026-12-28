"""Four application services share one policy, including v1 and desktop callers."""

from io import BytesIO
from threading import Event
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from tests.test_c2 import changed
from wb.app import ROOT, Workbench
from wb.application.identity import Account, Unauthorized
from wb.application.operations import Operation
from wb.application.studio import Member, Studio
from wb.common import Invalid, decode, uid


@pytest.fixture
def members(tmp_path):
    studio = Studio(tmp_path / "server", ROOT / "examples")
    writer = Member(studio, Account(uid(), "编辑"))
    visitor = Member(studio, Account(uid(), "访客"))
    try:
        yield writer, visitor
    finally:
        writer.close()
        visitor.close()
        studio.close()


def test_unique_operation_owners_and_separate_file_capabilities(members, tmp_path):
    desktop = Workbench(tmp_path / "local")
    shared = members[0].workspace
    for ws in desktop, shared:
        expected = {}
        for service in ws.user, ws.project, ws.scene, ws.resources:
            table = service.operations()
            assert table and not expected.keys() & table.keys()
            expected.update(table)
        assert ws.operations == expected
        with pytest.raises(TypeError):
            ws.operations["new"] = Operation(lambda: None)
        assert ws.assets is ws.resources.assets
        assert ws.knowledge is ws.resources.knowledge
        assert ws.delivery is ws.project.delivery
    local = {"open", "import", "chooseAssetLibrary", "detachAssetLibrary"}
    server = {"projects", "select", "lease", "download", "upload", "wir", "source"}
    assert desktop.operations.keys() - shared.operations.keys() == local
    assert shared.operations.keys() - desktop.operations.keys() == server
    shared.create("共享")
    for name in local:
        with pytest.raises(Invalid, match="未知请求"):
            shared.execute(name, {})
    with pytest.raises(Invalid, match="管理员"):
        shared.execute("testBlender", {"path": "arbitrary.exe"})
    assert "studio" not in desktop.session()
    assert shared.session()["studio"]["username"] == "编辑"
    desktop.close()


def test_read_only_operations_are_checked_before_submitting_jobs(members, monkeypatch):
    writer, visitor = members
    writer.execute("new", dict(name="规划"))
    visitor.execute("select", dict(id=writer.active.key, write=False))
    ws = visitor.workspace
    assert not ws.state()["studio"]["writable"]
    assert ws.execute("library", {})["sources"] == []
    for command in (
        "accept",
        "reject",
        "undoEdit",
        "confirm",
        "stop",
        "register",
        "source",
        "toggle",
        "remove",
        "web",
        "start",
        "verifySkill",
    ):
        with pytest.raises(Invalid, match="只读"):
            visitor.execute(command, {})
    with pytest.raises(Invalid, match="只读"):
        ws.start(study={})
    with pytest.raises(Invalid, match="只读"):
        ws.reject("stale")
    writer.execute("lease", dict(write=False))
    visitor.execute("lease", dict(write=True))
    assert ws.state()["studio"]["writable"]
    monkeypatch.setattr(ws.jobs, "start", lambda projects, settings, args: args)
    study = {"study": {"name": "角柜"}, "requestId": "try1"}
    assert ws.start(**study) == ws.execute("verifySkill", study) == study
    assert ws.start(text="调整柜门", target="cupboard")["target"] == "cupboard"
    with pytest.raises(Invalid, match="独立"):
        ws.start(**study, text="生成建筑")


def test_busy_workspace_keeps_project_until_worker_exits(members):
    writer, visitor = members
    writer.execute("new", dict(name="制作中"))
    ws = writer.workspace
    key = writer.active.key
    before = writer.context
    cancelled = []
    ws.jobs.flow = SimpleNamespace(
        run=SimpleNamespace(id="task"), cancel=lambda: cancelled.append(True)
    )
    ws.jobs.request = {"text": "绘制校园"}
    try:
        assert ws.session()["activeJob"]["id"] == "task"
        ws.session()["activeJob"]["args"]["text"] = "unrelated"
        assert ws.jobs.request["text"] == "绘制校园"
        for op in ("select", "lease", "upload", "new", "export", "wir", "source"):
            with pytest.raises(Invalid, match="请等待"):
                writer.execute(op, {})
        with pytest.raises(Invalid, match="授权"):
            writer.execute("web", dict(value=True))
        writer.execute("web", dict(value=False))
        assert cancelled
        with pytest.raises(Invalid, match="编辑者"):
            visitor.execute("select", dict(id=key, write=True))
        assert writer.context == before
    finally:
        ws.jobs.flow = ws.jobs.request = None
    writer.close()
    visitor.execute("select", dict(id=key, write=True))
    assert visitor.capabilities()["writable"]
    with pytest.raises(Unauthorized):
        writer.execute("session", {})


def test_slow_shutdown_retains_lease_until_worker_exits(members, monkeypatch):
    writer, visitor = members
    writer.execute("new", dict(name="耗时任务"))
    ws = writer.workspace
    key = writer.active.key
    finish, released, cancelled = Event(), Event(), Event()

    # Simulate a worker still running at the synchronous shutdown deadline.
    def join(timeout=None):
        if timeout is None:
            finish.wait(5)

    def release():
        close()
        released.set()

    close = ws.project.close
    monkeypatch.setattr(ws.project, "close", release)
    ws.jobs.flow = SimpleNamespace(cancel=cancelled.set)
    ws.jobs.thread = SimpleNamespace(is_alive=lambda: not finish.is_set(), join=join)
    try:
        writer.close()
        assert cancelled.is_set() and not released.is_set()
        with pytest.raises(Invalid, match="已关闭"):
            ws.create("不能再启动")
        with pytest.raises(Invalid, match="编辑者"):
            visitor.execute("select", dict(id=key, write=True))
    finally:
        finish.set()
        assert released.wait(5)
    visitor.execute("select", dict(id=key, write=True))
    assert visitor.capabilities()["writable"]


def test_switch_clears_dependent_work_only_on_success(members):
    first, second = members
    first.execute("new", dict(name="新场景"))
    second.execute("new", dict(name="另一场景"))
    ws = second.workspace
    before = second.context
    old = second.active
    sample = object()
    ws.assets.pending = sample
    ws.delivery.pending = sample
    ws.jobs.completed = {"result": "旧任务"}
    ws.jobs.dimensions = {"items": []}
    with pytest.raises(Invalid, match="编辑者"):
        second.execute("select", dict(id=first.active.key, write=True))
    assert second.context == before and second.active is old
    assert ws.assets.pending is sample and ws.delivery.pending is sample
    assert ws.jobs.completed == {"result": "旧任务"} and ws.jobs.dimensions
    second.execute("select", dict(id=first.active.key, write=False))
    assert old.writer is None and second.context != before
    assert ws.assets.pending is ws.delivery.pending is None
    assert ws.jobs.completed == {} and ws.jobs.dimensions is None


def test_accept_refreshes_reader_before_delivery_without_opening_scene(members):
    writer, visitor = members
    writer.execute("example", dict(id="demo"))
    visitor.execute("select", dict(id=writer.active.key, write=False))
    version = visitor.workspace.projects.project().base
    project = writer.workspace.projects.project()
    project.offer(version, changed(project), "desk_01")
    with pytest.raises(Invalid, match="候选"):
        writer.execute("lease", dict(write=False))
    accepted = writer.execute("accept", dict(id=project.candidate.id, base=version))
    assert accepted["revision"] == version["revision"] + 1
    assert visitor.workspace.projects.project().base == version
    data = BytesIO()
    visitor.execute("wir", dict(stream=data))
    with ZipFile(data) as archive:
        assert (
            decode(archive.read("scene.wir.json"))["revision"] == accepted["revision"]
        )
    result = visitor.execute("export", dict(format="glb"))
    assert set(result).isdisjoint({"path", "download"})
    assert result["filename"].endswith(".glb")
    request = dict(id=result["downloadKey"])
    assert visitor.execute("download", request)[:4] == b"glTF"
    with pytest.raises(Invalid, match="过期"):
        writer.execute("download", request)
    visitor.execute("new", dict(name="另一份正式工程"))
    with pytest.raises(Invalid, match="过期"):
        visitor.execute("download", request)
