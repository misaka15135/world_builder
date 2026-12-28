"""Offline workbench. Real examples, input recovery and responsive layout."""

from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from wb import VERSION
from wb.app import ROOT, Workbench, serve
from wb.application.projects import EXAMPLES


def verify(page, url):
    errors, jobs = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "request", lambda r: jobs.append(r.method) if r.url.endswith("/jobs") else None
    )
    page.set_default_timeout(18000)
    page.goto(url)
    page.wait_for_selector("#viewport canvas")
    expect(page.locator("#release")).to_have_text(VERSION)
    click = page.click
    page.screenshot(path=".lab/milestone-home.png")
    page.fill("#text", "保留这条草稿 <木质> & 门窗")
    click("#templates")
    gallery = sorted("/gallery/" + p.name for p in (ROOT / "ui/gallery").glob("*.jpg"))
    assert len(gallery) >= 11
    expect(page.locator(".gallery img")).to_have_count(len(gallery))
    assert (
        sorted(
            image.get_attribute("src") for image in page.locator(".gallery img").all()
        )
        == gallery
    )
    for thumbnail in page.locator(".gallery img").all():
        expect(thumbnail).to_have_js_property("naturalWidth", 735)
    page.hover("#bedroomPrompt")
    expect(page.locator("#previewPrompt")).to_contain_text("双人床")
    page.screenshot(path=".lab/milestone-templates.png")
    prompt = page.inner_text("#previewPrompt")
    click("#bedroomPrompt")
    expect(page.locator("#text")).to_have_value(prompt)
    click("#recall")
    click("[data-recall='0']")
    expect(page.locator("#text")).to_have_value("保留这条草稿 <木质> & 门窗")
    click("#locateNow")
    expect(page.locator("#mode")).to_have_value("locate")
    page.fill("#text", "别改门窗")
    page.press("#text", "v")
    expect(page.locator("#wide")).to_have_attribute("aria-pressed", "false")
    page.select_option("#mode", "generate")
    expect(page.locator("#text")).to_have_value("保留这条草稿 <木质> & 门窗")
    click("#wide")
    expect(page.locator("#left")).to_be_hidden()
    page.keyboard.press("/")
    expect(page.locator("#find")).to_be_focused()
    page.fill("#find", "lamp_02")
    page.press("#find", "Enter")
    expect(page.locator("#mode")).to_have_value("edit")
    click("#overview")
    expect(page.locator("#overview")).to_be_hidden()
    for name in ("cafe", "studio", "living", "park", "bedroom", "shop"):
        click("#projects")
        key = name + "Demo"
        expect(page.locator("#" + key)).to_be_visible()
        click("#" + key)
        page.wait_for_selector("#modal", state="hidden")
        expect(page.locator("#name")).to_have_text(EXAMPLES[key][0])
        expect(page.locator("#recall")).to_be_hidden()
        expect(page.locator("#empty")).to_be_hidden()
        expect(page.locator("#export")).to_be_enabled()
        if name == "bedroom":
            click("#roofToggle")
            page.wait_for_timeout(320)
            page.screenshot(path=".lab/milestone-bedroom.png")
            click("#wide")
            page.wait_for_timeout(300)
            page.screenshot(path=".lab/milestone-wide.png")
            click("#wide")
        print(key, "OK", flush=True)
    page.fill("#find", "level2/room1/floorLamp1/shade1")
    page.press("#find", "Enter")
    expect(page.locator("#trail")).to_be_visible()
    click("[data-parent$='::level2']")
    expect(page.locator("#props .partPath")).to_have_text("level2")
    page.screenshot(path=".lab/milestone-storey.png")
    for width, height in ((960, 650), (820, 700), (390, 844), (1440, 900)):
        page.set_viewport_size(dict(width=width, height=height))
        page.wait_for_timeout(210)
        if width < 941:
            click("#treePanel")
            expect(page.locator("#left")).to_be_visible()
            page.keyboard.press("Escape")
            click("#infoPanel")
            expect(page.locator("#right")).to_be_visible()
            page.keyboard.press("Escape")
        page.screenshot(path=f".lab/milestone-{width}.png")
        assert page.evaluate("""() => {
            const bound = id => document.querySelector(id).getBoundingClientRect();
            const fits = selector => {
              const el = document.querySelector(selector);
              return el.scrollWidth <= el.clientWidth + 1;
            };
            const a = bound('#modes'), b = bound('#cam');
            return ['header','#bar','.scopeRow','footer'].every(fits) &&
              (a.bottom <= b.top || a.right <= b.left) &&
              bound('#viewport').bottom <= bound('#bar').top &&
              bound('#viewport').height > 240;
        }"""), (width, height)
    assert not errors and not jobs, (errors, jobs)
    print("No jobs submitted. Gallery, recovery, selection, layout and keyboard OK")


if __name__ == "__main__":
    Path(".lab").mkdir(exist_ok=True)
    with TemporaryDirectory() as home, sync_playwright() as pw:
        app = Workbench(home)
        browser = pw.chromium.launch(
            channel="chrome", args=["--enable-unsafe-swiftshader"]
        )
        page = browser.new_page(viewport=dict(width=1440, height=900))
        try:
            with serve(app, ROOT / "ui") as url:
                verify(page, url)
        except Exception:
            page.screenshot(path=".lab/milestone-failure.png")
            raise
        finally:
            app.close()
            browser.close()
