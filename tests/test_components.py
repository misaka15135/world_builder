"""Components-1 hierarchy, migration, edit boundaries and owner decisions."""

import json
import shutil
from copy import deepcopy
from pathlib import Path

import pytest

from tools.live_components import PROMPT, ROOM, TARGET
from wb import component_edit as edit
from wb import components
from wb.common import Invalid
from wb.creation import CreationFlow
from wb.geometry import BlenderBuilder, detect
from wb.library import Library
from wb.project import Project
from wb.scene import table

SOURCE = Path(__file__).resolve().parents[1] / "examples/components/WIR"
ONE = ROOM + "/rack1"
TWO = ROOM + "/rack2"


def recipe():
    return table(
        json.loads((SOURCE / "scene.wir.json").read_bytes())["scene"]["objects"]
    )[TARGET]["geometry"]["architecture"]


def test_binding_scope_and_transformed_room():
    a = recipe()
    assert edit.selected_path(a, PROMPT) == ROOM
    assert edit.selected_path(a, PROMPT, ONE) == ONE
    assert edit.selected_path(a, "把藏书室（level2/room9）书架整齐排列") == ROOM
    before = components.restore(a)
    edit.preflight(before)
    windows = before.index.nodes[ROOM]["windows"]
    assert windows and all(
        w in edit.neighbors(before.index.nodes, ROOM) for w in windows
    )
    assert not components.within(TWO, ONE)
    assert not components.within(ONE + "0", ONE)
    edit.apply(a, ONE, dict(color="teal"))
    after = components.restore(a)
    changed = components.difference(before, after)
    assert len(changed) > 10 and all(components.within(p, ONE) for p in changed)
    edit.apply(a, ONE, dict(moveM=[0, 0, 0.3]))
    with pytest.raises(Invalid, match="底面"):
        edit.preflight(components.restore(a))
    edit.apply(a, ROOM, dict(fixture="fireplace"))
    assert ONE not in a["overrides"]
    assert any("mantel" in k for k in components.restore(a).index.paths)
    edit.apply(a, ROOM, dict(fixture="desk", detail=True))
    desk = components.restore(a)
    assert any("/lamp1/shade" in k for k in desk.index.paths)
    edit.preflight(desk)


def test_tree_requires_full_non_overlapping_partition():
    t = dict(
        version=components.VERSION,
        nodes=[dict(id="x", parentId=None), dict(id="x/y", parentId="x")],
        spans={"x/y": [0, 9]},
    )
    components.validate(t, 9)
    for bad in ([3, 6], [0, 6], [0, 8]):
        with pytest.raises(Invalid):
            components.validate(dict(t, spans={"x/y": bad}), 9)
    with pytest.raises(Invalid):
        components.validate(dict(t, nodes=t["nodes"][::-1]), 9)


class Reviewer:
    model = "offline"
    ready = True
    approved = False

    def request(self, role, action, guide, ctx, rec):
        if role == "A":
            return dict(
                change=dict(color="teal"),
                related=[dict(path=TWO, change=dict(color="brass"))],
                problem="",
            )
        if role == "E":
            assert set(ctx["jointPlan"]) == {ONE, TWO}
            assert ctx["scope"] == (TWO if ctx["related"] else ONE)
            return dict(approved=self.approved or not ctx["related"], reason="scope")
        assert role == "F" and len(ctx["componentEdit"]["reviewed"]) == 2
        return {"pass": True, "issues": []}


def test_related_review_atomic(tmp_path):
    p = Project(shutil.copytree(SOURCE, tmp_path / "WIR"))
    old = deepcopy(p.base)
    a = table(p.value.data["objects"])[TARGET]
    mesh = p.value.assets[a["assetRef"]].mesh
    assert (
        components.binding(components.restore(a["geometry"]["architecture"]), mesh)
        == mesh["components"]
    )
    model = Reviewer()

    def create():
        return CreationFlow(p, Library(p), model, BlenderBuilder(detect()))

    prompt = "把本书架改为青色，第二个书架改为黄铜"
    with pytest.raises(Invalid, match="责任 E"):
        create().execute(prompt, TARGET, component=ONE)
    assert p.base == old and not p.running and not p.candidate
    if not detect():
        return
    model.approved = True
    flow = create()
    flow.execute(prompt, TARGET, component=ONE)
    assert p.base == old and p.candidate.changes == [TARGET]
    b = table(p.candidate.value.data["objects"])[TARGET]
    changed = components.difference(
        *[components.restore(o["geometry"]["architecture"]) for o in (a, b)]
    )
    assert changed and all(
        any(components.within(k, scope) for scope in [ONE, TWO]) for k in changed
    )


def test_desk_surface():
    a = recipe()
    edit.apply(a, ROOM, dict(fixture="desk", detail=True))
    path = ROOM + "/desk1"
    old = components.restore(a)
    edit.apply(
        a,
        path,
        dict(
            color="walnut",
            surface=[dict(kind="book", color=k) for k in ("wine", "jade", "navy")],
        ),
    )
    c = components.restore(a)
    edit.preflight(c)
    assert len(c.cells) == len(old.cells) + 9
    assert all(components.within(k, path) for k in components.difference(old, c))
    assert components.signatures(c) == components.signatures(
        components.restore(json.loads(json.dumps(a)))
    )
    edit.apply(a, path + "/book1/cover1", dict(color="red"))
    assert components.restore(a).cells[-9][2] == "red"
    edit.apply(a, path, dict(surface=[dict(kind="tray", color="oak")]))
    edit.preflight(components.restore(a))
    with pytest.raises(Invalid):
        edit.apply(a, path, dict(surface=[dict(kind="unknown", color="oak")]))
    edit.apply(a, path + "/book1", dict(moveM=[0, 0, 0.1]))
    with pytest.raises(Invalid, match="贴合"):
        components.restore(a)
