import test from "node:test";
import assert from "node:assert/strict";
import * as T from "three";
import { WalkWorld } from "../../ui/game-walk.js";

// WIR ENU metres. A shallow room with a side counter and a clear doorway.
function enter(sign, depth, fixture = "counter", windowsM = []) {
  const vertices = [];
  function box(x, y, top, w, d, h) {
    const g = new T.BoxGeometry(w, d, h).toNonIndexed();
    g.translate(x, sign * y, top - h / 2);
    vertices.push(...g.attributes.position.array);
  }
  box(0, 3, 0.16, 8, 10, 0.16);
  box(0, depth, 3, 8, 0.1, 2.84);
  for (const side of [-1, 1]) {
    box(side * 3.9, depth / 2, 3, 0.1, depth, 2.84);
    box(side * 2.3, 0, 3, 3.4, 0.1, 2.84);
  }
  if (fixture === "counter") box(-2.45, 1.7, 1.12, 1.1, 1.6, 0.96);
  if (fixture === "bed") box(-1.89, 1.6, 0.74, 2, 1.4, 0.58);
  const g = new T.BufferGeometry();
  g.setAttribute("position", new T.Float32BufferAttribute(vertices, 3));
  g.setIndex([...Array(vertices.length / 3).keys()]);
  g.addGroup(0, vertices.length / 3, 0);
  const mesh = new T.Mesh(g);
  mesh.matrix.makeRotationZ(0.52).setPosition(24, 24, 0);
  const room = { levels: 1, pitchM: 3, entriesM: [[[0, 0, sign]]], windowsM };
  const world = new WalkWorld({ sizeM: [48, 48] }, new Map([["a", mesh]]), [
    { objectId: "a", materialIds: ["oak"], interior: room },
  ]);
  const { eye, target } = world.interiorLanding(mesh, room, 1);
  const dir = target.sub(eye).setZ(0).normalize();
  const step = world.move(eye, dir.clone().multiplyScalar(1.12));
  assert.ok(step.dot(dir) > 1.11);
  return dir.transformDirection(mesh.matrix.clone().invert());
}

test("shallow rooms face visible furniture through north and south entries", () => {
  for (const sign of [-1, 1]) {
    const dir = enter(sign, 3);
    assert.ok(dir.x < -0.5 && dir.y * sign > 0);
  }
});

test("deep halls and bare rooms retain the original clear axial view", () => {
  assert.ok(enter(1, 7).y > 0.999);
  assert.ok(enter(-1, 3, null).y < -0.999);
});

test("a low bed beside the door remains visible from a clear starting point", () => {
  assert.ok(enter(1, 2.88, "bed").x < -0.5);
});

test("only windows on the current floor influence the walkable framing", () => {
  for (const sign of [-1, 1]) {
    const opening = {
      level: 1,
      normal: [0, sign],
      centerM: [0, 3 * sign, 1.75],
      sizeM: [1.2, 1.5],
    };
    const without = enter(sign, 3);
    const first = enter(sign, 3, "counter", [opening]);
    const second = enter(sign, 3, "counter", [{ ...opening, level: 2 }]);
    assert.ok(without.angleTo(first) > 0.02 && without.angleTo(first) < 0.25);
    assert.ok(first.x < -0.25 && first.y * sign > 0);
    assert.deepEqual(without.toArray(), second.toArray());
  }
});
