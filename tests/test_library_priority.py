"""C2.81–87 desktop, real offline meshes, isolated E turns. No model service."""

from copy import deepcopy
from math import pi
from types import SimpleNamespace

import numpy as np
import pytest
from shapely import box

from wb.app import Workbench
from wb.assetlib_catalog import Catalog
from wb.assetlib_pose import ATTITUDES, oriented_size, tilt
from wb.assetlib_scene import PlacementTools, _center_ranges, _uniform_cap
from wb.assetlib_support import resolve
from wb.assetlib_tools import _candidate_view
from wb.common import Invalid, canonical
from wb.external_scene import discover, integrate
from wb.geometry import Asset
from wb.local_placement import INITIAL_LIMIT, LocalWork, slots
from wb.project import Project
from wb.scene import SceneCheck, world
from wb.tasks import Scheduler

from .test_local_placement import Model, order, plan_run
from .test_mas_assetlib_contact import blocked
from .test_mas_assetlib_mount import files, shared
from .test_mas_assetlib_scene import place, sample, scene

stock = shared
thin = sample


def test_material_edit_preserves_original_support_and_tilt(thin):
    cat, row = thin
    value, first = place(cat, scene(), row, up_axis="+Y", yaw_rad=pi / 2)
    k = first["objectId"]
    reader = PlacementTools(cat, value, (), None, target=k)
    assert "place_original" not in reader.menu()
    reader.call(
        dict(
            tool="revise",
            material={"slot": 0, "roughnessFactor": 0.5},
            reason="修改单件粗糙度",
        )
    )
    report = reader.call(dict(tool="place_original", reason="保留原位置"))
    assert report["upAxis"] == "+Y" and reader.offer.diff(value.data, k) == [k]
    assert report["xyM"] == pytest.approx([14, 4])
    assert report["yawRad"] == pytest.approx(pi / 2)


def test_current_observation_is_bound_to_instance_version_and_view(thin):
    cat, row = thin
    value, first = place(cat, scene(), row)
    calls = []

    def vision(views, images):
        calls.extend(views)
        return ["三角形"]

    reader = PlacementTools(cat, value, (), vision, target=first["objectId"])
    watch = dict(tool="look_current", view="iso", reason="同稿同角度")
    a = reader.call(watch)
    assert reader.call(watch) == dict(a, repeated=True)
    reader.call(dict(watch, view="front"))
    reader.call(
        dict(
            tool="revise",
            material={"slot": 0, "roughnessFactor": 0.5},
            reason="选区局改",
        )
    )
    assert reader.call(watch)["version"] != a["version"]
    assert calls == ["iso", "front", "iso"]


def test_desktop_registration_is_local_revocable_and_pinned(tmp_path, stock):
    origin, writer, source = stock
    root, home, work = origin.file.root, tmp_path / "home", tmp_path / "new"
    before = files(root)
    app = Workbench(home)
    app._open(work, create=True)
    assert app._creation_flow().asset_library is None
    app._choose = lambda mode: root
    status = app.dispatch("chooseAssetLibrary", {"path": "untrusted"})
    assert status == {"data": {"state": "ready", "count": 2}}
    assert not (home / "settings.json").exists()
    opened = Workbench(home)
    opened._open(work)
    flow = opened._creation_flow()
    assert source.index_sha256 == flow.asset_library.index_sha256
    discover(flow, "查找")
    data = flow.local_catalog.coverage()
    assert sum(sum(g["grades"].values()) for g in data) == 2
    assert b"Ignore" not in canonical(data)
    assert not (flow.local_catalog.root / "objects").exists()
    assert files(root) == before
    opened._job = object()
    assert "error" in opened.dispatch("detachAssetLibrary")
    opened._job = None
    index = writer.root / "catalog.json"
    index.write_bytes(index.read_bytes() + b" ")
    failed = opened._creation_flow()
    assert failed.asset_library is None and failed.run.warnings
    assert opened.dispatch("state")["data"]["assetLibrary"]["state"] == "unavailable"
    assert opened.dispatch("detachAssetLibrary")["data"]["state"] == "off"
    assert Workbench(home)._asset_pin.library is None


def test_model_echo_only_permits_unchanged_siblings(tmp_path, stock):
    a = order("待核对", "原定用途")
    a["sizeM"] = [0.2, 0.3, 0.4]
    ids, model, run = plan_run(
        stock[2],
        tmp_path,
        dict(jobs=[a, a], reason="检查"),
        dict(repairs={"1": dict(a, quote=1), "2": dict(a, quote=2, sizeM=[1, 2, 3])}),
    )
    assert model.owners == {ids[0]: dict(a, quote="墙上有镜子")}
    assert len(run.warnings) == 1


def test_search_limit_preserves_choice_for_the_same_owner(stock, tmp_path):
    class Reader(Model):
        def request(self, role, action, guide, ctx, rec, *, images=None):
            if role != "E":
                return super().request(role, action, guide, ctx, rec, images=images)
            if action == "delegate":
                assert ctx["coverage"] and ctx["snippets"]["1"] == "观察建造"
                return dict(jobs=[order(1, "单件")], reason="检查")
            task = ctx["brief"]["task_id"]
            n = 22 - ctx["remaining"]
            budget = ctx["reviewBudget"]

            def ask(tool, **kwargs):
                return dict(tool=tool, reason="核实", **kwargs)

            assert not ctx["last"].get("error"), ctx["last"]
            if n == 0:
                self.owner = task
                assert budget["minimum"] == 7 and budget["steps"][-1] == "submit"
                return ask("search", query="木质", max_size_m=[0.5, 0.8, 0.8])
            assert self.owner == task
            if n == 1:
                assert ctx["searchProgress"][0]["newIds"] == 2
                assert ctx["last"]["total"] == 1 and len(ctx["scaledOptions"]) == 1
                option = ctx["scaledOptions"][0]
                assert not option["originalFits"] and option["uniformFactor"][
                    1
                ] == pytest.approx(2 / 3)
                assert option["id"] != ctx["last"]["hits"][0]["id"]
                return ask("inspect", ids=[ctx["last"]["hits"][0]["id"]])
            if n == 2:
                key = ctx["viewed"][0]
                return dict(
                    tool="decide_reuse", selected=key, reasons={key: "核实单件"}
                )
            if n < INITIAL_LIMIT:
                assert (
                    budget["minimum"] == 4
                    and budget["initialRemaining"] == INITIAL_LIMIT - n
                )
                assert (
                    "observe" not in ctx["tools"] and "decide_reuse" not in ctx["tools"]
                )
                self.revision = deepcopy(ctx["current"])
                return ask("browse")
            assert ctx["phase"] == "scene" and self.revision == ctx["current"]
            assert ctx["instanceFacts"]["sizeM"] == pytest.approx([0.2, 0.6, 0.4])
            i = n - INITIAL_LIMIT
            if i == 0:
                assert budget["minimum"] == 3
                return ask(
                    "surfaces", host="desk", path="part1", z_range_m=[0.97, 1.01]
                )
            if i == 1:
                self.site = ctx["last"]["items"][0]["site"]
                return ask("fit", site=self.site, yaw_rad=pi / 2)
            if i == 2:
                assert not ctx["trial"] and "submit" not in ctx["tools"]
                assert ctx["last"]["revision"] == self.revision["version"]
                limits = ctx["last"]["centers"]
                assert limits["spanM"] == pytest.approx([0.6, 0.2])
                assert limits["rangesXY_M"][0] == pytest.approx([12.8, 2.1, 15.2, 5.9])
                return ask("place", site=self.site, xy_m=[14, 4], yaw_rad=pi / 2)
            assert i == 3 and budget["minimum"] == 1
            return ask("submit")

    project = Project(tmp_path / "project", create=True)
    model = Reader()
    run = Scheduler(model, project.base)
    flow = SimpleNamespace(run=run, project=project, asset_library=stock[2])
    discover(flow, "观察建造")
    ids = slots(flow)
    root = run.delegate(None, "观察建造", {"desk", *ids}, "ref")
    work = flow.local_work = LocalWork(flow, root, ids, "观察建造", {}, {}, 1)
    value = scene()
    work.save_parent({o["id"]: o for o in value.data["objects"]})
    result, _, report = integrate(flow, value, SceneCheck().run(value), "观察建造")
    assert result.diff(value.data, None) == [ids[0]] and report["accepted"]
    assert model.seen == ["Q", "F"]
    assert [e["cause"] for e in run.events if e["event"] == "local_handoff"] == [
        "phase_limit"
    ]
    assert Catalog(project).browse()["total"] == 1


def test_revised_reservation_and_explicit_position_in_fresh_region(stock, tmp_path):
    class Owner(Model):
        def request(self, role, action, guide, ctx, rec, *, images=None):
            if role == "E" and action == "delegate":
                return dict(jobs=[dict(order(1, "单件"), on="surface")], reason="支承")
            if role != "E" or ctx["remaining"] > 19:
                return super().request(role, action, guide, ctx, rec, images=images)

            def call(tool, **args):
                return dict(tool=tool, reason="试放", **args)

            n = 22 - ctx["remaining"]
            if n == 3:
                return call("revise", uniform=dict(axis="Z", target_m=0.2))
            if n == 4:
                assert ctx["observed"] and ctx["last"]["actualSizeM"] == pytest.approx(
                    [0.1, 0.3, 0.2]
                )
                return call("await_scene")
            assert "assetScope" not in ctx
            assert ctx["supportIds"] == ["desk"] and "instance" not in ctx["current"]
            assert ctx["instanceFacts"]["sizeM"] == pytest.approx([0.1, 0.3, 0.2])
            if n == 5:
                assert ctx["binding"]["state"] == "unplaced"
                assert ctx["poses"]["options"]["+Y"]["sizeM"] == pytest.approx(
                    [0.1, 0.2, 0.3]
                )
                return call("surfaces", host="desk", path="part1")
            if n == 6:
                self.site = ctx["last"]["items"][0]["site"]
                assert ctx["last"]["items"][0]["clear"]["count"] > 0
                self.page_key = next(iter(ctx["last"]["openRegions"]))
                assert ctx["last"]["openRegions"][self.page_key]["site"] == self.site
                return call("fit", site=self.site, yaw_rad=0)
            if n == 7:
                self.region = ctx["last"]["regions"][0]
                assert self.page_key not in ctx["last"]["regions"]
                return call("place_in", region=self.region, uv=[0.2, 1.1])
            if n in (8, 9):
                assert ctx["last"]["error"]
                return call(
                    "place",
                    site=self.site,
                    xy_m=[0.0, 0] if n == 8 else [0, 0],
                    yaw_rad=0,
                )
            if n == 10:
                assert (
                    len(ctx["failedPoses"]) == 1
                    and "未重复执行" in ctx["last"]["error"]
                )
                assert self.region in ctx["measuredRegions"]
                return call("place_in", region=self.region, uv=[0.75, 0.5])
            assert n == 11 and ctx["binding"]["state"] == "trial", ctx["last"]
            assert ctx["trial"]["xyM"] == pytest.approx([14.725, 4])
            return call("submit")

    project = Project(tmp_path / "project", create=True)
    model = Owner()
    run = Scheduler(model, project.base)
    flow = SimpleNamespace(run=run, project=project, asset_library=stock[2])
    discover(flow, "观察建造")
    ids = slots(flow)
    root = run.delegate(None, "观察建造", {"desk", *ids}, "ref")
    work = flow.local_work = LocalWork(
        flow, root, ids, "观察建造", {"surface": {}}, {"surface": ["desk"]}, 1
    )
    reservation = run.asset_scope["local"][0]
    assert reservation["selected"] and reservation["measured"][
        "sizeM"
    ] == pytest.approx([0.1, 0.3, 0.2])
    value = scene()
    work.save_parent({o["id"]: o for o in value.data["objects"]})
    _, _, report = integrate(flow, value, SceneCheck().run(value), "观察建造")
    assert report["accepted"] and model.seen == ["Q", "F"]


def test_cap_uses_original_ratio_after_nonuniform_edits_and_world_orientation():
    page = dict(boundsXY_M=[3, 5, 8, 6], areaM2=5)
    assert _uniform_cap(page, [2, 4, 2], [1, 4, 1], "+Z", 0) == pytest.approx([2, 1, 2])
    assert _uniform_cap(page, [2, 4, 2], [1, 4, 1], "+Z", pi / 2) == pytest.approx(
        [1, 0.5, 1]
    )
    assert _uniform_cap(page, [2, 4, 2], [1, 4, 1], "+Y", 0) == pytest.approx(
        [1, 0.5, 1]
    )


@pytest.mark.parametrize("explicit", [False, True])
def test_remeasurement_changes_region_tokens_without_auto_placement(
    stock, tmp_path, explicit
):
    class Owner(Model):
        def request(self, role, action, guide, ctx, rec, *, images=None):
            if role == "E" and action == "delegate":
                return dict(jobs=[dict(order(1, "单件"), on="surface")], reason="试验")
            if role != "E" or ctx["remaining"] > 19:
                return super().request(role, action, guide, ctx, rec, images=images)
            n = 22 - ctx["remaining"]
            last = ctx["last"]
            assert "error" not in last, last

            def tool(name, **kw):
                return dict(tool=name, reason="测量", **kw)

            if n == 3:
                return tool("revise", uniform=dict(axis="Y", target_m=5))
            if n == 4:
                return tool("await_scene")
            if n == 5:
                return tool("surfaces", host="desk", path="part1")
            if n == 6:
                row = last["items"][0]
                assert row["clear"]["uniformCapM"][1] == pytest.approx(4)
                assert not last["openRegions"]
                if explicit:
                    return tool("fit", site=row["site"], yaw_rad=0)
            if n == 6 + int(explicit):
                if explicit:
                    assert last["uniformCapM"][1] == pytest.approx(4)
                return tool("revise", uniform=dict(axis="Y", target_m=0.6))
            if n == 7 + int(explicit):
                assert not ctx["trial"] and last["actualSizeM"] == pytest.approx(
                    [0.2, 0.6, 0.4]
                )
                assert last["regions"] if explicit else last["openRegions"]
                assert "place_in" in ctx["tools"]
                return tool("keep")
            raise AssertionError(n)

    project = Project(tmp_path / "project", create=True)
    run = Scheduler(Owner(), project.base)
    flow = SimpleNamespace(run=run, project=project, asset_library=stock[2])
    discover(flow, "观察建造")
    ids = slots(flow)
    root = run.delegate(None, "观察建造", {"desk", *ids}, "ref")
    work = flow.local_work = LocalWork(
        flow, root, ids, "观察建造", {"surface": {}}, {"surface": ["desk"]}, 1
    )
    value = scene()
    work.save_parent({o["id"]: o for o in value.data["objects"]})
    result, _, _ = integrate(flow, value, SceneCheck().run(value), "观察建造")
    assert result.data == value.data
    assert len([e for e in run.events if e["event"] == "local_remeasure"]) == 1


def test_one_image_can_hold_several_observations_but_never_mix_sources():
    notes = ["左侧件缝隙清晰", "右侧件局部遮挡"]
    run = SimpleNamespace(ask=lambda *a, **kw: dict(observations=notes))
    assert _candidate_view(run, ["iso"], [b"a"]) == [" / ".join(notes)]
    assert _candidate_view(run, ["iso", "top"], [b"a", b"b"]) == notes
    notes.append(" ")
    with pytest.raises(Invalid):
        _candidate_view(run, ["iso"], [b"a"])


def test_only_scoped_indoor_proposals_move_into_support_detail():
    host = dict(
        id="base",
        name="承托",
        features={"box": 1},
        count=1,
        size=[2, 2, 1],
        mount="floor",
        region="center",
        detail="平面",
    )
    tool = dict(host, id="piece", name="物件", detail="完整器具", size=[0.2, 0.2, 0.25])
    plan = dict(
        kind="compose",
        name="甲",
        environment="indoor",
        size=[8, 8, 4],
        style="自然",
        aisle=[0, 0, 0],
        items=[host, tool],
        problem="",
    )
    text = "把物件放在承托上。"
    link = dict(item="piece", on="base", quote=text)

    def bind(rows):
        return resolve(plan, text, dict(transfers=rows, reason="避免落地"))

    new, links = bind([link])
    assert len(new["items"]) == 1 and len(plan["items"]) == 2
    assert text in new["items"][0]["detail"] and host["detail"] == "平面"
    assert links[0]["subject"] == tool
    for rows in (
        [link, link],
        [dict(link, item="base")],
        [dict(link, on="invalid")],
        [dict(link, quote="推断")],
        [link, dict(link, item="base", on="piece")],
    ):
        with pytest.raises(Invalid):
            bind(rows)
    tool["count"] = 2
    with pytest.raises(Invalid):
        bind([link])


@pytest.mark.parametrize("up", list(ATTITUDES))
def test_world_rotated_parent_and_six_model_selected_axes(thin, up):
    cat, row = thin
    original = scene()
    initial, old = place(cat, original, row)
    if up in ("+X", "-X"):
        # The only triangle is exactly edge-on in these two orientations.
        with pytest.raises(Invalid, match="水平投影"):
            place(cat, original, row, up_axis=up)
        return
    obj, receipt = place(cat, original, row, up_axis=up)
    k = receipt["objectId"]
    assert receipt["supportGapM"] == pytest.approx(0)
    assert receipt["baseBand"]["hullM2"] >= 0
    assert receipt["upAxis"] == up and receipt["meshId"] == old["meshId"]
    assert np.allclose(world(obj.data)[k].flatten("F"), receipt["worldMatrix"])
    assert np.linalg.det(tilt(up)) == pytest.approx(1)
    assert np.allclose(
        tilt(up) @ (np.eye(3)["XYZ".index(up[1])] * (1 if up[0] == "+" else -1)),
        [0, 0, 1],
    )
    assert sorted(oriented_size([1, 2, 3], up)) == [1, 2, 3]
    if up == "+Z":
        assert initial.data == obj.data
    with pytest.raises(Invalid, match="up_axis"):
        place(cat, original, row, up_axis="+Q")


def test_blind_pair_after_oriented_region(stock, tmp_path):
    class Owner(Model):
        vision = True
        pairs = 0

        def request(self, role, action, guide, ctx, rec, *, images=None):
            if role == "Q" and "views" in ctx:
                self.pairs += 1
                assert (
                    ctx["views"] == ["iso", "iso"]
                    and len(images) == 2
                    and images[0] != images[1]
                )
                return dict(observations=["背景", "实景"])
            if role == "Q" and "visiblePx" in ctx:
                assert "target" not in ctx and "placement" not in ctx
                return dict(outline="可见轮廓", features=[], unknown=["不确定用途"])
            if role == "E" and action == "delegate":
                return dict(
                    jobs=[dict(order(1, "单件"), sizeM=[0.1, 0.1, 0.1])], reason="查看"
                )
            if role != "E":
                if role == "F":
                    assert not images
                    witness = ctx["localWitness"]
                    assert len(witness["pairs"]) == 1 and self.pairs == 1
                    assert witness["pairs"][0]["trial"] == "实景"
                    assert (
                        len(witness["stations"]) == 1
                        and witness["stations"][0]["anchor"] == "desk"
                    )
                    assert witness["stations"][0]["eyeM"] == [14, 4, 1.75]
                else:
                    assert "localWitness" not in ctx
                assert (
                    "worldMatrix" not in ctx["placement"]
                    and "sizeM" not in ctx["placement"]["assigned"]
                )
                return super().request(role, action, guide, ctx, rec, images=images)
            n = 22 - ctx["remaining"]
            if n < 5:
                return super().request(role, action, guide, ctx, rec, images=images)

            def call(tool, **params):
                return dict(tool=tool, reason="模拟", **params)

            last = ctx["last"]
            assert not last.get("error"), last
            if n == 5:
                return call(
                    "fit", site=last["items"][0]["site"], yaw_rad=0, up_axis="+Y"
                )
            if n == 6:
                assert last["centers"]["spanM"] == pytest.approx([0.2, 0.4])
                return call("place_in", region=last["regions"][0], uv=[0.4, 0.6])
            if n == 7:
                assert (
                    ctx["trial"]["upAxis"] == "+Y"
                    and "look_current" not in ctx["tools"]
                )
                return call("look_trial", view="iso")
            if n == 8:
                assert last["before"] == "背景" and last["trial"] == "实景"
                return call("look_trial", view="iso")
            if n in (9, 10):
                if n == 9:
                    assert last["repeated"] and "look_trial" not in ctx["tools"]
                return call("view_from", anchor="desk", eye_z_m=1.75, hfov_deg=70)
            assert n == 11 and last["repeated"] and last["target"] == ctx["target"]
            return call("submit")

    project = Project(tmp_path / "out", create=True)
    model = Owner()
    run = Scheduler(model, project.base)
    flow = SimpleNamespace(run=run, project=project, asset_library=stock[2])
    discover(flow, "观察")
    ids = slots(flow)
    root = run.delegate(None, "观察", {"desk", *ids}, "ref")
    work = flow.local_work = LocalWork(flow, root, ids, "观察", {}, {}, 1)
    value = scene()
    work.save_parent({o["id"]: o for o in value.data["objects"]})
    _, _, report = integrate(flow, value, SceneCheck().run(value), "观察")
    assert report["accepted"] and model.seen == ["Q", "F"]


def test_center_ranges_respect_cutouts():
    free = box(0, 0, 5, 4).difference(box(2, 1, 3, 3))
    ranges = _center_ranges(free, [1, 0.5, 0.1], 0)["rangesXY_M"]
    assert ranges
    for a, b, u, v in ranges:
        assert free.covers(box(a - 0.5, b - 0.25, u + 0.5, v + 0.25))
    assert not _center_ranges(free, [6, 0.1, 0.2], 0)["rangesXY_M"]


def test_visible_trial_compares_the_same_crop_and_honors_veto(stock, tmp_path):
    class Visual(Model):
        vision = True

        def request(self, role, action, guide, ctx, rec, *, images=None):
            if role == "Q":
                assert len(images) == 3 and images[1] != images[2]
                assert set(ctx["placement"]["assigned"]) == {"quote"}
                assert ctx["placement"]["designProposal"]["purpose"] == "先试"
            if role == "E" and ctx.get("priorVeto"):
                assert "submit" not in ctx["tools"]
                assert ctx["reviewBudget"]["minimum"] is None
            return super().request(role, action, guide, ctx, rec, images=images)

    project = Project(tmp_path / "project", create=True)
    model = Visual(veto=True)
    run = Scheduler(model, project.base)
    flow = SimpleNamespace(run=run, project=project, asset_library=stock[2])
    discover(flow, "独立放置")
    ids = slots(flow)
    root = run.delegate(None, "独立放置", {"desk", *ids}, "ref")
    work = flow.local_work = LocalWork(flow, root, ids, "独立放置", {}, {}, 2)
    value = scene()
    work.save_parent({o["id"]: o for o in value.data["objects"]})
    result, _, report = integrate(flow, value, SceneCheck().run(value), "独立放置")
    assert result is value and not report["accepted"]
    assert len(work.jobs[0]["vetoes"]) == 1 and model.seen == ["Q", "F"]


def test_hollow_host_must_clear_the_entire_external_prism(thin):
    cat, row = thin
    world = blocked()
    obstacle = world.data["objects"][-1]
    asset = world.assets.pop(obstacle["assetRef"])
    # Two disconnected closed solids share a single material part. The open
    # triangle fits in their gap, then intersects one side when shifted.
    mesh = deepcopy(asset.mesh)
    xyz = mesh["positions"]
    count = len(xyz) // 3
    mesh["positions"] = [
        v + shift if i % 3 == 0 else v
        for shift in (-0.8, 0.8)
        for i, v in enumerate(xyz)
    ]
    mesh["normals"] *= 2
    mesh["indices"] += [i + count for i in mesh["indices"]]
    mesh["parts"][0]["count"] *= 2
    combined = Asset(mesh, "box", asset.parameters)
    world.assets[combined.id] = combined
    obstacle["assetRef"] = combined.id
    accepted, _ = place(cat, world, row)
    checks = SceneCheck().run(accepted)["checks"]
    assert any(c["rule"] == "external_prism_clear" for c in checks)
    with pytest.raises(Invalid, match="薄面"):
        place(cat, world, row, xy_m=[14.8, 4])


def test_dense_boundaries_expand_blockers_before_union():
    from shapely import union_all

    surface = box(0, 0, 8, 4)
    obstacles = [
        box(0.3 + i * 0.017, 0.5, 0.305 + i * 0.017, 0.506) for i in range(260)
    ]
    free = surface.difference(union_all(obstacles))
    assert _center_ranges(free, [1, 0.3, 0.2], 0)["status"] == "complex"
    result = _center_ranges(
        free, [1, 0.3, 0.2], 0, support=surface, obstacles=obstacles
    )
    assert result["rangesXY_M"] and result["status"] == "measured"
    assert all(
        free.buffer(1e-9).covers(box(a - 0.5, b - 0.15, u + 0.5, v + 0.15))
        for a, b, u, v in result["rangesXY_M"]
    )


def test_uniform_candidates_keep_other_filters_and_do_not_import(tmp_path, stock):
    from wb.assetlib_tools import AssetTools

    project = Project(tmp_path / "isolated", True)
    cat = Catalog(project, library=stock[2])
    t = AssetTools(cat)

    def lookup(**fields):
        result = t.call(dict(tool="search", query="木质", reason="比较", **fields))
        return result, t.scaled_options()

    hits, options = lookup(max_size_m={"Z": 0.3})
    assert not hits["total"] and len(options) == 2
    assert all(x["uniformFactor"][1] < 1 for x in options)
    assert not lookup(max_size_m={"z": 0.3}, provider="kenney")[1]
    assert not lookup(max_size_m={"z": 0.3}, min_size_m={"x": 1.0})[1]
    assert not t.current and not (cat.root / "objects").exists()


def test_group_mask_uses_only_exact_descendants(monkeypatch):
    from wb import assetlib_observe as obs

    original = obs._host

    def grouped(value, target):
        obj, mesh, tree = original(value, target)
        tree = deepcopy(tree)
        tree["spans"] = {
            ("unit/leg" if k != "part1" else "unit2/top") + "/" + k: v
            for k, v in tree["spans"].items()
        }
        return obj, mesh, tree

    monkeypatch.setattr(obs, "_host", grouped)
    value = scene()

    def look(path):
        return obs.capture(value, "desk", [14, -1, 1.8], [14, 4, 0.5], 75, path)[0]

    group = look("unit")
    assert group["scope"] == "group" and group["members"]["visible"] > 0
    assert all(p["path"].startswith("unit/") for p in group["members"]["pixels"])
    assert sum(p["visiblePx"] for p in group["members"]["pixels"]) == group["visiblePx"]
    with pytest.raises(Invalid):
        look("uni")
