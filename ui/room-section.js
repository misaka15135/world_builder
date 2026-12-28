// Components-1 room cutaway, building-local ENU metres. The source mesh,
// component paths and full-building picking index are never edited.
function extent(raw, start, n) {
  const box = [Infinity, Infinity, -Infinity, -Infinity];
  for (let j = start; j < start + n; j++) {
    const p = 3 * raw.indices[j];
    for (let a = 0; a < 2; a++) {
      box[a] = Math.min(box[a], raw.positions[p + a]);
      box[a + 2] = Math.max(box[a + 2], raw.positions[p + a]);
    }
  }
  return box;
}

function overlaps(a, b) {
  return a[0] < b[2] && a[1] < b[3] && a[2] > b[0] && a[3] > b[1];
}

function nearestEdge(box, bounds, margin) {
  const axis = box[2] - box[0] < box[3] - box[1] ? 0 : 1;
  const centre = (box[axis] + box[axis + 2]) / 2;
  const edge = centre < (bounds[axis] + bounds[axis + 2]) / 2 ? axis : axis + 2;
  return Math.abs(centre - bounds[edge]) <= margin ? edge : -1;
}

function appendRoom(raw, rows, clip, sides) {
  const local = {
    positions: [],
    normals: [],
    indices: [],
    parts: [],
    byVertex: [],
    sides,
  };
  if (raw.uv0) local.uv0 = [];
  let slot = 0;
  rows.sort((a, b) => a.start - b.start);
  for (const { key, start, n, context, window, height } of rows) {
    const map = new Map();
    for (let i = start; i < start + n;) {
      while (raw.parts[slot].first + raw.parts[slot].count <= i) slot++;
      const group = raw.parts[slot];
      const end = Math.min(group.first + group.count, start + n);
      local.parts.push({
        ...group,
        first: local.indices.length,
        count: end - i,
      });
      for (; i < end; i++) {
        const index = raw.indices[i];
        if (!map.has(index)) {
          map.set(index, local.byVertex.length);
          local.byVertex.push(window || key);
          // The architectural context consists of axis-aligned solids. Trim
          // their end faces to the cut, retaining the material and closed ends.
          for (let axis = 0; axis < 3; axis++) {
            const j = index * 3 + axis;
            const p = raw.positions[j];
            const trimmed =
              context && axis < 2
                ? Math.max(clip[axis], Math.min(p, clip[axis + 2]))
                : p;
            local.positions.push(
              axis === 2 && height !== undefined
                ? Math.min(trimmed, height)
                : trimmed,
            );
            local.normals.push(raw.normals[j]);
          }
          if (raw.uv0)
            local.uv0.push(raw.uv0[index * 2], raw.uv0[index * 2 + 1]);
        }
        local.indices.push(map.get(index));
      }
    }
  }
  return local;
}

export function roomSection(raw, room, links) {
  const bounds = room?.boundsM;
  if (
    !room?.id ||
    bounds?.length !== 4 ||
    !bounds.every(Number.isFinite) ||
    !raw.components?.spans
  )
    return null;
  const path = room.id,
    level = path.split("/")[0];
  const linked = new Set(
    links || raw.components.nodes?.find((n) => n.id === path)?.windows,
  );
  const faces = new Set(
    [...linked].map((key) => key.slice(0, key.lastIndexOf("/"))),
  );
  const rows = [],
    bays = new Map();
  for (const [key, [start, n]] of Object.entries(raw.components.spans)) {
    const row = { key, start, n };
    if (key.startsWith(path + "/")) {
      const name = key.slice(path.length + 1);
      // Ceiling fixtures belong to the room but hang in space in a roofless
      // view. They remain selectable in the full floor and the object tree.
      if (
        /^pendant\d+\/|^fittings\/(?:joist|guideLine|guideTray|guideLamp)\d+$/.test(
          name,
        )
      )
        continue;
      if (/^fittings\/(?:partition|skirting|frieze)\d+$/.test(name))
        row.edge = nearestEdge(extent(raw, start, n), bounds, 0.18);
      rows.push(row);
    } else if (key.startsWith(level + "/")) {
      const slab = /^level\d+\/slab\d+$/.test(key);
      const shared = /\/fittings\/partition\d+$/.test(key);
      if (!slab && !shared) continue;
      row.box = extent(raw, start, n);
      if (shared) {
        row.edge = nearestEdge(row.box, bounds, 0.015);
        if (row.edge < 0 || !overlaps(row.box, bounds)) continue;
      }
      row.context = true;
      rows.push(row);
    } else if (linked.size) {
      const window = /^(.+\/window\d+)(?:\/|$)/.exec(key)?.[1];
      if (!window || !faces.has(window.slice(0, window.lastIndexOf("/"))))
        continue;
      row.box = extent(raw, start, n);
      row.context = true;
      row.window = window;
      if (!bays.has(window)) bays.set(window, []);
      bays.get(window).push(row);
    }
  }
  const clip = [
    bounds[0] - 0.08,
    bounds[1] - 0.08,
    bounds[2] + 0.08,
    bounds[3] + 0.08,
  ];
  const sides = new Set();
  // A linked window is an entire facade bay. Neighbouring bays of the same
  // facade can straddle a partition, so retain just their intersecting part.
  for (const [window, parts] of bays) {
    const box = [0, 1, 2, 3].map((a) =>
      (a < 2 ? Math.min : Math.max)(...parts.map((p) => p.box[a])),
    );
    const side = nearestEdge(box, bounds, 1.4);
    if (side < 0) continue;
    const along = (side + 1) % 2;
    if (box[along + 2] <= bounds[along] || box[along] >= bounds[along + 2])
      continue;
    if (linked.has(window)) {
      sides.add(side);
      clip[side] = (side < 2 ? Math.min : Math.max)(clip[side], box[side]);
    }
    rows.push(...parts);
  }
  const visible = rows.filter(
    (r) => !sides.has(r.edge) && (!r.context || overlaps(r.box, clip)),
  );
  // Cut down the side partition nearest the camera when looking across
  // the room at a window wall. Keep both door jambs at full height.
  for (const r of visible) {
    if ((r.edge !== 0 && r.edge !== 2) || !sides.has(2 - r.edge)) continue;
    if (/\/frieze\d+$/.test(r.key)) r.hidden = true;
    if (!/\/partition\d+$/.test(r.key)) continue;
    let bottom = Infinity;
    for (let i = r.start; i < r.start + r.n; i++)
      bottom = Math.min(bottom, raw.positions[3 * raw.indices[i] + 2]);
    r.height = bottom + 0.92;
  }
  if (!visible.some((r) => !r.context)) return null;
  return appendRoom(
    raw,
    visible.filter((r) => !r.hidden),
    clip,
    sides,
  );
}
