"""ContentDelivery-1. Synthetic ENU metre boxes and isolated VisionContent-2 receipts."""

from types import SimpleNamespace

import pytest

from tests.test_content_trials import POINT, ROWS, SITE
from wb import content_delivery as delivery
from wb import content_revision as rev
from wb.common import Invalid, canonical, digest


def source(monkeypatch):
    monkeypatch.setattr(delivery.access, "geometry", lambda c, a: c.boxes)
    boxes = {
        POINT: [0, 0, 0.9, 1, 1, 1],
        "near": [1, 0, 0.9, 2, 1, 1],
        "old": [0.1, 0.1, 1, 0.2, 0.2, 1.2],
    }
    c = SimpleNamespace(
        cells=["before"], boxes=boxes, index=SimpleNamespace(paths=list(boxes))
    )
    built = c, SimpleNamespace(id="source")
    data = delivery.begin(
        dict(support=POINT, quote="台上有样件"),
        "台上有样件，旁边可操作",
        "保留入口",
        digest(canonical(c.cells)),
    )
    delivery.bind(data, built[1], boxes)
    data["measurement"] = dict(frontStatus="reached")
    return built, data


def test_leaf_delivery_rejects_floor_neighbor_old_and_overhang(monkeypatch):
    built, data = source(monkeypatch)
    assert data["touch"] == ["old"] and delivery.check_source(data, built) == POINT
    candidate = (
        SimpleNamespace(
            boxes=dict(
                built[0].boxes,
                new=[0.4, 0.4, 1, 0.6, 0.6, 1.4],
                floor=[0.4, 0.4, 0.16, 0.6, 0.6, 0.5],
                other=[1.2, 0.4, 1, 1.4, 0.6, 1.4],
                overhang=[0.95, 0.4, 1, 1.3, 0.6, 1.4],
            )
        ),
        SimpleNamespace(id="after"),
    )
    assert delivery.check_addition(data, built, candidate, "new")["support"] == POINT
    for path in ("floor", "other", "old", "overhang", "missing"):
        with pytest.raises(Invalid):
            delivery.check_addition(data, built, candidate, path)
    del candidate[0].boxes["old"]
    with pytest.raises(Invalid, match="原接触丢失"):
        delivery.check_addition(data, built, candidate, "new")
    candidate[0].boxes["old"] = built[0].boxes["old"]
    candidate[0].boxes[POINT] = [0, 0, 0.8, 1, 1, 1]
    with pytest.raises(Invalid):
        delivery.check_addition(data, built, candidate, "new")


@pytest.mark.parametrize(
    "change",
    [
        {"version": "future"},
        {"assetHash": "stale"},
        {"cellsHash": "stale"},
        {"support": "near"},
        {"boxM": None},
        {"touch": []},
        {"quote": "须落地"},
        {"units": "cm"},
        {"measurement": {}},
        {"status": "unknown"},
    ],
)
def test_stale_delivery_never_rebinds_by_group(monkeypatch, change):
    built, data = source(monkeypatch)
    with pytest.raises(Invalid):
        delivery.check_source(dict(data, **change), built)


def relook_proof():
    feature = dict(
        view=2, ids=[3], state="missing", kind="round", hit=3, reason="末端是方块"
    )
    follow = dict(
        focus=dict(target=3, status="requested"),
        status="observed",
        view="side",
        hash="extra",
        targetFeatureBound=True,
        vision=dict(structured=True, pair=["station", "side"], features=[feature]),
    )
    selection = dict(
        target=3,
        status="selected",
        available=["side"],
        choice=dict(view="side"),
        candidates=dict(side=dict(hash="extra", partPx=[20, 30, 40])),
    )
    return dict(
        assetHash="asset",
        cellsHash="cells",
        support=POINT,
        paths=["p1", "p2", "p3"],
        views=dict(station=dict(hash="original"), high=dict(hash="near")),
        vision=dict(relook=follow),
        visionSelection=selection,
    )


def test_relook_quote_requires_matching_draft_leaf_and_full_reason():
    proof = relook_proof()
    refs = rev.relook_refs("A", proof)
    token = next(iter(refs))
    row = list(ROWS[2])
    row[5] = 0.18
    draft = dict(
        relookRefs=refs, result=dict(blind=dict(observed="首次", unknown="末端不清"))
    )
    edit = dict(
        key="A",
        part=3,
        row=row,
        relookRef=token,
        feature="横杆",
        reason="轮廓",
        evidence="末端是方块",
    )
    assert rev.resolve(edit, draft, ["横杆"])["part"] == 3
    for update in (
        dict(key="B"),
        dict(part=2),
        dict(evidence="方块"),
        dict(evidence="首次"),
        dict(
            relookRef=next(iter(rev.relook_refs("A", dict(proof, assetHash="stale"))))
        ),
    ):
        with pytest.raises(Invalid):
            rev.resolve(dict(edit, **update), draft, ["横杆"])
    del edit["relookRef"]
    with pytest.raises(Invalid):
        rev.resolve(edit, draft, ["横杆"])


def test_adapted_relook_short_quote_cannot_authorize_another_part():
    proof = relook_proof()
    extra = proof["vision"]["relook"]
    extra["blind"] = dict(observed="末端是方块", unknown="模拟补看")
    result = dict(
        vision=proof["vision"],
        views=dict(station=[10, [2, 4, 3]], high=[20, [5, 7, 6]]),
        blind=dict(observed="首次", unknown="背面不清"),
    )

    def review(first):
        return rev.review(
            dict(mounts=ROWS), first, SITE["limitM"], key="A", proof=proof
        )

    draft = review(result)
    adapted = dict(draft, result=dict(result, blind=extra["blind"]))
    edit = dict(
        key="A", part=3, row=ROWS[2], feature="横杆", reason="轮廓", evidence="方块"
    )
    assert rev.resolve(edit, adapted, ["横杆"])["part"] == 3
    other = dict(edit, part=2, row=ROWS[1])
    with pytest.raises(Invalid, match="所改件号"):
        rev.resolve(other, adapted, ["横杆"])
    by_face = {k: v for k, v in edit.items() if k not in ("part", "row")}
    with pytest.raises(Invalid, match="所改件号"):
        rev.resolve(
            dict(by_face, ref="2-left"),
            dict(adapted, faceChanges={"2-left": dict(part=2, face="left")}),
            ["横杆"],
        )
    first = review(dict(result, blind=dict(extra["blind"])))
    assert rev.resolve(other, first, ["横杆"])["part"] == 2
    assert rev.resolve(dict(other, evidence="首次"), draft, ["横杆"])["part"] == 2
    extra["focus"].pop("target")
    with pytest.raises(Invalid, match="所改件号"):
        rev.resolve(edit, adapted, ["横杆"])


@pytest.mark.parametrize(
    "change",
    [
        dict(status="unreadable"),
        dict(targetFeatureBound=False),
        dict(hash="foreign"),
        dict(focus=dict(status="requested", target=2)),
        dict(view="station"),
    ],
)
def test_unbound_relook_is_unavailable(change):
    proof = relook_proof()
    proof["vision"]["relook"].update(change)
    assert not rev.relook_refs("A", proof)


@pytest.mark.parametrize(
    "change",
    [
        dict(view=1),
        dict(hit=1),
        dict(ids=[2]),
        dict(conflict="rgb"),
        dict(state="unclear"),
    ],
)
def test_relook_rejects_point_conflicts(change):
    proof = relook_proof()
    proof["vision"]["relook"]["vision"]["features"][0].update(change)
    assert not rev.relook_refs("A", proof)
