import test from "node:test";
import assert from "node:assert/strict";
import * as T from "three";
import { WalkWorld, eyeHeight } from "../../ui/game-walk.js";

function steppedWorld({ slab = false, angle = 0, barrier = false } = {}) {
  const positions = [];
  function box(y, width, depth, top, h) {
    const unit = new T.BoxGeometry(width, depth, h)
      .toNonIndexed()
      .translate(0, y, top - h / 2);
    positions.push(...unit.attributes.position.array);
  }
  // A 16 mm gap models the two bevels between adjacent stair tops.
  if (slab) box(0, 4, 8, 0.16, 0.16);
  else box(-3, 4, 2, 0.16, 0.16);
  if (barrier) box(-1.5, 3, 0.08, 2.9, 2.3);
  for (let i = 0; i < 16; i++)
    box(-2 + 0.25 * (i + 0.5), 1.4, 0.234, 0.16 + (i + 1) * 0.18, 0.18);
  box(3, 4, 2, 3.04, 0.16);
  box(3.82, 4, 0.12, 5.8, 2.76);
  const g = new T.BufferGeometry();
  g.setAttribute("position", new T.Float32BufferAttribute(positions, 3));
  g.setIndex([...Array(positions.length / 3).keys()]);
  g.addGroup(0, positions.length / 3, 0);
  const mesh = new T.Mesh(g);
  mesh.matrix.makeRotationZ(angle).setPosition(24, 24, 0);
  const room = { levels: 2, pitchM: 2.88, widthM: 4, depthM: 8, entryXM: 0 };
  const world = new WalkWorld({ sizeM: [48, 48] }, new Map([["house", mesh]]), [
    { objectId: "house", materialIds: ["oak"], interior: room },
  ]);
  return { world, mesh, room };
}

test("WIR interior traversal respects steps, gaps, partitions and floor selection", () => {
  const { world, mesh, room } = steppedWorld();
  const { eye } = world.interiorLanding(mesh, room, 1);
  assert.ok(Math.abs(eye.z - eyeHeight - 0.16) < 1e-5);
  assert.equal(world.interiorLanding(mesh, room, 3), null);
  const line = (y) => eye.add(world.move(eye, new T.Vector3(0, y, 0)));
  line(6.3);
  assert.ok(Math.abs(eye.z - eyeHeight - 3.04) < 1e-5);
  line(2);
  assert.ok(eye.y < 27.82);
  line(-6.4);
  assert.ok(Math.abs(eye.z - eyeHeight - 0.16) < 1e-5);
  assert.equal(world.height(23, 24, 2), null);
});

test("a floor below the stair bevel must not pull the walker off the first tread", () => {
  for (const angle of [0, Math.PI / 4, -Math.PI / 2, Math.PI]) {
    const { world, mesh } = steppedWorld({ slab: true, angle });
    const point = (y) =>
      new T.Vector3(0, y, eyeHeight + 0.34).applyMatrix4(mesh.matrix);
    const seam = point(-1.75);
    const raw = world.height(seam.x, seam.y, seam.z, 0.33, false);
    assert.ok(raw === null || Math.abs(raw - eyeHeight - 0.16) < 1e-5);
    for (const offset of [-0.0075, 0, 0.0075]) {
      const p = point(-1.75 + offset);
      const z = world.height(p.x, p.y, p.z);
      assert.ok(
        z !== null && z >= p.z - 1e-5,
        `rotation ${angle}, seam offset ${offset}`,
      );
    }
    const eye = point(-1.84);
    const line = (d) =>
      eye.add(
        world.move(
          eye,
          new T.Vector3(-Math.sin(angle) * d, Math.cos(angle) * d, 0),
        ),
      );
    line(0.09);
    assert.ok(eye.distanceTo(new T.Vector3(seam.x, seam.y, eye.z)) < 1e-5);
    assert.ok(eye.z >= eyeHeight + 0.34 - 1e-5);
    line(4.6);
    assert.ok(Math.abs(eye.z - eyeHeight - 3.04) < 1e-5);
    line(-5.8);
    assert.ok(Math.abs(eye.z - eyeHeight - 0.16) < 1e-5);
  }
});

test("shoe contact cannot conceal a true edge or bypass a wall at a seam", () => {
  const { world } = steppedWorld({ slab: true });
  // The foot is just beyond a tread. Only the left sample has the higher step.
  const edge = world.height(24.71, 24 - 1.88, eyeHeight + 0.34);
  assert.ok(Math.abs(edge - eyeHeight - 0.16) < 1e-5);
  const blocked = steppedWorld({ slab: true, barrier: true }).world;
  assert.equal(blocked.height(24, 24 - 1.75, eyeHeight + 0.34), null);
});
