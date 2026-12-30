"""C2.121 UC04/UC05. WIR-C2 ENU metres. Synthetic inputs, no remote model."""

import threading
from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_c2 import Replay
from tests.test_intent import outline
from tests.test_shared_grounds import brief, task
from wb import architecture, floor_load, seating
from wb.application.jobs import JobController
from wb.common import Invalid
from wb.composition import campus_site, flow, grounds, plan
from wb.creation import CreationFlow
from wb.library import Library
from wb.parametric.kit import World
from wb.project import Project
from wb.tasks import Scheduler


def test_seat_breakdown_follows_actual_kit_ownership():
    counts = dict(waitingBench=6, audienceRow=8, audienceBank=16)
    assert seating.summary(counts) == dict(
        seats=30, independentSeats=24, estimatedSeats=6, seatsByKit=counts
    )
    for kit in ("changingBench", "steamBench", "pew", "bench"):
        assert seating.summary({kit: 3})["estimatedSeats"] == 3


@pytest.mark.parametrize("cancel", [False, True])
def test_human_wait_is_accounted_once_per_question(monkeypatch, tmp_path, cancel):
    clock = [10.0]
    monkeypatch.setattr("wb.tasks.monotonic", lambda: clock[0])
    jobs = JobController(tmp_path, threading.RLock())
    run = Scheduler(Replay(), {})
    jobs.flow = SimpleNamespace(run=run, cancel=run.cancel)
    responses = []

    def wait():
        try:
            responses.append(jobs.wait_for_choice(dict(kind="edit")))
        except Invalid as error:
            responses.append(str(error))

    clock[0] += 0.5
    for index in range(2):
        ready = threading.Event()
        original = run.timing.wait

        def begin(callback=original, signal=ready):
            callback()
            signal.set()

        monkeypatch.setattr(run.timing, "wait", begin)
        thread = threading.Thread(target=wait, daemon=True)
        thread.start()
        assert ready.wait(3)
        with jobs.lock:
            clock[0] += 1.25
            status = jobs.status()
            assert status["humanWaitMs"] == (index + 1) * 1250
            assert status["activeMs"] == 500
            with pytest.raises(Invalid):
                jobs.confirm(run.id, "stale")
            if index and cancel:
                jobs.stop(run.id)
            else:
                jobs.confirm(run.id, jobs.plan["choiceId"])
        thread.join(3)
        assert not thread.is_alive()
    clock[0] += 0.25
    report = run.report()["timing"]
    assert responses == [True, "任务已取消" if cancel else True]
    assert report["activeMs"] == 750 and report["humanWaitMs"] == 2500
    assert report["elapsedMs"] == report["activeMs"] + report["humanWaitMs"]


def test_campus_layout_is_reviewed_before_building_and_matches_real_access(tmp_path):
    p = task()
    grounds.apply(p, outline("site", grounds=brief()), "运动基地")
    specs = plan.validate(p)
    positions = {
        "hub": [[79, 107, 0, 0]],
        "dorm": [[30, 67, 0, 0]],
        "support": [[128, 48, 0, 0]],
    }
    p["size"] = [158, 125, 18]
    campus = grounds.brief(p, specs)
    approved = campus_site.access_plan(p, specs, positions, campus)
    labels = approved.describe(specs, campus)
    assert f"{approved.gate[0]:.2f}" in labels["南侧入口"]
    assert "主楼 1 · hub" in labels and "未核实" in labels["核对范围"]
    w = World(p["name"], p["size"], "CampusSite-1")
    w.namespace = "compose"
    result = campus_site.add(
        w, p, dict(surface="tiles"), {}, specs, positions, campus, approved=approved
    )
    assert result["gateM"] == [*approved.gate, 0]
    assert result["paths"] == approved.records


def test_declining_campus_access_prevents_any_construction(tmp_path):
    p = task()
    grounds.apply(p, outline("site", grounds=brief()), "运动基地")
    project = Project(tmp_path / "campus", True)
    approvals = []

    class Model(Replay):
        def request(self, role, action, guide, c, r):
            if role == "B":
                return dict(surface="tiles", wall="none")
            if role == "C":
                return dict(base="stone", wall="cream", trim="oak", floor="sand")
            if role == "D":
                return dict(
                    zones=dict(
                        hub=[50, 80, 0, 0, 1, "south"],
                        dorm=[50, 60, 0, 0, 1, "south"],
                        field=[50, 25, 0, 0, 1, "south"],
                        support=[50, 12, 0, 0, 1, "center"],
                    )
                )
            pytest.fail(f"Unexpected delegation before access approval {role}")

    def confirm(details):
        approvals.append(details)
        return not details.get("campusLayout")

    creator = CreationFlow(project, Library(project), Model(), object(), confirm)
    with pytest.raises(Invalid, match="园区布局未确认"):
        flow.generate(creator, "运动基地", p)
    assert len(approvals) == 2
    assert "南侧入口" in approvals[1]["description"]
    assert project.candidate is None and not creator.run.tasks


def test_no_tool_no_building_or_edit_proposals(tmp_path):
    project = Project(tmp_path / "empty", True)
    creator = CreationFlow(project, Library(project), Replay(), None)
    creator.run.choose = lambda _: True
    with pytest.raises(Invalid, match="Blender"):
        flow.generate(creator, "园区", task())
    obj = dict(id="house", geometry=dict(architecture=dict(plan={})))
    with pytest.raises(Invalid, match="Blender"):
        architecture.edit(creator, "修改外立面", {}, obj)
    with pytest.raises(Invalid, match="Blender"):
        creator.execute("用 Blender 精细建模")
    assert not creator.run.calls


@pytest.mark.parametrize("fixed", [True, False])
def test_draft_does_not_silently_drop_hard_requirements(fixed):
    row = dict(
        name="教室", features={"building": 1}, detail="教室", size=[8, 8, 7], count=1
    )
    p = dict(items=[row], fixedSite=fixed)
    original = deepcopy(p)
    with pytest.raises(Invalid, match="层"):
        floor_load.check_plan(p, "建造五层教学楼")
    with pytest.raises(Invalid, match="无法分出"):
        floor_load.check_plan(
            p, "二楼有六间教室", floor_load.reserve_rooms(None, {2: 6})
        )
    with pytest.raises(Invalid, match="可用面积冲突"):
        floor_load.check_plan(p, "一间教室容纳100人")
    assert p == original
    assert "尚待实建核实" in floor_load.check_plan(p, "教室容纳8人")["教室 · 容量预检"]
