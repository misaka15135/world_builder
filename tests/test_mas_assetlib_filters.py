"""Explicit per-axis ENU filtering, strict AND and separately reported partial groups."""

import pytest

from wb.assetlib_tools import AssetTools
from wb.common import Invalid

from .test_mas_assetlib_design import session


def test_sparse_bounds_and_diagnosis(tmp_path):
    cat = session(tmp_path).catalog
    assert cat.search(max_size_m={"X": 0.25})["total"] == 1
    assert (
        cat.search(min_size_m={"y": 0.5}, max_size_m={"x": 0.25, "Z": 0.41})["total"]
        == 1
    )
    assert cat.search(max_size_m=[0.25, 0.25, 0.25])["total"] == 0
    t = AssetTools(cat)
    order = dict(
        tool="search",
        query="wooden missing",
        max_size_m={"x": 0.25},
        cursor=None,
        reason="测试",
    )
    d = t.call(order)["diagnosis"]
    assert d["strictMatches"] == 0 and d["groups"][0]["retainedFraction"] == 1
    assert d["groups"][1]["retainedFraction"] is None
    assert d["partialExamples"][0]["match"] == "partial"
    t.call(order)
    assert t.discovery()["recent"][-1]["repeatOf"] == d["split"]
    assert (
        t.call(dict(tool="search", split=d["split"], indices=[1], reason="自主拆分"))[
            "total"
        ]
        == 1
    )
    blocked = t.call(dict(order, query="wooden", max_size_m={"Z": 0.3}))["diagnosis"]
    assert blocked["strictBeforeFilters"] == 1 and blocked["groups"][0]["count"] == 0
    assert not blocked["partialExamples"]
    assert (
        t.call(dict(tool="search", split=blocked["split"], indices=[1], reason="重查"))[
            "total"
        ]
        == 0
    )
    assert not t.decision and not t.current


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"q": 1},
        {"x": None},
        {"x": False},
        {"z": -1},
        {"X": 1, "x": 2},
        {"Y": float("inf")},
        {"x": float("nan")},
        [0.2],
        [".2", 1, 1],
    ],
)
def test_invalid_bounds(tmp_path, bad):
    cat = session(tmp_path).catalog
    with pytest.raises(Invalid, match="max_size_m"):
        cat.browse(max_size_m=bad)


def test_field_feedback(tmp_path):
    t = AssetTools(session(tmp_path).catalog)
    bad = dict(
        tool="search",
        cursor=None,
        category="unknown",
        max_size_m={"x": 1},
        min_size_m={"X": 2},
        require_maps=["bogus"],
        provider="",
        offset=-2,
    )
    with pytest.raises(Invalid) as error:
        t.call(bad)
    for key in (
        "reason",
        "query",
        "category",
        "max_size_m.x",
        "min_size_m.x",
        "require_maps",
        "provider",
        "offset",
    ):
        assert key in str(error.value)
    with pytest.raises(Invalid, match="相同筛选"):
        t.call(bad)
    assert not t.searches
    view = t.call(dict(tool="browse", reason="核对"))
    assert view["mapAliases"]["roughness"] == "metallicRoughnessTexture"
    assert "G" in view["mapCoverage"]
    assert (
        t.call(
            dict(
                tool="search",
                cursor=None,
                query="",
                require_maps=["roughness"],
                reason="核对",
            )
        )["total"]
        == 0
    )
