import assert from "node:assert/strict";
import test from "node:test";
import { roomSection } from "../../ui/room-section.js";
import { attachedTo } from "../../ui/view-tools.js";

function makeScene() {
  const room = { id: "level2/room1", boundsM: [0, 0, 8, 11] };
  const face = "structure/facade/west/level2";
  const links = [face + "/window1"];
  const raw = {
    positions: [],
    normals: [],
    indices: [],
    uv0: [],
    parts: [],
    components: { spans: {}, nodes: [{ id: room.id, windows: links }] },
  };
  function panel(path, x, y, w, d, z = 0, h = 3) {
    const start = raw.indices.length;
    const j = raw.positions.length / 3;
    raw.positions.push(
      x,
      y,
      z,
      x + w,
      y,
      z,
      x + w,
      y + d,
      z + h,
      x,
      y + d,
      z + h,
    );
    for (let i = 0; i < 4; i++) raw.normals.push(0, 0, 1);
    raw.uv0.push(0, 0, 1, 0, 1, 1, 0, 1);
    raw.indices.push(j, j + 1, j + 2, j + 2, j + 3, j);
    raw.parts.push({ slot: start % 4, first: start, count: 6 });
    raw.components.spans[path] = [start, 6];
  }
  panel("level2/slab1", -15, -20, 40, 40, 3.25, 0.16);
  panel("level2/slab2", 12, 15, 8, 5);
  panel(room.id + "/studyRow1/seat1", 1, 1, 0.42, 0.43, 3.41, 0.42);
  panel(room.id + "/fittings/partition1", -0.05, 0, 0.1, 11, 3.41);
  panel(room.id + "/pendant1/stem1", 4, 5, 0.04, 0.04, 6.24, 0.32);
  panel(room.id + "/fittings/joist1", 0, 2, 7, 0.1, 6, 0.14);
  panel("level2/room2/fittings/partition1", 7.95, 0, 0.1, 11, 3.41);
  panel("level2/room2/desk1/seat1", 9, 1, 0.42, 0.43);
  panel(face + "/window1/jamb1", -0.6, 0, 0.4, 6);
  panel(face + "/window2/jamb1", -0.6, 6, 0.4, 8);
  panel(face + "/window3/jamb1", -0.6, 14, 0.4, 5);
  panel("structure/facade/west/level1/window1/jamb1", -0.6, 0, 0.4, 6);
  return { room, raw, links, face };
}

test("room cutaway keeps original window ownership, bounds and picking after reindexing", () => {
  const { room, raw, face } = makeScene();
  const source = structuredClone(raw);
  const section = roomSection(raw, room);
  assert.deepEqual(
    new Set(section.byVertex),
    new Set([
      "level2/slab1",
      room.id + "/studyRow1/seat1",
      "level2/room2/fittings/partition1",
      face + "/window1",
      face + "/window2",
    ]),
  );
  assert.equal(section.indices.length, 30);
  assert.equal(section.uv0.length, section.byVertex.length * 2);
  assert.equal(section.normals.length, section.positions.length);
  for (const [i, part] of section.parts.entries()) {
    const path = section.byVertex[section.indices[part.first]];
    assert.equal(part.first, i * 6);
    assert.equal(
      part.slot,
      raw.components.spans[
        path + (path.startsWith("structure") ? "/jamb1" : "")
      ][0] % 4,
    );
  }
  for (let i = 0; i < section.byVertex.length; i++) {
    const [x, y, z] = section.positions.slice(i * 3, i * 3 + 3);
    assert.ok(-0.6 <= x && x <= 8.08 && -0.08 <= y && y <= 11.08);
    if (section.byVertex[i].includes("partition")) assert.ok(z <= 4.34);
  }
  assert.deepEqual(raw, source);
});

test("old rooms without window links keep their own walls and never invent windows", () => {
  const { raw, room } = makeScene();
  delete raw.components.nodes[0].windows;
  const section = roomSection(raw, room);
  assert.ok(section.byVertex.includes(room.id + "/fittings/partition1"));
  assert.ok(!section.byVertex.some((key) => key.includes("window")));
  assert.equal(roomSection(raw, { id: room.id }), null);
});

test("room attachments follow explicit owners before the shared floor fallback", () => {
  const { room } = makeScene();
  const records = new Map([["building::" + room.id, { room }]]);
  for (const [id, path] of Object.entries({
    intern: room.id + "/desk1",
    floor: "level2/slab1",
    sibling: "level2/room2/desk1",
    below: "level1/slab1",
  })) {
    records.set(id, {
      id,
      parentId: "building",
      geometry: { external: { support: { path } } },
      transform: { translationM: [1, 1, 0] },
    });
  }
  records.get("intern").attachedIds = ["book"];
  assert.deepEqual(
    attachedTo(records, "building", room.id),
    new Set(["intern", "book", "floor"]),
  );
  assert.ok(attachedTo(records, "building", "level2").has("sibling"));
});
