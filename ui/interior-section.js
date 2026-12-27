import * as T from "three";

// A retained facade belongs to the complete building. Slice its triangles
// into a shallow context model for one level, in local ENU metres. This is
// display-only, outside the editable mesh and ray-picking hierarchy.
export function sectionWalls(raw, structure, number) {
  const span = raw.components?.spans?.retained;
  const pitch = structure?.evidence?.pitchM;
  if (!structure?.infill || !span || !pitch || !number) return null;
  const [w, d] = structure.retained.coreM;
  const floor = pitch * (number - 1);
  const bounds = new T.Box3(
    new T.Vector3(-w / 2 - 1, -d / 2 - 1, floor),
    new T.Vector3(w / 2 + 1, d / 2 + 1, floor + Math.min(1.15, pitch * 0.4)),
  );
  const vertices = [];
  const triangle = [new T.Vector3(), new T.Vector3(), new T.Vector3()];
  const box = new T.Box3();
  for (let i = span[0]; i < span[0] + span[1]; i += 3) {
    for (let j = 0; j < 3; ++j)
      triangle[j].fromArray(raw.positions, 3 * raw.indices[i + j]);
    if (!box.setFromPoints(triangle).intersectsBox(bounds)) continue;
    let polygon = triangle;
    for (const axis of ["x", "y", "z"]) {
      if (box.min[axis] < bounds.min[axis])
        polygon = clip(polygon, axis, bounds.min[axis], 1);
      if (box.max[axis] > bounds.max[axis])
        polygon = clip(polygon, axis, bounds.max[axis], -1);
    }
    for (let j = 2; j < polygon.length; ++j)
      for (const v of [polygon[0], polygon[j - 1], polygon[j]])
        vertices.push(v.x, v.y, v.z);
  }
  if (!vertices.length) return null;
  const geometry = new T.BufferGeometry();
  geometry.setAttribute("position", new T.Float32BufferAttribute(vertices, 3));
  geometry.computeVertexNormals();
  return new T.Mesh(
    geometry,
    new T.MeshStandardMaterial({
      color: 0x86a4aa,
      roughness: 0.85,
      side: T.DoubleSide,
    }),
  );
}

function clip(input, axis, boundary, sign) {
  const output = [];
  let a = input.at(-1);
  for (const b of input) {
    const da = sign * (a[axis] - boundary);
    const db = sign * (b[axis] - boundary);
    if (da * db < 0) output.push(a.clone().lerp(b, da / (da - db)));
    if (db >= 0) output.push(b);
    a = b;
  }
  return output;
}
