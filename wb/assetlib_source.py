"""AssetSource-1. Offline, bounded snapshots and content-addressed resources."""

import hashlib
import ntpath
import re
from pathlib import Path
from urllib.parse import urlsplit

from .common import Invalid, canonical, decode, digest, inside, require

MIB = 1 << 20
LIMIT = 384 * MIB
MAX_RECORD = 256 * 1024


def _is_reserved(part):
    fn = getattr(ntpath, "isreserved", None)
    if fn is not None:
        return fn(part)
    stem = part.split(".", 1)[0].upper()
    return stem in {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }


def relative(name):
    require(isinstance(name, str) and 0 < len(name) <= 200, "来源相对路径错误")
    for part in name.split("/"):
        require(
            re.fullmatch(r"[a-zA-Z0-9_+.-]{1,120}", part)
            and not part.startswith(".")
            and not part.endswith(".")
            and not _is_reserved(part),
            "拒绝外部、特殊或越界引用",
        )
    return name


def read_file(path, limit):
    require(path.is_file() and path.stat().st_size <= limit, "文件缺失或超出限制")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    require(0 < len(data) <= limit, "文件为空或超出限制")
    return data


def local_record(path):
    path = Path(path).absolute()
    require(
        path.name == "record.json"
        and not path.drive.startswith("\\\\")
        and path.resolve() == path,
        "需要本地 record.json",
    )
    return read_file(path, MAX_RECORD), lambda key, size: read_file(
        inside(path.parent, relative(key)), size
    )


def _label(s):
    return isinstance(s, str) and 0 < len(s.strip()) <= 160 and s.isprintable()


def _url(s):
    require(_label(s) and "\\" not in s, "来源地址错误")
    parts = urlsplit(s)
    require(
        parts.scheme == "https"
        and parts.hostname
        and not parts.username
        and not parts.password
        and not parts.query
        and not parts.fragment,
        "仅接受无凭据的 HTTPS 来源声明",
    )


def snapshot(raw, read):
    """Read each listed payload once. The parser never opens a URI."""
    meta = decode(raw)
    require(meta["schema"] == "AssetSource-1", "未知清单版本")
    require(
        meta.get("status", "verified") == "verified"
        and meta.get("quarantined", False) is False,
        "来源隔离或状态未通过",
    )
    require(meta.get("sourceType", "external") == "external", "来源类型须为外部")
    require(meta["license"] == "CC0-1.0", "仅接受 CC0-1.0 声明")
    require(
        meta["units"] == "m"
        and meta["up"] == "Y"
        and meta.get("handedness", "right") == "right",
        "来源须为米制右手 Y 向上",
    )
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,100}", meta["id"]), "来源编号错误")
    for key in ("name", "author", "category"):
        require(_label(meta[key]), "缺少来源字段 " + key)
    require(_label(meta.get("titleZh", meta["name"])), "标题错误")
    require(
        isinstance(meta["tags"], list)
        and len(meta["tags"]) <= 128
        and all(map(_label, meta["tags"])),
        "标签错误",
    )
    _url(meta["source"])
    if "licenseUrl" in meta:
        _url(meta["licenseUrl"])
    model = relative(meta["model"])
    require(model.endswith(".gltf"), "仅接受外置资源 glTF")
    files = meta["files"]
    require(isinstance(files, list) and 2 <= len(files) <= 96, "清单文件数量错误")
    total = 0
    names = set()
    data = {}
    for row in files:
        name = relative(row["path"])
        size = row["bytes"]
        require(name.lower() not in names, "清单路径冲突")
        names.add(name.lower())
        require(
            name == model or name.lower().endswith((".bin", ".jpg", ".jpeg", ".png")),
            "不支持的来源文件",
        )
        require(
            type(size) is int and 0 < size <= (8 if name == model else 192) * MIB,
            "文件大小无效",
        )
        total += size
        require(total <= LIMIT, "来源资源过大")
        if "url" in row:
            _url(row["url"])
        content = read(name, size)
        require(
            len(content) == size and digest(content) == row["sha256"],
            "来源长度或 SHA-256 不符",
        )
        if "md5" in row:
            require(
                hashlib.md5(content, usedforsecurity=False).hexdigest() == row["md5"],
                "官方 MD5 不符",
            )
        data[name] = content
    require(model in data, "模型缺失")
    ref = digest(canonical([model, {k: digest(v) for k, v in data.items()}]))
    return meta, data, ref


def checked(fn, *args):
    try:
        return fn(*args)
    except Invalid:
        raise
    except (
        KeyError,
        IndexError,
        AttributeError,
        TypeError,
        ValueError,
        ArithmeticError,
        RecursionError,
        OSError,
    ) as exc:
        raise Invalid("资产文件或数据格式错误") from exc
