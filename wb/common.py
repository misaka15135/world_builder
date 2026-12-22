"""C2 shared data contract. All local geometry is right-handed ENU in metres."""

import hashlib
import json
import math
import os
import tempfile
import uuid
from pathlib import Path

import rfc8785

UNITS = {"length": "m", "angle": "rad"}
AXES = {"handedness": "right", "x": "east", "y": "north", "z": "up"}
canonical = rfc8785.dumps


class Invalid(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise Invalid(message)


def number(x, low=-1e6, high=1e6):
    return type(x) in (float, int) and math.isfinite(x) and low <= x <= high


def vector(xs, n=3, lo=-1e6, hi=1e6):
    return isinstance(xs, list) and len(xs) == n and all(number(x, lo, hi) for x in xs)


def fields(value, names):
    require(
        isinstance(value, dict) and set(value) == set(names.split()),
        "字段不匹配，要求 " + names,
    )


def decode(data):
    def unpack(pairs):
        d = dict(pairs)
        require(len(d) == len(pairs), "重复 JSON 键")
        return d

    def finite(x):
        n = float(x)
        require(math.isfinite(n), "数值非有限")
        return n

    if isinstance(data, bytes):
        data = data.decode("utf-8")
    return json.loads(
        data, object_pairs_hook=unpack, parse_constant=finite, parse_float=finite
    )


def digest(data):
    return hashlib.sha256(data).hexdigest()


def uid():
    return uuid.uuid4().hex


def inside(root, rel):
    root = Path(root).resolve()
    p = root / rel
    require(p.resolve().is_relative_to(root) and p.resolve() == p, "拒绝越界或链接路径")
    return p


def atomic(path, data, validate=None, replace=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        with temp.open("wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        if validate:
            validate(temp)
        if replace:
            os.replace(temp, path)
        else:
            os.link(temp, path)
    finally:
        temp.unlink(missing_ok=True)
