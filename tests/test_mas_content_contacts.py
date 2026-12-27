"""ContentProposal-1. Local XYZ metres. Simulated choices, actual assembly checks."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_content_trials import BOX, POINT, ROWS, SITE, kit
from tests.test_layout_trials import fixture
from tests.test_mas_content_dimensions import decision, diagnostics, proposal
from wb import content_contacts, geometry
from wb import content_proposals as p
from wb import content_trials as t
from wb.common import Invalid


def samples():
    return dict(
        mounts=[
            *deepcopy(ROWS[:2]),
            ["mark", 2, "front", 0, 0, 0.095, 0.014, "brass"],
            ["first", 3, "front", -0.02, 0, 0.02, 0.008, "iron"],
            ["second", 3, "front", 0.02, 0, 0.01, 0.008, "ivory"],
        ],
        reason="前方并列",
    )


def remount():
    return dict(
        replace=[
            [4, ["first", 1, "top", -1, 0, 0.024, 0.075, 0.066, "iron"]],
            [5, ["second", 1, "top", 1, 0, 0.024, 0.075, 0.066, "ivory"]],
        ],
        reason="端盖不能并排，改为底面两侧立片",
    )


def preview(original):
    receipt = p.record("A", 1, original, [])
    receipt["violations"] = diagnostics(original)
    before = deepcopy((original, receipt))
    result = content_contacts.preview(original["mounts"], receipt, SITE["limitM"])
    assert before == (original, receipt)
    return result


def test_one_cap_two_siblings_and_real_collision_after_resizing():
    original = samples()
    info = preview(original)
    assert info["editable"] == [4, 5]
    assert info["prefix"][-1]["chain"] == [1, 2, 3]
    assert info["prefixOutside"] == info["prefixOverlapsM"] == []
    assert info["relations"][0] == dict(part=4, parents=[3], siblings=[5], children=[])
    cap, bound = info["sizeOnlyConflicts"]
    assert cap == dict(parent=3, face="front", children=[4, 5], cause="coaxialCap")
    assert bound["cause"] == "sameFace" and bound["axes"] == "XZ"
    issues = diagnostics(original)
    for diameter in (0.012, 0.023, 0.11):
        change = decision()
        change["setM"][1][2] = diameter
        fixed = p.repair(original, issues, change)
        rows, _ = t.sample_tools.expand(fixed["mounts"])
        state, *_ = t.assembly_draft.inspect(rows, SITE, t.assembly.MATERIALS)
        i, j, x, _, z = next(o for o in state["overlapsM"] if o[:2] == [4, 5])
        assert [i, j] == bound["children"]
        assert all(0 < a <= b for a, b in zip(bound["lowerOverlapM"], [x, z]))
        with pytest.raises(Invalid, match="穿插"):
            kit(fixed["mounts"])
    fixed = p.repair(original, issues, remount())
    assert fixed["mounts"][:3] == original["mounts"][:3]
    assert kit(fixed["mounts"])["roundParts"] == [3]
    with pytest.raises(Invalid, match="整表"):
        p.repair(original, issues, fixed)


def test_dependencies_include_locked_child_and_both_bridge_arms():
    design = samples()
    design["mounts"][4] = ["second", 4, "left", 0, 0, 0.02, 0.02, "ivory"]
    info = preview(design)
    assert info["editable"] == [4]
    assert info["relations"][0]["children"] == [5]
    assert info["sizeOnlyConflicts"] == [
        dict(parent=4, face="front", children=[5], cause="coaxialCap")
    ]
    change = remount()
    with pytest.raises(Invalid):
        p.repair(design, diagnostics(design), change)
    design["mounts"][4] = ["bar", 3, "bridge", 4, 0.024, "iron"]
    assert preview(design)["relations"][0]["children"] == [5]


def test_no_guess_for_separated_rows_or_invalid_prefix():
    assert preview(proposal())["sizeOnlyConflicts"] == []
    design = samples()
    design["mounts"][2][1] = 5
    info = preview(design)
    assert info["prefixError"] and info["prefix"] == []
    assert [c["cause"] for c in info["sizeOnlyConflicts"]] == ["coaxialCap"]
    design = samples()
    design["mounts"][1][5] = 0.001
    info = preview(design)
    assert info["prefix"] == [] and info["editable"] == [2, 4, 5]
    assert info["relations"][0]["children"] == [3]


def test_failed_design_with_renumbered_parts_and_small_edits_is_not_another_plan():
    original = samples()
    a = p.record("A", 1, original, [])
    a["violations"] = diagnostics(original)
    fixed = p.repair(original, a["violations"], decision())
    b = p.record("A", 2, fixed, [a])
    with pytest.raises(Invalid, match="穿插"):
        t.assemble(fixed, SITE, "south", POINT, BOX, {}, receipt=b)
    assert b["failedParts"] == [4, 5]
    reordered = deepcopy(fixed)
    rows = reordered["mounts"]
    rows[3], rows[4] = rows[4], rows[3]
    rows[3][3] += 0.001
    rows[0][5] += 0.001
    rows[1][0] = "other"
    for old in (a, b):
        entry = p.record("B", 1, reordered, [old])
        assert p.copies_failed_design(entry, [old]) == old["ref"]
    independent = p.repair(original, a["violations"], remount())
    entry = p.record("B", 1, independent, [a, b])
    assert p.copies_failed_design(entry, [a, b]) is None
    assert entry["differences"]["A1"][0]["fields"]["parent"] == [3, 1]
    assert entry["differences"]["A1"][0]["fields"]["profile"] == ["cylinder", "block"]


def test_root_order_cannot_create_a_distinct_outline():
    parts = [
        ["left", 0, -0.08, 0, 0.03, 0.04, 0.08, "top", 0.04, "iron"],
        ["right", 0, 0.08, 0, 0.03, 0.04, 0.08, "top", 0.04, "iron"],
        ["detail", 1, -0.08, 0, 0.02, 0.03, 0.02, "top", 0.09, "iron"],
    ]
    other = deepcopy([parts[1], parts[0], parts[2]])
    other[2][1] = 2
    other[2][4] += 0.001
    assert not t.different(
        dict(parts=parts, roundParts=[]), dict(parts=other, roundParts=[])
    )


def test_swapping_bridge_operands_is_still_the_same_structure():
    first = dict(
        mounts=[
            ["one", 0, "top", -0.2, 0, 0.014, 0.03, 0.08, "oak"],
            ["two", 0, "top", 0.2, 0, 0.014, 0.03, 0.08, "oak"],
            ["bar", 1, "bridge", 2, 0.007, "oak"],
        ]
    )
    old = p.record("A", 1, first, [])
    old["violations"] = [dict(part=3, parameter="thicknessM")]
    second = deepcopy(first)
    second["mounts"][2][1:5] = [2, "bridge", 1, 0.02]
    assert p.copies_failed_design(p.record("B", 1, second, [old]), [old]) == "A1"


def test_material_stand_repair_then_one_observed_edit_and_decline():
    exe = geometry.detect()
    if not exe:
        pytest.skip("Blender required")
    floors, build = fixture()
    original = deepcopy(floors)
    events, calls = [], []
    quote = "右侧样片可见高度有限"
    other = [
        *deepcopy(ROWS[:2]),
        ["left", 2, "front", -1, 0, 0.04, 0.015, 0.07, "iron"],
        ["right", 2, "front", 1, 0, 0.04, 0.015, 0.07, "ivory"],
    ]

    def ask(role, action, guide, data, task=None, **kw):
        if guide == t.SCOPE:
            return dict(
                mode="inspect",
                quote="样片",
                support=POINT,
                content="样片",
                reason="核查",
            )
        if guide == t.PICK:
            return dict(site="6", reason="核查台面")
        if guide == t.ANGLE:
            return dict(view="right", reason="侧看")
        if guide == t.BLIND:
            assert not {"intent", "focus", "draft", "support"}.intersection(data)
            key = next(e["key"] for e in reversed(events) if e["stage"] == "measured")
            return dict(
                observed="模拟局部辨认", unknown=quote if key == "A" else "用途待辨认"
            )
        if guide == t.ASSESS:
            return dict(
                mode="trial",
                features=["样片"],
                plans=dict(A="中柱圆章与左右立片", B="并列前贴样片"),
                reason="模拟两案",
            )
        if guide == t.DESIGN:
            calls.append(data["draft"])
            if data["draft"] == "A":
                return samples()
            assert data["other"][0]["mounts"] == samples()["mounts"][:3] + [
                r for _, r in remount()["replace"]
            ]
            return dict(mounts=deepcopy(other), reason="前贴")
        if guide.startswith(p.DIMENSIONS):
            calls.append(data["draft"])
            assert data["violations"] == data["priorAttempts"][-1]["violations"]
            assert data["contacts"] == preview(samples())
            return remount()
        if guide.startswith(t.REFINE):
            drafts = data["drafts"]
            assert drafts["B"]["design"]["mounts"] == other
            assert drafts["A"]["result"]["blind"]["unknown"] == quote
            row = deepcopy(drafts["A"]["design"]["mounts"][4])
            row[7] = 0.105
            return dict(
                key="A",
                feature="样片",
                part=5,
                row=row,
                evidence=quote,
                reason="仅提高右片",
            )
        if guide == t.DECIDE:
            assert set(data["trials"]) == {"A", "B", "R"}
            delta = data["revision"]
            assert delta["source"] == "A" and [r["id"] for r in delta["changed"]] == [5]
            assert any(v["deltaPx"][4] for v in delta["views"].values())
            return dict(choice="base", reason="用途未确认")
        raise AssertionError(guide)

    run = SimpleNamespace(
        ask=ask,
        log=lambda name, **kw: events.append(kw),
        check=lambda: None,
        active=lambda: True,
        warnings=[],
    )
    flow = SimpleNamespace(run=run, builder=geometry.BlenderBuilder(exe))
    audit = {}
    result = t.rehearse(
        flow,
        SimpleNamespace(id="stand"),
        "在桌面放材料样片展示架，能对比两片材料。",
        "",
        floors,
        build,
        audit,
    )
    assert result is None and floors == original
    assert calls == ["A", "A", "B"]
    assert [e["source"] for e in events if e["stage"] == "contact_preview"] == ["A1"]
    assert [e["key"] for e in events if e["stage"] == "measured"] == [
        "base",
        "A",
        "B",
        "R",
    ]
    assert audit["handoff"]["delivery"]["status"] == "pending"
