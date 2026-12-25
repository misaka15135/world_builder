"""Passage-1, BankWalk-1 and Watershed-1 integration tests in ENU metres."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from wb import land_regions, watershed
from wb.common import Invalid
from wb.composition import bank_walk, landscape, passage, plan
from wb.composition.site import add_site
from wb.parametric.kit import World
from wb.scene import SceneCheck


def river(axis="x", ferries=1):
    return dict(
        name="内河",
        environment="outdoor",
        size=[90, 80, 15],
        groundCover="grass",
        aisle=[0, 0, 0],
        terrain=dict(axis=axis, center=50, waterM=8, reliefM=0),
        riverService=dict(axis=axis, ferries=ferries, banks={}),
        routes=[],
        ferryAt=[(i + 1) * 100 / (ferries + 1) for i in range(ferries)],
    )


@pytest.mark.parametrize("axis", ["x", "y"])
@pytest.mark.parametrize("width", [6, 10.5, 16])
def test_water_and_separate_shores_survive_scene_check(axis, width):
    p = river(axis, 2)
    p["terrain"]["waterM"] = width
    p["terrain"]["bankCover"] = "rush" if width == 6 else "gravel"
    w = World("河谷", p["size"], "室外")
    w.namespace = "compose"
    add_site(w, p, {}, dict(floor="grass"))
    rows = passage.reserve(w, p)
    task = SimpleNamespace(brief=lambda: {})
    run = SimpleNamespace(delegate=lambda *args: task, deliver=lambda *args: None)

    def propose(run, agent, action, guide, ctx, check, task, **kwargs):
        return check(
            dict(
                deck="walnut",
                trim="iron",
                lengthM=8,
                beamM=2.4,
                side="high" if width == 6 else "low",
                shelter=width != 10.5,
            )
        )

    report = passage.build(run, SimpleNamespace(layout="plan"), w, p, "", propose, rows)
    v = w.scene()
    v.data["settings"].update(
        generator="Compose-1", parametric=dict(plan=p, passage=report)
    )
    SceneCheck().run(v)
    boat = next(o for o in v.data["objects"] if o["kind"] == "ferry")
    boat["transform"]["translationM"][int(axis == "x")] = 14
    with pytest.raises(Invalid, match="水面"):
        SceneCheck().run(v)


@pytest.mark.parametrize(
    "phrase", ["此处不要修桥", "禁止架设任何跨河桥梁", "without a bridge", "no bridges"]
)
def test_block_crossing_not_bank_access(phrase):
    limits = landscape.road_limits(phrase)
    assert limits["bridgeBan"] and not limits["ban"]
    p = river()
    run = SimpleNamespace(intent={}, log=lambda *a, **k: None)
    assert not landscape.connect(run, p, dict(terrain=p["terrain"]), phrase, None)


def test_ferry_requirements_and_off_center_group():
    p = river()
    p["terrain"]["center"] = 64
    p["riverService"]["banks"] = {"homes": "north"}
    homes = dict(
        region="north", count=4, size=[6, 5, 4], mount="floor", features={"building": 1}
    )
    loc = plan.sites(
        p, dict(homes=homes), dict(zones=dict(homes=[50, 75, 65, 20, 2, "south"]))
    )
    assert all(y - 2.5 >= 56.7 - 1e-6 for _, y, *_ in loc["homes"])
    with pytest.raises(Invalid, match="岸别"):
        passage.brief(dict(p, items=[]), "东岸布置住宅")
    with pytest.raises(Invalid, match="流向"):
        passage.site(p, dict(p["terrain"], axis="y"))
    with pytest.raises(Invalid, match="河宽"):
        passage.site(p, dict(p["terrain"], waterM=4))
    assert not passage.requested("不设渡运，仅保留原有浅滩")
    assert not landscape.road_limits("桥头不要堆放木材").get("bridgeBan")


def test_clear_approach_and_forbidden_paths():
    w = World("临水", [90, 80, 15], "室外")
    w.group("site", "地表")
    p = river()
    specs = dict(inn=dict(size=[12, 10, 8], features={"building": 1}))
    loc = dict(inn=[[50, 63, 0, 0]])
    assert bank_walk.build(w, p, specs, loc, False) is None
    paths = bank_walk.build(w, p, specs, loc, True)
    assert not paths["missing"]
    assert paths["reached"][0]["centerM"][-1] == pytest.approx([50, 57.29])
    SceneCheck().run(w.scene())


def stream():
    rows = [
        dict(name=name, use=use, zone=zone, share=share)
        for name, use, zone, share in [
            ("岸草", "meadow", "center", 0.21),
            ("北林", "forest", "north", 0.39),
            ("南坡", "orchard", "south", 0.40),
        ]
    ]
    p = dict(areas=rows, size=[210, 186, 96], water="stream", form="hills", axis="x")
    shape = watershed.bind(
        p, dict(rise=0.65, width=0.09, bend=0.24, bankAreas=["岸草"])
    )
    areas = [
        dict(
            row,
            detail=dict(
                trees="mixed" if i else "none",
                density=0.74,
                rocks=0.12,
                cover="grass",
                rows=5,
                path=i == 1,
            ),
        )
        for i, row in enumerate(rows)
    ]
    return p, shape, areas


def test_bank_reservation_and_regional_edit():
    p, shape, areas = stream()

    def render(rows):
        top, state = land_regions.build(p, shape, rows, 15)
        top.pack("terrain", "openland")
        return state

    before = render(areas)
    grades = before["measurements"]
    meadow, forest, orchard = grades["regions"]
    assert meadow["streamCells"] == 28
    assert orchard["streamCells"] == 0 and orchard["sideCells"]["south"] >= 63
    assert forest["sideCells"]["north"] >= 60
    assert 0 < grades["terraceReliefM"] < 24
    assert grades["shoreStones"] and grades["shoreStems"]
    assert forest["trailTrees"] > 0 and grades["maxTrailGrade"] < 0.22
    changed = deepcopy(areas)
    changed[0]["detail"]["cover"] = "flowers"
    after = render(changed)
    land_regions.unchanged(before, after, "land1")
    assert after["measurements"]["regions"][1:] == before["measurements"]["regions"][1:]


def test_legacy_stream_and_bad_bank_binding():
    p, shape, areas = stream()
    with pytest.raises(Invalid, match="bankAreas"):
        watershed.bind(p, dict(shape, bankAreas=["未知区"]))
    shape.pop("watershed")
    _, old = land_regions.build(p, shape, areas, 42)
    assert "shoreStems" not in old["measurements"]
    assert "sideCells" not in old["measurements"]["regions"][0]


def test_reserve_does_not_exhaust_later_bank():
    # First region wants 7 eastern cells but the next needs 7 of 8 northern ones.
    rows = [(0, 0, (), (i, j)) for j in (3, 2, 1, 0) for i in range(4)]
    watershed.preserve(
        rows, 4, True, 7, [dict(zone="north", share=7), dict(zone="free", share=2)], 9
    )
    assert sum(row[3][0] < 2 for row in rows[7:]) >= 7
    assert len({row[3] for row in rows}) == 16


def test_service_assignment_and_hall_appearance():
    from wb.urban import farmstead

    run = SimpleNamespace(
        intent={"traits": {"historic": "传统"}}, log=lambda *a, **kw: None
    )
    p = river()
    p["items"] = [
        dict(
            id="barn",
            name="草料库",
            mount="floor",
            features={"building": 1},
            size=[12, 10, 8],
        )
    ]

    def choose(run, role, op, guide, ctx, check, **kwargs):
        assert "hayloft" in ctx["buildings"]["barn"]["available"]
        return check(dict(barn="hayloft"))

    updated = passage.assign(run, p, "传统草料库", choose)
    assert "use" not in p["items"][0]

    def designer(run, role, op, guide, ctx, check, task, **kwargs):
        return check(
            dict(
                wall="oak",
                timber="burr",
                side="both",
                canopy="hood",
                roof="slate",
                bays=2,
                reason="保留高门",
            )
        )

    meta, (asset, slots) = passage.hall(
        run, None, "barn", updated["items"][0], "传统草料库", designer
    )
    assert meta["envelope"]["recipe"]["use"] == "hayloft"
    assert farmstead.tally(asset.mesh)["hatch"] == 2
    assert {"oak", "burr", "slate"} <= set(slots)
