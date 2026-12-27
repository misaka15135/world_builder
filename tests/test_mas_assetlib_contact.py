"""Post-failure diagnostics must never override SceneCheck."""

from copy import deepcopy

import manifold3d as mf
import numpy as np
import pytest

from wb.assetlib_contact import UnverifiedContact, _probe
from wb.assetlib_local import LocalAssets
from wb.assetlib_scene import enrich, stamp
from wb.common import canonical
from wb.geometry import Asset, basic
from wb.project import Project
from wb.scene import SceneCheck, empty_object

from .test_mas_assetlib_design import session
from .test_mas_assetlib_scene import _flow, _orders, place, scene


@pytest.fixture
def sample(tmp_path):
    c = session(tmp_path).catalog
    ref = c.search()["hits"][0]["ref"]
    return c, c.reuse(c.decide({ref: "检查"}, ref)["decision"])


def test_local_context_keeps_only_current_failure(tmp_path):
    d = session(tmp_path)
    t = LocalAssets(d.run, d.task, target="first", catalog=d.catalog)

    def call(tool, **params):
        return t.call(dict(tool=tool, reason="检查", **params))

    key = call("search", query="")["hits"][0]["id"]
    call("inspect", ids=[key])
    t.call(dict(tool="decide", selected=key, reasons={key: "观察"}))
    call("reuse")
    t.bind(blocked())
    site = call("surfaces", host="desk", path="part1")["items"][0]["site"]
    with pytest.raises(UnverifiedContact):
        call("place", site=site, xy_m=[14, 4], yaw_rad=0)
    assert t.context()["contact"]["status"] == "surfaceInsideSolid"
    call("place", site=site, xy_m=[14.9, 4], yaw_rad=0)
    assert t.context()["contact"] is None


def blocked():
    v = scene()
    obj = empty_object("obstacle", "遮挡", "item", "world", [4, 4, 1.05])
    spec = dict(size=[0.6, 0.8, 0.24])
    asset = Asset(basic("box", spec), "box", spec)
    obj.update(geometry={"type": "mesh"}, assetRef=asset.id, materialSlots=["white"])
    v.assets[asset.id] = asset
    v.data["objects"].append(obj)
    assert SceneCheck().run(v)["collision"] == "pass"
    return v


def test_thin_inside_solid_rejected(sample):
    cat, row = sample
    v = blocked()
    before = canonical(v.data)
    with pytest.raises(UnverifiedContact) as err:
        place(cat, v, row)
    e = err.value.detail
    assert not e["accepted"] and e["status"] == "surfaceInsideSolid"
    assert e["sourceScene"] == stamp(v) and e["revision"] == row["version"]
    assert abs(e["bottomGapM"]) < 1e-7 and e["bottomSamples"] >= 1
    assert e["neighbors"][0]["objectId"] == "obstacle"
    witness = e["neighbors"][0]["checks"][0]
    assert witness["triangle"] == 0 and witness["sample"] == "centroid"
    assert witness["witnessWorldM"] == pytest.approx([14 - 0.1 / 3, 4.1, 1 + 0.4 / 3])
    assert canonical(v.data) == before
    assert place(cat, v, row, xy_m=[14.9, 4])[1]["collision"] == "pass"


def test_handler_returns_retry_facts_and_no_offer(sample):
    cat, _ = sample
    v = blocked()
    flow = _flow(Project(cat.root.parents[1]), [])
    orders = iter(
        _orders()[:5] + [dict(tool="place", xy_m=[14, 4], yaw_rad=0), dict(tool="keep")]
    )
    seen = []

    def request(role, action, guide, ctx, rec, **kwargs):
        assert role == "E"
        seen.append(deepcopy(ctx))
        op = next(orders)
        if op["tool"] == "place":
            op["site"] = ctx["last"]["items"][0]["site"]
        return op if op["tool"] == "decide" else dict(op, reason="检查")

    flow.run.model.request = request
    out, report = enrich(flow, v, "离线回放", catalog=cat)
    last = seen[-1]
    assert last["last"]["contact"]["status"] == "surfaceInsideSolid"
    assert last["last"]["canRetry"] and "submit" not in last["tools"]
    assert out is v and not report["accepted"]


def test_conservative_and_inconclusive_are_distinct():
    box = mf.Manifold.cube((1, 1, 1))
    tri = np.array([[[0.0, 0.0, 0.0], [1.0, 0.0, 1.0], [0.0, 1.0, 1.0]]])
    cube = mf.Manifold.cube((0.05, 0.05, 0.05))
    assert (
        _probe(cube.translate((0.9, 0.9, 0.9)), box, tri, np.eye(4))["status"]
        == "disjointPrisms"
    )
    assert (
        _probe(cube.translate((0.1, 0.1, 0.2)), box, tri, np.eye(4))["status"]
        == "unresolved"
    )
    assert (
        _probe(cube.translate((2.0, 2.0, 2.0)), box, tri, np.eye(4))["status"]
        == "disjoint"
    )
