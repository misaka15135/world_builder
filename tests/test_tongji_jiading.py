"""Regression tests for Tongji University Jiading Campus real-GIS WIR-C2 builder."""

import time

from wb.app import Workbench
from wb.export import GlbExporter
from wb.project import Project
from wb.scene import SceneCheck, project
from wb.tongji_jiading import build_tongji_jiading_scene, match_prompt, parse_intent


def test_prompt_matching_and_intent():
    assert match_prompt("同济大学")
    assert match_prompt("建一个学校")
    assert match_prompt("同济大学嘉定校区友园宿舍楼")
    assert match_prompt("同济校园夜景")
    assert not match_prompt("设计一个 8x6x5 米研究室")
    assert not match_prompt("中世纪海港城堡")

    assert parse_intent("同济大学") == {"focus": "campus", "night": False, "mood": "day"}
    assert parse_intent("同济大学友园宿舍楼") == {"focus": "dormitory", "night": False, "mood": "day"}
    assert parse_intent("同济嘉定图书馆与济海") == {"focus": "library", "night": False, "mood": "day"}
    assert parse_intent("同济大学风洞中心") == {"focus": "research", "night": False, "mood": "day"}
    assert parse_intent("同济大学嘉定校区夜景") == {"focus": "campus", "night": True, "mood": "night"}
    assert parse_intent("同济大学嘉定校区黄金日落") == {"focus": "campus", "night": False, "mood": "sunset"}


def test_day_and_night_scenes_pass_scene_check_and_preview(tmp_path):
    for prompt, expected_light, expected_mood in (
        ("同济大学", "campus_day", "day"),
        ("同济大学黄金日落", "campus_sunset", "sunset"),
        ("同济大学夜景", "night", "night"),
    ):
        scene, summary = build_tongji_jiading_scene(prompt)
        ev = SceneCheck().run(scene)
        assert ev["collision"] == "pass"
        assert summary["counts"]["buildings"] >= 80
        assert summary["counts"]["trees"] >= 500
        assert scene.data["settings"]["lighting"] == expected_light
        assert scene.data["settings"]["campusMood"] == expected_mood
        assert set(scene.data["settings"]["campusPresets"]) == {
            "campus",
            "library",
            "dormitory",
            "research",
            "street",
        }

        pr = Project(tmp_path / expected_mood, True)
        cid = pr.offer(pr.base, scene)
        pr.accept(cid, pr.base)
        snap = project(pr.value, pr.doc)
        assert snap["lighting"] == expected_light
        assert snap["campusMood"] == expected_mood
        assert len(snap["textures"]) >= 16


def test_workbench_prompt_flow_without_api_key_and_glb_export(tmp_path):
    wb = Workbench(tmp_path / "home")
    wb._open(tmp_path / "proj", create=True)
    res = wb.dispatch("start", {"text": "同济大学友园宿舍楼"})
    assert "data" in res and res["data"]

    frames_seen = 0
    for _ in range(300):
        st = wb.dispatch("status", {"cursor": frames_seen, "stream": True})["data"]
        frames_seen += len(st.get("frames", []))
        if not st.get("running"):
            assert "error" not in st, st.get("error")
            break
        time.sleep(0.05)
    assert frames_seen >= 5

    state = wb.dispatch("state", {"candidate": True})["data"]
    assert state["candidate"] is not None
    wb.dispatch("accept", {"id": state["candidate"]["id"], "base": state["base"]})

    reopened = Project(tmp_path / "proj", False)
    glb_path = tmp_path / "tongji_jiading.glb"
    report = GlbExporter().write(reopened, glb_path)
    assert report["verified"] is True
    assert glb_path.stat().st_size > 1_000_000
