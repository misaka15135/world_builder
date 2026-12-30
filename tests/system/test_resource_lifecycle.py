"""C2.121 resources. Isolated workspaces, offline models and real HTTP validation."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests import test_c2 as base
from tests.system.test_studio_http import members as members
from tests.test_handbook import Model as GuideModel
from tests.test_studio_resources import pair as pair
from tests.test_workbench_experience import transact
from wb.application.assets import AssetService
from wb.application.knowledge import KnowledgeService
from wb.common import Invalid
from wb.creation import PLAN, CreationFlow
from wb.geometry import DEFAULT_RING
from wb.library import WebSearch
from wb.project import Project
from wb.scene import project, table
from wb.study import SKILL
from wb.urban import handbook

lab = base.lab


@pytest.mark.parametrize("architecture", [False, True])
@pytest.mark.parametrize("remove", [False, True])
def test_retry_rechecks_shared_evidence(pair, lab, architecture, remove):
    _, left, right = pair
    title = "构造.md"
    text = "黄铜环形吊灯用于风塔"
    left.catalog().source(title, text, True)
    seen = []

    class Offline(GuideModel if architecture else base.Replay):
        def request(self, role, action, guide, ctx, rec):
            if action == "draft_skill":
                seen.append(ctx)
                right.catalog().source(title, None if remove else text, False)
                raise Invalid("模型服务异常 HTTP 503")
            return super().request(role, action, guide, ctx, rec)

    flow = CreationFlow(left.project(), left.catalog(), Offline(), base.Sample(lab))
    with pytest.raises(Invalid, match="依据失效|许可已撤回"):
        if architecture:
            handbook.Handbook(
                flow, dict(style="风塔", landmarks=[], size=[40, 40, 10]), "精细风塔"
            )
        else:
            flow.execute("", study=DEFAULT_RING)
    assert len(seen) == 1 and text in str(seen[0])
    assert not left.catalog().search("黄铜", shared=True)["hits"]
    assert not left.catalog().data["skills"]


def test_partial_hit_keeps_uncovered_features_and_uses_public_index(pair):
    _, left, right = pair
    local = "黄铜环形吊灯"
    left.catalog().source("使用说明.md", local, False)
    query = "黄铜吊灯的悬挂高度"
    result = KnowledgeService(right).search(query)
    assert result["missing"] == ["高度"]
    assert result["hits"][0]["text"] == local
    web = WebSearch(lambda: True)
    web.read = lambda address: (
        address,
        "Lamp",
        ["A pendant height is measured from the floor."],
    )
    supplied = right.catalog().search(query, web)
    assert web.pages == 1 and not supplied["missing"]
    assert supplied["hits"][-1]["url"].endswith("/Chandelier")
    assert "0.35米" in right.catalog().search("黄铜吊灯 半径0.35米")["missing"]


def test_local_preview_reads_once_and_confirms_before_import(pair, tmp_path):
    _, left, _ = pair
    original = tmp_path / "校区.md"
    original.write_text("校区总图", "utf8")
    picker = left.picker = SimpleNamespace(document=lambda source: original)
    knowledge = KnowledgeService(left)
    picker.confirm_source = lambda *args: None
    knowledge.import_text(True)
    assert not knowledge.list_items()["sources"]

    def confirm(title, text, share):
        assert (title, text, share) == (original.name, "校区总图", True)
        original.write_text("新正文", "utf8")
        return False

    picker.confirm_source = confirm
    knowledge.import_text(True)
    assert knowledge.search("校区")["hits"][0]["share"] is False
    assert not knowledge.search("新正文")["hits"]


def test_missing_builder_fails_before_model_request(pair):
    _, left, _ = pair
    left.catalog().source("参考.md", "黄铜环形吊灯", True)
    flow = CreationFlow(left.project(), left.catalog(), base.Replay(), None)
    with pytest.raises(Invalid, match="Blender"):
        flow.execute("", study=DEFAULT_RING)
    assert flow.run.calls == []


@pytest.mark.parametrize("missing", ["source", "sample", "measurements"])
def test_skill_receipt_needs_its_current_source_and_real_sample(
    pair, lab, tmp_path, missing
):
    _, left, right = pair
    service = KnowledgeService(left)
    service.import_utf8("灯.md", "黄铜环形吊灯", True)
    builder = base.Sample(lab)

    def verify(params):
        return CreationFlow(
            left.project(), left.catalog(), base.Replay(), builder
        ).execute("", study=params)

    first = verify(DEFAULT_RING)
    assert first == verify(DEFAULT_RING)
    receipt = next(iter(left.catalog().data["skills"][SKILL]["verified"].values()))
    if missing == "source":
        KnowledgeService(right).remove("灯.md")
        with pytest.raises(Invalid, match="依据"):
            verify(dict(DEFAULT_RING, rib_count=7))
    elif missing == "sample":
        path = (
            tmp_path / "studio/resources/library/samples" / (receipt["asset"] + ".json")
        )
        path.rename(path.with_suffix(".moved"))
    else:
        receipt["measurements"]["sizeM"][2] += 0.5
    with pytest.raises(Invalid, match="依据|试样"):
        verify(DEFAULT_RING)
    skill = service.list_items()["skills"][SKILL]
    assert not skill["available"] and len(skill["verified"]) == 1
    service.toggle(SKILL)
    with pytest.raises(Invalid, match="依据|试样"):
        service.toggle(SKILL)
    assert not service.list_items()["skills"][SKILL]["enabled"]
    assert builder.calls == 1 and left.project().base["revision"] == 0


@pytest.mark.parametrize(
    "bad,code",
    [
        (
            dict(
                action="make",
                tool="hanging_ring",
                parameters=dict(DEFAULT_RING, rib_count=6.5),
                color="brass",
            ),
            422,
        ),
        (
            dict(
                action="make", tool="box", parameters=dict(size=[0, 1, 1]), color="oak"
            ),
            409,
        ),
        (dict(action="preview", asset="unknown"), 409),
        (dict(action="extract"), 422),
    ],
)
def test_invalid_replacement_clears_prior_registration(members, bad, code):
    client, _, _, _ = members
    client.call("/api/v2/projects", dict(action="new", name="预览"))
    path = "/api/v2/assets"
    snap = client.call(
        path,
        dict(action="make", tool="box", parameters=dict(size=[1, 2, 3]), color="oak"),
    )
    assert snap["origin"] == "底面中心" and snap["sizeM"] == [1, 2, 3]
    assert client.send(path, bad)[0] == code
    assert client.send(path, dict(action="register", name="旧样件"))[0] == 409
    assert not client.call("/api/v2/resources")["assets"]


def _appearance(snap, owner):
    obj = next(row for row in snap["objects"] if row["objectId"] == owner)
    mesh = next(row for row in snap["meshes"] if row["meshId"] == obj["meshId"])
    colors = {row["materialId"]: row for row in snap["materials"]}
    appearance = {}
    for part in mesh["parts"]:
        slot = obj["materialIds"][part["slot"]]
        row = colors[slot]
        appearance[part["first"]] = (
            slot.removeprefix("stock_"),
            row["baseColor"],
            row.get("baseColorTextureId"),
        )
    return appearance


def test_extract_frozen_colors_and_textures_then_reuse_in_other_wir(pair):
    _, left, right = pair
    p = left.project()
    transact(p, "咖啡馆，靠窗两张桌，每桌两把椅子")
    owner = "item_wood_chair_0001"
    p.accept(transact(p, "把座面换成米白色", owner), p.base)
    expected = _appearance(project(p.value, p.base), owner)
    assert {"ivory", "oak"} <= {values[0] for values in expected.values()}
    a = AssetService(left, None)
    assert _appearance(a.draft(target=owner), "sample") == expected
    item = a.register("米白木椅")
    assert item["placement"] == "base" and item["textures"]
    b = AssetService(right, None)
    assert _appearance(b.draft(asset=item["id"]), "sample") == expected
    model = base.Replay()
    model.plan = dict(
        deepcopy(PLAN),
        lampCount=0,
        furniture=[
            dict(
                tool=item["id"],
                name=item["name"],
                count=1,
                size=item["parameters"]["size"],
                color="oak",
            )
        ],
    )
    other = right.project()
    flow = CreationFlow(other, right.catalog(), model, None)
    other.accept(flow.execute("米白木椅"), other.base)
    reopened = Project(other.file.root)
    copied = next(
        o
        for o in table(reopened.value.data["objects"]).values()
        if o["assetRef"] == item["assetRef"]
    )
    assert _appearance(project(reopened.value, reopened.base), copied["id"]) == expected
    assert _appearance(b.draft(target=copied["id"]), "sample") == expected
    assert not (other.file.root / "library").exists()
