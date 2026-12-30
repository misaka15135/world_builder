import routes from "./routes.json" with { type: "json" };

const studioKey = "wb.studio.v1";
const contextHeader = "X-WB-Context";
const accountOnly = new Set(["login", "logout", "info"]);

export class RequestError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

// The launch fragment is local to this tab. Reloading reconnects to the same workspace.
function sessionToken() {
  const key = "wb.api.v1";
  if (location.hash.length > 1) {
    sessionStorage.setItem(key, location.hash.slice(1));
    history.replaceState(null, "", location.pathname);
  }
  return sessionStorage.getItem(key);
}

export class WorkbenchClient {
  constructor(
    token,
    transport = globalThis.fetch.bind(globalThis),
    onExpired,
    { studio = false } = {},
  ) {
    this.token = token;
    this.transport = transport;
    this.onExpired = onExpired;
    this.studio = studio;
    this.context = null;
  }

  async request(operation, params = {}) {
    if (!Object.hasOwn(routes, operation)) throw Error("未知操作");
    const [method, path] = routes[operation];
    const headers = {};
    const options = { method, headers, redirect: "error", cache: "no-store" };
    let url = path;
    if (method === "GET") {
      const query = new URLSearchParams(params).toString();
      if (query) url += "?" + query;
    } else if (operation === "project" && params instanceof Blob) {
      headers["Content-Type"] = "application/zip";
      options.body = params;
    } else if (method === "POST") {
      headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(params);
    }
    if (
      ((operation === "status" && params.brief) ||
        (operation === "job" &&
          ["generate", "edit", "locate"].includes(params.action)) ||
        (operation === "skills" && params.action === "verify")) &&
      globalThis.AbortSignal?.timeout
    )
      options.signal = AbortSignal.timeout(15000);
    return this.send(
      url,
      options,
      operation === "session" && params.info === true ? "info" : operation,
    );
  }

  download(path = routes.download[1], origin = location.origin, received) {
    const url = new URL(path, origin + "/");
    if (
      !path ||
      url.origin !== origin ||
      url.pathname !== routes.download[1] ||
      url.username ||
      url.password ||
      url.hash
    )
      throw Error("下载地址不属于当前工作室");
    return this.send(
      url.pathname + url.search,
      {
        method: "GET",
        headers: {},
        redirect: "error",
        cache: "no-store",
      },
      "download",
      received,
    );
  }

  async send(url, options, operation, received) {
    if (this.token) options.headers.Authorization = "Bearer " + this.token;
    // Only the ticket survives a reload. Each tab must first read its session.
    const guarded = this.studio && this.token && !accountOnly.has(operation);
    const sent = this.context;
    if (guarded) {
      if (sent) options.headers[contextHeader] = sent;
      else if (operation !== "session")
        throw new RequestError("尚未获取工作区状态，请刷新页面", 409);
    }
    const stale = () => guarded && this.context !== sent;
    const changed = () => new RequestError("工作区已切换，请刷新页面", 409);
    let response, result;
    try {
      response = await this.transport(url, options);
      if (response.status === 401 && this.token) this.onExpired?.();
      result =
        operation === "download" && response.ok
          ? await response.blob()
          : await response.json();
    } catch {
      if (stale()) throw changed();
      if (this.studio && this === client && !response)
        connectionChanged?.(false);
      throw new RequestError(
        "无法读取工作台的响应",
        response?.ok ? 0 : response?.status || 0,
      );
    }
    // Another response may have changed projects even while this body loaded.
    // Ignore old results, including downloads and errors that could cause retries.
    if (stale()) throw changed();
    if (!response.ok)
      throw new RequestError(result.error || "工作台请求失败", response.status);
    if (guarded) {
      const next = response.headers.get(contextHeader);
      if (!/^[a-f0-9]{32}$/.test(next || ""))
        throw new RequestError("工作区标识无效，请刷新页面", 409);
      this.context = next;
    }
    if (operation === "download") received?.(response.headers);
    return operation === "download" ? result : result.data;
  }
}

let client;
let heartbeat;
let connectionChanged;
export function watchConnection(callback) {
  connectionChanged = callback;
}
export let studioHosts = [];

function clearSession() {
  clearInterval(heartbeat);
  sessionStorage.removeItem(studioKey);
  // Reload to clear scene buffers, drafts, async work and active selection.
  location.reload();
}

function studioClient(token) {
  client = new WorkbenchClient(token, undefined, clearSession, {
    studio: true,
  });
  if (token) {
    clearInterval(heartbeat);
    const current = client;
    heartbeat = setInterval(() => {
      const signal = (ok) => {
        if (current === client) connectionChanged?.(ok);
      };
      current.request("session", { info: true }).then(
        () => signal(true),
        () => signal(false),
      );
    }, 60000);
  }
}

// A native launch fragment always belongs to the local desktop adapter.
export async function connect() {
  const local = sessionToken();
  if (local) {
    client = new WorkbenchClient(local);
    return "desktop";
  }
  const token = sessionStorage.getItem(studioKey);
  studioClient(token);
  try {
    const info = await client.request("session", { info: true });
    if (info?.studio) {
      studioHosts = info.hosts || [];
      return token ? "studio" : "login";
    }
  } catch (err) {
    if (err.status !== 404 && err.status !== 401) throw err;
  }
  return "desktop";
}

export async function signIn(username, password) {
  const data = await api("login", { username, password });
  if (!data?.token) throw Error("登录失败，请重新登录");
  sessionStorage.setItem(studioKey, data.token);
  studioClient(data.token);
}

export async function signOut() {
  await api("logout");
  clearSession();
}

export async function saveDownload(path, filename) {
  let source;
  const blob = await client.download(path, location.origin, (headers) => {
    const revision = headers.get("X-WB-Revision");
    const contentHash = headers.get("X-WB-Content-Hash");
    if (revision !== null && contentHash)
      source = { revision: Number(revision), contentHash };
  });
  const link = document.createElement("a");
  link.download = filename;
  link.href = URL.createObjectURL(blob);
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  return { source, bytes: blob.size };
}

export function api(operation, params) {
  client ??= new WorkbenchClient(sessionToken());
  return client.request(operation, params);
}
