"""NodeBranch-1. Explicit consent, scoped provenance, immutable whole and undo."""

from copy import deepcopy

import pytest

from wb.assetlib_bridge import convert
from wb.assetlib_catalog import Catalog
from wb.assetlib_copy import export_copy, verify_copy
from wb.common import Invalid
from wb.project import Project

from .test_mas_assetlib_catalog import fixture
from .test_mas_assetlib_nodes import call, reader_for, setup


def choose(reader, page, paths):
    return call(
        reader, "measure_nodes", source=page["source"], paths=paths, scope="own"
    )


def test_explicit_branch_has_real_mesh_and_reversible_history(tmp_path):
    cat, ref = setup(tmp_path)
    t, page = reader_for(cat)
    item = choose(t, page, [[0, 2]])
    sel = item["selection"]
    assert "branch_nodes" not in t.menu()
    parent = t.call(
        dict(tool="decide_reuse", selected="c1", reasons={"c1": "明确建立父件"})
    )["revision"]
    sibling = cat.reuse(parent["decision"])
    old = cat.resolve(parent["instance"])[2]
    branch = call(t, "branch_nodes", selection=sel)
    assert branch["track"] == "A" and branch["forkOf"] == dict(
        instance=parent["instance"], version=parent["version"]
    )
    assert branch["nodeSelection"]["paths"] == [[0, 2]]
    assert "submit" not in t.menu() and "branch_nodes" not in t.menu()
    assert call(t, "observe")["minM"] == item["boundsM"][0]

    def reopen():
        return Catalog(Project(cat.root.parents[1]))

    inst = branch["instance"]
    sub = reopen().resolve(inst)[2]
    assert len(sub.doc["nodes"]) == 2 and sub.facts["triangles"] == 1
    assert sub.facts["sizeM"] == [1, 3, 2]
    asset, images, mats, binding = convert(reopen(), inst, branch["version"])
    assert binding["sourceRef"] == ref and asset.mesh["externalRef"] == ref
    assert binding["revision"]["nodeSelection"]["paths"] == [[0, 2]]
    copydir = tmp_path / "copy"
    assert export_copy(cat, inst, branch["version"], copydir) == verify_copy(
        reopen(), inst, branch["version"], copydir
    )
    call(t, "revise", uniform=dict(axis="X", target_m=0.5))
    assert call(t, "observe")["sizeM"] == pytest.approx([0.5, 1.5, 1])
    call(t, "revise", material={"slot": 0, "roughnessFactor": 0.4})
    call(t, "undo")
    call(t, "undo")
    assert reopen().resolve(inst)[2].files == sub.files
    undo = call(t, "undo")
    assert "nodeSelection" not in undo and reopen().resolve(inst)[2].files == old.files
    with pytest.raises(Invalid):
        call(t, "undo")
    for row in (parent, sibling):
        current, _, model = reopen().resolve(row["instance"])
        assert current == row and model.files == old.files


def test_forged_measures_noop_and_cross_session_refused(tmp_path):
    cat, ref = setup(tmp_path)
    t, page = reader_for(cat)
    other, other_page = reader_for(cat)
    foreign = choose(other, other_page, [[0, 2]])
    m = choose(t, page, [[0, 1]])
    full = choose(t, page, [[0, 1], [0, 2]])
    row = t.call(dict(tool="decide_reuse", selected="c1", reasons={"c1": "依据"}))[
        "revision"
    ]
    raw = (cat.root / "catalog.json").read_bytes()
    with pytest.raises(Invalid):
        call(t, "branch_nodes", selection=foreign["selection"])
    with pytest.raises(Invalid, match="全部"):
        call(t, "branch_nodes", selection=full["selection"])
    changed = deepcopy(m)
    changed["paths"] = [[0, 2]]
    with pytest.raises(Invalid, match="量测已变化"):
        cat.branch_nodes(
            row["instance"], row["version"], measurement=changed, reason="替换"
        )
    assert (cat.root / "catalog.json").read_bytes() == raw and t.current == row
    cat.revise(row["instance"], row["version"], size_m=[1, 2, 3])
    with pytest.raises(Invalid):
        call(t, "branch_nodes", selection=m["selection"])


def test_select_child_without_drawing_ancestor_mesh(tmp_path):
    def edit(doc, meta, data):
        doc["nodes"][0]["mesh"] = 0
        doc["meshes"].append(deepcopy(doc["meshes"][0]))
        doc["nodes"][1]["mesh"] = 1
        doc["materials"].append(deepcopy(doc["materials"][0]))
        doc["meshes"][1]["primitives"][0]["material"] = 1

    cat = Catalog(Project(tmp_path / "project", create=True))
    cat.import_record(fixture(tmp_path / "source", change=edit))
    t, page = reader_for(cat)
    choice = choose(t, page, [[0, 1]])
    t.call(dict(tool="decide_reuse", selected="c1", reasons={"c1": "依据"}))
    branch = call(t, "branch_nodes", selection=choice["selection"])
    model = cat.resolve(branch["instance"])[2]
    assert "mesh" not in model.doc["nodes"][0]
    assert len(model.doc["meshes"]) == 1 and model.parts[0][4] == 1
    assert model.facts["minM"] == [3, -6, 2]
    assert call(t, "observe")["quality"]["usedSlots"] == [1]
    with pytest.raises(Invalid, match="未绑定"):
        call(t, "revise", material={"slot": 0, "roughnessFactor": 0.2})


def test_same_owner_trial_branch_and_undo_require_new_receipts(tmp_path):
    from wb.assetlib_local import LocalAssets
    from wb.tasks import Scheduler

    from .test_mas_assetlib_scene import Replay, scene

    cat, _ = setup(tmp_path)
    run = Scheduler(Replay([]), Project(cat.root.parents[1]).base)
    task = run.delegate(None, "离线局部", {"first"}, "layout")
    t = LocalAssets(run, task, target="first", catalog=cat)
    key = call(t, "search", query="")["hits"][0]["id"]
    call(t, "inspect", ids=[key])
    page = call(t, "nodes", id=key)
    m = choose(t, page, [[0, 2]])
    t.session.reader.vision = lambda views, images: ["模拟源选区观察"]
    view = call(t, "look_nodes", selection=m["selection"], view="iso")
    t.call(dict(tool="decide_reuse", selected=key, reasons={key: "验证分支"}))
    t.bind(scene())
    whole = t.handoff()
    assert whole["sourceNodeViews"] == []
    call(t, "branch_nodes", selection=m["selection"])
    with pytest.raises(Invalid):
        t.output(whole["token"])
    with pytest.raises(Invalid):
        t.handoff()
    call(t, "observe")
    sub = t.handoff()
    assert sub["sourceNodeViews"] == [view] and sub["revisionViews"] == []
    assert sub["nodeSelection"]["paths"] == [[0, 2]]
    assert sub["quality"]["usedSlots"] == [0]
    site = call(t, "surfaces", host="desk", path="part1")["items"][0]["site"]
    report = call(t, "place", site=site, xy_m=[14, 4], yaw_rad=0)
    packet = t.handoff()
    assert report["triangles"] == 1 and packet["trialScene"] == report["scene"]
    call(t, "undo")
    with pytest.raises(Invalid):
        t.trial(packet["token"])
    call(t, "observe")
    back = t.handoff()
    assert back["trialScene"] is None and back["nodeSelection"] is None
    assert back["sourceNodeViews"] == [] and not run.calls
