"""Journey-1. Local ENU metre route and room relationship regressions."""

from types import SimpleNamespace

import pytest

from wb import access, journey
from wb.common import Invalid

TASK = SimpleNamespace(id="test")


def fixture():
    rows = [
        dict(id="n", boundsM=[-4, 1, 4, 6], name="X"),
        dict(id="sw", boundsM=[-4, -6, -1, -1], northDoor=True, name="Y"),
        dict(id="se", boundsM=[1, -6, 4, -1], northDoor=True, name="Z"),
    ]
    contract = dict(
        zones=[
            dict(name="X", quote="北侧X", sides=["north"]),
            dict(name="Y", quote="西南Y", sides=["west", "south"]),
        ],
        routeQuote="从甲经乙到北侧X",
        destination="X",
        via=[dict(quote="甲", kind="entry"), dict(quote="乙", kind="cross")],
    )
    journey.validate(contract, "从甲经乙到北侧X，西南Y")
    plan = dict(contract, bindings={"X": "n", "Y": "sw"}, accepted=True)
    route = dict(
        routeVerified=True,
        target="n/g",
        request=dict(surface="n/g/s", widthM=0.6),
        pathM=[[0, -7], [0, 4]],
        lengthM=11,
        neighbors={},
    )
    return plan, rows, route


def test_passage_requires_entry_order_interior_and_same_activity():
    plan, rows, route = fixture()
    ok = journey.inspect(plan, rows, route)
    assert ok["passed"] and ok["routeStatus"] == "verified"
    assert [s["region"] for s in ok["visits"]] == ["entry", "cross", "n"]
    assert ok["visits"][1]["travelM"] == pytest.approx(1.39998)
    assert not journey.failure([dict(building="b", journey=ok)])
    for bad in [
        dict(plan, via=plan["via"][::-1]),
        dict(plan, via=plan["via"] * 2),
        dict(plan, accepted=False),
        dict(plan, bindings={"X": "sw", "Y": "n"}),
        dict(plan, via=[dict(kind="unsupported", quote="乙")]),
    ]:
        report = journey.inspect(bad, rows, route)
        assert not report["passed"] and report["ordinaryReached"]
        assert journey.failure([dict(building="b", journey=report)])
        with pytest.raises(Invalid):
            access.check_access(dict(route, journey=ok), dict(route, journey=report))
    for wrong in [
        dict(route, target="sw/g"),
        dict(route, routeVerified=False),
        dict(route, request=dict(surface="other/x", widthM=0.6)),
        dict(route, pathM=[[0, -7], [0, -5], [2, -5], [2, 4]], lengthM=13),
    ]:
        assert not journey.inspect(plan, rows, wrong)["passed"]


def test_reentry_is_not_first_line_contact_and_zero_length_does_not_count():
    bounds = {"r": [0, 0, 2, 2]}
    assert not journey.visits([[-1, 0], [3, 0]], bounds, 0.6)
    assert not journey.visits([[-1, 0.3], [3, 0.3]], bounds, 0.6)
    hits = journey.visits([[-1, 1], [1, 1], [1, 3], [1, 1]], bounds, 0.6)
    assert len(hits) == 2 and hits[0]["exitM"] < hits[1]["enterM"]
    assert hits[0]["travelM"] == pytest.approx(1.39998)
    with pytest.raises(Invalid):
        journey.visits([[0, 0], [2, 2]], bounds, 0.6)


def test_no_named_intermediate_does_not_add_walk_or_view_requirement():
    plan, rows, _ = fixture()
    directional = dict(plan, via=[], routeQuote="", destination="")
    result = journey.inspect(directional, rows)
    assert result["routeStatus"] == "notRequired" and result["passed"]
    rows[0]["name"] = "unrelated label"
    assert journey.inspect(directional, rows) == result
    rows[1]["boundsM"] = [1, -5, 4, -1]
    assert not journey.inspect(directional, rows)["passed"]
    rows[0]["name"] = "cross"
    assert not journey.region(rows[:1])[1]


class Dialogue:
    def __init__(self, *answers):
        self.answers = iter(answers)
        self.events = []

    def ask(self, role, action, guide, data, *args):
        return next(self.answers)

    def log(self, name, **data):
        self.events.append((name, data))

    def check(self):
        pass


def test_planner_cannot_release_reserved_rooms_or_invent_quotes():
    plan, _, _ = fixture()
    spec = {k: plan[k] for k in ("zones", "via", "destination", "routeQuote")}
    text = "从甲经乙到北侧X，西南Y"
    with pytest.raises(Invalid):
        journey.validate(spec, "从甲到X")
    reply = dict(decision="accept", proposal="共享", shared=["乙"])
    for separate, required in [(True, []), (False, [dict(room="乙")]), (False, [])]:
        study = dict(
            spaces=[dict(name="乙", level=1, separate=separate)], requirements=required
        )
        run = Dialogue(spec, reply)
        if separate or required:
            with pytest.raises(Invalid):
                journey.reserve(run, TASK, text, study, [])
            assert study["spaces"] and not study["journey"]["accepted"]
        else:
            journey.reserve(run, TASK, text, study, [])
            assert study["spaces"] == [] and study["journey"]["accepted"]
    empty = {}
    journey.reserve(
        Dialogue(dict(zones=[], via=[], routeQuote="", destination="")),
        TASK,
        "一个空间",
        empty,
        [],
    )
    assert empty == {}


@pytest.mark.parametrize("reduce_items", [False, True])
def test_one_local_counterproposal_preserves_contents_and_rebinds(reduce_items):
    plan, rows, _ = fixture()
    for room in rows:
        room.update(
            fixture="desk",
            suite=[],
            quantities=[1],
            opening="door",
            color="oak",
            arrangement="paired",
        )
    before = dict(
        level1=[
            rows[0],
            dict(rows[1], boundsM=rows[2]["boundsM"]),
            dict(rows[2], boundsM=rows[1]["boundsM"]),
        ]
    )
    original = dict(bindings={"X": "n", "Y": "sw"}, reason="初稿")
    proposal = dict(floors=[dict(level=1, north=[["X"]], south=[["Y"], ["Z"]])])
    run = Dialogue(original, proposal, original)
    corrected = dict(level1=rows)
    if reduce_items:
        corrected["level1"][1] = dict(rows[1], quantities=[])

    def check(reply, feasible):
        assert reply == proposal and feasible == []
        return corrected

    actual = journey.recheck_layout(run, TASK, plan, before, check)
    assert (actual is corrected) == (not reduce_items)
    assert run.events[-1][1]["decision"] == ("decline" if reduce_items else "revise")
    assert len([name for name, _ in run.events if name == "journey_revision"]) == 1
    assert bool(journey.boundaries(plan, actual["level1"])["issues"]) == reduce_items


def test_directional_supplement_must_have_an_independent_raw_quote():
    first = dict(
        zones=[dict(name="X", quote="北侧X", sides=["north"])],
        via=[],
        routeQuote="",
        destination="",
    )
    add = dict(name="Y", quote="西侧Y", sides=["west"])
    agreement = dict(shared=[], proposal="分区", decision="accept", add=[add])
    study = {}
    journey.reserve(Dialogue(first, agreement), TASK, "北侧X和西侧Y", study, [])
    assert study["journey"]["zones"] == first["zones"] + [add]
    with pytest.raises(Invalid):
        journey.reserve(Dialogue(first, agreement), TASK, "北侧X和Y", {}, [])


def test_room_with_route_name_cannot_replace_a_missing_passage():
    plan, rows, r = fixture()
    wrong = [
        dict(room, name="cross", northDoor=False, boundsM=[i - 2, -6, i - 1, 6])
        for i, room in enumerate(rows)
    ]
    proof = journey.inspect(plan, wrong, r)
    assert not proof["passed"] and not proof["regionsM"] and proof["ordinaryReached"]
    assert proof["routeStatus"] == "unverified"


def test_quoted_alias_and_conflicting_shared_supplement():
    text = "经乙至北侧X，西南独立Y"
    spec = dict(
        zones=[
            dict(name="X", quote="北侧X", sides=["north"]),
            dict(name="独立Y", quote="西南独立Y", sides=["west", "south"]),
        ],
        via=[dict(kind="cross", quote="乙")],
        routeQuote="经乙至北侧X",
        destination="X",
    )
    d = dict(
        shared=["乙"],
        add=[dict(name="乙", quote="经乙", sides=["south"])],
        decision="accept",
        proposal="保留",
    )
    study = dict(
        spaces=[
            dict(name="Y", quote="独立Y", level=1, separate=True),
            dict(name="乙", quote="经乙", level=1, separate=False),
        ]
    )
    run = Dialogue(
        spec, d, dict(bindings={"X": "n", "独立Y": "sw", "乙": ""}, reason="编号")
    )
    journey.reserve(run, TASK, text, study, [])
    assert [s["name"] for s in study["spaces"]] == ["Y"]
    _, rows, route = fixture()
    plan = study["journey"]
    assert plan["roomLabels"] == {"独立Y": "Y"}
    assert not journey.bind(run, TASK, plan, rows)["issues"]
    assert journey.inspect(plan, rows, route)["passed"]


def test_kept_private_intermediate_cannot_be_claimed_as_shared():
    plan, rows, route = fixture()
    spec = {k: plan[k] for k in ("zones", "via", "destination", "routeQuote")}
    study = dict(spaces=[dict(name="乙", level=1, separate=True)])
    response = dict(shared=[], proposal="通道", decision="accept")
    journey.reserve(Dialogue(spec, response), TASK, "从甲经乙到北侧X，西南Y", study, [])
    recorded = study["journey"]
    assert "conflict" in recorded and not recorded["accepted"]
    proof = journey.inspect(dict(recorded, bindings=plan["bindings"]), rows, route)
    assert proof["routeStatus"] == "unverified" and proof["ordinaryReached"]
