"""Skywalk-1. Metres, ENU right handed, radians. Static central clearance only."""

from copy import deepcopy

import numpy as np
import pytest

from wb import architecture, components, geometry
from wb.common import Invalid
from wb.component_edit import preflight
from wb.composition import forecourt, skywalk
from wb.parametric.kit import World
from wb.scene import SceneCheck, solids

TEXT = "办公楼和阅览楼的二层有顶廊相接，办公楼内有档案室。"


def cases():
    a = dict(name="办公楼", count=1, size=[17, 14, 12], features=dict(building=1))
    b = dict(a, name="阅览楼", size=[22, 16, 13])
    span = dict(name="有顶廊", count=1, size=[14, 3, 3.4], features=dict(box=1))
    p = dict(size=[64, 35, 18], fixedSite=False)
    sp = dict(a=a, b=b, s=span)
    buildings = dict(
        a=dict(brief="办公楼内有档案室", rooms=["档案室"], levels=3, roof="parapet"),
        b=dict(brief="", rooms=[], levels=3, roof="parapet"),
    )
    row = dict(
        quote="二层有顶廊相接",
        axis="x",
        chain=["a", "s", "b"],
        buildings=buildings,
        links=dict(s=dict(level=2, type="truss", frame="steel", pitch=2.4)),
    )
    return p, sp, row


def test_quote_and_inventory():
    p, specs, row = cases()
    assert skywalk.check(row, TEXT, specs) == dict(row, rows=[row["chain"]])
    for bad in [
        dict(row, quote="虚构"),
        dict(row, axis="z"),
        dict(row, chain=["a", "s", "a"]),
        dict(row, chain=["a", "s", "v"]),
        dict(row, links={}),
        dict(row, links=dict(s=dict(row["links"]["s"], level=4))),
    ]:
        with pytest.raises(Invalid):
            skywalk.check(bad, TEXT, specs)
    with pytest.raises(Invalid):
        skywalk.layout(dict(p, size=[45, 26, 14], fixedSite=True), specs, row)
    plan, _, _ = skywalk.layout(p, specs, row)
    assert "档案室" in skywalk.brief(TEXT, "a", plan)[0]
    assert "档案室" not in skywalk.brief(TEXT, "b", plan)[0]


@pytest.mark.parametrize("style", ["truss", "canopy", "open"])
@pytest.mark.parametrize("deck", [[3.1, 3.1], [3.1, 4.25], [4.25, 3.1]])
def test_sheared_mesh(style, deck):
    row = dict(sizeM=[15, 2.5, 3.3], pitch=2.3, frame="slate", type=style, deckM=deck)
    _, (a, slots) = skywalk.construct("crossing", row)
    xyz = geometry.validate_mesh(a.mesh, len(slots))
    solids(a.mesh, xyz)
    assert xyz.min(0) == pytest.approx([-7.5, -1.25, 0], abs=1e-5)
    flat = xyz.copy()
    flat[:, 2] -= abs(deck[1] - deck[0]) / 2 + xyz[:, 0] * (deck[1] - deck[0]) / 15
    tri = flat[np.asarray(a.mesh["indices"]).reshape(-1, 3)]
    assert not np.any(
        ((tri.max(axis=1) > [-8, -0.5, 0.34]) & (tri.min(axis=1) < [8, 0.5, 2.44])).all(
            axis=1
        )
    )


def endpoint(w, d, height, ports, stairs="west", levels=3):
    p = dict(
        levels=levels,
        bays=5,
        sides=4,
        door=True,
        windows=True,
        wall="steel",
        accent="stone",
        floor="oak",
        roofColor="slate",
        trim="simple",
        roof="parapet",
        stairs=stairs,
        rooms=["empty"] * levels,
    )
    return dict(
        version=architecture.VERSION,
        sizeM=[w, d, height],
        plan=p,
        subdivision={},
        skyPorts=ports,
    )


@pytest.mark.parametrize("stair", ["east", "west"])
def test_second_and_third_floor_apertures(stair):
    recipe = endpoint(18, 14, 12, {"east": 2, "west": 3}, stair)
    c = components.restore(recipe)
    preflight(c)
    assert c.counts["door"] == 3
    assert all(
        f"structure/facade/{side}/level{j}/door1/landing1" in c.index.paths
        for side, j in [("east", 2), ("west", 3)]
    )


@pytest.mark.skipif(not geometry.detect(), reason="Blender is required")
@pytest.mark.parametrize("axis", ["x", "y"])
def test_actual_connected_mesh_and_edit_guard(axis):
    plan, specs, choice = cases()
    choice["axis"] = axis
    design, p, positions = skywalk.layout(plan, specs, choice)
    w = World("连廊试验", p["size"], "实测连接")
    w.namespace = "compose"
    for k, s in specs.items():
        w.define(k, None)
        pos = positions[k][0]
        oid = w.put(k, pos[:3], "world", yaw=pos[3], kind="item_" + k)
        if k == "s":
            _, w.ready[k] = skywalk.construct(k, design["bridges"][k])
            w.assets.update(w.construct([oid]))
            continue
        r = endpoint(*s["size"], design["buildings"][k]["ports"])
        c = components.restore(r)
        a, slots, report = architecture.realize(
            c, geometry.BlenderBuilder(geometry.detect()), lambda: True
        )
        r["evidence"] = report
        w.ready[k] = components.attach(c, a), slots
        w.assets.update(w.construct([oid]))
        w.specs[oid][0]["geometry"]["architecture"] = r
    v = w.scene()
    cfg = v.data["settings"]
    recipe = dict(design=design, plan=p)
    cfg.update(generator="Compose-1", parametric=recipe)
    report = skywalk.inspect(v)
    assert len(report) == 1 and report[0]["clear"]
    assert all(end["gapM"] == 0 for end in report[0]["ends"])
    recipe["initialLinks"] = deepcopy(report)
    assert SceneCheck().run(v)["skywalks"] == report
    ob = next(o for o in v.data["objects"] if o["kind"] == "item_s")
    ob["transform"]["translationM"][2] += 0.12
    assert not skywalk.inspect(v)[0]["clear"]
    with pytest.raises(Invalid):
        SceneCheck().run(v)


def test_unpack_integer_ids_and_shared_profile_shape():
    p, specs, data = cases()
    response = dict(
        axis="x",
        order=[1, 3, 2],
        profiles=[[1, 3, "parapet", ["档案室"]], [2, 3, "flat", []]],
        spans=[[3, 2, "truss", "steel", 2.4]],
    )
    request = dict(gallery=data["quote"], links=1)
    design = skywalk.unpack(response, specs, request, TEXT)
    assert design["chain"] == ["a", "s", "b"]
    for bad in [
        dict(response, order=[1, 0, 2]),
        dict(response, order=[1, 3, True]),
        dict(response, profiles=[[1, 2, "flat", ["不存在"]]]),
    ]:
        with pytest.raises(Invalid):
            skywalk.unpack(bad, specs, request, TEXT)
    with pytest.raises(Invalid):
        skywalk.unpack(response, specs, dict(request, links=2), TEXT)


def test_joined_chain_does_not_copy_ports_to_the_unlinked_building():
    p, specs, data = cases()
    specs.update(c=dict(specs["b"]), t=dict(specs["s"]), out=dict(specs["a"]))
    data["chain"].extend(["t", "c"])
    data["buildings"].update(
        c=dict(data["buildings"]["b"]), out=dict(data["buildings"]["a"])
    )
    data["links"].update(t=dict(data["links"]["s"], level=3))
    spec = skywalk.check(data, TEXT, specs)
    design, adjusted, pos = skywalk.layout(p, specs, spec)
    assert design["buildings"]["b"]["ports"] == dict(west=2, east=3)
    assert not design["buildings"]["out"].get("ports")
    assert adjusted["size"][0] > p["size"][0]
    assert pos["out"][0][1] < pos["a"][0][1] - 14
    assert pos["s"][0][2] > 2.6 and pos["t"][0][2] > pos["s"][0][2]


@pytest.mark.parametrize("axis", ["x", "y"])
def test_two_named_pairs_and_front_clearance(axis):
    p, sp, d = cases()
    sp["s"]["name"] = "办公楼到阅览楼"
    sp.update(
        c=dict(sp["a"], name="丙馆"),
        e=dict(sp["b"], name="丁馆"),
        t=dict(sp["s"], name="丙馆到丁馆"),
    )
    d["axis"] = axis
    d["chain"].extend(["t", "c"])
    d["buildings"].update(c=dict(d["buildings"]["a"]), e=dict(d["buildings"]["b"]))
    d["links"]["t"] = dict(d["links"]["s"])
    cfg, adjusted, positions = skywalk.layout(p, sp, skywalk.check(d, TEXT, sp))
    assert cfg["rows"] == [["a", "s", "b"], ["c", "t", "e"]]
    assert cfg["bridges"]["t"]["ends"] == ["c", "e"]
    cfg["forecourt"] = forecourt.check(
        dict(
            surface="stone",
            entries=[
                [k, kind, tree, "steel"]
                for k, kind, tree in zip(
                    "abce",
                    ["portico", "court", "shade", "paved"],
                    ["round", "pine", "palm", "none"],
                    strict=True,
                )
            ],
        ),
        cfg["buildings"],
    )
    w = World("前场", adjusted["size"], "双组步廊")
    forecourt.add(w, cfg, positions, sp)
    w.assets.update(w.construct(list(w.specs)))
    v = w.scene()
    assert len([o for o in v.data["objects"] if o["kind"] == "court_tree"]) == 5
    SceneCheck().run(v)
