import assert from "node:assert/strict";
import test from "node:test";
import { beginViewTiming, viewTiming } from "../../ui/job-timing.js";
import {
  buildingSeats,
  capacityNotes,
  interiorFloors,
  roomEvidence,
  seatBreakdown,
  seatLabel,
} from "../../ui/interior.js";

test("unmatched room requests explicitly say which capacity could not be verified", () => {
  const rows = [
    {
      unit: "people",
      room: "等候室",
      level: 1,
      kit: "waitingBench",
      quote: "三人",
      amount: 3,
    },
    {
      unit: "people",
      room: "礼堂",
      level: 2,
      kit: "audienceBank",
      quote: "八人",
      amount: 8,
    },
  ];
  const notes = capacityNotes({
    interiorStudy: { capacity: rows },
    evidence: {
      capacityChecks: [
        {
          ...rows[0],
          actual: 3,
          passed: true,
          location: "level1/room1",
        },
      ],
    },
  });
  assert.match(notes[0], /长凳估算 3\/3 人/);
  assert.match(notes[1], /容量未核实.*2F 礼堂/);
});

test("view timings belong to the matching observed run, including interrupted redraws", () => {
  const old = beginViewTiming("first");
  old.preview(10);
  old.result(30);
  assert.equal(viewTiming("first").resultMs, 30);
  const active = beginViewTiming("second");
  active.preview(2);
  active.preview(4);
  old.result(100);
  assert.equal(viewTiming("first"), null);
  assert.equal(viewTiming(undefined), null);
  assert.deepEqual(viewTiming("second"), {
    runId: "second",
    previews: 2,
    previewMs: 6,
  });
  active.result(9);
  assert.equal(viewTiming("second").resultMs, 9);
});

test("independent and estimated places stay separate in room, floor and whole-building totals", () => {
  const bench = {
    roomId: "level1/room1",
    seats: 6,
    seatsByKit: { waitingBench: 6 },
  };
  const hall = {
    roomId: "level1/room2",
    seats: 24,
    seatsByKit: { audienceRow: 8, audienceBank: 16 },
  };
  const architecture = {
    plan: { rooms: ["hall", "hall"] },
    evidence: {
      interiorLevels: {
        level1: {
          seats: 30,
          spaces: [bench, hall],
          seatsByKit: { ...bench.seatsByKit, ...hall.seatsByKit },
        },
        level2: {
          seats: 7,
          seatsByKit: { pew: 3, studyBank: 4 },
          independentSeats: 4,
          estimatedSeats: 3,
        },
      },
    },
  };
  const floors = interiorFloors({ geometry: { architecture } });
  assert.equal(seatLabel(floors[0]), "独立 24 席 · 估算 6 席");
  assert.equal(seatLabel(buildingSeats(floors)), "独立 28 席 · 估算 9 席");
  const room = roomEvidence(architecture, { id: bench.roomId });
  assert.equal(seatLabel(seatBreakdown(room)), "独立 0 席 · 估算 6 席");
  delete architecture.evidence.interiorLevels.level1.seatsByKit;
  const incomplete = interiorFloors({ geometry: { architecture } });
  assert.equal(seatLabel(incomplete[0]), "座位未核实");
  assert.equal(seatLabel(buildingSeats(incomplete)), "座位未核实");
});

test("missing or inconsistent seats never masquerade as zero built seats", () => {
  for (const record of [
    undefined,
    { seats: 7 },
    { seats: 4, seatsByKit: { studyRow: 2 } },
    { seats: 3, seatsByKit: { changingBench: 3 }, estimatedSeats: 0 },
  ]) {
    assert.equal(seatLabel(seatBreakdown(record)), "座位未核实");
  }
  assert.equal(
    seatLabel(seatBreakdown({ seats: 0, seatsByKit: {} })),
    "独立 0 席 · 估算 0 席",
  );
});
