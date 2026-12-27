"""Read-only presentation of a WIR-C2 scene and its optional candidate."""

from ..architecture import ADJUST, INTERIOR
from ..composition.plan import EXAMPLES as GENERAL
from ..creation import EXAMPLE
from ..finish_brief import label
from ..geometry import PALETTE
from ..parametric.plan import EXAMPLES
from ..scene import project, table
from .changes import describe


def reuse_buffers(snap, known):
    """PreviewDelta-1. Omit only byte-identical mesh arrays and image data.

    Like Preview-1, coordinates are ENU metres. Topology spans, paint slots,
    transforms, selection, references and camera always belong to this response.
    The client's list is a hint, never an asset read or write capability.
    """
    if not known or snap["format"] != "Preview-1":
        return
    for mesh in snap["meshes"]:
        ref = mesh["meshId"].partition("@")[0]
        if ref in known:
            mesh["reuse"] = ref
            for key in ("positions", "indices", "normals", "uv0"):
                mesh.pop(key, None)
            snap["format"] = "PreviewDelta-1"
    for tex in snap["textures"]:
        if tex["textureId"] in known:
            tex["reuse"] = tex["textureId"]
            tex.pop("dataBase64", None)
            snap["format"] = "PreviewDelta-1"


def workbench_state(p, settings, library, candidate, previous=False, known=frozenset()):
    c = p.candidate
    current = p.previous if previous else c if candidate else None
    scene = current.value if current else p.value
    info = dict(
        formalCount=len(p.doc["scene"]["objects"]) if p.value else 0,
        path=str(p.file.root),
        name=p.file.root.name,
        base=p.base,
        cfg=settings.data.copy(),
        assetLibrary=settings.pin.status.copy(),
        ready=settings.model.ready,
        blenderReady=bool(settings.builder),
        web=bool(library and library.data["web"]),
        example=EXAMPLE,
        examples={**EXAMPLES, **GENERAL, "interior": INTERIOR, "adjust": ADJUST},
        view="previous"
        if previous and current
        else "candidate"
        if current
        else "formal",
        candidate=None,
        objects=[],
        snap=None,
        colors=list(PALETTE),
    )
    if c:
        info["candidate"] = dict(
            id=c.id,
            changes=c.changes,
            evidence=c.evidence,
            target=c.target,
            canUndo=bool(p.previous),
            previousId=p.previous.id if p.previous else None,
            undoDepth=p.undo_depth,
            latestChanges=list(c.recent),
            summary=describe(p.previous.value if p.previous else p.value, c),
            component=c.component,
            previousWarnings=list(c.previous_warnings),
        )
        last = c.edit_target
        if last:
            info["candidate"]["lastTarget"] = last
            info["candidate"]["diff"] = [
                dict(
                    parameters=s.assets[o["assetRef"]].parameters
                    if o["assetRef"]
                    else {},
                    componentMaterials=o["geometry"].get("partColors", {}),
                    position=o["transform"]["translationM"],
                    material=o["materialSlots"],
                    transform=o["transform"],
                    **(
                        {
                            "building": {
                                k: o["geometry"]["architecture"].get(k)
                                for k in (
                                    "plan",
                                    "strategy",
                                    "subdivision",
                                    "overrides",
                                )
                            }
                        }
                        if o["geometry"].get("architecture")
                        else {}
                    ),
                )
                for s in (p.previous.value if p.previous else p.value, c.value)
                for o in s.data["objects"]
                if o["id"] == last
            ]
    if scene:
        info["finishLabels"] = {
            m["id"]: label(m["id"])
            for m in scene.data["materials"]
            if label(m["id"]) != m["id"]
        }
        recipes = table(scene.data["recipes"])
        mounts = {}
        for relation in scene.data["relations"]:
            mounts.setdefault(relation["objectId"], relation)
        info["objects"] = [
            dict(
                o,
                params=scene.assets[o["assetRef"]].parameters if o["assetRef"] else {},
                recipe=recipes.get(o["geometry"].get("ref")),
                mount=mounts.get(o["id"]),
            )
            for o in scene.data["objects"]
        ]
        info["settings"] = scene.data["settings"]
        try:
            info["snap"] = project(scene, p.doc, current.id if current else None)
            from ..retrofit import offers

            offers(scene, info["objects"], info["snap"])
            reuse_buffers(info["snap"], known)
        except Exception as e:
            info["diagnostic"] = str(e)
    return info
