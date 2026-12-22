"""Offline regressions. Synthetic decisions exercise the real scheduler, mesh reader and storage."""

import shutil
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from wb.common import Invalid, canonical, decode, digest
from wb.creation import PLAN, CreationFlow, templates
from wb.export import GlbExporter, signature, verify
from wb.geometry import DEFAULT_RING, Asset, basic, check_input, measurements
from wb.library import Library, WebSearch
from wb.model import ModelClient, safe_text
from wb.project import Project, content_hash
from wb.scene import Conflict, SceneCheck, matrix, project, table, trs, world
from wb.tasks import Scheduler

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def lab(tmp_path):
    return Project(shutil.copytree(ROOT / "examples/lab", tmp_path / "local"))


class Replay:
    ready = True
    model = "offline"
    plan = PLAN

    def request(self, role, action, guide, c, r):
        if role == "A":
            if "target" in c:
                p = deepcopy(c["current"])
                p["parameters"]["ring_radius_m"] = 0.40
                return p
            return deepcopy(self.plan)
        if role == "B":
            return dict(groundM=0, extent=c["size"][:2])
        if action == "draft_skill":
            return dict(tool="hanging_ring", citations=c["features"])
        if role == "C":
            return dict(floor="oak", wall="linen")
        if role == "D":
            return dict(
                positions={i: s["pos"] for i, s in templates(c["plan"]).items()}
            )
        if role == "F":
            return {"pass": True, "issues": []}
        if action == "delegate":
            return dict(groups=list(c["groups"]))
        if "after" in c:
            return dict(
                object_id=c["target"],
                tool=c["after"]["tool"],
                parameters=c["after"]["parameters"],
            )
        if role == "E" and "required" in c:
            return dict(tool="hanging_ring", parameters=c["required"])
        return dict(tools={k: v["tool"] for k, v in c["objects"].items()})


class Sample:
    def __init__(self, lab):
        self.assets = lab.value.assets
        self.calls = 0

    def build(self, tool, params, active):
        self.calls += 1
        a = next(
            a for a in self.assets.values() if a.tool == tool and a.parameters == params
        )
        return a, measurements(a.mesh, tool, params)


def test_full_replay(lab, tmp_path):
    p = Project(tmp_path / "new", True)
    lib = Library(p)
    lib.source("test", "黄铜环形吊灯", True)
    builder = Sample(lab)

    def create():
        return CreationFlow(p, lib, Replay(), builder)

    flow = create()
    cid = flow.execute("研究室")
    assert (
        len(flow.run.tasks) == 5 and max(t.depth for t in flow.run.tasks.values()) == 2
    )
    assert builder.calls == 2 and p.doc["revision"] == 0
    assert p.candidate.evidence["mounts"] == ["lamp_01", "lamp_02", "lamp_03"]
    p.reject(cid)
    assert lib.data["skills"] and not p.value
    base = p.base
    cid = create().execute("研究室")
    p.accept(cid, base)
    assert p.accept(cid, base)["revision"] == 1
    assert builder.calls == 3
    old = table(p.value.data["objects"])
    refs = [old["lamp_0" + str(i)]["assetRef"] for i in range(1, 4)]
    assert len(set(refs)) == 1
    export = GlbExporter()
    first = export.write(p, tmp_path / "a.glb")
    cid = create().execute("单灯", "lamp_01")
    assert p.candidate.changes == ["lamp_01"]
    assert export.write(p, tmp_path / "b.glb")["sha256"] == first["sha256"]
    p.accept(cid, p.base)
    offline = Project(p.file.root)
    current = table(offline.value.data["objects"])
    assert current["lamp_01"]["assetRef"] != refs[0]
    assert all(v == current[k] for k, v in old.items() if k != "lamp_01")
    assert len(lib.data["skills"]["brass_ring@1"]["verified"]) == 2
    assert export.write(offline, tmp_path / "c.glb")["sha256"] != first["sha256"]


def test_loading(lab):
    o = table(lab.value.data["objects"])
    ref = o["lamp_02"]["assetRef"]
    path = lab.file.root / ("assets/" + ref + ".json")
    data = path.read_bytes()
    path.write_bytes(data[:-1] + b"0")
    with pytest.raises(Invalid, match="lamp_02"):
        Project(lab.file.root)
    assert lab.doc["revision"] == 2
    assert lab.file.path.exists()


def test_canonical(lab):
    d = deepcopy(lab.doc)
    d["scene"]["objects"].reverse()
    assert content_hash(d) == lab.base["contentHash"]
    d["scene"]["materials"][0]["baseColor"].reverse()
    assert content_hash(d) != lab.base["contentHash"]


@pytest.mark.parametrize("raw", ['{"a":1,"a":2}', "NaN", "Infinity", "1e999"])
def test_strict_json(raw):
    with pytest.raises(Invalid):
        decode(raw)


def test_late_and_limits():
    r = Scheduler(Replay(), {})
    a = r.delegate(None, "a", list("abcdefghijk"), "v1")
    b = r.delegate(a, "b", list("abcd"), "v1")
    with pytest.raises(Invalid):
        r.delegate(a, "repeat", ["a"], "v1")
    c = r.delegate(b, "c", ["a", "b"], "v1")
    with pytest.raises(Invalid):
        r.delegate(c, "d", ["a"], "v1")
    with pytest.raises(Invalid):
        r.deliver(c, c.brief(), {"a": 1, "b": 2, "hook": 3}, "msg")
    old = c.brief()
    c.layout = "v2"
    with pytest.raises(Invalid):
        r.deliver(c, old, {"a": 1, "b": 2}, "msg")
    c.layout = "v1"
    for _ in range(2):
        r.deliver(c, old, {"a": 1, "b": 2}, "msg")
    with pytest.raises(Invalid):
        r.deliver(c, old, {"a": 1, "b": 9}, "msg")
    for k in "efghi":
        r.delegate(a, k, [k], "v1")
    with pytest.raises(Invalid):
        r.delegate(a, "j", ["j"], "v1")
    r.cancel()
    with pytest.raises(Invalid):
        r.deliver(b, b.brief(), {"c": 1, "d": 2}, "late")


def test_concurrent_calls_continue_past_twenty():
    r = Scheduler(Replay(), {})

    def request():
        return r.ask("F", "check", "", {})

    with ThreadPoolExecutor(5) as pool:
        replies = list(pool.map(lambda _: request(), range(24)))
    assert len(replies) == len(r.calls) == 24
    assert len({call["action_id"] for call in r.calls}) == 24
    r.cancel()
    with pytest.raises(Invalid):
        request()
    assert len(r.calls) == 24


def changed(lab):
    value = deepcopy(lab.value)
    table(value.data["objects"])["desk_01"]["transform"]["translationM"][0] -= 0.15
    return value


@pytest.mark.parametrize("key", ["styles", "materials", "recipes", "objects"])
def test_scope(lab, key):
    v = changed(lab)
    v.data[key][0]["other"] = True
    with pytest.raises(Invalid):
        v.diff(lab.value.data, "desk_01")


def test_atomic(lab, monkeypatch):
    base = lab.base
    cid = lab.offer(base, changed(lab), "desk_01")
    with monkeypatch.context() as mp:
        mp.setattr(shutil, "disk_usage", lambda path: SimpleNamespace(free=0))
        with pytest.raises(Invalid):
            lab.accept(cid, base)
    assert Project(lab.file.root).base == base
    with monkeypatch.context() as mp:

        def fail(*args):
            raise PermissionError("disk")

        mp.setattr("os.replace", fail)
        with pytest.raises(PermissionError):
            lab.accept(cid, base)
    other = Project(lab.file.root)
    assert other.base == base
    oid = other.offer(base, changed(other), "desk_01")
    other.accept(oid, base)
    with pytest.raises(Invalid):
        lab.accept(cid, base)


def test_ambiguous_success(lab, monkeypatch):
    base = lab.base
    cid = lab.offer(base, changed(lab), "desk_01")
    write = lab.file.write

    def lost(*args):
        write(*args)
        raise OSError("no response")

    monkeypatch.setattr(lab.file, "write", lost)
    with pytest.raises(OSError):
        lab.accept(cid, base)
    assert lab.accept(cid, base)["revision"] == base["revision"] + 1


def test_projection_and_transform(lab):
    o = table(lab.value.data["objects"])
    o["lab"]["transform"] = dict(trs([10, 20, 2], 0.7), scale=[1.2, 1, 1.1])
    o["lights"]["transform"] = trs([0, 0, 0], 0.3)
    expected = (
        matrix(o["lab"]["transform"])
        @ matrix(o["lights"]["transform"])
        @ matrix(o["lamp_02"]["transform"])
    )
    assert np.allclose(world(lab.value.data)["lamp_02"], expected)
    snap = project(lab.value, lab.doc)
    lamp = next(o for o in snap["objects"] if o["objectId"] == "lamp_02")
    assert np.allclose(lamp["worldMatrix"], expected.flatten("F"))
    o["lights"]["parentId"] = "lamp_02"
    with pytest.raises(Invalid):
        world(lab.value.data)


def test_space(lab):
    objs = table(lab.value.data["objects"])
    objs["chair_01"]["transform"] = deepcopy(objs["chair_02"]["transform"])
    with pytest.raises(Conflict, match="COLLISION"):
        SceneCheck().run(lab.value)
    objs["chair_01"]["transform"] = trs([4, 2, 0])
    with pytest.raises(Conflict, match="CLEARANCE"):
        SceneCheck().run(lab.value)
    objs["ceiling"]["anchors"].clear()
    with pytest.raises(Invalid, match="挂点"):
        SceneCheck().run(lab.value)


def test_knowledge(tmp_path):
    lib = Library(Project(tmp_path / "p", True))
    w = WebSearch(lambda: False)
    assert lib.search("黄铜环灯", w)["missing"] and not w.started
    lib.source("ref.md", "黄铜环形吊灯\n\n黄铜环形吊灯")
    assert len(lib.search("黄铜环灯")["hits"]) == 1
    assert not lib.search("黄铜环灯", shared=True)["hits"]
    lib.source("ref.md", "黄铜环形吊灯", True)
    assert not lib.search("黄铜环形吊灯", WebSearch(lambda: True), True)["missing"]
    lib.source("ref.md")
    assert lib.search("黄铜环灯")["missing"]
    with pytest.raises(Invalid):
        WebSearch(lambda: True).read("https://127.0.0.1/")
    with pytest.raises(Invalid):
        safe_text("sk-" + "x" * 32)
    with pytest.raises(Invalid):
        check_input("hanging_ring", dict(DEFAULT_RING, script="x"))


def test_stop(tmp_path):
    pr = Project(tmp_path / "stopped", True)
    flow = CreationFlow(pr, Library(pr), Replay(), None)

    def late(plan):
        flow.cancel()
        return True

    flow.confirm = late
    with pytest.raises(Invalid):
        flow.execute("test")
    assert not pr.running and pr.candidate is None and len(flow.run.calls) == 1


def test_named(tmp_path):
    pr = Project(tmp_path / "assets", True)
    lib = Library(pr)
    params = dict(size=[1, 0.4, 2])
    a = Asset(basic("box", params), "box", params)
    item = lib.register("组件", a, ["oak"], "box")
    with pytest.raises(Invalid):
        basic("box", dict(size=[0, 0, 0]))
    assert lib.load_asset(item).id == a.id
    m = Replay()
    m.plan = dict(
        PLAN,
        lampCount=0,
        furniture=[
            dict(
                tool=item["id"], name="组件", count=2, size=params["size"], color="oak"
            )
        ],
    )
    CreationFlow(pr, lib, m, None).execute("test")
    assert sum(o["assetRef"] == a.id for o in pr.candidate.value.data["objects"]) == 2


def test_glb(lab, tmp_path):
    exp = GlbExporter()
    out = tmp_path / "test.glb"
    report = exp.write(lab, out)
    with pytest.raises(Invalid):
        exp.write(lab, out)
    with pytest.raises(Invalid):
        exp.write(lab, lab.file.root / "assets/x.glb")
    assert report["sha256"] == digest(out.read_bytes())
    out.write_bytes(out.read_bytes()[:-4] + bytes([255]) * 4)
    with pytest.raises(Invalid):
        verify(out, lab.doc, lab.value)
    assert exp.write(lab, out, signature(out))["sha256"] == report["sha256"]


def test_secret_and_bad_actions(monkeypatch):
    secret = "sk-" + "x" * 32

    class Fake:
        status = 401

        def __init__(self, host, timeout):
            assert host == "api.deepseek.com"

        def request(self, *args):
            pass

        def getresponse(self):
            return self

        def close(self):
            pass

        def read(self, n):
            return canonical(
                dict(
                    choices=[
                        dict(
                            finish_reason="stop",
                            message=dict(content='{"action":"build","arguments":{}}'),
                        )
                    ]
                )
            )

    monkeypatch.setattr("wb.model.credential", lambda ref: secret)
    monkeypatch.setattr("wb.model.http.client.HTTPSConnection", Fake)
    m = ModelClient()
    with pytest.raises(Invalid, match="鉴权") as e:
        m.probe()
    assert secret not in str(e.value)
    Fake.status = 200
    with pytest.raises(Invalid, match="未获授权"):
        m.probe()
    assert not m.ready


def test_review_retries_only_malformed_decisions(monkeypatch):
    from wb.study import review

    valid = {"pass": True, "issues": []}
    replies = iter(
        [
            {"pass": True},
            {"action": "check", "arguments": {"pass": True, "issues": "[]"}},
            valid,
            {"action": "check", "arguments": {"pass": False, "issues": ["尺寸错误"]}},
            {"action": "build", "arguments": valid},
            *[{"pass": 1, "issues": []}] * 3,
        ]
    )

    class Connection:
        status = 200

        def __init__(self, *args, **kwargs):
            pass

        def request(self, *args):
            pass

        def getresponse(self):
            return self

        def close(self):
            pass

        def read(self, n):
            return canonical(
                dict(
                    choices=[
                        dict(
                            finish_reason="stop",
                            message=dict(content=canonical(next(replies)).decode()),
                        )
                    ]
                )
            )

    monkeypatch.setattr("wb.model.credential", lambda ref: "offline-key")
    monkeypatch.setattr("wb.model.http.client.HTTPSConnection", Connection)
    client = ModelClient()
    client.ready = True
    run = Scheduler(client, {})
    ctx = dict(evidence={"spaces": []})
    assert review(run, ctx) == valid
    assert len(run.calls) == 3 and len({c["inputHash"] for c in run.calls}) == 1
    assert run.calls[-1]["replyFormat"] == "flat_review"
    assert [e["attempt"] for e in run.events if e["event"] == "review_retry"] == [2, 3]
    with pytest.raises(Invalid, match="尺寸错误"):
        review(run, ctx)
    with pytest.raises(Invalid, match="未获授权"):
        review(run, ctx)
    with pytest.raises(Invalid, match="格式异常"):
        review(run, ctx)
    assert len(run.calls) == 8


def test_cylinder():
    from wb.geometry import validate_mesh
    from wb.scene import solids

    mesh = basic("cylinder", dict(size=[0.7, 0.7, 1.3]))
    xyz = validate_mesh(mesh, 1)
    assert np.allclose(np.ptp(xyz, axis=0), [0.7, 0.7, 1.3])
    assert solids(mesh, xyz)[0].volume() == pytest.approx(
        0.35**2 * 1.3 * np.pi, rel=0.002
    )


def test_failed_trial_and_disabled_skill(tmp_path, lab):
    p = Project(tmp_path / "trial", True)
    lib = Library(p)
    lib.source("source", "黄铜环形吊灯", True)

    class Wrong(Replay):
        def request(self, role, action, guide, c, r):
            if role == "E" and "required" in c:
                return dict(
                    tool="hanging_ring",
                    parameters=dict(
                        DEFAULT_RING, ring_radius_m=0.4 if not c["previous"] else 0.3
                    ),
                )
            return super().request(role, action, guide, c, r)

    sample = Sample(lab)
    flow = CreationFlow(p, lib, Wrong(), sample)
    flow.execute("", study=DEFAULT_RING)
    assert sample.calls == 2 and "试样修正" in flow.run.used
    assert p.doc["revision"] == 0 and not p.candidate
    item = lib.data["skills"]["brass_ring@1"]
    item["enabled"] = False
    with pytest.raises(Invalid, match="停用"):
        CreationFlow(p, lib, Replay(), sample).execute("", study=DEFAULT_RING)
    assert sample.calls == 2


def test_named_lamps(lab, tmp_path):
    p = Project(tmp_path / "named", True)
    lib = Library(p)
    o = table(lab.value.data["objects"])["lamp_02"]
    lib.register("灯乙", lab.value.assets[o["assetRef"]], o["materialSlots"], o["kind"])
    r = CreationFlow(p, lib, Replay(), None)
    r.execute("灯乙")
    assert (
        sum(
            o["assetRef"] == table(lab.value.data["objects"])["lamp_02"]["assetRef"]
            for o in p.candidate.value.data["objects"]
        )
        == 3
    )
    assert not lib.data["skills"]


def test_role_and_failure(lab, tmp_path):
    with pytest.raises(Invalid):
        Scheduler(Replay(), {}).ask("F", "build", "", {})
    p = Project(tmp_path / "illegal", True)
    lib = Library(p)
    lib.source("source", "黄铜环形吊灯", True)

    class Script(Replay):
        def request(self, role, action, guide, c, r):
            if action == "build":
                return dict(tool="arbitrary", parameters={})
            return super().request(role, action, guide, c, r)

    sample = Sample(lab)
    with pytest.raises(Invalid):
        CreationFlow(p, lib, Script(), sample).execute("", study=DEFAULT_RING)
    assert sample.calls == 0 and not lib.data["skills"]


def test_ui_job(lab, tmp_path):
    import time

    from wb.app import Workbench

    app = Workbench(tmp_path / "workbench")
    app._open(lab.file.root)
    app._model = Replay()
    app._cfg["send"] = True

    def request(cmd, **a):
        result = app.dispatch(cmd, a)
        assert "error" not in result, result
        return result["data"]

    ident = request("start", target="lamp_02", text="0.40 m")
    for _ in range(200):
        s = request("status")
        if not s.get("running"):
            break
        if s["plan"]:
            request("confirm", id=ident, choiceId=s["plan"]["choiceId"])
        time.sleep(0.05)
    assert "result" in s, s
    candidate = request("state")
    assert candidate["candidate"]["changes"] == ["lamp_02"]
    assert request("state", candidate=False)["snap"]["candidateId"] is None
    request("reject", id=candidate["candidate"]["id"])
    assert app._project.base == lab.base
    skill = request("library")["skills"]["brass_ring@1"]
    snap = request("draft", skill=skill["id"], trial=next(iter(skill["verified"])))
    assert not snap["objects"][0]["selectable"]

def test_revision_token(tmp_path):
    from types import SimpleNamespace

    from wb.app import Workbench

    app = Workbench(tmp_path)
    app._job = SimpleNamespace(run=SimpleNamespace(id="job"))
    app._plan = dict(choiceId="current", draft={})
    for args in [{}, dict(choiceId="old")]:
        assert "error" in app.dispatch("confirm", dict(id="job", **args))
    args = dict(id="job", choiceId="current", revision=dict(draft={"name": "修订"}))
    assert "data" in app.dispatch("confirm", args)
    assert "error" in app.dispatch("confirm", args)
    assert app._answer == args["revision"]
