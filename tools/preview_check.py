import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("--benchmark", action="store_true")
args = parser.parse_args()
with tempfile.TemporaryDirectory() as d, sync_playwright() as pw:
    dest = Path(d) / "bench.js"
    subprocess.run(
        [
            "node",
            "node_modules/esbuild/bin/esbuild",
            "tools/benchmark.js",
            "--bundle",
            "--outfile=" + str(dest),
        ],
        check=True,
    )
    browser = pw.chromium.launch(channel="chrome", args=["--enable-unsafe-swiftshader"])
    page = browser.new_page(viewport=dict(width=1920, height=1080))
    page.set_content(
        "<style>body{margin:0}main{height:100vh}output{position:absolute;top:0}</style><main></main><output></output>"
    )
    page.add_script_tag(path=dest)
    fixtures = [
        json.loads(Path("spec/design/fixtures/preview-" + kind + ".json").read_text())
        for kind in ("formal", "candidate")
    ]
    print(
        json.dumps(page.evaluate("a=>window.test(...a)", [*fixtures, args.benchmark]))
    )
    browser.close()
