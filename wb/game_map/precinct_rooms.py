"""Precinct-1 retained halls and wings. Local ENU metres, front -Y.

Verify the immutable WIR prototype before using its exact section. Only
occupied, unmodified buildings support a cut. Paths outside are not surveyed.
"""

import re
from functools import lru_cache

import numpy as np

from wb.common import Invalid, digest, vector
from wb.geometry import mesh_bytes
from wb.retrofit import requested_levels

from . import VERSION, precinct_parts

_ROLES = {"item_precinctHall": "hall", "item_precinctWing": "wing"}


@lru_cache(maxsize=48)
def _prototype(kind, size, style):
    try:
        mesh = precinct_parts.build(kind, size, style)
    except Invalid:
        return None
    asset, _ = mesh.pack("precinct" + kind.title() + "_0", "game")
    return asset.id


def _binding(data, obj, asset):
    kind = _ROLES.get(obj.get("kind"))
    geo = obj.get("geometry", {})
    if (
        not kind
        or asset is None
        or obj.get("assetRef") != asset.id
        or geo.get("architecture")
        or geo.get("external")
        or not re.fullmatch(r"game\.precinct" + kind.title() + r"_\d+", asset.tool)
    ):
        return None
    group = re.fullmatch(r"group_(zone[1-6])", obj.get("parentId") or "")
    settings = data.get("settings", {})
    cfg = settings.get("parametric") or {}
    if (
        not group
        or settings.get("generator") != VERSION
        or cfg.get("version") != VERSION
    ):
        return None
    zone = cfg.get("zones", {}).get(group[1]) or {}
    record = zone.get("precinct") or {}
    if not isinstance(record, dict) or record.get("version") != "Precinct-1":
        return None
    parts, style = record.get("parts"), record.get("style")
    if not isinstance(parts, list) or not isinstance(style, str):
        return None
    # The retained placement list distinguishes opposite wings that share a
    # mesh, even after the user moves, repaints or renames either instance.
    programme = settings.get("mapProgram") or {}
    court = programme.get("court") or {}
    ids = court.get("parts")
    if (
        court.get("role") == group[1]
        and isinstance(ids, list)
        and len(ids) == len(parts)
        and obj.get("id") in ids
    ):
        parts = [parts[ids.index(obj["id"])]]
    if digest(mesh_bytes(asset.mesh)) != asset.id:
        return None
    extent = np.ptp(np.asarray(asset.mesh["positions"]).reshape(-1, 3), axis=0)
    matches = []
    for part in parts:
        if not isinstance(part, dict) or part.get("kind") != kind:
            continue
        size = part.get("sizeM")
        if (
            vector(size, 3, 0.1, 1600)
            and np.allclose(size, extent, atol=1e-6, rtol=0)
            and _prototype(kind, tuple(size), style) == asset.id
        ):
            matches.append(part)
    if not matches:
        return None
    names = {p["name"] for p in matches if isinstance(p.get("name"), str) and p["name"]}
    if len(names) == 1:
        purpose = names.pop()
        if isinstance(zone.get("name"), str) and zone["name"]:
            purpose = f"{zone['name']} · {purpose}"
    else:
        purpose = obj.get("name") or ("院区主楼" if kind == "hall" else "院区侧翼")
    return matches[0]["sizeM"], style, purpose


def measure(data, obj, asset, scale, text=""):
    """Return scaled occupied bounds before the 14 cm lining allowance."""
    binding = _binding(data, obj, asset)
    scale = np.asarray(scale, dtype=float)
    if (
        not binding
        or scale.shape != (3,)
        or not np.isfinite(scale).all()
        or min(scale) <= 0
    ):
        return None
    size, style, purpose = binding
    w, d, _ = size
    eave, levels = precinct_parts.section(size, style)
    a, b = (w - 1.2) / 2, (d - 1.2) / 2
    sx, sy, sz = scale
    top = eave * sz
    # When working on the lower floors retain the mass above the last
    # selected window band. A denser redesign uses the full available host.
    wanted = requested_levels(text)
    if 0 < wanted < levels and (top - 0.18) / levels >= 2.8:
        top = 0.18 + (top - 0.18) * wanted / levels
        levels = wanted
    return dict(
        version="Precinct-1",
        use=purpose,
        boundsM=np.round([[-a * sx, -b * sy, 0], [a * sx, b * sy, top]], 6).tolist(),
        levels=levels,
        entrance=True,
        doorX=0.0,
        doorWidthM=round(min(1.74, 1.32 * float(sx)), 6),
        entranceDepthM=round(0.60 * float(sy), 6),
    )
