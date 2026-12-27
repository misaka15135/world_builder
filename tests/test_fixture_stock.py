"""FixtureStock-1. Offline catalog, WIR conversion and ENU solid checks, metres."""

import shutil

import numpy as np
import pytest

from tools.build_fixture_stock import publish
from tools.fixture_designs import DESIGNS
from wb import fixture_stock as stock
from wb.assetlib_bridge import convert
from wb.assetlib_catalog import Catalog
from wb.assetlib_landmark import FACILITIES, MAX_TRIANGLES
from wb.assetlib_mount import ReadOnlyLibrary
from wb.common import Invalid, digest
from wb.components import NAMES
from wb.interior_design import SIZES
from wb.interiors import KITS
from wb.parametric.kit import COLORS
from wb.project import Project

from .test_mas_assetlib_catalog import fixture


def snapshot(root):
    return {
        p.relative_to(root): digest(p.read_bytes())
        for p in root.rglob("*")
        if p.is_file() and p.suffix != ".lock"
    }


def test_stock_rebuild_is_deterministic_and_cannot_replace_an_existing_library(
    tmp_path,
):
    out = tmp_path / "published"
    assert publish(out) == stock.MANIFEST_SHA256
    assert snapshot(out) == snapshot(stock.ROOT)
    with pytest.raises(FileExistsError):
        publish(out)


def test_stock_semantic_matches_and_assemblies_agree_with_all_original_meshes(tmp_path):
    library = stock.mount()
    catalog = Catalog(Project(tmp_path / "WIR", True), library=library)
    inventory = stock.select(KITS)
    assert len(inventory) == library.info()["originals"] == 27
    assert inventory.keys() == DESIGNS.keys()
    queries = {
        k: dict(query=q, categories=c.split()) for k, (q, c, _) in FACILITIES.items()
    }
    hits = catalog.fixture_hits(queries, max_triangles=MAX_TRIANGLES)
    for kit, assembly in inventory.items():
        ref = assembly["id"]
        public = next(row for row in hits[kit] if row["ref"] == ref)
        assert public["quality"]["grade"] == "A"
        assert public["degenerate"] == 0
        meta, model, _ = library._read(ref)
        assert meta["name"] == assembly["name"]
        assert meta["license"] == "CC0-1.0"
        cells = assembly["cells"]
        assert 15 <= len(cells) <= 75
        assert all(kind in NAMES and color in COLORS for kind, color, *_ in cells)
        data = np.array([cell[2:] for cell in cells])
        origin, size = data[:, :3], data[:, 3:]
        lower = origin - size * [0.5, 0.5, 0]
        upper = lower + size
        assert np.all(size > 0)
        np.testing.assert_allclose(
            lower.min(0), np.multiply(assembly["sizeM"], [-0.5, -0.5, 0]), atol=1e-7
        )
        np.testing.assert_allclose(
            upper.max(0) - lower.min(0), assembly["sizeM"], atol=1e-7
        )
        assert (np.array(assembly["sizeM"][:2]) <= SIZES[kit]).all()
        bounds = np.array([[p.min(0), p.max(0)] for p, *_ in model.parts])
        np.testing.assert_allclose(bounds[:, 0], lower, atol=1e-7)
        np.testing.assert_allclose(bounds[:, 1], upper, atol=1e-7)
        for i, (part, paint, *_) in enumerate(cells):
            assert model.doc["nodes"][i]["name"] == part + str(i + 1)
            assert model.doc["materials"][model.parts[i][-1]]["name"] == paint
        overlap = np.minimum(upper[:, None], upper) - np.maximum(lower[:, None], lower)
        assert not np.triu((overlap > 1e-7).all(2), 1).any(), kit
        # Every raised solid has a connected chain of contact faces to the floor.
        contact = (overlap >= -1e-7).all(2) & ((overlap > 1e-7).sum(2) >= 2)
        supported = lower[:, 2] < 1e-7
        for _ in range(len(cells)):
            supported |= contact[supported].any(0)
            if supported.all():
                break
        assert supported.all(), kit


def test_join_keeps_original_libraries_immutable_and_copies_real_textured_meshes(
    tmp_path,
):
    original = Project(tmp_path / "source", True)
    writer = Catalog(original)
    other = writer.import_record(fixture(tmp_path / "fixture"))["ref"]
    index = writer.root / "catalog.json"
    source = ReadOnlyLibrary(original.file.root, digest(index.read_bytes()))
    before = snapshot(original.file.root), snapshot(stock.ROOT)
    joined = stock.mount(source)
    assert stock.mount(joined) is joined
    assert joined.info()["originals"] == 28
    project = Project(tmp_path / "local", True)
    cat = Catalog(project, library=joined)
    row = stock.select("garmentRail")["garmentRail"]
    ref = row["id"]
    assert cat.inspect([other, ref])["candidates"]
    decision = cat.decide({ref: "成衣陈列"}, ref)["decision"]
    item = cat.reuse(decision)
    copied = Catalog(project)
    mesh, textures, materials, binding = convert(
        copied, item["instance"], item["version"]
    )
    assert binding["sourceRef"] == ref
    assert not mesh.mesh.get("thin") and textures and materials
    assert copied.search()["total"] == 1
    cat.quarantine(ref, "测试本地隔离")
    assert cat.search()["total"] == 27
    assert before == (snapshot(original.file.root), snapshot(stock.ROOT))


def test_cannot_build_a_cell_copy_from_corrupt_or_absent_payloads(
    tmp_path, monkeypatch
):
    clone = tmp_path / "copy"
    shutil.copytree(stock.ROOT, clone)
    monkeypatch.setattr(stock, "ROOT", clone)
    assert stock.select(["unlisted"]) == {}
    library = stock.mount()
    ref = stock.select(["floorLamp"])["floorLamp"]["id"]
    meta, _, _ = library._read(ref)
    blob = library._blob(meta["files"][0]["sha256"])
    blob.write_bytes(b"X" * blob.stat().st_size)
    with pytest.raises(Invalid):
        stock.select("floorLamp")
