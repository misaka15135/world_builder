"""Desktop-only pin. No host paths in project data, job context or model replies."""

from pathlib import Path

from .assetlib_mount import MAX_INDEX, ReadOnlyLibrary
from .assetlib_source import read_file
from .common import atomic, canonical, decode, digest, fields, inside, require

VERSION = "LibraryPin-1"


class LibraryPin:
    def __init__(self, home):
        self.home = home
        self.library = None
        self.status = dict(state="off", count=0)
        self.refresh()

    def _file(self):
        return inside(self.home, "asset-library.json")

    def attach(self, root, expected=None):
        root = Path(root)
        require(
            root.is_absolute()
            and not root.drive.startswith("\\\\")
            and root.resolve() == root,
            "请选择本机只读库根目录",
        )
        index = inside(root, "library/assetlib-v1/catalog.json")
        key = digest(read_file(index, MAX_INDEX))
        require(expected is None or key == expected, "索引与指定版本不一致")
        source = ReadOnlyLibrary(root, key)
        count = source.info()["originals"]
        require(count, "库内没有可用的静态资产")
        atomic(
            self._file(),
            canonical(dict(version=VERSION, root=str(root), index=key)),
        )
        self.library = source
        self.status = dict(state="ready", count=count)

    def detach(self):
        self._file().unlink(missing_ok=True)
        self.library = None
        self.status = dict(state="off", count=0)

    def refresh(self):
        self.library = None
        try:
            path = self._file()
            if not path.exists():
                self.status = dict(state="off", count=0)
                return None
            pin = decode(read_file(path, 16384))
            fields(pin, "version root index")
            require(
                pin["version"] == VERSION and isinstance(pin["root"], str), "登记失效"
            )
            source = ReadOnlyLibrary(pin["root"], pin["index"])
            count = source.info()["originals"]
            self.status = dict(state="ready", count=count)
            self.library = source
        except (OSError, RuntimeError, ValueError, TypeError, RecursionError):
            self.status = dict(state="unavailable", count=0)
        return self.library
