"""LocalAssets-1. Offline tools in the ordinary active Scheduler."""

import pytest

from wb.assetlib_local import LocalAssets
from wb.common import Invalid, canonical

from .test_mas_assetlib_design import session
from .test_mas_assetlib_scene import scene


def setup(tmp_path):
    d = session(tmp_path)
    tasks = [
        d.run.delegate(d.task, "局部授权", {k}, d.task.layout)
        for k in ("first", "second")
    ]
    return d, [
        LocalAssets(
            d.run,
            t,
            target=k,
            catalog=d.catalog,
            size_m=[0.2, 0.6, 0.5],
            purpose="比较",
        )
        for t, k in zip(tasks, ("first", "second"))
    ]


def call(tools, name, **kw):
    return tools.call(dict(tool=name, reason="离线调用", **kw))


def lookup(t):
    key = call(t, "search", query="木质", max_size_m=[1, 1, 1])["hits"][0]["id"]
    result = call(t, "inspect", ids=[key])[key]
    assert result["limits"]["sizeDeltaM"] == pytest.approx([0, 0, -0.1])
    assert result["limits"]["quality"]["grade"] == "C"
    assert result["limits"]["uniformAxes"] == ["X", "Y", "Z"]
    return key


def select(t, key):
    t.call(dict(tool="decide", selected=key, reasons={key: "对照"}))


def use(t):
    call(t, "reuse")
    call(t, "observe")
    return t.handoff()


def test_active_child_survives_bind_revision_and_feedback(tmp_path):
    d, (a, b) = setup(tmp_path)
    old = set(d.run.tasks)
    key = lookup(a)
    select(a, key)
    receipt = use(a)
    assert a.output(receipt["token"])[0].mesh["externalRef"] == receipt["sourceRef"]
    assert "submit" not in a.context()["tools"]
    context = a.context()
    assert context["measurements"][key]["quality"]["usedSlots"] == [0]
    assert b"Ignore all" not in canonical(context)
    before = scene()
    a.bind(before)
    assert (
        a.context()["discovery"]["measured"] == [key] and a.context()["selected"] == key
    )
    with pytest.raises(Invalid):
        a.output(receipt["token"])
    site = call(a, "surfaces", host="desk", path="part1")["items"][0]["site"]
    report = call(a, "place", site=site, xy_m=[14, 4], yaw_rad=0)
    assert report["objectId"] == "first"
    packet = a.handoff()
    assert (
        packet["trialScene"] == report["scene"]
        and packet["decision"] == receipt["decision"]
    )
    assert a.trial(packet["token"]).diff(before.data, None) == ["first"]
    with pytest.raises(Invalid):
        b.output(packet["token"])
    a.feedback(packet["token"], "调整高度")
    assert a.context()["feedback"]["revision"] == packet["revision"]
    call(a, "revise", uniform={"axis": "Z", "target_m": 0.25})
    with pytest.raises(Invalid):
        a.feedback(packet["token"], "旧反馈")
    with pytest.raises(Invalid):
        a.handoff()
    call(a, "observe")
    revised = a.handoff()
    assert revised["trialScene"] is None and revised["sizeM"][2] == pytest.approx(0.25)
    assert set(d.run.tasks) == old and not d.run.calls
    assert all(t.state == "active" for t in d.run.tasks.values())


def test_independent_ids_and_denied_cross_owner(tmp_path):
    d, (a, b) = setup(tmp_path)
    ka = lookup(a)
    kb = lookup(b)
    assert ka != kb
    with pytest.raises(Invalid):
        call(b, "inspect", ids=[ka])
    with pytest.raises(Invalid):
        call(b, "recall", search_id=a.context()["discovery"]["recent"][0]["searchId"])
    with pytest.raises(Invalid):
        select(b, ka)
    with pytest.raises(Invalid):
        LocalAssets(d.run, d.task, target="first", catalog=d.catalog)
    select(a, ka)
    a.bind(scene())
    packet = use(a)
    b.bind(scene())
    select(b, kb)
    other = use(b)
    assert other["instance"] != packet["instance"]
    site = call(a, "surfaces", host="desk")["items"][0]["site"]
    call(b, "surfaces", host="desk")
    with pytest.raises(Invalid):
        call(b, "place", site=site, xy_m=[14, 4], yaw_rad=0)
    with pytest.raises(Invalid):
        b.feedback(packet["token"], "篡用")
    b.session.task.version += 1
    with pytest.raises(Invalid):
        b.output(other["token"])
    a.session.run.cancel()
    with pytest.raises(Invalid):
        a.handoff()


def test_partial_scope_and_refusal(tmp_path):
    d = session(tmp_path)
    sub = d.run.part(d.task, "first", "panel", "检查")
    t = LocalAssets(d.run, sub, target="first/panel", catalog=d.catalog)
    with pytest.raises(Invalid):
        LocalAssets(d.run, sub, target="first", catalog=d.catalog)
    key = call(t, "search", query="木质")["hits"][0]["id"]
    call(t, "inspect", ids=[key])
    t.call(dict(tool="decide", selected=None, reasons={key: "无匹配"}))
    assert "reuse" not in t.context()["tools"]
    assert not d.catalog.audit()["derivedVersions"]
    with pytest.raises(Invalid):
        t.handoff()
    call(t, "stop")
    with pytest.raises(Invalid):
        t.context()


def test_revoke_and_stale_instance(tmp_path):
    d, (a, b) = setup(tmp_path)
    key = lookup(a)
    select(a, key)
    packet = use(a)
    d.catalog.revise(
        packet["instance"], packet["revision"], uniform={"axis": "X", "target_m": 0.36}
    )
    with pytest.raises(Invalid, match="版本已变"):
        a.output(packet["token"])
    with pytest.raises(Invalid, match="版本已变"):
        a.bind(scene())
    kb = lookup(b)
    d.catalog.quarantine(packet["sourceRef"], "本地撤销")
    assert kb in b.context()["discovery"]["expired"]
    with pytest.raises(Invalid):
        select(b, kb)


def test_unmounted_no_implicit_fallback(tmp_path):
    d = session(tmp_path, library=False)
    t = LocalAssets(d.run, d.task, target="first", catalog=None)
    assert set(t.context()["tools"]) == {"stop"}
    with pytest.raises(Invalid):
        call(t, "search", query="")
