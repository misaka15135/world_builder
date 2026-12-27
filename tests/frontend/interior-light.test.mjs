import test from "node:test";
import assert from "node:assert/strict";
import * as T from "three";
import {
  contactPixels,
  interiorLight,
  readFloor,
  windowSource,
} from "../../ui/interior-light.js";

// Preview-1, local ENU metres. Only the first storey has glazing.
function sample() {
  const room = {
    widthM: 8,
    depthM: 8,
    pitchM: 3,
    levels: 2,
    windowsM: [
      { level: 1, normal: [0, -1], centerM: [0, -4, 1.7], sizeM: [1.6, 1.2] },
    ],
  };
  const raw = {
    meshId: "g",
    positions: [],
    indices: [],
    components: { spans: {} },
  };
  function span(key, lo, hi) {
    const start = raw.indices.length;
    raw.components.spans[key] = [start, 2];
    raw.indices.push(start, start + 1);
    raw.positions.push(...lo, ...hi);
  }
  span("level1/room1/table1/leg1", [-0.1, -0.1, 0.16], [0.1, 0.1, 1.04]);
  span("level1/room1/pendant1/opal1", [-0.3, -0.1, 2.62], [0.3, 0.1, 2.74]);
  span("level1/room1/desk1/shade1", [1, 1, 1.13], [1.2, 1.2, 1.42]);
  span("level2/room1/taskLight1/opal1", [-2, -0.3, 5.6], [-1, 0.3, 5.7]);
  span("level2/room1/taskLight2/opal1", [1, -0.3, 5.6], [2, 0.3, 5.7]);
  return { room, raw };
}

test("interior maps use each real storey's lights, supports and windows", () => {
  const { room, raw } = sample();
  const floor = readFloor(raw, room, 1);
  assert.equal(floor.lamps.length, 1);
  assert.ok(Math.abs(floor.lamps[0].z - 2.575) < 1e-6);
  assert.equal(floor.accents.length, 1);
  assert.equal(floor.windows.length, 1);
  const red = contactPixels(room, floor, 128);
  assert.ok(red[64 * 128 + 64] < red[64 * 128 + 67]);
  assert.ok(red[64 * 128 + 67] < red[64 * 128 + 74]);
  assert.equal(red[0], 255);
  const upper = readFloor(raw, room, 2);
  assert.equal(upper.lamps.length, 2);
  assert.equal(upper.windows.length, 0);
  assert.ok(contactPixels(room, upper, 128).every((n) => n === 255));
});

test("window lighting follows local sun, facade orientation and time", () => {
  const {
    room: { windowsM },
  } = sample();
  const sun = new T.Vector3(0, -0.6, 0.8);
  assert.equal(windowSource([], sun, "day"), null);
  const direct = windowSource(windowsM, sun, "day");
  assert.deepEqual(direct.direction.toArray(), sun.toArray());
  const shade = windowSource(windowsM, new T.Vector3(0, 0.6, 0.8), "day");
  assert.ok(shade.direction.y < 0 && shade.direction.z > 0);
  const blue = windowSource(windowsM, sun, "night");
  assert.ok(blue.color[0] < blue.color[2] && blue.color[0] < direct.color[0]);
});

test("local depth passes ignore glass and are reused while moving, including rotated floors", () => {
  const { room, raw } = sample();
  const row = {
    objectId: "item",
    meshId: "g",
    materialIds: ["oak", "display_glass"],
    interior: room,
  };
  const snapshot = { objects: [row], meshes: [raw], gameMap: { time: "day" } };
  const saved = structuredClone(snapshot);
  const frame = new T.MeshStandardMaterial();
  const glass = new T.MeshStandardMaterial({
    transparent: true,
    opacity: 0.24,
  });
  const mesh = new T.Mesh(new T.BoxGeometry(), [frame, glass]);
  mesh.matrix.makeRotationZ(1.2).setPosition(300, 550, 22);
  const items = new Map([["item", mesh]]);
  const resources = [];
  const keep = (value) => {
    resources.push(value);
    return value;
  };
  let pass = "screen";
  const render = [];
  const renderer = {
    initRenderTarget() {},
    getRenderTarget() {
      return pass;
    },
    setRenderTarget(t) {
      pass = t;
    },
    render(scene, camera) {
      assert.notEqual(pass, "screen");
      assert.equal(scene.children[0].material[0].visible, true);
      assert.equal(scene.children[0].material[1].visible, false);
      render.push(camera.type);
    },
  };
  const light = new T.DirectionalLight();
  light.position.set(0.2, -0.9, 1);
  const update = interiorLight(renderer, snapshot, items, keep, light);
  const eye = (x, z = 1.8) => new T.Vector3(x, 0, z).applyMatrix4(mesh.matrix);
  const shader = {
    uniforms: {},
    vertexShader: T.ShaderLib.standard.vertexShader,
    fragmentShader: T.ShaderLib.standard.fragmentShader,
  };
  mesh.material[0].onBeforeCompile(shader);
  const mix = shader.uniforms.roomMix;
  update(eye(-12));
  assert.equal(render.length, 0);
  update(eye(-1));
  assert.equal(mix.value, 1);
  assert.equal(pass, "screen");
  assert.deepEqual(render, ["OrthographicCamera", "PerspectiveCamera"]);
  update(eye(1));
  update(eye(1), true);
  assert.equal(mix.value, 0);
  assert.equal(render.length, 2);
  update(eye(0, 4.8));
  assert.equal(render.length, 4);
  update(eye(-2, 4.8));
  update(eye(2, 4.8));
  assert.equal(render.length, 4);
  assert.deepEqual(shader.uniforms.skyPower.value.toArray(), [0, 0, 0]);
  assert.equal(glass.opacity, 0.24);
  assert.ok(mesh.material[1].opacity < glass.opacity);
  assert.deepEqual(saved, snapshot);
  for (const r of resources) r.dispose();
  mesh.geometry.dispose();
  frame.dispose();
  glass.dispose();
});
