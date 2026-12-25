"""C2.34. WIR-C2 geometry in local ENU metres, Blender binding and recovery."""

import math

import numpy as np
import pytest

from tests.test_furniture_brief import need, setup
from tests.test_massing import proposal
from wb import architecture, components, furniture_brief, geometry, interiors, open_land
from wb.common import Invalid
from wb.component_edit import preflight
from wb.scene import solids
from wb.urban import civic, envelope, section, waterfront


@pytest.mark.parametrize(
    "kind,count,size",
    [
        ("sails", 4, [24, 13, 32]),
        ("sails", 9, [16, 12, 9]),
        ("paddles", 6, [22, 8, 11]),
        ("paddles", 24, [11, 14, 26]),
        ("hoist", 3, [22, 14, 8]),
    ],
)
def test_physical_assemblies(kind, count, size):
    drive = dict(kind=kind, count=count, finish="oak")
    brief = section.check(
        dict(reason="本栋需要传动", body="auto", cap="auto", apparatus=drive)
    )
    rows = envelope.validate(section.fallback(brief), True)
    section.enforce(rows, brief)
    recipe = dict(rows[0], apparatus=dict(drive, version="Apparatus-1", sizeM=size))
    for mirror in (True, False):
        m = envelope.build(recipe, 3, mirror, compact=mirror)
        asset, slots = m.pack("mechanism")
        xyz = geometry.validate_mesh(asset.mesh, len(slots))
        solids(asset.mesh, xyz)
        assert np.max(abs(xyz[:, :2])) <= 0.500001
        assert xyz[:, 2].min() == 0 and xyz[:, 2].max() == 1
        if kind == "sails":
            assert len(m.blocks["linen"]) == count
            assert rows[0]["wings"][0][-1] == "taper"
        if kind == "paddles":
            assert "water" in slots
        if kind != "hoist":
            # The axle cap is round in metres, independently of the unit envelope.
            v = m.blocks["bronze"][0][0] * size
            assert np.ptp(v[:, 0]) == pytest.approx(np.ptp(v[:, 2]), abs=0.0001)


@pytest.mark.parametrize("bad", [True, 0, 13, 2.2])
def test_bad_drive(bad):
    row = dict(
        reason="构造依据",
        body="auto",
        cap="auto",
        apparatus=dict(kind="sails", count=bad, finish="oak"),
    )
    with pytest.raises(Invalid):
        section.check(row)


def test_section_not_a_chimney():
    brief = dict(
        reason="检修",
        body="auto",
        cap="auto",
        apparatus=dict(kind="sails", count=5, finish="oak"),
    )
    with pytest.raises(Invalid):
        section.enforce(
            envelope.validate(proposal([50, 50, 100, 100, 100, "rim", "flue"]), True),
            brief,
        )
    with pytest.raises(Invalid):
        section.check(dict(brief, body="flue", cap="rim"))
    assert "apparatus" not in section.check(
        dict(body="auto", cap="auto", reason="普通住宅")
    )


def test_waterfront_respects_plot_and_real_river():
    net = dict(terrain=dict(waterM=4), centerM=[[0, 40], [100, 40]])
    assert waterfront.working_face(net, [100, 90, 45], 30, 22, 8) == math.pi
    assert waterfront.working_face(net, [100, 90, 45], 30, 52, 8) == 0
    net["terrain"]["waterM"] = 0
    assert waterfront.working_face(net, [100, 90, 45], 30, 22, 8) == 0


def test_yard_transfer_requires_evidence_of_its_own():
    text = "封闭厂房和露天作业场"
    areas = [
        dict(use="yard", name=k, quote=text, zone="free")
        for k in ["封闭厂房", "露天作业场"]
    ]
    row = dict(buildings=["露天作业场"], coast="")
    with pytest.raises(Invalid):
        open_land.ownership(row, areas, {}, text, verify_cover=True)
    row["covers"] = [
        dict(name="露天作业场", quote="封闭厂房", reason="独立有顶生产空间")
    ]
    with pytest.raises(Invalid):
        open_land.ownership(row, areas, {}, text, verify_cover=True)
    row["covers"][0]["name"] = row["buildings"][0] = "封闭厂房"
    kept, moved, _ = open_land.ownership(row, areas, {}, text, verify_cover=True)
    assert kept == areas[1:] and moved[0]["name"] == "封闭厂房"


def test_route_candidate_tracks_actual_water():
    for wet in (0, 4):
        _, candidate = civic.route_candidate({"rural": {"homes": 5}}, dict(waterM=wet))
        assert candidate["bridges"] == int(bool(wet))
        with pytest.raises(Invalid, match="bridges"):
            civic.prepare(
                {}, [], dict(waterM=wet), dict(candidate, bridges=int(not wet))
            )


def machinery():
    recipe = setup([])
    recipe["plan"]["sides"] = 4
    mounts = ["winch", "gears", "none"]
    row = ["装配间", 5, "oak", "paired", ["workbench"], [3], "wide", mounts]
    rooms = interiors.divide(
        1,
        "装配",
        dict(level=1, north=[row], south=[]),
        interiors.space(recipe["sizeM"], "east", 2),
        recipe["interiorStudy"],
    )
    recipe["subdivision"]["level1"] = rooms
    return recipe


def test_station_measurement_and_assignment():
    recipe = machinery()
    rooms = recipe["subdivision"]["level1"]
    items = [
        dict(need("workbench", "any"), mount="gears"),
        dict(need("workbench", "any"), mount="winch"),
        need("workbench", "any"),
    ]
    furniture_brief.assign(rooms, items, 1)
    c = components.restore(recipe)
    preflight(c)
    checks = furniture_brief.measure(c, items)
    assert len(checks) == 3 and all(v["passed"] for v in checks)
    assert checks[0]["matched"] == ["level1/room1/workbench1"]
    assert interiors.audit(c)["level1"]["spaces"][0]["mechanisms"] == dict(
        cog=2, dial=1, flange=2, roller=1
    )
    rooms[0]["equipment"] = "none"
    checks = furniture_brief.measure(components.restore(recipe), items)
    assert not any(v["passed"] for v in checks if v.get("mount"))
    with pytest.raises(Invalid):
        interiors.check_mounts(["gears"], ["workbench"], [2])
    with pytest.raises(Invalid):
        interiors.check_mounts("winch", ["bed"], [1])


@pytest.mark.skipif(not geometry.detect(), reason="Blender is required")
def test_bind_blender_profiles():
    recipe = machinery()
    c = components.restore(recipe)
    asset, _, _ = architecture.realize(
        c, geometry.BlenderBuilder(geometry.detect()), lambda: True
    )
    spans = components.binding(c, asset.mesh)["spans"]
    assert len(spans) == len(c.cells)
    assert [span[1] for path, span in spans.items() if "/cog" in path] == [1152, 1152]
    assert [span[1] for path, span in spans.items() if "/roller" in path] == [576]


def test_loose_stock_has_a_closed_irregular_mesh():
    import random

    from wb.parametric.kit import Mesh

    row = dict(
        trees="none",
        density=0,
        rocks=0,
        path=False,
        rows=5,
        edge="rail",
        gate="south",
        paving="clay",
        equipment="heap",
        stock="slate",
    )
    with pytest.raises(Invalid):
        open_land.check_yard(dict(row, stock="unknown"))
    m = Mesh()
    evidence = open_land.yard(m, open_land.check_yard(row), 24, 18, random.Random(80))
    assert evidence["units"] == len(m.blocks["slate"]) > 0
    assert evidence["stock"] == "slate"
    asset, slots = m.pack("material")
    xyz = geometry.validate_mesh(asset.mesh, len(slots))
    solids(asset.mesh, xyz)
    assert len({round(v[:, 2].max(), 3) for v, _, _ in m.blocks["slate"]}) > 1


def test_finish_proof_reads_unchanged_slots():
    from types import SimpleNamespace

    from wb.group_edit import finish_result

    assets = {
        "a": SimpleNamespace(mesh=dict(parts=[dict(slot=0, name="brick", first=0)]))
    }
    row = dict(assetRef="a", geometry={}, materialSlots=["slate"])
    form = dict(recipe=dict(roof="brick"))
    result = finish_result([row, row], [form, form], assets, dict(roof="slate"), 1)
    assert result == dict(finishMatched=2, alreadyMatched=1)
    row["geometry"]["partColors"] = {"0": "cream"}
    with pytest.raises(Invalid):
        finish_result([row], [form], assets, dict(roof="slate"), 0)


def test_partition_measurement_counts_room_fittings():
    c = components.restore(machinery())
    assert interiors.audit(c)["level1"]["spaces"][0]["partitionCells"] > 0


def test_equipment_is_a_supported_kit_in_the_extraction_step():
    def propose(_, role, action, guide, ctx, check, task, **kwargs):
        assert "winch" in ctx["kits"]
        return check(
            dict(
                items=[
                    dict(
                        clause=1,
                        noun="手摇设备",
                        kit="winch",
                        count=1,
                        exact=True,
                        level=1,
                        room="",
                        anchor="any",
                    )
                ],
                unsupported=[],
            )
        )

    items, omitted = furniture_brief.extract(
        None, propose, None, "一台手摇设备", "工棚", ["首层"], interiors.KITS
    )
    assert (
        not omitted and items[0]["kit"] == "workbench" and items[0]["mount"] == "winch"
    )


def test_invalid_wings_can_still_offer_a_checked_main_span(tmp_path):
    from copy import deepcopy

    from tests.test_handbook import Model, setup_flow
    from tests.test_urban import PLAN
    from wb.urban import handbook

    class Planner(Model):
        building_sections = True

        def request(self, role, action, guide, ctx, rec):
            if role == "E" and action == "delegate":
                return dict(body="rect", cap="gable", reason="大跨度")
            if action in ("build", "propose") and "target" in ctx:
                return proposal([50, 50, 100, 100, 100, "gable", "unknown"])
            return super().request(role, action, guide, ctx, rec)

    flow = setup_flow(tmp_path)
    p = deepcopy(PLAN)
    p["landmarks"] = p["landmarks"][:1]
    run = flow.run
    run.model = Planner()
    choices = []

    def choose(info):
        choices.append(set(info["options"]))
        return "use_plan"

    run.choose = choose
    book = handbook.Handbook(flow, p, "乡野公共建筑", precise=False)
    book.buildings([])
    root = run.delegate(None, "城镇", ["world"], "layout")
    rows = book.envelopes(root, [], p["landmarks"], None, [])
    assert choices == [{"retry", "use_plan"}]
    assert rows[0][0]["wings"] == [[50, 50, 100, 100, 100, "gable"]]
