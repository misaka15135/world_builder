"""Tests for C2.122 fault-tolerant state machine, stage gates, and PoC benchmark."""

from copy import deepcopy
from pathlib import Path

from tools.resilience_poc import run_benchmark
from wb.project import Project
from wb.resilience import (
    ConflictCounterexample,
    GateValidator,
    ResilienceController,
    attach_placeholder_to_scene,
)
from wb.scene import Scene, SceneCheck
from wb.tasks import Scheduler

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_intent_gate_rejects_impossible_aisle_and_area_overflow():
    bad = {
        "size": [6.0, 5.0, 4.0],
        "aisle": [7.0, 4.0, 2.5],
        "items": [{"name": "desk", "size": [4.0, 4.0, 1.0], "count": 3}],
    }
    res = GateValidator.check_intent_gate(bad)
    assert not res.passed
    codes = {c.code for c in res.counterexamples}
    assert "IMPOSSIBLE_REQUIREMENT" in codes
    assert "PLOT_OVERFLOW" in codes


def test_layout_gate_routes_water_conflict_to_b_site():
    layout = {
        "siteSizeM": [100.0, 100.0],
        "waterZones": [[0.0, 0.0, 40.0, 100.0]],
        "corridors": [[48.0, 0.0, 54.0, 100.0]],
        "placements": [
            {"id": "house_1", "x": 20.0, "y": 20.0, "w": 10.0, "d": 10.0, "allowWater": False},
            {"id": "shop_1", "x": 50.0, "y": 20.0, "w": 10.0, "d": 10.0, "allowWater": False},
        ],
    }
    res = GateValidator.check_layout_gate(layout)
    assert not res.passed
    by_code = {c.code: c for c in res.counterexamples}
    assert by_code["WATER_LAND_CONFLICT"].owner_stage == "B_SITE"
    assert by_code["CORRIDOR_BLOCKED"].owner_stage == "D_LAYOUT"


def test_build_gate_catches_envelope_and_clearance_violations():
    layout = {
        "placements": [{"id": "lamp_01", "x": 3.5, "y": 1.0, "w": 1.0, "d": 1.0, "maxH": 2.0}],
        "clearances3d": [{"id": "door_aisle", "minM": [3.0, 0.0, 0.0], "maxM": [5.0, 4.0, 2.5]}],
    }
    built = [{"id": "lamp_01", "x": 3.5, "y": 1.0, "z": 2.2, "w": 1.0, "d": 1.0, "h": 1.8}]
    res = GateValidator.check_build_gate(built, layout)
    assert not res.passed
    assert any(c.code == "CLEARANCE_VIOLATION" for c in res.counterexamples)


def test_escalation_oscillation_circuit_breaker_and_snapshot_rollback():
    ctrl = ResilienceController(max_l1_retries=2, max_l2_backtracks=1)
    snap = ctrl.save_snapshot("D_LAYOUT", {"placements": ["a", "b"]}, locked_ids=["a"])
    assert snap.stage == "D_LAYOUT"
    assert ctrl.rollback_to("D_LAYOUT") == {"placements": ["a", "b"]}

    issue = ConflictCounterexample(
        code="OUTSIDE_ENVELOPE",
        stage="E_BUILD",
        owner_stage="D_LAYOUT",
        object_ids=["b"],
        summary="b exceeds lot",
        measured={"w": 12.0},
        limit={"w": 10.0},
    )
    d1 = ctrl.decide(issue, locked_ids=["a", "b"])
    assert d1.level == "L2_BACKTRACK"
    assert d1.target_stage == "D_LAYOUT"
    assert d1.locked_ids == ["a"]

    # Repeating identical failure signature triggers oscillation circuit breaker -> L3 placeholder
    d2 = ctrl.decide(issue, locked_ids=["a", "b"])
    assert d2.level == "L3_DEGRADE_PLACEHOLDER"
    assert d2.placeholder_spec["objectId"] == "b"

    summary = ctrl.summary()
    assert summary["version"] == "Resilience-1"
    assert summary["escalations"]["L2_BACKTRACK"] == 1
    assert summary["escalations"]["L3_DEGRADE_PLACEHOLDER"] == 1
    assert len(summary["placeholders"]) == 1


def test_placeholder_materializes_as_valid_wir_c2_object():
    proj = Project(REPO_ROOT / "examples" / "lab")
    _, val = proj.formal()
    data = deepcopy(val.data)
    assets = dict(val.assets)
    obj = attach_placeholder_to_scene(
        data,
        assets,
        {
            "version": "Placeholder-1",
            "objectId": "failed_bookcase",
            "code": "PLOT_OVERFLOW",
            "stage": "E_BUILD",
            "ownerStage": "D_LAYOUT",
            "summary": "书架宽度超出墙段",
            "bounds": {"x": 0.5, "y": 4.5, "z": 0.0, "w": 0.7, "d": 0.5, "h": 1.5},
            "suggestedActions": ["缩窄宽度后重试"],
        },
    )
    assert obj["kind"] == "item_placeholder"
    assert obj["geometry"]["placeholder"]["code"] == "PLOT_OVERFLOW"
    SceneCheck().run(Scene(data, assets))


def test_scheduler_report_exposes_resilience_summary():
    class DummyModel:
        model = "test-model"
        host = "localhost"
        ready = True

    sched = Scheduler(DummyModel(), {"projectId": "p1", "revision": 1, "contentHash": "abc"})
    report = sched.report()
    assert report["resilience"]["version"] == "Resilience-1"
    assert report["resilience"]["gatesTotal"] == 0


def test_resilience_poc_benchmark_passes_all_four_cases():
    report = run_benchmark(REPO_ROOT)
    agg = report["aggregate"]
    assert report["caseCount"] == 4
    assert agg["baselineUsableRate"] == 0.0
    assert agg["c2_122UsableRate"] == 1.0
    assert agg["wastedCallReductionPct"] >= 80.0
    assert agg["c2_122ObjectPreservationRate"] >= 0.85
