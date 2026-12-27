"""AssetProfile-1 offline discovery, import, quarantine and geometry families."""

import struct
from io import BytesIO
from unittest.mock import patch

import pytest

from wb.assetlib_catalog import Catalog
from wb.assetlib_source import local_record, snapshot
from wb.assetlib_tools import AssetTools
from wb.common import Invalid, canonical, decode, digest
from wb.project import Project

from .test_mas_assetlib_catalog import fixture


def library(tmp_path):
    return Catalog(Project(tmp_path / "library", create=True))


def entry(path):
    raw, read = local_record(path)
    return dict(
        path=path.parent.name + "/record.json",
        sha256=digest(raw),
        assetRef=snapshot(raw, read)[2],
    )


def batch(cat, root, rows):
    data = (
        canonical(
            dict(schema="AssetLibrarySelection-1", units="m", axes="ENU", entries=rows)
        )
        + b" " * 270000
    )
    (root / "manifest.json").write_bytes(data)
    return cat.import_selection(root, "manifest.json", digest(data))


def test_large_manifest_transaction_and_cached_page_reads(tmp_path):
    cat = library(tmp_path)
    rows = [entry(fixture(tmp_path / str(i), scale=i + 1)) for i in range(27)]
    with pytest.raises(Invalid, match="隔离"):
        batch(cat, tmp_path, [rows[0], dict(rows[1], status="quarantined")])
    with pytest.raises(Invalid, match="选集不符"):
        batch(cat, tmp_path, [rows[0], dict(rows[1], sha256="f" * 64)])
    assert not cat.search()["hits"]
    with patch.object(cat, "_save", wraps=cat._save) as save:
        assert batch(cat, tmp_path, rows)["alreadyPresent"] == 0
        assert save.call_count == 1
    tools = AssetTools(cat)
    with patch.object(cat, "_load", wraps=cat._load) as load:
        view = tools.call(dict(tool="browse", reason="查类别"))
        assert view["total"] == 27 and view["categories"][0]["count"] == 27
        assert view["grades"] == {"C": 27} and view["geometryGroups"] == 27
        assert "untrusted" not in str(view) and "Ignore" not in str(view)
        first = tools.call(
            dict(tool="search", query="木制 STOOL", category="seating", reason="同义")
        )
        last = tools.call(
            dict(tool="search", cursor=first["nextCursor"], reason="翻页")
        )
        jumped = tools.call(
            dict(tool="search", query="凳子", offset=24, reason="直接定位")
        )
        assert len(first["hits"]) == 24 and last == jumped and len(last["hits"]) == 3
        assert load.call_count == 0
        assert cat.search("wooden 凳", min_size_m=[27, 0, 0])["total"] == 1
        assert cat.search("blah")["total"] == 0 and cat.search("sto")["total"] == 0
        selected = tools.call(dict(tool="inspect", ids=["c27"], reason="查一项"))
        assert selected["c27"]["quality"]["grade"] == "C" and load.call_count == 1
        assert not tools.current and not tools.decision
    tools.call(dict(tool="decide", selected=None, reasons={"c27": "不合适"}))
    assert not tools.viewed and "reuse" not in tools.menu()
    other = Catalog(Project(tmp_path / "library"))
    other.quarantine(tools.results["c27"], "来源待复查")
    with pytest.raises(Invalid, match="变化"):
        tools.call(dict(tool="search", cursor=first["nextCursor"], reason="旧结果"))
    assert cat.browse()["total"] == 26


def test_geometry_family_independent_of_pivot_material_and_winding(tmp_path):
    cat = library(tmp_path)
    a = cat.import_record(fixture(tmp_path / "a"))

    def repack(doc, meta, files):
        doc["nodes"][0]["translation"] = [-20, 12, 0]
        doc["materials"][0]["pbrMetallicRoughness"]["metallicFactor"] = 0.1
        files["mesh.bin"] = files["mesh.bin"][:-6] + struct.pack("<3H", 2, 1, 0)
        meta.update(name="other", id="unrelated", quality={"grade": "A"})

    b = cat.import_record(fixture(tmp_path / "b", change=repack))
    c = cat.import_record(fixture(tmp_path / "c", scale=2))
    geometry = a["geometrySHA256"]
    assert (
        a["ref"] != b["ref"] and geometry == b["geometrySHA256"] != c["geometrySHA256"]
    )
    assert b["quality"]["grade"] == "C"
    assert cat.audit()["repeated"] == {geometry: sorted([a["ref"], b["ref"]])}
    assert cat.search(geometry=geometry)["total"] == 2
    assert cat.search(geometry=geometry)["hits"][0]["sameGeometryInResults"] == 2
    decision = cat.decide({b["ref"]: "显式选择变体"}, b["ref"])["decision"]
    r = cat.reuse(decision)
    changed = cat.revise(r["instance"], r["version"], size_m=[0.1, 0.2, 0.3])
    assert cat.variants(b["ref"])["revisions"] == [changed]
    assert cat.audit()["derivedVersions"] == 1 and cat.search()["total"] == 3


def test_isolation_blocks_prior_handles_and_index_result_mutation(tmp_path):
    cat = library(tmp_path)
    path = fixture(tmp_path / "a")
    ref = cat.import_record(path)["ref"]
    copy = cat.search()["hits"][0]
    copy["quality"]["grade"] = "Z"
    copy["labels"].append("injected")
    assert "injected" not in str(cat.search()) and cat.search(grade="C")["total"] == 1
    decision = cat.decide({ref: "测试旧决策"}, ref)["decision"]
    cat.quarantine(ref, "实物审计退回")
    assert cat.search()["total"] == 0 and cat.audit()["quarantined"] == [ref]
    for fn in (
        lambda: cat.candidate(ref),
        lambda: cat.reuse(decision),
        lambda: cat.import_record(path),
    ):
        with pytest.raises(Invalid, match="隔离"):
            fn()
    meta = decode(path.read_bytes())
    meta.update(status="quarantined")
    path.write_bytes(canonical(meta))
    with pytest.raises(Invalid, match="隔离"):
        snapshot(*local_record(path))


def test_grade_uses_only_bound_maps_and_decoded_dimensions(tmp_path):
    Image = pytest.importorskip("PIL.Image")
    cat = library(tmp_path)
    buf = BytesIO()
    Image.new("RGB", (1024, 1024), (150, 127, 0)).save(buf, format="PNG")

    def mapped(doc, meta, files):
        mat = doc["materials"][0]
        mat["normalTexture"] = dict(index=0)
        mat["pbrMetallicRoughness"]["metallicRoughnessTexture"] = dict(index=0)

    def unused(doc, meta, files):
        mapped(doc, meta, files)
        doc["materials"].insert(0, {})

    for grade, change in [("C", unused), ("B", None), ("A", mapped)]:
        row = cat.import_record(
            fixture(tmp_path / grade, texture=buf.getvalue(), change=change)
        )
        assert row["quality"]["grade"] == grade
    assert cat.search(require_maps=["normalTexture"])["total"] == 1
    assert cat.search(grade="C", require_maps=["baseColorTexture"])["total"] == 0
    assert cat.browse()["grades"] == {"A": 1, "B": 1, "C": 1}


def test_legacy_reindex_is_explicit(tmp_path):
    cat = library(tmp_path)
    ref = cat.import_record(fixture(tmp_path / "asset"))["ref"]
    state = cat._state()
    for k in ("geometrySHA256", "quality", "profileVersion"):
        state["entries"][ref].pop(k)
    cat._save(state)
    assert cat.browse()["grades"] == {"unrated": 1}
    assert cat.reindex()["grades"] == {"C": 1}
    assert cat.search(grade="C")["total"] == 1


def test_independent_terms_keep_non_text_filters_and_do_not_select(tmp_path):
    cat = library(tmp_path)

    def record(i, words, scale=1):
        def change(doc, meta, data):
            doc["nodes"][0]["name"] = i
            meta.update(tags=words.split(), category="工具设备", name="fixture")

        return cat.import_record(fixture(tmp_path / i, scale=scale, change=change))[
            "ref"
        ]

    small = record("a", "metal hammer")
    record("b", "ladder", 2)
    record("c", "wooden saw")
    blocked = record("d", "battery")
    cat.quarantine(blocked, "不可用")
    tools = AssetTools(cat)
    order = dict(
        tool="search",
        query="metal 锤子 saw ladder battery 无记录",
        max_size_m=[1, 3, 2],
        max_triangles=1,
        provider="other",
        category="tools",
        grade="C",
        reason="并列概念",
    )
    result = tools.call(order)
    assert not result["hits"] and result["total"] == 0 and tools.decision is None
    diag = result["diagnosis"]
    assert diag["originalQuery"] == order["query"] and diag["eligible"] == 2
    assert [g["count"] for g in diag["groups"]] == [1, 1, 1, 0, 0, 0]
    assert diag["groups"][3]["status"] == "filtered"
    assert set(diag["unrecognizedTerms"]) == {"battery", "无记录"}
    assert len(diag["partialExamples"]) == 2 and all(
        e["match"] == "partial" for e in diag["partialExamples"]
    )
    split = dict(tool="search", split=diag["split"], indices=[1, 2], reason="拆分查证")
    good = tools.call(split)
    assert good["total"] == 1 and tools.results[good["hits"][0]["id"]] == small
    assert tools.searches[-1]["filters"]["max_size_m"] == [1, 3, 2]
    assert not tools.call(dict(split, indices=[4]))["hits"]
    assert tools.decision is None and not tools.current
    with pytest.raises(Invalid):
        tools.call(dict(split, grade="A"))
    with pytest.raises(Invalid):
        AssetTools(cat).call(split)
    with pytest.raises(Invalid):
        tools.call(dict(order, require_maps=["unrecognized"]))
    empty = tools.call(dict(order, require_maps=["baseColor", "normal", "roughness"]))[
        "diagnosis"
    ]
    assert empty["appliedFilters"]["require_maps"] == [
        "baseColorTexture",
        "metallicRoughnessTexture",
        "normalTexture",
    ]
    assert not empty["partialExamples"] and empty["eligible"] == 0


def test_display_category_is_bilingual_and_visible(tmp_path):
    cat = library(tmp_path)

    def describe(doc, meta, files):
        meta.update(
            category="陈列用品", tags=["books", "encyclopedia", "signage", "chalkboard"]
        )

    cat.import_record(fixture(tmp_path / "display", change=describe))
    row = cat.search("百科全书", category="display")["hits"][0]
    assert row["category"] == "陈列用品" and "其他 other" not in row["labels"]
    assert cat.search("黑板", category="props")["total"] == 1


def test_restore_measured_versions_and_protect_sibling(tmp_path):
    cat = library(tmp_path)
    ref = cat.import_record(fixture(tmp_path / "base"))["ref"]
    decision = cat.decide({ref: "离线实物"}, ref)["decision"]
    first, other = cat.reuse(decision), cat.reuse(decision)
    fork = cat.revise(
        first["instance"],
        first["version"],
        uniform={"axis": "Y", "target_m": 1},
        fork=True,
    )
    key = fork["instance"]
    edit = cat.revise(key, fork["version"], material=dict(slot=0, roughnessFactor=0.23))
    with pytest.raises(Invalid, match="过期"):
        cat.undo(key, fork["version"])
    one = cat.undo(key, edit["version"])
    two = cat.undo(key, one["version"])
    assert (
        one["parent"] == edit["version"]
        and one["restoredFrom"]["version"] == fork["version"]
    )
    assert two["restoredFrom"] == dict(
        instance=first["instance"], version=first["version"]
    )
    assert (
        cat.resolve(key, one["version"])[2].files
        == cat.resolve(key, fork["version"])[2].files
    )
    assert cat.resolve(key)[2].files == cat.candidate(ref).files
    assert (
        cat.resolve(key, edit["version"])[2].facts["materials"][0]["roughnessFactor"]
        == 0.23
    )
    assert (
        "uniform" not in two
        and cat.resolve(key, one["version"])[2].scale_check["lock"] == fork["uniform"]
    )
    with pytest.raises(Invalid, match="首次"):
        cat.undo(key, two["version"])
    assert (
        cat.resolve(first["instance"])[0] == first
        and cat.resolve(other["instance"])[0] == other
    )
    new = cat.revise(key, two["version"], size_m=[0.5, 1.5, 1])
    assert "restoredFrom" not in new
    restored = cat.undo(key, new["version"], fork=True)
    assert restored["forkOf"] == dict(instance=key, version=new["version"])
    assert (
        cat.resolve(key)[0] == new
        and cat.resolve(restored["instance"])[2].files == cat.candidate(ref).files
    )
