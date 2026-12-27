"""GameMap-1 regression. Procedural fixtures, no remote services, WIR-C2 ENU m."""

import json
import struct
from copy import deepcopy

import numpy as np
import pytest

from wb import export
from wb.common import Invalid
from wb.game_map import creative, eligible, plan, proof
from wb.game_map.fabric import Districts
from wb.game_map.network import Network
from wb.game_map.runtime import to_gltf
from wb.intent import decide
from wb.project import Project
from wb.scene import Scene, SceneCheck, points, table, world


@pytest.mark.parametrize(
    ("prompt", "expected"),
    [
        ("小镇里的游戏地图做成一张桌上展示的海报", False),
        ("绘制一幅游戏地图", False),
        ("开放世界里面的一把椅子", False),
        ("一个室内游戏关卡", False),
        ("做一个可探索的城市", True),
        ("做一款游戏里的雕像", False),
        ("游戏地图，山地车赛道穿过花田", True),
        ("game controller on a desk", False),
        ("outdoor playable level in an autumn valley", True),
    ],
)
def test_routing(prompt, expected):
    assert bool(eligible(prompt)) is expected


def test_semantic_intent_supports_new_language_and_preserves_indoor_scope():
    text = "玩家从剧院穿过几条小巷，去找下一处藏书阁。"
    cue = text[:9]
    row = dict(
        scope="district",
        network="streets",
        links=[],
        interior=False,
        special="none",
        quote="",
        exploration=cue,
    )
    assert decide(row, text)["route"] == "gameMap"
    assert (
        decide(dict(row, scope="room", interior=True, network="optional"), text)[
            "route"
        ]
        != "gameMap"
    )
    with pytest.raises(Invalid):
        decide(dict(row, exploration="未提及"), text)


SITE = dict(
    seed=4051,
    skew=0.78,
    entry="west",
    layout="bend",
    wave=[-3, 1, 3, -1, 2, -3, 1],
    riseM=6,
)


def program():
    zones = [
        dict(name=name, role="zone" + str(i + 1), purpose=name, siting=side)
        for i, (name, side) in enumerate(
            zip(
                ["篝火花园", "露天剧场", "玻璃工坊", "制陶场"],
                ["west", "center", "north", "east"],
            )
        )
    ]
    p = dict(
        kind="gameMap",
        theme="custom",
        layout="campus",
        style="自然园林",
        name="云台",
        size=[560, 420],
        water="dry",
        viaduct=False,
        density="balanced",
        time="day",
        districts=zones,
    )
    traffic = dict(
        order=[z["role"] for z in zones],
        avenueM=6,
        blockM=83,
        mode="walk",
        loopName="漫游",
        cutName="中央步道",
        turn=0.7,
    )
    return p, traffic


def test_free_district_names_custom_siting_and_identity():
    p, d = program()
    n = Network(plan.check_plan(p), plan.site(p, SITE), plan.traffic(p, d))
    a, b, c, e = [n.nodes[n.roles[k]] for k in d["order"]]
    assert a[0] < b[0] < e[0] and c[1] > b[1] and abs(b[0] - n.w / 2) < 0.06 * n.w
    assert n.routes[0]["mode"] == "walk"
    assert n.routes[0]["pointsM"][0] == n.routes[0]["pointsM"][-1]
    p["districts"][1]["role"] = "zone9"
    with pytest.raises(Invalid):
        plan.check_plan(p)


def test_unknown_extra_is_recorded_without_replacing_the_design():
    row = creative.details(
        dict(
            sizeM=[8, 7, 6],
            signature="ash",
            feature="拱门",
            grouping="rows",
            objects=["oak", "座椅", "不支持的附属品"],
            intensity=1,
        ),
        {"oak": "橡树", "bench": "座椅"},
    )
    assert row["unresolved"] == ["不支持的附属品"] and row["objects"] == [
        "oak",
        "bench",
    ]


def small_map():
    roles = ["port", "market", "homes", "core"]
    ds = [dict(role=k, name=k) for k in roles]
    p = plan.check_plan(
        dict(
            kind="gameMap",
            theme="harbor",
            name="新港",
            size=[382, 353],
            water="coast",
            viaduct=True,
            density="light",
            time="day",
            districts=ds,
        )
    )
    d = dict(
        order=roles, avenueM=14, blockM=84, loopName="大环", cutName="林荫街", turn=0.7
    )
    zones = {
        r["role"]: dict(
            r,
            anchor=plan.ROLES[r["role"]][1][0],
            variant=0,
            signature="teal",
            feature="临街",
            intensity=1,
        )
        for r in ds
    }
    recipe = dict(
        plan=p,
        site=SITE,
        traffic=d,
        zones=zones,
        art=dict(accent="ochre", counter="red", surface="stone", trees="oak"),
    )
    f = Districts(recipe)
    f.terrain()
    f.populate()
    return f.finalize(recipe)


@pytest.fixture(scope="module")
def scene():
    return small_map()


def test_map_roundtrip_and_glb_coordinates(scene, tmp_path):
    report = SceneCheck().run(scene)["gameAccess"]
    assert report["contacts"] > 100 and report["maxContactErrorM"] <= proof.TOLERANCE
    assert report["waterM2"] > 2000 and report["counts"]["boat"] >= 1
    assert len(report["routes"]) == 5 and all(r["clear"] for r in report["routes"])
    game = scene.data["settings"]["gameMap"]
    p = Project(tmp_path / "WIR", True)
    p.accept(p.offer(p.base, scene), p.base)
    p = Project(tmp_path / "WIR", False)
    out = tmp_path / "World.glb"
    export.GlbExporter().write(p, out)
    raw = out.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    g = json.loads(raw[20 : 20 + size])
    run = g["scenes"][0]["extras"]["gameMap"]
    assert run["spawnM"] == to_gltf(game["spawnM"])
    assert run["places"][0]["node"] == next(
        i for i, o in enumerate(g["nodes"]) if o["name"] == game["places"][0]["object"]
    )
    assert run["routes"][-1]["pointsM"][1] == to_gltf(game["routes"][-1]["pointsM"][1])
    covered = set(run["grid"]["always"])
    for c in run["grid"]["cells"]:
        covered.update(c["nodes"])
    assert covered == {i for i, o in enumerate(g["nodes"]) if "mesh" in o}
    assert all(np.less_equal(a["minM"], a["maxM"]).all() for a in run["colliders"])
    out.write_bytes(raw.replace(b"GameRuntime-1", b"GameRuntime-2"))
    with pytest.raises(Invalid, match="地图运行数据"):
        export.verify(out, p.doc, p.value)


def test_boats_are_afloat_and_route_changes_cannot_bypass_the_gate(scene):
    import shapely as sh

    data = deepcopy(scene.data)
    cfg = data["settings"]
    game = cfg["gameMap"]
    v = Scene(data, scene.assets)
    poses = world(data)
    vertices = {
        o["id"]: points(
            poses[o["id"]],
            np.reshape(scene.assets[o["assetRef"]].mesh["positions"], (-1, 3)),
        )
        for o in data["objects"]
        if o["assetRef"]
    }
    water = sh.union_all([sh.Polygon(poly) for poly in game["water"]])
    for key, p in vertices.items():
        if key.startswith("item_boat"):
            assert water.contains(sh.box(*p[:, :2].min(0), *p[:, :2].max(0)))
    tree = next(
        k for k in vertices if table(data["objects"])[k]["kind"] == "item_bench"
    )
    old = vertices[tree].copy()
    vertices[tree][:, 2] += 17
    with pytest.raises(Invalid, match="承载"):
        proof.inspect(v, vertices)
    spawn = np.array(game["spawnM"])
    vertices[tree] = old - old.min(0) + spawn
    with pytest.raises(Invalid, match="净空"):
        proof.inspect(v, vertices)
    vertices[tree] = old
    game["routes"][0]["pointsM"][0][2] += 1
    with pytest.raises(Invalid):
        proof.inspect(v, vertices)


def test_cross_river_and_return_are_simultaneous_constraints():
    p, d = program()
    p.update(water="river", layout="valley")
    p["districts"][0]["siting"] = "water"
    d.update(crossWater=[["zone1", "zone2"]], returnToStart=True)
    n = Network(plan.check_plan(p), SITE, plan.traffic(p, d))
    walk = next(r for r in n.routes if r["id"] == "walk")
    assert walk["loop"] and walk["pointsM"][0] == walk["pointsM"][-1]
    a, b = [n.nodes[n.roles[k]] for k in d["order"][:2]]
    assert min(a[1], b[1]) < 0.445 * n.d < max(a[1], b[1])
    assert any(n.water.intersects(e["line"]) for e in n.edges)


def test_route_is_not_commissioned_as_an_isolated_building():
    p, _ = program()
    p["districts"].insert(
        1, dict(name="林间步道", role="path", purpose="连接两个地点", siting="any")
    )
    assert len(plan.proposal(p)["districts"]) == 4


def test_narrow_landmark_and_centred_array_are_valid():
    from wb.game_map.bespoke import _parse

    line = _parse("box stone 50 10 55 10 6 14 x 5 20")
    assert line[2] == 10
    assert line[2] + line[-1][2] * (line[-1][1] - 1) == 90
    arch = creative.details(
        dict(
            sizeM=[6, 1.5, 6],
            signature="stone",
            feature="山门",
            grouping="rows",
            objects=[],
            intensity=1,
        ),
        {},
    )
    assert arch["sizeM"] == [6, 1.5, 6]
