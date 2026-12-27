"""AssetMount-1. Explicit, read-only, process-local source for project catalogs."""

from pathlib import Path

from .assetlib_catalog import VERSION as CATALOG
from .assetlib_catalog import _active, _read_asset, _ref
from .assetlib_profile import VERSION as PROFILE
from .assetlib_source import checked, read_file
from .assetlib_terms import _index, _labels
from .common import AXES, UNITS, canonical, decode, digest, inside, require

VERSION = "AssetMount-1"
MAX_INDEX = 32 << 20


class ReadOnlyLibrary:
    """Host-supplied root and trusted index digest. Never open a writable source project."""

    def __init__(self, library_project_root, index_sha256):
        root = Path(library_project_root)
        require(
            root.is_absolute()
            and not root.drive.startswith("\\\\")
            and root.resolve() == root,
            "只读库需要绝对本地目录，禁止链接或网络地址",
        )
        self._root = root
        self._index_sha256 = _ref(index_sha256)
        raw = self._check()
        self._size = len(raw)
        self._project_id, self._entries = checked(self._parse, raw)

    @property
    def index_sha256(self):
        return self._index_sha256

    def _path(self, name):
        require(self._root.resolve() == self._root, "只读库位置已变化")
        return inside(self._root, "library/assetlib-v1/" + name)

    def _check(self):
        raw = checked(lambda: read_file(self._path("catalog.json"), MAX_INDEX))
        require(digest(raw) == self.index_sha256, "只读库索引已变化，需重新核准")
        return raw

    @staticmethod
    def _parse(raw):
        state = decode(raw)
        require(
            state.pop("checksum") == digest(canonical(state))
            and state["version"] == CATALOG
            and state["units"] == UNITS
            and state["axes"] == AXES
            and isinstance(state["projectId"], str)
            and state["projectId"]
            and isinstance(state["entries"], dict),
            "只读库格式、单位或校验不符",
        )
        # Only source entries are mounted. Never bring source decisions or instances into a task.
        entries = {}
        for ref, entry in state["entries"].items():
            if not _active(entry):
                continue
            _ref(ref)
            _ref(entry["record"])
            require(
                entry.get("profileVersion") == PROFILE, "只读库需先在发布端重建实物索引"
            )
            words = entry["text"].removesuffix(" " + " ".join(entry["labels"]))
            entry["labels"] = _labels(words, entry["category"])
            entry["text"] = words + " " + " ".join(entry["labels"])
            entries[ref] = entry
        return state["projectId"], entries

    def info(self):
        self._check()
        return dict(
            version=VERSION,
            units=UNITS,
            axes=AXES,
            indexSHA256=self.index_sha256,
            indexBytes=self._size,
            originals=len(self._entries),
        )

    def _authorize(self, project):
        target = project.file.root.resolve()
        require(
            not target.is_relative_to(self._root)
            and not self._root.is_relative_to(target)
            and project.doc["projectId"] != self._project_id,
            "只读库与写入项目必须独立",
        )
        self._check()

    def _combined(self, local):
        self._check()
        for ref in local.keys() & self._entries.keys():
            require(
                local[ref]["record"] == self._entries[ref]["record"],
                "项目和只读库的来源声明冲突",
            )
        # An existing local entry (including quarantine) always shadows the source.
        combined = self._entries | local
        for ref in local.keys() & self._entries.keys():
            hints = self._entries[ref].get("facets")
            if hints and _active(local[ref]) and "facets" not in local[ref]:
                combined[ref] = dict(local[ref], facets=hints)
        return combined

    def _blob(self, key):
        return self._path("objects/" + _ref(key))

    def _read(self, ref):
        self._check()
        require(_ref(ref) in self._entries, "只读库原件不可用")
        row = self._entries[ref]
        meta, model, raw = checked(_read_asset, ref, row, self._blob)
        require(
            all(row.get(k) == v for k, v in _index(meta).items()),
            "只读库标签、分类或来源与原件不符",
        )
        self._check()
        return meta, model, raw
