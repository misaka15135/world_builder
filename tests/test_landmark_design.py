"""Landmark-1. Offline rejected drafts, geometry and reproducible WIR-C2 layouts."""

import numpy as np
import pytest

from tests.test_architecture import BASE
from tests.test_landmark_district import LIBRARY, SHOP, DistrictModel
from wb import components, interiors, landmark
from wb.component_edit import preflight
from wb.composition.flow import propose
from wb.scene import candidate_pairs
from wb.tasks import Scheduler


class BareFloor(DistrictModel):
    """A scale error at building level, then an implausibly bare draft on each floor."""

    def request(self, role, action, guide, ctx, rec):
        if role == "E" and "landmark" in ctx and "building" in ctx:
            if "precedents" in ctx:
                assert ctx["levels"] == ctx["landmark"]["levels"]
                return dict(
                    purpose=ctx["landmark"]["use"],
                    study=dict(
                        sources=[],
                        decision="用公共通道联系独立区域，主要设施优先",
                        technology="modern",
                    ),
                    floors=[
                        dict(name="普通前厅" + chr(65 + i), theme="hall")
                        for i in range(ctx["levels"])
                    ],
                )
            return dict(
                BASE,
                levels=2,
                roof="parapet",
                bays=3,
                sides=3,
                floor="limestone",
                roofColor="stone",
            )
        if role == "E" and "assigned" in ctx:
            level = int(next(iter(ctx["assigned"])))
            assert ctx["floorProgram"] and ctx["measuredExample"]
            return dict(
                floors=[
                    dict(
                        level=level,
                        north=[["前厅", 5, "oak", "paired", ["desk"], [1], "wide"]],
                        south=[],
                    )
                ]
            )
        return super().request(role, action, guide, ctx, rec)


def construction(text):
    ref = landmark.brief(text)
    run = Scheduler(BareFloor(ref["use"]), {})
    task = run.delegate(None, ref["use"], ["hall"], "site")
    item = dict(id="hall", name=ref["use"], size=ref["sizeM"], landmark=ref)
    plan = dict(
        BASE,
        levels=ref["levels"],
        roof="flat",
        rooms=["hall"] * ref["levels"],
        bays=9,
        sides=8,
    )
    p = interiors.programme(run, propose, task, text, item, plan, ref["pitchM"])
    rooms = interiors.layout(run, propose, task, "hall", text, item, plan, p)
    recipe = dict(
        plan=plan,
        sizeM=item["size"],
        clearanceM=0.05,
        subdivision=rooms,
        landmarkFacade=ref["facade"],
    )
    return components.restore(recipe)


def test_landmark_binds_only_to_confirmed_owner():
    text = "在640×480米的街区里建一座大型商场，周围布置住宅和沿街小店。" + SHOP
    hint = landmark.brief(text)
    assert hint["sizeM"] == [94, 72, 22.28] and hint["grossM2"] == 27072
    assert [f["name"] for f in hint["floors"]] == [
        "奢侈品、超市",
        "服装",
        "餐厅",
        "电影院、台球厅",
    ]
    assert list(landmark.select(text, ["滨河住宅", "中心商场", "街边小店"])) == [1]
    assert not landmark.select(text, ["住宅"])
    assert not landmark.select(text, ["公共图书馆"])
    assert not landmark.brief("设计一个小型两层书店，一层收银、二层阅读")
    assert not landmark.brief("在小镇建一座微缩商场")
    assert not landmark.brief("大型博物馆只做外观")["interior"]


def test_standalone_landmark_reserve_and_fixed_envelope():
    p = dict(
        environment="outdoor",
        items=[
            dict(
                id="owner",
                name="商场",
                count=1,
                features=dict(building=1),
                size=[12, 9, 8],
            )
        ],
    )
    assert landmark.reserve(p, SHOP)
    assert p["items"][0]["size"] == [94, 72, 22.28]
    smaller = SHOP + "，建筑尺寸60×45×24米"
    assert landmark.reserve(p, smaller)
    assert p["items"][0]["size"] == [60, 45, 24]
    assert not landmark.reserve(dict(p, fixedSite=True), SHOP)


def test_forced_overflow_preserves_uses_and_real_circulation():
    c = construction(SHOP)
    preflight(c)
    assert c.counts["flights"] == 6
    assert len(c.cells) <= c.cell_limit and len(c.cells) > 10000
    actual = interiors.audit(c)
    for key, required in zip(
        actual,
        [
            {"retailAisle", "boutiqueDisplay"},
            {"garmentRail"},
            {"boothDining", "foodCounter"},
            {"billiardTable", "cinemaScreen", "audienceBank"},
        ],
        strict=True,
    ):
        assert required <= actual[key]["groups"].keys()
        assert all(not z["missing"] for z in actual[key]["spaces"])
        rooms = c.subdivision[key]
        gap = min(r["boundsM"][1] for r in rooms if not r["northDoor"]) - max(
            r["boundsM"][3] for r in rooms if r["northDoor"]
        )
        assert gap >= 4.2
        assert all(
            abs(x) < c.size[0] / 2 - 3.5 for r in rooms for x in r["boundsM"][::2]
        )
    storefronts = [r for r in c.subdivision["level1"] if r["northDoor"]]
    assert len(storefronts) > 2
    assert all(r["boundsM"][2] <= -2 or r["boundsM"][0] >= 2 for r in storefronts)
    assert any(r.get("sharedAisle") for r in c.subdivision["level1"])
    assert "cinemaScreen" not in actual["level1"]["groups"]
    assert "retailAisle" not in actual["level3"]["groups"]


@pytest.mark.parametrize(
    "text,expected",
    [
        (LIBRARY, ["reading", "archive", "proscenium"]),
        (
            "在河岸设计一座大型会展中心，一层是展览，二层是研讨，三层是实验室和制作工坊",
            ["displayCase", "meeting", "lab"],
        ),
        (
            "建一个大型文化场馆，首层咖啡，2F办公，3层健身和交流",
            ["coffeeBar", "desk", "fitness"],
        ),
    ],
)
def test_each_public_floor_matches_its_activity(text, expected):
    c = construction(text)
    preflight(c)
    actual = interiors.audit(c)
    assert [
        key in r["groups"] for key, r in zip(expected, actual.values(), strict=True)
    ] == [True] * 3


def test_agent_can_budget_a_novel_public_use_without_a_profile():
    text = "大型星图档案中心，一层星盘校对，二层星图编绘"
    first = landmark.brief(text)

    def estimate(run, role, action, guide, ctx, check, **kwargs):
        return check(
            dict(
                aspect=1.7,
                facade="civic",
                floors=[
                    dict(
                        name="校对",
                        zones=[dict(name="星盘校对", areaM2=3200, kit="workbench")],
                    ),
                    dict(
                        name="编绘",
                        zones=[dict(name="星图编绘", areaM2=1600, kit="reading")],
                    ),
                ],
            )
        )

    class Model:
        landmark_design = True

    actual = landmark.advise(Scheduler(Model(), {}), estimate, text)
    assert actual["grossM2"] > first["grossM2"]
    assert actual["floors"][0]["activities"][0]["kit"] == "workbench"
    assert actual["floors"][1]["quote"] == "星图编绘"


def test_large_sweep_matches_pairwise_overlap_at_touching_boundaries():
    rng = np.random.default_rng(101)
    low = rng.uniform(-10, 10, (2111, 3))
    low[:4] = [[0, 0, 0], [1, 0, 0], [1 - 0.00000001, 0, 0], [0.99, 0, 0]]
    high = low + 1
    bounds = {i: (a, b) for i, (a, b) in enumerate(zip(low, high))}
    expected = []
    for i in range(len(low)):
        overlap = np.minimum(high[i], high[i + 1 :]) - np.maximum(low[i], low[i + 1 :])
        expected.extend(
            (i, int(j + i + 1)) for j in np.flatnonzero(np.all(overlap > 1e-7, axis=1))
        )
    assert list(candidate_pairs(bounds)) == expected


def test_floor_revision_keeps_other_uses_and_measured_area():
    source = landmark.brief(SHOP)
    assert landmark.revise(source, "继续展开内部", "购物中心") == source
    updated = landmark.revise(source, "二层改为阅读和自习", "购物中心")
    assert updated["sizeM"] == source["sizeM"]
    assert updated["floors"][1]["activities"][0]["kit"] == "reading"
    assert source["floors"][1]["activities"][0]["kit"] == "garmentRail"
    assert updated["floors"][2:] == source["floors"][2:]
    hall = landmark.brief("大型火车站，一层候车，二层是酒店")
    assert hall["use"] == "公共交通建筑"
    fixed = landmark.brief("大型图书馆总建筑面积5800平方米，一层展览，二层档案")
    assert fixed["grossM2"] == pytest.approx(5800, abs=1.0)
    assert not landmark.brief("街区总面积5万平方米，建大型图书馆").get("specifiedArea")


def test_explicit_repeat_and_open_named_department():
    from wb import landmark_layout, venue_layout

    ref = landmark.brief("大型购物中心，一层超市，二层服装，三层服装")
    study = dict(
        landmark=ref,
        technology="modern",
        spaces=[dict(name="服装", level=3, separate=False, quote="三层服装")],
    )
    assert interiors.repeated_use(study, 3)
    assert not interiors.repeated_use(study, 2)
    bounds = interiors.space(ref["sizeM"], "east", 3, landmark=True)
    profile = landmark_layout.profile(study, "", ref["floors"], 3)
    spec = landmark_layout.reference(
        profile, bounds, venue_layout.budget(bounds, 3, study, 3.4), 3
    )
    rows = spec["north"] + spec["south"]
    assert sum(row[0] == "服装" for row in rows) == 1
    assert sum("garmentRail" in row[4] for row in rows) >= 3


def test_real_request_preserves_streets_even_if_intent_returns_only_the_host():
    from wb import intent

    class Model:
        district_programs = street_blocks = True
        model = "test"

    def one_building(run, role, action, guide, ctx, check, **kwargs):
        return check(
            dict(
                scope="object",
                interior=True,
                network="optional",
                partition="一层是奢侈品",
                special="none",
                quote="",
                links=[],
            )
        )

    run = Scheduler(Model(), {})
    assert intent.classify(run, SHOP, one_building) == "urban"
    assert run.intent["scope"] == "district"
    assert run.intent["interior"] and run.intent["network"] == "streets"
    assert not landmark.needs_neighborhood(SHOP + "只做单体，不要周边道路")
    assert not landmark.needs_neighborhood("设计一间朝向街道的咖啡店")
    assert "扶梯" not in landmark.scope_text("中庭、扶梯和垂直交通", SHOP)


def test_explicit_qualifiers_preserved_in_measured_layout():
    from wb import landmark_layout

    ref = landmark.brief(LIBRARY)
    study = dict(
        landmark=ref,
        technology="modern",
        districtRooms=["借还", "儿童阅览", "藏书", "自习", "报告厅"],
    )
    profile = landmark_layout.profile(study, LIBRARY, ref["floors"], 1)
    assert [a["name"] for a in profile["activities"]] == ["借还", "儿童阅览"]


def test_room_trials_select_representative_uses_without_a_trial_for_every_bay():
    from types import SimpleNamespace

    from wb.storey_studio import focus_rooms

    floors = {
        f"level{i}": [
            dict(
                id=f"level{i}/room{j}",
                name="阅览" if j == 2 else "普通区域",
                boundsM=[0, 0, 25, 18],
                fixture="reading",
                quantities=[8],
            )
            for j in range(10)
        ]
        for i in range(1, 5)
    }
    c = SimpleNamespace(subdivision=floors, landmark_facade="frame")
    assert focus_rooms(c, "图书馆阅读和阅览") == [
        f"level{i}/room2" for i in range(1, 5)
    ]
    c.landmark_facade = None
    assert len(focus_rooms(c, "")) == 40
