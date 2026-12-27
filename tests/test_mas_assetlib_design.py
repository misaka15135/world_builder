"""AssetDemand-1 scoped early design, real Compose-1 build, post-build feedback."""

import pytest

from wb.assetlib_catalog import Catalog
from wb.assetlib_design import DesignSession
from wb.common import Invalid, canonical
from wb.composition.flow import compile_group
from wb.project import Project
from wb.tasks import Scheduler

from .test_mas_assetlib_catalog import fixture
from .test_mas_assetlib_scene import Replay, scene


def session(tmp_path, *, library=True):
    project = Project(tmp_path / "test", create=True)
    cat = None
    if library:
        cat = Catalog(project)
        cat.import_record(fixture(tmp_path / "src", scale=0.2))
    run = Scheduler(Replay([]), project.base)
    task = run.delegate(
        None, "委派给同一负责人", {"first", "second", "third"}, "layout"
    )
    return DesignSession(run, task, "请按原比例调整，避开通道", catalog=cat)


def order(action="build", target="first", **kwargs):
    return dict(
        action=action,
        target=target,
        quotes=["避开通道"],
        assumptions=["用已有平面支承"],
        reason="离线选择依据",
        brief="提供实际网格",
        **kwargs,
    )


def compose(packet):
    spec = dict(count=1, size=packet["order"]["inputs"]["size"], features={})
    programs, assets = compile_group(
        dict(parts=["box oak 50 50 50 100 100 100"]),
        {packet["target"]: spec},
        lambda: None,
    )
    assert programs
    return assets[packet["target"]]


def look(d):
    return d.read(dict(tool="surfaces", host="desk", path="part1", reason="量测实物"))[
        "items"
    ][0]["site"]


def test_prebuild_and_postbuild_scoped_handoff(tmp_path):
    d = session(tmp_path, library=False)
    assert not d.menu()
    request = d.execute(order(inputs={"size": [0.3, 0.4, 0.5]}))
    assert request["status"] == "build_requested" and "track" not in request
    actual = d.receive(request["id"], compose(d.packets[request["id"]]))
    assert actual["track"] == "G" and actual["status"] == "materialized"
    assert actual["local"]["sizeM"] == pytest.approx([0.3, 0.4, 0.5])
    with pytest.raises(Invalid):
        d.receive(request["id"], compose(d.packets[request["id"]]))
    base = scene()
    original = canonical(base.data)
    d.bind(base)
    site = look(d)
    failed = d.place(
        actual["id"], site=site, xy_m=[15.49, 4], yaw_rad=0, reason="检查支承"
    )
    assert not failed["verified"] and "投影" in failed["conflict"]
    with pytest.raises(Invalid, match="改变"):
        d.place(actual["id"], site=site, xy_m=[15.49, 4], yaw_rad=0, reason="改写理由")
    moved = d.place(
        actual["id"], site=site, xy_m=[14, 4], yaw_rad=0.3, reason="重新定位"
    )
    assert moved["verified"] and moved["parent"] == failed["id"]
    assert moved["measurement"]["yawRad"] == pytest.approx(0.3)
    assert d.candidate(moved["id"]).data["objects"][-1]["id"] == "first"
    with pytest.raises(Invalid, match="改变"):
        d.execute(
            order(inputs={"size": [0.3, 0.4, 0.5]}, parent=actual["id"]), build=compose
        )
    other = d.execute(
        order(inputs={"size": [0.2, 0.4, 0.4]}, parent=actual["id"]), build=compose
    )
    assert other["track"] == "G" and actual["meshId"] != other["meshId"]
    assert d.packets[other["id"]]["previous"]["trial"]["id"] == moved["id"]
    assert d.candidate(moved["id"]).data["objects"][-1]["assetRef"] == actual["meshId"]
    assert canonical(base.data) == original


def test_read_only_before_build_and_external_adaptation(tmp_path):
    d = session(tmp_path)
    index = d.catalog.root / "catalog.json"
    before = index.read_bytes()
    d.read(dict(tool="search", query="凳子", reason="检索"))
    d.read(dict(tool="inspect", ids=["c1"], reason="比较"))
    with pytest.raises(Invalid, match="只读"):
        d.read(dict(tool="reuse", reason="不得执行"))
    assert index.read_bytes() == before
    selection = dict(selected="c1", reasons={"c1": "具备所需比例"})
    r = d.execute(order("reuse", **selection))
    a = d.execute(
        order(
            "adapt",
            "second",
            edit={"uniform": {"axis": "Z", "target_m": 0.3}},
            **selection,
        )
    )
    keep = d.execute(order("keep", "third"))
    assert r["track"] == "R" and a["track"] == "A" and "track" not in keep
    assert r["meshId"] != a["meshId"]
    d.bind(scene())
    site = look(d)
    info = d.read(dict(tool="measure", target="desk", reason="试建后测量"))
    assert info["target"] == "desk" and info["projectedHullM2"] == pytest.approx(12)
    placed = d.place(a["id"], site=site, xy_m=[14, 4], yaw_rad=0, reason="试放")
    assert placed["verified"] and placed["measurement"]["objectId"] == "second"
    external = d.output(a["id"])[0]
    bad = d.execute(
        order("build", "third", parent=keep["id"]),
        build=lambda p: (external, ["white"]),
    )
    assert bad["status"] == "failed" and "track" not in bad


def test_refuse_false_receipts_and_stale_owner(tmp_path):
    d = session(tmp_path, library=False)
    altered = order()
    altered["quotes"] = ["强加的假设"]
    with pytest.raises(Invalid, match="原话"):
        d.execute(altered)
    with pytest.raises(Invalid, match="写域"):
        d.execute(order(target="not_owned"))
    bad = d.execute(order(), build=lambda p: {"accepted": True})
    assert bad["status"] == "failed" and "track" not in bad
    with pytest.raises(Invalid):
        d.output(bad["id"])
    retry = d.execute(
        order(parent=bad["id"], inputs={"size": [0.2, 0.4, 0.3]}), build=compose
    )
    assert retry["track"] == "G" and d.packets[retry["id"]]["previous"]["error"]
    d.task.version += 1
    with pytest.raises(Invalid, match="负责人"):
        d.output(retry["id"])


def test_owner_explicitly_combines_and_retries_without_losing_prior_trials(tmp_path):
    d = session(tmp_path, library=False)
    d.bind(scene())
    site = look(d)
    a = d.execute(order(inputs={"size": [0.5, 0.5, 0.4]}), build=compose)
    b = d.execute(
        order(target="second", inputs={"size": [0.3, 0.3, 0.2]}), build=compose
    )
    first = d.place(a["id"], site=site, xy_m=[14, 4], yaw_rad=0, reason="试放甲")
    second = d.place(b["id"], site=site, xy_m=[14, 4], yaw_rad=0, reason="试放乙")
    assert first["verified"] and second["verified"]
    bad = d.combine([first["id"], second["id"]], reason="组合检查")
    assert not bad["verified"] and bad["conflict"]["code"] == "COLLISION"
    assert not d.receipts[b["id"]]["assembly"]["verified"]
    retry = d.place(
        b["id"], site=site, xy_m=[13, 4], yaw_rad=0.3, reason="调整冲突物件"
    )
    good = d.combine([first["id"], retry["id"]], reason="采用指定两稿")
    assert good["verified"] and good["collision"] == "pass"
    assert d.candidate(good["id"]).diff(d.value.data) == ["first", "second"]
    assert d.candidate(second["id"]).diff(d.value.data) == ["second"]
    shot = dict(
        tool="scene_view",
        reason="核对实际组合稿",
        target="second",
        eye_m=[13, 4, 4],
        aim_m=[13, 4, 1],
        hfov_deg=40,
    )
    with pytest.raises(Invalid, match="已有网格"):
        d.read(shot)
    with pytest.raises(Invalid, match="试稿"):
        d.read(dict(shot, draft=bad["id"]))
    actual = d.read(dict(shot, draft=good["id"]))
    assert actual["visiblePx"] > 0 and actual["scene"] == good["scene"]
    assert d.draft_views[-1]["draft"] == good["id"] and not d.reader.scene_views
    old = d.read(
        dict(tool="measure", draft=second["id"], target="second", reason="对照旧稿")
    )
    assert old["centerXY_M"] == pytest.approx([14, 4])
    assert d.read(
        dict(tool="measure", draft=good["id"], target="second", reason="量测组合稿")
    )["centerXY_M"] == pytest.approx([13, 4])
    with pytest.raises(Invalid, match="稿号"):
        d.read(
            dict(
                tool="surfaces",
                host="second",
                draft=good["id"],
                reason="拒绝跨稿挪用支承",
            )
        )
    d.placements[good["id"]].data["objects"][-1]["transform"]["position"] = [0, 0, 0]
    with pytest.raises(Invalid, match="内容已变化"):
        d.read(dict(shot, draft=good["id"]))
    with pytest.raises(Invalid, match="同一目标"):
        d.combine([second["id"], retry["id"]], reason="禁止同时采用")


def test_one_owner_turn_retries_build_with_measured_feedback(tmp_path):
    d = session(tmp_path, library=False)

    class Owner:
        ready = True

        def request(self, role, action, guide, ctx, rec):
            assert role == "E" and action == "propose"
            if not ctx["last"]:
                return dict(
                    tool="design", order=order(inputs={"size": [0.3, 0.4, 0.5]})
                )
            if ctx["last"].get("status") == "failed":
                return dict(
                    tool="design",
                    order=order(
                        parent=ctx["last"]["id"], inputs={"size": [0.25, 0.35, 0.45]}
                    ),
                )
            assert ctx["last"]["local"]["sizeM"] == pytest.approx([0.25, 0.35, 0.45])
            return dict(tool="stop", reason="完成实物试建")

    d.run.model = Owner()
    failed = d.turn(build=lambda packet: None)
    assert failed["status"] == "failed"
    valid = d.turn(build=compose)
    assert valid["track"] == "G" and valid["parent"] == failed["id"]
    assert d.turn()["status"] == "stopped"
    assert {c["task"] for c in d.run.calls} == {d.task.id}


def test_design_existing_views_and_no_library(tmp_path):
    d = session(tmp_path, library=False)
    d.bind(scene())
    page = d.read(dict(tool="leaves", target="desk", reason="测量", contains="part1"))
    assert page["items"][0]["path"] == "part1"
    view = d.read(
        dict(
            tool="scene_view",
            target="desk",
            path="part1",
            eye_m=[14, 4, 6],
            aim_m=[14, 4, 0],
            hfov_deg=70,
            reason="查看",
        )
    )
    assert view["visiblePx"] and view["status"] == "unconfirmed"
    kept = d.execute(order("keep"))
    assert (
        kept["verification"] == "unconfirmed" and kept["searchStatus"] == "unavailable"
    )
    assert kept["existingEvidence"][0]["path"] == "part1"


def test_recall_reinspection_and_rejection_across_initial_stage(tmp_path):
    pytest.importorskip("PIL.Image")
    d = session(tmp_path)
    d.vision = d.reader.vision = lambda angles, images: ["模拟视觉核查" for _ in images]
    query = d.read(dict(tool="search", query="wooden unknownintent", reason="分别核实"))
    key = query["diagnosis"]["partialExamples"][0]["id"]
    d.read(dict(tool="inspect", ids=[key], reason="先核内容"))
    seen = d.read(dict(tool="look", views=[dict(id=key, view="iso")], reason="原件图"))
    owner = d.task.id
    d.bind(scene())
    ctx = d.reader.context()
    assert ctx["visual"] == seen["previews"] and ctx["discovery"]["seen"] == [key]
    recalled = d.read(dict(tool="recall", search_id="q1", reason="核对旧命中"))
    assert recalled["diagnosis"] == query["diagnosis"] and recalled["historical"]
    assert len(d.reader.searches) == 1 and d.task.id == owner
    exact = d.read(dict(tool="search", split="q1", indices=[1], reason="只核一个概念"))
    assert exact["hits"][0]["id"] == key
    d.reader.call(dict(tool="decide", selected=key, reasons={key: "已核对实物"}))
    d.reader.call(dict(tool="reuse", reason="独立复用"))
    viewed = d.reader.call(dict(tool="look_current", view="iso", reason="复用稿复核"))
    assert d.reader.context()["currentVisual"] == [viewed]
    d.reader.call(dict(tool="revise", size_m=[0.1, 0.3, 0.2], reason="试改"))
    assert not d.reader.context()["currentVisual"]
    d.reader.call(dict(tool="undo", reason="撤销"))
    assert d.reader.observation is None and "submit" not in d.reader.menu()
    assert d.reader.context()["visual"] == seen["previews"]
    d.catalog.quarantine(d.reader.results[key], "来源复查")
    ctx = d.reader.context()
    assert not ctx["current"] and not ctx["viewed"] and not ctx["visual"]
    assert key in ctx["discovery"]["expired"]
    assert not d.read(dict(tool="recall", search_id="q1", reason="历史诊断"))[
        "diagnosis"
    ]["partialExamples"]


@pytest.mark.parametrize("damage", [True, False])
def test_handoff_expires_missing_or_quarantined_sources_without_reusing_ids(
    tmp_path, damage
):
    from wb.common import digest

    d = session(tmp_path)
    d.read(dict(tool="search", query="", reason="读取"))
    d.read(dict(tool="inspect", ids=["c1"], reason="预检"))
    ref = d.reader.results["c1"]
    if damage:
        blob = (
            d.catalog.root
            / "objects"
            / digest((tmp_path / "src" / "item.gltf").read_bytes())
        )
        blob.write_bytes(b"broken")
    else:
        d.catalog.quarantine(ref, "审计")
    d.bind(scene())
    assert d.reader.discovery()["expired"] == ["c1"]
    assert d.reader.context()["measurements"] == {}
    assert not d.read(dict(tool="recall", search_id="q1", reason="重看"))["hits"]
    d.catalog.import_record(fixture(tmp_path / "new", scale=2))
    result = d.read(
        dict(tool="search", query="", min_size_m=[1, 1, 1], reason="替代品")
    )
    assert result["hits"][0]["id"] == "c2"
