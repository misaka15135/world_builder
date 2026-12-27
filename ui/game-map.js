import {
  ChevronDown,
  Footprints,
  MapPinned,
  MapPin,
  Pause,
  Play,
  RotateCcw,
  Route,
  Square,
  createElement,
} from "lucide";
import { Vector3 } from "three";
import { track, pointM } from "./game-route.js";
import { gameOptions } from "./game-plan.js";
import { WalkWorld, eyeHeight } from "./game-walk.js";
import { batchMap, mapLights, mapSky } from "./game-render.js";

const metres = (n) =>
  n < 1000 ? Math.round(n) + " m" : (n / 1000).toFixed(2) + " km";
const hour = gameOptions.time;
const icon = (source) => {
  const svg = createElement(source);
  svg.classList.add("lucide");
  svg.setAttribute("aria-hidden", true);
  return svg;
};
const button = (label, id) => {
  const el = document.createElement("button");
  if (id) el.id = id;
  el.type = "button";
  el.title = label;
  el.setAttribute("aria-label", label);
  return el;
};
function path(parent, css, d = "") {
  const el = document.createElementNS("http://www.w3.org/2000/svg", "path");
  el.setAttribute("class", css);
  el.setAttribute("d", d);
  parent.append(el);
  return el;
}
function line(points) {
  return "M" + points.map(([x, y]) => x + " " + y).join("L");
}

// At narrow aspect ratios adjacent districts can be closer than a button.
// Keep all targets clickable and use a leader when a number has to move.
function placePins(plan, pins) {
  const {
    clientWidth: w,
    clientHeight: h,
    offsetLeft: left,
    offsetTop: top,
  } = plan;
  if (!w || !h) return;
  const width = plan.parentElement.clientWidth;
  const height = plan.parentElement.clientHeight;
  const placed = [];
  for (const { pin, link, fx, fy } of pins) {
    const x = w * fx,
      y = h * fy;
    let dx = 0,
      dy = 0;
    for (let i = 0; i < 120; i++) {
      const r = 5 * Math.sqrt(i);
      dx =
        Math.max(
          11 - left,
          Math.min(width - 11 - left, x + r * Math.cos(2.4 * i)),
        ) - x;
      dy =
        Math.max(
          11 - top,
          Math.min(height - 11 - top, y + r * Math.sin(2.4 * i)),
        ) - y;
      if (placed.every(([a, b]) => Math.hypot(a - x - dx, b - y - dy) > 20))
        break;
    }
    placed.push([x + dx, y + dy]);
    pin.style.left = x + dx + "px";
    pin.style.top = y + dy + "px";
    link.hidden = Math.hypot(dx, dy) < 10;
    if (!link.hidden) {
      link.style.left = x + "px";
      link.style.top = y + "px";
      link.style.width = Math.hypot(dx, dy) + "px";
      link.style.transform = "rotate(" + Math.atan2(dy, dx) + "rad)";
    }
  }
}

// Project actual static mesh footprints, with world yaw, into one SVG path.
// Flat road/terrain meshes and small props are represented by other layers.
function buildings(items) {
  const v = new Vector3();
  let data = "";
  for (const item of items.values()) {
    const b = item.geometry.boundingBox;
    if (!b) continue;
    const [x, y, z] = b.getSize(v).toArray();
    const e = item.matrix.elements;
    const w = x * Math.hypot(e[0], e[1]),
      h = y * Math.hypot(e[4], e[5]);
    if (w < 6 || h < 6 || z * e[10] < 3 || w * h > 7500) continue;
    const { min, max } = b;
    const corners = [
      [min.x, min.y],
      [max.x, min.y],
      [max.x, max.y],
      [min.x, max.y],
    ];
    data +=
      line(
        corners.map(([x, y]) => {
          v.set(x, y, min.z).applyMatrix4(item.matrix);
          return [Math.round(v.x), Math.round(v.y)];
        }),
      ) + "Z";
  }
  return data;
}

function drawPlan(svg, map, items) {
  const [width, depth] = map.sizeM;
  svg.setAttribute("viewBox", "0 0 " + width + " " + depth);
  const g = svg.querySelector("g");
  g.setAttribute("transform", "translate(0 " + depth + ") scale(1 -1)");
  for (const poly of map.water || []) path(g, "gmWater", line(poly) + "Z");
  path(g, "gmBuildings", buildings(items));
  for (const road of map.roads || []) {
    const p = path(g, "gmRoad", line(road.pointsM));
    p.setAttribute(
      "stroke-width",
      Math.max(road.widthM, Math.max(width, depth) / 180),
    );
    if (["avenue", "viaduct", "bridge"].includes(road.kind))
      p.classList.add("major");
  }
  const outline = path(g, "gmPath outline");
  const route = path(g, "gmPath");
  const done = path(g, "gmPath done");
  return {
    setRoute(r) {
      const d = line(r.pointsM) + (r.loop ? "Z" : "");
      for (const p of [outline, route, done]) p.setAttribute("d", d);
    },
    progress(points) {
      done.setAttribute("d", points ? line(points) : "");
    },
  };
}

const panel = `
  <button id="gameMapToggle" type="button" aria-controls="gameMapBody">
    <b></b><span></span>
  </button>
  <div id="gameMapBody">
    <div class="gmChart">
      <div class="gmPlan">
        <svg class="gmRoads" aria-hidden="true"><g></g></svg>
        <svg class="gmCursor" aria-hidden="true" viewBox="0 0 24 24">
          <path d="M12 2L21 21L12 16L3 21Z" />
        </svg>
      </div>
      <span class="gmNorth" aria-hidden="true">N</span>
      <span class="gmScale" aria-hidden="true"></span>
      <span class="gmLabel" hidden></span>
    </div>
    <div class="gmArrival">
      <label class="gmPicker"><select id="gamePlace" aria-label="传送到地标"></select></label>
      <button type="button" id="gameWalk" aria-pressed="false" title="贴地步行，WASD 移动，右键环视，Shift 快走，再次点击切回飞行"></button>
    </div>
    <div class="gmTrip">
      <label class="gmPicker"><select id="gameRoute" aria-label="选择漫游路线"></select></label>
      <output id="gameDistance" for="gameProgress" aria-live="off"></output>
    </div>
    <input type="range" aria-label="路线进度" id="gameProgress" min="0" max="10000" value="0" />
  </div>
  <div class="gmActions">
    <button type="button" id="gamePlay"></button>
    <button type="button" id="gameSpeed" aria-label="切换行进速度" title="切换行进速度">1×</button>
    <button type="button" id="gameExit" title="退出路线并返回原视角 (Esc)" aria-label="退出路线"></button>
  </div>`;

export function isGameMap(m) {
  return (
    m?.version === "GameMap-1" &&
    Array.isArray(m.sizeM) &&
    m.sizeM.length === 2 &&
    m.sizeM.every((n) => Number.isFinite(n) && n > 0) &&
    Array.isArray(m.routes) &&
    Array.isArray(m.places)
  );
}

export class GameMap {
  constructor(port, map, sun, keep) {
    this.port = port;
    this.map = map;
    this.size = map.sizeM;
    this.tracks = map.routes.map(track).filter(Boolean);
    this.index = 0;
    this.distance = this.yaw = this.tilt = 0;
    this.speed = 1;
    this.batch = batchMap(port.scene, port.items, keep);
    this.sky = mapSky(port.scene, map, sun, keep);
    if (map.time === "night" || map.time === "sunset")
      this.lights = mapLights(
        port.scene,
        port.items,
        keep,
        map.time === "night",
      );
    const root = (this.root = document.createElement("section"));
    root.id = "gameMap";
    root.dataset.theme = map.theme;
    root.setAttribute("aria-label", "探索地图");
    root.innerHTML = panel;
    const find = (s) => root.querySelector(s);
    const toggle = find("#gameMapToggle");
    toggle.prepend(icon(MapPinned));
    toggle.append(icon(ChevronDown));
    this.title = find("#gameMapToggle b");
    this.subtitle = find("#gameMapToggle span");
    this.title.textContent = map.name;
    this.subtitle.textContent = hour[map.time] || "";
    const collapse = (hidden) => {
      root.classList.toggle("compact", hidden);
      toggle.setAttribute("aria-expanded", String(!hidden));
      toggle.title = hidden ? "展开路线图" : "收起路线图";
      find("#gameMapBody").hidden = hidden;
    };
    toggle.onclick = () => {
      collapse(!find("#gameMapBody").hidden);
      if (this.active || port.flying) this.focus();
    };
    root.onkeydown = (e) => {
      if (
        e.target === this.range ||
        (e.code === "Escape" && !e.target.matches("select"))
      )
        this.key(e);
    };
    collapse(port.host.clientHeight < 370 || port.host.clientWidth < 415);
    this.collapse = collapse;
    this.cursor = find(".gmCursor");
    const plan = find(".gmPlan");
    const [w, h] = this.size;
    plan.style.setProperty("--ratio", w / h);
    this.plan = drawPlan(find(".gmRoads"), map, port.items);
    this.walkButton = find("#gameWalk");
    this.walkButton.append(icon(Footprints), "步行");
    this.walkButton.hidden =
      !pointM(map.spawnM) ||
      !port.snapshot.objects.some((o) => o.objectId.startsWith("floor_"));
    this.walkButton.onclick = () => this.walk();
    this.places = map.places.filter(
      (p) => pointM(p.pointM) && pointM(p.lookAtM),
    );
    const select = (this.place = find("#gamePlace"));
    select.parentElement.prepend(icon(MapPin));
    select.add(new Option("传送到地标", ""));
    const interiors = document.createElement("optgroup");
    interiors.label = "已建室内";
    for (const o of port.snapshot.objects) {
      if (!o.interior || !o.selectable) continue;
      const name = port.records?.get(o.objectId)?.name || o.objectId;
      interiors.append(new Option("进入 · " + name, "@room:" + o.objectId));
    }
    if (interiors.childElementCount) select.append(interiors);
    const pins = [];
    this.places.forEach((p, i) => {
      const number = String(i + 1);
      select.add(new Option(number + " · " + p.name, p.id));
      const pin = button("传送到" + p.name);
      pin.textContent = number;
      pin.dataset.gamePlace = p.id;
      const link = document.createElement("span");
      link.className = "gmLeader";
      pins.push({ pin, link, fx: p.pointM[0] / w, fy: 1 - p.pointM[1] / h });
      const label = find(".gmLabel");
      pin.onmouseenter = pin.onfocus = () => {
        label.hidden = false;
        label.textContent = p.name;
      };
      pin.onmouseleave = pin.onblur = () => {
        label.hidden = true;
      };
      pin.onclick = () => this.jump(p);
      plan.append(link, pin);
    });
    if (pointM(map.spawnM)) {
      const [x, y, z] = map.spawnM;
      const start = this.tracks[0]?.pose(0);
      const spawn = {
        name: "出发点",
        id: "@spawn",
        pointM: map.spawnM,
        lookAtM: start
          ? start.target.map((v, i) => v - start.eye[i] + map.spawnM[i])
          : [x, y + 12, z],
      };
      this.places.push(spawn);
      select.add(new Option("回到出发点", spawn.id));
    }
    select.parentElement.hidden =
      !this.places.length && !interiors.childElementCount;
    select.onchange = () => {
      if (select.value.startsWith("@room:")) {
        const id = select.value.slice(6);
        this.mark();
        port.visitInterior?.(id);
        return;
      }
      const p = this.places.find((p) => p.id === select.value);
      if (p) this.jump(p);
    };
    const route = find("#gameRoute");
    route.parentElement.prepend(icon(Route));
    for (const t of this.tracks)
      route.add(
        new Option(
          t.route.name.startsWith(t.label)
            ? t.route.name
            : t.label + " · " + t.route.name,
          t.route.id,
        ),
      );
    route.onchange = () => {
      this.index = route.selectedIndex;
      this.distance = this.yaw = this.tilt = 0;
      this.plan.setRoute(this.current.route);
      if (this.active) {
        if (this.state === "arrived") this.change("paused");
        this.position();
        this.focus();
      }
      this.progress();
    };
    this.range = find("#gameProgress");
    this.range.oninput = () => {
      this.begin();
      this.change("paused");
      this.distance = (this.range.valueAsNumber / 10000) * this.current.length;
      this.position();
      this.progress();
    };
    this.label = find("#gameDistance");
    this.play = find("#gamePlay");
    this.play.onclick = () => this.toggle();
    const speed = find("#gameSpeed");
    speed.onclick = () => {
      this.speed = this.speed === 4 ? 1 : this.speed * 2;
      speed.textContent = this.speed + "×";
      if (this.active) this.focus();
    };
    this.stop = find("#gameExit");
    this.stop.append(icon(Square), "退出");
    this.stop.onclick = () => this.exit();
    this.change("idle");
    if (this.current) {
      this.plan.setRoute(this.current.route);
      this.progress();
    } else {
      this.range.hidden =
        find(".gmTrip").hidden =
        find(".gmActions").hidden =
          true;
    }
    this.pause = () => {
      if (this.state === "running") this.change("paused");
    };
    window.addEventListener("blur", this.pause);
    port.host.append(root);
    const scale = find(".gmScale");
    this.resize = new ResizeObserver(() => {
      placePins(plan, pins);
      const unit = plan.clientWidth / w;
      const step = [500, 200, 100, 50, 20, 10].find((n) => n * unit <= 47);
      scale.hidden = !unit || !step;
      if (!scale.hidden) {
        scale.textContent = step + " m";
        scale.style.width = Math.round(step * unit) + "px";
      }
    });
    this.resize.observe(plan);
  }

  get current() {
    return this.tracks[this.index];
  }
  get active() {
    return this.state !== "idle";
  }
  focus() {
    this.port.renderer.domElement.focus({ preventScroll: true });
  }
  frameOverview() {
    const { camera, controls, host } = this.port;
    if (this.root.classList.contains("compact") || !host.clientHeight) return;
    // Move the overview into the space left by the navigation controls.
    // The projection and raycaster stay symmetric for subsequent editing.
    const perPixel =
      (2 *
        Math.tan((camera.fov * Math.PI) / 360) *
        camera.position.distanceTo(controls.target)) /
      host.clientHeight;
    const forward = camera.getWorldDirection(new Vector3());
    const right = forward.clone().cross(camera.up).normalize();
    const up = right.clone().cross(forward);
    const offset = right
      .multiplyScalar(
        -Math.min(this.root.offsetWidth * 0.36, host.clientWidth * 0.077),
      )
      .addScaledVector(up, -host.clientHeight * 0.072)
      .multiplyScalar(perPixel);
    camera.position.add(offset);
    controls.target.add(offset);
    controls.update();
  }
  change(state) {
    if (this.state === state) return;
    cancelAnimationFrame(this.frame);
    this.state = this.root.dataset.state = state;
    const [symbol, name] = {
      running: [Pause, "暂停"],
      paused: [Play, "继续"],
      idle: [Play, "开始漫游"],
      arrived: [RotateCcw, "重播"],
    }[state];
    this.play.replaceChildren(icon(symbol), name);
    this.play.title = this.active ? name + " (空格)" : "沿所选路线自动行进";
    this.stop.hidden = !this.active;
    if (state === "running") {
      this.last = performance.now();
      this.frame = requestAnimationFrame((t) => this.step(t));
    }
  }
  progress() {
    const f = this.distance / this.current.length;
    this.range.value = Math.round(10000 * f);
    this.range.style.setProperty("--progress", 100 * f + "%");
    this.plan.progress(
      this.distance > 0 ? this.current.traversed(this.distance) : null,
    );
    const text =
      this.state === "arrived"
        ? "已到达"
        : this.active
          ? "余 " + metres(this.current.length - this.distance)
          : metres(this.current.length);
    if (text !== this.label.textContent) {
      this.label.textContent = text;
      this.range.setAttribute("aria-valuetext", text);
    }
  }
  mark(id = "") {
    this.place.value = id;
    for (const el of this.root.querySelectorAll("[data-game-place]"))
      el.setAttribute("aria-pressed", String(el.dataset.gamePlace === id));
  }
  stopWalking() {
    this.walking = false;
    this.walkButton.setAttribute("aria-pressed", "false");
  }
  enterInterior(id, level = 1) {
    const port = this.port;
    const obj = port.items.get(id);
    const room = port.snapshot.objects.find((o) => o.objectId === id)?.interior;
    if (!obj || !room) return false;
    port.restoreFloor();
    this.world ??= new WalkWorld(this.map, port.items, port.snapshot.objects);
    const pose = this.world.interiorLanding(obj, room, level);
    if (!pose) {
      port.floor(id, null, "level" + level);
      return false;
    }
    port.autoFrame = null;
    port.fly(true);
    port.camera.position.copy(pose.eye);
    port.controls.target.copy(pose.target);
    port.camera.lookAt(pose.target);
    this.collapse(true);
    this.walking = true;
    this.walkButton.setAttribute("aria-pressed", "true");
    port.onFly?.(true, false, true);
    port.draw();
    return true;
  }
  walk() {
    const port = this.port;
    if (this.walking) {
      port.fly(true);
      return;
    }
    port.restoreFloor();
    this.world ??= new WalkWorld(this.map, port.items, port.snapshot.objects);
    const eye = port.camera.position;
    let landing = this.world.landing(eye, 2.8);
    if (!landing) {
      const start = this.places.find((p) => p.id === "@spawn");
      const pose = new Vector3().fromArray(start.pointM);
      pose.z += eyeHeight;
      landing = this.world.landing(pose, 1);
      if (!landing) {
        this.walkButton.title = "出发点受阻，请先传送到其他地标";
        this.walkButton.focus();
        return;
      }
      this.jump(start);
    } else {
      const fov = port.flying ? port.camera.fov : 68;
      port.fly(true);
      port.camera.fov = fov;
      port.camera.updateProjectionMatrix();
    }
    port.controls.target.sub(eye).add(landing);
    eye.copy(landing);
    this.walking = true;
    this.walkButton.setAttribute("aria-pressed", "true");
    port.onFly?.(true, false, true);
    port.draw();
  }
  jump(p) {
    const port = this.port;
    const wasWalking = this.walking;
    port.restoreFloor();
    port.autoFrame = null;
    port.fly(true);
    const eye = port.camera.position.fromArray(p.pointM);
    eye.z += eyeHeight;
    const target = port.controls.target.fromArray(p.lookAtM);
    target.z += eyeHeight;
    if (Math.hypot(target.x - eye.x, target.y - eye.y) < 0.1) target.y += 10;
    // Project the actual silhouette from the surveyed street position.
    // The upper rim of a dome or antenna can be much closer than its centre.
    const landmark = port.items.get(p.object);
    if (landmark) {
      const dx = target.x - eye.x,
        dy = target.y - eye.y;
      const distance = Math.hypot(dx, dy);
      const v = new Vector3();
      const vertices = landmark.geometry.attributes.position;
      let low = Infinity,
        high = -Infinity;
      for (let i = 0; i < vertices.count; ++i) {
        v.fromBufferAttribute(vertices, i)
          .applyMatrix4(landmark.matrix)
          .sub(eye);
        const depth = (v.x * dx + v.y * dy) / distance;
        if (depth < 0.1) continue;
        const angle = Math.atan2(v.z, depth);
        low = Math.min(low, angle);
        high = Math.max(high, angle);
      }
      if (
        high - low > 0.78 ||
        high > Math.atan2(target.z - eye.z, distance) + 0.51
      ) {
        target.z = eye.z + Math.tan((low + high) / 2) * distance;
        port.camera.fov = Math.min(
          89,
          Math.max(68, ((high - low) * 1.16 * 180) / Math.PI),
        );
        port.camera.updateProjectionMatrix();
      }
    }
    port.camera.lookAt(target);
    this.mark(p.id);
    if (wasWalking) this.walk();
    port.draw();
  }
  begin() {
    if (this.active) return;
    const port = this.port;
    const { camera, controls } = port;
    this.returnTo = {
      eye: camera.position.clone(),
      target: controls.target.clone(),
      flying: port.flying,
      walking: this.walking,
      fov: camera.fov,
    };
    port.restoreFloor();
    port.fly(false);
    port.autoFrame = null;
    controls.enabled = false;
    this.mark();
    camera.fov = 68;
    camera.updateProjectionMatrix();
    port.onFly?.(false, true);
  }
  toggle() {
    if (this.state === "running") this.pause();
    else {
      this.begin();
      if (this.distance >= this.current.length) this.distance = 0;
      this.change("running");
      this.position();
    }
    this.focus();
    this.progress();
  }
  leave() {
    if (!this.active) return;
    this.change("idle");
    this.distance = this.yaw = this.tilt = 0;
    this.port.camera.fov = this.returnTo.fov;
    this.port.camera.updateProjectionMatrix();
    this.port.controls.enabled = true;
    this.port.onFly?.(false);
    this.progress();
  }
  exit() {
    if (!this.active) return;
    this.leave();
    const { eye, target, flying, fov, walking } = this.returnTo;
    this.port.camera.position.copy(eye);
    this.port.controls.target.copy(target);
    this.port.camera.lookAt(target);
    this.port.fly(flying);
    if (walking) this.walk();
    this.port.camera.fov = fov;
    this.port.camera.updateProjectionMatrix();
    this.port.draw();
  }
  key(e) {
    if (
      !this.active ||
      e.isComposing ||
      e.altKey ||
      e.ctrlKey ||
      e.metaKey ||
      !["Escape", "Space"].includes(e.code)
    )
      return false;
    e.preventDefault();
    if (!e.repeat) {
      if (e.code === "Space") this.toggle();
      else this.exit();
    }
    return true;
  }
  look(dx, dy) {
    this.yaw -= dx * 0.004;
    this.tilt = Math.max(-1, Math.min(1, this.tilt - dy * 0.004));
    this.position();
  }
  position() {
    const { camera, controls } = this.port;
    const { eye, target } = this.current.pose(this.distance);
    camera.position.fromArray(eye);
    const v = controls.target.fromArray(target).sub(camera.position);
    v.applyAxisAngle(camera.up, this.yaw);
    v.z = 10 * Math.tan(Math.atan(v.z / 10) + this.tilt);
    v.add(camera.position);
    camera.lookAt(v);
    this.port.draw();
  }
  step(time) {
    if (this.state !== "running") return;
    const dt = Math.max(0, Math.min(0.18, (time - this.last) / 1000));
    this.last = time;
    const { speed, length, route } = this.current;
    this.distance += speed * dt * this.speed;
    if (this.distance >= length) {
      if (route.loop) this.distance %= length;
      else {
        this.distance = length;
        this.change("arrived");
      }
    }
    if (this.port.drag === null) {
      const factor = Math.exp(-3.2 * dt);
      this.yaw = Math.atan2(Math.sin(this.yaw), Math.cos(this.yaw)) * factor;
      this.tilt *= factor;
    }
    this.position();
    this.progress();
    if (this.state === "running")
      this.frame = requestAnimationFrame((t) => this.step(t));
  }
  draw() {
    const { camera, controls, renderer } = this.port;
    this.batch(camera, renderer.shadowMap.needsUpdate);
    this.sky(camera);
    if (this.lights) this.lights.visible = !this.port.isolated;
    const isolated = !!this.port.isolated;
    if (this.root.hidden !== isolated) this.root.hidden = isolated;
    if (isolated) return;
    const [w, h] = this.size;
    const { x, y, z } = camera.position;
    const visible =
      x >= 0 && y >= 0 && x <= w && y <= h && z < Math.min(w, h) * 0.48;
    let nearby = null;
    let distance = Math.min(80, Math.min(w, h) * 0.09);
    if (visible && (this.active || this.port.flying)) {
      for (const place of this.places) {
        if (place.id === "@spawn") continue;
        const d = Math.hypot(x - place.pointM[0], y - place.pointM[1]);
        if (d < distance) {
          nearby = place;
          distance = d;
        }
      }
    }
    const title = nearby?.name || this.map.name;
    const subtitle = nearby
      ? distance < 3
        ? "已抵达"
        : metres(distance)
      : hour[this.map.time] || "";
    if (this.title.textContent !== title) this.title.textContent = title;
    if (this.subtitle.textContent !== subtitle)
      this.subtitle.textContent = subtitle;
    this.cursor.style.display = visible ? "" : "none";
    if (!visible) return;
    const angle = Math.atan2(controls.target.x - x, controls.target.y - y);
    this.cursor.style.left = (100 * x) / w + "%";
    this.cursor.style.top = 100 - (100 * y) / h + "%";
    this.cursor.style.transform =
      "translate(-50%,-50%) rotate(" + angle + "rad)";
  }
  dispose() {
    this.leave();
    this.resize.disconnect();
    window.removeEventListener("blur", this.pause);
    this.root.remove();
  }
}
