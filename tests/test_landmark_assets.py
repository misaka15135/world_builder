"""LandmarkStock-1. Synthetic mounted library, actual WIR bindings, ENU metres."""

from types import SimpleNamespace

import pytest

from wb import assetlib_landmark as stock
from wb import assetlib_primary, components, primary_geometry, storey_assets
from wb.assetlib_catalog import TRAITS, Catalog
from wb.assetlib_mount import ReadOnlyLibrary
from wb.assetlib_terms import CATEGORIES, _labels
from wb.common import Invalid, canonical, digest
from wb.geometry import Asset, BlenderBuilder, basic, detect
from wb.project import Project
from wb.scene import table

from .test_landmark_fixtures import recipe
from .test_mas_assetlib_catalog import fixture
from .test_mas_assetlib_mount import files
from .test_primary_assets import room


@pytest.fixture
def catalog(tmp_path):
    origin = Project(tmp_path / "origin", create=True)
    writer = Catalog(origin)
    for i, (category, label, size) in enumerate(
        [
            ("家具", "garment rack hanging clothes", [1.80, 0.65, 1.65]),
            ("家具", "garment rack", [1.83, 0.65, 1.62]),
            ("桌台", "成衣挂架 悬挂服装", [1.85, 0.65, 1.68]),
            ("家具", "成衣挂架 悬挂服装", [0.12, 0.05, 0.15]),
            ("家具", "wooden shelf", [1.86, 0.68, 1.65]),
            ("文体休闲", "pool table", [2.82, 1.55, 0.82]),
            ("座椅", "cinema seats", [4.48, 0.84, 1.10]),
        ]
    ):

        def change(doc, meta, data, category=category, label=label, size=size):
            meta.update(category=category, tags=[label, "untrusted words"])
            x, y, z = size
            doc["nodes"][0]["scale"] = [x, z / 2, y / 3]

        writer.import_record(fixture(tmp_path / str(i), change=change))
    before = files(origin.file.root)
    library = ReadOnlyLibrary(
        origin.file.root, digest((writer.root / "catalog.json").read_bytes())
    )
    cat = Catalog(Project(tmp_path / "destination", create=True), library=library)
    yield cat
    assert files(origin.file.root) == before


def programme(kit, use):
    activity = dict(kit=kit, use=use)
    return dict(floors=[dict(level=1, name=use, quote=use, activities=[activity])])


def job(cat):
    logs = []
    run = SimpleNamespace(
        check=lambda: None,
        model=SimpleNamespace(vision=True),
        approved_changes=False,
        log=lambda event, **data: logs.append((event, data)),
    )
    return SimpleNamespace(
        pending=[("task", None, {"desk": "original"})],
        primary_ids=["one", "two", "three"],
        catalog=cat,
        logs=logs,
        run=run,
        text="大型商场一层服饰陈列",
    )


def building():
    value = room()
    obj = table(value.data["objects"])["desk"]
    obj["transform"]["scale"] = [1, 1, 1]
    spec = recipe(dict(garmentRail=1), size=(11, 9, 4.8))
    spec["landmark"] = programme("garmentRail", "服饰陈列")
    obj["geometry"]["architecture"] = spec
    return value, obj, spec


def bound_scene():
    value, obj, spec = building()
    tree = components.Index()
    tree.floor = tree.group("level1", kind="level")
    slab = tree.numbered(tree.floor, "slab")
    tree.start_room(spec["subdivision"]["level1"][0])
    tree.item("garmentRail")
    frame = tree.numbered(tree.unit, "frame")
    mesh = basic("box", dict(size=[7, 7, 0.1]))
    part = basic("box", dict(size=[1.8, 0.65, 1.65]))
    xyz = part["positions"]
    xyz[2::3] = [z + 0.1 for z in xyz[2::3]]
    mesh["positions"].extend(xyz)
    mesh["normals"].extend(part["normals"])
    mesh["indices"].extend([i + 24 for i in part["indices"]])
    mesh["parts"].append(dict(part["parts"][0], first=36, name="frame"))
    mesh["components"] = dict(
        version=components.VERSION,
        nodes=list(tree.nodes.values()),
        spans={slab: [0, 36], frame: [36, 36]},
    )
    a = Asset(mesh, "building", {})
    value.assets[a.id] = a
    obj["assetRef"] = a.id
    obj["materialSlots"] = ["white"]
    return value


@pytest.mark.parametrize(
    "kit,words",
    [
        ("cinemaScreen", "movie screen"),
        ("audienceBank", "theater seats"),
        ("billiardTable", "billiards table"),
        ("retailAisle", "stocked double sided gondola shelving"),
        ("garmentRail", "clothing rack with hanging clothes"),
        ("boutiqueDisplay", "handbag display stand"),
        ("foodCounter", "buffet counter with serving trays"),
        ("boothDining", "restaurant booth"),
    ],
)
def test_fixture_vocabulary(kit, words):
    names = {label.split()[0] for label in _labels(words, "家具")}
    assert set(stock.FACILITIES[kit][0].split()) <= names
    for query, categories, _ in stock.FACILITIES.values():
        assert set(query.split()) <= TRAITS.keys()
        assert set(categories.split()) <= CATEGORIES.keys()


def test_protected_rows_use_one_snapshot_and_zero_visual_calls(catalog, monkeypatch):
    value, obj, spec = building()
    spec["landmark"] = programme("billiardTable", "台球运动")
    spec["subdivision"] = {
        f"level{n}": [
            dict(
                id=f"level{n}/room1",
                name="比赛区",
                fixture="billiardTable",
                suite=["audienceBank"],
                quantities=[8, 8],
            )
        ]
        for n in range(1, 17)
    }
    work = job(catalog)
    checks = []
    original = catalog.library._check

    def check():
        checks.append(1)
        return original()

    monkeypatch.setattr(catalog.library, "_check", check)
    monkeypatch.setattr(stock, "subjects", lambda *a, **k: pytest.fail("protected"))
    monkeypatch.setattr(
        assetlib_primary, "subjects", lambda *a, **k: pytest.fail("bulk")
    )
    assert assetlib_primary.improve(work, value) == (value, [])
    assert checks == [1]
    report = work.logs[0][1]["intents"]
    assert [item["units"] for item in report] == [128, 128]
    assert all(v["matches"] == 1 and not v["candidates"] for v in report)
    assert report[0]["user"] == "球员" and report[0]["priority"] == 1
    assert not (catalog.root / "objects").exists()


def test_targeted_whole_fixture_uses_measured_world_box_and_scoped_hits(catalog):
    value = bound_scene()
    work = job(catalog)
    original = canonical(value.data)
    groups = stock.inventory(work, value, stock.programmes(value, ["desk"]))
    row = next(iter(groups["desk", "level1/room1"].values()))
    assert row["sizeM"] == pytest.approx([0.65, 1.8, 1.65])
    assert "transfer" not in row
    assert row["site"]["path"] == "level1/slab1"
    assert storey_assets.binding(value, row)["useFace"] == "E"
    assert work.logs[0][1]["intents"][0]["matches"] == 2
    intent = row["stockIntent"]
    assert intent["activity"] == "服饰陈列" and intent["user"] == "购物者"
    hits, exact = assetlib_primary.options(
        None, row, intent["category"], intent["query"]
    )
    assert len(hits) == len(exact) == 1
    assert assetlib_primary.card(hits[0], row, True)["fittingAngles"] == [90, 270]
    with pytest.raises(Invalid):
        assetlib_primary.options(catalog, row, "家具", "架子")
    assert canonical(value.data) == original
    assert not (catalog.root / "objects").exists()
    owner = table(value.data["objects"])["desk"]
    owner["geometry"]["partColors"] = {"frame": "red"}
    assert not stock.inventory(work, value, stock.programmes(value, ["desk"]))


def test_without_visual_authorization_nothing_is_read():
    value = bound_scene()
    work = job(None)
    work.run.model.vision = False
    assert assetlib_primary.improve(work, value) == (value, [])
    assert work.logs[0][0] == "primary_unavailable"


def test_deduplication_keeps_explicit_activity_and_ties_to_named_level():
    recipe = dict(
        landmark=dict(
            floors=[
                dict(level=1, name="商店", activities=[]),
                dict(
                    level=2,
                    name="女装",
                    quote="女装",
                    activities=[dict(kit="garmentRail", use="服饰陈列")],
                ),
            ]
        ),
        subdivision=dict(
            level1=[
                dict(
                    id="level1/room1",
                    name="门厅",
                    fixture="divider",
                    suite=["garmentRail", "locker"],
                    quantities=[1, 2, 1],
                )
            ],
            level2=[
                dict(
                    id="level2/room1",
                    name="女装",
                    fixture="garmentRail",
                    quantities=[6],
                )
            ],
        ),
    )
    briefs = stock.intents({"shop": recipe})
    assert list(briefs) == ["garmentRail", "divider", "locker"]
    assert briefs["garmentRail"]["room"] == "level2/room1"
    assert briefs["garmentRail"]["units"] == 8
    assert briefs["garmentRail"]["priority"] == 1
    assert briefs["locker"]["priority"] == 3


def test_storey_plan_passes_only_the_authorized_intent_and_keeps_original(
    catalog, monkeypatch
):
    value = bound_scene()
    work = job(catalog)
    calls = []

    def ask(role, action, guide, ctx, *args, **kwargs):
        calls.append(ctx)
        if role == "Q":
            return dict(observation="陈列完整")
        return dict(tool="keep", reason="保留")

    work.run.ask = ask
    work.run.part = lambda *a: SimpleNamespace(id="t", brief=lambda: {}, scope={"desk"})
    work.run.deliver = lambda *a: None
    monkeypatch.setattr(storey_assets, "shot", lambda *a: ([b"top", b"entry"], {}))
    monkeypatch.setattr(storey_assets, "members", lambda *a: pytest.fail("split"))
    result, reports = assetlib_primary.improve(work, value)
    assert result is value and reports[0]["reason"] == "保留"
    assert len(calls) == 2 and len(calls[1]["coverage"]) == 1
    primary = next(iter(calls[1]["primary"].values()))
    assert primary["stockIntent"]["query"] == "成衣挂架 悬挂服装"
    assert primary["canReplace"]
    assert all(
        s not in canonical(calls)
        for s in (b"Ignore", b"untrusted", b"example.org", b"_stockHits")
    )


@pytest.mark.skipif(not detect(), reason="requires Blender")
@pytest.mark.parametrize("finished", [False, True])
def test_realized_landmark_selects_exact_unit_without_splitting(catalog, finished):
    from wb.architecture import realize

    value, obj, spec = building()
    if finished:
        spec["subdivision"]["level1"][0]["publicBay"] = True
    c = components.restore(spec)
    asset, materials, proof = realize(c, BlenderBuilder(detect()), lambda: True)
    asset = components.attach(c, asset)
    assert not proof["blocked"] and not proof["overlaps"]
    obj["assetRef"] = asset.id
    obj["materialSlots"] = ["white"] * len(materials)
    table(value.data["objects"])["group"]["transform"]["translationM"] = [6, 6, 0]
    value.data["settings"]["sizeM"] = [12, 12, 8]
    value.assets[asset.id] = asset
    groups = stock.inventory(job(catalog), value, {"desk": spec})
    row = next(iter(groups["desk", "level1/room1"].values()))
    assert row["path"] == "level1/room1/garmentRail1"
    if finished:
        assert row["site"]["path"] == "level1/room1/fittings/pavingStone1"
        assert row["site"]["zM"] == pytest.approx(0.175)
    else:
        original = primary_geometry.subjects(value, ["desk"])["m1"]
        assert row["path"] == original["path"]
        assert row["boundsM"] == original.get("originalBoundsM", original["boundsM"])
    assert storey_assets.binding(value, row)["canReplace"]
    hit = row["_stockHits"][0]
    ref = hit["ref"]
    inst = catalog.reuse(catalog.decide({ref: "验证试装"}, ref)["decision"])
    angle = assetlib_primary.card(hit, row, True)["fittingAngles"][0]
    size = primary_geometry.fit(row["sizeM"], hit["sizeM"], angle)["sizeM"]
    rev = catalog.revise(inst["instance"], inst["version"], size_m=size)
    candidate, receipt = primary_geometry.replace(
        catalog, value, row, rev, angle, child="child"
    )
    assert receipt["collision"] == "pass" and receipt["matchedBounds"]
    assert candidate.diff(value.data) == ["child", "desk"]


def test_inventory_for_completed_district_uses_the_bound_room(catalog):
    from wb import landmark_proof

    v = bound_scene()
    obj = table(v.data["objects"])["desk"]
    obj["kind"] = "item_landmark"
    worker = job(catalog)
    worker.local_catalog = worker.catalog
    result = stock.district_inventory(worker, v, "大型公共服务中心，首层服装展示")
    assert result["status"] == "inventory_only"
    assert result["metadataHits"]["garmentRail"] > 0
    assert stock.district_inventory(worker, v, "指定使用外部资产库模型") is None
    proof = landmark_proof.floor_proof(v, obj)
    assert "成衣挂架×1" in proof["levels"]["1F"]
    parts = landmark_proof.ground_groups(v, obj)
    assert parts["level1/room1"]["garmentRail"]["parts"] == dict(frame=1)
    assert landmark_proof.floor_proof(v, dict(obj, assetRef="missing")) == {}


def test_equipment_followup_cannot_clear_hard_constraints_or_conflicts():
    from wb import landmark_proof

    v = bound_scene()
    obj = table(v.data["objects"])["desk"]
    record = dict(
        query=dict(tool="parts", target="level1/room1"),
        assessment=dict(decision="uncertain"),
    )
    run = SimpleNamespace(model=SimpleNamespace(vision=True))
    for text in ("从门口看见挂架", "要求无障碍", "沿通道走到工作区", "从门口可见"):
        assert landmark_proof.reconsider(run, v, obj, record, text) is None
    for hard in (
        dict(access={}),
        dict(journey={}),
        dict(journeyIncomplete=True),
        dict(blindGaps=dict(objections=[dict(status="conflict")])),
    ):
        assert (
            landmark_proof.reconsider(run, v, obj, dict(record, **hard), "挂架") is None
        )
