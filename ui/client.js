import routes from "./routes.json" with { type: "json" };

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
  constructor(token, transport = globalThis.fetch.bind(globalThis)) {
    this.token = token;
    this.transport = transport;
  }

  async request(operation, params = {}) {
    if (!Object.hasOwn(routes, operation)) throw Error("未知操作");
    const [method, path] = routes[operation];
    const headers = { Authorization: "Bearer " + this.token };
    const options = { method, headers, redirect: "error", cache: "no-store" };
    let url = path;
    if (method === "GET") {
      const query = new URLSearchParams(params).toString();
      if (query) url += "?" + query;
    } else {
      headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(params);
    }
    if (
      ((operation === "status" && params.brief) || operation === "start") &&
      globalThis.AbortSignal?.timeout
    )
      options.signal = AbortSignal.timeout(15000);
    let response, result;
    try {
      response = await this.transport(url, options);
      result = await response.json();
    } catch {
      throw new RequestError("无法读取本机工作台的响应", 0);
    }
    if (!response.ok)
      throw new RequestError(
        result.error || "本机工作台请求失败",
        response.status,
      );
    return result.data;
  }
}

let client;
export function api(operation, params) {
  client ??= new WorkbenchClient(sessionToken());
  return client.request(operation, params);
}
