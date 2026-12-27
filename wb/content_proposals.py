"""ContentProposal-1. Compare E-authored inputs before expansion. Local XYZ metres."""

from copy import deepcopy
from itertools import permutations, zip_longest

from . import assembly, sample_tools
from .common import Invalid, canonical, fields, number, require
from .layout_trials import words

VERSION = "ContentProposal-1"
SCHEMA = {
    9: ("block", "parent face u v widthM depthM heightM"),
    8: ("cylinder", "parent face u v diameterM lengthM"),
    6: ("bridge", "first tool second thicknessM"),
}
CONTEXT = """priorAttempts 保留同一空区内已试过的实参和失败记录，含未展开的另一案。inputs 从1起按件号排列，differences 对比各 ref，列出 [旧值,新值]，空列表表示同参。名称、理由和涂色不计结构差异。failedParts 是实测冲突件，links 是展开失败时的桥接引用及两杆实际父件和贴面，不能把叙述当成实参。duplicateOf 指向首次记录，invalid 或 duplicate 不能当成实建稿。measured 为已建样件逐件实测，localM 是样件局部中心 XYZ 和三轴尺寸，米。对照实际贴面和截面设计另一案。不要重复已拒组合。两案共用同一承载叶、limitM、原话特征、观察方向和工具约束。"""
REVIEW = """priorAttempts 记录预检失败和同参来源 duplicateOf。differences 是输入差异，measuredChanges 是两实建稿按件号比较的实测差异，按 ref 列出 [旧值,新值]。localM 为样件局部中心 XYZ 和三轴尺寸，米。只可改 drafts 中的一稿，失败记录不能充当该稿的观察引文。"""
RETRY = """本稿仅余一次预检机会。查看 priorAttempts 最后一项的失败阶段、件号和实参。先对照另一案，指出只改变哪一项结构关系能回应两案差异及失败原因。可只交 {"change":{"part":件号,"field":"inputs 中一个参数名","value":你选择的新值},"reason":"失败证据、改变的结构及预期轮廓"}。关联件必须一起调整或需要换截面时可交一份完整 mounts，仅围绕同一构思修改并解释联动。程序不会补件或改变父件。若不能满足共同约束，交 {"stop":"具体原因"}。"""
CONTRAST = """structuralIntent 是当前案的构思。若 draft 为 B，即使 A 未建成，也先查 priorAttempts 中 A 的支承、贴面和截面。reason 说明与 A 有区别的件号、实参和可观察差异。仅修复 A 的越界字段、调换编号、微调同构件、改名或改色不构成另一案。工具无法实现不同构造时交 {"stop":"原因"}。"""
DIMENSIONS = """本次只修 previous 中尺寸超限的行，或交 {"stop":"不能保留主体的原因"}。只剩一次预检。violations 来自原行解析，part、field 从1开始，profile 是已识别形体，parameter 为尺寸名，value 与 rangeM 单位米，axes 若有则为局部受限轴。圆柱的 lengthM 是沿贴面法向厚度。不能把已经识别的形体当成格式错误。未列出的行锁定，尚未证明整稿可装配。
保留原构造时只交 {"setM":[[件号,原字段号,新尺寸米]],"reason":"逐项依据"}，每个超限字段恰好一次。若只调尺寸会穿插或违背贴面规则，也可交 {"replace":[[件号,完整新行]],"reason":"无效件的结构调整与预期差异"}，每个无效件恰好一次。保留名称、材料与编号。复查所有关联件，圆柱只能同轴续接在外端盖。禁止复述原值或只改理由。"""


def inputs(reply):
    """Keep rejected tool arguments comparable even when expand() returns no rows."""
    if "reuse" in reply:
        return [dict(reuse=reply["reuse"])]
    rows = reply.get("mounts")
    if not isinstance(rows, list) or not 3 <= len(rows) <= 5:
        return []
    result = []
    for row in rows:
        if not isinstance(row, list) or len(row) not in SCHEMA:
            return []
        shape, names = SCHEMA[len(row)]
        result.append(dict(profile=shape, **dict(zip(names.split(), row[1:-1]))))
    return result


def difference(previous, current):
    """Changes in submitted row order. Physical equivalence is checked separately."""
    changed = []
    for i, (a, b) in enumerate(zip_longest(previous, current, fillvalue={}), 1):
        delta = {
            name: [a.get(name), b.get(name)]
            for name in sorted(a.keys() | b.keys())
            if name not in a
            or name not in b
            or canonical(a[name]) != canonical(b[name])
        }
        if delta:
            changed.append(dict(part=i, fields=delta))
    return changed


def check_dimensions(reply, entry):
    """Older tools only expose limits(). New expand() reports DimensionError."""
    if hasattr(sample_tools, "DimensionError"):
        return
    if not entry["inputs"] or "reuse" in reply or entry.get("invalidMetadata"):
        return
    issues = sample_tools.limits(reply["mounts"])
    if not issues:
        return
    entry["phase"] = "dimensions"
    entry["violations"] = []
    for issue in issues:
        i, j = issue["part"], issue["field"]
        profile, names = SCHEMA[len(reply["mounts"][i - 1])]
        entry["violations"].append(
            dict(issue, profile=profile, parameter=names.split()[j - 2])
        )
    details = "，".join(
        f"第{v['part']}件 {v['profile']}.{v['parameter']}={v['value']!r} 允许{v['rangeM']}"
        for v in entry["violations"]
    )
    raise Invalid("原行尺寸超限（米） · " + details)


def repair(previous, issues, reply):
    """Only the failed rows are writable. E supplies every replacement."""
    original = previous["mounts"]
    if "setM" in reply:
        rows = sample_tools.resize(original, issues, reply)
    elif "replace" in reply:
        fields(reply, "replace reason")
        pending = {v["part"] for v in issues}
        rows = deepcopy(original)
        require(isinstance(reply["replace"], list), "须逐件提交无效行")
        for pair in reply["replace"]:
            require(
                isinstance(pair, list)
                and len(pair) == 2
                and type(pair[0]) is int
                and pair[0] in pending,
                "仅能替换无效行各一次",
            )
            pending.remove(pair[0])
            rows[pair[0] - 1] = pair[1]
        require(not pending, "须处理所有无效行")
    elif "change" in reply:
        rows = apply(previous, reply)["mounts"]
    else:
        # Recognize an unchanged legacy echo only to trace duplicateOf below.
        fields(reply, "mounts reason")
        rows = reply["mounts"]
        require(canonical(rows) == canonical(original), "仅可逐项修订，禁止重交整表")
    words(reply, "reason")
    require(isinstance(rows, list) and len(rows) == len(original), "修订须保留件数")
    failed = {v["part"] for v in issues}
    for i, (old, row) in enumerate(zip(original, rows), 1):
        require(
            isinstance(row, list)
            and len(row) in SCHEMA
            and old[0] == row[0]
            and old[-1] == row[-1],
            "修订须保留件名与材料",
        )
        if i not in failed:
            require(canonical(row) == canonical(old), "尺寸修订不得改动其他行")
    return dict(mounts=rows, reason=reply["reason"])


def _same_connections(before, after, bad):
    """At most five rows. Compare parent references under the same renumbering."""
    if len(before) != len(after) or any("reuse" in r for r in before + after):
        return False

    def matches(i, order):
        a, b = before[i - 1], after[order[i] - 1]
        if a["profile"] != b["profile"]:
            return False
        # A bridge spans the same two arms when its operands are exchanged.
        links = ("first", "second") if a["profile"] == "bridge" else ("parent",)
        if not all(
            type(a[k]) is int and 0 <= a[k] < i and type(b[k]) is int for k in links
        ) or sorted(order[a[k]] for k in links) != sorted(b[k] for k in links):
            return False
        for field, old in a.items():
            value = b[field]
            if field in links or (i, field) in bad or old == value:
                continue
            if field in ("u", "v") or field.endswith("M"):
                if not number(old) or not number(value):
                    return False
                scale = max(abs(old), abs(value)) if field.endswith("M") else 1
                if abs(old - value) > 0.02 * scale:
                    return False
            else:
                return False
        return True

    ids = range(1, len(before) + 1)
    for permutation in permutations(ids):
        order = (0, *permutation)
        if all(matches(i, order) for i in ids):
            return True
    return False


def copies_failed_design(entry, history):
    """A correction or tiny variation of a rejected draft cannot count as B."""
    for attempt in history:
        ref = attempt["ref"]
        if not ref.startswith("A") or not (
            attempt.get("violations") or attempt.get("failedParts")
        ):
            continue
        if ref not in entry["differences"]:
            continue
        bad = {(v["part"], v["parameter"]) for v in attempt.get("violations", [])}
        if _same_connections(attempt["inputs"], entry["inputs"], bad):
            return ref
    return None


def built(entry, proof, history):
    """Only completed observations supply measurements. Keep tool deltas separate."""
    entry.update(status="built", assetHash=proof["assetHash"])
    parts = proof.get("parts")
    if not parts or any("localM" not in p for p in parts):
        return
    measured = [
        {k: p[k] for k in ("profile", "parent", "face", "localM") if k in p}
        for p in parts
    ]
    entry["measured"] = measured
    for prev in history:
        if "measured" in prev:
            entry["measuredChanges"] = {
                prev["ref"]: difference(prev["measured"], measured)
            }
            break


def review(history):
    """Omit measurements already in drafts and redundant pairwise input deltas."""
    refs = {e["ref"] for e in history if e["status"] == "built"}
    result = []
    for entry in history:
        item = {k: v for k, v in entry.items() if k not in ("inputs", "measured")}
        item["differences"] = {
            k: v for k, v in entry["differences"].items() if k in refs
        }
        if entry["status"] == "invalid":
            item["inputs"] = entry["inputs"]
        result.append(item)
    return result


def record(key, step, reply, history):
    rows = inputs(reply)
    differences = {
        prev["ref"]: difference(prev["inputs"], rows)
        for prev in history
        if rows and prev["inputs"]
    }
    entry = dict(
        ref=f"{key}{step}", inputs=rows, differences=differences, phase="proposal"
    )
    if (
        rows
        and "reuse" not in reply
        and any(
            not isinstance(r[0], str)
            or not 0 < len(r[0].strip()) <= 24
            or r[-1] not in assembly.MATERIALS
            for r in reply["mounts"]
        )
    ):
        # Correcting malformed labels or unsupported materials is still allowed.
        entry["invalidMetadata"] = True
    for prev in history:
        if (
            differences.get(prev["ref"]) == []
            and prev["phase"] != "proposal"
            and not prev.get("invalidMetadata")
        ):
            entry["duplicateOf"] = prev["ref"]
            for field in ("failedParts", "links"):
                if field in prev:
                    entry[field] = prev[field]
            break
    return entry


def failed(entry, reason, *, error=None):
    """Report actual collision IDs or the operands of an unresolved bridge call."""
    entry.update(
        status="duplicate" if "duplicateOf" in entry else "invalid", reason=reason
    )
    if isinstance(error, getattr(sample_tools, "DimensionError", ())):
        entry.update(phase="dimensions", violations=error.violations)
    if entry["phase"] == "expand":
        links = []
        for i, row in enumerate(entry["inputs"], 1):
            if row.get("profile") != "bridge":
                continue
            arms = [row["first"], row["second"]]
            operands = [
                entry["inputs"][n - 1] if type(n) is int and 1 <= n < i else {}
                for n in arms
            ]
            links.append(
                dict(
                    part=i,
                    arms=arms,
                    parents=[a.get("parent") for a in operands],
                    faces=[a.get("face") for a in operands],
                )
            )
        if links:
            entry["links"] = links


def apply(previous, reply):
    """Only E may choose an operand and value. Revalidate the entire resulting input."""
    fields(reply, "change reason")
    words(reply, "reason")
    change = reply["change"]
    fields(change, "part field value")
    i, field = change["part"], change["field"]
    rows = deepcopy(previous.get("mounts"))
    require(
        isinstance(rows, list) and type(i) is int and 1 <= i <= len(rows),
        "须引用本稿已有件号",
    )
    row = rows[i - 1]
    require(
        isinstance(row, list) and len(row) in SCHEMA, "该行无法局改，须重交完整构造"
    )
    names = SCHEMA[len(row)][1].split()
    require(field in names and field != "tool", "只能修改该件一个实际构造参数")
    row[names.index(field) + 1] = change["value"]
    return dict(mounts=rows, reason=reply["reason"])
