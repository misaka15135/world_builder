"""Architecture-Guide-1 and Envelope-1 regression. No network or secrets."""

from types import SimpleNamespace

import numpy as np
import pytest

from wb.common import Invalid
from wb.creation import CreationFlow
from wb.geometry import validate_mesh
from wb.library import Library
from wb.project import Project
from wb.scene import solids
from wb.urban import envelope, handbook


class Model:
    ready = True
    model = "fixture"

    def __init__(self):
        self.drafts = 0

    def request(self, role, action, guide, ctx, rec):
        if action == "draft_skill":
            self.drafts += 1
            assert "禁止传递" not in str(ctx)
            return dict(
                rules=["入口朝向院子", "外墙采用砂岩"],
                avoid=["玻璃幕墙"],
                citations=[c["id"] for c in ctx["evidence"][-2:]],
            )
        if role == "E":
            return dict(heightM=[6, 12], plot=0.92)
        return dict(terms=["风塔"], pages=["Adobe"])


def setup_flow(tmp_path):
    project = Project(tmp_path / "guide", True)
    lib = Library(project)
    lib.source("私有资料", "风塔 禁止传递")
    return CreationFlow(project, lib, Model(), None, web=True)


def test_guides(tmp_path):
    flow = setup_flow(tmp_path)
    p = dict(
        style="风塔",
        landmarks=[dict(type="building", name="藏书馆")],
        size=[220, 240, 40],
    )
    ds = [
        dict(name=name, center=[x, 40], heightM=[5, 20], plot=1)
        for x, name in [(25, "西"), (75, "东")]
    ]
    first = handbook.Handbook(flow, p, "精细风塔")
    assert not first.sources and not flow.web.started
    assert all(i["basis"] == "inferred" for i in first.data["guides"].values())
    flow.lib.source("营造法", "风塔用砂岩，院子朝南", True)
    book = handbook.Handbook(flow, p, "精细风塔")
    rows = book.districts(ds, {})
    assert all(row["plot"] == 0.92 for row in rows)
    assert (
        all(t.state == "done" for t in flow.run.tasks.values())
        and len(flow.run.tasks) == 3
    )
    book.buildings(rows)
    assert len(book.data["guides"]) == 5 and len(book.types) == 3
    assert len(book.sources) == 1
    value = SimpleNamespace(
        data=dict(
            settings=dict(parametric=dict(handbook=book.data), layoutRef="reference")
        )
    )
    flow.run.warnings.append("未通过")
    handbook.remember(flow, value)
    assert not flow.lib.data.get("architectureGuides")
    flow.run.warnings.clear()
    handbook.remember(flow, value)
    replay = CreationFlow(flow.project, Library(flow.project), Model(), None)
    cached = handbook.Handbook(replay, p, "精细风塔")
    cached.buildings(ds)
    assert replay.run.model.drafts == 0 and cached.types == book.types
    replay.lib.source("营造法", "风塔用砂岩，院子朝南", False)
    assert not handbook.Handbook(replay, p, "精细风塔").sources
    assert replay.run.model.drafts == 2


def test_retrieval_authorization(tmp_path):
    flow = setup_flow(tmp_path)
    seen = []

    def read(url):
        seen.append(url)
        return (
            url,
            "Public",
            ["A stone facade with wood beams and an internal courtyard. " * 4],
        )

    flow.web.read = read
    assert not handbook.retrieve(flow, ["风塔"], ["Adobe"]) and not seen
    flow.lib.data["web"] = True
    rows = handbook.retrieve(flow, ["风塔"], ["Adobe"])
    assert len(rows) == 1 and seen == ["https://en.wikipedia.org/wiki/Adobe"]
    assert not handbook.retrieve(flow, ["风塔"], ["Adobe"])
    with pytest.raises(Invalid):
        handbook.questions(dict(terms=["例子"], pages=["https://example.com/"]))
    with pytest.raises(Invalid):
        handbook.validate(
            dict(rules=["木构", "砖墙"], avoid=["金属"], citations=["fake"]), {}
        )


@pytest.mark.parametrize("roof", ["hip", "gable", "flat", "spire", "dome"])
def test_wing_mesh(roof):
    r = dict(
        wings=[[50, 90, 88, 64, 90, roof], [49, 16, 36, 28, 65, "gable"]],
        roof="clay",
        detail="arcade",
        bays=3,
    )
    checked = envelope.validate(dict(variants=[r]), True)[0]
    for mirror in (0, 1):
        a, c = envelope.build(checked, 3, mirror).pack("test", "compose")
        xyz = validate_mesh(a.mesh, len(c))
        solids(a.mesh, xyz)
        assert (
            np.max(abs(xyz[:, :2])) <= 0.5
            and xyz[:, 2].max() == 1
            and xyz[:, 2].min() == 0
        )
    with pytest.raises(Invalid):
        envelope.validate(dict(variants=[dict(r, bays=700)]), False)


def test_compose_region_repair(tmp_path):
    from wb.composition import guidance
    from wb.composition.flow import propose

    class Zoning(Model):
        architecture_guides = True

        def request(self, role, action, guide, ctx, rec):
            if role == "E":
                if "goal" in ctx:
                    return {"advice":"按本区原型编号修复"}
                if ctx["region"] == "east":
                    return {"zones": {}}
                return dict(zones={"a": [16, 50, 0, 0, 1, "south"]})
            if "colors" in ctx:
                return dict(roofColor="#485865", wall="ivory")
            return super().request(role, action, guide, ctx, rec)

    project = Project(tmp_path / "site", True)
    flow = CreationFlow(project, Library(project), Zoning(), None)
    p = dict(style="山寺", environment="outdoor", size=[80, 60, 18], aisle=[0, 0, 0])
    specs = {
        k: dict(
            id=k,
            name=k,
            detail="讲堂",
            region=r,
            features={"building": 1},
            count=1,
            size=[9, 8, 7],
            mount="floor",
        )
        for k, r in [("a", "west"), ("b", "east")]
    }
    book = guidance.prepare(flow, p, "精细山寺", specs)
    assert book.data["sharedMaterials"]["roofColor"] == "slate"
    rows = guidance.districts(book, p, {}, specs, propose)
    assert rows["a"][0] == 16 and rows["b"][0] == 50
    assert len(flow.run.tasks) == 3 and all(
        t.state == "done" for t in flow.run.tasks.values()
    )
    many = {str(i): specs["a"] for i in range(12)}
    groups = guidance.jobs(many, True)
    assert len(groups) == 5 and max(len(g["ids"]) for g in groups) == 3


def test_regional_revision_isolated():
    from copy import deepcopy

    from wb.tasks import Scheduler
    from wb.urban import quality

    style = dict(
        masses=["slab", "step"],
        skins=["grid", "braces"],
        crowns=["gable", "spire"],
        walls=["clay", "stone"],
        glow=["warm_window", "neon_gold"],
        pitchM=3.4,
        signRate=0,
    )
    base = dict(
        wings=[[50, 55, 90, 70, 100, "hip"], [35, 16, 32, 28, 40, "flat"]],
        detail="plain",
        roof="slate",
        bays=2,
    )

    class ModelQ(Model):
        def request(self, role, action, guide, ctx, rec):
            if "skills" in ctx:
                result = deepcopy(base)
                result["wings"][0][-1] = "windcatcher"
                return dict(variants=[result])
            return style

    source = dict(
        styles=[style, style],
        envelopes=[[base], [base]],
        districts=[dict(name="西", center=[15, 50]), dict(name="东", center=[85, 50])],
    )
    before = deepcopy(source)
    run = Scheduler(ModelQ(), {})
    root = run.delegate(None, "test", ["world"], "layout")
    result = quality.coordinate(
        run,
        root,
        source,
        "风塔",
        dict(
            orders=[dict(agent="E", zone="east")], priority="屋顶", revision="增强风塔"
        ),
        {},
        1,
        None,
    )
    assert source == before and result["envelopes"][0] == before["envelopes"][0]
    assert result["envelopes"][1][0]["wings"][0][-1] == "windcatcher"
    a, c = envelope.build(result["envelopes"][1][0], 3, False).pack("check")
    solids(a.mesh, validate_mesh(a.mesh, len(c)))


def test_dense_budget_and_flat_temple():
    from wb.composition.upland import applies

    assert not applies(
        dict(environment="outdoor", size=[60, 50, 30], aisle=[0, 0, 0], landscape=True),
        "山寺庭院，平地",
    )
    recipe = dict(
        wings=[
            [x, y, 22, 32, 100, "windcatcher"]
            for x in (15, 38, 61, 84)
            for y in (25, 75)
        ],
        detail="arcade",
        roof="slate",
        bays=5,
    )

    def triangles(mesh):
        return sum(len(f) for blocks in mesh.blocks.values() for _, f, _ in blocks)

    full = triangles(envelope.build(recipe, 4, False))
    reduced = triangles(envelope.budgeted(recipe, 4, False, 2200000 // 400))
    assert full > reduced and reduced * 400 < 2200000
