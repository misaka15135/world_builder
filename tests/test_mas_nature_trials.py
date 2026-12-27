"""NatureTrials-1. Simulated E receipts, real ENU meshes and paired projections."""

from copy import deepcopy

import numpy as np
import pytest

from tests.test_spatial_land import area
from tests.test_stands import recipe
from wb import (
    geometry,
    land_regions,
    nature_space,
    nature_trials,
    nature_views,
    open_land,
    stand_design,
    watershed,
)
from wb.common import Invalid, canonical, decode, digest
from wb.scene import solids
from wb.tasks import Scheduler


def site(trail=False):
    rows = [area("forest", "north", 0.44), area("meadow", "south", 0.56)]
    for a, species in zip(rows, ("mixed", "none"), strict=True):
        a["detail"].update(
            trees=species, rocks=0, density=0.53, path=trail and species == "mixed"
        )
    plan = dict(
        size=[168, 144, 50],
        axis="x",
        form="valley",
        water="stream",
        areas=[{k: v for k, v in a.items() if k != "detail"} for a in rows],
    )
    shape = dict(rise=0.27, bend=0.14, width=0.08, landDesign=stand_design.VERSION)
    survey = {}
    open_land.landscape(plan, shape, rows, 55, survey=survey)
    rows[0]["habitat"] = stand_design.check(
        dict(recipe(), heightM=9, understory="none"), survey[0], False
    )
    rows[0]["habitat"]["extra"] = "preserved"
    return plan, shape, rows, 55


class Receipts:
    ready = habitat_design = True

    def __init__(self, choice="C"):
        self.choice = choice
        self.stages = []

    def request(self, role, action, guide, ctx, rec):
        assert (role, action) == ("E", "propose")
        assert ctx["network"] == "forbidden"
        assert len(canonical(ctx)) < 28000
        self.stages.append(ctx)
        if "stations" in ctx:
            if self.choice == "skip":
                return dict(reason="保持现状")
            assert (
                ctx["stations"][19][1] == "land1" and ctx["stations"][2][1] == "water"
            )
            return dict(
                focus=19,
                eye=19,
                aim=2,
                spanM=54,
                quote="不铺路",
                reason="核对林下看水面",
            )
        if "draft" in ctx:
            a = dict(reason="将近景向西收拢", moves=[["9.6.0", 38.5, 90.67]])
            b = dict(reason="把岸边树移到坡上", moves=[["10.6.0", 45.5, 101.37]])
            return dict(A=a, B=a if len(self.stages) == 2 else b)
        observations = ctx["observations"]
        choice = self.choice if "C" in observations else "B"
        reading = [
            "water",
            *[
                observations[choice][v]["visiblePx"]["water"]
                for v in ("plan", "person")
            ],
        ]
        if self.choice == "invalid" or len(self.stages) == 4:
            return dict(choice=choice, reading=["water", 0, -1], reason="无效回执")
        if "C" not in observations:
            return dict(
                choice="B",
                reading=reading,
                reason="继续核对近景",
                revision=dict(
                    reason="把近景两株移到视线两侧",
                    moves=[["9.6.0", 38.5, 90.67], ["9.7.0", 59.5, 95.88]],
                ),
            )
        return dict(choice=choice, reading=reading, reason="依据两视图保留所选分布")


def simulate(choice="C", capture=None):
    run = Scheduler(Receipts(choice), "test")
    run.intent = dict(network="forbidden")
    source = site()
    layout = digest(canonical([source[0], source[1], source[3]]))
    root = run.delegate(None, "地表与生境分区", ["world"], layout)
    original = canonical(source)
    result = nature_trials.build(
        run, root, "不铺路，林下可望见溪水", *source, capture=capture
    )
    assert canonical(source) == original
    return run, source, result


def test_measured_revision_and_replay():
    run, (plan, shape, areas, seed), (updated, model, state) = simulate()
    assert run.repairs == 2
    assert [e["variant"] for e in run.events if e["event"] == "nature_observation"] == [
        "draft",
        "A",
        "B",
        "C",
    ]
    assert run.events[-1]["choice"] == "C"
    reports = run.model.stages[-1]["observations"]
    assert "C" not in run.model.stages[-2]["observations"]
    for view in ("plan", "person"):
        assert len({r[view]["rgbHash"] for r in reports.values()}) == 4
        assert all(
            sum(r[view]["visiblePx"].values()) == 320 * 192 for r in reports.values()
        )
    old, prior = land_regions.build(plan, shape, areas, seed)
    old.pack("terrain", "openland")
    asset, slots = model.pack("terrain", "openland")
    land_regions.unchanged(prior, state, "land1")
    solids(asset.mesh, geometry.validate_mesh(asset.mesh, len(slots)))
    assert state["measurements"] == prior["measurements"]
    assert not state["measurements"]["roads"] and not state["measurements"].get(
        "trailCells"
    )
    assert (
        updated[0]["detail"] == areas[0]["detail"]
        and updated[0]["habitat"]["extra"] == "preserved"
    )
    assert updated[1] == areas[1] and updated == state["areas"]
    replay, _ = land_regions.build(plan, shape, decode(canonical(updated)), seed)
    assert replay.pack("terrain", "openland")[0].id == asset.id
    assert run.events[-1]["result"] == digest(canonical([plan, shape, updated, seed]))
    layer = model.layers["land1"]
    for key, tree in old.layers["land1"].stand_trees.items():
        new = layer.stand_trees[key]
        delta = np.subtract(new.root, tree.root)
        assert (np.linalg.norm(delta) > 0) == (key in reports["C"]["rootsM"])
        for color, j in tree.blocks:
            v, f, n = old.layers["land1"].blocks[color][j]
            w, g, o = layer.blocks[color][j]
            assert np.allclose(v + delta, w, atol=1e-6, rtol=0)
            assert np.array_equal(f, g) and np.array_equal(n, o)
    for attr, keep in [("hue", True), ("spread", False)]:
        after = deepcopy(updated[0])
        stand_design.revise(updated[0], after, {attr: "warm" if keep else 0.48})
        assert ("relocation" in after["habitat"]) == keep


@pytest.mark.parametrize("choice", ["draft", "invalid", "skip"])
def test_retain_and_rollback(choice):
    run, source, (areas, model, state) = simulate(choice)
    assert run.events[-1]["choice"] == "draft"
    assert areas is source[2] and model.state is state
    if choice == "skip":
        assert len(run.calls) == 1
    if choice == "invalid":
        assert any(e["event"] == "plan_fallback" for e in run.events)


def test_adopt_an_earlier_variant_despite_lower_water_visibility():
    run, _, (areas, _, _) = simulate("B")
    variants = run.model.stages[-1]["observations"]
    assert (
        variants["B"]["person"]["visiblePx"]["water"]
        < variants["C"]["person"]["visiblePx"]["water"]
    )
    assert areas[0]["habitat"]["relocation"] == variants["B"]["relocation"]


def test_skip_stale_scope_and_legacy():
    run = Scheduler(Receipts(), "test")
    root = run.delegate(None, "地表与生境分区", ["world"], "stale")
    p, shape, areas, seed = site()
    for protocol in (stand_design.VERSION, "Habitat-1"):
        rows, _, _ = nature_trials.build(
            run, root, "", p, dict(shape, landDesign=protocol), areas, seed
        )
        assert rows is areas
    assert not run.calls
    assert run.events[-1]["choice"] == "draft"


def test_exclusions_and_slope():
    p, shape, areas, seed = site(True)
    surface, state = land_regions.build(p, shape, areas, seed)
    layer = surface.layers["land1"]
    stations = nature_views.stations(surface.layers, True)
    assert any(s[7] for s in stations)
    assert state["measurements"]["trailCells"]
    k, t = next(iter(layer.stand_trees.items()))
    trail = next(iter(layer.trail_stations.values()))[4]
    for xy in [trail[:2], stations[0][2:4], [41, 20], t.root[:2], [1, False]]:
        row = dict(id=k, fromM=list(t.root), toXYM=list(xy))
        with pytest.raises(Invalid):
            nature_space.relocate(
                layer, dict(version=nature_space.VERSION, trees=[row]), p["size"]
            )
    row = dict(id=k, fromM=[0, 0, 0], toXYM=[31, 102])
    with pytest.raises(Invalid, match="原树已变化"):
        nature_space.relocate(
            layer, dict(version=nature_space.VERSION, trees=[row]), p["size"]
        )
    for u in (0.23, 0.78):
        for v in (0.12, 0.43, 0.58, 0.87):
            pt = watershed.surface(next(iter(layer.stand_cells.values())), u, v)
            assert nature_space.anchor(layer.stand_cells, pt[:2]) == pytest.approx(pt)


def shore_pair():
    p, shape, areas, seed = site(True)
    shape = watershed.bind(p, dict(shape, bankAreas=["forest"]))
    areas[0]["detail"]["cover"] = "grass"
    survey = {}
    open_land.landscape(p, shape, areas, seed, survey=survey)
    areas[0]["habitat"] = stand_design.check(
        dict(recipe(), heightM=9, understory="none"), survey[0], False
    )
    before, _ = land_regions.build(p, shape, areas, seed)
    rows = deepcopy(areas)
    tree = before.layers["land1"].stand_trees["9.6.0"]
    rows[0]["habitat"]["relocation"] = dict(
        version=nature_space.VERSION,
        trees=[dict(id="9.6.0", fromM=list(tree.root), toXYM=[38.5, 90.67])],
    )
    after, _ = land_regions.build(p, shape, rows, seed)
    return before, after


def test_trail_shore_and_every_unselected_block_survive_rebuild():
    before, after = shore_pair()
    counts = before.state["measurements"]
    assert counts["trailSegments"] and counts["shoreStems"] and counts["shoreStones"]
    assert after.state["measurements"] == counts
    assert before.layers["land1"].trail_stations == after.layers["land1"].trail_stations
    selected = set(before.layers["land1"].stand_trees["9.6.0"].blocks)
    for path, layer in before.layers.items():
        edited = after.layers[path]
        assert layer.blocks.keys() == edited.blocks.keys()
        for color, blocks in layer.blocks.items():
            for i, (old, new) in enumerate(
                zip(blocks, edited.blocks[color], strict=True)
            ):
                changed = path == "land1" and (color, i) in selected
                assert np.array_equal(old[0], new[0]) != changed
                assert np.array_equal(old[1], new[1]) and np.array_equal(old[2], new[2])
