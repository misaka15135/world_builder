import { courtLabel } from "./interior.js";

export const editable = (o) =>
  !!(
    (o?.component && !o.readOnly) ||
    o?.editableGroup ||
    (o?.assetRef && (o.finishable || !["floor", "wall"].includes(o.kind)))
  );

// HTTP v1 may leave a native finish id in the two material positions of
// a change line. Only localize those positions, never object names or logs.
export function displayChange(line, names) {
  const name = (id) => (Object.hasOwn(names, id) ? names[id] : id);
  return line.replace(
    / · (\S+) → (\S+)( × \d+)?$/u,
    (_, before, after, count = "") =>
      " · " + name(before) + " → " + name(after) + count,
  );
}
// Snapshot slots include per-instance paint. A component can share one large
// material run with its neighbours, or intersect several runs.
export function displayMaterials(snap, id, component) {
  const instance = snap?.objects.find((o) => o.objectId === id);
  if (!instance) return [];
  const mesh = snap.meshes.find((m) => m.meshId === instance.meshId);
  if (!mesh?.parts) return [];
  let spans;
  if (component) {
    const tree = mesh.components;
    if (!tree) return [];
    const scope = new Set([component]);
    for (const node of tree.nodes)
      if (scope.has(node.parentId)) scope.add(node.id);
    spans = [...scope]
      .map((k) => tree.spans[k])
      .filter(Boolean)
      .sort(([a], [b]) => a - b);
  }
  let i = 0;
  const ids = new Set();
  for (const part of mesh.parts) {
    if (spans) {
      while (i < spans.length && spans[i][0] + spans[i][1] <= part.first) i++;
      if (i === spans.length) break;
      if (part.first + part.count <= spans[i][0]) continue;
    }
    const key = instance.materialIds[part.slot];
    if (key) ids.add(key);
  }
  return [...ids];
}

export class SceneIndex {
  byId = new Map();
  branches = new Map();
  sceneGroups = new Map();
  folded = new Set();
  seenParts = new Set();

  rebuild(s) {
    const { byId, branches, sceneGroups, seenParts, folded } = this;
    byId.clear();
    branches.clear();
    sceneGroups.clear();
    const register = (o) => {
      byId.set(o.id, o);
      if (!branches.has(o.parentId)) branches.set(o.parentId, []);
      branches.get(o.parentId).push(o);
    };
    const trees = new Map(
      s.snap?.meshes
        .filter((m) => m.components)
        .map((m) => [m.meshId, m.components]) || [],
    );
    const meshMap = new Map(
      s.snap?.objects.map((o) => [o.objectId, o.meshId]) || [],
    );
    for (const o of s.objects) {
      o.finishable =
        s.settings?.generator === "Compose-1" &&
        ["wall", "floor"].includes(o.kind) &&
        !o.geometry?.landRegions;
      register(o);
    }
    for (const o of s.objects) {
      if (!o.assetRef) continue;
      if (o.geometry?.external && byId.has(o.parentId))
        (byId.get(o.parentId).attachedIds ||= []).push(o.id);
      let parent = o.parentId;
      while (parent) {
        if (!sceneGroups.has(parent)) sceneGroups.set(parent, []);
        sceneGroups.get(parent).push(o.id);
        parent = byId.get(parent)?.parentId;
      }
      const model = trees.get(meshMap.get(o.id));
      if (!model) continue;
      const prefix = o.id + "::";
      const first = !seenParts.has(o.id);
      if (first) {
        seenParts.add(o.id);
        folded.add(o.id);
      }
      for (const part of model.nodes) {
        const key = prefix + part.id;
        const activity =
          /^level\d+$/.test(part.id) &&
          courtLabel(o.geometry.architecture, part.id);
        const room = o.geometry.architecture?.subdivision?.[
          part.id.split("/")[0]
        ]?.find((r) => r.id === part.id);
        const node = {
          id: key,
          parentId: part.parentId ? prefix + part.parentId : o.id,
          component: part.id,
          owner: o.id,
          readOnly: !!o.geometry?.external || part.id === "retained",
          landRegion: part.kind === "landRegion",
          appearanceOnly:
            !o.geometry?.architecture && part.kind !== "landRegion",
          name: activity ? part.id.slice(5) + "F · " + activity : part.name,
          kind: part.kind,
          room,
          windows: part.windows,
          leaf: !!model.spans[part.id],
          params: {},
        };
        if (first && !node.leaf) folded.add(key);
        register(node);
      }
    }
    for (const [key, ids] of sceneGroups) {
      const group = byId.get(key);
      if (group)
        group.editableGroup =
          group.id.startsWith("group_") &&
          ids.every((i) => byId.get(i)?.kind.startsWith("item_"));
    }
  }
}
