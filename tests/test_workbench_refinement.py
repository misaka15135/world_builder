"""Candidate targeting, retained shape evidence and WIR-C2 integrity after reload."""

from copy import deepcopy

import pytest
from pydantic import ValidationError

from wb.application.changes import describe
from wb.common import Invalid
from wb.composition import alignment, insertion, measured, seating
from wb.creation import CreationFlow
from wb.finish_brief import named_finish
from wb.geometry import _numbers
from wb.http.contracts import Start
from wb.library import Library
from wb.locate import choices, last_row, resolve
from wb.project import Project
from wb.scene import SceneCheck, table

from .test_workbench_experience import CafeDesigner, item, transact


class TargetDesigner(CafeDesigner):
    def request(self, role, action, guide, ctx, rec):
        if role == "A" and "rows" in ctx:
            kind = "整组" if "都" in ctx["intent"] else "item_wood_chair"
            candidates = [
                i
                for i, name, k, _ in ctx["rows"]
                if "木椅" in name and k == kind and "镜子" not in ctx["intent"]
            ]
            return dict(candidates=candidates, reason="按名称与类别定位")
        return super().request(role, action, guide, ctx, rec)


def target_flow(p):
    return CreationFlow(p, Library(p), TargetDesigner(), None)


def test_locate_ambiguous_and_missing_targets(tmp_path):
    p = Project(tmp_path / "cafe", True)
    initial = transact(p, "窗边咖啡厅")
    flow = target_flow(p)
    group = flow.execute("把木椅的椅背都改成墨绿色", source=initial, locate=True)
    assert flow.run.resolved["target"] == "group_wood_chair"
    summary = describe(p.previous.value, p.candidate)
    assert summary["affected"] == 4
    assert summary["lines"] == ["椅背 · 橡木 → 墨绿 × 4"]
    group_data = deepcopy(p.candidate.value.data)

    def select_third(prompt):
        assert prompt["locating"] and len(prompt["matches"]) == 4
        labels = [prompt["options"][k] for k in prompt["matches"]]
        assert len(set(labels)) == 4
        return next(
            k
            for k, v in prompt["matches"].items()
            if v["target"] == "item_wood_chair_0003"
        )

    for choose, words in [
        (None, "只把一把木椅的座面改成米白色"),
        (lambda _: "keep", "把一把木椅的座面改成米白色"),
        (select_third, "给镜子换框"),
    ]:
        flow = target_flow(p)
        flow.run.choose = choose
        flow.execute(words, source=group, locate=True)
        assert flow.run.conclusion["state"] == "unchanged"
        assert p.candidate.id == group and p.candidate.value.data == group_data
        assert p.undo_depth == 1

    flow = target_flow(p)
    flow.run.choose = select_third
    flow.execute("只把一把木椅的座面改成米白色", source=group, locate=True)
    assert p.candidate.recent == ("item_wood_chair_0003",)
    assert describe(p.previous.value, p.candidate)["lines"] == ["座面 · 橡木 → 米白"]
    assert p.undo_depth == 2

    class FollowUp:
        def log(self, event, **payload):
            assert (
                event == "resolved_edit"
                and payload["target"] == self.resolved["target"]
            )

        def ask(self, role, action, guide, ctx):
            return dict(candidates=[ctx["lastEditedRow"]], reason="接续上一把椅子")

    assert (
        resolve(
            FollowUp(), p.candidate.value, "再把它的靠背换成胡桃木", p.candidate
        ).owner
        == "item_wood_chair_0003"
    )
    p.undo_edit(p.candidate.id)
    assert (
        resolve(FollowUp(), p.candidate.value, "把它们都刷成白色", p.candidate).owner
        == "group_wood_chair"
    )
    p.undo_edit(group)
    assert last_row(choices(p.candidate.value, "它"), p.candidate) is None


def test_locate_never_grants_an_arbitrary_write_scope(tmp_path):
    p = Project(tmp_path / "cafe", True)
    source = transact(p, "咖啡馆")
    assert Start(text="改椅背", locate=True, source=source).locate
    for incompatible in [dict(target="x"), dict(component="part1"), dict(study={})]:
        with pytest.raises(ValidationError):
            Start(text="改椅背", locate=True, **incompatible)

    class Illegal:
        def ask(self, role, action, guide, ctx):
            return dict(candidates=selection, reason="定位")

    for selection in [
        [True],
        [-1],
        [0],
        [9999],
        [2, 2],
        [1, 2, 3, 4, 5, 6, 7],
        ["floor_0001"],
    ]:
        with pytest.raises(Invalid, match="定位结果"):
            resolve(Illegal(), p.candidate.value, "改椅背")
    assert p.candidate.id == source and not p.undo_depth


class LivingDesigner(CafeDesigner):
    def request(self, role, action, guide, ctx, rec):
        if role == "A":
            return dict(
                kind="compose",
                name="客厅",
                environment="indoor",
                style="北欧",
                size=[5.2, 4.6, 3],
                aisle=[0, 0, 0],
                problem="",
                items=[
                    item("loveseat", "米白色沙发", 1, [1.7, 0.9, 0.85], "north"),
                    item("coffee_table", "木质茶几", 1, [1.1, 0.6, 0.42], "center"),
                    item("area_rug", "浅灰地毯", 1, [2.4, 1.7, 0.02], "center"),
                ],
            )
        if role == "D":
            return dict(
                zones=dict(
                    loveseat=[50, 84, 0, 0, 1, "south"],
                    coffee_table=[50, 50, 0, 0, 1, "center"],
                    area_rug=[50, 50, 0, 0, 1, "center"],
                )
            )
        if role == "E" and action != "delegate":
            return dict(material="mist" if "area_rug" in str(ctx) else "oak")
        return super().request(role, action, guide, ctx, rec)


def test_sofa_rug_and_table_support_and_real_window(tmp_path):
    p = Project(tmp_path / "lounge", True)
    flow = CreationFlow(p, Library(p), LivingDesigner(), None)
    cid = flow.execute("客厅摆双人沙发，沙发前铺地毯，毯上放茶几")
    p.accept(cid, p.base)
    scene = p.formal()[1]
    facts = measured.facts(scene, scene.data["settings"]["parametric"])
    assert facts["windowSide"] == "west"
    assert facts["glazing"]["framed"] and facts["glazing"]["paneTriangles"] >= 12
    support = facts["tableOnRug"]
    assert support["supportPointM"][2] == pytest.approx(0.02)
    bounds = SceneCheck().run(scene)["bounds"]
    top = bounds[support["rug"]][1][2]
    low, high = bounds[support["table"]]
    assert low[2] == pytest.approx(top)
    assert bounds["item_loveseat_0001"][0][1] - high[1] == pytest.approx(0.39, abs=1e-5)
    for axis in [0, 1]:
        assert (
            bounds[support["rug"]][0][axis]
            < low[axis]
            < high[axis]
            < bounds[support["rug"]][1][axis]
        )


def test_reopened_mesh_is_independent_and_on_disk_bytes_rechecked(tmp_path):
    p = Project(tmp_path / "room", True)
    cid = transact(p, "窗边两张桌子")
    p.accept(cid, p.base)
    asset_id = table(p.value.data["objects"])["item_wood_chair_0001"]["assetRef"]
    asset = p.value.assets[asset_id]
    first = asset.mesh["positions"][0]
    asset.mesh["positions"][0] += 10
    asset.parameters["changed"] = True
    fresh = p.file.read()[1].assets[asset_id]
    assert fresh.mesh["positions"][0] == first
    assert "changed" not in fresh.parameters
    assert p.file.current() == p.base
    path = p.file.root / fresh.record()["path"]
    path.write_bytes(b"!" + fresh.data[1:])
    for check in [p.file.current, p.file.read, lambda: Project(p.file.root)]:
        with pytest.raises(Invalid, match="资源缺失或损坏"):
            check()


def test_whole_removal_cannot_be_triggered_by_removing_a_backrest(tmp_path):
    p = Project(tmp_path / "room", True)
    cid = transact(p, "窗边两张桌子")
    flow = target_flow(p)
    assert (
        flow.execute(
            "把这把木椅的靠背去掉，座面和椅腿不动", "item_wood_chair_0001", source=cid
        )
        is None
    )
    assert p.candidate.id == cid and not p.undo_depth
    assert not flow.run.calls and "保留完整" in flow.run.conclusion["message"]


class AdditionalDesigner(TargetDesigner):
    def request(self, role, action, guide, ctx, rec):
        if role == "A" and "rows" in ctx:
            return dict(
                candidates=[i for i, _, kind, _ in ctx["rows"] if kind == "新增物件"],
                reason="新增单件",
            )
        if role == "A" and "catalog" in ctx:
            near = "item_espresso_counter_0001" if "吧台" in ctx["intent"] else ""
            size = [42, 32, 12] if "巨型" in ctx["intent"] else []
            return dict(
                tool="floor_lamp",
                sizeM=size,
                material="brass",
                near=near,
                side="east",
                region="free" if near else "window",
                face="auto",
                gapM=0.32,
                problem="",
            )
        return super().request(role, action, guide, ctx, rec)


@pytest.mark.parametrize("where", ["窗边", "吧台东侧"])
def test_new_standing_furniture_preserves_layout_and_supports_follow_ups(
    tmp_path, where
):
    p = Project(tmp_path / "shop", True)
    cid = transact(p, "咖啡厅")
    before = deepcopy(p.candidate.value.data)
    confirmations = []

    def confirm(plan):
        confirmations.append(plan)
        return True

    flow = CreationFlow(p, Library(p), AdditionalDesigner(), None, confirm)
    new = flow.execute(
        f"在{where}加一盏黄铜落地灯，留三十二厘米", source=cid, locate=True
    )
    value = p.candidate.value
    info = describe(p.previous.value, p.candidate)
    assert info["affected"] == 1 and info["lines"] == ["新增 落地灯"]
    lamp = info["focus"]
    assert lamp and lamp in p.candidate.recent
    rows = choices(value, "再把它的灯罩换成米白色")
    assert rows[last_row(rows, p.candidate) - 1].owner == lamp
    assert len(confirmations) == 1 and confirmations[0]["after"]["add"] == "落地灯"
    assert value.data["settings"]["parametric"] == before["settings"]["parametric"]
    assert value.data["constraints"] == before["constraints"]
    assert value.data["objects"][:-2] == before["objects"]
    bounds = SceneCheck().run(value)["bounds"]
    edge = bounds["item_espresso_counter_0001"][1][0] if where != "窗边" else 0
    assert bounds[lamp][0][0] - edge == pytest.approx(0.32, abs=1e-6)
    changed = deepcopy(value)
    changed.data["objects"][3]["name"] = "错误"
    with pytest.raises(Invalid, match="确认范围"):
        changed.diff(before, value.data["rootId"])
    p.accept(new, p.base)
    fresh = Project(p.file.root)
    duplicate = transact(fresh, "再加一盏相同的落地灯，放在这盏旁边", lamp)
    assert len(fresh.candidate.recent) == 1 and fresh.candidate.recent[0] != lamp
    fresh.accept(duplicate, fresh.base)
    removed = transact(fresh, "把这盏灯去掉", lamp)
    assert fresh.candidate.recent == (lamp,)
    assert last_row(choices(fresh.candidate.value, "它"), fresh.candidate) is None
    fresh.accept(removed, fresh.base)
    assert lamp not in table(fresh.formal()[1].data["objects"])


def test_insertion_keeps_source_for_no_space_and_unrelated_requests(tmp_path):
    p = Project(tmp_path / "shop", True)
    cid = transact(p, "咖啡厅")
    value = p.candidate.value
    for words in ("不要新增灯具", "只改桌面颜色", "请移除这两把椅子", "不要再放一件了"):
        assert not insertion.eligible(value.data, words)
    flow = CreationFlow(
        p,
        Library(p),
        AdditionalDesigner(),
        None,
        lambda _: pytest.fail("不应确认越界物件"),
    )
    assert flow.execute("在窗边增加一盏巨型落地灯", source=cid, locate=True) is None
    assert "超过" in flow.run.conclusion["message"] and p.candidate.id == cid
    assert p.candidate.value is value and not p.undo_depth


@pytest.mark.parametrize(
    "bad",
    [True, False, None, "0", float("inf"), float("nan"), -1e6 - 1, 1e6 + 1, 10**400],
)
def test_numeric_buffers_enforce_mesh1_limits(bad):
    with pytest.raises(Invalid):
        _numbers([0, bad, 1])


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("浅橡木床头柜", "light_oak"),
        ("黑色大理石茶几", "black_marble"),
        ("深色胡桃木书架", "dark_walnut"),
        ("浅灰色地毯", "mist"),
        ("米白色沙发", "ivory"),
        ("木桌配黄铜脚", None),
        ("胡桃木和橡木工作台", None),
        ("不要黄铜灯罩", None),
        ("砖墙边的木桌", None),
    ],
)
def test_material_adjectives_in_confirmed_names(name, expected):
    assert named_finish(name) == expected


def test_bedside_pair_uses_wall_normal_and_clearance_or_keeps_whole_set():
    plan = dict(environment="indoor", size=[6, 5, 3], aisle=[1.2, 1.4, 2.2])
    specs = {
        "b": item("double_bed", "床头靠北墙", 1, [2.12, 2.18, 1.1], "north"),
        "n": item("nightstand", "床头两侧各一个床头柜", 2, [0.5, 0.42, 0.55], "north"),
        "w": item("wardrobe", "西墙边的衣柜", 1, [1.8, 0.6, 2.2], "west"),
    }
    original = {
        "b": [[3, 3.8, 0, 0]],
        "n": [[1, 4, 0, 0], [5, 4, 0, 0]],
        "w": [[1, 2, 0, 0]],
    }
    poses = deepcopy(original)
    assert all(r["fitted"] for r in alignment.align(plan, specs, poses, "east"))
    rect = seating.box(specs["b"], poses["b"][0])
    left, right = [seating.box(specs["n"], row) for row in poses["n"]]
    assert rect[4] == left[4] == right[4] == pytest.approx(4.955)
    assert rect[0] - left[3] == pytest.approx(0.06)
    assert right[0] - rect[3] == pytest.approx(0.06)
    assert seating.box(specs["w"], poses["w"][0])[0] == pytest.approx(0.045)
    specs["o"] = item("stool", "凳子", 1, [0.3, 0.3, 0.5])
    original["o"] = [[1.65, 4.75, 0, 0]]
    blocked = deepcopy(original)
    assert not alignment.align(plan, specs, blocked, "east")[0]["fitted"]
    assert blocked["n"] == original["n"] and blocked["b"] == original["b"]
    specs["b"]["name"] = "不要靠北墙"
    assert all(
        "b" not in r["items"] for r in alignment.align(plan, specs, blocked, "east")
    )
