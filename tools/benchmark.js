import { PreviewAdapter, PreviewPort } from "../ui/preview";
import { TorusGeometry, Matrix4 } from "three";
const host = document.querySelector("main");
const panel = document.querySelector("output");
const frames = () => new Promise((resolve) => requestAnimationFrame(resolve));
window.test = async (formal, candidate, benchmark) => {
  const port = new PreviewPort(host);
  let id, err;
  const app = new PreviewAdapter(
    port,
    (x) => {
      id = x;
      panel.textContent = x;
      app.highlight(x);
    },
    (m) => (err = m),
  );
  await app.load(formal);
  const checks = (cond, msg) => {
    if (!cond) throw Error(msg + (err || ""));
  };
  const event = { ...formal, type: "Picked", objectId: "lamp_02" };
  const canvas = host.querySelector("canvas");
  for (const type of ["pointerdown", "click"])
    canvas.dispatchEvent(
      new PointerEvent(type, { clientX: 960, clientY: 540 }),
    );
  checks(id === "lamp_01", "raycast");
  await app.load(candidate);
  app.handle(event);
  checks(id === "lamp_01", "late callback");
  app.handle({
    ...event,
    snapshotId: candidate.snapshotId,
    candidateId: candidate.candidateId,
    revision: candidate.revision,
  });
  checks(id === "lamp_02", "candidate");
  const bad = structuredClone(formal);
  bad.meshes[0].indices[0] = -1;
  await app.load(bad);
  checks(!app.active && err, "invalid mesh");
  if (!benchmark) {
    app.dispose();
    return "passed";
  }
  const torus = new TorusGeometry(0.37, 0.1, 20, 50);
  const snap = {
    ...formal,
    projectId: "bench",
    snapshotId: "benchmark",
    objects: [],
    meshes: [
      {
        meshId: "torus",
        positions: Array.from(torus.attributes.position.array),
        normals: Array.from(torus.attributes.normal.array),
        indices: Array.from(torus.index.array),
        parts: [{ slot: 0, first: 0, count: 6000 }],
      },
    ],
    camera: {
      eye: [4.5, -1.5, 13],
      target: [4.5, 4.5, 0],
      up: [0, 0, 1],
      fovY: 0.94,
      near: 0.1,
      far: 100,
    },
  };
  for (let i = 0; i < 100; i++)
    snap.objects.push({
      meshId: "torus",
      objectId: "item_" + i,
      worldMatrix: new Matrix4()
        .makeTranslation(i % 10, Math.floor(i / 10), 0)
        .toArray(),
      materialIds: [snap.materials[0].materialId],
      selectable: true,
    });
  await app.load(snap);
  checks(app.active, "benchmark");
  const gl = port.renderer.getContext();
  const info = gl.getExtension("WEBGL_debug_renderer_info");
  for (let i = 0; i < 15; i++) {
    port.draw();
    await frames();
  }
  const samples = [];
  for (let i = 0; i < 50; i++) {
    const start = performance.now();
    const objectId = snap.objects[i].objectId;
    app.handle({ ...snap, type: "Picked", objectId });
    await frames();
    await frames();
    checks(
      port.prev?.name === objectId && panel.innerText === objectId,
      "selection",
    );
    samples.push(performance.now() - start);
  }
  samples.sort((a, b) => a - b);
  let count = 0,
    elapsed = 0;
  const start = performance.now();
  do {
    let a = (elapsed / 30000) * Math.PI * 2;
    port.camera.position.set(4.5 + Math.sin(a) * 6, 4.5 - Math.cos(a) * 6, 13);
    port.controls.update();
    await frames();
    count++;
    elapsed = performance.now() - start;
  } while (elapsed < 30000);
  const result = {
    resolution: [canvas.width, canvas.height],
    renderer: info && gl.getParameter(info.UNMASKED_RENDERER_WEBGL),
    meshes: 1,
    instances: 100,
    triangles: 200000,
    samples,
    count,
    elapsed,
    fps: (count * 1000) / elapsed,
    p95ms: samples[47],
  };
  app.dispose();
  return result;
};
