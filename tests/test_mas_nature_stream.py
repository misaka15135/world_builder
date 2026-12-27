"""LowDensity-1. Stream bank evidence on WIR-C2 solids, ENU metres."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_mas_nature_low import source
from wb import land_regions, nature_low, nature_space, open_land, watershed
from wb.common import Invalid, canonical, decode
from wb.tasks import Scheduler


def stream(wooded=True):
    src = source()
    a, b = src["areas"]
    src["plan"].update(water="stream", axis="y" if wooded else "x")
    src["shape"] = watershed.bind(
        src["plan"], dict(src["shape"], bankAreas=[a["name"]])
    )
    b["detail"]["path"] = True
    if not wooded:
        a["detail"].update(trees="none", cover="grass")
        a["use"] = src["plan"]["areas"][0]["use"] = "meadow"
    return src


def test_stream_wooded_or_treeless_rebuild_locks_fringe_and_neighbor():
    for wooded in (True, False):
        src = stream(wooded)
        a, b = src["areas"]
        original, old = land_regions.build(**src, audit_low=0)
        first = nature_low.measure(original, 0)
        assert bool(first["trees"]) == wooded
        rows = old["measurements"]["regions"]
        assert rows[0]["shoreStems"] and rows[0]["shoreStones"]
        assert rows[1]["trailLengthM"] and rows[1]["trailViewM"]
        asset = original.pack("terrain", "openland")[0]
        for ratio, direction in ((1.3, "increase"), (0.71, "decrease")):
            changed = nature_low.revise(a, {"cover": ratio}, ["cover"], direction)
            reopened = decode(canonical(dict(src, areas=[changed, b])))
            model, state = land_regions.build(**reopened)
            after = nature_low.measure(model, 0)
            nature_low.verify(first, after, ["cover"], direction)
            assert model.pack("terrain", "openland")[0].id != asset.id
            land_regions.unchanged(old, state, "land1")
            assert rows[1] == state["measurements"]["regions"][1]
            for k in ("shoreStems", "shoreStones", "rocks", "understoryClumps"):
                assert rows[0].get(k) == state["measurements"]["regions"][0].get(k)
            field = a["detail"]["cover"] + "Clumps"
            assert state["measurements"][field] == after["clumps"]["cover"]


def test_rebased_tree_refs_replay_an_existing_move():
    src = stream()
    first, _ = land_regions.build(**src)
    layer = first.layers["land1"]
    target = list(layer.stand_cells[10, 9][4][:2])
    a, b = src["areas"]
    a["habitat"]["relocation"] = dict(
        version=nature_space.VERSION,
        trees=[
            dict(
                id="10.9.0", fromM=list(layer.stand_trees["10.9.0"].root), toXYM=target
            )
        ],
    )
    prior, _ = land_regions.build(**src, audit_low=0)
    changed = nature_low.revise(a, {"cover": 0.52}, ["cover"], "decrease")
    after, _ = land_regions.build(**dict(src, areas=[changed, b]))
    assert after.layers["land1"].stand_trees["10.9.0"].root[:2] == pytest.approx(target)
    nature_low.verify(
        nature_low.measure(prior, 0),
        nature_low.measure(after, 0),
        ["cover"],
        "decrease",
    )


def test_reject_corrupt_bank_index_and_same_count_shore_change():
    src = stream(False)
    a, b = src["areas"]
    original, _ = land_regions.build(**src, audit_low=0)
    before = nature_low.measure(original, 0)
    v = nature_low.revise(a, {"cover": 1.4}, ["cover"], "increase")
    model, _ = land_regions.build(**dict(src, areas=[v, b]))
    layer = model.layers["land1"]
    c, j = next(r for r, role in layer.low_blocks.items() if role == "shore")
    verts, faces, normals = layer.blocks[c][j]
    layer.blocks[c][j] = (verts + 0.1, faces, normals)
    with pytest.raises(Invalid, match="岸边实物"):
        nature_low.verify(before, nature_low.measure(model, 0), ["cover"], "increase")

    # Break a recorded cursor between real landscape generation and isolation.
    prepared = nature_low.prepare(
        src["areas"], src["plan"], src["shape"], land_regions.VERSION, 0
    )
    layers = {}
    _, stats = open_land.landscape(
        src["plan"], src["shape"], prepared, src["seed"], layers=layers, trails=True
    )
    raw = layers["land1"]
    for _, start in raw.river_cells.values():
        start["lime"] = 10**6
    with pytest.raises(Invalid, match="岸物或地被"):
        nature_low.river_cover(raw, prepared[0], src["seed"], stats)


def test_reopened_trail_arrays_pass_only_when_coordinates_match():
    class Reply:
        ready = True

        def request(self, role, action, guide, ctx, rec):
            if action == "propose":
                return dict(
                    layer="understory",
                    direction="decrease",
                    quote="疏剪",
                    reason="只动草蕨",
                )
            assert ctx["targets"] == ["understory"]
            return dict(understory=0.6)

    src = stream(False)
    model, old = land_regions.build(**src)
    asset, slots = model.pack("terrain", "openland")
    saved = decode(canonical(old))
    assert saved["measurements"] != old["measurements"]
    obj = dict(
        id="floor_0001",
        geometry=dict(landRegions=saved),
        assetRef=asset.id,
        materialSlots=slots,
    )
    data = dict(settings=dict(parametric=src, layoutRef="0" * 64), materials=[])
    points = saved["measurements"]["regions"][1]["trailViewM"]
    x = points[0][0]
    points[0][0] += 0.001
    flow = SimpleNamespace(
        assets={asset.id: asset}, confirm=lambda _: True, run=Scheduler(Reply(), "test")
    )
    with pytest.raises(Invalid, match="步道实测"):
        land_regions.edit(flow, "疏剪", data, obj, "land1")
    assert obj["assetRef"] == asset.id
    points[0][0] = x
    flow.run = Scheduler(Reply(), "test")
    land_regions.edit(flow, "疏剪", data, obj, "land1")
    check = flow.component_evidence["lowDensity"]
    assert check["before"]["blocks"]["cover"] == check["after"]["blocks"]["cover"]
    assert len(flow.run.calls) == 2


def test_unknown_stream_profile_or_path_cannot_be_reinterpreted_as_a_bank():
    src = stream()
    changed = nature_low.revise(src["areas"][0], {"cover": 1.4}, ["cover"], "increase")
    for shape, path in (
        (dict(src["shape"], watershed="unknown"), False),
        (src["shape"], True),
    ):
        bad = deepcopy(src)
        bad["areas"][0] = deepcopy(changed)
        bad["areas"][0]["detail"]["path"] = path
        bad["shape"] = shape
        with pytest.raises(Invalid, match="路缘种植" if path else "河岸采样版本"):
            land_regions.build(**bad)
