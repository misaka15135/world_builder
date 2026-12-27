"""Separated glTF copies. No path or export operations exposed to agents."""

from pathlib import Path

from .assetlib_gltf import Model
from .assetlib_source import checked, read_file, relative
from .common import AXES, UNITS, atomic, canonical, digest, inside, require


def _receipt(row, meta, model):
    return dict(
        version="AssetCopy-1",
        units=UNITS,
        axes=AXES,
        fileFormat="glTF 2.0",
        fileAxes="right Y-up",
        fileUnits="m",
        origin="external",
        source=meta["source"],
        author=meta["author"],
        license=meta["license"],
        model=meta["model"],
        revision=row,
        facts=model.facts,
        files={k: digest(v) for k, v in model.files.items()},
    )


def _verify(path, row, meta, model):
    receipt = _receipt(row, meta, model)
    expected = canonical(receipt)
    require(
        read_file(inside(path, "receipt.json"), len(expected)) == expected,
        "副本回执不符",
    )
    files = {}
    for name, data in model.files.items():
        files[name] = read_file(inside(path, relative(name)), len(data))
        require(files[name] == data, "副本资源不符")
    observed = checked(Model, meta["model"], files)
    require(observed.facts == model.facts, "副本几何或材质不符")
    return receipt


def verify_copy(catalog, instance, version, path):
    return _verify(Path(path), *catalog.resolve(instance, version))


def export_copy(catalog, instance, version, path):
    path = Path(path).absolute()
    require(
        path.resolve() == path
        and not path.exists()
        and not path.is_relative_to(catalog.root),
        "需要独立的新副本目录",
    )
    row, meta, model = catalog.resolve(instance, version)
    path.mkdir(parents=True, exist_ok=False)
    for name, data in model.files.items():
        atomic(inside(path, relative(name)), data, replace=False)
    atomic(
        inside(path, "receipt.json"),
        canonical(_receipt(row, meta, model)),
        replace=False,
    )
    return _verify(path, row, meta, model)
