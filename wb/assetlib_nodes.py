"""SourceNodes-1. Inspect only indexed draws of explicitly addressed glTF nodes."""

from copy import copy, deepcopy

import numpy as np

from .assetlib_preview import render
from .common import AXES, UNITS, Invalid, canonical, digest, fields, require, uid

VERSION = "SourceNodes-1"
MENU = {
    "nodes": "id 填已 inspect 的原件编号，offset 可选。按 glTF 源节点列路径和子树尺寸，不推断用途。只读，不创建实例。",
    "measure_nodes": "source 填 nodes 返回的来源凭据，paths 是已列出的路径数组，scope 填 own 只含节点自身的整张网格，或 subtree 含全部子孙。保留相对位置。不可交叠。",
    "look_nodes": "selection 填 measure_nodes 的选区编号，view 填 iso、front、side 或 top。只观察源选区近景，不代表已提取。",
}
LIMITS = "原件 ENU 米制世界坐标，非 WIR 场景位置。节点和分离距离不证明是独立物件。只读选区，decide 和 reuse 仍指父原件。"


def _stats(parts):
    if not parts:
        return dict(triangles=0, slots=[], boundsM=None, sizeM=None)
    extents = []
    for pos, faces, *_ in parts:
        pts = pos[faces.ravel()]
        extents.append((pts.min(0), pts.max(0)))
    low = np.min([v[0] for v in extents], 0)
    high = np.max([v[1] for v in extents], 0)
    return dict(
        boundsM=[low.tolist(), high.tolist()],
        sizeM=(high - low).tolist(),
        triangles=sum(len(p[1]) for p in parts),
        slots=sorted({p[4] for p in parts}),
    )


def _slots(model, slots):
    out = []
    for slot in slots:
        mat = model.facts["materials"][slot]
        maps = {}
        for channel, index in mat["maps"].items():
            tex = model.textures[index]
            image = tex["source"]
            path = (model.base / model.doc["images"][image]["uri"]).as_posix()
            maps[channel] = dict(
                texture=index,
                image=image,
                uv=0,
                imageSHA256=digest(model.files[path]),
                sizePx=model.facts["imageSizesPx"][image],
            )
        out.append(
            dict(
                slot=slot,
                maps=maps,
                **{
                    k: mat[k]
                    for k in (
                        "baseColorFactor",
                        "metallicFactor",
                        "roughnessFactor",
                        "alphaMode",
                    )
                },
            )
        )
    return out


def _group(model, paths, scope):
    require(scope in ("own", "subtree"), "scope 必须是 own 或 subtree")
    spans = []
    for path in paths:
        info = model.node_spans[tuple(path)]
        start, end = info["start"], info[scope]
        require(end > start, "所选范围没有图元。可查看子树或另选节点")
        spans.append(
            dict(
                path=path,
                parentPath=path[:-1] or None,
                mesh=info["mesh"],
                matrixToENU=info["matrix"],
                primitiveRange=[start, end],
            )
        )
    selected = []
    last = 0
    for item in sorted(spans, key=lambda row: row["primitiveRange"]):
        start, end = item["primitiveRange"]
        require(start >= last, "选区存在重复或相交的子树")
        selected.extend(model.parts[start:end])
        last = end
    return spans, selected


def _crop(model, parts):
    # Tight framing must exclude unreferenced positions in shared accessors.
    crop = copy(model)
    crop.parts = []
    for pos, faces, normals, uv, slot in parts:
        used, indices = np.unique(faces.ravel(), return_inverse=True)
        crop.parts.append(
            (
                pos[used],
                indices.reshape(-1, 3),
                normals[used],
                None if uv is None else uv[used],
                slot,
            )
        )
    return crop


class NodeViews:
    def __init__(self):
        self.sources = {}
        self.listed = {}
        self.selections = {}
        self.views = []

    def menu(self, vision):
        menu = {"nodes": MENU["nodes"]}
        if self.sources:
            menu["measure_nodes"] = MENU["measure_nodes"]
        if self.selections and vision:
            menu["look_nodes"] = MENU["look_nodes"]
        return menu

    def expire(self, key):
        for token, source in list(self.sources.items()):
            if source["id"] == key:
                del self.sources[token], self.listed[token]
        self.selections = {
            token: r for token, r in self.selections.items() if r["id"] != key
        }
        self.views = [r for r in self.views if r["id"] != key]

    def summary(self):
        return deepcopy(
            dict(
                sources=[
                    dict(id=s["id"], source=k, listed=len(self.listed[k]))
                    for k, s in self.sources.items()
                ],
                selections=[
                    {
                        k: r[k]
                        for k in (
                            "selection",
                            "id",
                            "paths",
                            "scope",
                            "sizeM",
                            "triangles",
                        )
                    }
                    for r in list(self.selections.values())[-3:]
                ],
                views=self.views[-3:],
            )
        )

    @staticmethod
    def _open(reader, key):
        require(
            isinstance(key, str) and key in reader.viewed and key in reader.bindings,
            "id 须是当前任务已 inspect 的原件",
        )
        ref = reader.results[key]
        try:
            model = reader.catalog.candidate(ref)
            sha = digest(canonical(model.doc))
            require(sha == reader.viewed[key]["gltfSHA256"], "原件 glTF 已变化")
        except Invalid:
            reader._expire(key, "源节点实物重验失败")
            raise
        return model, dict(
            id=key, parentRef=ref, recordSHA256=reader.bindings[key], gltfSHA256=sha
        )

    def _resolve(self, reader, token):
        require(
            isinstance(token, str) and token in self.sources,
            "source 已过期或不属于当前任务",
        )
        source = self.sources[token]
        model, actual = self._open(reader, source["id"])
        require(actual == source, "源节点绑定已变化")
        return model, source

    def call(self, reader, tool, args):
        header = dict(
            version=VERSION,
            units=UNITS,
            axes=AXES,
            sourceUp="Y",
            readOnly=True,
            limits=LIMITS,
        )
        if tool == "nodes":
            start = args.pop("offset", 0)
            fields(args, "id")
            model, source = self._open(reader, args["id"])
            keys = list(model.node_spans)
            require(
                type(start) is int and 0 <= start < len(keys),
                "offset 从 0 开始，必须落在节点范围",
            )
            token = (
                next((k for k, s in self.sources.items() if source == s), None) or uid()
            )
            items = []
            for path in keys[start : start + 20]:
                info = model.node_spans[path]
                items.append(
                    dict(
                        path=list(path),
                        parentPath=list(path[:-1]) or None,
                        mesh=info["mesh"],
                        ownPrimitives=info["own"] - info["start"],
                        **_stats(model.parts[info["start"] : info["subtree"]]),
                    )
                )
            self.sources[token] = source
            self.listed.setdefault(token, set()).update(keys[start : start + 20])
            return dict(
                header,
                **source,
                source=token,
                items=items,
                total=len(keys),
                offset=start,
                nextOffset=start + 20 if start + 20 < len(keys) else None,
                basis="path 是从根起的节点索引数组，大小、面数与槽位含子树",
            )
        if tool == "measure_nodes":
            fields(args, "source paths scope")
            token, paths, scope = args["source"], args["paths"], args["scope"]
            model, source = self._resolve(reader, token)
            require(
                isinstance(paths, list)
                and 1 <= len(paths) <= 64
                and all(
                    isinstance(path, list)
                    and all(type(i) is int for i in path)
                    and tuple(path) in self.listed[token]
                    for path in paths
                ),
                "paths 需要 1 到 64 条本来源已列出的完整节点路径",
            )
            spans, parts = _group(model, paths, scope)
            stats = _stats(parts)
            result = dict(
                header,
                **source,
                **stats,
                source=token,
                scope=scope,
                paths=paths,
                nodes=spans,
                materials=_slots(model, stats["slots"]),
                matrixBasis="列主序，源节点局部 glTF 坐标至原件 ENU 米。primitiveRange 为从 0 起的左闭右开区间",
            )
            selection = digest(canonical(result))
            result.update(selection=selection)
            self.selections[selection] = deepcopy(result)
            return result
        fields(args, "selection view")
        sel, view = args["selection"], args["view"]
        require(
            isinstance(sel, str) and sel in self.selections,
            "selection 已失效或不属于当前任务",
        )
        require(
            view in ("iso", "front", "side", "top"), "view 需要 iso、front、side 或 top"
        )
        spec = self.selections[sel]
        model, source = self._resolve(reader, spec["source"])
        spans, parts = _group(model, spec["paths"], spec["scope"])
        require(spans == spec["nodes"], "节点范围已变化")
        metrics = {}
        image = render(_crop(model, parts), view=view, size=512, metrics=metrics)
        del model, parts
        notes = reader.vision([view], [image])
        reader.refresh()
        self._resolve(reader, spec["source"])
        require(
            isinstance(notes, list)
            and len(notes) == 1
            and isinstance(notes[0], str)
            and notes[0].isprintable()
            and 0 < len(notes[0].strip()) <= 240,
            "Q 需要一条单行观察",
        )
        result = dict(
            header,
            **source,
            **metrics,
            selection=sel,
            paths=spec["paths"],
            scope=spec["scope"],
            view=view,
            pngSHA256=digest(image),
            observation=notes[0],
            preview="隔离正投影，自适应画幅，基础色与 UV0 近似。未渲染完整 PBR、透明或环境遮挡",
        )
        self.views.append(deepcopy(result))
        return deepcopy(result)
