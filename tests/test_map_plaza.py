"""MapPlaza-1 outdoors and civic frontage, ENU metres, procedural fixtures."""

from collections import Counter

import pytest
import shapely as sh

from wb.game_map import frontage, plaza
from wb.game_map.fabric import Districts
from wb.geometry import validate_mesh
from wb.scene import SceneCheck


@pytest.mark.parametrize(
    "name,purpose,focus,market",
    [
        ("晨市", "露天市集，沿边设摊位，保留集会空地", "square", True),
        ("滨海广场", "喷泉与开放石板广场", "fountain", False),
        ("村口晨市", "沿井台布置摊位，保留空地", "well", True),
        ("山村广场", "市政厅前的石砌水井", "hall", False),
        ("Fruit market", "Stalls around a public well", "well", True),
        ("Market square", "A well-lit, open-air market", "square", True),
        ("市政广场", "围绕市政厅、喷泉和市场摊位布置", "hall", True),
        ("林荫广场", "露天集会广场，连接办公楼和图书馆", "square", False),
        ("礼堂", "入口前建开敞广场与喷池", "hall", False),
        (
            "A civic plaza",
            "Public library with a fountain and weekend stalls",
            "hall",
            True,
        ),
        (
            "Founders' Square",
            "An open public square without a fountain",
            "square",
            False,
        ),
        ("商业广场", "大型商场及室内中庭喷泉", None, False),
        ("入口街道", "连接喷泉广场和庭院的支路", None, False),
        ("集市大厅", "室内市场，木构拱形屋顶", None, False),
    ],
)
def test_public_space_is_not_automatically_a_building(name, purpose, focus, market):
    d = dict(name=name, purpose=purpose, role="zone1")
    # A speculative facade cannot override a programmed public space.
    row = dict(sizeM=[16, 12, 6], feature="临街面入口门廊，按层开窗")
    result = plaza.classify({}, d, row)
    if focus:
        assert result["focus"] == focus and result["market"] == market
    else:
        assert result is None
    assert plaza.classify(dict(compound={"role": "zone1"}), d, row) is None


def test_plaza_meshes_are_grounded_with_independent_materials():
    for builder in (plaza._roundel, plaza._fountain, plaza._well):
        asset, colors = builder().pack("marker", "game")
        xyz = validate_mesh(asset.mesh, len(colors))
        assert xyz[:, 2].min() == 0
        assert len(colors) >= 4
        if builder == plaza._roundel:
            assert xyz[:, 2].max() < 0.1
        else:
            assert "water" in colors and xyz[:, 2].max() > 3


@pytest.mark.parametrize(
    "feature,kind,blocked",
    [
        ("喷泉", "plazaFountain", False),
        ("水井", "plazaWell", False),
        ("水井", "plazaWell", True),
    ],
)
def test_graded_plaza_siting_and_market_never_block_the_street(feature, kind, blocked):
    districts = [
        dict(
            role="zone1",
            siting="west",
            name="喷泉广场",
            purpose="开放广场，以中央喷泉为主体",
        ),
        dict(
            role="zone2", siting="center", name="周末市集", purpose="沿广场周围布置摊位"
        ),
        dict(
            role="zone3",
            siting="east",
            name="议会广场",
            purpose="市政厅前广场设置石砌" + feature,
        ),
    ]
    p = dict(
        name="沿岸步行区",
        theme="custom",
        setting="preindustrial",
        layout="blocks",
        size=[440, 382],
        water="river",
        density="balanced",
        viaduct=False,
        time="day",
        districts=districts,
    )
    site = dict(
        seed=5928,
        skew=0.65,
        entry="west",
        layout="bend",
        wave=[-3, 1, 3, -1, 2, -3, 1],
        riseM=6,
    )
    traffic = dict(
        order=[d["role"] for d in districts],
        avenueM=8,
        blockM=77,
        mode="walk",
        loopName="环线",
        cutName="近道",
        turn=0.7,
    )
    recipe = dict(
        plan=p,
        site=site,
        zones={},
        traffic=traffic,
        art=dict(trees="oak", accent="ochre", surface="stone", trail="paving"),
    )
    f = Districts(recipe)
    for d in districts:
        # A registered occupied building stands in for a civic model in this test.
        row = dict(
            d,
            anchor="guildHall" if d["role"] == "zone3" else d["role"],
            variant=0,
            sizeM=[18, 15, 9],
            signature="rust",
            intensity=1,
        )
        row["plaza"] = plaza.classify(p, d, row)
        f.zones[d["role"]] = row
    f.terrain()
    f.landmarks()
    if blocked:
        f.occupy((0, 0, f.w, f.d))
    plaza.furnish(f)
    frontage.pave(f)
    if blocked:
        assert all(u["type"] != kind for u in f.units.values())
        info = f.finalize(recipe).data["settings"]["mapProgram"]["districts"]
        row = next(z for z in info if z["role"] == "zone3")
        assert any(
            feature in issue and "未布置" in issue for issue in row["unresolved"]
        )
        return
    count = Counter(a["type"] for a in f.units.values())
    assert (
        count["plazaFountain"] == 1 + int(kind == "plazaFountain")
        and count["plazaSquare"] == 1
    )
    marker = next(
        u for u in f.units.values() if u["type"] == kind and u["region"] == "zone3"
    )
    point = sh.Point(*marker["center"][:2])
    main = f.units[f.sites["zone3"]]
    hall = sh.box(*main["bounds"])
    assert any(
        path.covers(point)
        and path.distance(hall) < 2.3
        and not path.intersects(f.net.water)
        for path in f.paths
    )
    assert count["stall"] >= 2
    assert f.units[f.sites["zone3"]]["type"] == "guildHall"
    assert sum(area.area > 150 for area in f.plazas) >= 3
    for u in f.units.values():
        assert not sh.box(*u["bounds"]).intersects(f.net.reserved)
    proof = SceneCheck().run(f.finalize(recipe))["gameAccess"]
    assert all(t["clear"] for t in proof["routes"])
