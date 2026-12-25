"""DistrictProgram-1. Mixed urban scenes, right handed ENU, metres and radians."""

from types import SimpleNamespace

import numpy as np
import pytest

from tests.test_intent import outline
from wb import architecture, components, geometry, intent, interiors
from wb.common import Invalid
from wb.scene import SceneCheck, solids
from wb.urban import evidence, flow, gallery, hubs, observer

TEXT = "城郊街区有一栋图书馆，门厅和阅览室分开，附近住宅有高架步廊。"


def proposal():
    return dict(
        buildings=[
            dict(
                name="图书馆",
                quote="图书馆，门厅和阅览室分开",
                rooms=["门厅", "阅览室"],
                levels=1,
            )
        ],
        gallery="高架步廊",
        links=0,
    )


def style():
    return dict(
        context="tower",
        share=16,
        deck="truss",
        level=3,
        upper="loggia",
        step="right",
        bays=3,
    )


def test_route_mixed_requires_capable_model_and_network():
    row = outline("district", interior=True, network="streets")
    assert intent.decide(row, TEXT)["route"] == "compose"
    assert intent.decide(row, TEXT, district_programs=True)["route"] == "urban"
    assert (
        intent.decide(dict(row, network="forbidden"), TEXT, district_programs=True)[
            "route"
        ]
        == "compose"
    )
    assert (
        intent.decide(
            dict(row, traits={"historic": "古代"}),
            "古代" + TEXT,
            district_programs=True,
        )["route"]
        == "compose"
    )
    assert (
        intent.decide(outline("object", interior=True), TEXT, district_programs=True)[
            "route"
        ]
        == "compose"
    )


def test_quotes_and_inventory():
    program = hubs.validate(proposal(), TEXT)
    for bad in [
        dict(proposal(), links=True),
        dict(proposal(), gallery="天桥"),
        dict(proposal(), gallery="", links=2),
        dict(proposal(), buildings=proposal()["buildings"] * 2),
    ]:
        with pytest.raises(Invalid):
            hubs.validate(bad, TEXT)
    row = dict(name="图书馆", type="building")
    hubs.verify(dict(landmarks=[row]), program)
    for extra in [
        [],
        [row, row],
        [row, dict(row, name="门厅")],
        [row, dict(name="高架步廊", type="arcade")],
    ]:
        with pytest.raises(Invalid):
            hubs.verify(dict(landmarks=extra), program)


def test_room_names_must_resolve_to_distinct_paths():
    combined = dict(name="阅览室门厅", id="level1/room1")
    separate = dict(name="门厅", id="level1/room2")
    names = ["门厅", "阅览室"]
    for rows in ([combined], [combined, combined]):
        with pytest.raises(Invalid):
            interiors.distinct_rooms(rows, names)
    assert interiors.distinct_rooms([combined, separate], names) == {
        combined["id"]: "阅览室",
        separate["id"]: "门厅",
    }


@pytest.mark.parametrize("deck", ["truss", "open", "covered"])
@pytest.mark.parametrize("dims", [(11, 7, 9), (22, 14, 34), (31, 22, 83)])
def test_gallery_geometry(deck, dims):
    r = gallery.check(dict(style(), deck=deck))
    detail = gallery.dimensions(r, *dims)
    asset, slots = gallery.mesh(r, *dims, detail).pack("test", "compose")
    xyz = geometry.validate_mesh(asset.mesh, len(slots))
    solids(asset.mesh, xyz)
    assert (
        np.abs(xyz[:, :2]).max() <= 0.5
        and xyz[:, 2].min() == 0
        and xyz[:, 2].max() == 1
    )
    # Both buildings land. No crossing intrudes below the raised deck.
    tri = xyz[np.asarray(asset.mesh["indices"]).reshape(-1, 3)] * dims
    crossing = tri[(tri[:, :, 0].min(1) < 0) & (tri[:, :, 0].max(1) > 0)]
    assert crossing[:, :, 2].min() == pytest.approx(detail["deckM"] - 0.26, abs=0.0001)
    assert np.any(xyz[(xyz[:, 0] > 0), 2] == 0) and np.any(xyz[(xyz[:, 0] < 0), 2] == 0)
    assert detail["deckLevel"] >= 2
    # Every face stays outside the central, human-sized passage across both
    # lobbies. Test this on packed triangles, including truss and facade parts.
    lo, hi = tri.min(axis=1), tri.max(axis=1)
    radius = dims[0] * 0.48 - 0.20
    a = [-radius, -0.65, detail["deckM"] + 0.01]
    b = [radius, 0.65, detail["deckM"] + 2.12]
    assert not np.any(((hi > a) & (lo < b)).all(axis=1))


def test_district_context_is_an_explicit_choice():
    for value in ("tower", "wings"):
        assert gallery.check(dict(style(), context=value))["context"] == value
    with pytest.raises(Invalid):
        gallery.check(dict(style(), context="prototype"))


def test_gallery_allocation_bounded_by_district_choice():
    plans = [style(), dict(style(), share=0)]
    rows = [
        (i, 0, 0, 19, 17, 20, a, 0)
        for i, a in [(0, {"name": "馆"}), (0, None), (1, None), (0, None)]
    ]
    assert gallery.select(rows, plans, 2) == {1, 3}
    assert len(gallery.select(rows, plans, 0)) == 1
    assert not gallery.select(rows, [None, None], 0)
    assert not gallery.dimensions(style(), 10, 10, 12)
    with pytest.raises(Invalid):
        gallery.check(dict(style(), share=101))


def test_planning_choice_without_duplicate_owners():
    run = SimpleNamespace(
        model=SimpleNamespace(district_programs=True),
        intent=dict(links=[dict(mode="walk")]),
        log=lambda *a, **kw: None,
    )
    replies = iter([dict(proposal(), gallery=""), dict(gallery="高架步廊", links=2)])

    def propose(run, role, action, guide, ctx, check, **kwargs):
        return check(next(replies))

    assert hubs.identify(run, TEXT, propose)["links"] == 2


@pytest.mark.skipif(not geometry.detect(), reason="Blender is required")
def test_metric_landmark_can_share_city_render_and_keep_components():
    size = [14, 12, 5]
    recipe = dict(
        version=architecture.VERSION,
        sizeM=size,
        plan=dict(
            levels=1,
            bays=3,
            sides=3,
            door=True,
            windows=True,
            wall="steel",
            accent="teal",
            floor="oak",
            roofColor="slate",
            trim="simple",
            roof="parapet",
            stairs="east",
            rooms=["hall"],
        ),
        subdivision={},
    )
    c = components.restore(recipe)
    asset, slots, report = architecture.realize(
        c, geometry.BlenderBuilder(geometry.detect()), lambda: True
    )
    recipe["evidence"] = report
    entry = recipe, (components.attach(c, asset), slots)
    a = dict(
        name="图书馆", size=size, finish="steel", type="building", count=1, zone="south"
    )
    p = dict(landmarks=[a], name="示例", size=[110, 110, 60], coverage=0.35, night=True)
    ds = [dict(name="街区", center=[50, 50], heightM=[30, 40])]
    st = dict(
        masses=["split"],
        skins=["ribbon"],
        crowns=["plant"],
        walls=["slate"],
        glow=["neon_cyan"],
        pitchM=3.7,
        signRate=0.3,
    )
    street = dict(
        kit=["lamp"], spacingM=14, pavement="stone", mark="white", accent="neon_cyan"
    )
    source = dict(
        plan=p,
        districts=ds,
        styles=[st],
        focus=[],
        street=street,
        galleryPlans=[style()],
        districtProgram=hubs.validate(proposal(), TEXT),
    )
    run = SimpleNamespace(check=lambda: None, frame=None)
    value = flow.build(
        run,
        source,
        [(a, 25, 25, 0)],
        [(72, 70, 26, 25, 0)],
        [(0, 0, 110, 110)],
        [st],
        street,
        dict(lights=1, front=1, fill=1, mix=0),
        2,
        {},
        True,
        occupied={"图书馆": entry},
    )
    SceneCheck().run(value)
    measurements, _ = observer.inspect(value, run.check, {}, {})
    assert measurements["buildings"] == 2
    assert len(value.data["settings"]["parametric"]["galleries"]) == 1
    rows = value.data["objects"]
    assert hubs.measure(rows)[0]["sizeM"] == size
    native = next(o for o in rows if o["kind"] == "item_landmark")
    assert native["transform"]["scale"] == [1, 1, 1]
    assert native["geometry"]["architecture"] == recipe
    assert native["assetRef"] == entry[1][0].id
    native["transform"]["scale"] = size
    with pytest.raises(Invalid):
        evidence.verify(p, rows, None)


def test_ground_road_sampling_excludes_overpass_and_tracks_measured_station():
    from tools.district_views import street_sample

    objects = [dict(id=str(i), kind="item_tower", assetRef="ref") for i in range(4)]
    scene = SimpleNamespace(
        data=dict(objects=objects), assets={"ref": SimpleNamespace(tool="city.tower")}
    )
    road = dict(liftM=0, pointsM=[[x, 0, 0.1 * x] for x in range(101)])
    settings = dict(
        relief=dict(roads=[dict(road, liftM=7), road]),
        forms=dict(tower=["shaft", "grid", "plant", 23]),
    )
    matrices = {o["id"]: np.eye(4) for o in objects}
    for i, x in enumerate([25, 15, 50, 98]):
        matrices[str(i)][:2, 3] = [x, 12 if i < 3 else -7]
    sample, shots = street_sample(scene, settings, matrices)
    assert sample["road"] == 1 and sample["left"]
    assert [v["instance"] for v in sample["row"]] == ["1", "0", "2"]
    assert len(shots) == 3
    assert shots[0][0] == pytest.approx([8, 0, 2.45])
    assert shots[-1][1] == pytest.approx([83, 0, 10.85])


def test_site_filters_only_verified_private_requests():
    run = SimpleNamespace(
        model=SimpleNamespace(district_programs=True),
        intent=dict(scope="site", interior=True, links=[]),
        warnings=[],
        log=lambda *a, **kw: None,
    )

    def propose(run, role, action, guide, ctx, check, **kwargs):
        return check(proposal())

    specs = {
        k: dict(name=n, features={"building": 1})
        for k, n in (("a", "图书馆"), ("b", "住宅"))
    }
    briefs = hubs.site_briefs(run, TEXT, specs, propose)
    assert briefs["a"] == (TEXT, ["门厅", "阅览室"])
    assert "阅览室" not in briefs["b"][0] and "高架步廊" in briefs["b"][0]
    assert run.warnings
    specs["c"] = specs["a"]
    assert not hubs.site_briefs(run, TEXT, specs, propose)
    run.intent["scope"] = "object"
    assert not hubs.site_briefs(run, TEXT, specs, propose)
