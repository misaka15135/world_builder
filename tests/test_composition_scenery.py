"""Exercise the ordinary Compose-1 agents with unmodified map meshes."""

from copy import deepcopy

import numpy as np
import pytest

from wb.composition.flow import BUILD
from wb.composition.geometry import PARTS, SCENERY, TOOLS, prototype, scenery_sizes
from wb.composition.plan import GUIDE
from wb.creation import CreationFlow
from wb.export import GlbExporter
from wb.game_map.props import prop
from wb.library import Library
from wb.parametric import town
from wb.project import Project


def test_new_tools_are_discoverable_without_overriding_existing_programs():
    assert len(TOOLS) == len(set(TOOLS))
    assert PARTS["stall"] is town.market
    assert "building" not in PARTS
    assert all(key in GUIDE and key in BUILD for key in SCENERY)
    assert scenery_sizes(["clock", "pine_tree", "frame"]) == {"pine_tree": [5, 5, 11]}


@pytest.mark.parametrize("key", ["sedan", "box_truck", "wagon", "motorboat"])
def test_vehicle_headings_and_measured_sizes(key):
    original, (length, width, height) = prop(SCENERY[key], 0)
    assert scenery_sizes([key])[key] == [width, length, height]
    shape, _ = prototype(key)
    for color, blocks in original.blocks.items():
        for old, new in zip(blocks, shape.blocks[color], strict=True):
            for values, rotated in ((old[0], new[0]), (old[2], new[2])):
                np.testing.assert_allclose(
                    rotated, values[:, [1, 0, 2]] * [1, -1, 1], atol=1e-7
                )


class Yard:
    model = "offline"
    ready = True
    features = {"barn": "barn_shell", "sedan": "sedan", "pine": "pine_tree"}
    sizes = scenery_sizes(features.values())

    def request(self, role, action, guide, ctx, rec):
        if role == "A":
            return dict(
                kind="compose",
                name="农庄陈列场",
                size=[64, 52, 18],
                aisle=[0, 0, 0],
                environment="outdoor",
                style="乡间春日",
                problem="",
                items=[
                    dict(
                        id=k,
                        name=k,
                        size=deepcopy(self.sizes[v]),
                        count=2 if k == "pine" else 1,
                        mount="floor",
                        detail=v,
                        region="free",
                        features={v: 1},
                    )
                    for k, v in self.features.items()
                ],
            )
        if role == "B":
            return dict(surface="sand", wall="none")
        if role == "C":
            return dict(base="stone", floor="paving", wall="cream", trim="walnut")
        if role == "D":
            return dict(
                zones=dict(
                    barn=[50, 22, 0, 0, 1, "south"],
                    sedan=[20, 64, 0, 0, 1, "south"],
                    pine=[71, 75, 34, 0, 2, "south"],
                )
            )
        if role == "F":
            for k, v in self.features.items():
                assert ctx["evidence"]["parts"][k]["toolCounts"] == {v: 1}
            return {"pass": True, "issues": []}
        if action == "delegate":
            return dict(groups=[dict(name=k, ids=[k]) for k in self.features])
        key = next(iter(ctx["specs"]))
        tool = self.features[key]
        assert ctx["scenerySizeM"] == {tool: self.sizes[tool]}
        return dict(parts=[f"{tool} oak 50 50 50 100 100 100"])


def test_reuse_scenery_in_regular_composition_and_export(tmp_path):
    p = Project(tmp_path / "yard", True)
    candidate = CreationFlow(p, Library(p), Yard(), None).execute(
        "农庄陈列场放一个谷仓外景模型、一辆轿车和两棵松树。"
    )
    p.accept(candidate, p.base)
    saved = Project(p.file.root)
    scene = saved.value.data
    assert scene["settings"]["generator"] == "Compose-1"
    pines = [o for o in scene["objects"] if o["kind"] == "item_pine"]
    assert len(pines) == 2
    assert pines[0]["assetRef"] == pines[1]["assetRef"]
    assert len(pines[0]["materialSlots"]) > 2
    assert GlbExporter().write(saved, tmp_path / "yard.glb")["verified"]
