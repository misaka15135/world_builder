"""GameMap-1 programme regression on WIR geometry, right handed ENU metres."""

from copy import deepcopy

import pytest

from wb.common import Invalid
from wb.game_map import VERSION, eligible, plan, plaza, precinct, program
from wb.game_map.fabric import Districts
from wb.game_map.streetscape import kinds_for
from wb.scene import SceneCheck


def brief():
    return dict(
        kind="gameMap",
        theme="custom",
        layout="blocks",
        name="岭岸港",
        size=[380, 390],
        density="balanced",
        time="day",
        viaduct=False,
        style="石材和木构",
        water="river",
        districts=[
            dict(role=f"zone{i}", name=t, purpose=t, siting=s)
            for i, (t, s) in enumerate(
                [
                    ("郊外井台集市", "southwest"),
                    ("河岸喷泉广场", "water"),
                    ("山岭城塞", "center"),
                ],
                1,
            )
        ],
    )


def test_free_language_route_preserves_non_map_requests():
    assert eligible("从村镇的麦田走到山腰的修道院")
    assert eligible("大型中欧城镇，从郊区一直到中央的大型城堡")
    assert not eligible("在城镇里做一座城堡")
    assert not eligible("一幅从古城郊外到宫殿的海报")
    assert not eligible("从城镇的城门到修道院内部")


def test_era_applies_to_district_vocabulary_and_climate():
    p = program.infer(
        plan.proposal(brief()), "中世纪，山顶的城塞有两重院落，不要现代塔楼。"
    )
    assert p["setting"] == "preindustrial"
    assert p["compound"] == dict(role="zone3", style="fortified", courts=2, high=True)
    assert set(
        kinds_for(p, {k: k for k in ("guildHouse", "tower", "truck", "neonLamp")})
    ) == {"guildHouse"}
    p = brief()
    p["setting"] = "mixed"
    assert (
        program.infer(p, "当代新城与中世纪古城混搭，保留历史肌理。")["setting"]
        == "mixed"
    )
    assert "compound" not in program.infer(brief(), "没有城堡，只有坡地")
    with pytest.raises(Invalid):
        plan.check_plan(
            dict(p, compound=dict(role="zone8", style="fortified", high=True, courts=1))
        )


def test_no_extra_district_or_road_for_built_in_wings():
    p = brief()
    p["compound"] = dict(role="zone3", style="campus", courts=1, high=False)
    p["districts"].extend(
        [
            dict(name=n, purpose=n, role=f"zone{i}", siting=s)
            for i, (n, s) in enumerate(
                [("西研究翼楼", "west"), ("东研究翼楼", "east")], 4
            )
        ]
    )
    proposal = program.infer(plan.proposal(p), "当代实验楼及其东西翼楼")
    assert len(proposal["districts"]) == 3
    assert plan.check_plan(proposal)["compound"]["role"] == "zone3"


def town():
    p = program.infer(plan.proposal(brief()), "中世纪山顶的城塞和两重庭院")
    p["summit"] = "zone3"
    site = dict(
        seed=7421,
        skew=0.84,
        entry="west",
        layout="bend",
        wave=[-1, 3, -1, 0, -1, 3, 1],
        riseM=25,
    )
    traffic = dict(
        order=[d["role"] for d in p["districts"]],
        avenueM=7,
        blockM=70,
        mode="walk",
        turn=0.58,
        loopName="外环",
        cutName="市场小路",
        crossWater=[["zone1", "zone2"]],
    )
    zones = {}
    for d in p["districts"]:
        row = dict(
            sizeM=[23, 18, 24],
            signature="stone",
            grouping="avenue",
            intensity=0.8,
            feature=d["name"],
            objects=[],
        )
        if d["role"] == "zone3":
            row = precinct.design(p, d, row)
        else:
            row.update(anchor=d["role"], variant=0, plaza=plaza.classify(p, d, row))
        zones[d["role"]] = dict(d, **row)
    recipe = dict(
        version=VERSION,
        plan=p,
        site=site,
        traffic=plan.traffic(p, traffic),
        zones=zones,
        art=dict(
            trees="oak",
            accent="ochre",
            ground="turf",
            trail="paving",
            surface="stone",
            flora=[],
        ),
    )
    f = Districts(recipe)
    f.terrain()
    f.populate()
    return f.finalize(recipe)


def test_final_geometry_drives_court_visit_and_rejects_lost_gates():
    scene = town()
    cfg = scene.data["settings"]
    proof = SceneCheck().run(scene)["gameAccess"]
    w = proof["court"]
    assert w["courts"] == 2 and w["ascentM"] > 5
    assert proof["counts"]["plazaWell"] == 1 and proof["counts"]["plazaFountain"] == 1
    assert w["mainSizeM"] == pytest.approx(
        cfg["parametric"]["zones"]["zone3"]["sizeM"], abs=0.002
    )
    assert cfg["gameMap"]["routes"][0]["pointsM"][-1] == w["arrivalM"]
    assert all(r["clear"] for r in proof["routes"])
    previous = deepcopy(cfg["mapProgram"])
    cfg["mapProgram"]["court"]["parts"].remove(w["gateObjects"][0])
    with pytest.raises(Invalid, match="组团构件"):
        SceneCheck().run(scene)
    cfg["mapProgram"] = previous
    cfg["mapProgram"]["court"]["axisM"][-1][1] -= 3
    with pytest.raises(Invalid, match="进入院落"):
        SceneCheck().run(scene)
