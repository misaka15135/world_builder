import * as T from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
const $ = (s) => document.querySelector(s);
const views = [
  [
    ["中轴大厅", [7, 1.82, 1.47], [7, 14, 3.54], 64],
    ["阅读桌", [5.8, 6.88, 1.37], [3.61, 9.26, 1.27], 34],
    ["黄铜浑仪", [8.6, 13.4, 1.78], [7, 16.62, 1.93], 55],
    ["二层回廊", [3.4, 5.4, 6.1], [7, 14, 3.75], 64],
  ],
  [
    ["全城鸟瞰", [370, -238, 242], [160, 106, 1], 34],
    ["钟楼广场", [184, 87, 47], [130, 151, 19], 40],
    ["滨河市集", [110, 103, 11], [180, 135, 8], 38],
    ["石拱桥", [160, 92, 5.4], [160, 140, 4.8], 52],
  ],
];
const mid = models[1].size[0] / 2;
const zoom = Math.max(1, mid / 160);
views[1][0][1] = [mid + 210 * zoom, 106 - 344 * zoom, 242 * zoom];
views[1][0][2] = [mid, 106, 1];
const composed = models[0].version === "Compose-1";
if (composed) {
  views[0] = [
    ["入口中轴", [10, 1, 2.4], [10, 16.8, 3.6], 65],
    ["机械钟", [6.6, 11.76, 2.1], [10.4, 20.88, 2.65], 40],
    ["蒸汽机", [7.2, 10.5, 1.65], [3.8, 12, 1.24], 43],
    ["吊灯", [10, 2, 6.3], [10, 15, 6.6], 53],
  ];
  views[1] = [
    ["全景", [103, -73, 70], [50, 38, 2], 38],
    ["实验舱", [60, 52, 6.5], [49, 68, 3.2], 34],
    ["探测车", [63, 34.5, 2.4], [60, 40, 1.1], 40],
    ["光伏阵列", [74, 21, 5], [62, 12, 1.2], 34],
    ["天线", [24, 23, 4], [15, 28, 2.5], 42],
  ];
}
const status = $("output");
function tabs(selector, labels, current, select) {
  const el = $(selector);
  el.replaceChildren(
    ...labels.map((label, i) => {
      const b = document.createElement("button");
      b.textContent = label;
      b.setAttribute("aria-pressed", i === current);
      b.onclick = () => select(i);
      return b;
    }),
  );
}
const vec = ([x, y, z]) => new T.Vector3(x, z, -y);
async function main() {
  const canvas = $("canvas");
  const renderer = new T.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  const scene = new T.Scene();
  scene.background = new T.Color(0xb8cede);
  const env = new RoomEnvironment();
  const pmrem = new T.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(env, 0.03).texture;
  env.dispose();
  pmrem.dispose();
  const cam = new T.PerspectiveCamera(55, 1, 0.02, 2200);
  const controls = new OrbitControls(cam, canvas);
  controls.minDistance = 0.12;
  controls.maxDistance = 1250;
  const hemi = new T.HemisphereLight(0xfff5e6, 0xe4c5a6, 1);
  const sun = new T.DirectionalLight(0xffe4be, 3);
  sun.position.copy(vec([-20, -123, 308]));
  sun.target.position.copy(vec(composed ? [50, 40, 0] : [160, 120, 0]));
  sun.castShadow = true;
  Object.assign(sun.shadow.camera, {
    left: -207,
    right: 207,
    top: 207,
    bottom: -207,
    far: 750,
  });
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.normalBias = 0.08;
  const inside = new T.Group();
  for (const y of [4, 10, 16]) {
    const lamp = new T.PointLight(0xffce89, 17, 10);
    lamp.position.copy(vec(composed ? [10, y * 1.2, 5] : [7, y, 5]));
    inside.add(lamp);
  }
  scene.add(hemi, sun, sun.target, inside);
  let current = 0,
    angle = 0,
    frame = 0;
  function draw() {
    if (!frame)
      frame = requestAnimationFrame(() => {
        frame = 0;
        renderer.render(scene, cam);
        status.textContent = "";
      });
  }
  function resize() {
    const { clientWidth: w, clientHeight: h } = canvas;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    cam.aspect = w / h;
    cam.fov = T.MathUtils.radToDeg(
      2 *
        Math.atan(
          Math.tan(T.MathUtils.degToRad(views[current][angle][3] / 2)) *
            Math.max(1, Math.min(2.5, 1.58 / cam.aspect)),
        ),
    );
    cam.updateProjectionMatrix();
    draw();
  }
  function viewpoint(i) {
    angle = i;
    const [, eye, focus] = views[current][angle];
    cam.position.copy(vec(eye));
    controls.target.copy(vec(focus));
    controls.update();
    tabs(
      "#views",
      views[current].map((a) => a[0]),
      angle,
      viewpoint,
    );
    resize();
  }
  // Batch repeated glTF primitives for display without changing the source hierarchy.
  async function load(model) {
    const data = Uint8Array.from(atob(model.data), (c) => c.charCodeAt(0));
    const gltf = await new GLTFLoader().parseAsync(data.buffer, "");
    const group = new T.Group(),
      sets = new Map();
    gltf.scene.updateMatrixWorld(true);
    gltf.scene.traverse((o) => {
      if (!o.isMesh) return;
      const key = o.geometry.uuid + o.material.uuid;
      if (!sets.has(key)) sets.set(key, []);
      sets.get(key).push(o);
    });
    for (const list of sets.values()) {
      const { geometry, material } = list[0];
      if (material.name === "opal") material.emissive.setRGB(3, 1.7, 0.62);
      if (material.name === "green_glass")
        material.emissive.setRGB(0, 0.14, 0.04);
      const batch = new T.InstancedMesh(geometry, material, list.length);
      list.forEach((o, i) => batch.setMatrixAt(i, o.matrixWorld));
      batch.castShadow = batch.receiveShadow = true;
      group.add(batch);
    }
    scene.add(group);
    group.visible = false;
    return group;
  }
  let request = 0;
  async function select(i) {
    const job = ++request;
    const model = models[i];
    status.textContent = "正在载入模型…";
    model.loaded ??= load(model);
    const group = await model.loaded;
    if (job !== request) return;
    if (models[current].group) models[current].group.visible = false;
    model.group = group;
    current = i;
    group.visible = true;
    hemi.intensity = i ? 1.05 : 0.64;
    sun.visible = !!i;
    inside.visible = !i;
    scene.environmentIntensity = i ? 0.32 : 0.49;
    renderer.shadowMap.needsUpdate = true;
    renderer.toneMappingExposure = i ? 1.08 : 1.31;
    cam.near = i ? 0.18 : 0.012;
    $("#stats").textContent =
      model.size.slice(0, 2).join(" × ") +
      " m　/　" +
      model.triangles.toLocaleString() +
      " 三角面";
    tabs(
      "#models",
      models.map((m) => m.title),
      i,
      select,
    );
    viewpoint(0);
  }
  controls.addEventListener("change", draw);
  $("#reset").onclick = () => viewpoint(angle);
  new ResizeObserver(resize).observe(canvas.parentElement);
  window.addEventListener("keydown", (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    const key = e.key.toLowerCase();
    if (!["w", "a", "s", "d"].includes(key)) return;
    const dir = cam.getWorldDirection(new T.Vector3());
    dir.y = 0;
    if (key === "a" || key === "d") dir.cross(cam.up);
    dir
      .normalize()
      .multiplyScalar(
        (current ? 1.2 : 0.12) * (key === "s" || key === "a" ? -1 : 1),
      );
    controls.target.add(dir);
    cam.position.add(dir);
    controls.update();
  });
  await select(0);
}
function fail(error) {
  status.textContent =
    "预览无法载入，请使用支持 WebGL 2 的浏览器，或查看 PNG 渲染图。";
  console.error(error);
}
window.addEventListener("unhandledrejection", (event) => fail(event.reason));
main().catch(fail);
