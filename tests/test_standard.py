"""Standard city workflow, ENU metres. No network access."""

from copy import deepcopy

import pytest

from tests.test_handbook import setup_flow
from tests.test_intent import outline
from tests.test_urban import PLAN, CityModel
from wb.common import Invalid
from wb.creation import CreationFlow
from wb.geometry import validate_mesh
from wb.intent import decide
from wb.library import Library
from wb.model import InvalidReviewReply, review_arguments
from wb.project import Project
from wb.urban import envelope, handbook, plan, quality, vernacular


@pytest.mark.parametrize(
    "text, expected",
    [
        ("精细建造一座城镇", True),
        ("小城，无需精细", False),
        ("一片街区", False),
        ("a high-detail village", True),
        ("no fine detail", False),
    ],
)
def test_detail_default(text, expected):
    assert handbook.wants_detail(text) is expected


def test_generic_activity_and_module_selection():
    topic = outline("district", traits={"activity": "编织"})
    assert decide(topic, "建造一座以编织为主的小镇")["route"] == "urban"
    with pytest.raises(Invalid):
        decide(topic, "仓储中心")
    link = {"from": "一号", "to": "二号", "mode": "sealed"}
    assert decide(outline("site", links=[link]), "密封通道")["special"] == "none"
    modules = outline("site", links=[link], special="habitat", quote="密封舱")
    assert decide(modules, "相连的密封舱")["special"] == "habitat"
    for override in (dict(interior=True), dict(links=[]), dict(network="streets")):
        with pytest.raises(Invalid):
            decide(dict(modules, **override), "相连的密封舱")


def test_assembly_by_choice_and_proximity():
    one = (dict(nearby="shop"), 20, 20, 0)
    two = (dict(nearby="court"), 40, 40, 0)
    assert vernacular.nearby([one, two], 39, 39, [200, 200], 1) == "court"
    assert vernacular.nearby([one, two], 150, 150, [200, 200], 0) is None
    assert vernacular.nearby([one, two], 20, 20, [200, 200], 6) is None
    assert vernacular.nearby([], 20, 20, [200, 200], 0) is None


def test_one_wing_and_repeated_shape():
    row = dict(
        wings=[[50, 50, 60, 60, 80, "gable"]], roof="slate", detail="plain", bays=3
    )
    checked = envelope.validate(dict(variants=[row]), True)[0]
    assert checked["wings"] == [[50, 50, 100, 100, 100, "gable"]]
    a, slots = envelope.build(checked, 2, 0).pack("hall", "compose")
    validate_mesh(a.mesh, len(slots))
    rec = ["step", "grid", "clock", "neon_cyan"]
    assert plan.focus(dict(forms=[rec, rec]), 2, distinct=False) == [rec, rec]
    with pytest.raises(Invalid):
        plan.focus(dict(forms=[rec]), 2, distinct=False)


def test_low_outdoor_buildings():
    p = deepcopy(PLAN)
    p["landmarks"][0].update(name="候车亭", size=[9, 6, 2.5])
    plan.brief(p)
    for size in ([9, 6, 1], [9, 4, 5], [9, 6, 50]):
        p["landmarks"][0]["size"] = size
        with pytest.raises(Invalid, match="候车亭"):
            plan.brief(p)


def test_exact_reuse_keys():
    a = PLAN["landmarks"][0]
    types, owners = plan.prototypes(
        [
            dict(a, index=1),
            dict(a, index=2),
            dict(a, finish="stone"),
            dict(a, zone="south"),
        ]
    )
    assert len(types) == 3 and owners == [0, 0, 1, 2]
    assert types[0] == a


def test_only_ordinary_buildings_share_guides(tmp_path):
    engine = setup_flow(tmp_path)
    book = handbook.Handbook(engine, PLAN, "不需要精细", precise=False)
    book.buildings([dict(name="学区"), dict(name="商业区")])
    assert engine.run.model.drafts == 3 and len(book.types) == 3
    assert book.types["学区常规建筑"] is book.zoning
    name = PLAN["landmarks"][0]["name"]
    assert book.types[name] is not book.zoning
    assert all(
        book.data["sources"][key]["origin"] == "builtin"
        for key in book.types[name]["citations"]
    )


def test_standard_candidate_and_suggestions(tmp_path):
    class Model(CityModel):
        def request(self, role, action, guide, ctx, rec):
            if role == "A":
                p = deepcopy(PLAN)
                p["landmarks"][0].update(count=2, zone="flanks")
                return dict(landmarks=p["landmarks"]) if "initial" in ctx else p
            assert "rounds" not in ctx
            if "buildings" in ctx:
                assert len(ctx["buildings"]) == 1
            result = super().request(role, action, guide, ctx, rec)
            if role == "F":
                result["suggestions"] = ["增加座椅"]
            return result

    project = Project(tmp_path / "WIR", True)
    engine = CreationFlow(project, Library(project), Model(), None)
    engine.execute("城市街区，两侧各一座同款办公楼")
    candidate = project.candidate
    data = candidate.value.data
    vis = data["settings"]["parametric"]["visual"]
    assert not vis["refine"] and len(vis["rounds"]) == 1
    a, b = [o for o in data["objects"] if o["kind"] == "item_landmark"]
    assert a["assetRef"] == b["assetRef"] and a["materialSlots"] == b["materialSlots"]
    assert a["transform"]["translationM"] != b["transform"]["translationM"]
    assert candidate.evidence["suggestions"] == ["增加座椅"] and not engine.run.warnings


def test_suggestions_do_not_mask_failures():
    answer = {"pass": False, "issues": ["缺少通道"], "suggestions": ["增加装饰"]}
    assert review_arguments(dict(action="check", arguments=answer), {}) == answer
    for value in ("不合法", [""], [1], ["太多"] * 4):
        with pytest.raises(InvalidReviewReply):
            review_arguments(dict(answer, suggestions=value), {})


def test_visibility_only():
    v = dict(
        projected=112, visible=0.2, blockers=[dict(id="item_tower_0001", pixels=40)]
    )
    for other in (dict(v, visible=0.98), dict(v, projected=0)):
        assert (
            quality.visibility_adjustment(
                dict(sightlines=[dict(views=[v, other])]), {}, True, False
            )
            is None
        )
    metrics = dict(sightlines=[dict(views=[v, v])])
    assert quality.visibility_adjustment(metrics, {}, True, False) == dict(
        lower=["item_tower_0001"]
    )
