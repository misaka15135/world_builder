"""ContentDelivery-1. Single WIR-C2 support leaf, ENU metres. No semantic approval."""

from copy import deepcopy

from . import access, content_evidence
from .common import canonical, digest, require

VERSION = "ContentDelivery-1"


def begin(focus, intent, detail, cells_hash):
    """Keep a selected leaf even if the agent's citation still needs checking."""
    point = focus["support"]
    quote = focus.get("quote")
    valid = isinstance(quote, str) and 0 < len(quote.strip()) <= 300 and quote in intent
    unverified = {k: focus[k] for k in ("content", "reason") if k in focus}
    if not valid and quote is not None:
        unverified["quote"] = quote
    outside = [[0, len(intent)]]
    if valid and intent.find(quote) == intent.rfind(quote):
        start = intent.index(quote)
        outside = [
            [a, b] for a, b in ((0, start), (start + len(quote), len(intent))) if a < b
        ]
    return dict(
        version=VERSION,
        axes="ENU",
        units="m",
        group=point.rpartition("/")[0],
        support=point,
        intent=intent,
        confirmedDetail=detail,
        quote=quote if valid else "",
        assetHash=None,
        cellsHash=cells_hash,
        boxM=None,
        touch=None,
        measurement={},
        status="pending",
        features=[],
        assumptions=[],
        unverified=unverified,
        unresolved=dict(
            local=True, otherPositions=True, fullActivity=True, outsideQuote=outside
        ),
    )


def bind(delivery, asset, boxes):
    point = delivery["support"]
    require(point in boxes, "原承载叶缺少实物边界")
    delivery.update(
        assetHash=asset.id,
        boxM=list(boxes[point]),
        touch=content_evidence.contacts(boxes, point),
    )


def measure(delivery, proof, status):
    """Use the retained proof, never the last attempted or rejected candidate."""
    require(proof["support"] == delivery["support"], "交付承载叶与实测不符")
    if status == "retained":
        delivery.update(
            assetHash=proof.get("assetHash"),
            cellsHash=proof.get("cellsHash"),
            boxM=proof.get("boxM"),
            touch=proof.get("touch"),
        )
    route = proof["route"]
    delivery["measurement"] = dict(
        frontStatus=proof.get("frontRoute", route)["status"],
        observedFrom=route.get("observedFrom", route.get("front")),
        status=route["status"],
        standingM=route.get("standingM"),
        lengthM=route.get("lengthM"),
        views={
            key: dict(hash=v.get("hash"), supportPx=v["supportPx"], partPx=v["partPx"])
            for key, v in proof.get("views", {}).items()
        },
    )
    delivery["status"] = status
    delivery["unresolved"]["local"] = status == "pending"


def note(delivery, reply, plan=None):
    if delivery is None or not isinstance(reply, dict):
        return
    if plan is None:
        # Never treat rejected feature prose as a user constraint.
        for field in ("features", "refs", "assumptions", "plans"):
            if field in reply:
                delivery["unverified"][field] = deepcopy(reply[field])
    else:
        delivery["features"] = list(plan.get("features", []))
        delivery["assumptions"] = list(plan.get("assumptions", []))
        if "plans" in plan:
            delivery["unverified"]["plans"] = deepcopy(plan["plans"])


def check_source(delivery, built):
    """Local source check. Dispatch must also match the active intent and owner."""
    require(
        isinstance(delivery, dict)
        and delivery.get("version") == VERSION
        and delivery.get("axes") == "ENU"
        and delivery.get("units") == "m"
        and delivery.get("status") in ("pending", "existing", "retained")
        and isinstance(delivery.get("measurement"), dict)
        and delivery["measurement"],
        "承载交付版本或实测状态不符，须重测",
    )
    point = delivery.get("support")
    quote = delivery.get("quote")
    require(
        isinstance(point, str)
        and point.rpartition("/")[0] == delivery.get("group")
        and isinstance(quote, str)
        and quote.strip()
        and isinstance(delivery.get("intent"), str)
        and quote in delivery["intent"],
        "承载路径或原文待核实",
    )
    c, asset = built[:2]
    require(
        asset.id == delivery.get("assetHash")
        and digest(canonical(c.cells)) == delivery.get("cellsHash"),
        "支承源稿已变，须重测",
    )
    boxes = access.geometry(c, asset)
    require(
        point in boxes
        and boxes[point] == delivery.get("boxM")
        and content_evidence.contacts(boxes, point) == delivery.get("touch"),
        "承载叶边界或直接接触已变，须重测",
    )
    return point


def check_addition(delivery, source, candidate, root):
    """A named new root must itself touch the selected leaf. Geometry only."""
    point = check_source(delivery, source)
    boxes = access.geometry(*candidate[:2])
    require(point in boxes and boxes[point] == delivery["boxM"], "候选稿改变原承载叶")
    touch = content_evidence.contacts(boxes, point)
    require(
        delivery.get("status") == "pending"
        and isinstance(root, str)
        and root not in source[0].index.paths
        and root in touch
        and set(delivery["touch"]) <= set(touch)
        and all(
            boxes[point][i] - 2e-5 <= boxes[root][i]
            and boxes[root][i + 3] <= boxes[point][i + 3] + 2e-5
            for i in (0, 1)
        ),
        "原接触丢失或新增根件未落在指定承载叶内，落地或邻组不可替代",
    )
    return dict(support=point, root=root, assetHash=candidate[1].id, boxM=boxes[root])
