"""FixtureReview-1. User-facing surfaces, ENU metres, geometry and role isolation."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_activity import PATH, ROOM, TASK, Replay
from tests.test_floor_review import floor
from wb import (
    access,
    activity,
    architecture,
    assembly,
    geometry,
    sight,
)
from wb import fixture_review as fixture
from wb.common import Invalid, canonical


@pytest.fixture(scope="module")
def built():
    if not geometry.detect():
        pytest.skip("Blender required")
    c = floor()
    return (
        c,
        *architecture.realize(
            c, geometry.BlenderBuilder(geometry.detect()), lambda: True
        ),
    )


def choice(**kw):
    return dict(
        dict(
            path=PATH,
            tool="pair",
            side="front",
            quote="桌面",
            features="桌面及支承",
            observer="桌边",
        ),
        **kw,
    )


def answer(**kw):
    return dict(dict(status="match", core=[1], surface=1, reason="实测使用面"), **kw)


def test_indoor_observer_is_not_entrance_but_route_is_preserved():
    text = "在室内观看"
    spec = dict(hard=text)
    run = Replay(dict(mode="local", quote="室内", reason="未指定入口观察"))
    assert fixture.scope(run, TASK, text, spec) is None
    for protected in (dict(spec, accessOnly=True), dict(spec, journey=dict(via=["a"]))):
        assert fixture.scope(run, TASK, text, protected) is protected
    with pytest.raises(Invalid):
        fixture.scope(
            Replay(dict(mode="walk", quote="别处", reason="猜测")), TASK, text, spec
        )


@pytest.mark.parametrize(
    "status,mode,source",
    [
        ("match", "add", ""),
        ("missing", "use", PATH),
        ("uncertain", "add", ""),
        ("uncertain", "use", PATH),
        ("match", "use", "other"),
        ("missing", "add", "wrong"),
    ],
)
def test_no_duplicate_no_unverified_use(status, mode, source):
    with pytest.raises(Invalid):
        fixture.action(
            dict(action=mode, source=source, reason="判断"), status, [{}], [], PATH
        )


def test_qualified_route_and_catalog_have_distinct_identifiers():
    for src in ("", PATH):
        assert (
            fixture.action(
                dict(action="use", source=src, reason="用"), "match", [], [], PATH
            )
            == "use"
        )
    add = dict(action="add", source="group1", reason="增补")
    assert fixture.action(add, "missing", [{}], [dict(id="group1")], PATH) == "add"
    with pytest.raises(Invalid):
        fixture.action(add, "missing", [], [dict(id="group1")], PATH)


def test_no_false_pixel_credit_from_a_neighbor_or_invalid_leaf():
    for update in [
        dict(core=[]),
        dict(core=[2]),
        dict(core=[True]),
        dict(core=[1, 1]),
        dict(surface=0),
        dict(surface=True),
    ]:
        with pytest.raises(Invalid):
            fixture.bind(answer(**update), [PATH + "/top1"])
    assert "corePaths" not in fixture.bind(answer(status="uncertain"), ["a"])


def test_real_measurement_is_anonymous_and_repeat_is_rejected(built):
    room = sight.inventory(built[0])[2]
    proof, frames = fixture.measure(built, room, choice())
    assert proof["front"] == access.fronts(built[0])[PATH]
    assert len(proof["paths"]) == len(proof["parts"])
    assert frames and all(b.startswith(b"\x89PNG") for b in frames.values())
    evidence, no_images = fixture.measure(built, room, choice(tool="geometry"))
    assert not no_images and proof["parts"] == evidence["parts"]
    with pytest.raises(Invalid):
        fixture.measure(built, room, choice(path="level1/room1/desk1"))
    run = Replay(choice(), dict(observed="桌子", unknown="用途"), answer())
    verified = fixture.inspect(run, TASK, built, room, "检查桌面", {})
    assert set(run.calls[1][1]) == {"parts", "side"}
    assert "level1" not in str(run.calls[1][1])
    assert verified["verdict"]["corePaths"] == proof["paths"][:1]
    with pytest.raises(Invalid, match="重复"):
        fixture.inspect(
            Replay(choice()),
            TASK,
            built,
            room,
            "检查桌面",
            {},
            previous=fixture.compact(verified),
        )


def test_exact_ids_and_surface_survive_rebinding_only_to_same_group(built):
    ids = [built[0].index.paths[i] for i in built[0].index.members(PATH)]
    audited = fixture.bind(answer(core=[1, 2], surface=2), ids)
    focus = fixture.checked_focus(built, ROOM, PATH, audited, dict(hard="桌面"))
    assert activity.refresh(built, focus)["physical"]["surfacePaths"] == [ids[1]]
    changed = deepcopy(focus)
    changed["selection"]["surfacePaths"] = [ids[0]]
    with pytest.raises(Invalid):
        activity.refresh(built, changed)
    changed["selection"]["surfacePaths"] = ["level1/room1/desk1/top1"]
    with pytest.raises(Invalid):
        activity.refresh(built, changed)


def test_unbound_can_reach_builder_without_borrowing_old_target(built, monkeypatch):
    original = canonical(built[0].subdivision)
    replies = iter(
        [
            choice(tool="geometry"),
            dict(observed="一张桌", unknown="显示内容"),
            answer(status="missing", core=[], surface=0),
            dict(action="add", source="", reason="确认缺口"),
        ]
    )
    task = SimpleNamespace(id="new", brief=lambda: {}, scope={"group"})
    run = SimpleNamespace(
        tasks={},
        model=SimpleNamespace(vision=False),
        ask=lambda *a, **kw: next(replies),
        part=lambda *args: task,
        active=lambda: True,
        deliver=lambda *a: None,
        log=lambda *a, **kw: None,
        check=lambda: None,
    )
    received = []

    def attempt(flow, task, ctx, initial, summary, offers, gap, **kw):
        received.append(kw["inspection"])
        return initial, summary

    monkeypatch.setattr(assembly, "attempt", attempt)
    spec = dict(hard="桌面", design=dict(activity="观察桌面"), accessOnly=True)
    ctx = dict(intent="检查桌面", rooms=sight.inventory(built[0]))
    out, report, focus = fixture.targeted(
        SimpleNamespace(run=run),
        SimpleNamespace(depth=1),
        "E",
        ctx,
        built,
        spec,
        None,
        dict(room=ROOM, reason="缺证"),
    )
    assert (
        received[0]["spec"] == spec
        and received[0]["proof"]["verdict"]["status"] == "missing"
    )
    assert (
        report["assessment"]["decision"] == "uncertain"
        and out is built
        and focus is None
    )
    assert canonical(built[0].subdivision) == original


@pytest.mark.parametrize(("leaf", "expected"), [(8, False), (3, True)])
def test_added_group_front_and_route_recheck_with_bound_mesh(built, leaf, expected):
    from tests.test_assembly_faces import preview

    c = built[0]
    room = c.subdivision["level1"][1]
    key = room["id"]
    parts = preview()[0]
    sites = assembly.sites(c, room)
    trial = assembly.design_trial(
        c, key, sites, dict(wall="north", name="试件", parts=parts, purpose="检查")
    )
    path = key + "/assembly1"
    assert access.fronts(trial)[path] == "south"
    current = (
        trial,
        *architecture.realize(
            trial, geometry.BlenderBuilder(geometry.detect()), lambda: True
        ),
    )
    goal = dict(hard="操作", design=dict(activity="操作"), accessOnly=True)
    req = dict(
        tool="shared", surface=path + f"/module{leaf}", widthM=0.6, reason="实际前端"
    )
    run = Replay(answer(core=[leaf], surface=leaf), req)
    proof = dict(
        choice=choice(), blind={}, verdict=dict(status="missing"), assetHash=built[1].id
    )
    inputs = dict(
        roomId=key,
        path=path,
        detail=dict(localM=[]),
        intent="操作",
        activity="操作",
        blind={},
    )
    result = fixture.verify_addition(
        run,
        TASK,
        1,
        built,
        current,
        inputs,
        dict(spec=goal, proof=proof, tool="scan"),
        None,
    )
    assert result["access"]["request"] == req and "views" not in result
    assert result["prior"]["widthM"] == req["widthM"]
    assert result["access"]["target"] == path
    assert result["activityEvidence"]["physical"]["surfacePaths"] == [req["surface"]]
    if not expected:
        # This 4 cm part's narrow stop band lies between the two 10 cm grid lines.
        assert not result["verified"] and result["access"]["status"] == "unverified"
        assert "stationView" not in result
        return
    assert result["verified"], (
        result["access"]["status"],
        result["access"].get("reason"),
        result["lost"],
        result.get("stationView"),
    )
    assert (
        not result["lost"]
        and result["access"]["routeVerified"]
        and result["stationView"]["surfacePx"] >= 24
    )


def test_same_face_impossible_alignment_is_distinct_from_bad_initial_offset():
    from wb.assembly_layout import preview

    rows = [
        ["panel", 0, "top", 0, 0, 1, 0.1, 1, "wood"],
        ["a", 1, "front", 0, 0, 0.7, 0.1, 0.6, "wood"],
        ["b", 1, "front", 0, 0, 0.6, 0.1, 0.7, "wood"],
    ]

    def check():
        return preview(rows, [1.5, 1.5, 1.8], ["wood"])[1]

    assert check()["lockedPairs"] == [
        dict(ids=[2, 3], axes="XZ", minOverlapM=[0.3, 0.3])
    ]
    rows[2][1] = 2
    assert check()["lockedPairs"] == [] and not check()["overlapsM"]
    rows[2][1] = 1
    rows[2][5] = 0.3
    assert check()["overlapsM"] and not check()["lockedPairs"]
    rows[1][3], rows[2][3] = -1, 1
    assert not check()["overlapsM"]


def test_reached_is_separate_from_station_visibility():
    before = dict(
        request={}, neighbors={}, routeVerified=True, stationView=dict(sampled=True)
    )
    after = dict(before, stationView=dict(sampled=False))
    with pytest.raises(Invalid, match="站位"):
        access.check_access(before, after)
    access.check_access(before, before)


def test_other_visible_parts_do_not_substitute_for_the_use_surface(built, monkeypatch):
    room = sight.inventory(built[0])[2]
    evidence, _ = fixture.measure(built, room, choice())
    verdict = fixture.bind(answer(), evidence["paths"])
    monkeypatch.setattr(
        sight,
        "measure",
        lambda *a: (dict(primaryPx=190, surfacePx=0, groupPx=2500, corePx={}), b""),
    )
    out = fixture.sample_features(built, evidence, verdict)
    assert out["status"] == "uncertain" and out["attempted"] == verdict
    assert (
        fixture.sample_features(built, dict(evidence, tool="geometry"), verdict)
        is verdict
    )
    with pytest.raises(Invalid, match="核查原话"):
        fixture.inspect(
            Replay(choice(quote="检查", tool="geometry")),
            TASK,
            built,
            room,
            "检查桌面",
            {},
            previous=dict(choice=choice(), verdict=verdict),
        )


def test_second_observation_cannot_erase_prior_match_and_authorize_duplicates(built):
    room = sight.inventory(built[0])[2]
    previous = dict(choice=choice(tool="face"), verdict=dict(status="match"))
    run = Replay(
        choice(tool="geometry"),
        dict(observed="遮挡", unknown="用途"),
        answer(status="missing", core=[], surface=0),
    )
    result = fixture.inspect(run, TASK, built, room, "检查桌面", {}, previous=previous)
    assert result["verdict"]["status"] == "uncertain"
    with pytest.raises(Invalid):
        fixture.action(
            dict(action="add", source="", reason="增补"),
            result["verdict"]["status"],
            [{}],
            [],
            PATH,
        )


def test_inspect_then_f_veto_retains_source_and_never_starts_movement(built):
    replies = iter(
        [
            choice(tool="geometry"),
            dict(observed="桌面", unknown="朝向"),
            answer(status="uncertain", core=[], surface=0),
            dict(action="inspect", source="", reason="复查方向"),
            choice(),
            dict(observed="桌面", unknown="用途"),
            answer(),
            dict(action="use", source=PATH, reason="保留"),
            {"pass": False, "issues": ["关键结构不清楚"]},
        ]
    )
    roles = []

    def ask(role, *a, **kw):
        roles.append(role)
        return next(replies)

    task = SimpleNamespace(id="r", brief=lambda: {}, scope={"group"})
    run = SimpleNamespace(
        tasks={},
        model=SimpleNamespace(vision=False),
        ask=ask,
        part=lambda *a: task,
        active=lambda: True,
        deliver=lambda *a: None,
        log=lambda *a, **kw: None,
        check=lambda: None,
    )
    out, report, focus = fixture.targeted(
        SimpleNamespace(run=run),
        SimpleNamespace(depth=1),
        "E",
        dict(intent="检查桌面", rooms=sight.inventory(built[0])),
        built,
        dict(hard="桌面", design=dict(activity="操作"), accessOnly=True),
        None,
        dict(room=ROOM, reason="需要复核"),
    )
    assert roles == list("QQQEQQQEF")
    assert (
        out is built
        and focus is None
        and report["assessment"]["decision"] == "uncertain"
    )
    assert "F 未确认" in report["assessment"]["reason"]


def test_followup_probe_menu_cannot_repeat_front_under_a_different_name(built):
    room = sight.inventory(built[0])[2]
    first = choice()
    front = access.fronts(built[0])[PATH]
    menu = fixture.probe_options(room["groups"], {PATH: front}, PATH, first)
    assert len(menu) == 3 and all(
        side != front and path == PATH for _, path, _, side in menu
    )
    run = Replay(
        dict(option=1, observer="核查另一侧"),
        dict(observed="结构", unknown="功能"),
        answer(status="uncertain", core=[], surface=0),
    )
    run.model = SimpleNamespace(vision=False, fixture_review=True)
    result = fixture.inspect(
        run,
        TASK,
        built,
        room,
        "检查桌面",
        {},
        PATH,
        previous=dict(choice=first, verdict=dict(status="uncertain")),
    )
    assert result["choice"]["quote"] == first["quote"]
    assert (
        result["choice"]["side"] == menu[0][-1]
        and run.calls[0][1]["nextProbes"] == menu
    )
