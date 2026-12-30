"""Shared project catalogue and WIR-C2 archive transfer. ENU metres and radians."""

import logging
import re
import shutil
import stat
import threading
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile
from zlib import error as CompressionError

from ..common import (
    AXES,
    UNITS,
    Invalid,
    atomic,
    canonical,
    decode,
    inside,
    require,
    uid,
)
from ..project import Project, content_hash, identity

UPLOAD_LIMIT = 256 * 1024 * 1024
EXPANDED_LIMIT = 512 * 1024 * 1024
FILE_LIMIT = 4096
MANIFEST = "scene.wir.json"
ASSET_FILE = re.compile(r"assets/[a-f0-9]{64}\.(json|jpg|png)")
LOG = logging.getLogger(__name__)


def _revision(doc):
    """A studio source must have a base that the revision API can send back."""
    revision = doc["revision"]
    require(
        doc["format"] == "WIR-C2"
        and doc["units"] == UNITS
        and doc["axes"] == AXES
        and type(revision) is int
        and revision >= 0
        and isinstance(doc["projectId"], str)
        and 0 < len(doc["projectId"]) <= 1024
        and (
            doc["commitId"] is None
            if revision == 0
            else isinstance(doc["commitId"], str) and 0 < len(doc["commitId"]) <= 1024
        ),
        "工作室无法识别该正式版本",
    )
    return revision


class WirTransfer:
    """Packages contain the committed graph and exactly its content-addressed assets."""

    @staticmethod
    def unpack(stream, target):
        try:
            with ZipFile(stream) as z:
                entries = z.infolist()
                require(
                    len(entries) <= FILE_LIMIT + 1
                    and sum(i.file_size for i in entries) <= EXPANDED_LIMIT,
                    "WIR 包文件过多或展开后超过 512 MiB",
                )
                names = set()
                for entry in entries:
                    name = entry.filename
                    mode = stat.S_IFMT(entry.external_attr >> 16)
                    require(
                        entry.orig_filename == name
                        and name not in names
                        and entry.compress_type in (ZIP_STORED, ZIP_DEFLATED)
                        and not entry.flag_bits & 1
                        and mode
                        in (0, stat.S_IFDIR if entry.is_dir() else stat.S_IFREG),
                        "WIR 包存在重复、加密、链接或不支持的条目",
                    )
                    names.add(name)
                    if name == "assets/" and entry.is_dir():
                        require(entry.file_size == 0, "WIR 目录项不能包含数据")
                        continue
                    require(
                        name == MANIFEST or ASSET_FILE.fullmatch(name),
                        "WIR 压缩包仅允许根目录场景和对应资产",
                    )
                    file = inside(target, name)
                    file.parent.mkdir(exist_ok=True)
                    with z.open(entry) as src, file.open("xb") as out:
                        shutil.copyfileobj(src, out, 1024 * 256)
                    require(file.stat().st_size == entry.file_size, "WIR 条目长度不符")
                names.discard("assets/")
                require(
                    MANIFEST in names and len(names) <= FILE_LIMIT,
                    "WIR 包缺少场景或条目过多",
                )
                project = Project(target)
                require(
                    names == {MANIFEST, *(a["path"] for a in project.doc["assets"])},
                    "请仅包含清单引用的资产",
                )
                return _revision(project.doc)
        except (
            BadZipFile,
            CompressionError,
            EOFError,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
            IndexError,
            RuntimeError,
            OverflowError,
            RecursionError,
        ) as exc:
            raise Invalid("WIR 压缩包无效，请检查清单、版本、资产及其摘要") from exc

    @staticmethod
    def pack(project, destination):
        header = project.file.current()
        require(header == project.base, "正式项目已改变，请刷新后重新下载")
        # Bind the exact bytes in the ZIP and the asset list to one formal read.
        # The in-memory view may have changed while the user was editing.
        raw = inside(project.file.root, MANIFEST).read_bytes()
        doc = decode(raw)
        require(identity(doc) == header, "下载期间正式项目有变更，请重试")
        with ZipFile(destination, "w", compression=ZIP_DEFLATED, compresslevel=3) as z:
            z.writestr(MANIFEST, raw)
            for asset in doc["assets"]:
                name = asset["path"]
                require(ASSET_FILE.fullmatch(name), "正式项目引用的资产路径无效")
                z.write(inside(project.file.root, name), name)
        require(project.file.current() == header, "下载期间正式项目有变更，请重试")
        return header


@dataclass
class ProjectEntry:
    key: str
    name: str
    path: Path
    revision: int
    writer: object = None

    def summary(self):
        return dict(
            id=self.key,
            name=self.name,
            revision=self.revision,
            writer=self.writer.account.name if self.writer else None,
        )


class StudioProjects:
    """One process owns a studio. File reads do not hold the catalogue lock."""

    def __init__(self, root: Path):
        self.root = root / "projects"
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.entries = {}
        self.warnings = []
        for folder in self.root.iterdir():
            if not re.fullmatch("[0-9a-f]{32}", folder.name):
                continue
            stage = "项目登记"
            try:
                path = inside(self.root, folder.name)
                title = decode(inside(path, "title.json").read_bytes())
                name = title["name"]
                require(
                    title["version"] == "Studio-1"
                    and isinstance(name, str)
                    and name.strip()
                    and not re.search(r"[\x00-\x1f<>:/\\|?*\x22]", name)
                    and name not in (".", ".."),
                    "项目登记无效",
                )
                name.encode("utf-8")
                stage = "正式清单"
                data = inside(path, "WIR")
                doc = decode(inside(data, MANIFEST).read_bytes())
                revision = _revision(doc)
                # Validate the manifest here. Expensive mesh and texture checks
                # still run when the member actually opens a selected project.
                require(doc["contentHash"] == content_hash(doc), "项目摘要不符")
            except (
                OSError,
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
                IndexError,
                RuntimeError,
                OverflowError,
            ) as exc:
                LOG.warning(
                    "工作室项目 %s 的%s不可读，已跳过（%s）",
                    folder.name,
                    stage,
                    type(exc).__name__,
                )
                self.warnings.append("有项目暂时无法读取，请联系管理员检查" + stage)
                continue
            self.entries[folder.name] = ProjectEntry(folder.name, name, data, revision)

    def list(self):
        with self.lock:
            return [
                e.summary()
                for e in sorted(self.entries.values(), key=lambda e: (e.name, e.key))
            ]

    def create(self, name, *, example=None, archive=None, writer=None):
        name = name.strip()
        require(
            name
            and len(name) <= 96
            and not re.search(r"[\x00-\x1f<>:/\\|?*\x22]", name)
            and name not in (".", ".."),
            "项目名称无效",
        )
        key = uid()
        with TemporaryDirectory(dir=self.root) as tmp:
            staging = Path(tmp) / "incoming"
            source = staging / "WIR"
            source.mkdir(parents=True)
            if archive is not None:
                revision = WirTransfer.unpack(archive, source)
            elif example is not None:
                original = Project(example)
                for ref in [MANIFEST, *(a["path"] for a in original.doc["assets"])]:
                    destination = inside(source, ref)
                    destination.parent.mkdir(exist_ok=True)
                    shutil.copyfile(inside(example, ref), destination)
                revision = Project(source).doc["revision"]
            else:
                revision = Project(source, True).doc["revision"]
            with self.lock:
                target = inside(self.root, key)
                if any(
                    e.name.casefold() == name.casefold() for e in self.entries.values()
                ):
                    require(example or archive, "已有同名项目，请直接打开或更换名称")
                    name += f" · {key[:8]}"
                atomic(
                    staging / "title.json",
                    canonical(dict(name=name, version="Studio-1")),
                )
                staging.rename(target)
                self.entries[key] = ProjectEntry(
                    key, name, target / "WIR", revision, writer
                )
        return key

    def entry(self, key):
        with self.lock:
            require(key in self.entries, "工作室中没有这个项目")
            return self.entries[key]

    def claim(self, entry, member):
        with self.lock:
            require(
                entry.writer in (None, member), "已有其他编辑者，请先以只读方式打开"
            )
            entry.writer = member

    def release(self, entry, member):
        with self.lock:
            if entry and entry.writer is member:
                entry.writer = None

    def committed(self, entry, member, revision):
        with self.lock:
            require(entry.writer is member, "编辑权已失效")
            entry.revision = revision
