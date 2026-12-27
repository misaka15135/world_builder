"""AssetFilters-1. Explicit ENU metre bounds and actionable tool validation."""

import re

from .assetlib_profile import GRADES, MAP_ALIASES, MAPS
from .assetlib_terms import category_key, terms
from .common import number, require

FILTERS = {
    "provider",
    "query",
    "category",
    "grade",
    "min_size_m",
    "max_size_m",
    "max_triangles",
    "require_maps",
    "geometry",
}
CHANNELS = "require_maps 按各已用槽位绑定贴图的并集筛选，未要求每槽都有。roughness 仅对应 metallicRoughnessTexture 的 G，metallic 对应 B，occlusion 对应 R。不能证明通道非恒定。"


def bounds(args, issues):
    result = []
    for key in ("min_size_m", "max_size_m"):
        raw = args.get(key)
        axes = {}
        if raw is not None:
            if isinstance(raw, list) and len(raw) == 3:
                raw = dict(zip("xyz", raw))
            if not isinstance(raw, dict) or not raw:
                issues.append(key + ' 应为非空轴对象如 {"z":1.35} 或 [1,2,3] 米')
            else:
                for axis, value in raw.items():
                    k = axis.lower() if isinstance(axis, str) else ""
                    if k not in ("x", "y", "z") or k in axes:
                        issues.append(f"{key}.{str(axis)[:20]} 仅用 x/y/z 各一次")
                    elif not number(value, 0):
                        issues.append(f"{key}.{k} 须为 0 到 1000000 的有限数字米")
                    else:
                        axes[k] = value
        result.append(axes)
    low, high = result
    for k in sorted(low.keys() & high.keys()):
        if low[k] > high[k]:
            issues.append(f"min_size_m.{k} 不得超过 max_size_m.{k}")
    return low, high


def validate(tool, args, reason, pages, searches):
    """Validate all fields before either recording or executing a search."""
    issues = []
    if not (
        isinstance(reason, str)
        and reason.isprintable()
        and 0 < len(reason.strip()) <= 500
    ):
        issues.append(tool + ".reason 需 1–500 字单行理由，如“核对尺寸”")
    known = FILTERS | {"offset"}
    if tool == "search":
        known |= {"cursor", "split", "indices"}
        if args.get("cursor") is None:
            args.pop("cursor", None)
        if "cursor" in args:
            if not isinstance(args["cursor"], str) or args["cursor"] not in pages:
                issues.append("cursor 应取本任务 nextCursor，首页省略")
            if len(args) != 1:
                issues.append("翻页仅传 cursor 与 reason，不能混合筛选")
        if "split" in args or "indices" in args:
            prior = next(
                (
                    s
                    for s in searches
                    if s.get("split") and s["split"] == args.get("split")
                ),
                None,
            )
            if prior is None:
                issues.append("split 取 diagnosis.split，普通查询请省略")
            ids = args.get("indices")
            if not (
                isinstance(ids, list)
                and ids
                and all(
                    type(i) is int
                    and i >= 1
                    and (not prior or i <= len(prior["terms"]))
                    for i in ids
                )
            ):
                issues.append("indices 需有效词序号如 [1]，普通查询请省略")
            if not args.keys() <= {"split", "indices", "offset"}:
                issues.append("拆词仅传 split、indices 和可选 offset，自动保留原筛选")
        elif "cursor" not in args and "query" not in args:
            issues.append('query 必填，浏览可填 ""，cursor:null 不能指定页面')
    if args.keys() - known:
        issues.append(
            "未知参数 " + ", ".join(sorted(str(k)[:24] for k in args.keys() - known))
        )
    query = args.get("query", "")
    if not (
        isinstance(query, str)
        and len(query) <= 128
        and (not query.strip() or terms(query))
    ):
        issues.append('query 应为至多 128 字中英文词或 ""')
    category = args.get("category")
    if category is not None and not (
        isinstance(category, str) and category_key(category)
    ):
        issues.append(
            "category 只用 browse.categories 的类别或别名。具体品名可自行改填 query"
        )
    if args.get("provider") not in (
        None,
        "polyhaven",
        "kenney",
        "other",
        "unclassified",
    ):
        issues.append("provider 取 browse.providers，如 polyhaven")
    if args.get("grade") not in (None, *GRADES, "unrated"):
        issues.append("grade 取 A/B/C/unrated")
    geometry = args.get("geometry")
    if geometry is not None and not (
        isinstance(geometry, str) and re.fullmatch("[a-f0-9]{64}", geometry)
    ):
        issues.append("geometry 取候选的 64 位同形摘要")
    for k in ("offset", "max_triangles"):
        if (
            k in args
            and not (k == "max_triangles" and args[k] is None)
            and not (type(args[k]) is int and args[k] >= 0)
        ):
            issues.append(k + " 应为非负整数")
    maps = args.get("require_maps", [])
    if not isinstance(maps, (list, tuple)) or any(
        not isinstance(x, str) or x.casefold() not in MAP_ALIASES for x in maps
    ):
        issues.append(
            "require_maps 取 "
            + ", ".join(MAPS)
            + '，如 ["roughness"]，别名见 browse.mapAliases'
        )
    bounds(args, issues)
    require(not issues, "。".join(issues))
