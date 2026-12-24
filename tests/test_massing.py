"""C2.23 landmarks. Offline reference handling and actual ENU mesh solids."""

from copy import deepcopy

import numpy as np
import pytest

from tests.test_handbook import Model, setup_flow
from tests.test_urban import PLAN
from wb.common import uid
from wb.geometry import validate_mesh
from wb.scene import solids
from wb.urban import envelope, handbook, massing


def proposal(*wings):
    return dict(
        variants=[dict(wings=list(wings), roof="tile", detail="arcade", bays=4)]
    )


@pytest.mark.parametrize("body", massing.BODIES)
@pytest.mark.parametrize(
    "roof", ("gable", "hip", "flat", "dome", "spire", "vault", "shell")
)
def test_wing_solids(body, roof):
    reply = proposal([50, 50, 100, 100, 100, roof, body])
    recipe = envelope.validate(reply, True)[0]
    for compact in (True, False):
        a, c = envelope.build(recipe, 3, True, compact=compact).pack("mass")
        xyz = validate_mesh(a.mesh, len(c))
        solids(a.mesh, xyz)
        assert (np.abs(xyz[:, :2]) <= 0.500001).all()
        assert xyz[:, 2].min() == 0 and xyz[:, 2].max() == 1


def test_hidden_feature_does_not_count():
    rectangle = [50, 50, 100, 100, 100, "hip"]
    rows = envelope.validate(
        proposal(rectangle, [50, 50, 20, 20, 70, "spire", "octagon"]), True
    )
    assert massing.silhouette(rows)
    rows = envelope.validate(
        proposal([50, 50, 100, 100, 60, "hip"], [50, 50, 36, 36, 100, "dome", "round"]),
        True,
    )
    assert not massing.silhouette(rows)


def test_repeated_main_form_counts_designs_not_copies():
    a = proposal([50, 50, 100, 100, 100, "vault"])["variants"][0]
    b = dict(a, roof="brick")
    c = proposal([50, 50, 95, 80, 80, "shell"], [50, 30, 15, 15, 100, "vault"])[
        "variants"
    ][0]
    assert massing.repeated_form(a, [("a", a), ("b", b)])
    assert not massing.repeated_form(a, [("a", a), ("a", b)])
    assert not massing.repeated_form(c, [("a", a), ("b", b)])


def test_landmark_dedicated_calls_and_consent(tmp_path):
    flow = setup_flow(tmp_path)
    p = deepcopy(PLAN)
    first = p["landmarks"][0]
    first.update(name="空港大厅")
    p["landmarks"] = [first, dict(first, name="市民剧院")]
    flow.lib.source("市民剧院", "内院保留通风", True)
    flow.lib.source("空港大厅", "禁止传递", False)
    calls = []

    class Inspector(Model):
        plan_relations = True

        def request(self, role, action, guide, ctx, rec):
            if role != "E":
                return super().request(role, action, guide, ctx, rec)
            assert "targets" not in ctx and ctx["landmark"]
            calls.append(ctx["target"]["name"])
            if "similar" in ctx:
                return proposal(
                    [50, 50, 100, 100, 45, "hip"],
                    [50, 50, 30, 30, 100, "spire", "round"],
                )
            if len(calls) == 1:
                return proposal([50, 50, 100, 100, 100, "flat"])
            return proposal([50, 50, 100, 100, 100, "vault"])

    run = flow.run
    run.model = Inspector()
    book = handbook.Handbook(flow, p, "建筑群", precise=False)
    book.buildings([])
    assert not flow.web.started
    refs = book.data["sources"]
    assert "禁止传递" not in str(refs)
    assert any(
        refs[k]["title"] == "市民剧院" for k in book.types["市民剧院"]["citations"]
    )
    root = run.delegate(None, "城市", ["world"], "layout")
    designs = book.envelopes(root, [], p["landmarks"], None, [])
    assert sorted(set(calls)) == ["市民剧院", "空港大厅"]
    assert len(calls) == 4 and designs[0][0]["wings"][0][5] == "vault"
    assert designs[1][0]["wings"][1][5:] == ["spire", "round"]
    assert any(e["event"] == "landmark_contrast" and e["accepted"] for e in run.events)
    run.deliver(root, root.brief(), {"world": {}}, uid())
