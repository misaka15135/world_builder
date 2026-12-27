"""AssetTools-1 offline contract tests. Never call a provider."""

from unittest.mock import Mock

import pytest

from wb.assetlib_tools import AssetTools
from wb.common import Invalid


@pytest.fixture
def viewed():
    catalog = Mock()
    tools = AssetTools(catalog)
    tools.results = {"c1": "a" * 64, "c2": "b" * 64}
    tools.viewed = dict.fromkeys(tools.results, {})
    return tools


def test_decide_only_needs_item_reasons(viewed):
    reasons = {"c1": "保留作比较", "c2": "符合所需比例"}
    order = dict(tool="decide", selected="c2", reasons=reasons)
    assert viewed.call(order) == dict(selected="c2", rejected=["c1"])
    viewed.catalog.decide.assert_called_once_with(
        {"a" * 64: reasons["c1"], "b" * 64: reasons["c2"]}, "b" * 64
    )
    assert "reason" not in order


@pytest.mark.parametrize(
    "update",
    [
        {"reason": "另选其他候选"},
        {"reasons": {"c2": "只说明选中项"}},
        {"reasons": {"c1": " ", "c2": "采用"}},
        {"selected": "c3"},
    ],
)
def test_conflict_or_incomplete_reasons_cannot_write(viewed, update):
    order = dict(tool="decide", selected="c2", reasons={"c1": "外形不符", "c2": "采用"})
    with pytest.raises(Invalid, match="decide"):
        viewed.call({**order, **update})
    viewed.catalog.decide.assert_not_called()
    assert viewed.decision is None


def test_reject_everything(viewed):
    viewed.catalog.decide.return_value = {"selected": None}
    result = viewed.call(
        dict(tool="decide", selected=None, reasons={"c1": "过高", "c2": "过宽"})
    )
    assert result == dict(selected=None, rejected=["c1", "c2"])
    assert "reuse" not in viewed.menu()


def test_non_decision_reason_is_explicit(viewed):
    with pytest.raises(Invalid, match="search.reason"):
        viewed.call(dict(tool="search", query=""))
    assert viewed.call(dict(tool="stop", reason="无适用资产")) == {"end": "stop"}
