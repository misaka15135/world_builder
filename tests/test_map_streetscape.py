"""MapStreets-1. WIR lots and frontage alignment, ENU metres, no remote calls."""

from collections import Counter

import pytest
import shapely as sh

from wb.game_map.ensemble import _facades, _fields
from wb.game_map.fabric import LABELS, Districts
from wb.game_map.streetscape import GABLED, TRADITIONAL, fit_zone, kinds_for
from wb.scene import matrix


def test_agent_catalog_keeps_legacy_plans_stable_and_filters_anachronisms():
    assert not (TRADITIONAL | {"fieldPlot"}) & kinds_for({}, LABELS).keys()
    p = dict(setting="preindustrial")
    options = kinds_for(p, LABELS)
    assert {
        "croft",
        "fieldPlot",
        "guildHouse",
        "guildShop",
        "guildHall",
    } <= options.keys()
    assert (
        not {"tower", "lamp", "neonTower", "market", "car", "crane", "saloon"}
        & options.keys()
    )
    assert "tower" in kinds_for(dict(setting="mixed"), LABELS)
    row = dict(grouping="scatter", objects=["tower", "wagon", "oak"])
    fit_zone(p, dict(name="陶工街区", purpose="沿街制陶作坊与商铺"), row)
    assert row["objects"] == ["guildHall", "guildShop", "guildHouse", "wagon", "oak"]
    assert row["grouping"] == "avenue"
    for purpose in ("高山湖泊", "废弃村落遗址", "孤立农舍", "无人岛"):
        sparse = dict(grouping="scatter", objects=["pine", "rock"])
        fit_zone(p, dict(name="北岛", purpose=purpose), sparse)
        assert sparse == dict(grouping="scatter", objects=["pine", "rock"])


@pytest.mark.parametrize(
    "style,expected",
    [
        ("河港边的木骨架与红瓦山墙", GABLED),
        ("土坯平顶、浅色石灰抹面", {"terraceHouse"}),
        ("木构深檐，街面建骑楼", {"eaveHouse"}),
    ],
)
def test_roof_forms_constrain_agent_vocabulary_and_district_fit(style, expected):
    p = dict(setting="preindustrial", style=style)
    assert kinds_for(p, LABELS).keys() & TRADITIONAL == expected
    row = dict(grouping="scatter", objects=["stall", "tower"])
    fit_zone(p, dict(name="市集", purpose="店铺与民居"), row)
    assert set(row["objects"]) & TRADITIONAL
    assert set(row["objects"]) <= expected | {"stall"}


def _lots():
    districts = [
        dict(role=role, name=use, purpose=use, siting=side)
        for role, use, side in [
            ("zone1", "农田、果园与村舍", "west"),
            ("zone2", "市集商铺", "center"),
            ("zone3", "工坊与住宅", "east"),
        ]
    ]
    p = dict(
        theme="custom",
        setting="preindustrial",
        layout="blocks",
        name="试验街区",
        size=[470, 370],
        water="dry",
        viaduct=False,
        density="balanced",
        time="day",
        districts=districts,
    )
    site = dict(
        seed=4051,
        skew=0.78,
        entry="west",
        layout="bend",
        wave=[-3, 1, 3, -1, 2, -3, 1],
        riseM=0,
    )
    roads = dict(
        order=[z["role"] for z in districts],
        avenueM=8,
        blockM=78,
        mode="walk",
        loopName="环线",
        cutName="近道",
        turn=0.7,
    )
    # Isolate street generation from the independent district landmarks.
    f = Districts(
        dict(plan=p, site=site, traffic=roads, zones={}, art=dict(trees="oak"))
    )
    for d in districts:
        f.zones[d["role"]] = fit_zone(
            p, d, dict(grouping="scatter", objects=["oak"], intensity=1)
        )
    _fields(f, "zone1")
    _facades(f)
    return f


def test_road_facing_front_doors_and_continuous_mixed_frontage():
    f = _lots()
    counts = Counter(u["type"] for u in f.units.values())
    assert all(counts[k] > 1 for k in GABLED | {"fieldPlot", "orchardPlot"})
    assert sum(counts[k] for k in TRADITIONAL) > 90
    assets = set()
    for ident, unit in f.units.items():
        assert not f.net.reserved.intersects(sh.box(*unit["bounds"]))
        if unit["type"] not in TRADITIONAL:
            continue
        obj, key, _ = f.data.specs[ident]
        assets.add(key)
        local = matrix(obj["transform"])
        x, y, _ = unit["center"]
        # The local -Y entrance must see a real street within a short approach.
        target = local @ [0, -24, 0, 1]
        assert f.net.roadbed.intersects(sh.LineString([(x, y), target[:2]]))
    assert len(assets) >= 10
