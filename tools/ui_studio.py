"""Browser acceptance for WB Studio-1 / WIR-C2. ENU metres, radians.

Uses two temporary members, an offline WIR example and a real HTTP loopback
server. Covers browser interaction, not a LAN TLS deployment or a model call.
Run after npm run build. Pass --screens spec/studio/screens to refresh the guide.
"""

import argparse
import json
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright

from tests.test_c2 import changed
from wb import VERSION
from wb.application.identity import Accounts
from wb.application.studio import Studio
from wb.http.server import serve

ROOT = Path(__file__).resolve().parents[1]


def exercise(browser, url, password, root, screens, studio=None):
    errors = []
    requests = []
    report = {"version": VERSION, "transport": "HTTP loopback", "modelCalls": 0}

    def capture(page, name):
        if screens:
            screens.mkdir(parents=True, exist_ok=True)
            page.evaluate("document.fonts.ready")
            page.screenshot(path=screens / f"{name}.png", animations="disabled")

    def member(username, first=False):
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(10000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda req: requests.append(req.url))
        page.goto(url)
        page.wait_for_selector("#studioLogin")
        if first:
            capture(page, "login")
            page.keyboard.press("Escape")
            expect(page.locator("#studioLogin")).to_be_visible()
        page.fill("#studioUser", username)
        page.fill("#studioPassword", password)
        page.click("#studioLogin button[type=submit]")
        page.wait_for_selector("#studioLogin", state="hidden")
        return page

    creator = member("Lin", first=True)
    creator.fill("#newName", "图书馆外广场")
    creator.click("#new")
    creator.wait_for_selector("#access.editing")
    creator.click("#export")
    expect(creator.locator("#choose")).to_be_disabled()
    with creator.expect_download() as empty:
        creator.click("#downloadWIR")
    with ZipFile(empty.value.path()) as package:
        assert package.namelist() == ["scene.wir.json"]
        assert json.loads(package.read("scene.wir.json"))["revision"] == 0
    expect(creator.locator("#deliveryReceipt")).to_contain_text("实际交付 r0")
    creator.click("#close")
    creator.click("#knowledge")
    title = "广场灯具.md"
    creator.set_input_files(
        "#sourceFile",
        dict(name=title, mimeType="text/markdown", buffer="步道灯柱高 3 m。".encode()),
    )
    expect(creator.locator("#sourceText")).to_have_value("步道灯柱高 3 m。")
    expect(creator.locator("#share")).not_to_be_checked()
    creator.click("#import")
    creator.wait_for_selector("#remove0")
    expect(creator.locator("#content")).to_contain_text(title)
    creator.click("#close")

    creator.click("#projects")
    creator.click("#content summary")
    creator.click("#demo")
    creator.wait_for_selector("#modal", state="hidden")
    creator.wait_for_selector("#viewport canvas")
    creator.click("#config")
    assert set(creator.locator("#provider option").all_inner_texts()) == {
        "api.deepseek.com",
        "api.openai.com",
    }
    for selector in ("#chooseAssetLibrary", "#detachAssetLibrary", "#exe"):
        expect(creator.locator(selector)).to_have_count(0)
    expect(creator.locator("#key")).to_have_value("")
    capture(creator, "settings")
    creator.click("#close")

    reader = member("Zhou")
    projects = reader.locator("#studioList .studioProject")
    expect(projects).to_have_count(2)
    locked = projects.filter(has_text="Lin 正在编辑")
    expect(locked.locator("[data-write]")).to_have_count(0)
    capture(reader, "projects")
    locked.locator("[data-open]").click()
    reader.wait_for_selector("#reader")
    reader.wait_for_selector("#viewport canvas")
    expect(reader.locator("#claim")).to_be_disabled()
    expect(reader.locator("#compose")).to_be_hidden()
    reader.locator('[data-id="lamp_02"]').click()
    expect(reader.locator("#props")).to_contain_text("lamp_02")
    reader.context.set_offline(True)
    expect(reader.locator("#staleView")).to_be_visible()
    reader.click("#retryRead")
    expect(reader.locator("#staleView")).to_be_visible()
    reader.context.set_offline(False)
    expect(reader.locator("#staleView")).to_be_hidden()
    expect(reader.locator("#props")).to_contain_text("lamp_02")
    capture(reader, "reader")
    reader.click("#knowledge")
    expect(reader.locator("#import")).to_be_hidden()
    expect(reader.locator("#content")).to_contain_text(title)
    reader.click("#close")
    reader.click("#config")
    expect(reader.locator("#web")).to_be_disabled()
    reader.click("#close")

    creator.click("#access")
    capture(creator, "lease")
    creator.click("#changeLease")
    creator.wait_for_selector("#reader")
    reader.click("#refreshRead")
    reader.click("#claim")
    reader.wait_for_selector("#access.editing")
    reader.reload()
    reader.wait_for_selector("#access.editing")
    expect(reader.locator("#compose")).to_be_visible()
    reader.locator('[data-id="lamp_02"]').click()
    expect(reader.locator("#props")).to_contain_text("lamp_02")
    capture(reader, "editor")

    creator.click("#refreshRead")
    expect(creator.locator("#readerName")).to_contain_text("Zhou")
    creator.click("#export")
    capture(creator, "export")
    # A colleague commits after the reader opens delivery, before the ZIP request.
    if studio is not None:
        writer = next(
            t.member
            for t in studio.sessions.tickets.values()
            if t.member.account.name == "Zhou"
        )
        with writer.lock:
            project = writer.workspace.projects.project()
            base = project.base
            cid = project.offer(base, changed(project), "desk_01")
            writer.execute("accept", dict(id=cid, base=base))
    with creator.expect_download() as download:
        creator.click("#downloadWIR")
    archive = root / "delivery.zip"
    download.value.save_as(archive)
    with ZipFile(archive) as package:
        doc = json.loads(package.read("scene.wir.json"))
        assert set(package.namelist()) == {
            "scene.wir.json",
            *(asset["path"] for asset in doc["assets"]),
        }
        report.update(revision=doc["revision"], entries=len(package.namelist()))
    expect(creator.locator("#version")).to_contain_text(str(doc["revision"]))
    if studio is not None:
        assert doc["revision"] == base["revision"] + 1
    receipt = creator.locator("#deliveryReceipt")
    expect(receipt).to_contain_text("实际交付 r" + str(doc["revision"]))
    expect(receipt).to_contain_text(doc["contentHash"])
    for format in ("glb", "obj"):
        creator.select_option("#format", format)
        with creator.expect_download() as download:
            creator.click("#choose")
        raw = download.value.path().read_bytes()
        expect(receipt).to_contain_text("读回核验通过")
        expect(receipt).to_contain_text(doc["contentHash"])
        expect(receipt).to_contain_text(str(len(raw)) + " 字节")
        if format == "glb":
            assert raw[:4] == b"glTF"
        else:
            assert b"\nv " in raw and b"\nf " in raw
        report[format + "Bytes"] = len(raw)
    creator.click("#close")
    creator.click("#projects")
    creator.set_input_files("#wirFile", str(archive))
    creator.wait_for_selector("#modal", state="hidden")
    creator.wait_for_selector("#access.editing")
    creator.click("#projects")
    expect(creator.locator("#studioList .studioProject")).to_have_count(3)
    creator.click("#logout")
    creator.wait_for_selector("#studioLogin")

    replacement = member("Zhou")
    replacement.wait_for_selector("#access.editing")
    # Authenticated 401 from the previous tab must clear its private workbench.
    reader.click("#projects")
    reader.wait_for_selector("#studioLogin")
    expect(reader.locator("#access")).to_be_hidden()
    replacement.click("#access")
    replacement.click("#logout")
    replacement.wait_for_selector("#studioLogin")

    assert not errors, errors
    assert all(
        path.startswith(url)
        and not path.startswith(
            (url + "api/v1/", url + "studio/", url + "api/v2/settings")
        )
        and password not in path
        for path in requests
    )
    print(json.dumps(report, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screens", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as temp, sync_playwright() as pw:
        root = Path(temp)
        accounts = Accounts(root)
        password = secrets.token_urlsafe(20)
        for name in ("Lin", "Zhou"):
            accounts.provision(name, password)
        studio = Studio(root, ROOT / "examples")
        try:
            with serve(None, ROOT / "ui", studio=studio) as url:
                browser = pw.chromium.launch(
                    channel="chrome", args=["--enable-unsafe-swiftshader"]
                )
                try:
                    exercise(browser, url, password, root, args.screens, studio)
                finally:
                    browser.close()
        finally:
            studio.close()


if __name__ == "__main__":
    main()
