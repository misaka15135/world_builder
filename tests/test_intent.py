"""C2.16 routing, parcel conflicts and recovery, without network access."""

import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from tests.test_architecture import Architect
from tests.test_composition import Synthetic
from wb.checkpoint import Checkpoint
from wb.common import Invalid
from wb.composition import landscape
from wb.composition.flow import propose
from wb.creation import CreationFlow
from wb.geometry import BlenderBuilder, detect
from wb.intent import classify, decide
from wb.library import Library
from wb.project import Project
from wb.tasks import Scheduler
from wb.urban import relief, site


def outline(scope, **kw):
    return dict(
        dict(
            scope=scope,
            interior=False,
            network="optional",
            links=[],
            special="none",
            quote="",
        ),
        **kw,
    )


@pytest.mark.parametrize("text", ["港口仓库", "码头仓库", "城墙"])
def test_single_asset(text):
    assert decide(outline("object"), f"只建一个{text}")["route"] == "compose"


def test_invalid_intent_offers_checked_route_only_by_consent():
    run = Scheduler(None, {})

    def broken(*args):
        raise Invalid("重复 JSON 键")

    def agree(row):
        assert set(row["options"]) == {"use_plan", "retry"}
        return "use_plan"

    run.ask = broken
    run.choose = agree
    assert classify(run, "建造一片林间小屋，不要道路", propose) == "compose"
    assert run.intent["network"] == "forbidden"
    assert run.warnings and run.intent["special"] == "none"
    run.choose = None
    with pytest.raises(Invalid, match="重复 JSON 键"):
        classify(run, "建造一片林间小屋", propose)


def test_city_or_mixed():
    assert decide(outline("city"), "建设海岛聚落")["route"] == "urban"
    assert (
        decide(outline("district", interior=True), "小镇与钟楼内部")["route"]
        == "compose"
    )
    row = outline("district", special="town", quote="运河城")
    assert decide(row, "建设运河城")["route"] == "town"
    with pytest.raises(Invalid):
        decide(row, "滨水贸易中心")
    row["links"] = [{"from": "一号舱", "to": "二号舱", "mode": "sealed"}]
    assert decide(row, "运河城")["route"] == "compose"
    row["links"][0]["mode"] = "unknown"
    with pytest.raises(Invalid):
        decide(row, "运河城")


@pytest.mark.parametrize(
    "text",
    [
        "不修东西向道路",
        "保留小溪，不要道路和桥梁",
        "不铺公路，只需步道",
        "without roads",
    ],
)
def test_no_road_including_fallback(text):
    assert decide(outline("district"), text)["route"] == "compose"
    run = Scheduler(None, {})
    assert (
        landscape.connect(
            run,
            {"size": [100, 100, 10]},
            {"terrain": {"axis": "y"}},
            text,
            lambda *a, **kw: pytest.fail("不得提议禁用的道路"),
        )
        == []
    )


def test_positive_axis():
    def propose(*args, **kwargs):
        with pytest.raises(Invalid, match="不可遗漏"):
            args[5]({"routes": []})
        return args[5](kwargs["default"][1])

    run = Scheduler(None, {})
    t = "不修东西向道路，修一条南北向道路"
    assert landscape.transverse_axes(t) == {"x"}
    assert landscape.connect(
        run, {"size": [100, 100, 10]}, {"terrain": {"axis": "x"}}, t, propose
    )


def test_clearance_keeps_confirmed_landmarks_and_flyover():
    p = dict(
        size=[760, 620, 120],
        lotM=26,
        coverage=0.4,
        landmarks=[
            dict(
                name="西区设施",
                zone="west",
                size=[120, 36, 18],
                count=1,
                type="building",
            ),
            dict(
                name="市场", zone="center", size=[96, 72, 22], count=1, type="building"
            ),
        ],
    )
    ds = [
        dict(center=[18, 50], heightM=[6, 18], plot=1.25),
        dict(center=[48, 50], heightM=[10, 22], plot=1.1),
    ]
    t = site.generate(
        dict(kind="coast", axis="y", side="low", river=False, surface="slabs"), p, 0
    )
    r = dict(
        along=[
            [9, 10],
            [20, 9],
            [32, 11],
            [44, 10],
            [56, 9],
            [68, 11],
            [80, 10],
            [91, 9],
        ],
        across=[
            [10, 14, 9, 28],
            [22, 30, 10, -34],
            [36, 44, 8, 30],
            [50, 58, 11, -38],
            [64, 72, 9, 32],
            [78, 86, 10, -30],
        ],
        fly=4,
        liftM=8,
    )
    before = deepcopy((p, r))
    run = Scheduler(None, {})
    with pytest.raises(relief.LandmarkSpace):
        relief.fit_network(run, p, ds, t, r, "保留八条纵路")
    chosen, (_, _, fixed, lots) = relief.fit_network(run, p, ds, t, r, "港湾")
    assert len(fixed) == 2 and lots and (p, r) == before
    assert chosen["across"][chosen["fly"] - 1] == r["across"][3]
    assert run.events[-1]["event"] == "landmark_clearance"


class Fixture(Synthetic):
    plan_relations = True

    def __init__(self, stop=False):
        super().__init__()
        self.stop = stop
        self.calls = []

    def request(self, role, action, guide, ctx, rec):
        self.calls.append((role, action))
        if role == "A" and "spatialPlan" not in ctx:
            return outline("room", interior=True)
        if role == "F":
            assert "links" not in ctx["spatialPlan"]
        if role == "F" and self.stop:
            raise RuntimeError("offline stop")
        return super().request(role, action, guide, ctx, rec)


def test_restart_revalidates_proposals_and_requires_final_review(tmp_path):
    home = tmp_path / "local"
    root = tmp_path / "project"
    text = "室内陶艺工坊"

    def engine(p, model):
        f = CreationFlow(p, Library(p), model, None)
        f.run.resume_home = home
        f.run.choose = lambda plan: "resume"
        return f

    first = engine(Project(root, True), Fixture(True))
    with pytest.raises(RuntimeError, match="offline stop"):
        first.execute(text)
    assert not Project(root).doc["revision"]
    second = engine(Project(root), Fixture())
    cid = second.execute(text)
    assert second.run.site_seed == first.run.site_seed
    assert second.run.model.calls == [("F", "check")]
    assert not second.run.checkpoint.path.exists()
    second.project.accept(cid, second.project.base)
    assert Project(root).doc["revision"] == 1


def test_bad_or_changed_checkpoint_must_not_resume(tmp_path):
    run = Scheduler(Fixture(), {"projectId": "x", "revision": 0})
    run.resume_home = tmp_path
    run.choose = lambda p: pytest.fail("不得沿用")
    cp = Checkpoint(run, "same")
    cp.save("key", {"row": True})
    assert not Checkpoint(run, "changed").old
    run.base["revision"] = 1
    assert not Checkpoint(run, "same").old
    run.base["revision"] = 0
    cp.path.write_bytes(b"{")
    assert not Checkpoint(run, "same").old and run.warnings


def test_checkpoint_recovers_after_write_error(tmp_path, monkeypatch):
    from wb import checkpoint

    run = Scheduler(Fixture(), {"projectId": "x", "revision": 0})
    run.resume_home = tmp_path
    run.choose = lambda _: "resume"
    cp = Checkpoint(run, "same")
    atomic = checkpoint.atomic
    errors = [PermissionError(13, "private path"), OSError(28, "private path")]

    def flaky(path, raw):
        if errors:
            raise errors.pop(0)
        return atomic(path, raw)

    monkeypatch.setattr(checkpoint, "atomic", flaky)
    cp.save("a", {"valid": 1})
    assert not cp.path.exists() and cp.unsaved
    cp.save("b", {"valid": 2})
    assert not cp.unsaved and Checkpoint(run, "same").old == cp.rows
    cp.save("invalid", {"bad": object()})
    errors.append(PermissionError(13, "private path"))
    cp.save("c", {"valid": 3})
    assert set(Checkpoint(run, "same").old) == {"a", "b", "c"}
    assert "private path" not in str(run.events) + str(run.warnings)
    assert {
        "checkpoint_deferred",
        "checkpoint_caught_up",
        "checkpoint_skipped",
        "checkpoint_retry_saved",
    } <= {ev["event"] for ev in run.events}


class TwoHalls(Architect):
    def __init__(self, fail):
        self.fail = fail
        self.built = []

    def request(self, role, action, guide, c, receipt):
        if role == "A":
            p = super().request(role, action, guide, c, receipt)
            one = dict(p["items"][0], count=1)
            p["items"] = [one, dict(one, id="east", name="东馆")]
            return p
        if role == "D":
            return dict(
                zones={
                    "house": [23, 50, 0, 0, 1, "south"],
                    "east": [77, 50, 0, 0, 1, "south"],
                }
            )
        if action == "delegate":
            return dict(groups=[dict(name="双馆", ids=["house", "east"])])
        if role == "E" and action == "build":
            key = c["building"]["id"]
            self.built.append(key)
            if key == "east" and self.fail:
                raise RuntimeError("interrupted")
        return super().request(role, action, guide, c, receipt)


def halls(root, fail):
    p = Project(root / "world", fail)
    model = TwoHalls(fail)
    flow = CreationFlow(p, Library(p), model, BlenderBuilder(detect()))
    flow.run.resume_home = root / "local"
    flow.run.choose = lambda plan: "resume"
    if fail:
        with pytest.raises(RuntimeError, match="interrupted"):
            flow.execute("两座会馆")
        assert model.built == ["house", "east"]
    else:
        cid = flow.execute("两座会馆")
        assert model.built == ["east"]
        p.accept(cid, p.base)
        assert Project(root / "world").doc["revision"] == 1


@pytest.mark.skipif(not detect(), reason="requires Blender")
def test_building_resume_in_new_process(tmp_path):
    subprocess.run(
        [
            sys.executable,
            "-c",
            "from tests.test_intent import halls,Path,sys;halls(Path(sys.argv[1]),True)",
            str(tmp_path),
        ],
        check=True,
        timeout=150,
        cwd=Path(__file__).resolve().parents[1],
    )
    halls(tmp_path, False)
