import assert from "node:assert/strict";
import test from "node:test";
import * as T from "three";
import { sectionWalls } from "../../ui/interior-section.js";
import { mapSky, interiorExposure } from "../../ui/game-render.js";
import { frameBounds } from "../../ui/view-tools.js";
import {
  interiorOffer,
  interiorPrompt,
  interiorFloors,
  newInterior,
  windowAudit,
} from "../../ui/interior.js";

test("Daylight-1 distinguishes tested window counts, floor area and historic infills", () => {
  const room = {};
  const object = {
    geometry: { architecture: { infill: true, retained: { infill: room } } },
  };
  assert.equal(windowAudit({}), null);
  assert.deepEqual(windowAudit(object), { legacy: true });
  room.windowsM = [
    { level: 1, sizeM: [1, 1.5], originalBay: true },
    { level: 2, sizeM: [1.2, 2] },
  ];
  assert.deepEqual(windowAudit(object), { windows: 2 });
  room.windowCheck = {
    version: "Daylight-1",
    windows: 2,
    clear: 1,
    byLevel: { 2: 1 },
    areaM2: 3.9,
    originalBays: 1,
    raysPerWindow: 3,
  };
  assert.deepEqual(windowAudit(object), {
    windows: 2,
    clear: 1,
    areaM2: 3.9,
    originalBays: 1,
    rays: 3,
  });
  assert.deepEqual(windowAudit(object, "1"), {
    windows: 1,
    clear: 0,
    areaM2: 1.5,
    originalBays: 1,
    rays: 3,
  });
  assert.deepEqual(windowAudit(object, "2"), {
    windows: 1,
    clear: 1,
    areaM2: 2.4,
    originalBays: 0,
    rays: 3,
  });
});

test("the facade section uses only the retained span and leaves the source mesh intact", () => {
  const mesh = {
    components: { spans: { retained: [3, 6] } },
    positions: [-3, 1, 0, 3, 1, 0, 3, 1, 9, -3, 1, 9, 0, -9, 4],
    indices: [0, 1, 4, 0, 1, 2, 0, 2, 3],
  };
  const untouched = structuredClone(mesh);
  const plan = {
    infill: true,
    retained: { coreM: [2, 2, 9] },
    evidence: { pitchM: 3 },
  };
  const walls = sectionWalls(mesh, plan, 2);
  walls.geometry.computeBoundingBox();
  const { min, max } = walls.geometry.boundingBox;
  assert.deepEqual(min.toArray(), [-2, 1, 3]);
  assert.ok(Math.abs(max.z - 4.15) < 1e-5);
  assert.equal(max.x, 2);
  assert.deepEqual(mesh, untouched);
  assert.equal(sectionWalls(mesh, {}, 1), null);
  walls.material.dispose();
  walls.geometry.dispose();
});

test("a rotated and scaled floor stays in frame and restores the night sky after inspection", () => {
  const camera = new T.PerspectiveCamera(53, 1.7, 0.1, 3000);
  camera.up.set(0, 0, 1);
  const controls = {
    target: new T.Vector3(),
    update() {
      camera.lookAt(this.target);
      camera.updateMatrixWorld();
    },
  };
  const bounds = new T.Box3(new T.Vector3(-8, -6, 3), new T.Vector3(8, 6, 6));
  const matrix = new T.Matrix4()
    .makeRotationZ(1.38)
    .scale(new T.Vector3(1.2, 0.92, 1))
    .setPosition(480, 525, 14);
  frameBounds(
    camera,
    controls,
    bounds,
    new T.Vector3(0.12, -0.64, 0.94).transformDirection(matrix),
    1.15,
    matrix,
  );
  for (const x of [-8, 8])
    for (const y of [-6, 6])
      for (const z of [3, 6]) {
        const p = new T.Vector3(x, y, z).applyMatrix4(matrix).project(camera);
        assert.ok(Math.abs(p.x) < 1 && Math.abs(p.y) < 1 && Math.abs(p.z) < 1);
      }
  const scene = new T.Scene();
  scene.environmentIntensity = 0.29;
  const sky = mapSky(
    scene,
    { time: "night", sizeM: [600, 600] },
    new T.DirectionalLight(),
    (o) => o,
  );
  scene.userData.section = true;
  sky(camera);
  assert.equal(scene.fog.density, 0);
  assert.equal(scene.children.at(-1).visible, false);
  assert.ok(scene.environmentIntensity > 0.29);
  scene.userData.section = false;
  sky(camera);
  assert.equal(scene.children.at(-1).visible, true);
  assert.equal(scene.environmentIntensity, 0.29);
  assert.ok(scene.fog.density > 0);
});

test("floor choices come from the measured core, never the visible skyline", () => {
  const object = {
    geometry: {},
    interiorOffer: {
      available: true,
      levels: [1, 4, 3],
      recommended: 2,
      entrance: true,
      coreM: [18, 8, 12],
    },
  };
  const offer = interiorOffer(object);
  assert.deepEqual(offer.levels, [1, 3, 4]);
  assert.deepEqual(offer.coreM, [18, 8, 12]);
  assert.equal(offer.entrance, true);
  assert.equal(offer.recommended, null);
  assert.match(interiorPrompt(object, "3"), /生成内部.*3 层/);
  assert.doesNotMatch(interiorPrompt(object, "2"), /2 层/);
  assert.equal(interiorOffer({}), null);
  object.interiorOffer = { available: false, reason: "开放构架" };
  assert.equal(interiorPrompt(object), "");
  assert.equal(interiorOffer(object).reason, "开放构架");
  object.interiorOffer = { available: true };
  assert.match(interiorPrompt(object), /实际可用空间/);
});

test("night adaptation is local to the transformed room and smooth at its threshold", () => {
  const matrix = new T.Matrix4().makeRotationZ(1.15).setPosition(800, 300, 9);
  const exposure = interiorExposure(
    {
      objects: [
        {
          objectId: "library",
          interior: { widthM: 8, depthM: 10, levels: 3, pitchM: 3.5 },
        },
      ],
    },
    new Map([["library", { matrix }]]),
  );
  const inside = (y, z) =>
    exposure(new T.Vector3(1, y, z).applyMatrix4(matrix));
  assert.equal(inside(-6, 1.65), 0);
  assert.ok(inside(-5, 1.65) > 0 && inside(-5, 1.65) < 1);
  assert.equal(inside(2, 1.65), 1);
  assert.equal(inside(2, 9), 1);
  assert.equal(inside(2, 12), 0);
});

test("navigation reflects the measured court after a venue layout repair", () => {
  const structure = {
    plan: { rooms: ["hall"] },
    subdivision: { level1: [{ purpose: "篮球主场" }] },
    evidence: {
      interiorLevels: {
        level1: { groups: { badmintonCourt: 1, bleachers: 4 } },
      },
    },
  };
  const o = { geometry: { architecture: structure } };
  assert.equal(interiorFloors(o)[0].label, "羽毛球场、看台");
  assert.equal(structure.subdivision.level1[0].purpose, "篮球主场");
});

test("a floor navigator reports the built rooms, never a speculative entry through the facade", () => {
  const structure = {
    plan: { rooms: ["hall", "bedroom"] },
    subdivision: { level1: [{ purpose: "车站候车厅" }] },
    retained: {},
    evidence: {
      interiorLevels: {
        level1: { spaces: [{ areaM2: 86 }, { areaM2: 27.5 }] },
      },
    },
  };
  const o = { geometry: { architecture: structure } };
  assert.equal(interiorPrompt(o), "");
  assert.equal(interiorOffer(o).entrance, false);
  structure.retained.entrance = true;
  assert.equal(interiorOffer(o).entrance, true);
  assert.deepEqual(interiorFloors(o), [
    { level: "1", label: "车站候车厅", count: 2, area: 113.5 },
    { level: "2", label: "卧室", count: 0, area: 0 },
  ]);
  assert.equal(interiorFloors(o, [2, 1.5, 1])[0].area, 340.5);
  structure.plan.rooms = [];
  assert.match(interiorPrompt(o), /按现有楼层设计/);
});

test("only the first interior candidate auto-opens the first floor of the edited building", () => {
  const after = { building: { plan: { rooms: ["hall"] } } };
  const candidate = {
    lastTarget: "building",
    diff: [{}, after],
    summary: { focus: "chair" },
  };
  assert.equal(newInterior({ view: "formal", candidate }), null);
  assert.equal(newInterior({ view: "previous", candidate }), null);
  assert.equal(newInterior({ view: "candidate", candidate }), "building");
  candidate.component = "level1";
  assert.equal(newInterior({ view: "candidate", candidate }), null);
  candidate.component = null;
  candidate.diff = [after, after];
  assert.equal(newInterior({ view: "candidate", candidate }), null);
});
