import { Box3, Matrix4, Ray, Triangle, Vector3 } from "three";

// WIR ENU metres. The walker uses the same triangle surfaces as
// the preview. A bridge and the ground below it can share an XY coordinate.
export const eyeHeight = 1.65;
const radius = 0.27,
  maxStep = 0.33,
  cell = 20;
const key = (x, y) => Math.floor(x / cell) + 4096 * Math.floor(y / cell);
const axes = [
  new Vector3(0.023, 0.009, 1),
  new Vector3(1, 0.023, 0.009),
  new Vector3(0.009, 1, 0.023),
];

function add(grid, box, entry, margin = 0) {
  for (
    let x = Math.floor((box.min.x - margin) / cell);
    x <= Math.floor((box.max.x + margin) / cell);
    x++
  ) {
    for (
      let y = Math.floor((box.min.y - margin) / cell);
      y <= Math.floor((box.max.y + margin) / cell);
      y++
    ) {
      const id = x + 4096 * y;
      if (!grid.has(id)) grid.set(id, []);
      grid.get(id).push(entry);
    }
  }
}

function triangleAt(target, geometry, i) {
  const { index, attributes } = geometry;
  target.a.fromBufferAttribute(attributes.position, index.getX(i));
  target.b.fromBufferAttribute(attributes.position, index.getX(i + 1));
  target.c.fromBufferAttribute(attributes.position, index.getX(i + 2));
}

// Each support plane stores a two-dimensional barycentric basis. Reject
// downward faces, walls, water and the guard rails alongside expressways.
function supports(grid, obj, ids, elevated) {
  const triangle = new Triangle(),
    bounds = new Box3();
  const { a, b, c } = triangle;
  for (const { start, count, materialIndex } of obj.geometry.groups) {
    const material = ids[materialIndex];
    if (elevated && material !== "asphalt") continue;
    const water = /^(water|river|lake|sea)(_|$)/.test(material);
    for (let i = start; i < start + count; i += 3) {
      triangleAt(triangle, obj.geometry, i);
      a.applyMatrix4(obj.matrix);
      b.applyMatrix4(obj.matrix);
      c.applyMatrix4(obj.matrix);
      triangleBounds(a, b, c, bounds);
      b.sub(a);
      c.sub(a);
      const det = b.x * c.y - c.x * b.y;
      if (det < 1e-8) continue;
      const dx = (c.y * b.z - b.y * c.z) / det;
      const dy = (b.x * c.z - c.x * b.z) / det;
      if (dx * dx + dy * dy > 0.8) continue;
      add(grid, bounds, {
        water,
        x: a.x,
        y: a.y,
        z: a.z,
        ux: c.y / det,
        uy: -c.x / det,
        vx: -b.y / det,
        vy: b.x / det,
        dx,
        dy,
      });
    }
  }
}

function triangleBounds(a, b, c, bounds) {
  return bounds.makeEmpty().expandByPoint(a).expandByPoint(b).expandByPoint(c);
}

// Local 2 m cells keep a detailed building's furniture and upper storeys out
// of the per-step collision loop. The final test still uses actual triangles.
function cells(box, visit) {
  const lo = box.min,
    hi = box.max;
  for (let x = Math.floor(lo.x / 2); x <= Math.floor(hi.x / 2); ++x)
    for (let y = Math.floor(lo.y / 2); y <= Math.floor(hi.y / 2); ++y)
      for (let z = Math.floor(lo.z / 2); z <= Math.floor(hi.z / 2); ++z)
        if (visit(x + 2048 * y + 4194304 * z)) return true;
  return false;
}

function interiorIndex(geometry) {
  const buckets = new Map(),
    tri = new Triangle(),
    bounds = new Box3();
  for (let i = 0; i < geometry.index.count; i += 3) {
    triangleAt(tri, geometry, i);
    triangleBounds(tri.a, tri.b, tri.c, bounds);
    cells(bounds, (key) => {
      if (!buckets.has(key)) buckets.set(key, []);
      buckets.get(key).push(i);
    });
  }
  return buckets;
}

// At a shallow room's doorway the back wall can fill the entire view.
// Sample eye and furniture heights against the same local mesh as collision.
// A bed or counter projects ahead of the wall at one of the lower heights.
function roomView(world, obj, eye, target, windows) {
  const { geometry } = obj;
  const building = world.objects
    .get(key(eye.x, eye.y))
    ?.find(
      (part) =>
        part.geometry === geometry &&
        part.buckets &&
        part.box.containsPoint(eye),
    );
  if (!building) return { eye, target };
  const { buckets } = building;
  const inverse = obj.matrix.clone().invert();
  const ray = new Ray(),
    hit = new Vector3(),
    tri = new Triangle(),
    zone = new Box3(),
    origin = new Vector3();
  const forward = target.clone().sub(eye).setZ(0).normalize();
  const range = (start, dir, drop = 0) => {
    ray.origin.copy(start);
    ray.origin.z -= drop;
    origin.copy(ray.origin);
    ray.direction.copy(dir);
    zone
      .makeEmpty()
      .expandByPoint(ray.origin)
      .expandByPoint(ray.at(7, hit))
      .applyMatrix4(inverse);
    ray.applyMatrix4(inverse);
    let distance = 49;
    cells(zone, (key) => {
      for (const i of buckets.get(key) || []) {
        triangleAt(tri, geometry, i);
        if (ray.intersectTriangle(tri.a, tri.b, tri.c, false, hit))
          distance = Math.min(
            distance,
            hit.applyMatrix4(obj.matrix).distanceToSquared(origin),
          );
      }
    });
    return Math.sqrt(distance);
  };
  const depth = range(eye, forward);
  if (depth >= 5.6) return { eye, target };
  // Stand just through the jamb before looking across the room. Never
  // change the original landing unless the complete approach is walkable.
  const approach = world.move(eye, forward.clone().multiplyScalar(1.12));
  if (approach.dot(forward) < 1.1) return { eye, target };
  const entry = eye.clone().add(approach);
  const up = new Vector3(0, 0, 1);
  let best = { eye, target },
    score = 0;
  // If a bed is close to the door, step to the opposite side for clearance.
  for (const shift of [0, -0.78, 0.78]) {
    if (shift && score > 0) break;
    const side = forward.clone().cross(up).multiplyScalar(shift);
    const start = shift ? entry.clone().add(world.move(entry, side)) : entry;
    for (const degrees of [38, -38, 50, -50, 62, -62, 74, -74]) {
      if (shift * degrees < 0) continue;
      const dir = forward.clone().applyAxisAngle(up, (degrees * Math.PI) / 180);
      const stride = world.move(start, dir.clone().multiplyScalar(1.25));
      if (stride.dot(dir) < 1.19) continue;
      const far = range(start, dir);
      const near = Math.min(
        range(start, dir, 1.32),
        range(start, dir, 0.91),
        range(start, dir, 1.19),
      );
      if (near < 1.36 || far - near < 0.22) continue;
      const value =
        Math.min(far - near, 1.6) +
        Math.min(near, 3) * 0.45 +
        Math.abs(degrees) * 0.005;
      if (value > score) {
        const focus = start.clone().addScaledVector(dir, near);
        focus.z -= Math.min(1.34, near * 0.47);
        best = { eye: start, target: focus };
        score = value;
      }
    }
  }
  // In short rooms leave enough headroom for tall displays. Let a visible
  // side window frame the furniture, without aiming at a partition or
  // turning the first step into an obstacle. Deeper halls keep their axis.
  if (windows?.length && best.eye !== eye) {
    const aim = best.target.clone().sub(best.eye).setZ(0);
    const distance = aim.length();
    aim.normalize();
    let turn = Infinity;
    for (const { centerM, normal, sizeM } of windows) {
      const tangent = new Vector3(normal[1], -normal[0], 0);
      // A post may interrupt the centre ray while clear glazing remains on
      // either side. Limit this test to the same 7 m local ray range.
      for (const x of [0, -0.35, 0.35]) {
        const sight = new Vector3()
          .fromArray(centerM)
          .addScaledVector(tangent, x * sizeM[0])
          .applyMatrix4(obj.matrix)
          .sub(best.eye)
          .setZ(0);
        const span = sight.length();
        if (span > 7) continue;
        sight.normalize();
        const angle = Math.atan2(
          aim.x * sight.y - aim.y * sight.x,
          aim.dot(sight),
        );
        if (Math.abs(angle) >= Math.min(Math.abs(turn), 1.2)) continue;
        if (range(best.eye, sight) >= span - 0.28) turn = angle;
      }
    }
    if (Number.isFinite(turn)) {
      const yaw =
        Math.sign(turn) * Math.min(0.245, Math.max(0, Math.abs(turn) - 0.4));
      const next = aim.clone().applyAxisAngle(up, yaw);
      const stride = world.move(best.eye, next.clone().multiplyScalar(1.25));
      if (stride.dot(next) > 1.19) aim.copy(next);
      best.target.copy(best.eye).addScaledVector(aim, distance);
      best.target.z -= Math.min(0.74, distance * 0.28);
    }
  }
  return best;
}

export class WalkWorld {
  ground = new Map();
  objects = new Map();
  body = new Box3();
  local = new Box3();
  bounds = new Box3();
  triangle = new Triangle();
  constructor(map, items, records) {
    this.size = map.sizeM;
    for (const row of records) {
      const obj = items.get(row.objectId);
      if (!obj?.visible) continue;
      const floor = walkableSurface(row);
      if (floor || row.interior || obj.name.startsWith("item_viaduct_"))
        supports(this.ground, obj, row.materialIds, !floor && !row.interior);
      if (floor) continue;
      if (!obj.geometry.boundingBox) obj.geometry.computeBoundingBox();
      const box = obj.geometry.boundingBox.clone().applyMatrix4(obj.matrix);
      add(
        this.objects,
        box,
        {
          box,
          geometry: obj.geometry,
          buckets: row.interior ? interiorIndex(obj.geometry) : null,
          inverse: new Matrix4().copy(obj.matrix).invert(),
        },
        radius,
      );
    }
  }
  blocked(x, y, z) {
    const { body, local, triangle, bounds } = this;
    const nearby = this.objects.get(key(x, y));
    if (!nearby) return false;
    body.min.set(x - radius, y - radius, z + 0.17);
    body.max.set(x + radius, y + radius, z + eyeHeight + 0.11);
    for (const { box, geometry, inverse, buckets } of nearby) {
      if (!body.intersectsBox(box)) continue;
      local.copy(body).applyMatrix4(inverse);
      if (buckets) {
        // Leave the lower legs clear of the next two stair noses. The
        // centre support test still enforces maxStep on every short stride.
        local.min.z += 0.23;
        if (
          cells(local, (key) => {
            for (const i of buckets.get(key) || []) {
              triangleAt(triangle, geometry, i);
              triangleBounds(triangle.a, triangle.b, triangle.c, bounds);
              if (
                local.intersectsBox(bounds) &&
                local.intersectsTriangle(triangle)
              )
                return true;
            }
            return false;
          })
        )
          return true;
        continue;
      }
      for (let i = 0; i < geometry.index.count; i += 3) {
        triangleAt(triangle, geometry, i);
        triangleBounds(triangle.a, triangle.b, triangle.c, bounds);
        if (local.intersectsBox(bounds) && local.intersectsTriangle(triangle))
          return true;
      }
    }
    return false;
  }
  height(x, y, eye, tolerance = maxStep, probe = true) {
    const [w, h] = this.size;
    if (x < radius || y < radius || x > w - radius || y > h - radius)
      return null;
    const floors = this.ground.get(key(x, y));
    if (!floors) return null;
    let altitude = null,
      water = -Infinity;
    for (const p of floors) {
      const dx = x - p.x,
        dy = y - p.y;
      const u = dx * p.ux + dy * p.uy;
      const v = dx * p.vx + dy * p.vy;
      if (u < -1e-6 || v < -1e-6 || u + v > 1.000001) continue;
      const z = p.z + dx * p.dx + dy * p.dy + eyeHeight;
      if (p.water) {
        water = Math.max(water, z);
        continue;
      }
      if (Math.abs(z - eye) <= tolerance && (altitude === null || z > altitude))
        altitude = z;
    }
    const below =
      altitude !== null && eye - altitude > 0.1 && tolerance <= maxStep;
    if (
      probe &&
      (altitude === null || below) &&
      this.objects.get(key(x, y))?.some((o) => o.buckets)
    ) {
      // Bevels on adjacent stair treads leave a seam of up to 16 mm.
      // Probe only within the shoe contact patch and retest the actual body.
      // 24 mm reaches both lips even for a diagonal, off-centre crossing.
      const reach = below ? 0.024 : 0.02;
      for (const [dx, dy] of [
        [reach, 0],
        [0, reach],
      ]) {
        const a = this.height(x + dx, y + dy, eye, tolerance, false);
        const b = this.height(x - dx, y - dy, eye, tolerance, false);
        if (below) {
          // The first flight stands on an unbroken slab. At the first
          // seam the slab is still within maxStep, but dropping onto it
          // would make the second riser twice as tall. Only bridge a gap
          // if higher walkable treads flank it, never an exposed ledge.
          if (
            a === null ||
            b === null ||
            Math.min(a, b) <= altitude + 0.05 ||
            Math.abs(a - b) > maxStep
          )
            continue;
        }
        for (const z of [a, b]) {
          if (z !== null && z > water && !this.blocked(x, y, z - eyeHeight))
            return z;
        }
      }
    }
    if (
      altitude === null ||
      altitude <= water ||
      this.blocked(x, y, altitude - eyeHeight)
    )
      return null;
    return altitude;
  }
  inside(eye) {
    // Surface contact alone cannot detect a spawn inside a solid building.
    // Test three axes. A single upward ray under an open viaduct can
    // cross an odd number of overlapping deck surfaces.
    const triangle = this.triangle,
      hit = new Vector3();
    for (const { box, geometry, inverse } of this.objects.get(
      key(eye.x, eye.y),
    ) || []) {
      if (!box.containsPoint(eye)) continue;
      let enclosed = true;
      for (const axis of axes) {
        const ray = new Ray(eye.clone(), axis.clone()).applyMatrix4(inverse);
        const hits = new Set();
        for (let i = 0; i < geometry.index.count; i += 3) {
          triangleAt(triangle, geometry, i);
          if (
            ray.intersectTriangle(
              triangle.a,
              triangle.b,
              triangle.c,
              false,
              hit,
            )
          )
            hits.add(Math.round(hit.distanceTo(ray.origin) * 1e6));
        }
        if (!(hits.size % 2)) {
          enclosed = false;
          break;
        }
      }
      if (enclosed) return true;
    }
    return false;
  }
  landing(eye, tolerance) {
    // Routes may enter at the exact edge. Fit the body inside the map at
    // handover, keeping the current deck and rejecting solid interiors.
    const [w, h] = this.size;
    if (eye.x < 0 || eye.y < 0 || eye.x > w || eye.y > h) return null;
    const x = Math.min(w - radius, Math.max(radius, eye.x));
    const y = Math.min(h - radius, Math.max(radius, eye.y));
    const z = this.height(x, y, eye.z, tolerance);
    if (z === null) return null;
    const point = new Vector3(x, y, z);
    return this.inside(point) ? null : point;
  }
  interiorLanding(obj, room, level) {
    if (!room || !Number.isInteger(level) || level < 1 || level > room.levels)
      return null;
    const z = eyeHeight + 0.16 + (level - 1) * room.pitchM;
    for (const [x, front, dir] of room.entriesM?.[level - 1] || []) {
      const p = new Vector3(x, front - dir * 0.58, z).applyMatrix4(obj.matrix);
      const eye = this.landing(p, 0.05);
      if (!eye) continue;
      const target = new Vector3(x, front + dir * 3, z - 0.62).applyMatrix4(
        obj.matrix,
      );
      const step = target
        .clone()
        .sub(eye)
        .setZ(0)
        .normalize()
        .multiplyScalar(1.12);
      this.move(eye, step);
      if (step.length() >= 1)
        return roomView(
          this,
          obj,
          eye,
          target,
          room.windowsM?.filter((w) => w.level === level),
        );
    }
    const y = -room.depthM / 2 + (level === 1 ? 0.59 : 0.72);
    for (const x of [
      level === 1 ? room.entryXM : 0,
      0,
      -room.widthM * 0.19,
      room.widthM * 0.19,
    ]) {
      const p = new Vector3(x, y, z).applyMatrix4(obj.matrix);
      const eye = this.landing(p, 0.05);
      if (eye)
        return {
          eye,
          target: new Vector3(x * 0.36, y + 3.4, z - 0.5).applyMatrix4(
            obj.matrix,
          ),
        };
    }
    return null;
  }
  spawn(street) {
    const [w, h] = this.size;
    const room = Math.max(w, h) < 32;
    const stride = Math.min(room ? 0.9 : 1.8, Math.min(w, h) * 0.2);
    if (stride < 0.45 || !this.ground.size) return null;
    const points = [
      [0.5 * w, 0.16 * h],
      [0.28 * w, 0.22 * h],
      [0.72 * w, 0.22 * h],
      [0.5 * w, 0.5 * h],
    ];
    if (street) points.unshift(street.eye);
    // Spread the fallback probes across the whole footprint, including
    // irregular courtyards where a central sample may be obstructed.
    for (let i = 1; i <= 80; i++)
      points.push([((i * 0.754877666) % 1) * w, ((i * 0.569840296) % 1) * h]);
    for (const p of points) {
      const [x, y] = p;
      const z = this.height(x, y, p[2] || 0, p.length === 3 ? 3 : Infinity);
      if (z === null) continue;
      const eye = new Vector3(x, y, z);
      if (this.inside(eye)) continue;
      const [tx, ty] =
        street && p === street.eye ? street.target : [w * 0.5, h * 0.56];
      const angle = Math.atan2(ty - y, tx - x);
      for (const turn of [0, 0.7, -0.7, 1.57, -1.57, Math.PI]) {
        const dir = new Vector3(
          Math.cos(angle + turn),
          Math.sin(angle + turn),
          0,
        );
        const delta = dir.clone().multiplyScalar(stride);
        this.move(eye, delta);
        if (delta.dot(dir) < stride * 0.95) continue;
        dir.z = room ? -0.17 : 0.06;
        return { eye, target: eye.clone().addScaledVector(dir, room ? 3 : 10) };
      }
    }
    return null;
  }
  move(eye, delta) {
    // Subdivide boosted steps and slide along a blocked edge. A single frame
    // cannot skip across a thin fence or jump from an overpass to the street.
    const n = Math.max(1, Math.ceil(Math.hypot(delta.x, delta.y) / 0.18));
    const dx = delta.x / n,
      dy = delta.y / n;
    let { x, y, z } = eye;
    const attempt = (a, b) => {
      const next = this.height(x + a, y + b, z);
      if (next === null) return false;
      x += a;
      y += b;
      z = next;
      return true;
    };
    for (let i = 0; i < n; i++) {
      if (attempt(dx, dy)) continue;
      if (!dx || !dy || (!attempt(dx, 0) && !attempt(0, dy))) break;
    }
    return delta.set(x - eye.x, y - eye.y, z - eye.z);
  }
}

export function walkableSurface(row) {
  return (
    ["floor", "road", "terrain", "ground", "river"].includes(row.kind) ||
    /^(floor|road|terrain|ground|river)(_|$)/.test(row.objectId)
  );
}
