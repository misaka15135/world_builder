import test from "node:test";
import assert from "node:assert/strict";
import {
  WorkbenchClient,
  api,
  connect,
  signIn,
  signOut,
  studioHosts,
} from "../../ui/client.js";
import { requestIdentifier } from "../../ui/interaction.js";
import { canWrite, editStatus, sourcePayload } from "../../ui/studio-access.js";

const contextHeader = "X-WB-Context";
const contexts = ["a", "b", "c", "d"].map((c) => c.repeat(32));
const contextual = (ctx, data = {}) =>
  Response.json({ data }, { headers: { [contextHeader]: ctx } });

function newStudioClient(transport) {
  return new WorkbenchClient("current", transport, undefined, { studio: true });
}

test("the studio request context follows project and lease changes, including ZIP and binary downloads", async () => {
  const [initial, edited, released, imported] = contexts;
  const seen = [];
  const client = newStudioClient(async (url, { headers, method, body }) => {
    seen.push(headers[contextHeader]);
    if (url === "/api/v2/session") return contextual(initial);
    if (url === "/api/v2/projects" && typeof body === "string")
      return contextual(JSON.parse(body).action === "open" ? edited : released);
    if (url === "/api/v2/projects" && method === "POST")
      return contextual(imported);
    if (url.startsWith("/api/v2/delivery"))
      return new Response("zip", { headers: { [contextHeader]: imported } });
    return contextual(imported);
  });
  await assert.rejects(
    client.request("project", { action: "new", name: "premature" }),
    {
      status: 409,
    },
  );
  await client.request("session");
  await client.request("session");
  await client.request("project", { action: "open", id: "first", write: true });
  await client.request("project", { action: "lease", write: false });
  await client.request("project", new Blob(["package"]));
  await client.download("/api/v2/delivery", "https://studio.test");
  await client.download(
    "/api/v2/delivery?key=" + imported,
    "https://studio.test",
  );
  await client.request("job", { action: "generate", text: "room" });
  assert.deepEqual(seen, [
    undefined,
    initial,
    initial,
    edited,
    released,
    imported,
    imported,
    imported,
  ]);
});

test("late JSON, binary and interrupted responses cannot restore a previous workspace or trigger a retry", async () => {
  const [before, after] = contexts;
  const pending = [];
  const observed = [];
  const client = newStudioClient(async (url, { headers }) => {
    observed.push(headers[contextHeader]);
    if (url === "/api/v2/session") return contextual(before);
    if (url === "/api/v2/projects") return contextual(after);
    const response = contextual(before, { name: "old" });
    const deferred = Promise.withResolvers();
    pending.push(deferred);
    response.json = response.blob = () => deferred.promise;
    return response;
  });
  await client.request("session");
  const delayed = [
    client.request("scene"),
    client.download("/api/v2/delivery", "https://studio.test"),
    client.request("status"),
  ];
  await client.request("project", { action: "lease", write: false });
  pending[0].resolve({ data: { name: "old" } });
  pending[1].resolve(new Blob(["old"]));
  pending[2].reject(new Error("lost during project switch"));
  await Promise.all(
    delayed.map((request) => assert.rejects(request, { status: 409 })),
  );
  await client.request("projects");
  assert.deepEqual(observed, [
    undefined,
    before,
    before,
    before,
    before,
    after,
  ]);
});

test("a stale tab cannot adopt a server context from a conflict or an invalid response", async () => {
  const [older, latest] = contexts;
  const replies = [
    contextual(older),
    Response.json(
      { error: "刷新后继续" },
      { status: 409, headers: { [contextHeader]: latest } },
    ),
    contextual("wrong"),
    Response.json({ data: {} }),
    contextual(older),
  ];
  const seen = [];
  const client = newStudioClient(async (_, options) => {
    seen.push(options.headers[contextHeader]);
    return replies.shift();
  });
  await client.request("session");
  await assert.rejects(
    client.request("project", { action: "open", id: "another", write: true }),
    { status: 409, message: "刷新后继续" },
  );
  await assert.rejects(client.request("scene"), { status: 409 });
  await assert.rejects(client.request("scene"), { status: 409 });
  await client.request("projects");
  assert.deepEqual(seen, [undefined, older, older, older, older]);
});

test("desktop needs no lease, studio requires an explicit write grant", () => {
  assert.equal(canWrite({}), true);
  for (const studio of [{}, { writable: 1 }, { writable: false }])
    assert.equal(canWrite({ studio }), false);
  assert.equal(canWrite({ studio: { writable: true } }), true);
  assert.equal(editStatus({ writer: "Lee" }), "Lee 正在编辑");
  assert.equal(editStatus({ writer: null }), "可获取编辑权");
  assert.equal(editStatus({ writable: true }), "你正在编辑");
});

test("UTF-8 knowledge upload sends text, title and the chosen consent only", async () => {
  const file = new File(["\ufeff材料表"], "场馆.MD");
  assert.deepEqual(await sourcePayload(file, false), {
    title: file.name,
    text: "材料表",
    share: false,
  });
  for (const bad of [
    undefined,
    new File(["   "], "a.txt"),
    new File([Uint8Array.of(0xff)], "bad.md"),
    new File(["NUL\0"], "binary.md"),
    new File(["text"], "x".repeat(128) + ".txt"),
    new File(["x".repeat(1_000_001)], "chars.md"),
    new File(["x"], "secret.exe"),
    { name: "over.txt", size: 4_000_001 },
  ])
    await assert.rejects(sourcePayload(bad, true));
});

test("a LAN browser without randomUUID can correlate interrupted scene requests", () => {
  const id = requestIdentifier({ getRandomValues: (bytes) => bytes.fill(13) });
  assert.equal(id, "0d".repeat(16));
});

test("WIR and derived files travel over authenticated same-origin binary requests", async () => {
  const origin = "http://studio.local:8093";
  const zip = new Blob(["PK..."]);
  const requests = [];
  const client = new WorkbenchClient("test", async (url, options) => {
    requests.push([url, options]);
    return options.method === "POST"
      ? Response.json({ data: {} })
      : new Response(zip);
  });
  await client.request("project", zip);
  const [path, opts] = requests[0];
  assert.equal(path, "/api/v2/projects");
  assert.equal(opts.body, zip);
  assert.equal(opts.headers["Content-Type"], "application/zip");
  for (const url of [
    "/api/v2/delivery",
    "api/v2/delivery?key=" + contexts[1],
  ]) {
    const blob = await client.download(url, origin);
    assert.equal(await blob.text(), "PK...");
  }
  for (const [, options] of requests) {
    assert.equal(options.headers.Authorization, "Bearer test");
    assert.equal(options.redirect, "error");
    assert.equal(options.cache, "no-store");
  }
  for (const path of [
    "//other.test/file",
    origin + "//other.test/file",
    "https://studio.local:8093/file",
    "http://user@studio.local:8093/file",
    "/api/v2/delivery#fragment",
  ])
    assert.throws(() => client.download(path, origin));
  assert.equal(requests.length, 3);
});

test("only an authenticated 401 invalidates the current session", async () => {
  let count = 0;
  const transport = async () =>
    Response.json({ error: "重登" }, { status: 401 });
  for (const token of [null, "token"]) {
    const client = new WorkbenchClient(token, transport, () => count++);
    await assert.rejects(client.request("session", { info: true }), {
      status: 401,
    });
    assert.equal(count, token ? 1 : 0);
  }
});

test("studio login, heartbeat, reconnect and logout remain separate from a desktop launch", async (t) => {
  const saved = new Map(),
    requests = [];
  let interval,
    reloads = 0;
  Object.assign(globalThis, {
    location: { hash: "", pathname: "/", reload: () => reloads++ },
    sessionStorage: {
      getItem: (key) => saved.get(key),
      setItem: (key, value) => saved.set(key, value),
      removeItem: (key) => saved.delete(key),
    },
    history: {
      replaceState: () => {
        location.hash = "";
      },
    },
  });
  t.after(() => {
    for (const key of ["location", "sessionStorage", "history"])
      delete globalThis[key];
  });
  t.mock.method(globalThis, "fetch", async (url, options) => {
    requests.push([url, options]);
    const data =
      url === "/api/v2/session" && options.method === "POST"
        ? { token: "temporary" }
        : { studio: true, hosts: ["model.local"] };
    return contextual(contexts[0], data);
  });
  t.mock.method(globalThis, "setInterval", (call, ms) => {
    interval = { call, ms };
    return 1;
  });
  t.mock.method(globalThis, "clearInterval", () => {
    interval = null;
  });
  assert.equal(await connect(), "login");
  assert.deepEqual(studioHosts, ["model.local"]);
  await signIn("reader", "test-only");
  assert.equal(requests[0][1].headers.Authorization, undefined);
  assert.equal(requests[1][1].headers.Authorization, undefined);
  assert.equal(requests[1][0], "/api/v2/session");
  assert.deepEqual([...saved.values()], ["temporary"]);
  assert.equal(interval.ms, 60_000);
  interval.call();
  assert.equal(requests[2][0], "/api/v2/session?info=true");
  assert.equal(requests[2][1].headers.Authorization, "Bearer temporary");
  await api("session");
  await api("projects");
  assert.equal(requests.at(-1)[1].headers[contextHeader], contexts[0]);
  interval.call();
  assert.equal(requests.at(-1)[1].headers[contextHeader], undefined);
  assert.equal(await connect(), "studio");
  await api("session");
  assert.equal(requests.at(-1)[1].headers[contextHeader], undefined);
  await signOut();
  assert.equal(requests.at(-1)[0], "/api/v2/session");
  assert.equal(requests.at(-1)[1].method, "DELETE");
  assert.equal(requests.at(-1)[1].body, undefined);
  assert.equal(requests.at(-1)[1].headers[contextHeader], undefined);
  assert.equal(interval, null);
  assert.equal(saved.size, 0);
  assert.equal(reloads, 1);
  location.hash = "#native";
  const before = requests.length;
  assert.equal(await connect(), "desktop");
  assert.equal(location.hash, "");
  assert.equal(requests.length, before);
  await api("session");
  await api("scene");
  assert.equal(requests.at(-1)[1].headers.Authorization, "Bearer native");
  assert.equal(requests.at(-1)[1].headers[contextHeader], undefined);
});
