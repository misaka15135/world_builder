import assert from "node:assert/strict";
import test from "node:test";
import { interiorFloors, measuredSeats, roomSeats } from "../../ui/interior.js";
import { placedKits } from "../../ui/instance-metrics.js";

test("floor totals are measured counts, independent of group counts and display scale", () => {
  const groups = { studyBank: 3, chalkboard: 1 };
  const structure = {
    plan: { rooms: ["hall", "hall", "hall"] },
    evidence: {
      interiorLevels: {
        level1: { groups, spaces: [{ areaM2: 24 }], seats: 11 },
        level2: { groups: { locker: 4 }, seats: 0 },
        level3: { groups },
      },
    },
  };
  const object = { geometry: { architecture: structure } };
  const floors = interiorFloors(object, [2, 1.5, 1]);
  assert.equal(floors[0].area, 72);
  assert.equal(floors[0].seats, 11);
  assert.equal(floors[1].seats, 0);
  assert.equal("seats" in floors[2], false);
  for (const seats of [null, "0", 1.2, -1, NaN])
    assert.equal(measuredSeats({ seats }), undefined);
});

test("room evidence binds to its path when two rooms have the same name", () => {
  const rooms = [
    { id: "level1/room1", name: "教室" },
    { id: "level1/room2", name: "教室" },
    { id: "level1/room2/room1", name: "器材室" },
  ];
  const spaces = [
    { roomId: rooms[1].id, room: "教室", seats: 18 },
    { roomId: rooms[0].id, room: "教室", seats: 24 },
    { room: "器材室", seats: 0 },
  ];
  const structure = {
    subdivision: { level1: rooms },
    evidence: { interiorLevels: { level1: { spaces } } },
  };
  assert.deepEqual(
    rooms.map((r) => roomSeats(structure, r)),
    [24, 18, 0],
  );
  delete spaces[0].roomId;
  assert.equal(roomSeats(structure, rooms[1]), undefined);
  delete spaces[2].seats;
  assert.equal(roomSeats(structure, rooms[2]), undefined);
});

test("group labels distinguish four types of classroom and shared seating", () => {
  assert.equal(
    placedKits({ studyRow: 3, studyBank: 1, readingRow: 2, diningRow: 2 }),
    "双席课桌椅 × 3、四席课桌椅 × 1、四席阅览桌椅 × 2、六席餐桌椅 × 2",
  );
});
