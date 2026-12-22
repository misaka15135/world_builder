"""The only commit path for a WIR-C2 project."""

import shutil
import threading
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

from filelock import FileLock

from .common import AXES, UNITS, atomic, canonical, decode, digest, inside, require, uid
from .geometry import Asset
from .scene import COLLECTIONS, Scene, SceneCheck, table

FEATURES = ["mesh-1", "trs", "anchors", "keep_clear", "pbr"]
BASE = ("projectId", "revision", "contentHash", "commitId")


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
        d = decode((path or inside(self.root, "scene.wir.json")).read_bytes())
        require(
            d["format"] == "WIR-C2" and d["units"] == UNITS and d["axes"] == AXES,
            "格式、单位或坐标不兼容",
        )
        unknown = set(d["requiredFeatures"]) - set(FEATURES)
        require(not unknown, f"未知必需能力 {unknown}，影响全场")
        require(
            type(d["revision"]) is int and d["revision"] >= 0 and d["projectId"],
            "项目头损坏",
        )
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
            users = [
                o["id"]
                for o in d["scene"]["objects"]
                if o["assetRef"] == k
                or any(
                    t["id"] in o["materialSlots"] and t.get("baseColorTextureId") == k
                    for t in d["scene"]["materials"]
                )
            ]
            error = f"资源缺失或损坏 {ref}，涉及 {users}"
            require(p.is_file() and p.stat().st_size == m["bytes"], error)
            data = p.read_bytes()
            require(digest(data) == k, error)
            if ref.endswith(".json"):
                require(
                    m["version"] == "Mesh-1"
                    and m["units"] == UNITS
                    and m["axes"] == AXES,
                    error,
                )
                assets[k] = Asset(decode(data), **m["source"])
                require(assets[k].id == k, error)
            else:
                assets[k] = Texture(data, m)
        value = Scene(d["scene"], assets)
        SceneCheck().run(value)
        require(value.subset().keys() == assets.keys(), "清单含孤立资源")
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
            require(identity(self.read()[0]) == base, "保存基准已变")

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


def proposal(base, value, cid):
    d = dict(
        base,
        format="WIR-C2",
        units=UNITS,
        axes=AXES,
        requiredFeatures=FEATURES,
        revision=base["revision"] + 1,
        commitId=cid,
        scene=value.data,
        assets=[a.record() for a in value.subset().values()],
    )
    d["contentHash"] = content_hash(d)
    return d


class Project:
    def __init__(self, path, create=False):
        self.file = ProjectFile(path)
        if create:
            self.file.create()
        self.doc, self.value = self.file.read()
        self.candidate = self.previous = None
        self.guard = threading.RLock()
        self.running = None

    @property
    def base(self):
        return identity(self.doc)

    def offer(self, base, value, target=None, run=None, source=None):
        with self.guard:
            require(
                (self.candidate.id if self.candidate else None) == source
                and run == self.running
                and base == self.base == identity(self.file.read()[0]),
                "已存在候选或任务、版本过期",
            )
            value = Scene(
                deepcopy(value.data), value.subset(), deepcopy(value.group_writes)
            )
            for k, a in value.assets.items():
                require(
                    digest(a.data) == k
                    and (not isinstance(a, Asset) or canonical(a.mesh) == a.data),
                    "资产摘要变化",
                )
            evidence = SceneCheck().run(value)
            old = self.candidate
            if old:
                require(
                    target
                    and old.hash
                    == proposal(self.doc, old.value, old.id)["contentHash"],
                    "原候选已变化",
                )
                value.diff(old.value.data, target)
                # A chained group proposal has already checked its latest write set
                # against the sealed predecessor. Cumulative changes may include a pose.
                if old.target != target or old.value.group_writes or value.group_writes:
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
            )
            self.previous = old
            return cid

    def undo_edit(self, cid):
        with self.guard:
            require(
                not self.running
                and self.candidate
                and self.candidate.id == cid
                and self.previous
                and self.previous.base == self.base,
                "没有可撤回的候选修改",
            )
            self.candidate, self.previous = self.previous, None

    def reject(self, cid):
        with self.guard:
            require(
                not self.running and self.candidate and self.candidate.id == cid,
                "候选已失效",
            )
            self.candidate = self.previous = None

    def accept(self, cid, base):
        with self.guard, self.file.lock:
            require(not self.running, "请等待当前任务结束")
            actual, old = self.file.read()
            if (
                cid
                and actual["commitId"] == cid
                and actual["projectId"] == base["projectId"]
                and actual["revision"] == base["revision"] + 1
            ):
                self.doc, self.value = actual, old
                if self.candidate and self.candidate.id == cid:
                    self.candidate = self.previous = None
                return self.base
            c = self.candidate
            require(
                c and cid == c.id and c.base == base == self.base == identity(actual),
                "基准或候选已过期，请重开",
            )
            d = proposal(base, c.value, cid)
            require(
                c.hash == d["contentHash"]
                and c.value.diff(actual["scene"], c.target) == c.changes,
                "候选已变化",
            )
            SceneCheck().run(c.value)
            self.file.write(d, c.value, base)
            self.doc, self.value = self.file.read()
            self.candidate = self.previous = None
            return self.base

    def formal(self):
        d, v = self.file.read()
        require(v and identity(d) == self.base, "请先接受场景，或重新打开最新修订")
        return d, v
