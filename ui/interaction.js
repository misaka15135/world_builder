// Buffer input in memory per project and scope, including hidden comparison views.
export class Drafts {
  text = new Map();
  key = null;

  switchTo(key, input) {
    if (key === this.key) return;
    if (this.key) {
      this.text.delete(this.key);
      if (input.value) this.text.set(this.key, input.value);
      if (this.text.size > 100) this.text.delete(this.text.keys().next().value);
    }
    this.key = key;
    input.value = this.text.get(key) || "";
  }

  clear(input) {
    this.key = null;
    this.text.clear();
    input.value = "";
  }

  submitted(key, input) {
    this.text.delete(key);
    if (key === this.key) input.value = "";
  }
}

export const planType = (kind) =>
  ({
    habitat: "密封舱群 · 静态外观",
    gameMap: "游戏地图",
    urban: "城市分区与渲染复查",
    compose: "自主组合建模",
    town: "运河城 · 静态外观",
    hall: "双层阅览厅",
    landscape: "自然景观与地表分区",
  })[kind] || "场景建模";

export function elapsedText(ms) {
  const seconds = Math.max(0, Math.floor(ms / 1000));
  return Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0");
}

// Only observation is safe to replay. A lost POST is never blindly resubmitted.
export const transient = (error) => error.status === 0 || error.status >= 500;
export const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export async function observeJob(read, interrupted, pause = delay) {
  let retry = 0;
  for (;;) {
    try {
      return await read();
    } catch (error) {
      if (!transient(error)) throw error;
      const delay = Math.min(4000, 400 * 2 ** retry++);
      interrupted(delay);
      await pause(delay);
    }
  }
}

// Correlate an interrupted acknowledgement with the single local worker.
// Never replay a write or attach to another tab's unrelated job.
export function requestIdentifier(provider = globalThis.crypto) {
  if (typeof provider.randomUUID === "function") return provider.randomUUID();
  // HTTP on a LAN may lack randomUUID even when random bytes are supported.
  return Array.from(provider.getRandomValues(new Uint8Array(16)), (v) =>
    v.toString(16).padStart(2, "0"),
  ).join("");
}

export async function submitJob(
  api,
  args,
  interrupted,
  requestId = requestIdentifier(),
) {
  try {
    const { text, locate, target, component, source, study } = args;
    if (study)
      return await api("skills", { action: "verify", study, requestId });
    if (locate)
      return await api("job", { action: "locate", text, source, requestId });
    if (target)
      return await api("job", {
        action: "edit",
        text,
        target,
        component,
        source,
        requestId,
      });
    return await api("job", { action: "generate", text, requestId });
  } catch (error) {
    if (!transient(error)) throw error;
    interrupted();
    const current = await observeJob(
      () => api("status", { brief: true }),
      interrupted,
    );
    if (current.requestId === requestId && current.id) return current.id;
    throw Error("未能核实本次提交，已保留输入。请刷新工作台查看当前任务。");
  }
}
