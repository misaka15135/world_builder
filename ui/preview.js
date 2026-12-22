import * as T from "three";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { Sky } from "three/addons/objects/Sky.js";

const CAMPUS_FACADE_IDS = new Set([
  "lib_glass",
  "lib_granite",
  "dorm_facade",
  "dorm_base",
  "teaching_facade",
  "college_facade",
  "canteen_facade",
]);

const CAMPUS_BUMP_SCALE = {
  lib_glass: 0.22,
  lib_granite: 0.3,
  dorm_facade: 0.34,
  dorm_base: 0.32,
  teaching_facade: 0.28,
  college_facade: 0.3,
  windtunnel_metal: 0.26,
  canteen_facade: 0.28,
  plaza_granite: 0.24,
  roof_slab: 0.22,
  campus_road: 0.16,
};

function createWaterNormalTexture() {
  const N = 256;
  const h = new Float32Array(N * N);
  const waves = [
    [2, 3, 0.32, 0.4],
    [-3, 2, 0.26, 1.7],
    [5, -4, 0.18, 2.9],
    [-6, -5, 0.14, 0.8],
    [9, 7, 0.08, 4.1],
    [-11, 8, 0.06, 5.2],
  ];
  for (let y = 0; y < N; y++) {
    const v = (y / N) * Math.PI * 2;
    for (let x = 0; x < N; x++) {
      const u = (x / N) * Math.PI * 2;
      let val = 0;
      for (const [kx, ky, amp, ph] of waves) {
        val += Math.sin(kx * u + ky * v + ph) * amp;
      }
      h[y * N + x] = val;
    }
  }
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = N;
  const ctx = canvas.getContext("2d");
  const img = ctx.createImageData(N, N);
  const d = img.data;
  const strength = 2.6;
  for (let y = 0; y < N; y++) {
    const ym = (y + N - 1) % N;
    const yp = (y + 1) % N;
    for (let x = 0; x < N; x++) {
      const xm = (x + N - 1) % N;
      const xp = (x + 1) % N;
      const dx = (h[y * N + xp] - h[y * N + xm]) * strength;
      const dy = (h[yp * N + x] - h[ym * N + x]) * strength;
      const inv = 1 / Math.hypot(dx, dy, 1);
      const o = (y * N + x) * 4;
      d[o] = Math.round((-dx * inv * 0.5 + 0.5) * 255);
      d[o + 1] = Math.round((-dy * inv * 0.5 + 0.5) * 255);
      d[o + 2] = Math.round((inv * 0.5 + 0.5) * 255);
      d[o + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  const tex = new T.CanvasTexture(canvas);
  tex.wrapS = tex.wrapT = T.RepeatWrapping;
  tex.repeat.set(5, 5);
  tex.flipY = false;
  return tex;
}

function createNightSkyDome(center, radius, keep) {
  const g = keep(new T.SphereGeometry(radius, 32, 20));
  const m = keep(
    new T.ShaderMaterial({
      side: T.BackSide,
      depthWrite: false,
      fog: false,
      uniforms: {
        uZenith: { value: new T.Color(0x04091b) },
        uMid: { value: new T.Color(0x0b1838) },
        uHorizon: { value: new T.Color(0x162b54) },
      },
      vertexShader: `
        varying vec3 vDir;
        void main() {
          vDir = normalize(position);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform vec3 uZenith;
        uniform vec3 uMid;
        uniform vec3 uHorizon;
        varying vec3 vDir;
        void main() {
          float h = clamp(vDir.z, 0.0, 1.0);
          vec3 col = mix(uHorizon, uMid, smoothstep(0.0, 0.28, h));
          col = mix(col, uZenith, smoothstep(0.22, 0.85, h));
          gl_FragColor = vec4(col, 1.0);
        }
      `,
    }),
  );
  const mesh = new T.Mesh(g, m);
  mesh.position.copy(center);
  mesh.frustumCulled = false;
  return mesh;
}

function deriveCampusMaps(sourceTex, matId, keep) {
  const img = sourceTex?.image;
  if (!img || !img.width || !img.height) return {};
  const S = 256;
  const c = document.createElement("canvas");
  c.width = c.height = S;
  const ctx = c.getContext("2d");
  ctx.drawImage(img, 0, 0, S, S);
  const src = ctx.getImageData(0, 0, S, S).data;
  const result = {};

  if (CAMPUS_BUMP_SCALE[matId]) {
    const bc = document.createElement("canvas");
    bc.width = bc.height = S;
    const bctx = bc.getContext("2d");
    const bimg = bctx.createImageData(S, S);
    const bd = bimg.data;
    for (let i = 0; i < src.length; i += 4) {
      const lum = Math.round(
        0.299 * src[i] + 0.587 * src[i + 1] + 0.114 * src[i + 2],
      );
      bd[i] = bd[i + 1] = bd[i + 2] = lum;
      bd[i + 3] = 255;
    }
    bctx.putImageData(bimg, 0, 0);
    const btex = keep(new T.CanvasTexture(bc));
    btex.wrapS = btex.wrapT = T.RepeatWrapping;
    btex.flipY = false;
    result.bumpMap = btex;
    result.bumpScale = CAMPUS_BUMP_SCALE[matId];
  }

  if (CAMPUS_FACADE_IDS.has(matId)) {
    let preLit = 0;
    for (let i = 0; i < src.length; i += 16) {
      const r = src[i],
        g = src[i + 1],
        b = src[i + 2];
      if (r > 195 && g > 155 && r - b > 30) preLit++;
    }
    const isNightBaked = preLit > 80;
    const ec = document.createElement("canvas");
    ec.width = ec.height = S;
    const ectx = ec.getContext("2d");
    const eimg = ectx.createImageData(S, S);
    const ed = eimg.data;
    const hash = (gx, gy, salt) => {
      const v = Math.sin(gx * 127.1 + gy * 311.7 + salt * 74.7) * 43758.5453;
      return v - Math.floor(v);
    };
    const salt = matId.length * 13.7 + matId.charCodeAt(0);
    for (let y = 0; y < S; y++) {
      for (let x = 0; x < S; x++) {
        const i = (y * S + x) * 4;
        const r = src[i],
          g = src[i + 1],
          b = src[i + 2];
        let er = 0,
          eg = 0,
          eb = 0;
        if (isNightBaked) {
          const lum = 0.299 * r + 0.587 * g + 0.114 * b;
          if (lum > 142 && (r > 165 || b > 165)) {
            er = r;
            eg = g;
            eb = b;
          }
        } else {
          const lum = 0.299 * r + 0.587 * g + 0.114 * b;
          const isGlass = b > r + 14 && lum < 142 && lum > 24;
          if (isGlass) {
            // Keep clean mullion borders dark around every glowing glass pane
            const cellW = matId === "dorm_facade" ? 64 : 32;
            const cellH = 64;
            const lx = x % cellW;
            const ly = y % cellH;
            const inFrame = lx >= 4 && lx < cellW - 4 && ly >= 10 && ly < cellH - 6;
            if (inFrame) {
              const gx = Math.floor(x / cellW);
              const gy = Math.floor(y / cellH);
              const p = hash(gx, gy, salt);
              const litRate =
                matId === "lib_glass"
                  ? 0.44
                  : matId === "canteen_facade"
                    ? 0.68
                    : 0.46;
              if (p < litRate) {
                const warm = hash(gx + 19, gy + 7, salt);
                if (warm < 0.55) {
                  er = 250;
                  eg = 198;
                  eb = 112;
                } else if (warm < 0.85) {
                  er = 238;
                  eg = 176;
                  eb = 94;
                } else {
                  er = 212;
                  eg = 224;
                  eb = 242;
                }
              }
            }
          }
        }
        ed[i] = er;
        ed[i + 1] = eg;
        ed[i + 2] = eb;
        ed[i + 3] = 255;
      }
    }
    ectx.putImageData(eimg, 0, 0);
    const etex = keep(new T.CanvasTexture(ec));
    etex.colorSpace = T.SRGBColorSpace;
    etex.wrapS = etex.wrapT = T.RepeatWrapping;
    etex.flipY = false;
    result.windowGlowMap = etex;
    result.isNightBaked = isNightBaked;
  }
  return result;
}

function applyGrassAntiTiling(mat) {
  mat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nvarying vec3 vWbWorldPos;")
      .replace(
        "#include <begin_vertex>",
        "#include <begin_vertex>\nvWbWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;",
      );
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\nvarying vec3 vWbWorldPos;")
      .replace(
        "#include <map_fragment>",
        `#include <map_fragment>
        float wbMacro = sin(vWbWorldPos.x * 0.013 + 0.5) * cos(vWbWorldPos.y * 0.011 - 0.3) * 0.09
          + sin((vWbWorldPos.x * 0.007 - vWbWorldPos.y * 0.009) + 1.4) * 0.06
          + cos((vWbWorldPos.x * 0.029 + vWbWorldPos.y * 0.023)) * 0.035;
        diffuseColor.rgb *= vec3(1.0 + wbMacro * 0.85, 1.0 + wbMacro, 1.0 + wbMacro * 0.55);`,
      );
  };
}

function createStarfield(center, radius, keep) {
  const count = 900;
  const pos = new Float32Array(count * 3);
  const col = new Float32Array(count * 3);
  let seed = 20050520;
  const rnd = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  for (let i = 0; i < count; i++) {
    const theta = rnd() * Math.PI * 2;
    const z = 0.06 + rnd() * 0.94;
    const rxy = Math.sqrt(Math.max(0, 1 - z * z));
    const dist = radius * (0.88 + rnd() * 0.12);
    pos[i * 3] = center.x + Math.cos(theta) * rxy * dist;
    pos[i * 3 + 1] = center.y + Math.sin(theta) * rxy * dist;
    pos[i * 3 + 2] = center.z + z * dist;
    const b = 0.55 + rnd() * 0.45;
    const tint = rnd();
    col[i * 3] = b * (tint > 0.7 ? 1.0 : 0.85);
    col[i * 3 + 1] = b * 0.92;
    col[i * 3 + 2] = b * (tint < 0.4 ? 1.0 : 0.88);
  }
  const g = keep(new T.BufferGeometry());
  g.setAttribute("position", new T.BufferAttribute(pos, 3));
  g.setAttribute("color", new T.BufferAttribute(col, 3));
  const m = keep(
    new T.PointsMaterial({
      size: 28,
      sizeAttenuation: true,
      vertexColors: true,
      transparent: true,
      opacity: 0.92,
      depthWrite: false,
      fog: false,
    }),
  );
  const pts = new T.Points(g, m);
  pts.frustumCulled = false;
  return pts;
}

const CAMPUS_MOODS = {
  day: {
    turbidity: 1.5,
    rayleigh: 2.65,
    mieCoefficient: 0.0022,
    mieDirectionalG: 0.78,
    elevation: 28,
    azimuth: 132,
    exposure: 0.84,
    sunColor: 0xfff3dc,
    sunIntensity: 3.15,
    hemiSky: 0x99ccff,
    hemiGround: 0x6f7d64,
    hemiIntensity: 0.62,
    envIntensity: 0.52,
    fogColor: 0xbfdcf5,
    fogDensity: 0.00014,
    waterColor: 0x165a72,
    waterEnv: 1.9,
    bloom: null,
  },
  sunset: {
    turbidity: 7.5,
    rayleigh: 3.8,
    mieCoefficient: 0.0065,
    mieDirectionalG: 0.88,
    elevation: 3.8,
    azimuth: 108,
    exposure: 0.78,
    sunColor: 0xff9b4a,
    sunIntensity: 3.65,
    hemiSky: 0x8aa2d8,
    hemiGround: 0x5c3d2c,
    hemiIntensity: 0.58,
    envIntensity: 0.72,
    fogColor: 0xe6a16e,
    fogDensity: 0.00022,
    waterColor: 0x1a3e54,
    waterEnv: 2.35,
    bloom: { strength: 0.18, radius: 0.42, threshold: 0.88 },
  },
  night: {
    turbidity: 10.0,
    rayleigh: 0.3,
    mieCoefficient: 0.002,
    mieDirectionalG: 0.6,
    elevation: -8,
    azimuth: 210,
    exposure: 0.98,
    sunColor: 0x76a2eb,
    sunIntensity: 0.82,
    hemiSky: 0x1e335e,
    hemiGround: 0x0c101b,
    hemiIntensity: 0.42,
    envIntensity: 0.32,
    fogColor: 0x09132a,
    fogDensity: 0.00021,
    waterColor: 0x071528,
    waterEnv: 1.55,
    bloom: { strength: 0.34, radius: 0.48, threshold: 0.72 },
  },
};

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
    this.controls.addEventListener("start", () => {
      this._glide = null;
    });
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
    if (on) this.setAutoOrbit(false);
    this.flying = !!on && !!this.snapshot;
    this.controls.enabled = !this.flying;
    this.onFly?.(this.flying);
    if (this.flying) this.renderer.domElement.focus({ preventScroll: true });
    else if (this.snapshot) this.controls.update();
  }
  setAutoOrbit(on) {
    const active = !!on && !!this.snapshot && !this.flying;
    this.autoOrbit = active;
    this.controls.autoRotate = active;
    this.controls.autoRotateSpeed = 0.65;
    this.controls.enableDamping = active;
    this.controls.dampingFactor = 0.06;
    this.onAutoOrbit?.(active);
    if (active) this._ensureLoop();
  }
  flyTo(eye, target, fovY = null, ms = 900) {
    if (!this.snapshot) return;
    this.fly(false);
    this.restoreFloor();
    const toEye = new T.Vector3().fromArray(eye);
    const toTarget = new T.Vector3().fromArray(target);
    const toFov = fovY ? (fovY * 180) / Math.PI : this.camera.fov;
    if (ms <= 0) {
      this._glide = null;
      this.camera.position.copy(toEye);
      this.controls.target.copy(toTarget);
      this.camera.fov = toFov;
      this.camera.updateProjectionMatrix();
      this.controls.update();
      this.draw();
      return;
    }
    this._glide = {
      start: performance.now(),
      ms,
      fromEye: this.camera.position.clone(),
      toEye,
      fromTarget: this.controls.target.clone(),
      toTarget,
      fromFov: this.camera.fov,
      toFov,
    };
    this._ensureLoop();
  }
  _ensureLoop() {
    if (this._loop || !this.scene) return;
    this._loopTime = performance.now();
    const step = (now) => {
      this._loop = 0;
      if (!this.scene) return;
      const dt = Math.min(0.05, Math.max(0.001, (now - this._loopTime) / 1000));
      this._loopTime = now;
      let dirty = false;
      if (this._waterNormal) {
        this._waterNormal.offset.x = (this._waterNormal.offset.x + dt * 0.014) % 1;
        this._waterNormal.offset.y = (this._waterNormal.offset.y + dt * 0.009) % 1;
        dirty = true;
      }
      if (this._glide) {
        const g = this._glide;
        const u = Math.min(1, (now - g.start) / g.ms);
        const e = u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
        this.camera.position.lerpVectors(g.fromEye, g.toEye, e);
        this.controls.target.lerpVectors(g.fromTarget, g.toTarget, e);
        this.camera.fov = g.fromFov + (g.toFov - g.fromFov) * e;
        this.camera.updateProjectionMatrix();
        this.controls.update();
        if (u >= 1) this._glide = null;
        dirty = true;
      } else if (this.autoOrbit && !this.flying) {
        this.controls.update();
        dirty = true;
      }
      if (dirty) this.draw();
      if (this._waterNormal || this._glide || this.autoOrbit) {
        this._loop = requestAnimationFrame(step);
      }
    };
    this._loop = requestAnimationFrame(step);
  }
  setMood(mood) {
    const ctx = this._campus;
    if (!ctx || !CAMPUS_MOODS[mood]) return;
    const cfg = CAMPUS_MOODS[mood];
    ctx.mood = mood;
    const isNight = mood === "night";
    const isSunset = mood === "sunset";
    this.host.parentElement.classList.toggle("night", isNight);

    const phi = T.MathUtils.degToRad(90 - cfg.elevation);
    const theta = T.MathUtils.degToRad(cfg.azimuth);
    const sunDir = new T.Vector3(
      Math.sin(phi) * Math.cos(theta),
      Math.sin(phi) * Math.sin(theta),
      Math.cos(phi),
    );
    const u = ctx.sky.material.uniforms;
    u.turbidity.value = cfg.turbidity;
    u.rayleigh.value = cfg.rayleigh;
    u.mieCoefficient.value = cfg.mieCoefficient;
    u.mieDirectionalG.value = cfg.mieDirectionalG;
    u.sunPosition.value.copy(sunDir);
    u.up.value.set(0, 0, 1);

    ctx.sky.visible = !isNight;
    if (ctx.nightDome) ctx.nightDome.visible = isNight;

    if (ctx.skyEnvRT) ctx.skyEnvRT.dispose();
    const envScene = new T.Scene();
    if (isNight) {
      const nd = createNightSkyDome(new T.Vector3(), 100, (x) => x);
      envScene.add(nd);
      const pm = new T.PMREMGenerator(this.renderer);
      ctx.skyEnvRT = pm.fromScene(envScene, 0.03);
      nd.geometry.dispose();
      nd.material.dispose();
      pm.dispose();
    } else {
      const envSky = new Sky();
      envSky.scale.setScalar(100);
      const eu = envSky.material.uniforms;
      eu.turbidity.value = cfg.turbidity;
      eu.rayleigh.value = cfg.rayleigh;
      eu.mieCoefficient.value = cfg.mieCoefficient;
      eu.mieDirectionalG.value = cfg.mieDirectionalG;
      eu.sunPosition.value.copy(sunDir);
      eu.up.value.set(0, 0, 1);
      envScene.add(envSky);
      const pm = new T.PMREMGenerator(this.renderer);
      ctx.skyEnvRT = pm.fromScene(envScene, 0.028);
      envSky.geometry.dispose();
      envSky.material.dispose();
      pm.dispose();
    }
    this.scene.environment = ctx.skyEnvRT.texture;
    this.scene.environmentIntensity = cfg.envIntensity;

    this.renderer.toneMapping = T.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = cfg.exposure;
    ctx.sun.color.setHex(cfg.sunColor);
    ctx.sun.intensity = cfg.sunIntensity;
    const lightDir = sunDir.clone();
    if (lightDir.z < 0.25) lightDir.z = 0.42;
    lightDir.normalize();
    ctx.sun.position.copy(ctx.center).addScaledVector(lightDir, ctx.span * 1.15);
    ctx.hemi.color.setHex(cfg.hemiSky);
    ctx.hemi.groundColor.setHex(cfg.hemiGround);
    ctx.hemi.intensity = cfg.hemiIntensity;
    this.scene.fog = new T.FogExp2(cfg.fogColor, cfg.fogDensity);
    if (ctx.stars) ctx.stars.visible = isNight;

    if (ctx.waterMat) {
      ctx.waterMat.color.setHex(cfg.waterColor);
      ctx.waterMat.envMapIntensity = cfg.waterEnv;
      ctx.waterMat.needsUpdate = true;
    }

    for (const info of ctx.facades) {
      const m = info.mat;
      if (isNight) {
        m.color.setHex(info.isNightBaked ? 0xd0d6e4 : 0x3b4456);
        m.emissive.setRGB(1.0, 0.88, 0.66);
        m.emissiveMap = info.windowGlowMap || null;
        m.emissiveIntensity = info.id === "lib_glass" ? 1.05 : 1.25;
      } else if (isSunset) {
        m.color.setHex(info.isNightBaked ? 0xc0b0a0 : 0xffffff);
        m.emissive.setRGB(1.0, 0.78, 0.45);
        m.emissiveMap = info.windowGlowMap || null;
        m.emissiveIntensity = info.id === "lib_glass" ? 0.16 : 0.14;
      } else {
        m.color.copy(info.baseColor);
        m.emissive.setRGB(0, 0, 0);
        m.emissiveMap = null;
        m.emissiveIntensity = 0;
      }
      m.needsUpdate = true;
    }
    if (ctx.lampMat) {
      ctx.lampMat.emissive.setHex(
        isNight ? 0xffd27a : isSunset ? 0xffc66e : 0xaa9a74,
      );
      ctx.lampMat.emissiveIntensity = isNight ? 2.4 : isSunset ? 1.2 : 0.18;
      ctx.lampMat.needsUpdate = true;
    }
    if (ctx.skybridgeMat) {
      ctx.skybridgeMat.emissive.setHex(
        isNight ? 0x6ea8d8 : isSunset ? 0x8a6a4a : 0x000000,
      );
      ctx.skybridgeMat.emissiveIntensity = isNight ? 0.65 : isSunset ? 0.25 : 0;
    }

    if (ctx.composer) {
      ctx.composer.dispose();
      ctx.composer = null;
    }
    this.composer = null;
    if (
      cfg.bloom &&
      !this.snapshot?.buildId &&
      this.renderer.extensions.has("EXT_color_buffer_float")
    ) {
      const composer = new EffectComposer(this.renderer);
      composer.renderTarget1.samples = 2;
      composer.renderTarget2.samples = 2;
      composer.addPass(new RenderPass(this.scene, this.camera));
      composer.addPass(
        new UnrealBloomPass(
          new T.Vector2(512, 384),
          cfg.bloom.strength,
          cfg.bloom.radius,
          cfg.bloom.threshold,
        ),
      );
      composer.addPass(new OutputPass());
      ctx.composer = composer;
      this.composer = composer;
    }
    this.renderer.shadowMap.needsUpdate = true;
    this.fit();
    this.onMood?.(mood);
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
    this.setAutoOrbit(false);
    if (this._loop) {
      cancelAnimationFrame(this._loop);
      this._loop = 0;
    }
    this._glide = null;
    this._waterNormal = null;
    if (this._campus) {
      this._campus.skyEnvRT?.dispose();
      this._campus.composer?.dispose();
      this._campus = null;
    }
    this.renderer.toneMapping = T.NoToneMapping;
    this.renderer.toneMappingExposure = 1.0;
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
    const isCampus =
      s.lighting === "campus_day" ||
      s.lighting === "campus_sunset" ||
      !!s.campusMood;
    const campusMood =
      s.campusMood ||
      (s.lighting === "campus_sunset"
        ? "sunset"
        : s.lighting === "night"
          ? "night"
          : "day");
    const night = !isCampus && s.lighting === "night";
    scene.environmentIntensity = night ? 0.16 : 0.6;
    this.host.parentElement.classList.toggle(
      "night",
      night || campusMood === "night",
    );
    if (night) scene.background = new T.Color(0x091024);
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
    const campusFacades = [];
    let campusWaterMat = null;
    let campusLampMat = null;
    let campusSkybridgeMat = null;
    let waterNormal = null;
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
        const texMap = tex.get(m.baseColorTextureId) || null;
        let mat;
        if (isCampus && m.materialId === "jihai_water") {
          waterNormal = keep(createWaterNormalTexture());
          waterNormal.anisotropy = Math.min(
            8,
            this.renderer.capabilities.getMaxAnisotropy(),
          );
          mat = keep(
            new T.MeshPhysicalMaterial({
              color: new T.Color(0x165a72),
              roughness: 0.06,
              metalness: 0.12,
              clearcoat: 1.0,
              clearcoatRoughness: 0.04,
              reflectivity: 1.0,
              normalMap: waterNormal,
              normalScale: new T.Vector2(0.28, 0.28),
              envMapIntensity: 1.9,
            }),
          );
          campusWaterMat = mat;
        } else {
          mat = keep(
            new T.MeshStandardMaterial({
              color: new T.Color().fromArray(m.baseColor),
              roughness: m.roughness,
              metalness: m.metallic,
              map: texMap,
            }),
          );
          if (isCampus && texMap) {
            const derived = deriveCampusMaps(texMap, m.materialId, keep);
            if (derived.bumpMap) {
              mat.bumpMap = derived.bumpMap;
              mat.bumpScale = derived.bumpScale;
            }
            if (CAMPUS_FACADE_IDS.has(m.materialId)) {
              campusFacades.push({
                id: m.materialId,
                mat,
                baseColor: mat.color.clone(),
                windowGlowMap: derived.windowGlowMap || null,
                isNightBaked: !!derived.isNightBaked,
              });
            }
          }
          if (isCampus && m.materialId === "campus_grass") {
            applyGrassAntiTiling(mat);
          }
          if (isCampus && m.materialId === "lamp_glow") campusLampMat = mat;
          if (isCampus && m.materialId === "skybridge_glass")
            campusSkybridgeMat = mat;
          if (!isCampus && valid(m.emissive, 3)) {
            mat.emissive.fromArray(m.emissive);
            mat.emissiveIntensity = night ? 1.65 : 0.24;
          }
        }
        if (m.materialId === "opal") mat.emissive.setRGB(2, 1.1, 0.5);
        const hi = keep(mat.clone());
        hi.emissive.set(0x087e87);
        hi.emissiveMap = null;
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
    const hemi = keep(
      night
        ? new T.HemisphereLight(0x8898ff, 0xce57ff, 0.5)
        : new T.HemisphereLight(0xfffaff, 0xdbc5ac, 0.78),
    );
    scene.add(hemi);
    const sun = keep(
      night
        ? new T.DirectionalLight(0x87bfff, 1.35)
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
      far: Math.max(c.far, isCampus ? span * 30 : c.far),
      fov: (c.fovY * 180) / Math.PI,
    });
    this.snapshot = s;
    if (!retain) this.reset();
    this.scene = scene;
    if (isCampus) {
      const sky = new Sky();
      sky.scale.setScalar(Math.max(45000, span * 18));
      sky.position.copy(center);
      sky.frustumCulled = false;
      keep(sky.geometry);
      keep(sky.material);
      scene.add(sky);
      const nightDome = createNightSkyDome(
        center,
        Math.max(20000, span * 9),
        keep,
      );
      scene.add(nightDome);
      const stars = createStarfield(center, Math.max(12000, span * 6), keep);
      scene.add(stars);
      this._waterNormal = !s.buildId ? waterNormal : null;
      this._campus = {
        sky,
        nightDome,
        stars,
        sun,
        hemi,
        center: center.clone(),
        span,
        waterMat: campusWaterMat,
        lampMat: campusLampMat,
        skybridgeMat: campusSkybridgeMat,
        facades: campusFacades,
        skyEnvRT: null,
        composer: null,
        mood: campusMood,
      };
      this.setMood(campusMood);
      if (this._waterNormal) this._ensureLoop();
      return { ...identity(s), type: "FirstFrame" };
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
