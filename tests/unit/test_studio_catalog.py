"""Studio-1 catalogue recovery and exact WIR-C2 archive boundaries."""

import logging
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest

from wb.application.studio_projects import MANIFEST, StudioProjects, WirTransfer
from wb.common import Invalid, canonical, decode
from wb.project import Project

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    ("file", "broken"),
    [
        ("title.json", None),
        ("title.json", b'{"name": ["bad"], "version": "Studio-1"}'),
        ("title.json", b'{"name": "C:/private", "version": "Studio-1"}'),
        ("WIR/" + MANIFEST, b"{"),
        ("WIR/" + MANIFEST, b'{"revision": []}'),
        ("WIR/" + MANIFEST, None),
    ],
)
def test_one_unreadable_entry_does_not_block_the_studio(tmp_path, caplog, file, broken):
    catalog = StudioProjects(tmp_path)
    key = catalog.create("可用")
    other = catalog.create("等待修复")
    target = catalog.root / other / file
    original = target.read_bytes()
    if broken is None:
        target.unlink()
    else:
        target.write_bytes(broken)
    with caplog.at_level(logging.WARNING):
        recovered = StudioProjects(tmp_path)
    assert recovered.list() == [catalog.entry(key).summary()]
    assert Project(recovered.entry(key).path).doc["revision"] == 0
    assert len(recovered.warnings) == 1
    assert other in caplog.text and other not in str(recovered.warnings)
    assert str(tmp_path) not in str(recovered.warnings) + caplog.text
    assert "private" not in str(recovered.warnings) + caplog.text
    assert (target.read_bytes() if target.exists() else None) == broken
    with pytest.raises(Invalid):
        recovered.entry(other)
    target.write_bytes(original)
    assert StudioProjects(tmp_path).list() == catalog.list()


def test_invalid_entry_is_omitted_but_other_projects_remain_writable(tmp_path):
    catalog = StudioProjects(tmp_path)
    original = catalog.create("可写")
    corrupt = catalog.create("损坏")
    path = catalog.entry(corrupt).path / MANIFEST
    doc = decode(path.read_bytes())
    path.write_bytes(canonical(dict(doc, contentHash="0" * 64)))
    reopened = StudioProjects(tmp_path)
    current = reopened.entry(original)
    member = object()
    reopened.claim(current, member)
    assert current.writer is member
    reopened.release(current, member)
    assert not current.writer
    assert corrupt not in reopened.entries and reopened.warnings


def test_pack_uses_the_formal_manifest_not_mutable_workspace_metadata(tmp_path):
    catalog = StudioProjects(tmp_path)
    key = catalog.create("原始工程", example=ROOT / "examples/lab")
    project = Project(catalog.entry(key).path)
    formal = (project.file.root / MANIFEST).read_bytes()
    project.doc["assets"] = []
    stream = BytesIO()
    WirTransfer.pack(project, stream)
    with ZipFile(stream) as z:
        assert z.read(MANIFEST) == formal
        assert set(z.namelist()) == {
            MANIFEST,
            *(a["path"] for a in decode(formal)["assets"]),
        }
    duplicate = catalog.create("迁入工程", archive=stream)
    assert duplicate != key
    assert Project(catalog.entry(duplicate).path).base == project.base


def test_archive_permits_one_empty_assets_directory_only(tmp_path):
    catalog = StudioProjects(tmp_path)
    key = catalog.create("原工程")
    source = catalog.entry(key).path / MANIFEST
    valid = BytesIO()
    with ZipFile(valid, "w") as z:
        z.write(source, MANIFEST)
        z.writestr("assets/", b"")
    catalog.create("新工程", archive=valid)
    expected = catalog.list()
    for duplicate in (True, False):
        invalid = BytesIO()
        with ZipFile(invalid, "w") as z:
            z.write(source, MANIFEST)
            if duplicate:
                z.writestr("assets/", b"")
                with pytest.warns(UserWarning, match="Duplicate name"):
                    z.writestr("assets/", b"")
            else:
                z.writestr("assets/", b"not a directory")
        with pytest.raises(Invalid):
            catalog.create("不合规包", archive=invalid)
    assert StudioProjects(tmp_path).list() == expected


def test_non_string_source_id_cannot_produce_a_usable_revision(tmp_path):
    catalog = StudioProjects(tmp_path)
    key = catalog.create("原项目")
    doc = decode((catalog.entry(key).path / MANIFEST).read_bytes())
    stream = BytesIO()
    with ZipFile(stream, "w") as z:
        z.writestr(MANIFEST, canonical(dict(doc, projectId=42)))
    with pytest.raises(Invalid):
        catalog.create("无效项目", archive=stream)
    assert len(catalog.list()) == 1
