"""LowDensity-1. Simulated E receipts, real LandRegions-2 meshes, ENU metres."""

from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace

import pytest

from tests.test_spatial_land import area
from tests.test_stands import recipe
from wb import land_regions, nature_low, stand_design
from wb.common import Invalid, canonical, decode
from wb.tasks import Scheduler


def source():
    a, b = area("forest", "west", 0.04), area("meadow", "east", 0.96)
    a["detail"].update(path=False, cover="shrubs", trees="mixed")
    b["detail"].update(path=False, trees="none", rocks=0)
    a["habitat"] = stand_design.check(recipe(), [[1, 6, 6], [2, 6, 110]], False)
    a["habitat"]["extension"] = "retained"
    plan = dict(
        size=[168, 144, 50],
        axis="x",
        form="plain",
        water="pond",
        areas=[
            {k: v for k, v in row.items() if k not in ("detail", "habitat")}
            for row in (a, b)
        ],
    )
    shape = dict(rise=0.25, bend=0.14, width=0.08, landDesign=stand_design.VERSION)
    return dict(plan=plan, shape=shape, areas=[a, b], seed=55)


def test_separate_clump_budgets_replay_and_inverse():
    src = source()
    baseline = canonical(src)
    original, _ = land_regions.build(**src, audit_low=0)
    a = src["areas"][0]
    for key in ("cover", "understory"):
        for ratio, direction in [(1.4, "increase"), (0.57, "decrease")]:
            low = nature_low.revise(a, {key: ratio}, [key], direction)
            reopened = decode(canonical(dict(src, areas=[low, src["areas"][1]])))
            model, state = land_regions.build(**reopened, audit_low=0)
            nature_low.verify(
                nature_low.measure(original, 0),
                nature_low.measure(model, 0),
                [key],
                direction,
            )
            assert state["areas"][0]["habitat"]["extension"] == "retained"
            assert state["areas"][0]["habitat"]["centers"] == a["habitat"]["centers"]
            inverse = "decrease" if direction == "increase" else "increase"
            assert nature_low.revise(low, {key: 1}, [key], inverse) == a
    assert canonical(src) == baseline


def test_legacy_shrubs_are_an_exact_subset_after_growth():
    src = source()
    a, b = src["areas"]
    new = nature_low.revise(a, {"cover": 1.45}, ["cover"], "increase")

    def shrubs(area):
        model, _ = land_regions.build(**dict(src, areas=[area, b]), audit_low=0)
        mesh = model.layers["land1"]
        return {
            (c, mesh.blocks[c][i][0].tobytes())
            for (c, i), role in mesh.low_blocks.items()
            if role == "cover"
        }

    assert shrubs(a) < shrubs(new)


def test_dry_flowers_reject_missing_solids_and_falsified_counts():
    src = source()
    src["plan"]["water"] = "none"
    a, b = src["areas"]
    a["detail"]["cover"] = "flowers"
    a["habitat"]["understory"] = "none"
    original, _ = land_regions.build(**src, audit_low=0)
    new = nature_low.revise(a, {"cover": 0.54}, ["cover"], "decrease")
    model, state = land_regions.build(**dict(src, areas=[new, b]), audit_low=0)
    nature_low.verify(
        nature_low.measure(original, 0),
        nature_low.measure(model, 0),
        ["cover"],
        "decrease",
    )
    row = state["measurements"]["regions"][0]
    row["flowersClumps"] += 1
    with pytest.raises(Invalid, match="丛数"):
        nature_low.measure(model, 0)
    row["flowersClumps"] -= 1
    model.layers["land1"].low_blocks.popitem()
    with pytest.raises(Invalid, match="丛数"):
        nature_low.measure(model, 0)


def test_reject_same_count_pose_identity_crown_or_terrain_change():
    src = source()
    original, _ = land_regions.build(**src, audit_low=0)
    before = nature_low.measure(original, 0)
    a, b = src["areas"]
    low = nature_low.revise(a, {"cover": 1.4}, ["cover"], "increase")
    model, _ = land_regions.build(**dict(src, areas=[low, b]), audit_low=0)
    layer = model.layers["land1"]
    trees = layer.stand_trees
    key, tree = next(iter(trees.items()))

    def check(reason):
        with pytest.raises(Invalid, match=reason):
            nature_low.verify(
                before, nature_low.measure(model, 0), ["cover"], "increase"
            )

    trees["other"] = trees.pop(key)
    check("ids")
    del trees["other"]
    trees[key] = replace(tree, root=(5, 4, 3))
    check("poses")
    trees[key] = tree
    color, i = tree.blocks[-1]
    v, f, n = layer.blocks[color][i]
    layer.blocks[color][i] = (v + 0.02, f, n)
    check("treeMeshes")
    layer.blocks[color][i] = (v, f, n)
    herb = next(ref for ref, role in layer.low_blocks.items() if role == "understory")
    c, j = herb
    v, f, n = layer.blocks[c][j]
    layer.blocks[c][j] = (v + 0.01, f, n)
    check("understory")
    layer.blocks[c][j] = (v, f, n)
    layer.box("olive", (1, 1, 1), [1, 1, 1])
    check("fixed")


class Receipts:
    ready = habitat_design = True

    def __init__(self, layer="both"):
        self.layer = layer
        self.actions = []

    def request(self, role, action, guide, ctx, rec):
        assert role == "E"
        self.actions.append(action)
        if action == "propose":
            return dict(
                layer=self.layer,
                direction="increase" if self.layer == "both" else "none",
                quote="加密",
                reason="独立调整两种低层",
            )
        assert ctx["targets"] == ["cover", "understory"]
        if len(self.actions) == 2:
            return dict(growth={"zones": []})
        if len(self.actions) == 3:
            return dict(cover=1.00000001, understory=1.00000001)
        return dict(cover=1.4, understory=1.38)


def test_edit_locks_before_repair_and_protects_saved_asset():
    src = source()
    model, old = land_regions.build(**src)
    asset, slots = model.pack("terrain", "openland")
    obj = dict(
        id="floor_0001",
        geometry=dict(landRegions=old),
        assetRef=asset.id,
        materialSlots=slots,
    )
    data = dict(settings=dict(parametric=src, layoutRef="0" * 64), materials=[])
    flow = SimpleNamespace(assets={asset.id: asset}, confirm=lambda _: True)

    def run(layer="both"):
        flow.run = Scheduler(Receipts(layer), "test")
        return land_regions.edit(flow, "加密低层", data, obj, "land1")

    prior = deepcopy(obj)
    with pytest.raises(Invalid, match="无法独立"):
        run("unsupported")
    assert obj == prior and flow.run.model.actions == ["propose"]
    obj["materialSlots"] = slots[::-1]
    with pytest.raises(Invalid, match="源实物"):
        run()
    obj["materialSlots"] = slots
    assert obj == prior
    scene, changed = run()
    assert changed and flow.run.model.actions == ["propose", "build", "build", "build"]
    audit = flow.component_evidence["lowDensity"]
    assert (
        audit["sourceAsset"] == asset.id and audit["candidateAsset"] == obj["assetRef"]
    )
    assert set(audit["protectedRegions"]) == {"water", "land2"}
    assert audit["before"]["treeMeshes"] == audit["after"]["treeMeshes"]
    state = decode(canonical(obj["geometry"]["landRegions"]))
    replay, _ = land_regions.build(**dict(src, areas=state["areas"]))
    assert replay.pack("terrain", "openland")[0].id == obj["assetRef"] != asset.id
    assert asset.id in scene.assets
    for path in ("water", "land2"):
        changed_neighbor = deepcopy(state)
        changed_neighbor["signatures"][path] = "0" * 64
        with pytest.raises(Invalid, match="其他分区"):
            land_regions.unchanged(old, changed_neighbor, "land1")


def test_legacy_region_and_water_edits_keep_their_build_contracts():
    class Legacy:
        ready = True

        def request(self, role, action, guide, ctx, rec):
            if action == "propose":
                assert ctx["lowLayers"] == []
                return dict(
                    layer="region", direction="none", quote="石块", reason="调石块"
                )
            if "color" in ctx["current"]:
                return dict(color="navy", problem="")
            return dict(
                use="forest", detail=dict(ctx["current"]["detail"], rocks=1), problem=""
            )

    src = source()
    del src["areas"][0]["habitat"]
    model, old = land_regions.build(**src)
    asset, slots = model.pack("terrain", "openland")
    obj = dict(
        id="floor_0001",
        geometry=dict(landRegions=old),
        assetRef=asset.id,
        materialSlots=slots,
    )
    data = dict(settings=dict(parametric=src, layoutRef="0" * 64), materials=[])
    flow = SimpleNamespace(assets={asset.id: asset}, confirm=lambda _: True)
    for path, text, count in (("land1", "增加石块", 2), ("water", "加深水色", 1)):
        flow.run = Scheduler(Legacy(), "test")
        prior = obj["geometry"]["landRegions"]
        land_regions.edit(flow, text, data, obj, path)
        assert (
            len(flow.run.calls) == count and "lowDensity" not in flow.component_evidence
        )
        land_regions.unchanged(prior, obj["geometry"]["landRegions"], path)


def test_refuse_unsupported_stand_wrong_direction_and_missing_layer():
    src = source()
    a = src["areas"][0]
    for row in (
        dict(cover=1.2, growth={}),
        dict(cover=0.9),
        dict(cover=True),
        dict(cover=5),
    ):
        with pytest.raises(Invalid):
            nature_low.revise(a, row, ["cover"], "increase")
    a = nature_low.revise(a, dict(cover=1.16), ["cover"], "increase")
    src["areas"][0] = a
    for patch in (dict(path=True), dict(trees="palm"), dict(cover="none")):
        bad = deepcopy(src)
        bad["areas"][0]["detail"].update(patch)
        with pytest.raises(Invalid, match="独立复现"):
            land_regions.build(**bad)
    with pytest.raises(Invalid, match="独立复现"):
        land_regions.build(**src, version=land_regions.LEGACY)
    src["plan"]["water"] = "stream"
    with pytest.raises(Invalid, match="独立复现"):
        land_regions.build(**src)
