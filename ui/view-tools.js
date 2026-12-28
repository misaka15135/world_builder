import * as T from "three";

// Fit the eight corners in camera space. The blank strip above the scene
// leaves the version and camera controls clear, including in a narrow window.
export function frameBounds(
  camera,
  controls,
  box,
  direction,
  padding = 1.1,
  placement = null,
) {
  if (box.isEmpty()) return;
  const axis = direction.clone().normalize();
  const right = new T.Vector3().crossVectors(camera.up, axis).normalize();
  if (!right.lengthSq()) right.set(1, 0, 0);
  const up = new T.Vector3().crossVectors(axis, right);
  const center = box.getCenter(new T.Vector3());
  const basis = placement && new T.Matrix3().setFromMatrix4(placement);
  if (placement) center.applyMatrix4(placement);
  const half = box.getSize(new T.Vector3()).multiplyScalar(0.5);
  const tan = Math.tan((camera.fov * Math.PI) / 360);
  const corner = new T.Vector3();
  let distance = camera.near * 3;
  for (let i = 0; i < 8; i++) {
    corner.set(
      i & 1 ? half.x : -half.x,
      i & 2 ? half.y : -half.y,
      i & 4 ? half.z : -half.z,
    );
    if (basis) corner.applyMatrix3(basis);
    const x = Math.abs(corner.dot(right)) / camera.aspect;
    const y = Math.abs(corner.dot(up));
    distance = Math.max(
      distance,
      corner.dot(axis) + (padding * Math.max(x, y)) / tan,
    );
  }
  controls.target.copy(center);
  camera.position.copy(center).addScaledVector(axis, distance);
  controls.update();
}

export function corners(box) {
  const half = box.getSize(new T.Vector3()).multiplyScalar(0.52);
  const center = box.getCenter(new T.Vector3());
  const vertices = [];
  for (let i = 0; i < 8; i++) {
    const p = new T.Vector3(
      i & 1 ? half.x : -half.x,
      i & 2 ? half.y : -half.y,
      i & 4 ? half.z : -half.z,
    );
    for (const axis of ["x", "y", "z"]) {
      const q = p.clone();
      q[axis] *= 0.7;
      vertices.push(p.clone().add(center), q.add(center));
    }
  }
  const lines = new T.LineSegments(
    new T.BufferGeometry().setFromPoints(vertices),
    new T.LineBasicMaterial({
      color: 0x008d83,
      depthTest: false,
      depthWrite: false,
      transparent: true,
      opacity: 0.9,
    }),
  );
  lines.renderOrder = 10;
  return lines;
}

export function attachedTo(records, owner, path) {
  const prefix = path + "/";
  const level = path.split("/")[0];
  const ids = new Set();
  for (const row of records?.get(owner)?.geometry?.architecture
    ?.libraryOmissions || []) {
    if (
      row.path === path ||
      row.path.startsWith(prefix) ||
      path.startsWith(row.path + "/")
    )
      ids.add(row.instance);
  }
  if (!records) return ids;
  const room = records.get(owner + "::" + path)?.room;
  const a = room?.boundsM;
  for (const node of records.values()) {
    if (node.parentId !== owner) continue;
    const support = node.geometry?.external?.support;
    if (!support?.path) continue;
    if (support.path === path || support.path.startsWith(prefix))
      ids.add(node.id);
    else if (
      a &&
      // Only a shared floor relies on position. An explicit support in
      // another room stays there even if its pivot crosses the partition.
      (support.path === level ||
        (support.path.startsWith(level + "/") &&
          /^slab\d+$/.test(support.path.slice(level.length + 1)))) &&
      node.transform?.translationM
    ) {
      const [x, y] = node.transform.translationM;
      if (x >= a[0] && y >= a[1] && x <= a[2] && y <= a[3]) ids.add(node.id);
    }
  }
  // Keep objects placed on the retained furniture, including nested stacks.
  const visit = (key) => {
    for (const id of records.get(key)?.attachedIds || []) {
      if (ids.has(id)) continue;
      ids.add(id);
      visit(id);
    }
  };
  ids.forEach(visit);
  return ids;
}
