"""Habitat-1 and traditional assemblies. Metres, east/north/up."""

import math

import pytest

from tests.test_civic import brief
from wb.common import Invalid
from wb.composition import habitat
from wb.geometry import validate_mesh
from wb.scene import SceneCheck
from wb.urban import civic, marine, site, vernacular


def outpost():
    return dict(
        name="观测站",
        columns=2,
        surface="snow",
        problem="",
        items=[
            dict(name=k, type=k, count=2 if k == "hab" else 1) for k in habitat.TYPES
        ],
    )


def test_network_mesh_and_interfaces():
    scene = habitat.assemble(habitat.check(outpost()))
    metrics = SceneCheck().run(scene)
    assert metrics["pressureNetwork"] == dict(
        connectedModules=4, joinedTubes=4, interfaces=8
    )
    links = scene.data["settings"]["parametric"]["links"]
    assert not any("road" in k for k in scene.data["settings"]["counts"])
    obj = next(o for o in scene.data["objects"] if o["id"] == links[0][1])
    obj["transform"]["translationM"][1] += 0.12
    with pytest.raises(Invalid, match="对接"):
        SceneCheck().run(scene)


def test_isolated_room():
    p = outpost()
    p.update(columns=3, items=[dict(name="卧室", type="hab", count=3)])
    scene = habitat.assemble(habitat.check(p))
    a, t, b = scene.data["settings"]["parametric"]["links"].pop()
    scene.data["objects"] = [o for o in scene.data["objects"] if o["id"] != t]
    with pytest.raises(Invalid, match="连通"):
        habitat.inspect(scene)


@pytest.mark.parametrize(
    "key,value",
    [
        ("columns", False),
        ("surface", "ice"),
        ("problem", "放不下"),
        ("items", [dict(name="户外", type="pad", count=2)]),
        ("items", [dict(name="实验", type="lab", count=13)]),
    ],
)
def test_reject_unsupported_plan(key, value):
    with pytest.raises(Invalid):
        habitat.check(dict(outpost(), **{key: value}))


def test_livestock_is_opt_in():
    a, s = vernacular.build("stable", "tile", 3, dragon=True).pack(
        "creature", "compose"
    )
    validate_mesh(a.mesh, len(s))
    assert "jade" in s and "jade" not in vernacular.build("stable", "tile", 3).blocks
    assert 0 <= min(a.mesh["positions"][2::3]) and max(a.mesh["positions"][2::3]) <= 1


def test_moat_and_center():
    p = brief(True, False)
    p["landmarks"][0].update(name="天守", use="keep", zone="center")
    ds = [dict(center=[25, 50]), dict(center=[75, 50])]
    t = site.generate(
        dict(kind="plain", axis="y", river=False, side="low", surface="grass"), p, 17
    )
    route = dict(spokes=6, interval=3, mainM=6, laneM=3, bridges=2)
    _, (net, graph, fixed, lots) = civic.prepare(
        p, ds, t, route, traits=dict(moat="水壕", bends="曲巷")
    )

    assert any(
        math.dist(r["pointsM"][0], r["pointsM"][-1]) > 1
        and sum(math.dist(a, b) for a, b in zip(r["pointsM"], r["pointsM"][1:]))
        > 1.025 * math.dist(r["pointsM"][0], r["pointsM"][-1])
        for r in net["roads"]
    )
    assert fixed[0][1:3] == (160, 160)
    assert net["moat"]["innerRadiusM"] > net["radiusM"]
    assert len(net["bridges"]) == 2 and graph["riverCrossings"] == 0
    street = dict(
        pavement="sand",
        wall="stone",
        gateRoof="tile",
        wallHeightM=11,
        towers=20,
        bridge="oak",
        groves=0.5,
    )
    a, s = civic.terrain(net, p["size"], street, 17).pack("town", "compose")
    assert "water" in s and net["enclosure"]["waterGates"] == 0
    validate_mesh(a.mesh, len(s))


def test_desert_paths_have_distinct_finish():
    p = brief(False, False)
    t = site.generate(
        dict(kind="plain", axis="x", river=False, side="low", surface="sand"), p, 17
    )
    ds = [dict(center=[25, 50]), dict(center=[75, 50])]
    r = dict(spokes=4, interval=4, mainM=6, laneM=3, bridges=0)
    _, (net, *_) = civic.prepare(p, ds, t, r)
    street = dict(pavement="sand", gateRoof="tile", groves=0.4)
    m = civic.terrain(net, p["size"], street, 17)
    # At grade we expect exposed ground and raised paths of different finishes.
    assert any(v[:, 2].max() == 0 for v, _, _ in m.blocks["ochre"])
    assert net["countryside"]["trees"] == 0
    assert any(v[:, 2].max() == pytest.approx(0.045) for v, _, _ in m.blocks["sand"])


def test_variable_deck_sizes_preserve_channel():
    ds = [dict(center=[25, 50], plot=1.3), dict(center=[75, 50], plot=0.9)]
    net, _, _ = marine.plan(
        brief(False, False), ds, dict(columns=3, rows=3, channelM=20, walkM=5)
    )
    decks = net["decksM"]
    assert len({round(u - x) for x, y, u, v in decks}) > 1
    for i, j in net["links"]:
        x, y, u, v = decks[i]
        a, b, _, _ = decks[j]
        assert max(a - u, b - v) == pytest.approx(20)
