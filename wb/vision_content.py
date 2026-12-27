"""VisionContent-3. Anonymous WIR-C2 instance readings. Building ENU m, HFOV degrees."""

from copy import deepcopy
from dataclasses import dataclass

import numpy as np

from . import access, portable, sample_review, vision_points, vision_presence
from . import content_evidence as evidence
from .common import Invalid, canonical, digest, require
from .model import InvalidModelReply

VERSION = "VisionContent-3"
MIN_PX = 13  # Same lower bound as SampleReview-2, never a recognition score.
ANGLE = """独立查看当前站位图。选一个 available 中的近景以分辨轮廓、间隙与承托。若有 partPx，各列从1起对应同一批实物，station 是固定主图，其他为各近景实测可见像素。优先查看站位看不清的部位。交 {"view":"镜头键","reason":"待核实的具体形态"}。"""
READ = """独立观察第一张站位和第二张近景。只辨认表中编号指向的实物，不用旁物或数量推断名称、用途或连接。parts 每行是件号、两图可见像素、两图各自的件内参考点，null 为不可见。像素坐标左上原点，向右向下。不同件不一定属于同一物件。
交 {"observed":"最像什么及可见结构","unknown":"不明确处","features":[{"kind":"outline","ids":[1],"view":1,"xy":[x,y],"state":"seen","reason":"实际外形"}]}。features 最多8条，逐条分开写本体外轮廓 outline、可见表面 surface、圆柱轮廓 round、两件之间露出下方承托面的间隙 gap、直接落在承托面 support。gap 填同一物件两个件号，seen 的 xy 指向其间露底点，missing 仅指贴合处、xy 指向首件；其余填一个件号，xy 指向该件，可用参考点。view 为1或2。state 为 seen、unclear 或 missing；遮挡、过小、不能定位写 unclear 且 xy 可空。missing 仅指确定没有的结构，不能从不可见推定。upper 每行是上层件编号和实测接触的下层件号，不可算作直接承托件。未知点可填 ids=[]、state=unclear 并提供 xy。描述颜色时附该点目测 rgb 三个0至255整数，不确定可省略。无需回传 upper。
supportPx 是承托实体的可见像素，topPx 和 supportPoints 是其上表面的可见像素和参考点。若看清承托面，可写 kind=carrier、ids=[]、state=seen、xy 指向它。若判断此面无直接接触件，可另写 kind=target、ids=[]、state=missing 并给承托面点。空表只可写这两类或留空，勿用周围物件代答。zero 按两图列出全景不可见件，每行是件号、单件画内像素、其中被其他实体覆盖像素、是否触框。判断编号件在该图画内完全被遮，可写 kind=target、ids=[件号]、state=occluded、xy=null。零像素不能证明不存在，仍有疑问就保留 unknown。"""
BLIND = (
    READ
    + """
完成本次观察后再自主决定是否申请一次补看。结合遮挡、表意冲突和未覆盖件，另交 relook 字段。无需补看交 {"stop":"理由"}。确有疑义交 {"view":1,"id":件号,"xy":[x,y],"reason":"具体要核实的关系"}，view 是本次图号。该处无编号时 id 填0并给点，某件不可见时引用其件号、xy 填null。不得用邻物或臆造的件号，空表只能停止。"""
)
CHOOSE = """你已请求核实 target 指向的匿名实物。按当前两图和 geometry 选择一次不同方向，或停止。原图内参考点为 points，所指原始点和图号见 source。geometry 每行是该件全景可见像素、单件画内像素和单件投影是否触及画框边缘。单件画内像素为0时无法据此推断部件缺失。ccw、opposite、cw 是从近景绕目标水平旋转+90、180、-90度。像素多不能证明能辨清。只交 {"view":"available中的一个键","reason":"选角依据"} 或 {"stop":"拒绝补看的理由"}。"""
RECHECK = (
    READ
    + """ 本次是唯一补看。只复核 target 及相关结构，最多三条特征。若仍不能辨认，保留疑点。不可再次申请。"""
)


def bind(built, proof, paths):
    """Resolve the ordered leaves against the measured WIR and this exact asset."""
    c, asset = built[:2]
    point = proof["support"]
    group = point.rpartition("/")[0]
    require(
        asset.id == proof["assetHash"]
        and digest(canonical(c.cells)) == proof["cellsHash"],
        "观察实例与实测资产不一致",
    )
    boxes = access.geometry(c, asset)
    direct = evidence.contacts(boxes, point)
    require(set(direct) == set(proof["touch"]), "承载接触记录已变化")
    if not paths:
        require(not proof.get("paths"), "缺少样件路径")
        return [p for p in direct if p.rpartition("/")[0] == group], boxes
    kit = next(
        (
            r.get("portableKit")
            for r in c.subdivision["level1"]
            if r["id"] == group.rpartition("/")[0]
        ),
        None,
    )
    require(
        kit
        and paths == proof.get("paths") == kit["sourcePaths"]
        and any(
            place["support"] == point and leaves == paths
            for _, place, leaves in portable.addresses(kit)
        )
        and paths[0] in direct
        and proof.get("parts")
        == evidence.measured_parts(built, kit, paths, kit["placements"][0], boxes),
        "件号与承托实例不符",
    )
    return paths, boxes


def alternatives(near, boxes):
    """Rotate the diagnostic eye about the same aim. Never move the station."""
    eye, aim, fov = near
    x, y = eye[0] - aim[0], eye[1] - aim[1]
    result = {}
    for name, dx, dy in (("ccw", -y, x), ("opposite", -x, -y), ("cw", y, -x)):
        pos = [aim[0] + dx, aim[1] + dy, eye[2]]
        if not any(
            all(b[i] < pos[i] < b[i + 3] for i in range(3)) for b in boxes.values()
        ):
            result[name] = [pos, aim, fov]
    return result


def supplement(
    run,
    built,
    point,
    leaves,
    boxes,
    views,
    images,
    masks,
    *,
    focus=None,
    samples=None,
    primary=None,
):
    """Only a bound request may open the menu. A repeated projection is not a new view."""
    near = next(k for k in views if k != "station")
    if not focus or focus["status"] != "requested":
        return near, dict(unavailable="未申请有效补看")
    target = focus["target"]
    shots = alternatives(views[near]["cameraMdeg"], boxes)
    if not shots:
        return near, dict(
            status="unavailable", unavailable="没有可用眼点", candidates={}
        )
    extra, photos, ids = evidence.project(built, point, shots, leaves, samples=samples)
    all_views = views | extra
    geometry = {
        k: vision_points.coverage(
            m, target, leaves[target - 1], samples[k], all_views[k]["cameraMdeg"]
        )
        for k, m in (masks | ids).items()
    }
    used = {v["hash"] for v in views.values()}
    options = []
    for k, v in extra.items():
        v["partPx"] = v["partPx"][:primary]
        if geometry[k][0] and v["hash"] not in used:
            options.append(k)
            used.add(v["hash"])
    receipt = dict(
        candidates=extra, geometry=geometry, available=options, target=target
    )
    if not options:
        return near, dict(
            receipt, status="unavailable", unavailable="没有拍到所指件的新图"
        )
    try:
        choice = run.ask(
            "Q",
            "assess",
            CHOOSE,
            dict(
                target=target,
                points=[anchor(masks[k], target) for k in ("station", near)],
                source={k: focus[k] for k in ("view", "xy") if k in focus},
                geometry=geometry,
                available=options,
            ),
            images=[images["station"], images[near]],
        )
    except InvalidModelReply:
        choice = None
    if (
        isinstance(choice, dict)
        and set(choice) == {"stop"}
        and isinstance(choice["stop"], str)
        and choice["stop"].strip()
    ):
        return near, dict(
            receipt, status="declined", choice=dict(stop=choice["stop"][:180])
        )
    name = choice.get("view") if isinstance(choice, dict) else None
    if not (
        name in options
        and set(choice) == {"view", "reason"}
        and isinstance(choice["reason"], str)
        and 0 < len(choice["reason"].strip()) <= 400
    ):
        if isinstance(name, str):
            receipt["rejectedView"] = name[:40]
        return near, dict(
            receipt, status="invalid", unavailable="选角无效，保留固定近景"
        )
    images[name], masks[name] = photos[name], ids[name]
    return name, dict(receipt, choice=choice, status="selected")


def anchor(mask, number):
    """Return a real fragment near the centroid, including for nonconvex silhouettes."""
    y, x = np.where(mask == number)
    if not x.size:
        return None
    k = np.argmin((x - x.mean()) ** 2 + (y - y.mean()) ** 2)
    return [int(x[k]), int(y[k])]


def open_gap(mask, x, y, ids):
    """An uninterrupted scan through visible support between these two exact IDs."""
    if mask[y, x] != 0:
        return False
    for line, pos in ((mask[y], x), (mask[:, x], y)):
        left, right = line[:pos], line[pos + 1 :]
        a, b = left[left != 0], right[right != 0]
        if a.size and b.size and {a[-1], b[0]} == set(ids):
            return True
    return False


def adjoining(mask, number, *, support=False):
    """Four-neighbour boundary with the carrier or the outside of the target."""
    for a in (mask, mask.T):
        other = (a == 0) if support else (a <= 0)
        if np.any(((a[1:] == number) & other[:-1]) | ((a[:-1] == number) & other[1:])):
            return True
    return False


def verify(
    row, pair, pixels, proof, leaves, boxes, *, samples=None, presence=None, tops=None
):
    """Keep model claims separate from what the scoped masks and solids corroborate."""
    if not isinstance(row, dict):
        return None
    ids, view, kind = (row.get(k) for k in ("ids", "view", "kind"))
    state, xy, reason = (row.get(k) for k in ("state", "xy", "reason"))
    if not (
        type(view) is int
        and view in (1, 2)
        and isinstance(ids, list)
        and all(type(i) is int and 1 <= i <= len(leaves) for i in ids)
        and len(set(ids)) == len(ids)
        and isinstance(reason, str)
        and 0 < len(reason.strip()) <= 180
    ):
        return None
    special = kind in ("carrier", "target")
    if special:
        if presence is None or not (
            (kind == "carrier" and not ids and state == "seen")
            or (kind == "target" and not ids and state == "missing")
            or (
                kind == "target"
                and len(ids) == 1
                and state == "occluded"
                and xy is None
            )
        ):
            return None
    elif not (
        kind in ("outline", "surface", "round", "support", "gap")
        and state in ("seen", "unclear", "missing")
        and (
            len(ids) == (2 if kind == "gap" else 1) or (not ids and state == "unclear")
        )
    ):
        return None
    mask = pair[view - 1]
    counts = [pixels[i - 1] for i in ids]
    result = dict(
        kind=kind,
        ids=ids,
        view=view,
        partPx=counts,
        claim=state,
        reason=reason,
        state="unclear",
    )
    result.update(
        vision_points.locate(mask, xy, samples[view - 1] if samples else None)
    )
    if "hit" not in result and state != "occluded":
        return dict(result, basis="无有效图内点")
    if tops is not None:
        vision_presence.mark_top(result, tops)
    rgb = row.get("rgb")
    if (
        "rgb" in result
        and isinstance(rgb, list)
        and len(rgb) == 3
        and all(type(c) is int and 0 <= c <= 255 for c in rgb)
    ):
        result["claimRGB"] = rgb
        if max(abs(a - b) for a, b in zip(rgb, result["rgb"])) > 64:
            result["conflict"] = "rgb"
    if special:
        return vision_presence.classify(result, presence)
    if not ids:
        return dict(result, basis="未指定件号，保留点位实测")
    x, y = xy
    i = ids[0]
    if not (kind == "gap" and state == "seen") and result["hit"] != i:
        return dict(result, conflict="id", basis="点位未命中该件")
    if "conflict" in result:
        return dict(result, basis="目测色与点位实测差异较大")
    if state == "unclear" or any(p[view - 1] < MIN_PX for p in counts):
        return dict(result, basis="未辨清或该图有效像素不足")
    parts = proof.get("parts", [])
    if kind == "surface" and state == "seen":
        return dict(result, state=state, basis="命中可见表面，不证明形成外轮廓")
    if kind == "outline":
        if state == "seen":
            if adjoining(mask, i):
                return dict(
                    result, state=state, basis="点命中且有外缘，具体形状由Q判断"
                )
            return dict(result, basis="表面可见，未形成外缘")
    elif kind == "round" and parts:
        profile = parts[i - 1]["profile"]
        if (
            state == "seen" and profile.startswith("cylinder-") and adjoining(mask, i)
        ) or (state == "missing" and profile == "block"):
            return dict(result, state=state, basis=profile)
    elif kind == "support":
        direct = leaves[i - 1] in proof["touch"]
        if direct and state == "seen" and adjoining(mask, i, support=True):
            return dict(result, state=state, basis="底面接触且投影与承托面相邻")
        if not direct and state == "missing":
            return dict(result, state=state, basis="该件没有直接落在承托面")
    elif kind == "gap" and parts:
        j = ids[1]
        if state == "missing" and (
            parts[i - 1]["parent"] == j or parts[j - 1]["parent"] == i
        ):
            return dict(result, state=state, basis="仅贴装接合处无间隙")
        a, b = (boxes[leaves[n - 1]] for n in ids)
        separation = max(max(a[k], b[k]) - min(a[k + 3], b[k + 3]) for k in range(3))
        if state == "seen" and separation > 2e-5 and open_gap(mask, x, y, ids):
            return dict(
                result,
                state=state,
                basis="两件包围盒分离且其间露底",
                separationM=round(separation, 5),
            )
    return dict(result, basis="该结构缺少同件实测支持")


def shared(views):
    """Only report IDs individually resolvable in every specified view."""
    if not views or any(v["supportPx"] < MIN_PX for v in views):
        return []
    return [
        i
        for i, counts in enumerate(zip(*(v["partPx"] for v in views)), 1)
        if min(counts) >= MIN_PX
    ]


@dataclass
class Observation:
    """Both readings share this instance and the original unmodified controls."""

    proof: dict
    paths: list
    parents: dict
    boxes: dict
    images: dict
    masks: dict
    samples: dict

    def read(self, run, task, key, views, name, *, target=None):
        """An independent pair, without previous judgments, source labels or the requested design."""
        order = ["station", name]
        primary = len(self.paths) - len(self.parents)
        pair = [self.masks[k] for k in order]
        chosen = [views[k] for k in order]
        points = [self.samples[k] for k in order]
        tops = [
            vision_presence.top_mask(m, self.proof["support"], sample, v["cameraMdeg"])
            for m, sample, v in zip(pair, points, chosen)
        ]
        pixels = [list(p) for p in zip(*(v["partPx"] for v in chosen))]
        pixels.extend([[int((m == i).sum()) for m in pair] for i in self.parents])
        parts = [
            [i, counts, [anchor(m, i) for m in pair]]
            for i, counts in enumerate(pixels, 1)
        ]
        context = dict(
            parts=parts,
            upper=[[i, ns] for i, ns in self.parents.items()],
            sizePx=list(pair[0].shape[::-1]),
            supportPx=[v["supportPx"] for v in chosen],
            topPx=[int(m.sum()) for m in tops],
            supportPoints=[anchor(m, True) for m in tops],
            zero=[
                vision_presence.zero_parts(m, self.paths, sample, v["cameraMdeg"])
                for m, sample, v in zip(pair, points, chosen)
            ],
        )
        if target is not None:
            context["target"] = target
        reply = run.ask(
            "Q",
            "assess",
            BLIND if target is None else RECHECK,
            context,
            images=[self.images[k] for k in order],
        )
        legacy = isinstance(reply, dict) and set(reply) == {"observed", "unknown"}
        raw = reply.get("features") if isinstance(reply, dict) else None
        request = reply.get("relook") if isinstance(reply, dict) else None
        presence = dict(
            scope=vision_presence.scope(self.paths, self.proof["touch"]),
            **{k: context[k] for k in ("supportPx", "topPx", "supportPoints", "zero")},
        )
        if isinstance(reply, dict):
            reply = {k: v for k, v in reply.items() if k not in ("features", "relook")}
            if "upper" in reply:
                same = canonical(reply["upper"]) == canonical(context["upper"])
                presence["upperEcho"] = "matched" if same else "conflict"
                if same:
                    del reply["upper"]
        if target is not None and not (
            isinstance(reply, dict)
            and set(reply) == {"observed", "unknown"}
            and all(
                isinstance(v, str) and 0 < len(v.strip()) <= 500 for v in reply.values()
            )
        ):
            raise InvalidModelReply("补看格式无效")
        blind = sample_review.parse_blind(run, task, reply, "content-" + key)
        rows = raw if isinstance(raw, list) else []
        features = []
        rejected = []
        limit = 8 if target is None else 3
        for index, row in enumerate(rows[:limit], 1):
            check = verify(
                row,
                pair,
                pixels,
                self.proof,
                self.paths,
                self.boxes,
                samples=points,
                presence=presence,
                tops=tops,
            )
            if check:
                features.append(check)
            else:
                rejected.append(
                    vision_presence.rejected(index, row, pair, points, len(self.paths))
                )
                vision_presence.mark_top(rejected[-1], tops)
        vision_presence.summarize(presence, features, rejected, len(self.paths))
        if len(rows) > limit:
            presence["overLimit"] = len(rows) - limit
        report = dict(
            pair=order,
            presence=presence,
            partPx=pixels[:primary],
            pairCommon=shared(chosen),
            features=features,
            discarded=len(rows) - len(features),
            structured=isinstance(raw, list),
            legacy=legacy,
        )
        if rejected:
            report["rejectedPoints"] = rejected
        if self.parents:
            report["upper"] = [
                dict(
                    id=i,
                    on=ns,
                    partPx=pixels[i - 1],
                    leaf=self.paths[i - 1].rsplit("/", 1)[-1],
                )
                for i, ns in self.parents.items()
            ]
        return blind, report, request


def record_geometry(run, task, key, built, proof, shots, paths, *, log):
    """ContentTrial-1 hook. The two controls are immutable even after a useful relook."""
    require(not getattr(run, "approved_changes", None), "修改上下文不允许匿名观察")
    require(len(shots) == 2 and "station" in shots, "需要固定站位和近景")
    require(
        list(shots["station"][0][:2]) == list(proof["route"]["standingM"])
        and all(shot[1] == shots["station"][1] for shot in shots.values()),
        "站位或目标中心与实测不一致",
    )
    point = proof["support"]
    leaves, boxes = bind(built, proof, paths)
    primary = len(leaves)
    observed, parents = leaves, {}
    if not paths:
        proof["contactPaths"] = leaves
        observed, parents = vision_points.stacked(boxes, point, leaves)
    samples = {}
    views, images, masks = evidence.project(
        built, point, shots, observed, samples=samples
    )
    for view in views.values():
        view["partPx"] = view["partPx"][:primary]
    proof["views"] = views
    if hasattr(run, "capture"):
        run.capture(f"content-{task.id}-{key}", images.copy())
    failures = vision_presence.veto(views, masks, paths, samples) if paths else {}
    proof.pop("visibilityVeto", None)
    if failures:
        proof["visibilityVeto"] = dict(version=VERSION, views=failures)
    log(run, task, "measured", key=key, proof=deepcopy(proof))
    if failures:
        reason = "；".join(
            f"{name} 承托实体不可见={r['carrierHidden']}，画内被遮件号={r['occluded']}，未决件号={r['unresolved']}"
            for name, r in failures.items()
        )
        raise Invalid("站位或近景未同时看见支承与样件，零像素不证明缺件。" + reason)
    near = next(k for k in shots if k != "station")
    scene = Observation(proof, observed, parents, boxes, images, masks, samples)
    blind, report, request = scene.read(run, task, key, views, near)
    report.update(
        version=VERSION,
        controlCommon=shared(list(views.values())),
        weakAtStation=[
            i for i, n in enumerate(views["station"]["partPx"], 1) if n < MIN_PX
        ],
        direct=[i for i, p in enumerate(leaves, 1) if p in proof["touch"]],
    )
    focus = vision_points.focus(request, report["pair"], masks, samples, len(observed))
    if not observed:
        # The model receipt retains its raw text. Do not forward an unbound positive claim.
        blind = dict(
            observed="没有绑定到所选承托面的目标件。", unknown=blind["unknown"]
        )
        report["empty"] = True
    selection = {}
    follow = dict(focus=focus, status=focus["status"] if observed else "empty")
    if follow["status"] == "requested":
        log(
            run,
            task,
            "vision_request",
            key=key,
            assetHash=proof["assetHash"],
            cellsHash=proof["cellsHash"],
            support=point,
            paths=observed,
            blind=blind,
            vision=deepcopy(report),
            focus=focus,
        )
        name, selection = supplement(
            run,
            built,
            point,
            observed,
            boxes,
            views,
            images,
            masks,
            focus=focus,
            samples=samples,
            primary=primary,
        )
        follow.update(status=selection["status"])
        for field in ("geometry", "choice", "unavailable", "rejectedView"):
            if field in selection:
                follow[field] = selection[field]
        if name != near:
            if hasattr(run, "capture"):
                run.capture(f"content-{task.id}-{key}-extra", {name: images[name]})
            extra = selection["candidates"][name]
            follow.update(hash=extra["hash"], view=name)
            try:
                fresh, detail, again = scene.read(
                    run,
                    task,
                    key,
                    views | {name: extra},
                    name,
                    target=focus["target"],
                )
            except InvalidModelReply:
                follow.update(status="unreadable")
            else:
                follow.update(
                    status="observed",
                    blind=fresh,
                    vision=detail,
                    repeatRejected=again is not None,
                    targetFeatureBound=any(
                        f["view"] == 2
                        and focus["target"] in f["ids"]
                        and f["state"] in ("seen", "missing")
                        for f in detail["features"]
                    ),
                )
    report["relook"] = follow
    proof.update(blind=blind, vision=report, visionSelection=selection)
    log(
        run,
        task,
        "observed",
        key=key,
        blind=blind,
        vision=report,
        selection=selection,
        assetHash=proof["assetHash"],
        cellsHash=proof["cellsHash"],
        support=point,
        paths=leaves,
        upperPaths=observed[primary:],
    )
    return proof


def describe(proof):
    """Optional addition to content_trials.describe. No other draft or prompt enters Q."""
    if "vision" not in proof:
        return {}
    extra = {}
    if proof["vision"].get("empty"):
        extra["visionScope"] = "没有绑定目标件，原始描述仅为背景，不得用作物件证据。"
    return dict(
        **extra,
        vision=dict(
            proof["vision"],
            eligible=eligible(proof),
            guide="件号从1起，upper为上层件，on指下方接触件，direct仅直接接触台面。partPx为站位与近景，relook单列，geometry为所指件的全景可见像素、单独画内像素、是否触边，不能替代原图。xy原点左上，hit实测件号，0承托面、-1邻物或背景。rgb为点位实测，冲突看conflict。topPx和onTop只认承托实体上表面。presence.scope仅说明绑定或接触，noDirectContact仅该承托面无实测直接接触件。zero按两图列全景零像素件的件号、单独画内像素、覆盖像素、触框。occluded限画内投影。unresolvedIds是尚无已核实特征的件号。rejectedPoints仅供查错。以state和basis为准，Q描述须独立核对，eligible仅可送审。",
        ),
    )


def receipt(proof):
    """Optional downstream C/E handoff. Never include this identified record in Q input."""
    if "vision" not in proof and "visibilityVeto" not in proof:
        return {}
    source = dict(
        assetHash=proof["assetHash"],
        cellsHash=proof["cellsHash"],
        support=proof["support"],
        touch=proof["touch"],
        paths=proof.get("paths") or proof.get("contactPaths", []),
        imageHashes={k: v["hash"] for k, v in proof["views"].items()},
    )
    if "visibilityVeto" in proof:
        return dict(source, visibilityVeto=proof["visibilityVeto"], eligible=False)
    return dict(source, blind=proof["blind"], **describe(proof))


def eligible(proof):
    """Additional retention veto, never an acceptance or a reason to skip F."""
    if "visibilityVeto" in proof:
        return False
    report = proof.get("vision")
    if not report:
        return True
    common = set(report["controlCommon"]).intersection(report["pairCommon"])
    if not report["structured"]:
        return report["legacy"] and bool(common.intersection(report["direct"]))
    return any(
        row["state"] == "seen"
        and row["kind"] in ("outline", "round")
        and row["ids"][0] in common
        for row in report["features"]
    )
