"""UC05 temporary WIR rehearsal with real Blender geometry and fixed offline decisions.

Run python -m tools.interior_rehearsal with the development dependencies installed.
Checks local edits, undo, acceptance and reopening. This does not assess a live
model's ability to interpret prompts. No credentials or existing projects are used.
"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.test_architecture import Architect
from wb import VERSION
from wb.architecture import split_layers
from wb.common import AXES, UNITS, canonical, digest
from wb.creation import CreationFlow
from wb.geometry import BlenderBuilder, detect
from wb.library import Library
from wb.project import Project
from wb.scene import table

LEFT, RIGHT = "item_house_0001", "item_house_0002"


class Revision(Architect):
    def request(self, role, action, guide, c, receipt):
        if role == "A" and "current" in c:
            return dict(patch=dict(rooms=["banquet", "bedroom"]), problem="")
        return super().request(role, action, guide, c, receipt)


def inspect_buildings(scene):
    objects = table(scene.data["objects"])
    target = objects[LEFT]
    layers = split_layers(scene.assets[target["assetRef"]].mesh)
    return layers, objects, target["geometry"]["architecture"]


def rehearse():
    if not __debug__:
        raise RuntimeError("Run without -O so all checks execute.")
    blender = detect()
    if not blender:
        raise RuntimeError("UC05 rehearsal requires Blender.")
    builder = BlenderBuilder(blender)
    with TemporaryDirectory(prefix="wb-uc05-") as tmp:
        project = Project(Path(tmp) / "demo", True)

        def flow(model=Architect):
            return CreationFlow(project, Library(project), model(), builder, web=False)

        initial = flow().execute("两座会馆")
        project.accept(initial, project.base)
        before, objects, _ = inspect_buildings(project.value)
        original = project.base.copy()
        shared = objects[LEFT]["assetRef"]
        assert objects[RIGHT]["assetRef"] == shared
        original_bytes = project.value.assets[shared].data

        first = flow().execute(
            "只给第一座加一楼宴会厅和二楼图书室，保持门窗与右侧会馆不动", LEFT
        )
        layers, first_objects, recipe = inspect_buildings(project.candidate.value)
        assert (
            project.candidate.changes == [LEFT]
            and first_objects[RIGHT] == objects[RIGHT]
        )
        assert recipe["plan"]["rooms"] == ["banquet", "library"]
        second = flow(Revision).execute("仅把第二层换成卧室", LEFT, source=first)
        revised, second_objects, edit = inspect_buildings(project.candidate.value)
        assert edit["plan"]["rooms"] == ["banquet", "bedroom"]
        assert revised["level2"] != layers["level2"]
        assert all(revised[k] == layers[k] for k in ("level1", "shell", "roof"))
        assert (
            project.candidate.changes == [LEFT]
            and second_objects[RIGHT] == objects[RIGHT]
        )
        assert project.base == original and project.undo_depth == 1
        project.undo_edit(second)
        assert project.candidate.id == first
        assert inspect_buildings(project.candidate.value)[0] == layers
        project.accept(first, original)

        saved = Project(project.file.root)
        final, after, recipe = inspect_buildings(saved.value)
        assert saved.base["revision"] == original["revision"] + 1
        assert final == layers and set(final) == {"shell", "roof", "level1", "level2"}
        assert final["shell"] == before["shell"] and final["roof"] == before["roof"]
        assert after.keys() == objects.keys() and after[LEFT]["assetRef"] != shared
        assert all(obj == after[k] for k, obj in objects.items() if k != LEFT)
        assert saved.value.assets[shared].data == original_bytes
        assert recipe["plan"]["rooms"] == ["banquet", "library"]
        counts = recipe["evidence"]["counts"]
        assert counts["levels"] == 2 and counts["flights"] == 1
        assert counts["door"] > 0 and counts["window"] > 0
        return dict(
            check="UC05",
            result="PASS",
            version=VERSION,
            units=UNITS,
            axes=AXES,
            builder="Blender",
            model="offline fixture, no live prompt evaluation",
            target=LEFT,
            unchangedObjects=len(after) - 1,
            revisions=[original["revision"], saved.base["revision"]],
            undoneRooms=edit["plan"]["rooms"],
            savedRooms=recipe["plan"]["rooms"],
            counts=counts,
            unchangedLayers={k: digest(canonical(final[k])) for k in ("shell", "roof")},
        )


if __name__ == "__main__":
    print(json.dumps(rehearse(), ensure_ascii=False, indent=2))
