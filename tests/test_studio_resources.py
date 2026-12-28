"""Studio-1 cross-project registration, evidence, permissions and recovery."""

import logging
import os
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy

import pytest

from wb.application.assets import AssetService
from wb.application.knowledge import KnowledgeService
from wb.application.projects import ProjectSession
from wb.application.studio_resources import StudioResources
from wb.assetlib_catalog import Catalog
from wb.common import Invalid, canonical, decode
from wb.creation import PLAN, CreationFlow
from wb.export import GlbExporter
from wb.geometry import DEFAULT_RING, Asset, basic
from wb.project import Project

from . import test_c2 as base
from . import test_mas_assetlib_mount as mount

lab = base.lab
stock = mount.shared


def workspace(resources, path):
    projects = ProjectSession(path.parent, None, None, library_factory=resources.open)
    assert not projects.open(path, create=not path.exists())
    return projects


@pytest.fixture
def pair(tmp_path):
    resources = StudioResources(tmp_path / "studio")
    left = workspace(resources, tmp_path / "A")
    right = workspace(resources, tmp_path / "B")
    try:
        yield resources, left, right
    finally:
        left.close()
        right.close()
        resources.close()


def test_shared_knowledge_independent_authorization_and_reopen(pair, tmp_path):
    resources, left, right = pair
    a, b = KnowledgeService(left), KnowledgeService(right)
    a.allow_web(True)
    a.import_utf8("构造.MD", "\ufeff黄铜圆环", False)
    assert b.search("黄铜")["hits"][0]["text"] == "黄铜圆环"
    assert not right.catalog().search("黄铜", shared=True)["hits"]
    assert left.catalog().data["web"] and not right.catalog().data["web"]
    with right.catalog().lock:
        right.catalog().data.setdefault("architectureGuides", {})["memo"] = {"v": 1}
        right.catalog().save()
    assert left.catalog().data["architectureGuides"]["memo"] == {"v": 1}
    old = left.catalog()
    left.close()
    with pytest.raises(Invalid, match="关闭"):
        old.source("构造.MD")
    b.import_utf8("构造.MD", "红砖", True)
    assert right.catalog().search("红砖", shared=True)["hits"]
    resources.close()
    with pytest.raises(Invalid, match="关闭"):
        b.import_utf8("构造.MD", "黄铜", True)
    reopened = StudioResources(tmp_path / "studio")
    try:
        c = workspace(reopened, tmp_path / "A")
        assert not c.catalog().data["web"]
        assert c.catalog().data["architectureGuides"]["memo"] == {"v": 1}
        assert c.catalog().search("红砖", shared=True)["hits"]
        assert not c.catalog().search("黄铜")["hits"]
        assert not (tmp_path / "A/library/records.json").exists()
        c.close()
    finally:
        reopened.close()


def test_document_boundary(pair):
    _, left, right = pair
    a = KnowledgeService(left)
    for title in (
        "a/文.md",
        r"..\x.txt",
        "C:x.md",
        "/x.md",
        "con.md",
        "x.txt:alt.md",
        "x.py",
        "x.txt.",
        "z\0.md",
        "y\n.md",
        ".txt",
        None,
    ):
        with pytest.raises(Invalid):
            a.import_utf8(title, "文", False)
    for text in (None, 42, "a\0b", "\ud800", "\ufeff  ", "<script>", "🧱" * 1_000_001):
        with pytest.raises(Invalid):
            a.import_utf8("title.txt", text, False)
    with pytest.raises(Invalid):
        a.import_utf8("title.txt", "资料", "false")
    assert not KnowledgeService(right).list_items()["sources"]


def test_two_writers_and_atomic_failure(pair, tmp_path, monkeypatch):
    _, left, right = pair
    params = dict(size=[1, 0.4, 2])
    asset = Asset(basic("box", params), "box", params)

    def register(i):
        lib = (left if i % 2 else right).catalog()
        lib.source(f"{i}.md", f"第{i}份", True)
        return lib.register(f"资产{i}", asset, ["oak"], "box")["id"]

    with ThreadPoolExecutor(6) as pool:
        ids = set(pool.map(register, range(12)))
    root = tmp_path / "studio/resources/library"
    records = decode((root / "records.json").read_bytes())
    assert len(ids) == len(records["sources"]) == 12
    assert ids == set(records["assets"])
    assert (root / f"{asset.id}.json").read_bytes() == asset.data
    snapshot = KnowledgeService(left).list_items()
    snapshot["assets"].clear()
    assert set(right.catalog().data["assets"]) == ids

    def fail(*args, **kwargs):
        raise OSError("模拟写入失败")

    monkeypatch.setattr("wb.library.atomic", fail)
    with pytest.raises(OSError):
        left.catalog().source("0.md", "未提交")
    with pytest.raises(OSError):
        left.catalog().register("未提交", asset, ["oak"], "box")
    assert not right.catalog().search("未提交")["hits"]
    assert right.catalog().search("第0份")["hits"]
    assert set(right.catalog().data["assets"]) == ids


def test_named_asset_reuse_is_an_independent_wir_copy(pair, tmp_path):
    _, left, right = pair
    a, b = AssetService(left, None), AssetService(right, None)
    size = [1, 0.4, 2]
    a.draft(tool="box", parameters=dict(size=size), color="oak")
    with pytest.raises(Invalid):
        b.register("无预览")
    registered = a.register("陈列台")
    key, ref = registered["id"], registered["assetRef"]
    left.close()
    b.draft(asset=key)
    assert b.pending.asset.id == ref
    with pytest.raises(Invalid):
        right.catalog().load_asset(dict(registered, assetRef="../x"))
    model = base.Replay()
    model.plan = dict(
        PLAN,
        lampCount=0,
        furniture=[dict(tool=key, name="陈列台", count=2, size=size, color="oak")],
    )
    p = right.project()
    cid = CreationFlow(p, right.catalog(), model, None).execute("两件陈列台")
    p.accept(cid, p.base)
    shared_file = tmp_path / "studio/resources/library" / f"{ref}.json"
    local = p.file.root / f"assets/{ref}.json"
    assert shared_file.read_bytes() == local.read_bytes()
    assert not os.path.samefile(shared_file, local)
    shared_file.write_bytes(b"invalid")
    with pytest.raises(Invalid, match="摘要"):
        b.draft(asset=key)
    assert ref in Project(p.file.root).value.assets


def test_trial_reused_across_projects_and_late_writes_blocked(pair, lab, tmp_path):
    resources, left, right = pair
    a, b = KnowledgeService(left), KnowledgeService(right)
    a.import_utf8("说明.md", "黄铜环形吊灯", True)
    sample = base.Sample(lab)
    for session in (left, right):
        flow = CreationFlow(session.project(), session.catalog(), base.Replay(), sample)
        flow.execute("", study=DEFAULT_RING)
    assert sample.calls == 1
    skill = "brass_ring@1"
    entry = b.list_items()["skills"][skill]
    key, receipt = next(iter(entry["verified"].items()))
    assert all(ref["available"] for ref in entry["sources"].values())
    assets = AssetService(right, None)
    assert assets.draft(trial=key, skill=skill)
    assert assets.pending is None
    a.remove("说明.md")
    assert all(
        not ref["available"]
        for ref in b.list_items()["skills"][skill]["sources"].values()
    )
    original = deepcopy(left.catalog().data["skills"][skill])
    mesh = lab.value.assets[receipt["asset"]]

    def commit(session, name):
        stale = deepcopy(original)
        stale["verified"][name] = dict(receipt, id=name)
        session.catalog().record("skills", stale, sample=mesh)

    with ThreadPoolExecutor(2) as pool:
        tasks = [pool.submit(commit, left, "X"), pool.submit(commit, right, "Y")]
        for task in tasks:
            task.result()
    assert set(b.list_items()["skills"][skill]["verified"]) == {key, "X", "Y"}
    a.toggle(skill)
    with pytest.raises(Invalid, match="停用"):
        commit(right, "Z")
    resources.close()
    reopened = StudioResources(tmp_path / "studio")
    try:
        c = workspace(reopened, tmp_path / "A")
        assert not KnowledgeService(c).list_items()["skills"][skill]["enabled"]
        assert AssetService(c, None).draft(trial=key, skill=skill)
        c.close()
    finally:
        reopened.close()


def test_server_pin_only_reads_approved_index(stock, tmp_path):
    origin, writer, _ = stock
    resources = StudioResources(tmp_path / "studio", origin.file.root)
    try:
        pin = resources.pin
        assert pin.status == dict(state="ready", count=2)
        with pytest.raises(Invalid):
            pin.attach(tmp_path)
        with pytest.raises(Invalid):
            pin.detach()
        project = Project(tmp_path / "new", True)
        catalog = Catalog(project, library=pin.refresh())
        ref = catalog.search()["hits"][0]["ref"]
        choice = catalog.decide({ref: "采用"}, ref)["decision"]
        catalog.reuse(choice)
        assert Catalog(project).search()["total"] == 1
        (writer.root / "catalog.json").write_bytes(b"{}")
        assert pin.refresh() is None and pin.status == dict(
            state="unavailable", count=0
        )
        assert Catalog(project).search()["total"] == 1
    finally:
        resources.close()


@pytest.mark.parametrize("damage", ["truncated", "incomplete", "bad_source"])
def test_broken_shared_records_disable_resource_writes_but_keep_formal_exports(
    tmp_path, lab, caplog, damage
):
    root = tmp_path / "studio"
    initial = StudioResources(root)
    lib = initial.open(lab)
    lib.source("教学楼.md", "房间净宽", True)
    lib.close()
    initial.close()
    records = root / "resources/library/records.json"
    original = records.read_bytes()
    broken = {
        "truncated": b'{"version":',
        "incomplete": canonical(dict(decode(original), assets=None)),
        "bad_source": canonical(dict(decode(original), sources={"x": {}})),
    }[damage]
    records.write_bytes(broken)
    with caplog.at_level(logging.WARNING):
        resources = StudioResources(root)
    projects = ProjectSession(root, None, None, library_factory=resources.open)
    try:
        warning = projects.open(lab.file.root)
        assert resources.warning and resources.warning in warning
        assert "仍可查看和导出" in caplog.text
        assert str(root) not in warning + caplog.text
        assert projects.library is None
        with pytest.raises(Invalid, match="共享资源库读取失败"):
            resources.open(lab)
        with pytest.raises(Invalid, match="项目库不可用"):
            KnowledgeService(projects).import_utf8("新资料.md", "未登记", True)
        assert projects.project().base == lab.base
        report = GlbExporter().write(projects.project(), tmp_path / "formal.glb")
        assert report["verified"] and report["source"] == lab.base
    finally:
        projects.close()
        resources.close()
        resources.close()
    assert records.read_bytes() == broken
    records.write_bytes(original)
    restored = StudioResources(root)
    try:
        assert not restored.warning
        assert restored.open(lab).search("房间净宽")["hits"]
    finally:
        restored.close()
