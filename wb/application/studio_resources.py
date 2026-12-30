"""Studio-1. Shared C2 resources in metres, radians and right-handed ENU."""

import logging
import sqlite3
from collections import ChainMap
from pathlib import Path
from threading import RLock

from ..assetlib_mount import MAX_INDEX, ReadOnlyLibrary
from ..assetlib_source import read_file
from ..common import AXES, UNITS, Invalid, digest, inside, require
from ..library import Library

LOG = logging.getLogger(__name__)


class _StudioPin:
    """Only the server can select and approve the original asset collection."""

    def __init__(self, root):
        self._lock = RLock()
        self._source = None
        self.library = None
        self.status = dict(state="off", count=0)
        if root is not None:
            root = Path(root)
            require(
                root.is_absolute()
                and not root.drive.startswith("\\")
                and root.resolve() == root,
                "只读库需要本地绝对路径",
            )
            index = inside(root, "library/assetlib-v1/catalog.json")
            self._source = ReadOnlyLibrary(root, digest(read_file(index, MAX_INDEX)))
            self.refresh()

    def refresh(self):
        with self._lock:
            if self._source is None:
                return None
            try:
                count = self._source.info()["originals"]
                require(count, "只读库内没有可用的原件")
                self.library = self._source
                self.status = dict(state="ready", count=count)
            except (OSError, RuntimeError, ValueError, TypeError):
                self.library = None
                self.status = dict(state="unavailable", count=0)
            return self.library

    def attach(self, root):
        raise Invalid("只读库由工作室管理员配置")

    def detach(self):
        raise Invalid("只读库由工作室管理员配置")


class StudioResources:
    """One owner, one writer lock and one search index per studio process."""

    def __init__(self, root: Path, asset_root: Path | None = None):
        self.pin = _StudioPin(asset_root)
        self._closed = False
        self.warning = ""
        self._library = None
        self._lock = RLock()
        store = None
        try:
            directory = inside(root, "resources")
            directory.mkdir(parents=True, exist_ok=True)
            store = Library(directory=directory)
            data = store.data
            require(
                data["units"] == UNITS
                and data["axes"] == AXES
                and all(
                    isinstance(data[key], dict)
                    for key in ("sources", "skills", "assets")
                )
                and isinstance(data.get("architectureGuides", {}), dict),
                "共享资源记录格式无效",
            )
            data["web"] = False
            data.setdefault("architectureGuides", {})
            self._library = store
            self._lock = store.lock
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            IndexError,
            RuntimeError,
            OverflowError,
            sqlite3.Error,
        ) as exc:
            # Never replace a failed catalogue with a writable empty one. WIR
            # files contain their own assets and remain usable without it.
            if store is not None:
                store.close()
            self.warning = (
                "工作室共享资源库读取失败，已停用检索和登记。"
                "仍可查看和导出完整的正式项目，请联系管理员检查资源记录并重启服务。"
            )
            LOG.warning("%s（%s）", self.warning, type(exc).__name__)

    def open(self, project):
        # Never import a project's private library or read paths from its WIR.
        with self._lock:
            require(not self._closed, "工作室资源库已关闭")
            require(self._library is not None, self.warning)
            return _WorkspaceLibrary(self)

    def close(self):
        with self._lock:
            self._closed = True
            if self._library is not None:
                self._library.close()


class _WorkspaceLibrary:
    """Each project session grants web access independently of other sessions."""

    def __init__(self, owner):
        self._owner = owner
        self.lock = owner._library.lock
        self._view = ChainMap({"web": False}, owner._library.data)
        self._closed = False

    @property
    def _store(self):
        require(not self._closed and not self._owner._closed, "工作室资源库已关闭")
        return self._owner._library

    @property
    def data(self):
        require(not self._closed and not self._owner._closed, "工作室资源库已关闭")
        return self._view

    @property
    def chunks(self):
        return self._store.chunks

    def allow_web(self, value):
        with self.lock:
            require(type(value) is bool, "请确认是否允许网页检索")
            self.data["web"] = value

    def close(self):
        with self.lock:
            self._view["web"] = False
            self._closed = True

    def save(self):
        with self.lock:
            self._store.save()

    def source(self, title, text=None, share=False):
        with self.lock:
            self._store.source(title, text, share)

    def search(self, query, web=None, shared=False):
        # The store releases its lock before any network I/O.
        return self._store.search(query, web, shared)

    def record(self, key, item, asset=None, active=lambda: True, sample=None):
        with self.lock:
            self._store.record(key, item, asset, active, sample)

    def register(self, name, a, slots, kind, **appearance):
        with self.lock:
            return self._store.register(name, a, slots, kind, **appearance)

    def load_textures(self, item):
        return self._store.load_textures(item)

    def load_asset(self, item):
        return self._store.load_asset(item)

    def load_sample(self, evidence):
        return self._store.load_sample(evidence)
