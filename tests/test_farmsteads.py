"""C2.44 static rural structures, WIR-C2 right-handed ENU metres."""

from copy import deepcopy

import numpy as np
import pytest
import shapely as sh

from tests.test_civic import brief, layout
from wb import group_edit, intent
from wb.common import Invalid
from wb.geometry import validate_mesh
from wb.parametric.kit import World
from wb.scene import Conflict, SceneCheck, solids
from wb.urban import envelope, farmstead, ferry, hillside, waterfront


def design(use, side="both", n=2):
    return farmstead.design(
        dict(
            roof="clay",
            bays=n,
            side=side,
            canopy="porch" if use == "hostelry" else "hood",
            reason="保留入口和工作面",
        ),
        dict(use=use, size=list(farmstead.MINIMUM[use])),
    )


@pytest.mark.parametrize("use", farmstead.USES)
def test_rural_building(use):
    r = design(use)
    mesh = envelope.budgeted(r, 2, 0, 3000000)
    asset, tags = mesh.pack("example", "compose")
    pts = validate_mesh(asset.mesh, len(tags))
    solids(asset.mesh, pts)
    assert (np.abs(pts[:, :2]) <= 0.5).all()
    assert pts[:, 2].min() == 0 and pts[:, 2].max() <= 1
    counts = farmstead.tally(asset.mesh)
    key, num = dict(
        hostelry=("bunk", 2),
        hayloft=("hatch", 2),
        byre=("manger", 4),
        granary=("binWall", 8),
    )[use]
    assert counts[key] == num
    # Probe the open doorway through the wall. The hostelry has a floor rug.
    tris = pts[np.asarray(asset.mesh["indices"]).reshape(-1, 3)] * r["sizeM"]
    assert not (
        (
            (tris.max(axis=1) > [-0.48, -r["sizeM"][1] / 2, 0.22])
            & (tris.min(axis=1) < [0.48, -r["sizeM"][1] / 2 + 2.4, 2.16])
        ).all(axis=1)
    ).any()
    assert mesh.pack("example", "compose")[0].id == asset.id


@pytest.mark.parametrize("side", ["left", "right"])
def test_single_side(side):
    m = farmstead.build(design("byre", side))
    assert len(m.blocks["manger"]) == 2
    for v, _, _ in m.blocks["manger"]:
        assert (v[:, 0].mean() < 0) == (side == "left")


@pytest.mark.parametrize(
    "key,value",
    [
        ("roof", "glass"),
        ("bays", 0),
        ("bays", 12),
        ("bays", True),
        ("side", ""),
        ("canopy", "porch"),
    ],
)
def test_reject_wrong_barn(key, value):
    proposal = dict(roof="oak", bays=3, side="both", canopy="hood", reason="车行廊")
    with pytest.raises(Invalid):
        farmstead.design(
            dict(proposal, **{key: value}), dict(use="hayloft", size=[12, 12, 8])
        )


def test_historic_program_requires_real_quote():
    text = "历史小城中有分间饲养的马舍"
    base = dict(
        scope="district",
        interior=True,
        network="optional",
        special="none",
        quote="",
        links=[],
    )

    def route(q):
        return intent.decide(
            dict(base, traits=dict(historic="历史", **q)), text, district_programs=True
        )["route"]

    assert route({}) == "compose"
    assert route(dict(farmInterior="分间饲养")) == "urban"
    with pytest.raises(Invalid):
        route(dict(farmInterior="其他要求"))


def test_byre_edit_uses_per_side_count_and_preserves_prototype():
    r = design("byre")
    r["sizeM"] = [14, 13, 7]
    original = deepcopy(r)
    a, tags = farmstead.build(r).pack("initial", "compose")
    obj = dict(
        assetRef=a.id,
        geometry=dict(type="instance"),
        materialSlots=[farmstead.palette(r).get(t, t) for t in tags],
    )
    assets = {a.id: a}
    form = dict(recipe=r, mirror=0, levels=1, budget=3000000)
    group_edit.modify(obj, assets, form, dict(bays=3), {})
    new = assets[obj["assetRef"]]
    assert r == original and new.id != a.id
    assert farmstead.tally(new.mesh)["manger"] == 6
    assert farmstead.tally(a.mesh)["manger"] == 4
    with pytest.raises(Invalid):
        group_edit.modify(obj, assets, form, dict(bays=5), {})


def town(axis):
    p = brief(False, True)
    item = dict(kind="ferry", count=1, name="客渡", quote="一处客渡")
    p["waterfront"] = waterfront.check(
        dict(items=[item], water="river", zone="center"), "一处客渡"
    )
    _, (net, graph, _, _) = layout(p, axis, "hills", 17)
    network = dict(bridges=len(net["bridges"]))
    ferry.allocate(p, network, net, graph)
    assert len(net["bridges"]) + 1 == graph["riverCrossings"]
    assert network["ferries"] == 1
    return p, item, net


@pytest.mark.parametrize("axis", ["x", "y"])
def test_paired_banks_and_vessel_required(axis):
    p, item, net = town(axis)
    recipe = dict(item, form="ferry", body="oak", accent="linen", lengthM=7, beamM=2)
    w = World("渡运", p["size"], "测试")
    src = dict(plan=p, settlement=net, waterDesign=[recipe])
    receipt = waterfront.layout(w, src)
    assert not waterfront.shortages(receipt)
    pier, vessel = receipt["instances"]
    assert pier["landings"] == 2 and vessel["pierId"] == pier["id"]
    scene = w.scene()
    scene.data["settings"].update(
        generator="Urban-1", parametric=dict(src, waterEvidence=receipt)
    )
    SceneCheck().run(scene)
    row = next(o for o in scene.data["objects"] if o["id"] == pier["id"])
    row["transform"]["translationM"][0] += 3
    with pytest.raises(Conflict):
        SceneCheck().run(scene)


def test_no_substitution_if_missing_berth():
    assert (
        ferry.models([[0, 0], [4, 0]], 2, sh.box(-2, -2, 5, 2), dict(beamM=2)) is None
    )
    assert waterfront.shortages(
        dict(ferries=1, requested=dict(pier=0, boat=0), instances=[])
    )


def test_variable_grade_flat_pads_on_both_sides_of_road():
    p, _, net = town("x")
    net["plazas"] = [[40, 40, 50, 50]]
    net["rural"] = dict(
        lotsM=[[35, 45, 6, 6, 0], [65, 62, 10, 8, 0.41], [145, 200, 12, 10, -0.2]]
    )
    hillside.grade(net, p["size"], sh.box(0, 0, 300, 7))
    field = hillside.Field(net)
    assert max(field.heights) > 0
    assert field(44, 42) == 0
    for i, pad in enumerate(field.plots):
        np.testing.assert_allclose(
            field(*np.array(pad.exterior.coords).T), field.heights[i], atol=0.00011
        )
        for j, other in enumerate(field.plots):
            assert (
                abs(field.heights[i] - field.heights[j])
                <= 0.175 * pad.distance(other) + 0.00011
            )


def test_store_does_not_hide_missing_indoor_stalls():
    with pytest.raises(ValueError, match="byre"):
        farmstead.check_interiors([dict(use="stable"), dict(use="hayloft")])
    farmstead.check_interiors([dict(use="byre"), dict(use="hayloft")])
