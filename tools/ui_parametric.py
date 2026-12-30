"""Offline integration with the real UI, controller, mesh tools and mock replies."""

from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from tests.test_composition import Synthetic
from tests.test_parametric import Simulation
from wb.app import ROOT, Workbench, serve


def check(page, app):
    with serve(app, ROOT / "ui") as url:
        exercise(page, app, url)


def exercise(page, app, url):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url)
    page.wait_for_selector("#viewport canvas")
    Path(".lab").mkdir(exist_ok=True)
    for kind, key in [
        ("hall", "seat_0001"),
        ("town", "house_0001"),
        ("inside", "item_kiln_0001"),
    ]:
        app._model = Synthetic() if kind == "inside" else Simulation(kind)
        app._cfg["send"] = True
        page.click("#formal")
        page.get_by_text("DeepSeek 已连接", exact=True).wait_for()
        page.select_option("#mode", "generate")
        page.click("#templates")
        page.click("#" + kind)
        page.click("#submit")
        page.wait_for_selector("#okPlan", timeout=7000)
        assert {"hall": "长桌", "town": "商住楼", "inside": "电窑"}[
            kind
        ] in page.locator("#content").inner_text()
        page.click("#okPlan")
        page.wait_for_selector("#accept", timeout=60000)
        page.wait_for_selector(f'[data-id="{key}"]')
        page.wait_for_timeout(1000)
        page.screenshot(path=f".lab/{kind}-ui.png")
        assert page.locator("#empty").is_hidden()
        page.click(f'[data-id="{key}"]')
        assert key in page.locator("#props").inner_text()
        if kind == "inside":
            assert "grille" in page.locator("#props").inner_text()
        if kind == "hall":
            old = app._project.candidate.id
            page.fill("#text", "将座椅改为藏蓝色")
            page.press("#text", "Control+Enter")
            page.click("#okPlan")
            page.wait_for_selector("#undoEdit", timeout=60000)
            assert app._project.candidate.id != old
            page.click("#undoEdit")
            page.wait_for_selector("#undoEdit", state="hidden")
            assert app._project.candidate.id == old
        page.click("#reject")
        assert app._project.candidate
        page.click("#confirmReject")
        page.wait_for_selector("#compose", timeout=15000)
        assert not app._project.candidate
        assert not errors, errors
        print(kind, "OK", flush=True)
    page.click("#projects")
    page.click("#partsDemo")
    page.wait_for_selector("[data-id=item_library_0001]")
    page.wait_for_timeout(1600)
    page.screenshot(path=".lab/landscape-ui.png")
    page.click("#fly")
    canvas = page.locator("#viewport canvas")
    assert page.locator("#fly").get_attribute("aria-pressed") == "true"
    before = canvas.screenshot()
    for key in ("Space", "Control", "e", "q"):
        page.keyboard.down(key)
        page.wait_for_timeout(420)
        page.keyboard.up(key)
        moved = canvas.screenshot()
        assert before != moved, key
        before = moved
    page.mouse.move(610, 320)
    page.mouse.down(button="right")
    page.mouse.move(643, 310, steps=6)
    page.mouse.up(button="right")
    page.keyboard.press("Escape")
    assert page.locator("#fly").get_attribute("aria-pressed") == "false"
    page.click("[data-id=item_library_0001]")
    page.click("[data-room='level1/room1']")
    assert not page.input_value("#text")
    page.wait_for_timeout(500)
    page.screenshot(path=".lab/room-ui.png")
    assert "level1/room1" in page.locator("#props").inner_text()
    page.click("#wholePart")
    key = "item_library_0001::"

    def choose(part):
        page.click(f'[data-id="{key + part}"]')
        assert part in page.locator("#props .partPath").inner_text()

    for part in (
        "structure",
        "structure/stairs",
        "structure/stairs/steps",
        "structure/stairs/steps/level1",
        "structure/stairs/steps/level1/stair1",
    ):
        choose(part)
    page.click("#focus")
    page.screenshot(path=".lab/step25.png")
    for part in ("level2", "level2/room2/room1", "level2/room2/room1/rack1"):
        choose(part)
    page.click("#focusPart")
    page.screenshot(path=".lab/rack25.png")
    page.click("#upPart")
    page.click("#example")
    assert "整齐" in page.input_value("#text")
    page.screenshot(path=".lab/room25.png")

    class RoomEdit(Synthetic):
        def request(self, role, action, guide, ctx, rec):
            if role == "A":
                return dict(
                    change=dict(add=[dict(kind="lamp", color="brass", side="west")]),
                    related=[],
                    problem="",
                )
            assert role == "E"
            return dict(approved=True, reason="保留其他家具")

    app._model = RoomEdit()
    app._builder = object()
    page.fill("#text", "在西侧加一盏落地灯")
    page.click("#submit")
    page.wait_for_selector("#okPlan", timeout=30000)
    assert "关联审核" in page.inner_text("#content")
    page.click("#cancelPlan")
    page.wait_for_selector("#busy", state="hidden", timeout=60000)
    page.wait_for_selector("#tree [data-link*='level2']", timeout=60000)
    page.locator("#tree [data-link*='level2']").first.click()
    assert "structure/facade/" in page.locator("#props .partPath").inner_text()
    assert not errors, errors
    print("components OK", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", args=["--enable-unsafe-swiftshader"])
        app = Workbench(tmp)
        try:
            check(b.new_page(viewport=dict(width=1440, height=900)), app)
        finally:
            app.close()
            b.close()
