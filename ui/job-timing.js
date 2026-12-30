// BrowserTiming-1. One page, one observed run. Values measure local work
// after responses arrive, excluding polling, server work and network retries.
let last;

export function beginViewTiming(id) {
  const timing = { runId: id, previewMs: 0, previews: 0 };
  last = timing;
  return {
    preview(ms) {
      timing.previewMs += ms;
      timing.previews++;
    },
    result(ms) {
      timing.resultMs = ms;
    },
  };
}

export function viewTiming(id) {
  return id && id === last?.runId ? { ...last } : null;
}
