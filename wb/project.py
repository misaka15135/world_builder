"""The only commit path for a WIR-C2 project."""

import shutil
import threading
from collections import deque
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

from filelock import FileLock

from .common import (
    AXES,
    UNITS,
    Invalid,
    atomic,
    canonical,
    decode,
    digest,
    inside,
    require,
    uid,
)
from .geometry import Asset, mesh_bytes
from .scene import COLLECTIONS, Scene, SceneCheck, material_images, table

FEATURES = ["mesh-1", "trs", "anchors", "keep_clear", "pbr"]
EXTERNAL = "ExternalMesh-1"
BASE = ("projectId", "revision", "contentHash", "commitId")

# A re-open can create another ProjectFile in the same process. Share only
# full document digests of previously verified large, entirely local maps.
# File existence, path containment, byte size and asset digests are checked on
# every read. No project metadata or geometry is retained by this history.
_verified_maps = deque(maxlen=3)


def content_hash(d):
    body = {
        k: d[k]
        for k in ("format", "requiredFeatures", "units", "axes", "scene", "assets")
    }
    body["requiredFeatures"] = sorted(body["requiredFeatures"])
    body["assets"] = sorted(body["assets"], key=lambda a: a["id"])
    if s := body["scene"]:
        body["scene"] = dict(
            s, **{k: sorted(s[k], key=lambda v: v["id"]) for k in COLLECTIONS}
        )
    return digest(canonical(body))


def _damaged(doc, ref, key):
    scene = doc["scene"]
    # Diagnostic only. Looking up every material of every object for every
    # healthy payload cost far more than reading the payloads on large maps.
    materials = {m["id"] for m in scene["materials"] if key in material_images(m)}
    users = [
        obj["id"]
        for obj in scene["objects"]
        if obj["assetRef"] == key or not materials.isdisjoint(obj["materialSlots"])
    ]
    return Invalid(
        f"正式修订 r{doc['revision']} 资源缺失或损坏 {ref}，涉及 {users}。"
        "请从同一修订的备份恢复该资源，重新打开项目后再交付。"
    )


@dataclass
class Texture:
    data: bytes
    meta: dict

    def record(self):
        return self.meta


class ProjectFile:
    def __init__(self, path):
        self.root = Path(path).resolve()
        self.path = inside(self.root, "scene.wir.json")
        self.lock = FileLock(str(inside(self.root, ".wir.lock")), timeout=4)
        # Keep fingerprints only. A commit verifies the temporary file and the
        # prior revision before reopening the promoted file.
        self._verified = deque(maxlen=2)
        self._canonical_meshes = deque(maxlen=2)

    def _remember_meshes(self, assets):
        # Only called after byte-for-byte canonical validation. Never cache
        # mutable buffers, geometry checks or external licence decisions here.
        self._canonical_meshes.append(
            frozenset(
                k
                for k, a in assets.items()
                if type(a) is Asset and "externalRef" not in a.mesh
            )
        )

    def create(self):
        self.root.mkdir(parents=True, exist_ok=True)
        with self.lock:
            require(
                not any(p.name != ".wir.lock" for p in self.root.iterdir()),
                "新项目需要空目录",
            )
            doc = dict(
                format="WIR-C2",
                requiredFeatures=FEATURES,
                projectId=uid(),
                revision=0,
                commitId=None,
                units=UNITS,
                axes=AXES,
                scene=None,
                assets=[],
            )
            doc["contentHash"] = content_hash(doc)
            atomic(self.path, canonical(doc), self.read, replace=False)

    def read(self, path=None):
        return self._load(path, False)

    def current(self):
        """Check the on-disk header and every referenced asset, without retaining meshes."""
        return identity(self._load(None, True)[0])

    def _load(self, path, header_only):
        raw = (path or inside(self.root, "scene.wir.json")).read_bytes()
        fingerprint = digest(raw)
        verified = fingerprint in tuple(self._verified) or fingerprint in tuple(
            _verified_maps
        )
        d = decode(raw)
        require(
            d["format"] == "WIR-C2" and d["units"] == UNITS and d["axes"] == AXES,
            "格式、单位或坐标不兼容",
        )
        unknown = set(d["requiredFeatures"]) - set(FEATURES) - {EXTERNAL}
        require(
            not unknown,
            f"WIR 版本不兼容，未知必需能力 {unknown}，影响全场。请使用支持这些能力的版本打开。",
        )
        require(
            type(d["revision"]) is int and d["revision"] >= 0 and d["projectId"],
            "项目头损坏",
        )
        # The raw digest covers the entire previous header, including the
        # asserted canonical content hash. Referenced files are always reread.
        if not verified:
            require(d["contentHash"] == content_hash(d), "正式内容摘要不一致")
        if d["revision"] == 0:
            require(
                d["scene"] is None and d["commitId"] is None and d["assets"] == [],
                "空项目无效",
            )
            return d, None
        require(d["commitId"] and d["scene"], "缺少已提交场景")
        assets = {}
        for k, m in table(d["assets"]).items():
            ref = m["path"]
            types = {
                "image/jpeg": ".jpg",
                "image/png": ".png",
                "application/vnd.wb.mesh+json": ".json",
            }
            require(
                m["mediaType"] in types
                and ref == "assets/" + k + types[m["mediaType"]]
                and len(k) == 64,
                "非法资源路径或类型",
            )
            p = inside(self.root, ref)
            if not p.is_file() or p.stat().st_size != m["bytes"]:
                raise _damaged(d, ref, k)
            data = p.read_bytes()
            if digest(data) != k:
                raise _damaged(d, ref, k)
            if verified and header_only:
                continue
            if ref.endswith(".json"):
                if m["version"] != "Mesh-1" or m["units"] != UNITS or m["axes"] != AXES:
                    raise _damaged(d, ref, k)
                if m["source"]["tool"] == "external.gltf":
                    from .assetlib_bridge import restore_asset

                    assets[k] = restore_asset(decode(data), m)
                else:
                    known = verified or any(
                        k in keys for keys in tuple(self._canonical_meshes)
                    )
                    assets[k] = Asset._reopen(k, data, known, **m["source"])
                if assets[k].id != k:
                    raise _damaged(d, ref, k)
            else:
                assets[k] = Texture(data, m)
        if verified and header_only:
            return d, None
        require(
            (EXTERNAL in d["requiredFeatures"])
            == any(o["geometry"].get("external") for o in d["scene"]["objects"]),
            "外部实例的必需能力声明不符",
        )
        value = Scene(d["scene"], assets)
        if not verified:
            SceneCheck().run(value)
        require(value.subset().keys() == assets.keys(), "清单含孤立资源")
        if fingerprint not in tuple(self._verified):
            self._verified.append(fingerprint)
            self._remember_meshes(assets)
        if (
            not verified
            and value.data["settings"].get("generator") == "GameMap-1"
            and len(value.data["objects"]) > 100
            and EXTERNAL not in d["requiredFeatures"]
            and all(
                type(a) in (Asset, Texture)
                and getattr(a, "tool", None) != "external.gltf"
                for a in assets.values()
            )
        ):
            _verified_maps.append(fingerprint)
        return d, value

    def write(self, doc, value, base):
        data = canonical(doc)
        pending = {
            inside(self.root, a.record()["path"]): a.data
            for a in value.subset().values()
        }
        needed = len(data) + sum(len(b) for p, b in pending.items() if not p.exists())
        require(
            shutil.disk_usage(self.root).free > needed,
            "可用空间不足，需要 " + str(needed) + " 字节",
        )
        for p, b in pending.items():
            if not p.exists():
                atomic(p, b, replace=False)
            require(p.read_bytes() == b, "不可变资源冲突 " + p.name)

        def verify(temp):
            self.read(temp)
            require(self.current() == base, "保存基准已变")

        atomic(self.path, data, verify)


def identity(doc):
    return {k: doc[k] for k in BASE}


@dataclass
class Candidate:
    id: str
    base: dict
    target: str | None
    value: Scene
    changes: list
    evidence: dict
    hash: str
    # The cumulative write restriction above is independent of the most recent
    # selection. These fields are session-only and never enter a WIR file.
    edit_target: str | None = None
    component: str | None = None
    recent: tuple[str, ...] = ()
    previous_warnings: tuple[str, ...] = ()


def proposal(base, value, cid):
    d = dict(
        base,
        format="WIR-C2",
        units=UNITS,
        axes=AXES,
        requiredFeatures=FEATURES
        + (
            [EXTERNAL]
            if any(o["geometry"].get("external") for o in value.data["objects"])
            else []
        ),
        revision=base["revision"] + 1,
        commitId=cid,
        scene=value.data,
        assets=[a.record() for a in value.subset().values()],
    )
    d["contentHash"] = content_hash(d)
    return d


class Project:
    MAX_UNDO = 12
    HISTORY_BYTES = 96 * 1024 * 1024

    def __init__(self, path, create=False):
        self.file = ProjectFile(path)
        if create:
            self.file.create()
        self.doc, self.value = self.file.read()
        self.candidate = None
        self._history: list[Candidate] = []
        self.guard = threading.RLock()
        self.running = None

    @property
    def base(self):
        return identity(self.doc)

    @property
    def previous(self):
        return self._history[-1] if self._history else None

    @property
    def undo_depth(self):
        return len(self._history)

    def _remember(self, old):
        self._history.append(old)
        del self._history[: -self.MAX_UNDO]
        # Assets are content-addressed and usually shared. Count superseded
        # payloads once. Always keep the most recent predecessor for comparison.
        kept = set(self.candidate.value.assets)
        size = 0
        for i in range(len(self._history) - 1, -1, -1):
            for key, asset in self._history[i].value.assets.items():
                if key not in kept:
                    size += len(asset.data)
                    kept.add(key)
            if size > self.HISTORY_BYTES:
                del self._history[: min(i + 1, len(self._history) - 1)]
                break

    def _discard(self):
        self.candidate = None
        self._history.clear()

    def offer(self, base, value, target=None, run=None, source=None, *, component=None):
        with self.guard:
            require(
                (self.candidate.id if self.candidate else None) == source
                and run == self.running
                and base == self.base == self.file.current(),
                "已存在候选或任务、版本过期",
            )
            value = Scene(
                deepcopy(value.data),
                value.subset(),
                deepcopy(value.group_writes),
                deepcopy(value.support_refresh),
                deepcopy(value.membership),
            )
            for k, a in value.assets.items():
                require(
                    digest(a.data) == k
                    and (not isinstance(a, Asset) or mesh_bytes(a.mesh) == a.data),
                    "资产摘要变化",
                )
            evidence = SceneCheck().run(value)
            self.file._remember_meshes(value.assets)
            old = self.candidate
            edit_target = target
            previous_warnings = ()
            if old:
                require(
                    target
                    and old.hash
                    == proposal(self.doc, old.value, old.id)["contentHash"],
                    "原候选已变化",
                )
                recent = value.diff(old.value.data, target)
                previous_warnings = tuple(
                    dict.fromkeys(
                        (*old.previous_warnings, *old.evidence.get("warnings", ()))
                    )
                )
                # A chained group proposal has already checked its latest write set
                # against the sealed predecessor. Cumulative changes may include a pose.
                if (
                    old.target != target
                    or old.value.group_writes
                    or value.group_writes
                    or old.value.support_refresh
                    or value.support_refresh
                    or old.value.membership
                    or value.membership
                ):
                    target = None
            changes = value.diff(self.doc["scene"], target)
            cid = uid()
            self.candidate = Candidate(
                cid,
                base,
                target,
                value,
                changes,
                evidence,
                proposal(base, value, cid)["contentHash"],
                edit_target,
                component,
                tuple(recent if old else changes),
                previous_warnings,
            )
            if old:
                self._remember(old)
            return cid

    def undo_edit(self, id):
        with self.guard:
            require(
                not self.running
                and self.candidate
                and self.candidate.id == id
                and self.previous
                and self.previous.base == self.base,
                "没有可撤回的候选修改",
            )
            self.candidate = self._history.pop()

    def reject(self, id):
        with self.guard:
            require(
                not self.running and self.candidate and self.candidate.id == id,
                "候选已失效",
            )
            self._discard()

    def accept(self, id, base):
        with self.guard, self.file.lock:
            require(not self.running, "请等待当前任务结束")
            actual, old = self.file.read()
            if (
                id
                and actual["commitId"] == id
                and actual["projectId"] == base["projectId"]
                and actual["revision"] == base["revision"] + 1
            ):
                self.doc, self.value = actual, old
                if self.candidate and self.candidate.id == id:
                    self._discard()
                return self.base
            c = self.candidate
            require(
                c and id == c.id and c.base == base == self.base == identity(actual),
                "基准或候选已过期，请重开",
            )
            d = proposal(base, c.value, id)
            require(
                c.hash == d["contentHash"]
                and c.value.diff(actual["scene"], c.target) == c.changes,
                "候选已变化",
            )
            SceneCheck().run(c.value)
            self.file.write(d, c.value, base)
            self.doc, self.value = self.file.read()
            self._discard()
            return self.base

    def formal(self):
        d, v = self.file.read()
        require(v and identity(d) == self.base, "请先接受场景，或重新打开最新修订")
        return d, v
