"""StoreyStudio-4. Room-local design, full building trials. ENU metres, HFOV degrees."""

from copy import deepcopy

from . import components, projection, room_evidence
from . import layout_trials as lt
from .assetlib_primary import checked, invoke
from .common import Invalid, canonical, digest, require, uid
from .model import InvalidReviewReply, review_arguments
from .urban.observer import png

VERSION = "StoreyStudio-4"
PLAN = """你是该楼层本室负责 E。依据用户原话、本室和楼层观察，自主设计两种有区别的实际摆法，比较任务面、门口视线、取用与主次空间。动作是经过单项预检的可选引用，不能假定组合可行。给 plans 数组两项，每项含 idea、actions，actions 为动作编号字符串数组。可联合多件。同件可组合互不重叠的轴向移动和转向，切勿重复指定同一轴或两个朝向。或给 free 数组，每项 [种类, 同类序号, 向东增量米, 向北增量米, 使用面]，使用面为 north/south/east/west/keep。原点西南，北向上。direction 是门侧。菜单包含旋转、平移及新朝向与靠边的组合。不要两稿都只挪一件的距离。结合原话中活动的取用、视线和流线，让每个方案有明确不同的空间关系，必须实建才能比较。可全部留空并说明不应动的具体理由。不可为了对比破坏原话。"""
LOOK = """独立观察本层实际试建。三张图依次为整层剖视、本室俯视、室内门边朝里平视，平面上北右东。关注设备朝向、活动关系、取用、动线和实物可辨度。只根据可见证据与实测，勿把建议当硬要求。仅返回 observation 字符串，指出优先改善的摆放问题和应保留的功能件。"""
REVIEW = """逐张同镜头比较。左为原稿，右为同一个试案。依次为整层剖视、本室俯视、门内平视。结合实测审查原话中的任务和邻组使用、门口遮挡和空间构图。仅输出 observation 字符串和 improved 布尔值，退步、仅微变或证据不清时为 false。"""
DECIDE = """你是本室 E。根据 Q 观察和几何复核自主选一项工具，返回 tool 和 reason，tool 直接取当前 tools 中的完整字符串。不要给房间号或家具名。若有实际可改善之处，可以返工一次再决定。revise_稿号 从对应稿开始改，保留未改的动作。redesign 从原稿重新摆。返工请附 actions 为单件动作键数组，也可附 free 为五项动作数组，每项 [种类, 同类序号, 东移米, 北移米, 使用面]。同一件各位移轴、转向各至多指定一次，数值均相对原始摆法。禁止提交已失败或未变方案。submit_稿号 送审该稿，keep 保留原位。"""


def rooms(c):
    return {r["id"]: r for rows in c.subdivision.values() for r in rows}


def cameras(room, z, size):
    a, b, d, e = room["boundsM"]
    x, y = (a + d) / 2, (b + e) / 2
    eye = e - 0.34 if room["northDoor"] else b + 0.34
    return {
        "level": ([0, 0, z + 8], [0, 0, z], None, max(size[0], size[1] / 0.6) * 1.03),
        "room": ([x, y, z + 8], [x, y, z], None, max(d - a, (e - b) / 0.6) * 1.05),
        "door": ([x, eye, z + 1.42], [x, y, z + 0.85], 92, None),
    }


def observe(c, key):
    room = rooms(c)[key]
    level = key.split("/")[0]
    xyz, dims, tris, colors = lt.envelopes(c)
    paths = c.index.paths
    z = max(
        v[2] + w[2] / 2
        for v, w, p in zip(xyz, dims, paths, strict=True)
        if p.startswith(level + "/slab")
    )
    cams = cameras(room, float(z), c.size)
    groups = {}
    for i, path in enumerate(paths):
        if path.startswith(level + "/") or (
            path.startswith("structure/")
            and xyz[i, 2] + dims[i, 2] / 2 > z - 0.1
            and xyz[i, 2] - dims[i, 2] / 2 < z + 3.0
        ):
            groups.setdefault("/".join(path.split("/")[:3]), []).append(i)
    images = []
    pixels = {}
    for name, (eye, aim, fov, span) in cams.items():
        meshes = []
        for path, ids in groups.items():
            selected = [
                i for i in ids if not span or xyz[i, 2] - dims[i, 2] / 2 < z + 2.05
            ]
            if selected:
                meshes.append(
                    (
                        dict(id=path),
                        tris[selected].reshape(-1, 3, 3),
                        colors[selected].reshape(-1, 3),
                    )
                )
        rgb, hits = projection.view(meshes, eye, aim, 512, fov, span)
        images.append(png(rgb))
        pixels[name] = {k: v for k, v in hits.items() if k.startswith(key + "/")}
    return images, dict(
        images=list(map(digest, images)),
        cameras=cams,
        pixels=pixels,
        stamp=digest(canonical(c.cells)),
    )


def inventory(room):
    kinds = lt.choices(room, minimum=1)
    menu = {}
    for kind in kinds:
        for ids, _, x, y, face in lt.freedom(room, kind):
            for n in ids:
                menu[f"{kind}{n}_{len(menu) + 1}"] = [kind, n, x, y, face]
    facts = {k: lt.brief(room, k) for k in kinds}
    # Probe the domain of a single actor at each cardinal orientation. Never
    # compose placements or rank combinations on behalf of the designer.
    for kind, rec in facts.items():
        w, h = rec["sizeM"]
        for n, x, y, face in rec["originalM"]:
            if n in rec["protectedIndices"]:
                continue
            for f in lt.FACES:
                dx, dy = rec["unitM"]
                if f in ("east", "west"):
                    dx, dy = dy, dx
                u, v = dx / 2 + 0.22, dy / 2 + 0.22
                # Physical boundary coordinates, door and other objects still apply.
                for a, b in [
                    (u, y),
                    (w - u, y),
                    (x, v),
                    (x, h - v),
                    (w / 2, h / 2),
                    (u, v),
                    (w - u, v),
                    (u, h - v),
                    (w - u, h - v),
                ]:
                    mx, my = round(a - x, 4), round(b - y, 4)
                    if abs(mx) + abs(my) < 0.35 and face == f:
                        continue
                    try:
                        lt.arrange(deepcopy(room), kind, [[[n], "shift", mx, my, f]])
                    except Invalid:
                        continue
                    menu[f"{kind}{n}_{len(menu) + 1}"] = [kind, n, mx, my, f]
                if len(menu) >= 110:
                    break
            if len(menu) >= 110:
                break
        if len(menu) >= 110:
            break
    return facts, menu


def decode(plan, menu):
    raw, free = plan.get("actions", []), plan.get("free", [])
    if isinstance(raw, dict):
        raw = list(raw.values())
    require(isinstance(raw, list) and isinstance(free, list), "动作须为数组")
    lines = []
    for row in raw:
        if isinstance(row, str):
            require(row in menu, "未知动作 " + row[:32])
            lines.append(menu[row])
        else:
            lines.append(row)
    return lines + free


def apply(c, key, menu, plan, compile_floor, parent=()):
    require(isinstance(plan, dict), "方案须为对象")
    draft = deepcopy(c.subdivision)
    r = next(row for row in draft[key.split("/")[0]] if row["id"] == key)
    choices = lt.choices(r, minimum=1)
    edits = {}
    for line in decode(plan, menu):
        require(isinstance(line, list) and len(line) == 5, "动作格式错误")
        k, n, x, y, f = line
        require(
            isinstance(k, str)
            and k in choices
            and type(n) is int
            and 1 <= n <= choices[k]
            and type(x) in (int, float)
            and type(y) in (int, float)
            and f in (*lt.FACES, "keep"),
            "核对本室目标、位移与操作面",
        )
        if (k, n) in edits:
            _, _, u, v, g = edits[k, n]
            require(
                not (x and u or y and v or f != "keep" and g != "keep"),
                f"{k}{n} 有重复的位移轴或朝向，请改为单个 free 动作",
            )
            line = [k, n, x or u, y or v, g if f == "keep" else f]
        edits[k, n] = line
    require(edits, "未选择修改")
    actions = {(line[0], line[1]): line for line in parent}
    actions.update(edits)
    moves = {}
    for k, n, x, y, f in actions.values():
        moves.setdefault(k, []).append([[n], "shift", x, y, f])
    for k, steps in moves.items():
        lt.arrange(r, k, steps)
    after = compile_floor(draft)
    changed = components.difference(c, after)
    require(
        changed and all(components.within(p, key) for p in changed),
        "无变化或邻区发生变化",
    )
    require(set(c.index.paths) == set(after.index.paths), "不得增删已建部件")
    return after, list(actions.values()), changed


def run_room(run, task, text, c, key, compile_floor):
    r = rooms(c)[key]
    options, menu = inventory(r)
    before, facts = observe(c, key)
    scope = dict(
        request=text,
        room=key,
        name=r["name"],
        primary=options,
        direction="north" if r["northDoor"] else "south",
        measured=facts,
    )
    q = run.ask("Q", "assess", LOOK, scope, images=before)
    scope.update(observation=q.get("observation"), actions=menu)
    run.log("storey_observe", task=task.id, **scope)
    if not options:
        from . import layout_targets

        lock = layout_targets.restriction(r)
        return c, dict(
            accepted=False,
            reason=lock or "本室各组受约束，仅观察与查库",
            anchors=r.get("anchors", []),
            relations=r.get("relations", []),
        )
    decision = invoke(run, task, PLAN, scope)
    plans = decision.get("plans")
    require(isinstance(plans, list) and len(plans) <= 2, "需要方案数组")
    drafts = {}
    notes = {}
    seen = {facts["stamp"]}

    def build(name, plan, parent=()):
        try:
            candidate, steps, changed = apply(c, key, menu, plan, compile_floor, parent)
            frames, current = observe(candidate, key)
            require(
                current["stamp"] not in seen and current["images"] != facts["images"],
                "重复或无可见变化",
            )
            seen.add(current["stamp"])
            panels = room_evidence.compare(before, frames)
            vote = run.ask(
                "Q",
                "assess",
                REVIEW,
                dict(
                    request=text, room=key, original=facts, actual=current, steps=steps
                ),
                images=panels,
            )
            notes[name] = dict(
                steps=steps,
                observation=vote.get("observation"),
                improved=vote.get("improved") is True and bool(vote.get("observation")),
                pixels=current["pixels"]["door"],
                stamp=current["stamp"],
            )
            drafts[name] = candidate
            run.log(
                "storey_trial",
                room=key,
                option=name,
                plan=plan,
                changed=changed,
                comparison=list(map(digest, panels)),
                actual=current,
                result=deepcopy(notes[name]),
            )
        except (Invalid, OSError) as exc:
            notes[name] = dict(problem=checked(run)(exc), plan=plan)
            run.log("storey_blocked", room=key, option=name, result=notes[name])

    for i, plan in enumerate(plans):
        build("AB"[i], plan)
    revisions = 0 if getattr(c, "landmark_facade", None) else 2
    for step in range(revisions + 1):
        tools = {"keep": ("keep", None)}
        if step < revisions:
            tools["redesign"] = ("edit", None)
        for k in drafts:
            if step < revisions:
                tools["revise_" + k] = ("edit", k)
            if notes[k].get("improved"):
                tools["submit_" + k] = ("submit", k)
        if len(tools) == 1:
            break
        response = invoke(
            run,
            task,
            DECIDE + (" 现在仅可 submit 或 keep。" if step == revisions else ""),
            dict(**scope, trials=notes, tools=list(tools)),
        )
        run.log("storey_decision", room=key, order=response)
        tool = response.get("tool")
        if not isinstance(tool, str):
            continue
        operation, name = tools.get(tool, (tool, response.get("id")))
        if operation == "keep":
            break
        if tool != "redesign" and (not isinstance(name, str) or name not in drafts):
            scope["correction"] = (
                "必须选 tools 的完整字符串。新方案用 redesign，不能用房间或家具名称。"
            )
            continue
        if operation == "edit" and step < revisions:
            if not response.get("actions") and not response.get("free"):
                # Separate the high-level decision from execution when only intent was given.
                details = invoke(
                    run,
                    task,
                    "按你刚才的返工理由落实移动。仅给 actions 数组，元素为 actions 表中编号字符串，每件只选一个编号，均相对原始摆法。也可用 free 数组，每项 [种类,同类序号,东移米,北移米,使用面]。若无法安全实现可放弃，返回空数组。",
                    dict(
                        **scope,
                        decision=response,
                        parentSteps=notes[name]["steps"] if name else [],
                    ),
                )
                response = dict(
                    response,
                    actions=details.get("actions", []),
                    free=details.get("free", []),
                )
                run.log("storey_execution", room=key, order=response)
            build("R" + str(step + 1), response, notes[name]["steps"] if name else [])
        elif operation == "submit" and notes[name].get("improved"):
            f = adjudicate(
                run,
                dict(
                    request=text,
                    room=key,
                    before=scope["observation"],
                    proposal=notes[name],
                    original=facts,
                ),
            )
            run.log("storey_review", room=key, option=name, decision=f)
            if f["pass"] and not f["issues"]:
                return drafts[name], dict(accepted=True, option=name, trial=notes[name])
            notes[name].update(improved=False, veto=f["issues"])
    return c, dict(accepted=False, built=len(drafts))


def focus_rooms(c, text):
    """Review different activities across floors before revisiting a similar bay."""
    all_rooms = rooms(c)
    if not getattr(c, "landmark_facade", None) or len(all_rooms) <= 4:
        return list(all_rooms)
    selected = []
    seen = set()
    for group in c.subdivision.values():
        possible = [
            r for r in group if not r.get("entrySlots") and r["fixture"] != "empty"
        ]
        if not possible:
            continue

        def priority(r, seen=seen):
            a, b, d, e = r["boundsM"]
            return (
                r["name"] in text,
                r["fixture"] not in seen,
                sum(r.get("quantities", [])),
                (d - a) * (e - b),
            )

        chosen = max(possible, key=priority)
        selected.append(chosen["id"])
        seen.add(chosen["fixture"])
    if len(selected) > 4:
        selected = [selected[round((len(selected) - 1) * i / 3)] for i in range(4)]
    return selected


def improve(run, parent, owner, text, c, compile_floor):
    targets = focus_rooms(c, text)
    if len(targets) < len(rooms(c)):
        run.log("landmark_room_review", total=len(rooms(c)), selected=targets)
    for i, key in enumerate(targets):
        run.check()
        task = run.part(parent, owner, "roomLayout" + str(i), "整室设计 " + key)
        try:
            c, result = run_room(run, task, text, c, key, compile_floor)
        except (Invalid, OSError) as exc:
            result = dict(accepted=False, reason=checked(run)(exc))
        run.log("storey_choice", room=key, task=task.id, result=result)
        run.deliver(task, task.brief(), {next(iter(task.scope)): result}, uid())
    return c


def adjudicate(run, evidence):
    for attempt in range(2):
        try:
            return review_arguments(
                run.ask(
                    "F",
                    "check",
                    "按原话比较本室实测与观察，只有实际空间改善且未损失使用功能时才通过，仅评摆放。只给 pass 布尔值和 issues 字符串数组。通过时 issues 为空数组。不得添加其他字段。",
                    evidence,
                ),
                {},
            )
        except InvalidReviewReply as exc:
            if attempt:
                raise
            evidence = dict(evidence, correction=str(exc) + "。保留裁决，仅修正格式。")
