import assert from "node:assert/strict";
import test from "node:test";
import * as T from "three";
import { track } from "../../ui/game-route.js";
import { batchMap, mapLights } from "../../ui/game-render.js";
import { WalkWorld, eyeHeight } from "../../ui/game-walk.js";
import { gameOptions, mapDetails } from "../../ui/game-plan.js";
import { planType } from "../../ui/interaction.js";

const approx = (a, b) => assert.ok(Math.abs(a - b) < 1e-6, a + " != " + b);
const yaw = ({ eye, target }) =>
  Math.atan2(target[1] - eye[1], target[0] - eye[0]);

test("GameMap-1 follows the 3D centreline even on bridges and repeated samples", () => {
  const path = [
    [1, 2, 5],
    [1, 2, 5],
    [4, 2, 9],
    [4, 19, 9],
  ];
  const t = track({ mode: "walk", pointsM: path });
  assert.equal(t.length, 22);
  assert.deepEqual(t.position(2.5), [2.5, 2, 7]);
  assert.deepEqual(t.pose(5).eye, [4, 2, 10.65]);
  assert.deepEqual(t.pose(999).eye, [4, 19, 10.65]);
  approx(yaw(t.pose(999)), Math.PI / 2);
  assert.deepEqual(path[2], [4, 2, 9]);
  assert.equal(track({ pointsM: [path[0], path[1]] }), null);
  assert.equal(
    track({
      pointsM: [
        [0, 0, 0],
        [2, 1, NaN],
      ],
    }),
    null,
  );
});

test("wrapped routes retain a continuous angle at the seam and do not duplicate a closing edge", () => {
  const points = [
    [0, 0, 1],
    [50, 0, 1],
    [50, 50, 1],
    [0, 50, 1],
  ];
  for (const pointsM of [points, [...points, points[0]]]) {
    const t = track({ mode: "drive", loop: true, pointsM });
    assert.equal(t.length, 200);
    assert.deepEqual(t.position(-1), [0, 1, 1]);
    assert.deepEqual(t.position(200), [0, 0, 1]);
    approx(yaw(t.pose(199.999999)), yaw(t.pose(0)));
    assert.deepEqual(t.pose(215).eye, [15, 0, 2.55]);
  }
});

test("a retraced footpath turns around without a 180-degree snap", () => {
  const t = track({
    mode: "walk",
    pointsM: [
      [0, 0, 0],
      [25, 0, 0],
      [0, 0, 0],
    ],
  });
  let prev = yaw(t.pose(20));
  for (let i = 201; i <= 300; i++) {
    const current = yaw(t.pose(i / 10));
    assert.ok(Math.abs(current - prev) < 0.08);
    prev = current;
  }
  approx(prev, Math.PI);
});

test("batched draws preserve pick IDs, material slots, clipping and cached shadow casters", () => {
  const scene = new T.Scene(),
    items = new Map();
  const geometry = new T.BoxGeometry();
  geometry.clearGroups();
  geometry.addGroup(0, 36, 0);
  const standard = new T.MeshStandardMaterial();
  const neon = new T.MeshStandardMaterial({ emissive: 0x00aaff });
  function add(name, x, material, parts = false) {
    const item = new T.Mesh(geometry, [material]);
    item.name = name;
    item.userData.parts = parts;
    item.matrixAutoUpdate = false;
    item.matrix.makeTranslation(x, 0, -5);
    scene.add(item);
    items.set(name, item);
  }
  add("first", 0, standard);
  add("far", 40, standard);
  add("third", 4, standard);
  add("component", 0, standard, true);
  add("lit", 1, neon);
  const keep = (obj) => obj;
  const update = batchMap(scene, items, keep);
  const batch = scene.children.find((o) => o.isInstancedMesh);
  const camera = new T.PerspectiveCamera(45, 1, 0.1, 100);
  update(camera, true);
  assert.equal(batch.count, 4);
  const component = items.get("component");
  component.geometry = geometry.clone();
  update(camera, true);
  assert.equal(batch.count, 3);
  assert.ok(scene.children.includes(items.get("lit")));
  assert.ok(scene.children.includes(items.get("component")));
  update(camera, false);
  assert.equal(batch.count, 1);
  const ray = new T.Raycaster();
  ray.setFromCamera(new T.Vector2(0, 0), camera);
  assert.equal(ray.intersectObject(items.get("first"))[0].object.name, "first");
  component.geometry = geometry;
  update(camera, false);
  assert.equal(batch.count, 2);
  assert.equal(component.parent, null);
  camera.position.x = 40;
  update(camera, false);
  const matrix = new T.Matrix4();
  batch.getMatrixAt(0, matrix);
  assert.equal(matrix.elements[12], 40);
  items.get("far").visible = false;
  update(camera, false);
  assert.equal(batch.visible, false);
  const lights = mapLights(scene, items, keep, true);
  assert.ok(lights.isPoints);
  assert.ok(lights.material.depthTest);
  assert.ok(!lights.material.depthWrite);
  assert.equal(mapLights(scene, [items.get("first")], keep, true), null);
});

function walkScene() {
  const items = new Map(),
    records = [];
  function add(id, geometry, material, x, y, z) {
    geometry.clearGroups();
    geometry.addGroup(0, geometry.index.count, 0);
    const obj = new T.Mesh(geometry);
    obj.name = id;
    obj.matrixAutoUpdate = false;
    obj.matrix.makeTranslation(x, y, z);
    items.set(id, obj);
    records.push({ objectId: id, materialIds: [material] });
  }
  const floor = new T.PlaneGeometry(40, 40);
  const pos = floor.getAttribute("position");
  for (let i = 0; i < pos.count; i++) pos.setZ(i, pos.getY(i) * 0.08);
  add("floor_1", floor, "stone", 20, 20, 5);
  add("floor_2", new T.PlaneGeometry(10, 40), "water", 45, 20, 5);
  add("item_viaduct_1", new T.BoxGeometry(20, 5, 1), "asphalt", 20, 20, 12.5);
  add("item_fence_1", new T.BoxGeometry(0.035, 6, 2), "iron", 20, 20, 6);
  return new WalkWorld({ sizeM: [50, 40] }, items, records);
}

test("a walker follows the surface below the eye and stays on the current deck", () => {
  const world = walkScene();
  approx(world.height(12, 20, 5 + eyeHeight), 5 + eyeHeight);
  approx(world.height(12, 20, 13 + eyeHeight), 13 + eyeHeight);
  assert.equal(world.height(12, 20, 9 + eyeHeight), null);
  assert.equal(world.height(45, 20, 5 + eyeHeight), null);
  const entry = new T.Vector3(0, 20, 5 + eyeHeight);
  const landed = world.landing(entry, 0.5);
  assert.ok(landed.x > 0 && landed.x < 0.3);
  approx(landed.z, entry.z);
  assert.equal(entry.x, 0);
  entry.x = -2;
  assert.equal(world.landing(entry, 0.5), null);
  const step = new T.Vector3(0, 6, 0);
  world.move(new T.Vector3(5, 20, 5 + eyeHeight), step);
  approx(step.y, 6);
  approx(step.z, 0.48);
  const drop = new T.Vector3(8, 0, 0);
  world.move(new T.Vector3(29, 20, 13 + eyeHeight), drop);
  assert.ok(drop.x <= 1 && drop.x > 0);
  approx(drop.z, 0);
});

test("scene walking requires a supported spawn and rejects submerged or enclosed space", () => {
  const items = new Map(),
    records = [];
  const world = () => new WalkWorld({ sizeM: [10, 10] }, items, records);
  function add(id, geometry, material, z) {
    const obj = new T.Mesh(geometry);
    geometry.clearGroups();
    geometry.addGroup(0, geometry.index.count, 0);
    obj.name = id;
    obj.matrixAutoUpdate = false;
    obj.matrix.makeTranslation(5, 5, z);
    items.set(id, obj);
    records.push({ objectId: id, materialIds: [material] });
  }
  assert.equal(world().spawn(), null);
  add("floor", new T.PlaneGeometry(10, 10), "oak", 0);
  const pose = world().spawn();
  approx(pose.eye.z, eyeHeight);
  assert.ok(pose.target.y > pose.eye.y);
  add("item_wall", new T.BoxGeometry(10, 10, 4), "slate", 2);
  assert.equal(world().spawn(), null);
  assert.equal(world().landing(pose.eye, 1), null);
  items.delete("item_wall");
  add("river_0001", new T.PlaneGeometry(10, 10), "water", 0.14);
  assert.equal(world().spawn(), null);
  add("road_0001", new T.PlaneGeometry(10, 10), "road", 1.2);
  approx(world().spawn().eye.z, 1.2 + eyeHeight);
});

test("walking checks thin walls between samples, slides along them, and stops at the map edge", () => {
  const world = walkScene();
  const step = new T.Vector3(5, 0.8, 0);
  world.move(new T.Vector3(19, 20, 5 + eyeHeight), step);
  assert.ok(step.x > 0.45 && step.x < 0.75);
  approx(step.y, 0.8);
  const edge = new T.Vector3(-3, 0, 0);
  world.move(new T.Vector3(1, 20, 5 + eyeHeight), edge);
  assert.ok(edge.x > -0.75 && edge.x < -0.44);
});

test("map summaries use localised roles and the measured route length", () => {
  assert.equal(planType("gameMap"), "游戏地图");
  assert.equal(gameOptions.role.port, "码头");
  const info = mapDetails(
    {
      theme: "frontier",
      time: "sunset",
      places: [{ name: "落日镇" }],
      routes: [{ name: "驿道", lengthM: 135.22 }],
    },
    { water: "river" },
  );
  assert.equal(info.时段, "夕照");
  assert.equal(info.地表, "河谷");
  assert.equal(info.路线, "驿道 135 m");
});

test("custom layouts display the user's purpose and siting without exposing internal ids", () => {
  const info = mapDetails(
    {
      theme: "custom",
      time: "sunset",
      places: [{ name: "观星台" }],
      routes: [],
    },
    {
      theme: "custom",
      style: "白色穹顶",
      layout: "campus",
      districts: [
        { role: "zone1", purpose: "观测星空", siting: "north", name: "观星台" },
      ],
    },
  );
  assert.equal(info.主题, "自定义题材");
  assert.equal(info.布局, "园区环线");
  assert.equal(info.分区, "观星台（北侧）观测星空");
  assert.equal(info.风格, "白色穹顶");
});
