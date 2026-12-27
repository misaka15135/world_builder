import test from "node:test";
import assert from "node:assert/strict";
import {
  dimensions,
  instanceMetrics,
  landmarkMetrics,
  roomMetrics,
} from "../../ui/instance-metrics.js";

test("measured envelope includes world scale and ignores translation and yaw", () => {
  const mesh = { meshId: "body", positions: [-1, 2, 5, 0, 2.997024, 6] };
  const original = {
    objectId: "first",
    meshId: mesh.meshId,
    worldMatrix: [0, 24, 0, 0, -18, 0, 0, 0, 0, 0, 12, 0, 179.2, 310, 0, 1],
  };
  const copy = {
    ...original,
    objectId: "second",
    worldMatrix: [6, 8, 0, 0, -8, 6, 0, 0, 0, 0, 9, 0, 20, 30, 1, 1],
  };
  const snap = { objects: [original, copy], meshes: [mesh] };
  assert.equal(
    dimensions(instanceMetrics(snap, "first").sizeM),
    "24 × 17.946 × 12",
  );
  assert.equal(
    dimensions(instanceMetrics(snap, "second").sizeM),
    "10 × 9.97 × 9",
  );
  assert.equal(instanceMetrics(snap, "unknown"), null);
  assert.equal(instanceMetrics({ ...snap, meshes: [] }, "first"), null);
});

test("room inspector reports suite and area at the current scale", () => {
  const room = {
    boundsM: [-5, -3, 2, 5],
    fixture: "bathPool",
    suite: ["rinseStation", "steamBench"],
  };
  assert.deepEqual(roomMetrics(room, [2, 1, 1]), {
    平面尺寸: "14 × 8 m",
    分区面积: "112.00 m²",
    设计陈设: "公共浴池、双人冲洗台、蒸浴排凳",
  });
});

test("landmark floor buttons use as-built activities and area, with a shell-only fallback", () => {
  const program = {
    sizeM: [90, 72, 22.28],
    levels: 4,
    pitchM: 5.5,
    facade: "glass",
    floors: [{ name: "商业" }],
  };
  const { plates, info } = landmarkMetrics(program, {
    sizeM: [94, 72, 22.28],
    subdivision: { level1: [{ purpose: "超市" }] },
    evidence: {
      interiorLevels: {
        level1: { spaces: [{ areaM2: 100.5 }, { areaM2: 230 }] },
      },
    },
  });
  assert.equal(plates.length, 4);
  assert.deepEqual(plates[0], { area: 330.5, rooms: 2, label: "超市" });
  assert.equal(info.估算总楼面, "27,072 m²");
  assert.equal(landmarkMetrics(program).plates[0].label, "商业");
});

test("stepped plates omit upper atrium openings, never the ground floor", () => {
  const { info } = landmarkMetrics(
    { sizeM: [70, 50, 16], levels: 3, pitchM: 5 },
    {
      landmarkMassing: {
        strategy: "cascade",
        insetsM: [
          [2, 0],
          [5, 0],
          [10, 4],
        ],
        courtM: [18, 8],
        loopM: 3,
      },
      evidence: {
        counts: { escalators: 4 },
        stockUnits: { archive: 3, reading: 4 },
      },
    },
  );
  assert.equal(info.估算总楼面, "8,742 m²");
  assert.equal(info.静态扶梯, "4 台");
  assert.equal(info.配套库陈设, "2 类 · 7 组");
});
