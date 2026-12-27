"""Read-only Preview-1 build stream. No frame can be offered as a WIR revision."""

import math
from threading import Lock

from .common import AXES, UNITS, uid
from .parametric.kit import surface
from .scene import world


class BuildStream:
    def __init__(self, run, project):
        self.run = run
        self.project = project
        self.lock = Lock()
        self.frames = []
        self.assets = set()
        self.poses = {}
        self.drafts = set()

    def prototype(self, owner, asset, slots, label):
        """Show a geometry-checked first build while room and facade studies run."""
        try:
            with self.lock:
                if not self.frames or owner not in self.poses or owner in self.drafts:
                    return
                frame = self.frames[0]
                prototype = {
                    k: frame[k]
                    for k in (
                        "format",
                        "units",
                        "axes",
                        "projectId",
                        "revision",
                        "candidateId",
                        "buildId",
                        "camera",
                        "textures",
                        "presentation",
                        "lighting",
                    )
                    if k in frame
                }
                mesh = {
                    k: asset.mesh[k]
                    for k in ("positions", "indices", "normals", "parts")
                }
                self.frames.append(
                    dict(
                        prototype,
                        step=len(self.frames) + 1,
                        snapshotId=uid(),
                        label=label,
                        provisional=True,
                        objects=[
                            dict(
                                objectId=owner,
                                meshId=asset.id,
                                materialIds=list(slots),
                                worldMatrix=self.poses[owner],
                                selectable=False,
                            )
                        ],
                        meshes=[]
                        if asset.id in self.assets
                        else [dict(mesh, meshId=asset.id)],
                        materials=[
                            dict(surface(c), materialId=c) for c in sorted(set(slots))
                        ],
                    )
                )
                self.assets.add(asset.id)
                self.drafts.add(owner)
        except Exception as exc:
            self.run.log("preview_error", reason=str(exc)[:120])

    def publish(self, w, ids, assets, label, indoor=False):
        # A broken renderer may not block building or weaken SceneCheck.
        try:
            with self.lock:
                transforms = world(dict(objects=w.objects, rootId="world"))
                if not self.frames:
                    self.poses = {
                        hint["objectId"]: transforms[hint["objectId"]]
                        .flatten("F")
                        .tolist()
                        for hint in getattr(w, "pending_layout", ())
                    }
                objects = []
                meshes = []
                colors = set()
                for row in w.objects:
                    k = row["id"]
                    if k not in ids or not row["assetRef"]:
                        continue
                    a = assets[row["assetRef"]]
                    if a.id not in self.assets:
                        mesh = {
                            key: a.mesh[key]
                            for key in ("positions", "indices", "normals", "parts")
                        }
                        meshes.append(dict(mesh, meshId=a.id))
                        self.assets.add(a.id)
                    slots = row["materialSlots"]
                    colors.update(slots)
                    objects.append(
                        dict(
                            objectId=k,
                            meshId=a.id,
                            materialIds=slots,
                            worldMatrix=transforms[k].flatten("F").tolist(),
                            selectable=False,
                        )
                    )
                if not objects:
                    return
                x, y, z = w.size
                r = math.hypot(x, y, z)
                eye = (
                    [x * 0.5, -0.22 * y, z * 0.42]
                    if indoor
                    else [x * 0.5 + 0.55 * r, y * 0.5 - 0.98 * r, z * 0.24 + 0.62 * r]
                )
                self.frames.append(
                    dict(
                        format="Preview-1",
                        units=UNITS,
                        axes=AXES,
                        projectId=self.project["projectId"],
                        revision=self.project["revision"],
                        snapshotId=uid(),
                        candidateId=None,
                        buildId=self.run.id,
                        step=len(self.frames) + 1,
                        label=label,
                        **(
                            dict(
                                layoutHints=dict(
                                    version="LayoutHints-1", items=w.pending_layout
                                )
                            )
                            if not self.frames and getattr(w, "pending_layout", None)
                            else {}
                        ),
                        objects=objects,
                        meshes=meshes,
                        textures=[],
                        materials=[
                            dict(surface(c), materialId=c) for c in sorted(colors)
                        ],
                        **(
                            dict(presentation=w.presentation, lighting=w.lighting)
                            if getattr(w, "presentation", None)
                            else {"lighting": "night"}
                            if getattr(w, "night", False)
                            else {}
                        ),
                        camera=dict(
                            eye=eye,
                            target=[x * 0.5, y * 0.56, z * 0.22],
                            up=[0, 0, 1],
                            near=0.01,
                            far=r * 30,
                            fovY=1.1 if indoor else 0.93,
                        ),
                    )
                )
        except Exception as exc:
            self.run.log("preview_error", reason=str(exc)[:120])

    def since(self, cursor):
        with self.lock:
            return (
                self.frames[cursor:]
                if type(cursor) is int and 0 <= cursor <= len(self.frames)
                else []
            )
