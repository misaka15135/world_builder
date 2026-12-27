"""Offline RoomPose-1 and Carry-1 invariants, WIR-C2 ENU m."""

from copy import deepcopy

import numpy as np
import pytest

from wb import primary_carry as carry
from wb import primary_layout as layout
from wb import primary_pair as pair
from wb.common import Invalid, canonical
from wb.primary_geometry import subjects
from wb.scene import table

from .test_mas_assetlib_scene import sample
from .test_primary_assets import room

stock = sample


def test_bound_finish_uses_original_vertices_and_only_refreshes_parent_hash():
    from types import SimpleNamespace

    from wb.common import digest
    from wb.component_edit import refresh_support
    from wb.geometry import Asset
    from wb.scene import Scene

    v = room()
    obj = table(v.data["objects"])["desk"]
    mesh = dict(
        positions=[0, 0, 0, 1, 0, 0, 0, 1, 0],
        indices=[0, 1, 2],
        components=dict(spans={"unit": [0, 3]}),
        parts=[dict(slot=0)],
    )
    src = Asset(mesh, "test", {})
    candidate = Asset(
        dict(
            mesh, positions=[0, 0, 1e-7, *mesh["positions"][3:]], parts=[dict(slot=1)]
        ),
        "test",
        {},
    )
    obj.update(assetRef=src.id, geometry=dict(architecture=dict(sizeM=[1, 1, 1])))
    child = dict(
        id="ext",
        parentId="desk",
        geometry=dict(external=dict(support=dict(host="desk", assetRef=src.id))),
        transform={"xy": [1, 2]},
    )
    v.data["objects"].append(child)
    old = deepcopy(v.data)
    shape = SimpleNamespace(
        index=SimpleNamespace(paths=["unit"]), cells=[["L", "x", "a", 1]]
    )
    args = (v.data, obj, src, candidate, shape, shape)
    with pytest.raises(Invalid):
        refresh_support(*args, {"unit": {"size": [1, 2, 3]}})
    before = digest(canonical(obj))
    asset, updated = refresh_support(*args, {"unit": {"color": "red"}})
    assert updated and asset.mesh["positions"] == src.mesh["positions"]
    obj["assetRef"] = asset.id
    row = Scene(
        v.data,
        v.assets,
        support_refresh=dict(host="desk", before=before, after=digest(canonical(obj))),
    )
    assert row.diff(old, "desk") == ["desk", "ext"]
    child["transform"]["xy"][0] = 3
    with pytest.raises(Invalid):
        row.diff(old, "desk")


def test_room_members_follow_kept_accessories_in_later_rooms():
    from types import SimpleNamespace

    from wb import components

    c = SimpleNamespace(
        cells=list("abcdefg"),
        index=SimpleNamespace(paths=list("ABCDEFG")),
        room_parts={"r1": [1, 2, 3], "r2": [4], "r3": [5, 6]},
    )
    components._compact(c, [0, 1, 3, 5, 6])
    assert c.cells == list("abdfg")
    assert c.index.paths == list("ABDFG")
    assert c.room_parts == {"r1": [1, 2], "r2": [], "r3": [3, 4]}
    with pytest.raises(Invalid):
        components._compact(c, [1, 1])


@pytest.mark.parametrize(
    "side,reverse", [("E", "W"), ("N", "S"), ("S", "N"), ("W", "E")]
)
def test_explicit_pair_relation_rotates_both_tagged_fronts(side, reverse):
    site = dict(boundsXY_M=[0, 0, 9, 9])
    rows = dict(
        a=dict(sizeM=[1.2, 0.5, 0.9], site=site, front="N"),
        b=dict(sizeM=[0.7, 0.8, 1.5], site=site, front="N"),
    )
    op = dict(base="a", peer="b", facing="both", gapM=0.47, side=side)
    draft = pair.measure(rows, [], op)
    assert (
        draft["poses"]["a"]["face"] == side and draft["poses"]["b"]["face"] == reverse
    )
    assert all(p["towardPeer"] for p in draft["poses"].values())
    with pytest.raises(Invalid, match="横偏"):
        pair.measure(rows, [], dict(op, offsetM=3))
    single = pair.measure(rows, [], dict(op, facing="peer", baseFace="W"))
    assert (
        single["poses"]["a"]["face"] == "W" and single["poses"]["b"]["face"] == reverse
    )
    rows["a"]["front"] = "unknown"
    with pytest.raises(Invalid, match="转角"):
        pair.measure(rows, [], op)
    blind = pair.measure(rows, [], dict(op, baseTurn=180))
    assert blind["poses"]["a"]["face"] == "unknown"


def test_layout_review_does_not_retry_valid_veto():
    from types import SimpleNamespace

    from wb.model import InvalidReviewReply

    calls = []
    events = []
    data = {"case": "unmoved"}
    invalid = dict(issues="not an array")
    veto = {"pass": False, "issues": ["blocked"]}
    replies = [invalid, veto, invalid, invalid]

    def ask(role, action, guide, evidence):
        calls.append(evidence)
        return replies.pop(0)

    def log(name, **info):
        events.append(name)

    run = SimpleNamespace(ask=ask, log=log)
    assert layout.review(run, "", data) == veto
    assert calls == [data, data] and events == ["layout_format_retry"]
    with pytest.raises(InvalidReviewReply):
        layout.review(run, "", data)
    assert len(calls) == 4


def test_fixed_low_items_constrain_measurement_but_overhead_items_do_not():
    from wb.geometry import Asset, basic
    from wb.scene import empty_object

    value = room()
    spec = dict(size=[1, 1, 0.02])
    thin = Asset(basic("box", spec), "box", spec)
    value.assets[thin.id] = thin
    for name, z in [("low", 0), ("overhead", 4)]:
        item = empty_object(name, name, "item_prop", "world", [4, 4, z])
        item.update(
            geometry={"type": "mesh"}, assetRef=thin.id, materialSlots=["white"]
        )
        value.data["objects"].append(item)
    rows = subjects(value, ["desk", "low", "overhead"])
    assert len(rows) == 1
    block = [
        r for r in layout.occupied(value, rows) if r["basis"] == "fixed item envelope"
    ]
    assert [r["id"] for r in block] == ["low"]
    assert np.allclose(np.subtract(block[0]["maxM"], block[0]["minM"]), spec["size"])
    assert "m1" in layout.conflict_report(
        rows, [dict(id="m1", xyM=[4, 4], turn=0)], block
    )


def test_pair_menu_commits_to_location_after_measurement():
    assert pair.stage(None)[1] == ["measure", "keep"]
    assert pair.stage(dict(ranges={}))[1] == ["measure", "keep"]
    assert pair.stage(dict(ranges={"r1": [[0, 0], [1, 1]]}))[1] == [
        "place",
        "revise",
        "keep",
    ]


def test_crossing_use_band_is_rejected_before_choosing_any_position():
    site = dict(boundsXY_M=[0, 0, 8, 6])
    rows = dict(
        a=dict(sizeM=[1, 1, 1], site=site, front="S"),
        b=dict(sizeM=[1, 1, 1], site=site, front="S"),
    )
    op = dict(base="a", peer="b", side="N", baseFace="N", peerFace="S", gapM=0.05)
    with pytest.raises(Invalid, match="换落点无效"):
        pair.measure(rows, [], op)
    assert pair.measure(rows, [], dict(op, gapM=0.4))["ranges"]
    assert pair.measure(rows, [], dict(op, baseFace="E", peerFace="E"))["ranges"]
    assert pair.measure(rows, [], dict(op, offsetM=1.2))["ranges"]


def test_second_camera_tracks_measured_front_not_subject_name():
    from wb.assetlib_primary import paired_views

    assert paired_views("iso", "S", 180) == ["iso", "north"]
    assert paired_views("front", "W", 90) == ["front", "iso"]
    assert paired_views("side", "unknown", 0) == ["side", "front"]


def test_unknown_face_requires_relative_turn_even_when_absolute_goal_provided():
    rows = dict(a=dict(front="unknown"), b=dict(front="N"))
    op = dict(base="a", peer="b", baseFace="E", peerFace="N")
    assert pair.unresolved(rows, op) == dict(baseTurn="a")
    assert not pair.unresolved(rows, dict(op, baseTurn=0))
    assert pair.unresolved(rows, dict(op, baseTurn=False))


def test_relative_evidence_signed_and_unknown():
    data = dict(
        a=dict(xyM=[0, 1], sizeM=[1, 2, 3], front="E"),
        b=dict(xyM=[1.5, 1], sizeM=[1, 1, 2], front="W"),
    )
    relation = pair.relation(data, data)
    assert all(m["aligned"] and m["axialGapM"] == 0.5 for m in relation.values())
    data["b"].update(front="unknown", xyM=[1.5, 2])
    relation = pair.relation(data, data)
    assert not relation["a"]["aligned"] and relation["b"] == {"front": "unknown"}


def test_blocked_moves_report_actual_piece_and_valid_ranges():
    site = dict(boundsXY_M=[0, 0, 7, 4])
    rows = dict(
        a=dict(boundsM=[[0, 0, 0], [1, 0.6, 1]], sizeM=[1, 0.6, 1], site=site),
        b=dict(boundsM=[[3, 3, 0], [4, 4, 1]], sizeM=[1, 1, 1], site=site),
    )
    protected = [dict(minM=[2, 0, 0], maxM=[3, 2, 1])]
    moves = [dict(id="a", xyM=[2.6, 1], turn=90), dict(id="b", xyM=[3.6, 3.1], turn=0)]
    feedback = layout.conflict_report(rows, moves, protected)
    assert list(feedback) == ["a"] and feedback["a"]["blockedBy"] == ["reserve1"]
    ranges = feedback["a"]["xyRangesM"]
    assert ranges
    for p in ranges:
        for xy in p:
            assert not layout.conflict_report(
                rows, [dict(moves[0], xyM=xy), moves[1]], protected
            )


def test_pair_ranges_preserve_declared_relation_and_aisle():
    site = dict(boundsXY_M=[0, 0, 5, 5])
    rows = dict(
        a=dict(sizeM=[1.6, 0.85, 0.8], site=site, front="E"),
        b=dict(sizeM=[0.75, 0.75, 1.2], site=site, front="W"),
        c=dict(boundsM=[[0.2, 3.4, 0], [1, 4, 1]]),
    )
    constraints = [dict(minM=[2, 0, 0], maxM=[3, 1.6, 2])]
    order = dict(base="a", peer="b", baseFace="S", peerFace="N", side="S", gapM=0.5)
    plan = pair.measure(rows, constraints, order)
    assert plan["ranges"]
    for region in plan["ranges"]:
        x, y = pair.place(plan, dict(region=region, uv=[0.5, 0.5]))
        assert x["turn"] == 270 and y["turn"] == 270
        assert np.isclose(x["xyM"][0], y["xyM"][0])
        assert np.isclose(x["xyM"][1] - y["xyM"][1], 1.675)
        for m in [x, y]:
            assert not (2 <= m["xyM"][0] <= 3 and m["xyM"][1] < 1.6)
    with pytest.raises(Invalid):
        pair.place(plan, dict(region=region))
    with pytest.raises(Invalid):
        pair.measure(rows, constraints, dict(order, base="x"))


def test_lower_island_carries_handle_but_not_frame():
    boxes = {
        k: np.array(b)
        for k, b in dict(
            base=[[0, 0, 0.19], [1, 0.6, 0.25]],
            body=[[0.2, 0.1, 0.25], [0.5, 0.4, 0.5]],
            tab=[[0.25, 0.06, 0.3], [0.4, 0.1, 0.35]],
            leg=[[0, 0, 0], [0.09, 0.09, 0.8]],
            top=[[0, 0, 0.8], [1, 0.6, 0.9]],
        ).items()
    }
    loose = carry.under_shelf(boxes, 0.9, {k: dict(name=k) for k in boxes})
    assert len(loose) == 1 and set(loose["s1"]["paths"]) == {"body", "tab"}


def test_separate_shells_keep_connected_prisms():
    xyz = np.array(
        [[0, 0, 0], [1, 1, 0], [0.7, 0, 1], [2, 2, 2], [3, 2, 3], [2, 3, 2]],
        dtype=float,
    )
    boxes = list(carry.prisms(dict(indices=[0, 1, 2, 3, 4, 5]), xyz))
    assert len(boxes) == 2 and np.allclose(boxes[0][1], [1, 1, 1])
    assert len(list(carry.prisms(dict(indices=[0, 1, 2, 3, 4, 5, 1, 2, 3]), xyz))) == 1
    with pytest.raises(Invalid):
        list(carry.prisms(dict(indices=[0, 1, 5]), np.zeros_like(xyz)))


def test_revision_has_an_explicit_base():
    actions = [dict(id="m2", xyM=[3, 1], turn=90), dict(id="m4", xyM=[6, 2], turn=0)]
    change = layout.amend(actions, dict(moves=[dict(id="m2", turn=180)], undo=["m4"]))
    assert change == [dict(id="m2", xyM=[3, 1], turn=180)]
    assert actions[0]["turn"] == 90
    with pytest.raises(Invalid):
        layout.amend(actions, dict(undo=["absent"]))
    evidence = "上部遮挡，开口在背侧。" * 90
    assert layout.observed(dict(observation=evidence)) == evidence


def test_ranges_respect_neighbors_and_require_agent_choice():
    row = dict(
        sizeM=[2, 1, 0.7],
        transfer=dict(
            groups={"a": dict(relativeXY_M=[[-0.24, -0.25], [0.24, 0.01]])},
            loose=dict(
                a=dict(sizeM=[0.8, 0.15, 0.04]), b=dict(sizeM=[0.71, 0.11, 0.02])
            ),
        ),
    )
    loose = row["transfer"]["loose"]
    ranges = carry.regions(row, {}, [])
    assert ranges
    for key, h in ranges.items():
        r = np.asarray(loose[h["bottom"]]["sizeM"][:2]) / 2
        for point in h["xyM"]:
            assert not (
                np.all(point + r > [-0.24, -0.25]) and np.all(point - r < [0.24, 0.01])
            )
            assert np.all(np.abs(point) + r < [1, 0.5])
    ref = next(k for k, x in ranges.items() if x["bottom"] == "a")
    op = dict(ids=["b", "a"], region=ref, order="wideFirst")
    with pytest.raises(Invalid):
        carry.resolve_stack(op, ranges, loose, loose)
    resolved = carry.resolve_stack(dict(op, uv=[0.3, 0.1]), ranges, loose, loose)
    assert resolved["ids"] == ["a", "b"] and carry.regions(row, {}, [resolved]) == {}
    with pytest.raises(Invalid):
        carry.resolve_stack(dict(op, uv=[1.1, 0]), ranges, loose, loose)
    with pytest.raises(Invalid):
        carry.resolve_stack(dict(op, ids=["b"], uv=[0.5, 0.5]), ranges, loose, loose)


def test_center_and_quarter_turn():
    v = room()
    table(v.data["objects"])["desk"]["transform"]["scale"][0] = 0.2
    old = canonical(v.data)
    pool = subjects(v, ["desk"])
    proposal = layout.trial(v, pool, [dict(id="m1", xyM=[15, 4], turn=90)])
    found = layout.describe(proposal, subjects(proposal, ["desk"]))["m1"]
    size = pool["m1"]["sizeM"]
    assert found["sizeM"] == [size[1], size[0], size[2]]
    assert found["xyM"] == [15, 4]
    assert proposal.diff(v.data) == ["desk"] and old == canonical(v.data)
    with pytest.raises(Invalid, match="原稿变化"):
        layout.trial(proposal, pool, [dict(id="m1", xyM=[16, 4], turn=0)])


@pytest.mark.parametrize(
    "k,xy,angle", [("m1", [0, 1], 0), ("m1", [1, 1], 30), ("m2", [2, 3], 90)]
)
def test_refuse_unmeasured_layout(k, xy, angle):
    v = room()
    old = canonical(v.data)
    with pytest.raises(Invalid):
        layout.trial(v, subjects(v, ["desk"]), [dict(id=k, xyM=xy, turn=angle)])
    assert old == canonical(v.data)


def test_tagged_selection_original_and_query(stock):
    cat, _ = stock
    h = cat.search()["hits"][0]
    note = dict(mesh=h["geometrySHA256"], front="E", traits=["层板", "开放式"])
    cat.annotate({h["ref"]: note})
    item = next(x for x in cat.search("敞开 tiers")["hits"] if x["ref"] == h["ref"])
    assert item["recordSHA256"] == h["recordSHA256"]
    assert cat.inspect([h["ref"]])["candidates"][0]["facets"] == note
    for bad in [
        dict(front="bad"),
        dict(mesh="wrong"),
        dict(traits=["unknown message"]),
    ]:
        with pytest.raises(Invalid):
            cat.annotate({h["ref"]: dict(note, **bad)})
    assert cat.inspect([h["ref"]])["candidates"][0]["facets"] == note


def test_support_and_linked_stack():
    p = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0.5, 0.5, -0.1]])
    patch = carry.surface(p, np.array([[0, 1, 2], [2, 3, 0], [4, 2, 3]]), 0)
    assert patch.area == 1
    boxes = dict(
        x=np.array([[0, 0, 0.5], [0.2, 0.2, 0.6]]),
        y=np.array([[0, 0, 0.6], [0.1, 0.2, 0.62]]),
        z=np.array([[0.5, 0, 0.5], [0.6, 0.1, 0.6]]),
    )
    assert carry.clusters(boxes) == [["x", "y"], ["z"]]


def test_ordered_loose_parts_and_unchanged_source():
    v = room()
    row = subjects(v, ["desk"])["m1"]
    row["transfer"] = dict(
        topM=0.4,
        groups=dict(
            a=dict(relativeXY_M=[[-0.2, -0.2], [-0.08, -0.1]], paths=["abc", "xyz"])
        ),
        loose=dict(
            s1=dict(path="t", sizeM=[0.14, 0.12, 0.1], center=[0.2, 0.2, 0.1]),
            s2=dict(path="r", sizeM=[0.1, 0.1, 0.1], center=[0.4, 0.2, 0.1]),
        ),
    )
    before = deepcopy(row)
    with pytest.raises(Invalid, match="独立件"):
        carry.offsets(v, row, {})
    with pytest.raises(Invalid, match="上层"):
        carry.offsets(v, row, {}, [dict(ids=["s2", "s1"], xyM=[0.1, 0.1])])
    with pytest.raises(Invalid, match="重叠"):
        carry.offsets(v, row, {}, [dict(ids=["s1", "s2"], xyM=[-0.15, -0.16])])
    with pytest.raises(Invalid, match="超出"):
        carry.offsets(v, row, dict(a=[1, 1]))
    shifts, chains = carry.offsets(
        v, row, dict(a=[0.02, 0]), [dict(ids=["s1", "s2"], xyM=[0.1, 0.1])]
    )
    assert shifts["abc"] == shifts["xyz"] and chains == [["t", "r"]]
    assert (
        row == before
        and table(v.data["objects"])["desk"]["assetRef"] == row["sourceMesh"]
    )
