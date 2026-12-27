"""Offline whole-building edits in temporary WIR-C2 projects. Local ENU metres."""

from copy import deepcopy

import pytest

from tests.test_architecture import BASE
from tests.test_landmark_design import BareFloor
from wb import architecture, components, landmark, landmark_section, landmark_skin
from wb.creation import CreationFlow
from wb.geometry import BlenderBuilder, detect
from wb.library import Library
from wb.parametric.kit import World
from wb.project import Project
from wb.scene import table
from wb.section_proof import section_proof


class RetrofitModel(BareFloor):
    def request(self, role, action, guide, ctx, rec):
        if role == "A" and "changeExterior" in ctx:
            return dict(purpose="公共图书馆", facade="", elevation="")
        if role == "E" and "approved" in ctx:
            return ctx["approved"].copy()
        if role == "F":
            return {"pass": True, "issues": []}
        return super().request(role, action, guide, ctx, rec)


def test_legacy_section_revisions_do_not_replace_the_roof_reference():
    brief = landmark.brief("大型图书馆，一层阅览，二层藏书")
    plan = dict(BASE, roof="flat", rooms=["hall", "library"])
    recipe = dict(plan=plan, sizeM=[64, 52, 9.88], landmarkFacade="frame")

    def revise(text):
        return landmark_section.revised(brief, recipe, plan, 4.8, text)

    assert revise("重新布置整栋图书馆内部") is None
    installed = revise("设置中央共享中庭和自动扶梯")
    assert installed["circulation"] == "escalators"
    assert installed["roofSource"] is None
    recipe["landmarkMassing"] = installed
    assert revise("把阅览区移到二层") == installed
    without_motor = revise("移除自动扶梯，保留中庭")
    assert without_motor["circulation"] == "atrium"
    assert without_motor["courtM"] == installed["courtM"]
    assert without_motor["roofSource"] is None
    assert installed["circulation"] == "escalators"
    recipe["landmarkMassing"] = without_motor
    assert revise("取消中庭，恢复完整楼板") is None


def existing_project(path, builder, legacy):
    """Two owners reference a single real mesh. Only one may be rebuilt."""
    program = landmark.brief("大型图书馆，一层阅览，二层藏书")
    facade = program["facade"]
    light = landmark_skin.daylight_plan(program, 2)
    size = [64, 52, 9.88 if legacy else 13.48]
    program.update(sizeM=size, interior=legacy, grossM2=6656)
    plan = dict(
        BASE,
        levels=2,
        bays=7,
        sides=6,
        roof="flat",
        rooms=["empty", "empty"] if legacy else [],
    )
    recipe = dict(
        version=architecture.VERSION,
        plan=plan,
        sizeM=size,
        landmark=program,
        strategy=dict(
            importance="landmark", facade="plain", elevation="fins", delegate=[]
        ),
        landmarkFacade=facade,
        clearanceM=0.05 if legacy else 0,
        subdivision={},
        overrides={},
        componentVersion=components.VERSION,
    )
    if not legacy:
        recipe["landmarkDaylight"] = light
        mass = landmark_skin.massing(size, 2, facade, light, strategy="cascade")
        recipe["landmarkMassing"] = dict(mass, extraRoofM=3.6)
    c = components.restore(recipe)
    asset, slots, recipe["evidence"] = architecture.realize(c, builder, lambda: True)
    asset = components.attach(c, asset)
    world = World("双馆区", [152, 64, 20], "既有地标")
    world.define("hall", None)
    world.ready["hall"] = (asset, slots)
    target, neighbor = [
        world.put("hall", [x, 32, 0], "world", name="公共图书馆", kind="item_landmark")
        for x in (38, 114)
    ]
    value = world.scene()
    for key in (target, neighbor):
        table(value.data["objects"])[key]["geometry"]["architecture"] = deepcopy(recipe)
    p = Project(path, True)
    cid = p.offer(p.base, value)
    p.accept(cid, p.base)
    return Project(path), target, neighbor


@pytest.mark.skipif(not detect(), reason="Local Blender unavailable")
@pytest.mark.parametrize(
    "legacy,request_text,circulation",
    [
        (
            True,
            "保留外立面和原有用途，给整栋图书馆加上共享中庭和自动扶梯",
            "escalators",
        ),
        (False, "保留原外观，设计整栋图书馆内部，一层阅览，二层藏书", "atrium"),
    ],
)
def test_selection_retrofit_maintains_approved_exterior(
    tmp_path, legacy, request_text, circulation
):
    builder = BlenderBuilder(detect())
    path = tmp_path / "WIR"
    p, target, neighbor = existing_project(path, builder, legacy)
    old = table(p.value.data["objects"])
    original = old[target]
    prior = original["geometry"]["architecture"]
    old_asset = p.value.assets[original["assetRef"]]
    assert old[neighbor]["assetRef"] == original["assetRef"]
    confirmations = []
    flow = CreationFlow(
        p,
        Library(p),
        RetrofitModel("图书馆"),
        builder,
        confirm=lambda v: confirmations.append(v) or True,
    )
    cid = flow.execute(request_text, target)
    assert cid and p.candidate.changes == [target]
    assert confirmations[0]["target"] == target
    assert table(p.value.data["objects"])[target] == original
    p.accept(cid, p.base)
    saved = Project(path).value
    final = table(saved.data["objects"])
    changed = final[target]
    recipe = changed["geometry"]["architecture"]
    mass = recipe["landmarkMassing"]
    assert final[neighbor] == old[neighbor]
    assert changed["transform"] == original["transform"]
    assert changed["assetRef"] != original["assetRef"]
    assert recipe["sizeM"] == prior["sizeM"]
    assert mass["circulation"] == circulation
    assert mass["roofSource"] == prior.get("landmarkMassing")
    if legacy:
        assert mass["strategy"] == "straight"
        assert mass["insetsM"] == [[0, 0], [0, 0]]
        assert "landmarkDaylight" not in recipe
        assert confirmations[0]["after"]["courtM"] == mass["courtM"]
    else:
        assert mass["insetsM"] == prior["landmarkMassing"]["insetsM"]
        assert mass["extraRoofM"] == 3.6
        assert mass["strategy"] == "cascade"
    before = architecture.split_layers(old_asset.mesh)
    after = architecture.split_layers(saved.assets[changed["assetRef"]].mesh)
    for layer in ("shell", "roof"):
        assert before[layer] == after[layer]
    assert {"level1", "level2"} <= after.keys()
    facts = section_proof(saved, changed)
    levels = [
        dict(zip(facts["columns"], v, strict=True)) for v in facts["levels"].values()
    ]
    assert [levels[1]["voidX"], levels[1]["voidY"]] == mass["courtM"]
    assert levels[1]["guardM"] > 0
    assert levels[0]["toNext"] == (2 if legacy else 0)
    assert levels[1]["inS"] == pytest.approx(
        mass["insetsM"][1][0] - mass["insetsM"][0][0], abs=0.01
    )
    assert recipe["evidence"]["blocked"] == recipe["evidence"]["overlaps"] == 0
    assert recipe["evidence"]["counts"]["flights"] == 2
