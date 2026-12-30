"""C2.121 executable checks for design signatures, WIR and delivery boundaries."""

import ast
import re
import shutil
from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from tests.test_c2 import changed
from wb.app import ROOT, Workbench
from wb.application.studio_projects import WirTransfer
from wb.common import Invalid, canonical, decode
from wb.export import GlbExporter
from wb.obj import ObjExporter
from wb.project import Project, content_hash


def test_class_diagrams_match_implemented_methods_and_required_arguments():
    # Check names, including keyword parameters. Additional parameters may only
    # be optional, e.g. vision consent and explicit object location.
    modules = [
        *(ROOT / "wb/application").glob("*.py"),
        *(ROOT / "wb" / name for name in ("library.py", "creation.py", "project.py")),
    ]
    types = {
        node.name: node
        for path in modules
        for node in ast.parse(path.read_text("utf-8-sig")).body
        if isinstance(node, ast.ClassDef)
    }
    for i in range(1, 5):
        diagram = ROOT / f"spec/edition/models/design{i:02}.puml"
        owner = None
        for line in diagram.read_text("utf-8").splitlines():
            if start := re.match(r"(?:class|interface) (\w+)", line):
                owner = types[start[1]]
            if not (m := re.fullmatch(r"(?:\{static\} )?[+-](\w+)\((.*)\)", line)):
                continue
            methods = {f.name: f for f in owner.body if isinstance(f, ast.FunctionDef)}
            assert m[1] in methods, (owner.name, line)
            args = methods[m[1]].args
            positional = args.posonlyargs + args.args
            names = {p.arg for p in positional + args.kwonlyargs}
            if args.kwarg:
                names.add("**" + args.kwarg.arg)
            required = {
                p.arg for p in positional[: len(positional) - len(args.defaults)]
            }
            required.update(
                p.arg
                for p, default in zip(args.kwonlyargs, args.kw_defaults, strict=True)
                if default is None
            )
            declared = set(filter(None, m[2].split(", ")))
            assert required - {"self", "cls"} <= declared <= names, (
                owner.name,
                line,
                required,
                names,
            )


def test_folder_cancel_invalid_and_copy_do_not_share_open_identity(tmp_path):
    folder = tmp_path / "copy"
    selections = iter([None, tmp_path, folder])
    app = Workbench(tmp_path / "home", SimpleNamespace(folder=selections.__next__))
    try:
        app.example("demo")
        before = app.state()
        shutil.copytree(before["path"], folder)
        assert app.open() is None
        with pytest.raises(Invalid, match="文件夹"):
            app.open()
        assert before["openId"] == app.state()["openId"]
        app.open()
        after = app.state()
        assert before["base"] == after["base"]
        assert before["openId"] != after["openId"]
    finally:
        app.close()


@pytest.mark.parametrize("adapter", [GlbExporter(), ObjExporter()])
def test_delivery_missing_asset_reports_revision_and_remedy(tmp_path, adapter):
    project = Project(shutil.copytree(ROOT / "examples/lab", tmp_path / "source"))
    resource = project.doc["assets"][0]["path"]
    (project.file.root / resource).rename(tmp_path / "detached")
    output = tmp_path / ("copy" + adapter.suffix)
    with pytest.raises(Invalid) as failure:
        adapter.write(project, output)
    message = str(failure.value)
    assert f"r{project.base['revision']}" in message
    assert resource in message and "恢复" in message and "重新打开" in message
    assert not output.exists()
    with pytest.raises(Invalid) as failure:
        WirTransfer.pack(project, BytesIO())
    assert str(failure.value) == message


def test_empty_project_zip_is_editable_but_has_no_platform_geometry(tmp_path):
    project = Project(tmp_path / "blank", True)
    stream = BytesIO()
    assert WirTransfer.pack(project, stream) == project.base
    with ZipFile(stream) as zipped:
        assert zipped.namelist() == ["scene.wir.json"]
        assert decode(zipped.read("scene.wir.json")) == project.doc
    for exporter in GlbExporter(), ObjExporter():
        with pytest.raises(Invalid, match="先接受场景"):
            exporter.write(project, tmp_path / ("empty" + exporter.suffix))


def test_candidate_decisions_accept_design_keyword_names(tmp_path):
    project = Project(shutil.copytree(ROOT / "examples/lab", tmp_path / "lab"))
    base = project.base
    rejected = project.offer(base, changed(project), "desk_01")
    project.reject(id=rejected)
    accepted = project.offer(base, changed(project), "desk_01")
    new = project.accept(id=accepted, base=base)
    assert new["revision"] == base["revision"] + 1
    assert project.accept(id=accepted, base=base) == new


def test_unavailable_optional_library_does_not_block_formal_delivery(tmp_path):
    def damaged(_project):
        raise Invalid("资料损坏")

    app = Workbench(tmp_path / "home", SimpleNamespace(folder=lambda: tmp_path))
    try:
        app.projects.library_factory = damaged
        warning = app.example("demo")
        assert "停用" in warning and "导出" in warning
        assert app.state()["resourcesAvailable"] is False
        assert app.execute("export", {"format": "glb"})["verified"]
        with pytest.raises(Invalid, match="检索与登记"):
            app.execute("library", {})
    finally:
        app.close()


def test_unknown_required_feature_is_rejected_before_replacing_project(tmp_path):
    folder = tmp_path / "future"
    future = Project(folder, True)
    future.doc["requiredFeatures"].append("NewMesh-2")
    future.doc["contentHash"] = content_hash(future.doc)
    future.file.path.write_bytes(canonical(future.doc))
    app = Workbench(tmp_path / "home", SimpleNamespace(folder=lambda: folder))
    try:
        app.example("demo")
        previous = app.state()
        with pytest.raises(Invalid, match="版本不兼容.*NewMesh-2"):
            app.open()
        assert app.state()["openId"] == previous["openId"]
    finally:
        app.close()
