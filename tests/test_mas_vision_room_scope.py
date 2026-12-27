"""VisionRoomScope-1. WIR-C2 local ENU metres, synthetic floor receipts, no model."""

from types import SimpleNamespace

import pytest

from wb import vision_room_scope as scope
from wb import vision_rooms
from wb.common import canonical

A, B = "level1/room1", "level1/room11"
GA, GB = A + "/counter1", B + "/counter1"
LEAVES = [g + "/" + leaf for g in (GA, GB) for leaf in ("top1", "panel1", "handle1")]


def local(verdict, *, group=GA, room=A, source="original"):
    return dict(
        query=dict(quote="局部活动", target=room),
        assessment=dict(reason="现场记录", checks=[dict(id=room)]),
        existing=dict(choice=dict(path=group), assetHash=source, verdict=verdict),
    )


BUILT = (
    SimpleNamespace(index=SimpleNamespace(paths=LEAVES)),
    SimpleNamespace(id="original"),
)
SUPPORT = dict(assetHash="original", group=GA, support=LEAVES[0])
VETO = dict(status="missing", reason="实物缺失")
MATCH = dict(
    status="match",
    reason="所指三件",
    corePaths=LEAVES[1:3],
    primaryPaths=[LEAVES[1]],
    surfacePaths=[LEAVES[0]],
)


def test_owning_room_keeps_veto_without_transferring_to_namesake():
    proof = local(VETO, group=GB, room=B)
    receipt = scope.pending(proof, BUILT, support=SUPPORT)
    assert receipt["state"] == "scoped" and receipt["status"] == "missing"
    assert receipt["room"] == B and receipt["group"] == GB
    assert not receipt["sameSupport"] and receipt["reason"].startswith(GB)
    assert receipt["finding"] == VETO["reason"]
    for bad, state in [
        (local(VETO, group=GB), "foreign"),
        (local(VETO, group=GA, room=B), "foreign"),
        (local(VETO, source="replaced"), "stale"),
        (dict(proof, existing=None), "unbound"),
        (dict(proof, assessment=local(VETO)["assessment"]), "foreign"),
    ]:
        rejected = scope.pending(bad, BUILT, support=SUPPORT)
        assert rejected["state"] == state
        assert "finding" not in rejected and "现场记录" not in rejected["reason"]


def test_same_draft_multiple_leaves_need_exact_membership_not_name_or_prefix():
    proof = local(MATCH)
    receipt = scope.pending(proof, BUILT, support=SUPPORT)
    assert receipt["sameSupport"] and receipt["corePaths"] == LEAVES[1:3]
    assert receipt["status"] == "match" and "decision" not in receipt
    for key in ("corePaths", "primaryPaths", "surfacePaths"):
        wrong = local(dict(MATCH, **{key: [LEAVES[3]]}))
        assert scope.pending(wrong, BUILT)["state"] == "foreign"
    proof["existing"]["paths"] = LEAVES[1:3]
    assert scope.pending(proof, BUILT)["state"] == "foreign"
    assert not scope.pending(
        local(MATCH), BUILT, support=dict(SUPPORT, support=LEAVES[1])
    )["sameSupport"]
    assert not scope.pending(
        local(MATCH), BUILT, support=dict(SUPPORT, assetHash="old")
    )["sameSupport"]


@pytest.fixture
def packet():
    physical = [dict(id=k, parts={"panel": 1}) for k in (A, B)]
    uses = [dict(id=A, observed="一块面板"), dict(id=B, observed="带纹面板")]
    run = SimpleNamespace(
        ask=lambda *a, **kw: dict(uses=uses),
        log=lambda *a, **kw: None,
    )
    reading = vision_rooms.recognize(
        run, SimpleNamespace(id="t"), physical, asset_hash="original"
    )
    return dict(
        reading=reading,
        request=dict(id=A, tool="doorway"),
        before=dict(id=A, activity="取放", status="conflict", reason="前方受阻"),
        context=dict(
            activity="取放",
            blind=uses[:1],
            observation=dict(
                id=A, tool="doorway", groups=[dict(path=GA)], visiblePx={GA: 21}
            ),
        ),
        after=dict(path="", status="conflict", reason="入口仍受阻"),
        asset_hash="original",
        image_hashes=["sent"],
    )


def test_room_veto_is_valid_without_a_path_and_stale_is_not_a_veto(packet):
    result = scope.probe(**packet)
    assert result["applicable"] and result["after"] == packet["after"]
    assert result["sent"] == [[A, B]] and result["imageHashes"] == ["sent"]
    assert result["before"]["status"] == "conflict" and result["visiblePx"] == {GA: 21}
    canonical(result)
    stale = scope.probe(**dict(packet, asset_hash="replacement"))
    assert (
        not stale["applicable"] and stale["state"] == "stale" and "after" not in stale
    )


@pytest.mark.parametrize(
    "failure",
    ["foreign", "blindMismatch", "unsent", "imageMismatch", "incomplete", "pending"],
)
def test_scoped_probe_requires_current_owned_evidence(packet, failure):
    ctx = packet["context"]
    reading = packet["reading"]
    if failure == "foreign":
        ctx["observation"]["groups"][0]["path"] = GB
    if failure == "blindMismatch":
        ctx["blind"] = reading["uses"][1:]
    if failure == "unsent":
        reading["attempts"][0]["sent"] = [B]
    if failure == "imageMismatch":
        ctx["imageHashes"] = ["different"]
    if failure == "incomplete":
        ctx["observation"]["visiblePx"] = {GB: 21}
    if failure == "pending":
        reading.update(
            ready=False, objections=[dict(id=A, status="conflict", observed="证据相悖")]
        )
    result = scope.probe(**packet)
    assert result["state"] == failure and not result["applicable"]
    assert "after" not in result


def test_doorway_evidence_cannot_borrow_pixels_or_overwrite_negative(packet):
    reply = dict(status="supported", reason="核实", path=GA)
    packet["after"] = reply
    obs = packet["context"]["observation"]
    assert scope.probe(**packet)["applicable"]
    assert scope.probe(**dict(packet, after=dict(reply, path=GB)))["state"] == "foreign"
    other = A + "/unit2"
    obs["groups"].append(dict(path=other))
    obs["visiblePx"] = {GA: 0, other: 500}
    assert scope.probe(**packet)["state"] == "unseen"
    packet["after"] = dict(path="", status="uncertain", reason="仍不明确")
    result = scope.probe(**packet)
    assert result["applicable"] and result["before"]["status"] == "conflict"
    assert result["after"]["status"] == "uncertain"


def test_dimensions_do_not_use_or_claim_a_doorway_image(packet):
    ctx = packet["context"]
    ctx["observation"] = dict(id=A, tool="dimensions", groups=[dict(path=GA)])
    packet["request"]["tool"] = "dimensions"
    packet["image_hashes"] = []
    result = scope.probe(**packet)
    assert (
        result["applicable"] and not result["visiblePx"] and not result["imageHashes"]
    )
