// GameMap-1 uses ENU metres. Distance here is measured on the 3D centreline,
// independently of the density of points supplied by the road generator.
const profiles = {
  walk: { label: "步行", speed: 2.2, eye: 1.65, lead: 3.8 },
  ride: { label: "骑行", speed: 6.5, eye: 2.1, lead: 6 },
  drive: { label: "驾车", speed: 14, eye: 1.55, lead: 10 },
};
export const pointM = (p) =>
  Array.isArray(p) && p.length === 3 && p.every(Number.isFinite);

export function track(route) {
  const points = route?.pointsM;
  if (!Array.isArray(points) || !points.every(pointM)) return null;
  const segments = [];
  let length = 0;
  function append(a, b) {
    const delta = b.map((x, i) => x - a[i]);
    const size = Math.hypot(...delta);
    if (size < 0.001) return;
    const angle = Math.atan2(delta[1], delta[0]);
    segments.push({ start: length, size, a, delta, angle });
    length += size;
  }
  for (let i = 1; i < points.length; i++) append(points[i - 1], points[i]);
  if (!segments.length) return null;
  if (route.loop) append(points.at(-1), points[0]);
  const mode = Object.hasOwn(profiles, route.mode) ? route.mode : "walk";
  const { speed, eye, lead, label } = profiles[mode];

  function index(m) {
    let lo = 0,
      hi = segments.length;
    while (lo + 1 < hi) {
      const mid = (lo + hi) >> 1;
      if (segments[mid].start <= m) lo = mid;
      else hi = mid;
    }
    return lo;
  }
  function clamp(m) {
    return route.loop
      ? ((m % length) + length) % length
      : Math.max(0, Math.min(length, m));
  }
  function position(m) {
    m = clamp(m);
    const { start, size, a, delta } = segments[index(m)];
    return a.map((x, i) => x + delta[i] * ((m - start) / size));
  }
  function traversed(m) {
    const part = segments.slice(0, index(m) + 1).map((s) => s.a);
    part.push(position(m));
    return part;
  }
  // Distance-weighted yaw avoids a camera flip where a footpath doubles
  // back. Unwrap each heading relative to the preceding one, even at ±π.
  function heading(start, end) {
    let i = index(start),
      yaw = segments[i].angle,
      total = 0,
      offset = 0;
    for (let at = start; at < end; i++) {
      if (i === segments.length) {
        i = 0;
        offset += length;
      }
      const segment = segments[i];
      const turn = segment.angle - yaw;
      yaw += Math.atan2(Math.sin(turn), Math.cos(turn));
      const next = Math.min(end, offset + segment.start + segment.size);
      total += yaw * (next - at);
      at = next;
    }
    return total / (end - start);
  }
  function pose(m) {
    // Blend tangents across junctions without cutting the corner on foot.
    const s = Math.min(length * 0.18, lead);
    m = clamp(m);
    const start = clamp(m - s * 0.7);
    const end = route.loop ? start + s * 1.7 : clamp(m + s);
    const p = position(m);
    const yaw = heading(start, end);
    const grade = (position(end)[2] - position(start)[2]) / (end - start);
    const pitch = Math.max(-0.29, Math.min(0.35, grade)) + 0.035;
    p[2] += eye;
    return {
      eye: p,
      target: [
        p[0] + 10 * Math.cos(yaw),
        p[1] + 10 * Math.sin(yaw),
        p[2] + 10 * pitch,
      ],
    };
  }
  return { route, speed, label, length, pose, position, traversed };
}
