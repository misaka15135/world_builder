"""Offline MAS integration. Synthetic replies, real geometry and WIR validation."""

import json

import pytest

from tools.live_parametric import EXPECTED
from wb.common import Invalid, canonical
from wb.creation import CreationFlow
from wb.library import Library
from wb.parametric.flow import arrange, groups_for
from wb.parametric.plan import EXAMPLES, normalize, quantities
from wb.project import Project
from wb.scene import project


class Simulation:
    ready = True
    model = "synthetic"

    def __init__(self, kind):
        self.kind = kind

    def request(self, role, action, guide, c, rec):
        assert len(json.dumps(c, ensure_ascii=False)) < 32000
        if role == "A":
            if "current" in c:
                return dict(c["current"], color="navy")
            return EXPECTED[self.kind].copy()
        if role == "B":
            return dict(extent=c["size"], groundM=c["groundM"])
        if role == "C":
            return dict(finish=c["requested"])
        if role == "D":
            return dict(start="north") if self.kind == "hall" else dict(seed=8254)
        if role == "F":
            assert "bounds" not in c["evidence"]
            assert all(
                s["maxPartIntrusionM3"] <= 1e-12 for s in c["evidence"]["spaces"]
            )
            return {"pass": True, "issues": []}
        if "after" in c:
            return dict(
                object_id=c["target"],
                tool=c["after"]["tool"],
                parameters=c["after"]["parameters"],
            )
        if action == "delegate":
            return dict(groups=list(c["zones"]))
        return dict(tools=c["prototypes"])


@pytest.mark.parametrize(
    "raw",
    [
        dict(kind="hall", desks=3, seats=19),
        dict(kind="hall", cases=True),
        dict(kind="town", bridges=4),
        dict(kind="town", houses=500),
        dict(kind="town", seed=8),
        dict(kind="hall", finish="terracotta"),
        dict(kind="town", size=[180, 160, 48]),
        dict(kind="hall", problem="不兼容"),
        dict(kind="hall", pendants=-1),
    ],
)
def test_reject_before_build(raw):
    with pytest.raises(Invalid):
        normalize(raw)


@pytest.mark.parametrize("n", [6, 7, 8, 9, 10])
def test_town_capacity_and_banks(n):
    width = 8 + 52 * n
    p = normalize(dict(kind="town", size=[width, 240, 48], bridges=n // 2))
    w = arrange(p, "classic", dict(seed=25))
    assert w.count["house"] == 8 * (6 * n - 10)
    assert all(
        o["transform"]["translationM"][0] + 1.27 <= width
        for o in w.objects
        if o["kind"] == "bench"
    )
    assert len(w.constraints) == n // 2
    owners = {}
    for group, ids in groups_for(w, "town").items():
        for i in ids:
            proto = w.specs[i][1]
            assert owners.setdefault(proto, group) == group


@pytest.mark.parametrize("kind", ["hall", "town"])
def test_candidate(tmp_path, kind):
    p = Project(tmp_path / "test", True)
    model = Simulation(kind)
    lib = Library(p)
    flow = CreationFlow(p, lib, model, None)
    cid = flow.execute(EXAMPLES[kind])
    assert p.doc["revision"] == 0 and Project(p.file.root).value is None
    assert len(flow.run.calls) == 9 and all(
        t.state == "done" for t in flow.run.tasks.values()
    )
    v = p.candidate.value
    assert all(
        v.data["settings"]["counts"][k] == n
        for k, n in quantities(EXPECTED[kind]).items()
    )
    snap = project(v, p.doc, cid)
    if kind == "town":
        assert len(snap["objects"]) > 700
        p.reject(cid)
        assert p.value is None
        return
    assert snap["camera"]["eye"][2] < 2
    p.accept(cid, p.base)
    p = Project(p.file.root)
    old = canonical(p.value.data)
    change = CreationFlow(p, lib, model, None)
    cid = change.execute("改为藏蓝色", "seat_0001")
    assert p.candidate.changes == ["seat_0001"]
    p.reject(cid)
    assert canonical(p.value.data) == old


def test_refuse_before_construction(tmp_path):
    p = Project(tmp_path / "test", True)
    flow = CreationFlow(p, Library(p), Simulation("hall"), None, lambda plan: False)
    with pytest.raises(Invalid, match="取消"):
        flow.execute(EXAMPLES["hall"])
    assert len(flow.run.calls) == 1 and not p.running and not p.candidate

def test_revised_hall(tmp_path):
    project_file = Project(tmp_path / "revised", True)
    seen = []

    def confirm(view):
        seen.append(view)
        if len(seen) == 1:
            return dict(draft=dict(view["draft"], size=[-1, 1, 1]))
        if len(seen) == 2:
            assert view["error"] and view["draft"]["size"][0] == -1
            return dict(draft=dict(seen[0]["draft"], carpet=False))
        assert not view["error"] and not view["carpet"]
        return True

    flow = CreationFlow(project_file, Library(project_file), Simulation("hall"), None, confirm)
    cid = flow.execute(EXAMPLES["hall"])
    assert len(seen) == 3
    project_file.accept(cid, project_file.base)
    assert Project(project_file.file.root).value.data["settings"]["counts"].get("rug", 0) == 0
