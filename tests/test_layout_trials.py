"""LayoutTrials-1. Independent projections and decisions, ENU metres."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_architecture import BASE
from wb import components, interiors
from wb import layout_trials as trials
from wb.common import Invalid, canonical, digest


def fixture():
    study = dict(technology="modern", requirements=[])
    size = [16, 13, 4.2]
    rooms = interiors.divide(
        1,
        "公共空间",
        dict(
            level=1,
            north=[
                ["一", 3, "oak", "paired", ["desk"], [2], "open"],
                ["二", 1, "oak", "perimeter", ["locker"], [1], "door"],
            ],
            south=[],
        ),
        interiors.space(size, "east", 1),
        study,
    )
    floors = dict(level1=rooms)

    def build(branch):
        return components.restore(
            dict(
                plan=dict(BASE, levels=1, rooms=["hall"], roof="flat"),
                subdivision=branch,
                sizeM=size,
            )
        )

    return floors, build


def simulate(winner, vision=True):
    floors, build = fixture()
    original = deepcopy(floors)
    events = []
    calls = []
    images = []

    def ask(role, action, guide, ctx, task=None, **kw):
        calls.append(role)
        if guide == trials.FOCUS:
            return dict(
                room="level1/room1",
                kit="desk",
                index=2,
                quote="整理",
                activity="整理",
                question="两人如何共用？",
            )
        if guide.startswith((trials.DRAFT, trials.GROUP)):
            assert task.id == "t1"
            if ctx["requested"] == ["A", "B"]:
                return dict(
                    trials=[
                        dict(
                            idea="前排",
                            moves=[
                                [[1], "place", 2, 3, "south"],
                                [[2], "place", 7, 3, "south"],
                            ],
                        ),
                        dict(idea="无效", moves=[[[1], "place", 0, 0, "north"]]),
                    ]
                )
            assert ctx["requested"] == ["B"] and "B" in ctx["corrections"]
            assert guide.startswith(trials.GROUP)
            face = next(
                key
                for key, step in ctx["tools"].items()
                if step == [[1, 2], "shift", 0, 0, "north"]
            )
            return dict(
                trials=[
                    dict(
                        idea="后排",
                        action=face,
                        ids=[1, 2],
                    )
                ]
            )
        if role == "Q":
            assert all(k not in ctx for k in ("intent", "focus", "idea", "kit", "site"))
            assert ctx["route"] == "reached"
            if vision:
                assert len(kw["images"]) == 3
                images.append([digest(im) for im in kw["images"]])
            else:
                assert kw["images"] is None and not ctx["imageOrder"]
            return dict(entry="低", room="同排", use="近", risk="静态")
        assert role == "D" and all(
            t["independent"]["risk"] == "静态" for t in ctx["trials"].values()
        )
        return dict(choice=winner, advantage="开阔", cost="距离")

    run = SimpleNamespace(
        ask=ask,
        log=lambda event, **data: events.append(data),
        check=lambda: None,
        warnings=[],
        model=SimpleNamespace(vision=vision),
    )
    result = trials.rehearse(
        run, SimpleNamespace(id="t1"), "整理资料", "", floors, build
    )
    assert floors == original
    assert calls == ["D", "E", "E", "Q", "Q", "D"], (events, run.warnings)
    assert events[-1]["changedPositions"] == 2
    reports = [r["report"] for r in events if r["stage"] == "built"]
    assert len(reports) == 2
    assert (
        reports[0]["views"]["camerasMdeg"]["entry"]
        == reports[1]["views"]["camerasMdeg"]["entry"]
    )
    if vision:
        assert images[0][0] != images[1][0]
    if winner == "base":
        assert result is None
        return
    branch, report = result
    assert report == reports[0 if winner == "A" else 1]
    assert digest(canonical(build(branch).cells)) == report["cellsHash"]
    assert branch["level1"][1] == floors["level1"][1]
    assert all(
        p.startswith("level1/room1/desk")
        for p in components.difference(build(floors), build(branch))
    )


@pytest.mark.parametrize("winner,vision", [("A", False), ("B", True), ("base", True)])
def test_choice_controls_geometry_and_rejection(winner, vision):
    simulate(winner, vision)


@pytest.mark.parametrize(
    "lock",
    [
        dict(anchors=[["desk", "east"]]),
        dict(singleRow=["desk"]),
        dict(relations=[["desk", "face", "locker", "相对"]]),
        dict(serviceSlots=[]),
        dict(entrySlots=[]),
    ],
)
def test_no_locked_group(lock):
    floors, _ = fixture()
    assert not trials.choices(dict(floors["level1"][0], **lock))


@pytest.mark.parametrize(
    "moves",
    [
        [[[1, 1], "shift", 0, 0, "keep"]],
        [[[3], "shift", 1, 0, "east"]],
        [[[True], "shift", 0, 0, "west"]],
        [[[1], "place", 1, 0, "north"]],
        [[[1], "shift", 0, 0, "left"]],
    ],
)
def test_no_partial_application(moves):
    floors, _ = fixture()
    room = floors["level1"][0]
    old = deepcopy(room)
    with pytest.raises(Invalid):
        trials.arrange(room, "desk", moves)
    assert old == room


def test_order_or_rotating_symmetric_solids_is_not_a_choice():
    a = dict(
        poses=[[1, 2, 3, "north"], [2, 8, 5, "north"]],
        shapes=["s", "s"],
        solidHash="left",
    )
    for b in [list(reversed(a["poses"])), [[1, 2, 3, "south"], [2, 8.1, 5, "south"]]]:
        with pytest.raises(Invalid):
            trials.difference(a, dict(a, poses=b, solidHash="right"))


def test_north_door_and_reserved_lane():
    floors, _ = fixture()
    room = floors["level1"][0]
    room["northDoor"] = True
    trials.arrange(
        room, "desk", [[[1], "place", 2, 3, "north"], [[2], "place", 7, 3, "south"]]
    )
    assert [p[-1] for p in trials.brief(room, "desk")["originalM"]] == [
        "north",
        "south",
    ]
    room["workroom"] = dict(passage="中央通道")
    with pytest.raises(Invalid, match="净带"):
        trials.arrange(room, "desk", [[[1], "place", 5, 3, "south"]])


def test_freedom_is_read_only_and_per_instance():
    floors, _ = fixture()
    room = floors["level1"][0]
    original = deepcopy(room)
    choices = trials.freedom(room, "desk")
    assert choices and original == room
    for indices, op, x, y, face in choices:
        for index in indices:
            branch = deepcopy(room)
            trials.arrange(branch, "desk", [[[index], op, x, y, face]])
            before = trials.brief(room, "desk")["originalM"]
            after = trials.brief(branch, "desk")["originalM"]
            assert [n for n, (a, b) in enumerate(zip(before, after), 1) if a != b] == [
                index
            ]


def test_formal_mesh_loss_invalidates_selected_layout(monkeypatch):
    monkeypatch.setattr(
        trials.access, "shared_state", lambda *args: dict(neighbors={"a": False})
    )
    report = dict(widthM=0.6, neighbors={"a": True}, cellsHash="selected")
    with pytest.raises(Invalid, match="丢失"):
        trials.verify(
            SimpleNamespace(log=lambda *a, **k: None),
            SimpleNamespace(id="test"),
            report,
            None,
            None,
        )


def test_explicit_subset_no_auto_expansion():
    tools = {"m8": [[1, 2, 3], "shift", 0, 0.7, "keep"]}
    assert trials.commands([["m8", [1, 3]]], tools) == [
        [[1, 3], "shift", 0, 0.7, "keep"]
    ]
    for request in ([["m8", [4]]], [["m7", [1]]], [["m8", [True]]]):
        with pytest.raises(Invalid):
            trials.commands(request, tools)
