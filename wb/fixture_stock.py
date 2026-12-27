"""FixtureStock-1. Read-only original fixtures, ENU metres, local front -Y."""

import sys
from pathlib import Path

from .assetlib_mount import ReadOnlyLibrary
from .assetlib_source import MAX_RECORD, read_file, snapshot
from .common import canonical, decode, digest, inside, require

VERSION = "FixtureStock-1"
MANIFEST_SHA256 = "fd361deaf9dede8acab6312383f0a168cdda467539d7a5f5488c82264969da0b"
ROOT = (
    (
        Path(sys.executable).resolve().parent
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parents[1]
    )
    / "spec"
    / "fixture-stock-v1"
)


def _stock():
    raw = read_file(inside(ROOT, "fixtures.json"), MAX_RECORD)
    require(digest(raw) == MANIFEST_SHA256, "配套设施清单已变化")
    meta = decode(raw)
    library = ReadOnlyLibrary(ROOT, meta["indexSHA256"])
    return library, meta["kits"]


class _Joined(ReadOnlyLibrary):
    """Preserve independent source checks and local quarantine priority."""

    def __init__(self, primary, stock):
        self.primary = primary
        self.stock = stock
        self._entries = primary._combined(stock._entries)
        self._size = primary.info()["indexBytes"] + stock.info()["indexBytes"]
        self._index_sha256 = digest(
            canonical([primary.index_sha256, stock.index_sha256])
        )

    def _authorize(self, project):
        self.primary._authorize(project)
        self.stock._authorize(project)

    def _check(self):
        self.primary._check()
        self.stock._check()

    def _read(self, ref):
        self._check()
        library = self.stock if ref in self.stock._entries else self.primary
        return library._read(ref)


def mount(primary=None):
    """Mount the bundled catalog or join it in memory with an approved source."""
    library, _ = _stock()
    if primary is None:
        return library
    require(isinstance(primary, ReadOnlyLibrary), "仅支持已核准的本地只读库")
    if isinstance(primary, _Joined) or primary.index_sha256 == library.index_sha256:
        primary._check()
        return primary
    return _Joined(primary, library)


def select(kits):
    """Return verified local block copies keyed by kit. Z is each solid's bottom.

    Data comes from the same immutable AssetSource-1 record as the glTF. Verify
    all original resources once per call without decoding full-size textures.
    """
    if not kits:
        return {}
    library, registry = _stock()
    chosen = {kits} if isinstance(kits, str) else set(kits)
    result = {}
    cache = {}
    for kit, ref in registry.items():
        if kit not in chosen:
            continue
        record = library._entries[ref]["record"]
        raw = read_file(library._blob(record), MAX_RECORD)
        require(digest(raw) == record, "配套设施来源记录已变化")
        hashes = {f["path"]: f["sha256"] for f in decode(raw)["files"]}

        def read(name, size, hashes=hashes):
            key = hashes[name]
            if key not in cache:
                cache[key] = read_file(library._blob(key), size)
            return cache[key]

        meta, _, actual = snapshot(raw, read)
        fixture = meta["fixture"]
        require(
            actual == ref and fixture["kit"] == kit and fixture["version"] == VERSION,
            "配套设施与模型版本不符",
        )
        result[kit] = dict(
            id=ref, name=meta["name"], sizeM=fixture["sizeM"], cells=fixture["cells"]
        )
    return result
