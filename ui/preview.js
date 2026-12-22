import * as T from "three";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

const keys = ["projectId", "revision", "candidateId", "snapshotId"];
const same = (a, b) =>
  !!a && keys.every((k) => Object.hasOwn(b, k) && a[k] === b[k]);
const identity = (s) => Object.fromEntries(keys.map((k) => [k, s[k]]));

export class PreviewAdapter {
  constructor(port, pick, diagnose) {
    this.port = port;
    this.pick = pick;
    this.diagnose = diagnose;
    port.event = (e) => this.handle(e);
  }
  async load(s) {
    this.active = null;
    this.pending = s;
    try {
      const result = await this.port.show(s);
      if (!same(this.pending, result)) return;
      if (result.type === "FirstFrame") {
        this.active = s;
        this.pending = null;
      } else this.handle(result);
    } catch (e) {
      this.handle({ ...identity(s), type: "Diagnostic", message: e.message });
    }
  }
  handle(e) {
    if (e.type === "Diagnostic" && same(this.pending || this.active, e)) {
      this.pending = this.active = null;
      this.diagnose(e.message);
      return;
    }
    if (e.type !== "Picked" || !same(this.active, e)) return;
    if (
      e.objectId === null ||
      this.active.objects.some((o) => o.objectId === e.objectId && o.selectable)
    ) {
      let part = e.component;
      if (part) {
        const owner = this.active.objects.find(
          (o) => o.objectId === e.objectId,
        );
        if (
          !this.active.meshes
            .find((m) => m.meshId === owner?.meshId)
            ?.components?.nodes.some((n) => n.id === part)
        )
          return;
      }
      this.pick(part ? e.objectId + "::" + part : e.objectId);
    }
  }
  highlight(id) {
    return this.active && this.port.highlight(this.active.snapshotId, id);
  }
  dispose() {
    this.active = this.pending = null;
    this.port.dispose();
  }
}

const valid = (a, n) =>
  Array.isArray(a) && a.length === n && a.every(Number.isFinite);
const check = (v, msg) => {
  if (!v) throw Error(msg);
};
function geometry(m) {
  const { positions: p, normals: n, indices: ix } = m;
  check(
    p.length % 3 === 0 &&
      p.length &&
      valid(p, p.length) &&
      valid(n, p.length) &&
      ix.length &&
      ix.length % 3 === 0 &&
      ix.every((i) => Number.isInteger(i) && i >= 0 && i < p.length / 3),
    "网格或索引错误 " + m.meshId,
  );
  const geo = new T.BufferGeometry();
  geo.setAttribute("position", new T.Float32BufferAttribute(p, 3));
  geo.setAttribute("normal", new T.Float32BufferAttribute(n, 3));
  if (m.uv0) {
    check(valid(m.uv0, (p.length / 3) * 2), "UV 无效");
    geo.setAttribute("uv", new T.Float32BufferAttribute(m.uv0, 2));
  }
  // Batch components by slot without modifying the authoritative index buffer.
  const groups = new Map();
  let count = 0;
  for (const r of m.parts) {
    check(
      Number.isInteger(r.slot) &&
        r.slot >= 0 &&
        r.first === count &&
        r.count % 3 === 0 &&
        r.count > 0,
      "材质分区错误",
    );
    if (!groups.has(r.slot)) groups.set(r.slot, []);
    const group = groups.get(r.slot);
    for (let j = r.first; j < r.first + r.count; j++) group.push(ix[j]);
    count += r.count;
  }
  check(count === ix.length, "材质分区不完整");
  let ordered = [];
  for (const [slot, list] of groups) {
    geo.addGroup(ordered.length, list.length, slot);
    ordered = ordered.concat(list);
  }
  geo.setIndex(ordered);
  return geo;
}

export class PreviewPort {
  constructor(container) {
    this.host = container;
    const r = (this.renderer = new T.WebGLRenderer({
      // Preserve centimetre-scale lane markings at city-wide viewing distances.
      logarithmicDepthBuffer: true,
      antialias: true,
      alpha: true,
      powerPreference: "high-performance",
    }));
    r.setPixelRatio(Math.min(devicePixelRatio, 2));
    r.shadowMap.enabled = true;
    r.shadowMap.type = T.PCFSoftShadowMap;
    r.shadowMap.autoUpdate = false;
    const el = r.domElement;
    container.replaceChildren(el);
    this.camera = new T.PerspectiveCamera();
    this.camera.up.set(0, 0, 1);
    this.controls = new OrbitControls(this.camera, el);
    this.controls.addEventListener("change", () => this.draw());
    this.resize = new ResizeObserver(() => this.fit());
    this.resize.observe(container);
    const pm = new T.PMREMGenerator(r),
      env = new RoomEnvironment();
    this.env = pm.fromScene(env, 0.045);
    env.dispose();
    pm.dispose();
    this.keys = new Set();
    el.tabIndex = 0;
    el.setAttribute(
      "aria-label",
      "三维预览，自由视角 WASD 移动，空格上升，Ctrl 下降",
    );
    el.onkeydown = (e) => {
      if (!this.flying || e.altKey || e.metaKey) return;
      if (e.code === "Escape") {
        this.fly(false);
        return;
      }
      if (
        ![
          "KeyW",
          "KeyA",
          "KeyS",
          "KeyD",
          "Space",
          "ControlLeft",
          "ControlRight",
          "KeyQ",
          "KeyE",
          "ShiftLeft",
          "ShiftRight",
        ].includes(e.code)
      )
        return;
      e.preventDefault();
      this.keys.add(e.code);
      if (!this.frame) {
        this.last = performance.now();
        this.frame = requestAnimationFrame((t) => this.step(t));
      }
    };
    el.onkeyup = (e) => this.keys.delete(e.code);
    this.stopMotion = () => {
      this.keys.clear();
      this.drag = null;
      cancelAnimationFrame(this.frame);
      this.frame = 0;
    };
    el.onblur = this.stopMotion;
    window.addEventListener("blur", this.stopMotion);
    el.oncontextmenu = (e) => e.preventDefault();
    el.onpointermove = (e) => {
      if (!this.flying || this.drag !== e.pointerId) return;
      const dir = this.camera.getWorldDirection(new T.Vector3());
      const angle = Math.atan2(dir.y, dir.x) - e.movementX * 0.004;
      const pitch = T.MathUtils.clamp(
        Math.asin(dir.z) - e.movementY * 0.004,
        -1.555,
        1.555,
      );
      dir.set(
        Math.cos(angle) * Math.cos(pitch),
        Math.sin(angle) * Math.cos(pitch),
        Math.sin(pitch),
      );
      this.controls.target
        .copy(this.camera.position)
        .addScaledVector(dir, this.lookDistance);
      this.camera.lookAt(this.controls.target);
      this.draw();
    };
    el.onpointerup = el.onpointercancel = () => (this.drag = null);
    el.onpointerdown = (e) => {
      if (this.flying) {
        el.focus({ preventScroll: true });
        if (e.button === 2) {
          this.drag = e.pointerId;
          this.lookDistance = this.camera.position.distanceTo(
            this.controls.target,
          );
          el.setPointerCapture(e.pointerId);
          this.down = null;
          return;
        }
      }
      this.down = [e.clientX, e.clientY, this.snapshot];
    };
    el.onclick = (e) => {
      const s = this.snapshot;
      if (
        !s ||
        !this.down ||
        s !== this.down[2] ||
        Math.hypot(e.clientX - this.down[0], e.clientY - this.down[1]) > 4
      )
        return;
      const b = el.getBoundingClientRect(),
        ray = new T.Raycaster();
      ray.setFromCamera(
        {
          x: (2 * (e.clientX - b.left)) / b.width - 1,
          y: 1 - (2 * (e.clientY - b.top)) / b.height,
        },
        this.camera,
      );
      const contact = ray.intersectObjects(
        [...this.items.values()].filter((o) => o.visible),
        false,
      )[0];
      const hit = contact?.object;
      let component = null;
      if (
        hit &&
        (this.prev === hit || this.isolated === hit) &&
        hit.userData.parts
      ) {
        const index = hit.userData.parts;
        const leaf = index.byVertex[contact.face.a];
        let chain = [],
          key = leaf;
        while (key) {
          chain.unshift(key);
          key = index.nodes.get(key)?.parentId;
        }
        const at = chain.indexOf(this.selectedPart);
        component = chain[at + 1] || leaf;
      }
      this.event({
        ...identity(s),
        type: "Picked",
        component,
        objectId: hit?.userData.selectable ? hit.name : null,
      });
    };
    el.addEventListener("webglcontextlost", (e) => {
      e.preventDefault();
      if (this.snapshot)
        this.event({
          ...identity(this.snapshot),
          type: "Diagnostic",
          message: "图形设备已断开，请重试",
        });
    });
  }
  fly(on) {
    this.stopMotion();
    this.flying = !!on && !!this.snapshot;
    this.controls.enabled = !this.flying;
    this.onFly?.(this.flying);
    if (this.flying) this.renderer.domElement.focus({ preventScroll: true });
    else if (this.snapshot) this.controls.update();
  }
  step(t) {
    this.frame = 0;
    if (!this.flying || !this.keys.size || !this.snapshot) return;
    const down = (k) => Number(this.keys.has("Key" + k));
    const forward = this.camera.getWorldDirection(new T.Vector3());
    forward.z = 0;
    forward.normalize();
    const right = forward.clone().cross(this.camera.up);
    const delta = forward
      .multiplyScalar(down("W") - down("S"))
      .addScaledVector(right, down("D") - down("A"));
    delta.z =
      Number(this.keys.has("Space") || down("E")) -
      Number(
        this.keys.has("ControlLeft") ||
          this.keys.has("ControlRight") ||
          down("Q"),
      );
    const speed =
      this.keys.has("ShiftLeft") || this.keys.has("ShiftRight") ? 24 : 3;
    delta
      .normalize()
      .multiplyScalar(speed * Math.min(0.08, (t - this.last) / 1000));
    this.last = t;
    this.camera.position.add(delta);
    this.controls.target.add(delta);
    this.draw();
    this.frame = requestAnimationFrame((next) => this.step(next));
  }
  draw() {
    if (!this.scene) return;
    if (this.composer) this.composer.render();
    else this.renderer.render(this.scene, this.camera);
  }
  fit() {
    const w = this.host.clientWidth,
      h = this.host.clientHeight;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.composer?.setSize(w, h);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.draw();
  }
  restoreFloor() {
    const item = this.isolated;
    if (!item) return;
    item.geometry.dispose();
    item.geometry = item.userData.whole;
    for (const o of this.items.values()) o.visible = true;
    this.isolated = null;
    this.selectedPart = null;
    this.partBox = null;
    this.renderer.shadowMap.needsUpdate = true;
  }
  floor(id, choice, path = null) {
    this.restoreFloor();
    const item = this.items.get(id);
    if (!item) return;
    if (choice === "all") {
      this.focus(id);
      this.draw();
      return;
    }
    const raw = this.snapshot.meshes.find(
      (m) => m.meshId === item.userData.meshId,
    );
    const indices = [],
      parts = [];
    if (path && raw.components) {
      this.selectedPart = path;
      const spans = Object.entries(raw.components.spans)
        .filter(([k]) => k === path || k.startsWith(path + "/"))
        .map(([, span]) => span)
        .sort((a, b) => a[0] - b[0]);
      let slot = 0;
      for (const [start, n] of spans) {
        while (raw.parts[slot].first + raw.parts[slot].count <= start) slot++;
        parts.push({ ...raw.parts[slot], first: indices.length, count: n });
        for (let k = start; k < start + n; k++) indices.push(raw.indices[k]);
      }
    } else
      for (const part of raw.parts) {
        if (!part.name.startsWith("level" + choice + "/")) continue;
        parts.push({ ...part, first: indices.length });
        for (let i = part.first; i < part.first + part.count; i++)
          indices.push(raw.indices[i]);
      }
    if (!parts.length) return;
    for (const o of this.items.values()) o.visible = o === item;
    item.userData.whole = item.geometry;
    item.geometry = geometry({ ...raw, indices, parts });
    this.isolated = item;
    item.material = item.userData.normal;
    const box = new T.Box3();
    const attr = item.geometry.getAttribute("position"),
      v = new T.Vector3();
    for (const i of indices)
      box.expandByPoint(
        v.fromBufferAttribute(attr, i).applyMatrix4(item.matrix),
      );
    this.partBox = box;
    const span = box.getSize(v).length();
    box.getCenter(this.controls.target);
    this.camera.position
      .copy(this.controls.target)
      .addScaledVector(new T.Vector3(0.3, -0.53, 0.67), span);
    this.renderer.shadowMap.needsUpdate = true;
    this.controls.update();
    this.draw();
  }
  street(city) {
    if (!this.snapshot) return;
    const camera = city?.settlement?.camera || city?.relief?.camera;
    if (camera) {
      this.restoreFloor();
      const [a, b] = camera;
      this.fly(true);
      this.camera.position.set(a[0], a[1], (a[2] || 0) + 2.15);
      this.controls.target.set(b[0], b[1], (b[2] || 0) + 4.2);
      this.camera.lookAt(this.controls.target);
      this.draw();
      return;
    }
    if (!city?.roads?.y?.length) return;
    this.restoreFloor();
    const [w, d] = city.plan.size;
    const [[p]] = [...city.roads.y].sort((a, b) => b[1] - a[1]);
    const y = (d * p) / 100;
    const x = (city.roads.x[0][0] * w) / 100;
    this.fly(true);
    this.camera.position.set(x, y, 2.15);
    this.controls.target.set(x + 25, y + 1.8, 9.2);
    this.camera.lookAt(this.controls.target);
    this.draw();
  }
  reset() {
    this.fly(false);
    this.restoreFloor();
    if (!this.snapshot) return;
    const c = this.snapshot.camera;
    this.camera.position.fromArray(c.eye);
    this.camera.up.fromArray(c.up);
    this.controls.target.fromArray(c.target);
    this.controls.update();
    this.draw();
  }
  focus(id) {
    const [owner, part] = (id || "").split("::");
    if (part && part !== this.selectedPart)
      return this.floor(owner, null, part);
    const obj = this.items?.get(owner);
    let box =
      this.isolated === obj && this.partBox ? this.partBox : new T.Box3();
    if (box.isEmpty()) {
      if (obj) box.setFromObject(obj);
      else
        for (const member of this.groups?.get(owner) || []) {
          const m = this.items.get(member);
          if (m) box.expandByObject(m);
        }
    }
    if (box.isEmpty()) return;
    const dir = this.camera.position
      .clone()
      .sub(this.controls.target)
      .normalize();
    box.getCenter(this.controls.target);
    this.camera.position
      .copy(this.controls.target)
      .addScaledVector(dir, box.getSize(new T.Vector3()).length() * 1.45);
    this.controls.update();
  }
  clear() {
    this.fly(false);
    this.restoreFloor();
    this.epoch = (this.epoch || 0) + 1;
    this.snapshot = null;
    this.composer = null;
    this.host.parentElement.classList.remove("night");
    this.scene = null;
    this.prev = null;
    this.marked = [];
    for (const obj of this.resources || []) obj.dispose();
    this.resources = new Set();
    this.items = new Map();
  }
  async show(s) {
    const retain =
      this.snapshot?.projectId === s.projectId &&
      this.snapshot.camera.eye.every(
        (x, i) => Math.abs(x - s.camera.eye[i]) < 0.001,
      );
    this.clear();
    const epoch = this.epoch;
    const keep = (obj) => {
      this.resources.add(obj);
      return obj;
    };
    check(s.format === "Preview-1", "未知预览协议");
    const scene = new T.Scene();
    scene.environment = this.env.texture;
    const night = s.lighting === "night";
    const campusDay = s.lighting === "campus_day";
    scene.environmentIntensity = night ? 0.16 : campusDay ? 0.55 : 0.6;
    this.host.parentElement.classList.toggle("night", night);
    if (night) scene.background = new T.Color(0x091024);
    else if (campusDay) scene.background = new T.Color(0xd0e4f6);
    const c = s.camera;
    check(
      valid(c.eye, 3) &&
        valid(c.target, 3) &&
        valid(c.up, 3) &&
        c.near > 0 &&
        c.far > c.near &&
        c.fovY > 0 &&
        c.fovY < Math.PI,
      "相机无效",
    );
    const geo = new Map(s.meshes.map((m) => [m.meshId, keep(geometry(m))]));
    const tex = new Map();
    for (const t of s.textures) {
      check(["image/jpeg", "image/png"].includes(t.mimeType), "贴图格式无效");
      const map = await new T.TextureLoader().loadAsync(
        "data:" + t.mimeType + ";base64," + t.dataBase64,
      );
      if (epoch !== this.epoch) {
        map.dispose();
        return identity(s);
      }
      map.colorSpace = T.SRGBColorSpace;
      map.flipY = false;
      map.wrapS = map.wrapT = T.RepeatWrapping;
      map.anisotropy = Math.min(8, this.renderer.capabilities.getMaxAnisotropy());
      tex.set(t.textureId, keep(map));
    }
    const mats = new Map(
      s.materials.map((m) => {
        check(
          valid(m.baseColor, 4) &&
            [...m.baseColor, m.metallic, m.roughness].every(
              (v) => v >= 0 && v <= 1,
            ),
          "材质无效",
        );
        check(
          !m.baseColorTextureId || tex.has(m.baseColorTextureId),
          "贴图缺失",
        );
        const mat = keep(
          new T.MeshStandardMaterial({
            color: new T.Color().fromArray(m.baseColor),
            roughness: m.roughness,
            metalness: m.metallic,
            map: tex.get(m.baseColorTextureId) || null,
          }),
        );
        if (valid(m.emissive, 3)) {
          mat.emissive.fromArray(m.emissive);
          if (night && mat.map) mat.emissiveMap = mat.map;
          mat.emissiveIntensity = night ? (mat.map ? 1.35 : 1.65) : 0.24;
        }
        if (m.materialId === "opal") mat.emissive.setRGB(2, 1.1, 0.5);
        const hi = keep(mat.clone());
        hi.emissive.set(0x087e87);
        hi.emissiveIntensity = 1.2;
        return [m.materialId, [mat, hi]];
      }),
    );
    const lookup = new Map();
    for (const m of s.meshes)
      if (m.components) {
        const byVertex = [];
        for (const [key, [start, n]] of Object.entries(m.components.spans)) {
          for (let i = start; i < start + n; i++) byVertex[m.indices[i]] = key;
        }
        lookup.set(m.meshId, {
          byVertex,
          nodes: new Map(m.components.nodes.map((n) => [n.id, n])),
        });
      }
    for (const o of s.objects) {
      const g = geo.get(o.meshId),
        colors = o.materialIds.map((id) => mats.get(id));
      check(
        !this.items.has(o.objectId) &&
          g &&
          colors.every(Boolean) &&
          g.groups.every((p) => p.materialIndex < colors.length) &&
          valid(o.worldMatrix, 16),
        "无效对象 " + o.objectId,
      );
      const obj = new T.Mesh(
        g,
        colors.map((pair) => pair[0]),
      );
      obj.userData = {
        meshId: o.meshId,
        selectable: o.selectable,
        parts: lookup.get(o.meshId),
        normal: obj.material,
        selected: colors.map((pair) => pair[1]),
      };
      obj.name = o.objectId;
      obj.castShadow = obj.receiveShadow = true;
      obj.matrixAutoUpdate = false;
      obj.matrix.fromArray(o.worldMatrix);
      scene.add(obj);
      this.items.set(o.objectId, obj);
    }
    const box = new T.Box3().setFromObject(scene);
    const span = box.getSize(new T.Vector3()).length();
    const center = box.getCenter(new T.Vector3());
    if (s.lighting === "reading") {
      for (const y of [0.2, 0.5, 0.8]) {
        const lamp = keep(new T.PointLight(0xffce89, 20, 11));
        lamp.position.set(center.x, box.max.y * y, center.z);
        scene.add(lamp);
      }
    }
    scene.add(
      night
        ? new T.HemisphereLight(0x8898ff, 0xce57ff, 0.5)
        : campusDay
          ? new T.HemisphereLight(0xd9ecff, 0x9aa88c, 0.72)
          : new T.HemisphereLight(0xfffaff, 0xdbc5ac, 0.78),
    );
    const sun = keep(
      night
        ? new T.DirectionalLight(0x87bfff, 1.35)
        : campusDay
          ? new T.DirectionalLight(0xfff2d8, 2.45)
          : new T.DirectionalLight(0xffefd1, 2.1),
    );
    sun.position
      .copy(center)
      .add(new T.Vector3(0.55, -0.47, 1).multiplyScalar(span));
    sun.target.position.copy(center);
    sun.castShadow = true;
    const d = span * 0.64;
    Object.assign(sun.shadow.camera, {
      left: -d,
      right: d,
      bottom: -d,
      top: d,
      near: 0.01,
      far: span * 4,
    });
    sun.shadow.mapSize.set(s.buildId ? 1024 : 2048, s.buildId ? 1024 : 2048);
    sun.shadow.normalBias = 0.001 * span;
    sun.shadow.bias = -0.00015;
    scene.add(sun, sun.target);
    const grid = new T.GridHelper(80, 80, 0xaabac1, 0xb6c4ca);
    grid.rotation.x = Math.PI / 2;
    grid.position.z = box.min.z - 0.008;
    grid.material.transparent = true;
    grid.material.opacity = 0.29;
    keep(grid.material);
    keep(grid.geometry);
    if (span < 80) scene.add(grid);
    this.renderer.shadowMap.needsUpdate = true;
    Object.assign(this.camera, {
      near: c.near,
      far: c.far,
      fov: (c.fovY * 180) / Math.PI,
    });
    this.snapshot = s;
    if (!retain) this.reset();
    this.scene = scene;
    if (campusDay) {
      scene.fog = new T.FogExp2(0xd6e6f5, 0.00021);
    }
    if (night) {
      scene.fog = new T.FogExp2(0x221842, 0.47 / span);
      if (
        !s.buildId &&
        this.renderer.extensions.has("EXT_color_buffer_float")
      ) {
        const composer = keep(new EffectComposer(this.renderer));
        composer.renderTarget1.samples = 2;
        composer.renderTarget2.samples = 2;
        composer.addPass(keep(new RenderPass(scene, this.camera)));
        composer.addPass(
          keep(new UnrealBloomPass(new T.Vector2(512, 384), 0.4, 0.5, 0.51)),
        );
        composer.addPass(keep(new OutputPass()));
        this.composer = composer;
      }
    }
    this.fit();
    return { ...identity(s), type: "FirstFrame" };
  }
  highlight(sid, id) {
    if (this.snapshot?.snapshotId !== sid) return false;
    this.restoreFloor();
    for (const m of this.marked || []) m.material = m.userData.normal;
    const [owner, path] = (id || "").split("::");
    this.prev = this.items.get(owner);
    this.marked = this.prev
      ? [this.prev]
      : (this.groups?.get(owner) || [])
          .map((k) => this.items.get(k))
          .filter(Boolean);
    if (path && this.prev) this.floor(owner, null, path);
    else for (const m of this.marked) m.material = m.userData.selected;
    this.draw();
    return true;
  }
  dispose() {
    this.clear();
    window.removeEventListener("blur", this.stopMotion);
    this.resize.disconnect();
    this.controls.dispose();
    this.env.dispose();
    this.renderer.dispose();
    this.renderer.domElement.remove();
  }
}
