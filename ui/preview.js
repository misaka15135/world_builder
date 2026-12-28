import * as T from "three";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { attachedTo, corners, frameBounds } from "./view-tools";
import { plazaLighting, roomLighting } from "./room-light";
import { GameMap, isGameMap } from "./game-map.js";
import { sceneWalker } from "./scene-walk.js";
import { sectionWalls } from "./interior-section.js";
import { roomSection } from "./room-section.js";
import { interiorExposure } from "./game-render.js";
import { interiorLight } from "./interior-light.js";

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
  const ordered = new Uint32Array(ix.length);
  let start = 0;
  for (const [slot, list] of groups) {
    geo.addGroup(start, list.length, slot);
    ordered.set(list, start);
    start += list.length;
  }
  geo.setIndex(new T.BufferAttribute(ordered, 1));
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
    this.env = pm.fromScene(env, 0.038);
    env.dispose();
    pm.dispose();
    this.keys = new Set();
    el.tabIndex = 0;
    el.setAttribute(
      "aria-label",
      "三维预览，自由视角 WASD 移动，空格上升，Ctrl 下降",
    );
    el.onkeydown = (e) => {
      if (this.game?.key(e)) return;
      if (!this.flying || e.altKey || e.metaKey) return;
      if (e.code === "Escape") {
        this.fly(false);
        return;
      }
      if (
        this.walker?.walking &&
        !/^(Key[WASD]|Shift(Left|Right))$/.test(e.code)
      )
        return;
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
      if (this.game?.active && this.drag === e.pointerId) {
        this.game.look(e.movementX, e.movementY);
        return;
      }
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
      if (this.flying || this.game?.active) {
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
        const local = hit.geometry.userData.roomVertices;
        const leaf = (local || index.byVertex)[contact.face.a];
        let chain = [],
          key = leaf;
        while (key) {
          chain.unshift(key);
          key = index.nodes.get(key)?.parentId;
        }
        const at = chain.indexOf(this.selectedPart);
        component =
          local && at < 0 && /\/window\d+$/.test(leaf)
            ? leaf
            : chain[at + 1] || leaf;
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
    const wasWalking = this.walker?.walking;
    this.game?.leave();
    this.walker?.stopWalking();
    this.stopMotion();
    this.flying = !!on && !!this.snapshot;
    this.controls.enabled = !this.flying;
    if (this.game) {
      this.camera.fov = on ? 68 : (this.snapshot.camera.fovY * 180) / Math.PI;
      this.camera.updateProjectionMatrix();
    }
    this.onFly?.(this.flying);
    if (this.flying) this.renderer.domElement.focus({ preventScroll: true });
    else if (this.snapshot) this.controls.update();
    if (wasWalking) this.draw();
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
    const boosted = this.keys.has("ShiftLeft") || this.keys.has("ShiftRight");
    const walking = this.walker?.walking;
    if (walking) delta.z = 0;
    const pace = walking ? (boosted ? 5.2 : 2.1) : boosted ? 24 : 3;
    delta
      .normalize()
      .multiplyScalar(pace * Math.min(0.08, (t - this.last) / 1000));
    this.last = t;
    if (walking) this.walker.world.move(this.camera.position, delta);
    this.camera.position.add(delta);
    this.controls.target.add(delta);
    this.draw();
    this.frame = requestAnimationFrame((next) => this.step(next));
  }
  draw() {
    if (!this.scene) return;
    this.scene.userData.section = !!this.isolated;
    this.game?.draw();
    this.interiorLight?.(this.camera.position, this.isolated);
    this.walker?.update?.();
    if (this.composer) this.composer.render();
    else this.renderer.render(this.scene, this.camera);
    if (this.pins?.length) {
      for (const { point, badge, id } of this.pins) {
        const p = point.clone().project(this.camera);
        badge.hidden =
          Math.max(Math.abs(p.x), Math.abs(p.y), Math.abs(p.z)) > 1;
        badge.style.left = (p.x + 1) * 50 + "%";
        badge.style.top = (1 - p.y) * 50 + "%";
        badge.classList.toggle("active", this.lastPick === id);
      }
    }
  }
  pinChoices(matches) {
    for (const { badge } of this.pins || []) badge.remove();
    this.pins = [];
    if (!matches || !this.scene) return;
    const rows = Object.values(matches);
    // Components can share a parent and project to the same position.
    // They are shown in isolation instead.
    if (!rows.every((m) => !m.component && this.items.has(m.target))) return;
    this.restoreFloor();
    rows.forEach(({ target: id }, i) => {
      const box = new T.Box3().setFromObject(this.items.get(id));
      const point = box.getCenter(new T.Vector3());
      point.z = box.max.z;
      const badge = document.createElement("span");
      badge.className = "choicePin";
      badge.textContent = String(i + 1);
      badge.setAttribute("aria-hidden", "true");
      this.host.append(badge);
      this.pins.push({ id, point, badge });
    });
    this.draw();
  }
  frameScene(box, direction, padding, placement = null) {
    frameBounds(this.camera, this.controls, box, direction, padding, placement);
    if (box === this.bounds) this.game?.frameOverview();
    this.autoFrame = {
      box,
      direction,
      padding,
      placement,
      eye: this.camera.position.clone(),
      target: this.controls.target.clone(),
    };
  }
  fit() {
    const w = this.host.clientWidth,
      h = this.host.clientHeight;
    if (!w || !h) return;
    const changed = Math.abs(this.camera.aspect - w / h) > 0.001;
    this.renderer.setSize(w, h, false);
    this.composer?.setSize(w, h);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    if (this.reframe) {
      this.reframe = false;
      this.reset();
    } else if (changed && this.autoFrame && this.snapshot && !this.flying) {
      // Follow the viewport only while the last automatic pose is intact.
      // A user orbit, zoom or pan takes priority over subsequent resizes.
      const { box, direction, padding, eye, target, placement } =
        this.autoFrame;
      if (
        this.camera.position.distanceToSquared(eye) < 1e-10 &&
        this.controls.target.distanceToSquared(target) < 1e-10
      )
        this.frameScene(box, direction, padding, placement);
      else this.autoFrame = null;
    }
    this.draw();
  }
  visible(o) {
    return !this.openTop || !o.name.startsWith("ceiling_");
  }
  removeMark() {
    if (!this.mark) return;
    this.mark.removeFromParent();
    this.mark.geometry.dispose();
    this.mark.material.dispose();
    this.mark = null;
  }
  markBox(box) {
    this.removeMark();
    if (!box.isEmpty()) {
      this.mark = corners(box);
      this.scene.add(this.mark);
    }
  }
  showTop(open) {
    this.openTop = open;
    for (const o of this.items.values()) o.visible = this.visible(o);
    this.renderer.shadowMap.needsUpdate = true;
    this.reset();
  }
  restoreFloor() {
    const item = this.isolated;
    this.inContext = false;
    this.removeMark();
    this.selectedPart = null;
    this.partBox = null;
    if (this.sectionWalls) {
      this.sectionWalls.removeFromParent();
      this.sectionWalls.geometry.dispose();
      this.sectionWalls.material.dispose();
      this.sectionWalls = null;
    }
    if (!item) return;
    item.geometry.dispose();
    item.geometry = item.userData.whole;
    item.material = item.userData.lit;
    for (const o of this.items.values()) o.visible = this.visible(o);
    this.isolated = null;
    this.renderer.shadowMap.needsUpdate = true;
  }
  floor(
    id,
    choice,
    path = null,
    { context = false, retain = false, nearby = false, structure = null } = {},
  ) {
    if (this.game || this.walker?.walking) this.fly(false);
    this.restoreFloor();
    const item = this.items.get(id);
    if (!item) return;
    if (choice === "court" || choice === "overlook") {
      const mass = structure?.landmarkMassing;
      if (!mass?.courtM) return;
      const [x, y] = mass.courtM;
      const pitch = structure.evidence.pitchM;
      const overlook = choice === "overlook";
      // Keep the complete authoritative mesh intact. Both camera positions
      // are inside the measured opening, under the lantern.
      const point = (a, b, c) =>
        new T.Vector3(a, b, c).applyMatrix4(item.matrix);
      const eye = overlook
        ? point(x * 0.38, -y * 0.35, pitch * structure.plan.levels - 0.65)
        : point(-x / 2 - mass.loopM * 0.74, -y * 0.43, 1.86);
      const target = overlook
        ? point(0, 0, pitch * 0.68)
        : point(x * 0.08, 0, pitch * 0.93);
      this.autoFrame = null;
      this.fly(false);
      this.camera.position.copy(eye);
      this.controls.target.copy(target);
      this.controls.update();
      this.draw();
      return;
    }
    if (choice === "all") {
      if (structure?.landmarkMassing) {
        // An indoor or top-down viewing direction hides the main facade.
        this.fly(false);
        const front = new T.Vector3(0.65, -1, 0.54).transformDirection(
          item.matrix,
        );
        this.frameScene(new T.Box3().setFromObject(item), front, 1.15);
      } else this.focus(id);
      this.draw();
      return;
    }
    const raw = this.snapshot.meshes.find(
      (m) => m.meshId === item.userData.meshId,
    );
    const node = this.records?.get(id + "::" + path);
    const room = node?.room;
    const local =
      !context && !nearby && room && roomSection(raw, room, node.windows);
    const indices = local?.indices || [],
      parts = local?.parts || [];
    const level = path?.split("/")[0];
    const section = nearby && /^level\d+\//.test(path) ? level : null;
    this.inContext = context || !!section;
    const selected = [];
    if (local) {
      this.selectedPart = path;
    } else if (path && raw.components) {
      this.selectedPart = path;
      const spans = Object.entries(raw.components.spans)
        .filter(
          ([k]) =>
            k === path ||
            k.startsWith((section || path) + "/") ||
            (room && k.startsWith(level + "/slab")),
        )
        .sort((a, b) => a[1][0] - b[1][0]);
      let slot = 0;
      for (const [k, [start, n]] of spans) {
        for (let pos = start; pos < start + n;) {
          while (raw.parts[slot].first + raw.parts[slot].count <= pos) slot++;
          const group = raw.parts[slot];
          const end = Math.min(start + n, group.first + group.count);
          parts.push({ ...group, first: indices.length, count: end - pos });
          for (; pos < end; pos++) {
            indices.push(raw.indices[pos]);
            if (k === path || k.startsWith(path + "/"))
              selected.push(raw.indices[pos]);
          }
        }
      }
    } else
      for (const part of raw.parts) {
        if (!part.name.startsWith("level" + choice + "/")) continue;
        parts.push({ ...part, first: indices.length });
        for (let i = part.first; i < part.first + part.count; i++)
          indices.push(raw.indices[i]);
      }
    if (!parts.length) return;
    const attached = attachedTo(
      this.records,
      id,
      section || path || "level" + choice,
    );
    const architecture = this.records?.get(id)?.geometry?.architecture;
    const levelIndex = Number(/^level(\d+)$/.exec(path)?.[1] || choice);
    const plate =
      !context && levelIndex && architecture?.infill ? new T.Box3() : null;
    if (!context || section) {
      for (const o of this.items.values())
        o.visible = o === item || attached.has(o.name);
      item.userData.whole = item.geometry;
      item.userData.lit = item.material;
      item.material = item.userData.normal;
      item.geometry = geometry(local || { ...raw, indices, parts });
      if (local) item.geometry.userData.roomVertices = local.byVertex;
      this.isolated = item;
      if (plate) {
        this.sectionWalls = sectionWalls(raw, architecture, levelIndex);
        if (this.sectionWalls) {
          this.sectionWalls.matrixAutoUpdate = false;
          this.sectionWalls.matrix.copy(item.matrix);
          this.scene.add(this.sectionWalls);
          this.sectionWalls.geometry.computeBoundingBox();
          plate.union(this.sectionWalls.geometry.boundingBox);
        }
      }
    }
    const box = new T.Box3();
    const attr = item.geometry.getAttribute("position"),
      v = new T.Vector3();
    for (const i of selected.length ? selected : indices) {
      v.fromBufferAttribute(attr, i);
      plate?.expandByPoint(v);
      box.expandByPoint(v.applyMatrix4(item.matrix));
    }
    if (room || level === path)
      for (const key of attachedTo(this.records, id, path))
        if (this.items.has(key)) box.expandByObject(this.items.get(key));
    this.partBox = box;
    if (this.inContext) this.markBox(box);
    this.renderer.shadowMap.needsUpdate = true;
    if (nearby && !retain) {
      const around = box.clone();
      if (section) {
        // A horizontal section keeps the roof and upper floors out of the way.
        for (const i of indices)
          around.expandByPoint(
            v.fromBufferAttribute(attr, i).applyMatrix4(item.matrix),
          );
        const radius = Math.max(
          1.4,
          box.getSize(new T.Vector3()).length() * 1.1,
        );
        const focus = box.clone().expandByScalar(radius);
        around.intersect(focus);
      } else {
        around.expandByObject(item);
        const radius = Math.max(
          0.95,
          box.getSize(new T.Vector3()).length() * 0.85,
        );
        around.intersect(box.clone().expandByScalar(radius));
      }
      this.frameScene(around, new T.Vector3(0.26, -0.85, 0.74), 1.25);
    } else if (local && !retain) {
      // Approach from inside, keeping linked windows in the background.
      const [x0, y0, x1, y1] = room.boundsM;
      const across = y1 - y0 > x1 - x0 === this.camera.aspect > 1;
      const dir = new T.Vector3(
        (local.sides.has(2) && !local.sides.has(0) ? -1 : 1) *
          (across ? 0.61 : 0.23),
        (local.sides.has(1) && !local.sides.has(3) ? 1 : -1) *
          (across ? 0.23 : 0.61),
        1,
      ).transformDirection(item.matrix);
      this.frameScene(box, dir, 1.14);
    } else if (plate && !retain && !attached.size) {
      // Fit the oriented floor, not the larger world-axis bounds of a
      // diagonal plot. Keep its long edge along the wider screen axis.
      const size = plate.getSize(new T.Vector3());
      const side = size.x > size.y !== this.camera.aspect > 1;
      const angle = side
        ? new T.Vector3(0.63, 0.09, 0.94)
        : new T.Vector3(0.09, -0.63, 0.94);
      this.frameScene(
        plate,
        angle.transformDirection(item.matrix),
        1.15,
        item.matrix,
      );
    } else if (!retain && !context) {
      // Tall partitions hide the furniture and playing surface behind them.
      const pitch = architecture?.evidence?.pitchM;
      const angle =
        levelIndex && pitch >= 5
          ? new T.Vector3(
              0.05,
              -Math.max(0.08, 1.25 / pitch),
              1,
            ).transformDirection(item.matrix)
          : new T.Vector3(0.22, -0.57, 0.84);
      this.frameScene(box, angle, 1.16);
    }
    this.draw();
  }
  street(city) {
    if (!this.snapshot) return;
    const street = this.snapshot.streetCamera;
    if (street && valid(street.eye, 3) && valid(street.target, 3)) {
      this.restoreFloor();
      this.fly(true);
      this.camera.position.fromArray(street.eye);
      this.controls.target.fromArray(street.target);
      this.camera.lookAt(this.controls.target);
      this.draw();
      return;
    }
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
    this.game?.mark();
    this.restoreFloor();
    this.autoFrame = null;
    if (!this.snapshot) return;
    const c = this.snapshot.camera;
    this.camera.up.fromArray(c.up);
    const direction = this.snapshot.stageDirection;
    if (this.snapshot.presentation === "room" && this.openTop) {
      this.frameScene(
        this.bounds,
        new T.Vector3(...(direction || [0.095, -1, 0.66])),
        1.08,
      );
    } else if (this.snapshot.presentation === "site") {
      this.frameScene(
        this.bounds,
        new T.Vector3(...(direction || [0.44, -1, 0.68])),
        1.09,
      );
    } else {
      this.camera.position.fromArray(c.eye);
      this.controls.target.fromArray(c.target);
      this.controls.update();
    }
    this.draw();
  }
  focus(id) {
    if (this.game || this.walker?.walking) this.fly(false);
    const [owner, part] = (id || "").split("::");
    if (part && part !== this.selectedPart)
      return this.floor(owner, null, part);
    const obj = this.items?.get(owner);
    let box = part && this.partBox ? this.partBox : new T.Box3();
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
    this.frameScene(box, dir, 1.3);
  }
  clear() {
    this.walker?.dispose();
    this.walker = null;
    this.game = null;
    this.interiorLight = null;
    this.pinChoices();
    this.fly(false);
    this.restoreFloor();
    this.epoch = (this.epoch || 0) + 1;
    this.snapshot = null;
    this.composer = null;
    this.host.parentElement.classList.remove("night", "dusk", "dawn");
    this.scene = null;
    this.prev = null;
    this.lastPick = null;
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
    const keepPart = retain ? this.lastPick : null;
    if (!retain || this.isolated) this.autoFrame = null;
    const open =
      retain && this.snapshot.presentation === s.presentation
        ? this.openTop
        : s.presentation === "room";
    this.clear();
    this.retainedPick = keepPart;
    this.openTop = open;
    const epoch = this.epoch;
    const keep = (obj) => {
      this.resources.add(obj);
      return obj;
    };
    check(s.format === "Preview-1", "未知预览协议");
    const scene = new T.Scene();
    scene.environment = this.env.texture;
    const game = isGameMap(s.gameMap) ? s.gameMap : null;
    const lighting = game?.time || s.lighting;
    const night = lighting === "night";
    const dusk = lighting === "dusk" || lighting === "sunset",
      dawn = s.lighting === "dawn";
    const ratio = Math.min(devicePixelRatio, game ? 1.35 : 2);
    if (ratio !== this.renderer.getPixelRatio())
      this.renderer.setPixelRatio(ratio);
    const room = s.presentation === "room";
    scene.environmentIntensity = night ? 0.18 : dusk ? 0.31 : room ? 0.59 : 0.6;
    if (game && (night || dusk))
      scene.environmentIntensity = night ? 0.29 : 0.47;
    this.host.parentElement.classList.toggle("night", night);
    this.host.parentElement.classList.toggle("dusk", dusk);
    this.host.parentElement.classList.toggle("dawn", dawn);
    if (night) scene.background = new T.Color(0x0a1026);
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
      map.wrapS = map.wrapT = T.RepeatWrapping;
      map.anisotropy = Math.min(
        this.renderer.capabilities.getMaxAnisotropy(),
        8,
      );
      map.flipY = false;
      tex.set(t.textureId, keep(map));
    }
    function channel(binding) {
      if (!binding) return null;
      const source = tex.get(binding.id);
      check(source && binding.texCoord === 0, "外部材质贴图缺失或坐标无效");
      // A single image may supply both colour data and linear channels.
      const map = keep(source.clone());
      map.colorSpace =
        binding.colorSpace === "sRGB" ? T.SRGBColorSpace : T.NoColorSpace;
      const wrap = {
        10497: T.RepeatWrapping,
        33071: T.ClampToEdgeWrapping,
        33648: T.MirroredRepeatWrapping,
      };
      const filter = {
        9728: T.NearestFilter,
        9729: T.LinearFilter,
        9984: T.NearestMipmapNearestFilter,
        9985: T.LinearMipmapNearestFilter,
        9986: T.NearestMipmapLinearFilter,
        9987: T.LinearMipmapLinearFilter,
      };
      const sampler = binding.sampler;
      map.wrapS = wrap[sampler.wrapS ?? 10497];
      map.wrapT = wrap[sampler.wrapT ?? 10497];
      map.magFilter = filter[sampler.magFilter ?? 9729];
      map.minFilter = filter[sampler.minFilter ?? 9987];
      map.needsUpdate = true;
      return map;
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
        if (!m.externalPbr && m.baseColor[3] < 1) {
          mat.transparent = true;
          mat.opacity = m.baseColor[3];
          mat.depthWrite = false;
        }
        if (valid(m.emissive, 3)) {
          mat.emissive.fromArray(m.emissive);
          mat.emissiveIntensity =
            night || dusk ? 1.65 : m.materialId === "work_light" ? 1 : 0.24;
        }
        if (m.externalPbr) {
          const { maps, alphaMode, alphaCutoff, doubleSided, extensions } =
            m.externalPbr;
          mat.map = channel(maps.baseColorTexture);
          mat.roughnessMap = mat.metalnessMap = channel(
            maps.metallicRoughnessTexture,
          );
          mat.normalMap = channel(maps.normalTexture);
          mat.normalScale.setScalar(maps.normalTexture?.scale ?? 1);
          mat.aoMap = channel(maps.occlusionTexture);
          mat.aoMapIntensity = maps.occlusionTexture?.strength ?? 1;
          mat.emissiveMap = channel(maps.emissiveTexture);
          mat.emissiveIntensity =
            extensions.KHR_materials_emissive_strength?.emissiveStrength ?? 1;
          mat.side = doubleSided ? T.DoubleSide : T.FrontSide;
          mat.transparent = alphaMode === "BLEND";
          mat.alphaTest = alphaMode === "MASK" ? alphaCutoff : 0;
          mat.opacity = alphaMode === "OPAQUE" ? 1 : m.baseColor[3];
        }
        if (m.materialId === "opal") mat.emissive.setRGB(2, 1.1, 0.5);
        return [m.materialId, mat];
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
      const obj = new T.Mesh(g, colors);
      obj.userData = {
        meshId: o.meshId,
        selectable: o.selectable,
        parts: lookup.get(o.meshId),
        normal: obj.material,
      };
      obj.name = o.objectId;
      obj.visible = this.visible(obj);
      obj.castShadow = obj.receiveShadow = true;
      obj.matrixAutoUpdate = false;
      obj.matrix.fromArray(o.worldMatrix);
      scene.add(obj);
      this.items.set(o.objectId, obj);
    }
    if (
      s.buildId &&
      s.layoutHints?.version === "LayoutHints-1" &&
      s.layoutHints.items.length
    ) {
      const unit = keep(new T.BoxGeometry());
      const outline = keep(new T.EdgesGeometry(unit));
      const tint = keep(
        new T.MeshBasicMaterial({
          color: 0x318e85,
          transparent: true,
          opacity: 0.145,
          depthWrite: false,
        }),
      );
      const stroke = keep(
        new T.LineBasicMaterial({
          color: 0x13645e,
          transparent: true,
          opacity: 0.58,
          depthWrite: false,
        }),
      );
      for (const hint of s.layoutHints.items) {
        if (
          !valid(hint.originM, 3) ||
          !valid(hint.sizeM, 3) ||
          !Number.isFinite(hint.yawRad)
        )
          continue;
        const proxy = new T.Mesh(unit, tint);
        proxy.add(new T.LineSegments(outline, stroke));
        proxy.position.fromArray(hint.originM);
        proxy.position.z += hint.sizeM[2] / 2;
        proxy.rotation.z = hint.yawRad;
        proxy.scale.fromArray(hint.sizeM);
        scene.add(proxy);
      }
    }
    const box = (this.bounds = new T.Box3().setFromObject(scene));
    const span = box.getSize(new T.Vector3()).length();
    const center = box.getCenter(new T.Vector3());
    // Keep the preview fill proportional to room height in compact interiors.
    // This does not write lights or material changes into the source scene.
    this.renderer.toneMapping = night ? T.NoToneMapping : T.NeutralToneMapping;
    this.renderer.toneMappingExposure = room ? 0.95 : 1;
    const windowLight =
      room && !s.buildId && roomLighting(scene, this.items, s, keep);
    if (s.pedestrianSite && !s.buildId) plazaLighting(this.items, keep);
    if (s.lighting === "reading" && !room) {
      const fill = Math.min(20, 0.26 * (box.max.z - box.min.z) ** 2);
      for (const y of [0.2, 0.5, 0.8]) {
        const lamp = keep(new T.PointLight(0xffce89, fill, 11));
        lamp.position.set(
          center.x,
          box.min.y + (box.max.y - box.min.y) * y,
          center.z,
        );
        scene.add(lamp);
      }
    }
    if (!game && (dusk || night)) {
      let n = 0;
      for (const o of this.items.values()) {
        if (!o.material.some((m) => m.emissive.getHex() > 0) || n === 8)
          continue;
        const rect = new T.Box3().setFromObject(o);
        const height = rect.max.z - rect.min.z;
        if (height > 8 || height < 1 || rect.max.x - rect.min.x > height * 0.6)
          continue;
        const light = keep(
          new T.PointLight(0xffb457, 1.9 * height * height, 2 * height),
        );
        rect.getCenter(light.position);
        light.position.z = rect.max.z - 0.23 * height;
        scene.add(light);
        n++;
      }
    }
    scene.add(
      night
        ? new T.HemisphereLight(0x8898ff, 0xce57ff, 0.5)
        : dusk
          ? new T.HemisphereLight(0xa7bde9, 0xcb9071, 0.69)
          : room
            ? new T.HemisphereLight(0xe3f4ff, 0xe9ded0, 1.0)
            : new T.HemisphereLight(0xfffaff, 0xdbc5ac, 0.78),
    );
    const sun = keep(
      night
        ? new T.DirectionalLight(0x87bfff, 1.35)
        : dusk
          ? new T.DirectionalLight(0xffba83, 1.42)
          : dawn
            ? new T.DirectionalLight(0xffd4a1, 2.2)
            : room
              ? new T.DirectionalLight(0xfff4df, windowLight ? 2.53 : 1.72)
              : new T.DirectionalLight(0xffefd1, 2.1),
    );
    sun.position
      .copy(center)
      .add(
        (dusk
          ? new T.Vector3(-1, -0.35, 0.37)
          : dawn
            ? new T.Vector3(1, -0.35, 0.5)
            : room
              ? windowLight || new T.Vector3(-0.28, -0.63, 1)
              : new T.Vector3(0.55, -0.47, 1)
        ).multiplyScalar(span),
      );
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
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.normalBias = (room ? 0.00033 : 0.001) * span;
    sun.shadow.bias = -0.00015;
    scene.add(sun, sun.target);
    const grid = new T.GridHelper(80, 80, 0xaabac1, 0xb6c4ca);
    grid.rotation.x = Math.PI / 2;
    grid.position.z = box.min.z - 0.008;
    grid.material.transparent = true;
    grid.material.opacity = 0.29;
    keep(grid.material);
    keep(grid.geometry);
    if (span < 80 && !s.presentation) scene.add(grid);
    this.renderer.shadowMap.needsUpdate = true;
    Object.assign(this.camera, {
      near: game ? Math.min(0.065, c.near) : c.near,
      far: game ? Math.max(c.far, span * 2.5) : c.far,
      fov: (c.fovY * 180) / Math.PI,
    });
    this.snapshot = s;
    this.reframe = !retain;
    this.scene = scene;
    if (game) {
      this.interiorLight = interiorLight(
        this.renderer,
        s,
        this.items,
        keep,
        sun,
      );
      this.game = new GameMap(this, game, sun, keep);
      scene.userData.interiorExposure = interiorExposure(s, this.items);
    } else if (night) {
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
    this.walker = this.game || sceneWalker(this);
    this.fit();
    return { ...identity(s), type: "FirstFrame" };
  }
  highlight(sid, id, context = false) {
    if (this.snapshot?.snapshotId !== sid) return false;
    if (id) this.game?.pause();
    const previouslyIsolated = !!this.isolated;
    this.restoreFloor();
    const retain = !!id && this.retainedPick === id;
    this.retainedPick = null;
    this.lastPick = id;
    const [owner, path] = (id || "").split("::");
    this.prev = this.items.get(owner);
    this.marked = this.prev
      ? [this.prev]
      : (this.groups?.get(owner) || [])
          .map((k) => this.items.get(k))
          .filter(Boolean);
    if (this.prev && !this.prev.visible && !this.isolated && !path) {
      this.openTop = false;
      this.prev.visible = true;
      this.renderer.shadowMap.needsUpdate = true;
    }
    if (path && this.prev) {
      this.floor(owner, null, path, {
        context: context || this.records?.get(id)?.landRegion,
        retain,
      });
    } else if (this.marked.length && owner !== "world") {
      if (previouslyIsolated && !retain) this.reset();
      const box = new T.Box3();
      for (const m of this.marked) box.expandByObject(m);
      this.markBox(box);
    } else if (previouslyIsolated) {
      this.reset();
    }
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
