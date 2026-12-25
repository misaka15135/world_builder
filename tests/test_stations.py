"""Stations-1 and Workroom-1. WIR-C2, local ENU, metres and radians."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_furniture_brief import need, setup
from wb import component_edit as edit
from wb import components, furnishing, interiors, stations, workroom
from wb.common import Invalid


def workshop(reverse=False):
    recipe = setup([], size=(23, 21, 10))
    study = recipe["interiorStudy"]
    study["technology"] = "modern"
    spec = [
        "制作区",
        1,
        "oak",
        "paired",
        ["workbench", "desk"],
        [1, 1],
        "open",
        "draft",
    ]
    rooms = interiors.divide(
        1,
        "制作与设计",
        dict(
            level=1,
            north=[["库房", 1, "oak", "axial", ["locker"], [1]]] if reverse else [spec],
            south=[spec] if reverse else [],
        ),
        interiors.space(recipe["sizeM"], "east", 2),
        study,
    )
    recipe["subdivision"]["level1"] = rooms
    return recipe, rooms[-1]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("pattern,count", [("paired", 4), ("rows", 5), ("keep", 3)])
def test_edit_does_not_discard_other_kits(reverse, pattern, count):
    recipe, r = workshop(reverse)
    old = components.restore(recipe)
    edit.apply(
        recipe,
        r["id"],
        dict(stations=dict(kit="workbench", count=count, pattern=pattern)),
    )
    built = components.restore(recipe)
    edit.preflight(built)
    assert built.cells == components.restore(deepcopy(recipe)).cells
    changed = components.difference(old, built)
    assert changed and all(k.startswith(r["id"] + "/workbench") for k in changed)
    if pattern == "keep":
        assert not any("/workbench1/" in k for k in changed)
    result = stations.measure(built, r)
    assert result["count"] == count
    if pattern == "paired":
        points = result["centersM"]
        for i in range(0, count, 2):
            x, y = points[i]
            u, v = points[i + 1]
            assert x == u and abs(v - y) == pytest.approx(1.28, abs=0.001)


@pytest.mark.parametrize(
    "change",
    [
        dict(kit="new", count=3, pattern="rows"),
        dict(kit="desk", count=3, pattern="paired"),
        dict(kit="desk", count=True, pattern="rows"),
        dict(kit="desk", count=-1, pattern="keep"),
        dict(kit="workbench", count=2, pattern="column"),
        dict(kit="workbench", count=2, pattern="paired", extra=True),
    ],
)
def test_reject_invalid_edit(change):
    recipe, r = workshop()
    before = deepcopy(r)
    with pytest.raises(Invalid):
        edit.apply(recipe, r["id"], dict(stations=change))
    assert r == before


def test_over_capacity_and_anchored_protection():
    recipe, r = workshop()
    change = dict(kit="workbench", count=30, pattern="paired")
    with pytest.raises(stations.NoFit):
        stations.edit(recipe, r, change)
    r["anchors"] = [["workbench", "east"]]
    assert "workbench" not in stations.inventory(r)
    r["anchors"] = []
    r["relations"] = [["workbench", "near", "desk", "指定位置"]]
    assert stations.inventory(r) == {}
    r.pop("relations")
    r["entrySlots"] = []
    assert not stations.inventory(r)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("tech", ["traditional", "modern"])
def test_floor_designer_decides_process_and_storage(reverse, tech):
    recipe, r = workshop(reverse)
    r["technology"] = tech
    study = recipe["interiorStudy"]
    study["technology"] = tech
    received = []

    def ask(run, role, action, guide, ctx, check, *args, **kw):
        assert (role, action) == ("E", "delegate")
        brief = ctx["rooms"][0]
        selected = next(
            q
            for q in brief["options"]
            if q["count"] == 4 and q["maxStores"] > 0 and q["pattern"] == "rows"
        )
        candidate = dict(
            room=r["id"],
            option=selected["option"],
            processes=["plane", "join", "draft", "paint"],
            stores=["stock", "bins", "samples"][: selected["maxStores"]],
            reason="备料与分组装配",
        )
        for bad in [
            dict(option=99),
            dict(processes=["draft"]),
            dict(stores=["bad"]),
            dict(room="level9/room2"),
        ]:
            with pytest.raises(Invalid):
                check(dict(decisions=[{**candidate, **bad}]))
        return check(dict(decisions=[candidate]))

    run = SimpleNamespace(log=lambda ev, **kw: received.append((ev, kw)))
    workroom.design(
        run, ask, SimpleNamespace(id="e1"), "分组制作", dict(level1=[r]), study
    )
    assert received[0][0] == "station_review"
    con = components.restore(recipe)
    edit.preflight(con)
    assert con.cells == components.restore(deepcopy(recipe)).cells
    evidence = interiors.audit(con)["level1"]["spaces"][-1]
    assert evidence["supportedProcesses"] == dict(plane=1, join=1, draft=1, paint=1)
    assert evidence["supplyRacks"] >= 1
    assert evidence["taskLights"] == (4 if tech == "modern" else 0)


def test_original_quantity_and_specific_tools_are_not_optional():
    recipe, r = workshop()
    needs = dict(need("workbench", "any", room=r["name"]), mount="join")
    brief, trials = workroom.options(r, dict(requirements=[needs]))
    assert {q[0]["count"] for q in trials} == {1}
    choice = dict(room=r["id"], option=1, processes=["plane"], stores=[], reason="加工")
    with pytest.raises(Invalid):
        workroom.validate(dict(decisions=[choice]), {r["id"]: (brief, trials)})


@pytest.mark.parametrize("reverse", [False, True])
def test_storage_stays_accessible_and_existing_extras_stay_fixed(reverse):
    recipe, r = workshop(reverse)
    path = r["id"]

    def add(kind, n):
        edit.apply(
            recipe,
            path,
            dict(add=[dict(kind=kind, side="free", color="oak") for _ in range(n)]),
        )
        result = components.restore(recipe)
        edit.preflight(result)
        return result

    first = add("cabinet", 4)
    second = add("bench", 2)
    assert all(
        p.startswith((path + "/extra5/", path + "/extra6/"))
        for p in components.difference(first, second)
    )
    assert all(x["access"] == "UseFace-1" for x in r["extras"])
    a, b, d, e = r["boundsM"]
    for n in range(1, 5):
        p = path + f"/extra{n}/top1"
        cell = second.cells[second.index.paths.index(p)]
        assert min(cell[3] - a, d - cell[3], cell[4] - b, e - cell[4]) < 0.70
    assert furnishing.use_face((0, 0, 1, 1), "west") == pytest.approx((1, 0, 1.9, 1))
