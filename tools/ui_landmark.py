"""C2.113. Check a real WIR-C2 landmark (ENU m) in a temporary Chrome workbench.

Run after npm run build. Needs a trusted generated project with a court.
No model calls or edits to the source project. Screenshots are diagnostics only.
"""

import argparse
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from wb.app import ROOT, Workbench, serve


def exercise(page, url, owner, output):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(90000)
    page.goto(url)
    page.wait_for_selector("#viewport canvas")
    page.fill("#find", owner)
    page.click(f'[data-id="{owner}"]')
    props = page.locator("#props")
    props.get_by_text("进入中庭", exact=True).wait_for()
    assert "中庭洞口" in props.inner_text()
    results = set()
    for choice in ("court", "overlook", "all"):
        props.locator(f'[data-floor="{choice}"]').click()
        image = page.locator("#viewport canvas").screenshot(
            path=output / f"{choice}.png"
        )
        assert len(image) > 15000 and image not in results, choice
        results.add(image)
        print(choice, len(image), flush=True)
    assert not errors, errors


def main(source, output):
    output.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory() as root, sync_playwright() as pw:
        project = Path(root) / "WIR"
        project.mkdir()
        shutil.copyfile(source / "scene.wir.json", project / "scene.wir.json")
        shutil.copytree(source / "assets", project / "assets")
        app = Workbench(Path(root) / "app")
        browser = pw.chromium.launch(
            channel="chrome", args=["--enable-unsafe-swiftshader"]
        )
        try:
            app._open(project)
            owner = next(
                o["id"]
                for o in app._project.value.data["objects"]
                if o["geometry"]
                .get("architecture", {})
                .get("landmarkMassing", {})
                .get("courtM")
            )
            with serve(app, ROOT / "ui") as url:
                page = browser.new_page(viewport=dict(width=1440, height=900))
                exercise(page, url, owner, output)
        finally:
            browser.close()
            app.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    main(args.source, args.output)
