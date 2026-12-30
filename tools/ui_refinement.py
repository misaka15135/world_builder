"""C2.121 offline Chrome checks with real WIR changes and lost HTTP responses."""

from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace

from playwright.sync_api import expect, sync_playwright

from tests.test_workbench_refinement import TargetDesigner
from wb.app import ROOT, Workbench, serve
from wb.project import Project
from wb.scene import table


def exercise(page, app, url):
    errors, writes = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    app._cfg["send"] = True
    app._model = TargetDesigner()
    page.set_default_timeout(18000)
    page.goto(url)
    page.wait_for_selector("#viewport canvas")
    page.fill("#text", "窗边两张桌子，每桌两把木椅")
    click = page.click
    field = page.locator("#text")
    click('[data-id="chair_01"]')
    expect(field).to_have_value("")
    field.fill("第一把的草稿")
    click('[data-id="chair_02"]')
    expect(field).to_have_value("")
    click('[data-id="chair_01"]')
    expect(field).to_have_value("第一把的草稿")
    page.select_option("#mode", "generate")
    expect(field).to_have_value("窗边两张桌子，每桌两把木椅")

    def lose_response(route):
        # Let the worker commit once, drop the acknowledgement only.
        response = route.fetch()
        assert response.ok
        writes.append(route.request.post_data_json["action"])
        route.abort("failed")

    page.route("**/jobs", lose_response, times=1)
    page.route("**/jobs?*", lambda r: r.abort("failed"), times=1)
    click("#submit")
    page.wait_for_selector("#okPlan")
    job_id = app._job.run.id
    page.reload()
    page.wait_for_selector("#okPlan")
    assert app._job.run.id == job_id
    assert "每桌两把木椅" in page.inner_text("#content")
    click("#okPlan")
    expect(page.locator("#accept")).to_be_enabled(timeout=24000)
    base = app._project.candidate.id
    expect(page.locator("#mode")).to_have_value("locate")
    click("#log")
    expect(page.locator(".roleTable")).to_be_visible()
    expect(page.locator("#rawLog pre")).to_have_count(0)
    click("#rawLog summary")
    expect(page.locator("#rawLog pre")).to_contain_text("run_id")
    click("#close")

    def submit(words):
        # Continue consecutive descriptions without re-selecting a mode.
        expect(page.locator("#mode")).to_have_value("locate")
        field.fill(words)
        click("#submit")

    def confirm():
        click("#okPlan")
        page.wait_for_selector("#busy", state="hidden")
        expect(page.locator("#accept")).to_be_enabled()

    submit("把木椅的椅背都改成墨绿色")
    confirm()
    expect(page.locator("#changes")).to_contain_text("椅背 · 橡木 → 墨绿 × 4")
    group = app._project.candidate.id
    assert group != base
    click("#reject")
    expect(page.locator("#content")).to_contain_text("无法恢复")
    expect(page.locator("#content")).to_contain_text("1 步历史")
    click("#keepCandidate")
    assert app._project.candidate.id == group and app._project.undo_depth == 1

    words = "把一把木椅的座面改成米白色"
    submit(words)
    choices = page.locator('[data-fix^="pick"]')
    expect(choices).to_have_count(4)
    choices.nth(2).hover()
    expect(page.locator(".choicePin")).to_have_count(4)
    expect(page.locator(".choicePin.active")).to_have_text("3")
    expect(page.locator("#modal")).to_have_class("locating")
    page.screenshot(path=".lab/refine-choices.png")
    choices.nth(2).click()
    confirm()
    assert app._project.candidate.recent == ("item_wood_chair_0003",)
    expect(page.locator(".choicePin")).to_have_count(0)
    expect(page.locator("#props .finishList")).to_contain_text("米白")
    expect(page.locator("#props .finishList")).to_contain_text("墨绿")
    expect(page.locator("#mode")).to_have_value("locate")
    field.fill("这把椅子的第二次修改")
    click("#previous")
    expect(page.locator("#compose")).to_be_hidden()
    expect(page.locator("#accept")).to_be_disabled()
    expect(page.locator("#resumeCandidate")).to_be_visible()
    click("#resumeCandidate")
    expect(field).to_have_value("这把椅子的第二次修改")
    expect(page.locator("#mode")).to_have_value("locate")
    expect(page.locator("#tree button.active")).to_have_attribute(
        "data-id", "item_wood_chair_0003"
    )
    page.screenshot(path=".lab/refine-minimum.png")
    click('[data-id="item_wood_chair_0003"]')
    expect(page.locator("#mode")).to_have_value("edit")
    expect(field).to_have_value("")
    page.select_option("#mode", "locate")
    expect(field).to_have_value("这把椅子的第二次修改")
    page.route("**/scene", lose_response, times=1)
    click("#undoEdit")
    expect(page.locator("#changes")).to_contain_text("椅背")
    expect(page.locator("#undoEdit")).to_be_enabled()
    assert app._project.candidate.id == group
    click("#undoEdit")
    expect(page.locator("#undoEdit")).to_be_hidden()
    assert app._project.candidate.id == base
    submit(words)
    click("#cancelPlan")
    page.wait_for_selector("#busy", state="hidden")
    expect(field).to_have_value(words)
    assert not app._job and app._project.candidate.id == base

    submit("把木椅的椅背都改成墨绿色")
    confirm()
    cid = app._project.candidate.id
    page.route("**/scene", lose_response, times=1)
    click("#accept")
    expect(page.locator("#decision")).to_be_hidden()
    expect(page.locator("#notice")).to_contain_text("已保存正式版本")
    saved = Project(app._project.file.root)
    assert saved.doc["commitId"] == cid and not app._project.candidate
    selected = table(saved.value.data["objects"])["item_wood_chair_0003"]
    assert set(selected["geometry"]["partColors"].values()) == {"pine"}
    assert writes == ["generate", "undo", "accept"]
    verify_export(page, app, saved)
    assert not errors, errors
    print(
        "Reconnect, drafts, scope, comparison, double undo, stop, WIR save, reopen, GLB and OBJ OK"
    )


def verify_export(page, app, saved):
    output = saved.file.root.parent / "delivery"
    output.mkdir()
    click = page.click
    gate = Event()
    choices = [None, output, output, output]
    original = saved.file.root
    copy = copytree(original, original.parent / "同源副本")
    folders = iter((None, copy))

    def pick():
        if not gate.wait(12):
            raise TimeoutError("选目录超时")
        return choices.pop(0)

    app.projects.picker = SimpleNamespace(folder=folders.__next__)
    click('[data-id="item_wood_chair_0003"]')
    page.fill("#text", "保留在原项目的草稿")
    click("#projects")
    click("#open")
    expect(page.locator("#open")).to_be_enabled()
    click("#close")
    expect(page.locator("#text")).to_have_value("保留在原项目的草稿")
    assert app._project.file.root == original
    click("#projects")
    click("#open")
    expect(page.locator("#modal")).to_be_hidden()
    assert app._project.file.root == copy and app._project.base == saved.base
    expect(page.locator("#text")).to_have_value("")
    expect(page.locator("#tree .active")).to_have_count(0)
    expect(page.locator("#recall")).to_be_hidden()
    app.projects.picker = SimpleNamespace(folder=pick)
    click("#export")
    click("#choose")
    try:
        expect(page.locator(".dialogActivity")).to_contain_text("读回核对 GLB")
        expect(page.locator("#format")).to_be_disabled()
        expect(page.locator("#close")).to_be_disabled()
        page.keyboard.press("Escape")
        expect(page.locator("#modal")).to_be_visible()
    finally:
        gate.set()
    expect(page.locator("#choose")).to_be_enabled()
    assert not list(output.iterdir())
    for ext in ("glb", "glb", "obj"):
        if list(output.iterdir()):
            click("#export")
        page.select_option("#format", ext)
        existing = list(output.glob("*." + ext))
        click("#choose")
        if existing:
            expect(page.locator("#modal h2")).to_have_text("替换现有文件？")
            click("#overwrite")
        expect(page.locator("#modal h2")).to_have_text("文件读回通过")
        expect(page.locator("#content")).to_contain_text(
            "WIR-C2 修订 " + str(saved.base["revision"])
        )
        path = next(output.glob("*." + ext))
        expect(page.locator(".outputPath")).to_have_text(str(path))
        raw = path.read_bytes()
        assert raw.startswith(b"glTF" if ext == "glb" else b"# World Builder OBJ-1")
        assert saved.base["contentHash"].encode() in raw
        click("#close")
    assert len(list(output.iterdir())) == 2 and saved.file.current() == saved.base


if __name__ == "__main__":
    Path(".lab").mkdir(exist_ok=True)
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome", args=["--enable-unsafe-swiftshader"]
        )
        app = Workbench(tmp)
        page = browser.new_page(viewport=dict(width=960, height=650))
        try:
            with serve(app, ROOT / "ui") as url:
                exercise(page, app, url)
        except Exception:
            page.screenshot(path=".lab/refine-failure.png")
            raise
        finally:
            app.close()

            browser.close()
