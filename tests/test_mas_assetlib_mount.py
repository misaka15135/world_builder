"""AssetMount-1, explicit offline source and independent project snapshots."""

import os

import pytest

from wb.assetlib_catalog import Catalog
from wb.assetlib_mount import ReadOnlyLibrary
from wb.assetlib_scene import enrich
from wb.assetlib_tools import AssetTools, run_asset_task
from wb.common import Invalid, canonical, digest
from wb.project import Project
from wb.tasks import Scheduler

from .test_mas_assetlib_catalog import Simulation, fixture
from .test_mas_assetlib_scene import _flow, _orders, scene


def files(folder):
    return {
        f.relative_to(folder): digest(f.read_bytes())
        for f in folder.rglob("*")
        if f.is_file()
    }


@pytest.fixture
def shared(tmp_path):
    origin = Project(tmp_path / "source-project", create=True)
    writer = Catalog(origin)
    for i in (1, 2):
        writer.import_record(fixture(tmp_path / str(i), scale=i * 0.2))
    index = writer.root / "catalog.json"
    return origin, writer, ReadOnlyLibrary(origin.file.root, digest(index.read_bytes()))


def test_mounted_discovery_and_materialization_without_source_writes(shared, tmp_path):
    origin, writer, library = shared
    before = files(origin.file.root)
    a, b = [Project(tmp_path / key, create=True) for key in ("a", "b")]
    refs = [h["ref"] for h in writer.search()["hits"]]
    rows = []
    for p in (a, b):
        c = Catalog(p, library=library)
        assert c.browse()["total"] == 2 and len(c.live_records(refs)) == 2
        assert c.inspect(refs) == writer.inspect(refs)
        assert not files(c.root)
        choice = c.decide({refs[0]: "试用", refs[1]: "不采用"}, refs[0])["decision"]
        assert not (c.root / "objects").exists()
        with pytest.raises(Invalid, match="未提取"):
            Catalog(p).reuse(choice)
        instance = Catalog(p, library=library).reuse(choice)
        rows.append(instance)
        assert c.search()["total"] == 2 and Catalog(p).search()["total"] == 1
        meta = Catalog(p).provenance(refs[0])
        assert meta == writer.provenance(refs[0])
        payloads = {r["sha256"] for r in meta["files"]} | {
            c.live_records(refs)[refs[0]]
        }
        assert {path.name for path in (c.root / "objects").iterdir()} == payloads
        assert not any(
            os.path.samefile(writer.root / "objects" / h, c.root / "objects" / h)
            for h in payloads
        )
        llm = AssetTools(c)
        hits = llm.call(dict(tool="search", query="", reason="候选"))
        public = canonical([llm.context(), hits, instance, library.info()])
        assert not any(
            word in public
            for word in (
                b"source-project",
                b"example.org",
                b"item.gltf",
                b"Ignore",
                b"objects/",
            )
        )
        assert b"source-project" not in (c.root / "catalog.json").read_bytes()
    assert rows[0]["instance"] != rows[1]["instance"]
    assert files(origin.file.root) == before
    original_b = files(b.file.root)
    # Disconnect the fixture after use. Reopening has no dependency on a shared root.
    (writer.root / "catalog.json").rename(writer.root / "offline.json")
    with pytest.raises(Invalid):
        Catalog(a, library=library)
    independent = Catalog(Project(a.file.root))
    old = rows[0]
    changed = independent.revise(
        old["instance"], old["version"], uniform={"axis": "Z", "target_m": 2.7}
    )
    restored = independent.undo(old["instance"], changed["version"])
    assert independent.resolve(old["instance"])[0] == restored
    assert (
        independent.resolve(old["instance"])[2].files
        == Catalog(Project(b.file.root)).resolve(rows[1]["instance"])[2].files
    )
    assert files(b.file.root) == original_b


@pytest.mark.parametrize("failure", ["missing", "replacement", "index", "record"])
def test_changed_source_never_publishes_partial_selection(shared, tmp_path, failure):
    origin, writer, library = shared
    p = Project(tmp_path / "local", create=True)
    cat = Catalog(p, library=library)
    ref = cat.search()["hits"][0]["ref"]
    key = cat.decide({ref: "选用"}, ref)["decision"]
    payload = writer.provenance(ref)["files"][0]["sha256"]
    path = writer.root / "objects" / payload
    if failure == "missing":
        path.rename(writer.root / "offline")
    elif failure == "replacement":
        path.write_bytes(b"x" * path.stat().st_size)
    elif failure == "index":
        writer.quarantine(ref, "修改源库索引")
    else:
        (writer.root / "objects" / writer.live_records([ref])[ref]).write_bytes(b"{}")
    with pytest.raises(Invalid) as err:
        cat.reuse(key)
    assert "source-project" not in str(err.value)
    assert not (cat.root / "objects").exists()
    assert Catalog(p).search()["total"] == 0 and not cat._state()["instances"]


def test_pinned_source_identity_and_quarantine_are_not_bypassable(shared, tmp_path):
    origin, writer, library = shared
    with pytest.raises(Invalid, match="重新核准"):
        ReadOnlyLibrary(origin.file.root, "f" * 64)
    with pytest.raises(Invalid, match="独立"):
        Catalog(origin, library=library)
    p = Project(tmp_path / "local", create=True)
    cat = Catalog(p, library=library)
    ref = cat.search()["hits"][0]["ref"]
    key = cat.decide({ref: "选择"}, ref)["decision"]
    # Changed library with the same original may not be substituted after approval.
    writer.import_record(fixture(tmp_path / "more", scale=3))
    other = ReadOnlyLibrary(
        origin.file.root, digest((writer.root / "catalog.json").read_bytes())
    )
    with pytest.raises(Invalid, match="原决策"):
        Catalog(p, library=other).reuse(key)
    other_project = Catalog(p, library=other)
    other_project.quarantine(ref, "项目内部隔离")
    assert ref not in other_project.live_records([ref])
    assert writer.search()["total"] == 3 and other_project.browse()["total"] == 2
    with pytest.raises(Invalid):
        other_project.candidate(ref)
    with pytest.raises(Invalid):
        other_project.reuse(key)
    assert not (other_project.root / "objects").exists()


def test_application_flows_use_explicit_mount_and_review_independent_copy(
    shared, tmp_path
):
    origin, writer, library = shared
    before = files(origin.file.root)
    p = Project(tmp_path / "standalone", create=True)
    report = run_asset_task(
        p, Scheduler(Simulation(None), p.base), "模拟审阅", library=library
    )
    assert report["accepted"] and Catalog(p).audit()["originals"] == 1
    p = Project(tmp_path / "scene", create=True)
    cat = Catalog(p, library=library)
    # Explicitly constrain test input to the smaller physical specimen.
    orders = _orders()
    orders[0].update(max_size_m=[0.21, 0.61, 0.41])
    flow = _flow(p, orders)
    placed, result = enrich(flow, scene(), "实物试放", catalog=cat)
    assert placed and result["accepted"] and Catalog(p).audit()["originals"] == 1
    assert files(origin.file.root) == before
