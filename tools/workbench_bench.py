"""C2 Chrome host load test on a generated project. Simulate object-tree clicks."""

import argparse
import json
import os
import platform
import tempfile
from copy import deepcopy
from pathlib import Path

from playwright.sync_api import sync_playwright

from wb import VERSION
from wb.app import ROOT, Workbench, serve
from wb.creation import attach
from wb.geometry import Asset, basic
from wb.project import Project
from wb.scene import Scene, table, trs


def load_project(folder):
    sample = Project(ROOT / "examples/lab")
    src = table(sample.value.data["objects"])
    data = deepcopy(sample.value.data)
    assets = dict(sample.value.assets)
    objects = [
        deepcopy(src[k]) for k in ("lab", "lights", "furniture", "ceiling", "floor")
    ]
    ceiling = objects[3]
    ceiling["anchors"] = {}
    data["relations"] = []
    data["constraints"] = []
    data["settings"].update(
        sizeM=[14, 14, 5], aisleM=[0, 0, 0], counts=dict(hanging_lamp=42, chair=58)
    )
    p = dict(size=[14, 14, 0.12])
    floor = Asset(basic("box", p), "box", p)
    assets[floor.id] = floor
    objects[-1]["transform"] = trs([7, 7, -0.12])
    attach(objects[-1], floor, ["oak"], {})
    for i in range(100):
        # Interleave chairs and lamps to exercise both inspector layouts.
        lamp = (i + 1) * 42 // 100 > i * 42 // 100
        key = "lamp_01" if lamp and i % 2 else "lamp_02" if lamp else "chair_01"
        o = deepcopy(src[key])
        ident = o["id"] = "item_" + str(i)
        x, y = 0.7 + i % 10 * 1.4, 0.7 + i // 10 * 1.4
        o["transform"] = trs([x, y, 5 if lamp else 0])
        if lamp:
            ceiling["anchors"][ident] = [x, y, 0]
            data["relations"].append(
                dict(
                    id="hook_" + ident,
                    type="mounted_on",
                    hostId="ceiling",
                    anchor=ident,
                    objectId=ident,
                )
            )
        objects.append(o)
    data["objects"] = objects
    dest = Project(folder / "perf", True)
    dest.accept(dest.offer(dest.base, Scene(data, assets)), dest.base)
    return dest


JS = """
(async ()=>{
const host=document.getElementById('viewport'), canvas=host.querySelector("canvas");
host.style.width=(1920/devicePixelRatio)+'px';host.style.height=(1080/devicePixelRatio)+'px';
const gl=canvas.getContext("webgl2");
const frame=()=>new Promise(resolve=>requestAnimationFrame(resolve));
const samples=[];
await frame();await frame();
for(let i=0;i<55;i++){
 const id='item_'+i;
 const node=document.querySelector('[data-id="'+id+'"]');
 const start=performance.now();
 node.click();
 const panel=document.querySelector('#props .block small');
 if(panel.innerText!==id||document.querySelector('#tree button.active')?.dataset.id!==id)throw Error('selection '+id);
 const props=performance.now()-start;
 const fence=gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE,0);
 gl.flush();
 await frame();await frame();
 while(gl.clientWaitSync(fence,0,0)===gl.TIMEOUT_EXPIRED)await frame();
 gl.deleteSync(fence);
 if(i>=5)samples.push({id,propertiesMs:props,redrawMs:performance.now()-start});
}
const debug=gl.getExtension("WEBGL_debug_renderer_info");
const renderer=debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
return {samples,resolution:[canvas.width,canvas.height],renderer};
})()
"""

FLY = """
async () => {
  const canvas=document.querySelector("#viewport canvas");
  const gl=canvas.getContext("webgl2");
  const next=()=>new Promise(resolve=>requestAnimationFrame(resolve));
  const key=(type, code)=>canvas.dispatchEvent(new KeyboardEvent(type,{code}));
  document.getElementById("fly").click();
  if(document.getElementById("fly").getAttribute("aria-pressed")!=="true")
    throw Error("Fly mode unavailable");
  let frames=0, code="KeyA", drew=false;
  const draw=gl.drawElements;
  gl.drawElements=function(...args){drew=true;return draw.apply(this,args)};
  const start=performance.now();
  try {
    key("keydown",code);
    do {
      await next();
      if(drew)frames++;
      drew=false;
      const direction=Math.floor((performance.now()-start)/500)%2?"KeyD":"KeyA";
      if(direction!==code){key("keyup",code);key("keydown",direction);code=direction}
    } while(performance.now()-start<30000);
    key("keyup",code);
    const fence=gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE,0);
    gl.flush();
    while(gl.clientWaitSync(fence,0,0)===gl.TIMEOUT_EXPIRED)await next();
    gl.deleteSync(fence);
    if(gl.isContextLost()||!frames)throw Error("No WebGL animation");
    const durationMs=performance.now()-start;
    return {frames,durationMs,averageFps:frames*1000/durationMs};
  } finally {
    gl.drawElements=draw;
    key("keydown","Escape");
  }
}
"""

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "--fly", action="store_true", help="Also exercise free camera for 30 s"
)
options = parser.parse_args()
with tempfile.TemporaryDirectory() as d, sync_playwright() as pw:
    folder = Path(d)
    load_project(folder)
    app = Workbench(folder)
    app.projects.open(folder / "perf")
    browser = pw.chromium.launch(channel="chrome", args=["--enable-unsafe-swiftshader"])
    page = browser.new_page(viewport={"width": 2880, "height": 1340})
    with serve(app, ROOT / "ui") as url:
        page.goto(url)
        page.wait_for_selector("#viewport canvas", timeout=6000)
        result = page.evaluate(JS)
        result.update(
            version=VERSION,
            project="perf / WIR-C2, ENU m, rad",
            browser=browser.version,
            cpu=os.getenv("PROCESSOR_IDENTIFIER") or platform.processor(),
        )
        if options.fly:
            result["flight"] = page.evaluate(FLY)
        browser.close()
        assert len(result.get("samples", [])) == 50, result.get("error", "timeout")
        snap = app.state(False)["snap"]
    counts = {m["meshId"]: len(m["indices"]) // 3 for m in snap["meshes"]}
    result.update(
        meshes=len(counts),
        instances=len(snap["objects"]),
        triangles=sum(counts[o["meshId"]] for o in snap["objects"]),
    )
    for k in ("propertiesMs", "redrawMs"):
        result["p95" + k] = sorted(s[k] for s in result["samples"])[47]
    print({k: v for k, v in result.items() if k != "samples"})
    Path(".lab").mkdir(exist_ok=True)
    Path(".lab/workbench.json").write_text(json.dumps(result, indent=2))
    assert result["resolution"] == [1920, 1080]
    assert result["p95propertiesMs"] <= 500 and result["p95redrawMs"] <= 200
    if options.fly:
        assert result["flight"]["averageFps"] >= 24
