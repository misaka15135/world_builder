import test from "node:test";
import assert from "node:assert/strict";
import {
  SceneIndex,
  editable,
  displayMaterials,
  displayChange,
} from "../../ui/scene-index.js";
import { WorkbenchClient } from "../../ui/client.js";
import { readScene } from "../../ui/preview-buffers.js";
import {
  Drafts,
  elapsedText,
  observeJob,
  submitJob,
} from "../../ui/interaction.js";

test("finish summaries preserve object names, unknown ids and counts", () => {
  const labels = { opal: "乳白色", teal: "孔雀绿" };
  assert.equal(
    displayChange("opal 灯罩 · opal → 墨绿", labels),
    "opal 灯罩 · 乳白色 → 墨绿",
  );
  assert.equal(
    displayChange("床尾巾 · teal → opal × 2", labels),
    "床尾巾 · 孔雀绿 → 乳白色 × 2",
  );
  assert.equal(displayChange("新增 teal", labels), "新增 teal");
  assert.equal(
    displayChange("凳子 · custom → constructor", labels),
    "凳子 · custom → constructor",
  );
});

test("changing scope preserves the exact draft until successful submission", () => {
  const drafts = new Drafts(),
    input = { value: "" };
  drafts.switchTo("$generate", input);
  input.value = "咖啡厅";
  drafts.switchTo("chair", input);
  assert.equal(input.value, "");
  input.value = "只改椅背";
  drafts.switchTo(null, input);
  drafts.switchTo("chair", input);
  assert.equal(input.value, "只改椅背");
  drafts.switchTo("$generate", input);
  drafts.submitted("chair", input);
  assert.equal(input.value, "咖啡厅");
  drafts.switchTo("chair", input);
  assert.equal(input.value, "");
  drafts.clear(input);
  assert.equal(drafts.text.size, 0);
});

test("progress retries safe reads with backoff only", async () => {
  let n = 0;
  const delays = [];
  const read = async () => {
    if (++n < 4) throw { status: n === 1 ? 0 : 502 };
    return 42;
  };
  assert.equal(
    await observeJob(
      read,
      () => {},
      async (ms) => delays.push(ms),
    ),
    42,
  );
  assert.deepEqual(delays, [400, 800, 1600]);
  await assert.rejects(
    observeJob(
      async () => {
        throw { status: 409 };
      },
      () => {},
    ),
    { status: 409 },
  );
  assert.equal(elapsedText(65341), "1:05");
});

test("an interrupted POST resumes only the exact job without replay", async () => {
  for (const running of [true, false]) {
    const calls = [];
    const api = async (action, args) => {
      calls.push(action);
      if (action === "job") {
        assert.ok(args.requestId);
        throw { status: 0 };
      }
      return { requestId: "mine", id: "worker", running };
    };
    assert.equal(await submitJob(api, {}, () => {}, "mine"), "worker");
    await assert.rejects(
      submitJob(api, {}, () => {}, "other"),
      /核实/,
    );
    assert.deepEqual(calls, ["job", "status", "job", "status"]);
  }
});

test("scene requests keep the selected scope and skill trials use a separate resource", async () => {
  const calls = [];
  const api = async (operation, params) => calls.push([operation, params]);
  const common = { text: "调整", requestId: "draft" };
  const study = {
    ring_radius_m: 0.3,
    tube_radius_m: 0.04,
    drop_m: 1.8,
    rib_count: 6,
  };
  for (const args of [
    { text: common.text, target: null, component: null, source: null },
    { text: common.text, target: "lamp", component: "arm", source: "previous" },
    {
      text: common.text,
      locate: true,
      target: null,
      component: null,
      source: "candidate",
    },
    { study },
  ])
    await submitJob(api, args, assert.fail, common.requestId);
  assert.deepEqual(calls, [
    ["job", { action: "generate", ...common }],
    [
      "job",
      {
        action: "edit",
        target: "lamp",
        component: "arm",
        source: "previous",
        ...common,
      },
    ],
    ["job", { action: "locate", source: "candidate", ...common }],
    ["skills", { action: "verify", study, requestId: "draft" }],
  ]);
});

test("reusing vertex buffers never reuses stale overrides or texture bindings", async () => {
  const key = "7".repeat(64),
    first = "a".repeat(64),
    second = "b".repeat(64);
  const old = {
    format: "Preview-1",
    meshes: [
      {
        meshId: key + "@original",
        positions: [1, 2, 3],
        normals: [1, 0, 0],
        indices: [0],
        uv0: [0, 0.3],
        parts: [{ slot: 1 }],
      },
    ],
    textures: [{ textureId: first, dataBase64: "image" }],
  };
  const reused = await readScene(
    async (op, args) => {
      assert.equal(op, "scene");
      assert.deepEqual(args.known.split(","), [key, first]);
      return {
        snap: {
          format: "PreviewDelta-1",
          meshes: [{ meshId: key + "@copy", reuse: key, parts: [{ slot: 2 }] }],
          textures: [
            { textureId: first, reuse: first },
            { textureId: second, dataBase64: "new" },
          ],
        },
      };
    },
    { previous: true },
    old,
  );
  const mesh = reused.snap.meshes[0];
  assert.equal(reused.snap.format, "Preview-1");
  assert.deepEqual(mesh, {
    ...old.meshes[0],
    meshId: key + "@copy",
    parts: [{ slot: 2 }],
  });
  assert.equal(mesh.positions, old.meshes[0].positions);
  assert.equal(reused.snap.textures[0].dataBase64, "image");
  assert.equal(reused.snap.textures[1].dataBase64, "new");
  assert.equal(old.meshes[0].parts[0].slot, 1);
  let calls = 0;
  const fresh = await readScene(
    async (op, args) => {
      calls++;
      if (args.known)
        return {
          snap: {
            format: "PreviewDelta-1",
            meshes: [{ meshId: first, reuse: key }],
          },
        };
      return { snap: old };
    },
    {},
    old,
  );
  assert.equal(calls, 2);
  assert.equal(fresh.snap, old);
});

test("scene tree indexes owners, folded components and replacement", () => {
  const tree = new SceneIndex();
  tree.rebuild({
    objects: [
      { id: "group_1", parentId: null },
      {
        id: "desk",
        kind: "item_table",
        assetRef: "A",
        parentId: "group_1",
        geometry: {},
      },
    ],
    snap: {
      objects: [{ objectId: "desk", meshId: "mesh" }],
      meshes: [
        {
          meshId: "mesh",
          components: {
            nodes: [{ id: "top", name: "台面", kind: "face" }],
            spans: { top: [1] },
          },
        },
      ],
    },
  });
  assert.equal(tree.byId.get("desk::top").owner, "desk");
  assert.ok(tree.folded.has("desk"));
  assert.ok(editable(tree.byId.get("group_1")));
  tree.rebuild({ objects: [] });
  assert.equal(tree.byId.size, 0);
  assert.equal(tree.sceneGroups.size, 0);
});

test("inspector uses current slots on a selected part, furniture and instance", () => {
  const mesh = {
    meshId: "chair@one",
    parts: [
      { first: 0, count: 18, slot: 0 },
      { first: 18, count: 18, slot: 2 },
    ],
    components: {
      nodes: [
        { id: "chair" },
        { id: "seat", parentId: "chair" },
        { id: "back", parentId: "chair" },
      ],
      spans: { seat: [9, 9], back: [18, 18] },
    },
  };
  const snap = {
    objects: [
      {
        objectId: "one",
        meshId: mesh.meshId,
        materialIds: ["oak", "unused", "pine"],
      },
    ],
    meshes: [mesh],
  };
  assert.deepEqual(displayMaterials(snap, "one"), ["oak", "pine"]);
  assert.deepEqual(displayMaterials(snap, "one", "back"), ["pine"]);
  assert.deepEqual(displayMaterials(snap, "one", "seat"), ["oak"]);
  assert.deepEqual(displayMaterials(snap, "one", "chair"), ["oak", "pine"]);
  assert.deepEqual(displayMaterials(snap, "one", "missing"), []);
});

test("transport keeps credentials out of paths, rejects unknown operations and reports errors", async () => {
  const calls = [];
  const client = new WorkbenchClient("fixture", async (path, options) => {
    calls.push([path, options]);
    return options.method === "GET"
      ? Response.json({ data: 1 })
      : Response.json({ error: "确认已过期" }, { status: 409 });
  });
  assert.equal(await client.request("status", { cursor: 3 }), 1);
  await assert.rejects(
    client.request("job", { action: "confirm", id: "task", choiceId: "old" }),
    /已过期/,
  );
  await assert.rejects(client.request("constructor"), /未知操作/);
  assert.equal(calls.length, 2);
  assert.equal(calls[0][0], "/api/v2/jobs?cursor=3");
  assert.equal(calls[1][1].headers.Authorization, "Bearer fixture");
  assert.equal(JSON.parse(calls[1][1].body).id, "task");
});
