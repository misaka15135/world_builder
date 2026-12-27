"""ExternalIntegration-2. Offline WIR-C2 and GLB checks, ENU metres."""

from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace

import pytest

from wb import assetlib_scene, export
from wb.assetlib_catalog import Catalog
from wb.common import Invalid, canonical
from wb.external_scene import integrate
from wb.project import Project
from wb.scene import SceneCheck, project
from wb.tasks import Scheduler

from .test_mas_assetlib_catalog import fixture
from .test_mas_assetlib_scene import place, scene


def sample(tmp_path):
    from PIL import Image

    data = BytesIO()
    Image.new("RGB", (4, 4), (21, 80, 144)).save(data, format="PNG")

    def change(doc, meta, files):
        m = doc["materials"][0]
        m["normalTexture"] = dict(index=0, scale=0.5)
        m["pbrMetallicRoughness"].pop("baseColorTexture")
        m["pbrMetallicRoughness"]["metallicRoughnessTexture"] = dict(index=0)

    p = Project(tmp_path / "project", create=True)
    c = Catalog(p)
    ref = c.import_record(
        fixture(tmp_path / "source", scale=0.2, texture=data.getvalue(), change=change)
    )["ref"]
    row = c.reuse(c.decide({ref: "局部试放"}, ref)["decision"])
    value = scene()
    result, report = place(c, value, row)
    return p, value, result, report


def test_save_restore_offline(tmp_path):
    p, _, result, r = sample(tmp_path)
    cid = p.offer(p.base, result)
    p.accept(cid, p.base)
    opened = Project(p.file.root)
    assert "ExternalMesh-1" in opened.doc["requiredFeatures"]
    assert canonical(opened.value.data) == canonical(result.data)
    assert (
        set(r["textureIds"]) <= opened.value.subset().keys()
        and len(r["textureIds"]) == 1
    )
    preview = project(opened.value, opened.doc)
    assert any(o["objectId"] == r["objectId"] for o in preview["objects"])
    path = tmp_path / "scene.glb"
    raw = export.encode(opened.doc, opened.value)
    path.write_bytes(raw)
    export.verify(path, opened.doc, opened.value)
    bad = raw.replace(b'"scale":0.5', b'"scale":0.8')
    assert bad != raw
    path.write_bytes(bad)
    with pytest.raises(Invalid):
        export.verify(path, opened.doc, opened.value)
    opened.value.data["objects"][-1]["geometry"]["external"]["sourceRef"] = "0" * 64
    with pytest.raises(Invalid):
        SceneCheck().run(opened.value)


@pytest.mark.parametrize("bad", [False, True])
def test_link_preserves_source(tmp_path, monkeypatch, bad):
    p, v, result, r = sample(tmp_path)
    flow = SimpleNamespace(project=p, run=Scheduler(None, p.base))
    before = deepcopy(v.data)
    if bad:
        result.data["objects"][1]["name"] = "越界"
        r["scene"] = assetlib_scene.stamp(result)

    def enrich(flow, value, text):
        return result, dict(
            accepted=True,
            status="reviewed",
            placement=r,
            sourceScene=r["sourceScene"],
            reviews={k: dict(passed=True) for k in ("Q", "F")},
        )

    monkeypatch.setattr(assetlib_scene, "enrich", enrich)
    new, _, receipt = integrate(flow, v, SceneCheck().run(v), "试放")
    assert receipt["accepted"] is not bad and v.data == before
    assert new is (v if bad else result)


def test_no_library(tmp_path):
    p = Project(tmp_path / "project", create=True)
    flow = SimpleNamespace(project=p, run=Scheduler(None, p.base))
    v = scene()
    assert integrate(flow, v, {}, "初稿") == (v, {}, None)
    assert not flow.run.calls


@pytest.mark.parametrize("cancel", [False, True])
def test_precheck_shares_only_live_task(tmp_path, cancel):
    from wb.external_scene import discover

    from .test_mas_assetlib_scene import _flow, _orders

    p, v, _, _ = sample(tmp_path)
    orders = _orders()
    orders[0]["query"] = ""
    orders[2:2] = [
        dict(tool="scope", quotes=["越权"]),
        dict(tool="scope", quotes=["实物"]),
    ]
    flow = _flow(p, orders)
    discover(flow, "实物")
    run = flow.run
    assert len(run.calls) == 4 and run.asset_scope["quotes"] == ["实物"]
    assert not flow.asset_session.reader.current
    if cancel:
        run.approved_changes = {"fields": ["x"]}
    new, _, report = integrate(flow, v, SceneCheck().run(v), "实物")
    assert len(run.tasks) == 1 and flow.asset_session.task.state == "done"
    if cancel:
        assert report is None and new is v and len(run.calls) == 4
    else:
        assert report["accepted"] and report["searchCount"] == 1
        assert new.diff(v.data) == [report["placement"]["objectId"]]
        assert len([c for c in run.calls if c["role"] == "E"]) <= 14
        assert p.candidate is None


def test_precheck_keeps_no_library_path(tmp_path):
    from wb.external_scene import discover

    p = Project(tmp_path / "p", create=True)
    flow = SimpleNamespace(project=p, run=Scheduler(None, p.base))
    discover(flow, "原文")
    assert not flow.run.tasks and not flow.run.calls


def test_trial_view_expires_without_polluting_source(tmp_path):
    p, v, offered, r = sample(tmp_path)
    tools = assetlib_scene.PlacementTools(Catalog(p), v, (), None)
    tools.current, _, _ = tools.catalog.resolve(r['instance'], r['revision'])
    tools.offer, tools.report = offered, r
    order = dict(tool="hosts", reason="实际新增")
    assert (
        tools.call(order)["total"] + 1
        == tools.call(dict(order, draft=r["scene"]))["total"]
    )
    with pytest.raises(Invalid):
        tools.call(dict(order, draft=tools.base))
    tools.report = None
    with pytest.raises(Invalid):
        tools.call(dict(order, draft=r["scene"]))


def test_catalog_carryover_does_not_promote_partial_matches(tmp_path):
    from wb.external_scene import discover

    from .test_mas_assetlib_scene import _flow

    p, v, _, _ = sample(tmp_path)
    flow = _flow(
        p,
        [
            dict(tool="search", query="木质 notpresent"),
            dict(tool="scope", quotes=["实物"]),
            dict(tool="keep"),
        ],
    )
    discover(flow, "实物")
    session = flow.asset_session
    assert session.inventory["total"] == 1 and session.discovery[0]["strictTotal"] == 0
    assert not session.discovery[0]["strict"] and session.discovery[0]["partial"]
    kept, _, result = integrate(flow, v, SceneCheck().run(v), "实物")
    assert (
        kept is v and not result["accepted"] and result["verification"] == "unconfirmed"
    )
    assert result["decisionReason"] == "模拟调用"
    assert not session.reader.current and not session.reader.decision


def test_selected_external_revision_isolated_and_reopened(tmp_path):
    from .test_mas_assetlib_scene import _flow

    p, _, before, r = sample(tmp_path)
    p.accept(p.offer(p.base, before), p.base)
    p = Project(p.file.root)
    target = r["objectId"]
    flow = _flow(
        p,
        [
            dict(tool="revise", uniform=dict(axis="X", target_m=0.3)),
            dict(tool="surfaces", host="desk", path="part1"),
            dict(tool="place", xy_m=[14, 4], yaw_rad=0),
            dict(tool="submit"),
        ],
    )
    flow.run.edit_target = target
    selected, _, receipt = integrate(flow, p.value, None, "调整单件", target=target)
    assert receipt["accepted"], receipt
    assert selected.diff(p.value.data, target) == [target]
    p.accept(p.offer(p.base, selected, target), p.base)
    assert Project(p.file.root).value.data == selected.data
