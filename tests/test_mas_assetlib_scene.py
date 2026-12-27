"""Offline ExternalScene-1. Real indexed meshes, explicit world placements."""

from copy import deepcopy
from math import pi
from unittest.mock import Mock

import pytest

from wb.assetlib_bridge import restore_asset
from wb.assetlib_catalog import Catalog
from wb.assetlib_scene import surfaces, trial
from wb.assetlib_tools import AssetTools
from wb.common import Invalid, canonical
from wb.geometry import Asset, basic, material
from wb.project import Project
from wb.scene import Scene, SceneCheck, empty_object, project, trs

from .test_mas_assetlib_catalog import fixture


def scene():
    root = empty_object("world", "世界", "group", None, [10, 0, 0])
    group = empty_object("group", "组", "group", "world", [4, 4, 0])
    group["transform"] = trs([4, 4, 0], pi / 2)
    desk = empty_object("desk", "桌面", "desk", "group", [0, 0, 0])
    spec = dict(size=[4, 3, 1])
    mesh = Asset(basic("desk", spec), "desk", spec)
    desk.update(
        geometry={"type": "mesh"}, assetRef=mesh.id, materialSlots=["white", "white"]
    )
    return Scene(
        dict(
            rootId="world",
            objects=[root, group, desk],
            settings=dict(sizeM=[8, 8, 6], counts={"desk": 1}),
            styles=[dict(id="interior")],
            materials=[material("white")],
            recipes=[],
            constraints=[],
            relations=[],
        ),
        {mesh.id: mesh},
    )


@pytest.fixture
def sample(tmp_path):
    catalog = Catalog(Project(tmp_path / "project", create=True))
    ref = catalog.import_record(fixture(tmp_path / "source", scale=0.2))["ref"]
    decision = catalog.decide({ref: "测试实例"}, ref)["decision"]
    row = catalog.reuse(decision)
    return catalog, row


def place(cat, value, row, **kwargs):
    params = dict(
        site=surfaces(value, "desk", "part1")[0],
        xy_m=[14, 4],
        instance=row["instance"],
        version=row["version"],
    )
    return trial(cat, value, **{**params, **kwargs})


def test_world_support_and_preview(sample):
    cat, row = sample
    value = scene()
    old = canonical(value.data)
    selected = surfaces(value, "desk", "part1")[0]
    assert selected["boundsXY_M"] == pytest.approx([12.5, 2, 15.5, 6])
    result, report = place(cat, value, row, yaw_rad=pi / 2)
    assert report["worldSizeM"] == pytest.approx([0.6, 0.2, 0.4])
    assert report["worldBoundsM"][0] == pytest.approx([13.7, 3.9, 1])
    assert report["supportGapM"] == pytest.approx(0)
    assert report["triangles"] == 1 and report["collision"] == "pass"
    asset = result.assets[report["meshId"]]
    assert asset.record()["license"] == "CC0-1.0"
    assert restore_asset(asset.mesh, asset.record()).id == asset.id
    assert canonical(value.data) == old and len(value.assets) == 1
    preview = project(result, {"projectId": "test", "revision": 0})
    assert any(
        o["objectId"] == report["objectId"] and o["meshId"] == asset.id
        for o in preview["objects"]
    )
    with pytest.raises(Invalid, match="过期"):
        place(cat, result, row, site=selected)


def test_clearance_footprint_and_reject(sample):
    cat, row = sample
    value = scene()
    old = deepcopy(value.data)
    with pytest.raises(Invalid, match="投影"):
        place(cat, value, row, xy_m=[15.45, 4])
    with pytest.raises(Invalid, match="门前"):
        place(
            cat,
            value,
            row,
            clearances=[dict(id="门前", minM=[13, 3, 1], maxM=[15, 4, 2])],
        )
    assert value.data == old
    value.data["constraints"].append(
        dict(
            id="door",
            type="keep_clear",
            required=True,
            frame="world",
            minM=[3.5, 3.5, 1],
            maxM=[4.5, 4.5, 2],
        )
    )
    SceneCheck().run(value)
    with pytest.raises(Invalid, match="薄面|CLEARANCE"):
        place(cat, value, row)


def test_single_edit_preserves_sibling(sample):
    cat, row = sample
    first, a = place(cat, scene(), row, xy_m=[13.3, 4])
    other = cat.reuse(row["decision"])
    second, b = place(cat, first, other, xy_m=[14.7, 4])
    edited = cat.revise(
        row["instance"], row["version"], uniform=dict(axis="Z", target_m=0.55)
    )
    changed, report = place(cat, second, edited, xy_m=[13.3, 4], target=a["objectId"])
    assert report["worldSizeM"][2] == pytest.approx(0.55)
    assert changed.diff(second.data, a["objectId"]) == [a["objectId"]]
    assert changed.data["objects"][-1] == second.data["objects"][-1]
    with pytest.raises(Invalid, match="实例"):
        place(cat, second, edited, target=b["objectId"])


def test_search_pages_bound_to_result_and_task():
    cat = Mock()
    hits = [
        dict(
            ref=f"{i:064x}",
            materials=[],
            labels=[],
            sizeM=[1, 1, 1],
            triangles=1,
            imageSizesPx=[],
        )
        for i in range(51)
    ]
    cat.search.return_value = dict(hits=hits)
    tools = AssetTools(cat)

    def search(**kwargs):
        return tools.call(dict(tool="search", reason="翻页", **kwargs))

    first = search(query="abc")
    second = search(cursor=first["nextCursor"])
    last = search(cursor=second["nextCursor"])
    assert [len(page["hits"]) for page in (first, second, last)] == [24, 24, 3]
    assert len(tools.results) == 51 and last["nextCursor"] is None
    assert search(cursor=first["nextCursor"]) == second
    hits.pop()
    with pytest.raises(Invalid, match="变化"):
        search(cursor=first["nextCursor"])


class Replay:
    model = "offline"
    ready = True
    vision = False

    def __init__(self, orders):
        self.orders = iter(orders)
        self.site = None

    def request(self, role, action, guide, ctx, rec, *, images=None):
        if role == "E":
            order = next(self.orders)
            if order["tool"] == "place":
                self.site = self.site or ctx["last"]["items"][0]["site"]
                order = dict(order, site=self.site)
            return (
                order if order["tool"] == "decide" else dict(order, reason="模拟调用")
            )
        assert ctx["placement"]["collision"] == "pass"
        assert "reviews" not in ctx
        if self.vision and role == "Q":
            assert len(images) == 2
        return {"pass": True, "issues": []}


def _flow(project, orders, vision=False):
    from types import SimpleNamespace

    from wb.tasks import Scheduler

    model = Replay(orders)
    model.vision = vision
    return SimpleNamespace(project=project, run=Scheduler(model, project.base))


def _orders():
    return [
        dict(tool="search", query="木质"),
        dict(tool="inspect", ids=["c1"]),
        dict(tool="decide", selected="c1", reasons={"c1": "尺寸适配"}),
        dict(tool="reuse"),
        dict(tool="surfaces", host="desk", path="part1"),
        dict(tool="place", xy_m=[13, 4], yaw_rad=0),
        dict(tool="place", xy_m=[14, 4], yaw_rad=0),
        dict(tool="submit"),
    ]


def test_scene_loop_retries_blocked_placement(sample):
    from wb.assetlib_scene import enrich

    cat, _ = sample
    flow = _flow(Project(cat.root.parents[1]), _orders())
    old = scene()
    placed, report = enrich(
        flow,
        old,
        "离线验证",
        clearances=[dict(id="活动", minM=[12.6, 3, 1], maxM=[13.2, 5, 2])],
    )
    assert report["accepted"] and report["track"] == "R"
    assert report["placement"]["xyM"] == [14, 4]
    assert len(placed.data["objects"]) == len(old.data["objects"]) + 1
    assert any("活动" in e.get("result", {}).get("error", "") for e in flow.run.events)
    assert flow.project.candidate is None and flow.run.conclusion is None


def test_scene_target_retry_after_rejected_edit(sample):
    from wb.assetlib_scene import enrich

    cat, row = sample
    value, receipt = place(cat, scene(), row)
    target = receipt["objectId"]
    p = Project(cat.root.parents[1])
    amend = dict(tool="revise", uniform=dict(axis="X", target_m=0.3))
    rejected = _flow(p, [amend, dict(tool="keep")])
    kept, report = enrich(rejected, value, "离线验证", target=target)
    assert report["status"] == "kept" and kept is value
    assert cat.observe(row["instance"])["revision"] == row
    retry = _flow(
        p,
        [
            amend,
            dict(tool="surfaces", host="desk", path="part1"),
            dict(tool="place", xy_m=[14, 4], yaw_rad=0),
            dict(tool="submit"),
        ],
    )
    edited, report = enrich(retry, value, "离线验证", target=target)
    assert report["accepted"] and report["track"] == "A"
    assert edited.diff(value.data, target) == [target]


def test_optional_scene_entry_and_upstream_request(tmp_path):
    from wb.assetlib_scene import enrich

    p = Project(tmp_path / "project", create=True)
    flow = _flow(p, [])
    old = scene()
    kept, report = enrich(flow, old, "没有外部库")
    assert kept is old and report["status"] == "no_library"
    assert not flow.run.calls and not (p.file.root / "library").exists()
    catalog = Catalog(p)
    record = fixture(tmp_path / "input")
    catalog.import_record(record)
    for tool, status in (
        (dict(tool="keep"), "kept"),
        (dict(tool="request_build", brief="提出自建要求"), "build_requested"),
    ):
        kept, report = enrich(_flow(p, [tool]), old, "离线验证")
        assert kept is old and report["status"] == status
        assert not report["accepted"] and report["track"] is None


def test_vision_gets_scene_crop(sample):
    pytest.importorskip("PIL.Image")
    from wb.assetlib_scene import enrich

    cat, _ = sample
    orders = _orders()
    orders.pop(5)
    flow = _flow(Project(cat.root.parents[1]), orders, vision=True)
    _, report = enrich(flow, scene(), "离线验证")
    assert report["accepted"]
    assert len(next(r for r in flow.run.calls if r["role"] == "Q")["imageHashes"]) == 2


def test_selection_mismatch_does_not_register(tmp_path):
    from wb.common import digest

    record = fixture(tmp_path / "input")
    library = Catalog(Project(tmp_path / "project", create=True))
    entry = dict(
        path="input/record.json", sha256=digest(record.read_bytes()), assetRef="0" * 64
    )
    selection = dict(
        schema="AssetLibrarySelection-1", units="m", axes="ENU", entries=[entry]
    )
    manifest = tmp_path / "verified.json"
    manifest.write_bytes(canonical(selection))
    with pytest.raises(Invalid, match="选集摘要"):
        library.import_selection(tmp_path, manifest.name, "0" * 64)
    with pytest.raises(Invalid, match="模型引用"):
        library.import_selection(tmp_path, manifest.name, digest(manifest.read_bytes()))
    assert library.search()["hits"] == []


def test_compose_peer_instances_and_clearance(sample):
    from wb.assetlib_scene import PlacementTools, headroom

    cat, row = sample
    value = scene()
    desk = value.data["objects"][-1]
    desk.update(id="item_a_0001", kind="item_a", geometry=dict(type="instance"))
    other = deepcopy(desk)
    other.update(id="item_b_0001", kind="item_b", transform=trs([0.8, 0, 1]))
    other["transform"]["scale"] = [0.15, 0.15, 0.5]
    value.data["objects"].append(other)
    value.data["settings"].update(
        generator="Compose-1", parametric={}, counts={"item_a": 1, "item_b": 1}
    )
    SceneCheck().run(value)
    tools = PlacementTools(cat, value, (), None)
    assert len(tools.hosts) == 2
    page = tools.call(
        dict(tool="surfaces", host=desk["id"], min_area_m2=1, reason="量测")
    )
    assert page["total"] == 1
    key = page["items"][0]["site"]
    measure = tools.call(
        dict(tool="headroom", site=key, height_m=0.6, reason="检查邻件")
    )
    assert (
        other["id"] in measure["possibleObstacles"]
        and measure["uncoveredM2"] < measure["areaM2"]
    )
    site = tools.sites[key]
    zone = dict(id="通道", minM=[12.5, 2, 1], maxM=[13.5, 6, 2])
    assert (
        headroom(value, site, 0.6, clearances=[zone])["uncoveredM2"]
        < measure["uncoveredM2"]
    )
    placed, report = trial(
        cat,
        value,
        instance=row["instance"],
        version=row["version"],
        site=site,
        xy_m=[14, 3],
    )
    assert report["supportGapM"] == pytest.approx(0)
    assert placed.data["objects"][:-1] == value.data["objects"]


def test_disconnected_surfaces_cannot_span_gap():
    value = scene()
    mesh = basic("box", {"size": [1, 1, 1]})
    copy = deepcopy(mesh)
    copy["positions"][::3] = [x + 2 for x in copy["positions"][::3]]
    mesh["indices"] += [i + len(mesh["positions"]) // 3 for i in copy["indices"]]
    for key in ("positions", "normals"):
        mesh[key] += copy[key]
    mesh["parts"][0]["count"] *= 2
    asset = Asset(mesh, "example", {})
    value.assets[asset.id] = asset
    value.data["objects"][-1]["assetRef"] = asset.id
    patches = surfaces(value, "desk")
    assert len(patches) == 2
    assert patches[0]["patch"] != patches[1]["patch"]
    assert [s["areaM2"] for s in patches] == pytest.approx([1, 1])


def test_existing_index_gains_controlled_labels_without_reimport(tmp_path):
    from wb.common import decode, digest

    cat = Catalog(Project(tmp_path / "work", create=True))
    record = fixture(tmp_path / "input")
    meta = decode(record.read_bytes())
    meta.update(category="食物", tags=["fruit", "apple", "untrusted words"])
    record.write_bytes(canonical(meta))
    ref = cat.import_record(record)["ref"]
    path = cat.root / "catalog.json"
    state = decode(path.read_bytes())
    entry = state["entries"][ref]
    entry.pop("category")
    entry["labels"] = []
    entry["text"] = "食物 fruit apple untrusted words "
    state.pop("checksum")
    data = canonical(dict(state, checksum=digest(canonical(state))))
    path.write_bytes(data)
    rows = cat.search("苹果", category="food")["hits"]
    assert len(rows) == 1 and rows[0]["category"] == "食物"
    assert "untrusted" not in str(rows)
    assert cat.search(category="catering")["hits"] == []
    assert path.read_bytes() == data


def _view(**kwargs):
    return dict(
        dict(
            tool="scene_view",
            target="desk",
            eye_m=[14, 4, 6],
            aim_m=[14, 4, 0.5],
            hfov_deg=64,
        ),
        **kwargs,
    )


def test_leaf_is_occluded_by_sibling_and_instance():
    from wb.assetlib_observe import capture, leaves

    value = scene()
    rows = leaves(value, "desk")
    assert len(rows) > 1
    params = _view()
    params.pop("tool")
    whole, _ = capture(value, **params)
    assert whole["visiblePx"] > 0 and whole["scope"] == "instance"
    hidden, _ = capture(value, path=rows[1]["path"], **params)
    assert hidden["visibility"] == "occluded" and hidden["projectedPx"] > 0
    assert hidden["blockers"][0]["path"] == "part1" and not hidden["visibleOutline"]
    other = deepcopy(value.data["objects"][-1])
    other.update(id="copy", transform=trs([0, 0, 1]))
    value.data["objects"].append(other)
    occluded, _ = capture(value, path="part1", **params)
    assert (
        occluded["visibility"] == "occluded"
        and occluded["blockers"][0]["objectId"] == "copy"
    )
    with pytest.raises(Invalid, match="完整叶路径"):
        capture(value, path="part", **params)
    mesh = value.assets[other["assetRef"]].mesh
    mesh["positions"][0] += 1
    with pytest.raises(Invalid, match="网格已变"):
        capture(value, **params)


def test_anonymous_observation_and_return_to_search(sample):
    from wb.assetlib_scene import enrich

    cat, _ = sample
    flow = _flow(
        Project(cat.root.parents[1]),
        [
            dict(tool="leaves", target="desk", near_m=[14, 4, 1], radius_m=0.01),
            _view(path="part1"),
            dict(tool="search", query="unmatched"),
            dict(tool="keep"),
        ],
        vision=True,
    )
    original = flow.run.model.request
    frames = []
    flow.run.capture = lambda key, pictures: frames.extend(pictures.values())

    def request(role, action, guide, ctx, rec, *, images=None):
        if role == "Q":
            assert action == "assess" and images == frames and len(images) == 2
            assert all(
                x not in str(ctx) for x in ["part1", "desk", "模拟调用", "秘密原话"]
            )
            assert (
                not {
                    "request",
                    "task",
                    "brief",
                    "target",
                    "path",
                    "reason",
                    "approvedChanges",
                }
                & ctx.keys()
            )
            return dict(outline="矩形", features=["浅色平面"], unknown=["材质"])
        if ctx["last"].get("status") == "observed":
            assert ctx["last"]["blind"]["features"] == ["浅色平面"]
            assert ctx["searchStatus"] == "not_searched"
        return original(role, action, guide, ctx, rec, images=images)

    flow.run.model.request = request
    old = scene()
    value, report = enrich(flow, old, "秘密原话")
    assert (
        value is old
        and not report["accepted"]
        and report["verification"] == "unconfirmed"
    )
    assert (
        report["viewCount"] == 1
        and report["existingEvidence"][0]["status"] == "observed"
    )
    assert (
        report["searchStatus"] == "no_match_for_query"
        and report["lastSearch"]["total"] == 0
    )
    assert [c["role"] for c in flow.run.calls] == ["E", "E", "Q", "E", "E"]


def test_optional_keep_and_unconfirmed_observations(sample):
    from wb.assetlib_scene import enrich

    cat, _ = sample
    p = Project(cat.root.parents[1])
    flow = _flow(p, [dict(tool="keep")], vision=True)
    _, result = enrich(flow, scene(), "保留")
    assert result["searchStatus"] == "not_searched" and result["viewCount"] == 0
    assert (
        not result["accepted"]
        and result["verification"] == "unconfirmed"
        and "未证实" in result["reason"]
    )
    assert len(flow.run.calls) == 1
    flow = _flow(p, [_view(aim_m=[14, 4, 8]), _view(), dict(tool="keep")], vision=True)
    flow.run.approved_changes = {"instructions": "不能匿名"}
    _, result = enrich(flow, scene(), "明确不确定")
    a, b = result["existingEvidence"]
    assert a["visibility"] == "not_projected" and b["visiblePx"] > 0
    assert a["blind"] is b["blind"] is None and all(
        c["role"] == "E" for c in flow.run.calls
    )
