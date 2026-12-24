"""Waterfront-1, settlement and indoor cross-regressions. WIR-C2 ENU metres."""

import pytest
import shapely as sh

from tests.test_civic import brief, layout
from wb import interiors, occupancy, open_land, subdesign
from wb.common import Invalid
from wb.parametric.kit import World
from wb.scene import Conflict, SceneCheck
from wb.urban import vernacular
from wb.urban import waterfront as wf


def request():
    return dict(
        water="any",
        zone="free",
        items=[
            dict(name="码头", quote="有码头", kind="pier", count=1),
            dict(name="帆船", quote="两艘帆船", kind="boat", count=2),
        ],
        adjacent=["船屋"],
    )


def test_separate_ownership_and_quantity():
    text = "岸边有船屋，有码头和两艘帆船"
    row = wf.check(request(), text)
    wf.compatible(row, [dict(name="船屋")])
    assert wf.beside(dict(waterfront=row), "东岸船屋")
    with pytest.raises(Invalid):
        wf.compatible(row, [dict(name="大型帆船")])
    row["items"][1]["count"] = 1
    with pytest.raises(Invalid):
        wf.check(row, text)
    with pytest.raises(Invalid):
        wf.check(request(), text.replace("船屋", "市场"))
    with pytest.raises(Invalid):
        wf.detail(
            dict(form="pier", lengthM=8, beamM=2, body="oak", accent="iron"),
            row["items"][1],
        )
    named = [dict(name="露天作业场")]
    assert open_land.unclaimed(named, named + [dict(name="粮库")]) == [
        dict(name="粮库")
    ]
    with pytest.raises(Invalid):
        open_land.distinct(named, named)


def scene_for(river, axis, kind, form):
    p = brief(False, river)
    p["waterfront"] = request()
    _, (net, _, _, _) = layout(p, axis, kind, 17)
    src = dict(
        plan=p,
        settlement=net,
        waterDesign=[
            dict(
                kind="pier",
                form="pier",
                name="码头",
                lengthM=12,
                beamM=2.6,
                body="oak",
                accent="linen",
                count=1,
            ),
            dict(
                kind="boat",
                form=form,
                name="帆船",
                lengthM=8,
                beamM=2,
                body="walnut",
                accent="ivory",
                count=2,
            ),
        ],
    )
    w = World("港", p["size"], "室外")
    report = wf.layout(w, src)
    sc = w.scene()
    sc.data["settings"].update(
        generator="Urban-1", parametric=dict(src, waterEvidence=report)
    )
    return sc, report


@pytest.mark.parametrize(
    "river,axis,kind,form",
    [
        (True, "x", "plain", "sail"),
        (True, "y", "hills", "cabin"),
        (False, "y", "coast", "open"),
    ],
)
def test_real_mesh_on_water(river, axis, kind, form):
    scene, report = scene_for(river, axis, kind, form)
    assert not wf.shortages(report)
    pier, *boats = report["instances"]
    assert len(boats) == 2 and all(
        b["pierId"] == pier["id"] and b["form"] == form for b in boats
    )
    SceneCheck().run(scene)
    boat = next(o for o in scene.data["objects"] if o["id"] == boats[0]["id"])
    boat["transform"]["translationM"][2] += 0.4
    with pytest.raises(Conflict, match="WATERLINE"):
        SceneCheck().run(scene)
    boat["transform"]["translationM"] = [
        160,
        160 if not river else 30,
        report["waterlineM"] + 0.00001,
    ]
    if river and axis == "y":
        boat["transform"]["translationM"][:2] = [30, 160]
    with pytest.raises(Conflict, match="VESSEL_ON_LAND|BERTH_GAP"):
        SceneCheck().run(scene)


def test_unavailable_water_is_a_measurable_shortfall():
    _, report = scene_for(False, "y", "plain", "open")
    assert not report["instances"]
    assert len(wf.shortages(report)) == 2


def test_small_settlement_and_transport():
    rural = dict(quote="村庄", homes=26, clusters=2)
    assert (
        vernacular.mobility(dict(rural=rural, mobility="unknown", quote=""), "村庄")[
            "rural"
        ]
        == rural
    )
    assert "rural" not in vernacular.mobility(
        dict(rural=rural, mobility="motor", quote="汽车"), "汽车通行的村庄"
    )
    p = dict(brief(False, False), rural=rural)
    _, (net, _, _, lots) = layout(p, "x", "plain", 17)
    assert len(net["rural"]["centersM"]) == 2
    paths = [sh.LineString(lane["pointsM"]) for lane in net["roads"]]
    assert len(paths) <= 3
    assert paths[0].length > 320
    assert all(paths[0].distance(sh.Point(pt[:2])) < 0.01 for pt in net["camera"])
    for i, path in enumerate(paths[1:], 1):
        assert sh.union_all(paths[:i]).distance(path) < 0.001
    assert 0 < len(lots) == len(net["rural"]["lotsM"]) == len(net["bearingRad"]) <= 26


def test_measured_core_and_finish():
    size = [15.92, 6.92, 5.9]
    assert interiors.can_partition(size, 2)
    assert not interiors.can_partition([5, 4, 6], 2)
    strategy = dict(importance="standard", facade="plain", delegate=[1, 2])
    plan = dict(rooms=["hall", "hall"], levels=2)
    assert subdesign.strategy(strategy, plan, size, measured=True) == strategy
    with pytest.raises(Invalid):
        subdesign.strategy(strategy, plan, [5, 4, 6], measured=True)
    rooms = [dict(color="oak"), dict(color="maple")]
    interiors.contrast(rooms, "oak", "家具和地板同色")
    assert all("contrastFloor" not in r for r in rooms)
    interiors.contrast(rooms, "oak", "工作室")
    assert rooms == [dict(color="oak", contrastFloor="oak"), dict(color="maple")]


def test_capacity_skips_only_impossible_quotes():
    def ask(*args, **kwargs):
        return ["review"]

    for phrase in ("一层三张桌子", "设两间库房", "增加一把椅子"):
        assert occupancy.extract(None, ask, None, phrase, "", [], {}) == []
    for phrase in ("一层三人同时工作", "设两间库房，配12个工位", "六人就坐"):
        assert occupancy.extract(None, ask, None, phrase, "", [], {}) == ["review"]


def test_retained_core_recovery_builds_valid_empty_floor(monkeypatch):
    from copy import deepcopy
    from types import SimpleNamespace

    from wb import architecture

    run = SimpleNamespace(
        choose=True,
        model=SimpleNamespace(plan_relations=True),
        check=lambda: None,
        log=lambda *args, **kw: None,
        active=None,
        warnings=[],
    )
    flow = SimpleNamespace(run=run, builder=None)
    item = dict(
        id="shell",
        name="会所",
        size=[8, 5.9, 6.7],
        count=1,
        requireInterior=True,
        retainedExterior=True,
    )

    def propose(run, role, action, guide, ctx, check, task, **kw):
        label, fallback = kw["default"]
        assert "空楼板" in label
        return check(deepcopy(fallback))

    def realize(c, *args):
        assert any(cell[0] == "level1" for cell in c.cells)
        return object(), [], {"triangles": 12}

    monkeypatch.setattr(architecture, "realize", realize)
    monkeypatch.setattr(architecture.components, "attach", lambda c, asset: asset)
    recipe, _ = architecture.design(
        flow, "内部增设会客厅，保留原外观", item, SimpleNamespace(id="E"), propose
    )
    assert recipe["plan"]["rooms"] == ["empty"]
    assert not recipe["subdivision"]


def test_shallow_storey_keeps_access_and_workplaces():
    size = [12.32, 5.18428, 5.14]
    assert interiors.can_partition(size, 1)
    assert not interiors.can_partition(size, 2)
    bounds = interiors.space(size, "east", 1)
    assert bounds[1] + (size[1] - 1.16) / 2 >= 1.039999
    room = dict(
        boundsM=bounds,
        northDoor=False,
        fixture="workbench",
        suite=["locker"],
        arrangement="perimeter",
        quantities=[4, 1],
        placement="Interior-2",
        capacity=[dict(kit="workbench", groups=4)],
    )
    actual = [k for k, *_ in interiors.groups(room, 16)]
    assert actual.count("workbench") == 4 and actual.count("locker") == 1
    room = dict(color="slate")
    interiors.contrast([room], "slate", "工作区")
    assert room["contrastFloor"] == "slate"


def test_capacity_can_reorder_movable_storage_without_losing_it():
    room = dict(
        id="level1/room1",
        name="修理工坊",
        boundsM=[-5.46, -0.97214, 5.46, 1.83214],
        northDoor=False,
        fixture="workbench",
        suite=["locker"],
        arrangement="axial",
        quantities=[4, 1],
        placement="Interior-2",
        anchors=[["workbench", "any"], ["locker", "any"]],
    )
    occupancy.reserve(
        [room], dict(capacity=[dict(level=1, room="", kit="workbench", groups=4)]), 1
    )
    actual = [k for k, *_ in interiors.groups(room, 16)]
    assert actual.count("workbench") == 4 and actual.count("locker") == 1
