import * as T from "three";

// Preview-1 only. A static contact map modulates diffuse ambient light. Sample
// the real support vertices in world XY (metres), without moving any object.
function floorOcclusion(items, floor, keep, outdoor = false) {
  const floorBox = new T.Box3().setFromObject(floor);
  const size = floorBox.getSize(new T.Vector3());
  if (size.x < 1 || size.y < 1 || size.x * size.y > 1200) return;
  const n = outdoor ? 640 : 384,
    sx = n / size.x,
    sy = n / size.y;
  const x0 = floorBox.min.x,
    y0 = floorBox.min.y,
    z = floorBox.max.z;
  const pixels = new Uint8Array(n * n).fill(255);
  // Corners between the walls and floor receive less indirect sky light.
  for (let j = 0; !outdoor && j < n; j++) {
    for (let i = 0; i < n; i++) {
      const edge = Math.min(
        (i + 0.5) / sx,
        (n - i - 0.5) / sx,
        (n - j - 0.5) / sy,
      );
      pixels[j * n + i] = 255 - Math.round(104 * Math.exp(-edge * 7));
    }
  }
  function shade(x, y, rx, ry, strength) {
    const u = (x - x0) * sx,
      v = (y - y0) * sy;
    rx *= sx;
    ry *= sy;
    const a = Math.max(0, Math.floor(u - rx)),
      b = Math.min(n, Math.ceil(u + rx));
    const low = Math.max(0, Math.floor(v - ry)),
      high = Math.min(n, Math.ceil(v + ry));
    for (let j = low; j < high; j++) {
      const row = 1 - ((j + 0.5 - v) / ry) ** 2;
      for (let i = a; i < b; i++) {
        const weight = row - ((i + 0.5 - u) / rx) ** 2;
        if (weight > 0) {
          const slot = j * n + i;
          pixels[slot] = Math.min(
            pixels[slot],
            255 - strength * weight * weight,
          );
        }
      }
    }
  }
  const receivers = [floor],
    v = new T.Vector3();
  for (const item of items.values()) {
    if (!item.name.startsWith("item_")) continue;
    const box = new T.Box3().setFromObject(item);
    if (Math.abs(box.min.z - z) > 0.075) continue;
    const extent = box.getSize(new T.Vector3());
    if (extent.z <= 0.065) {
      if (item.name.includes("rug")) receivers.push(item);
      continue;
    }
    const center = box.getCenter(new T.Vector3());
    shade(
      center.x,
      center.y,
      extent.x * 0.76 + 0.16,
      extent.y * 0.76 + 0.16,
      100,
    );
    const position = item.geometry.getAttribute("position");
    const step = Math.max(1, Math.ceil(position.count / 7000));
    const marked = new Set();
    for (let i = 0; i < position.count; i += step) {
      v.fromBufferAttribute(position, i).applyMatrix4(item.matrixWorld);
      if (v.z - box.min.z > 0.042) continue;
      const index =
        Math.floor((v.y - y0) * sy) * n + Math.floor((v.x - x0) * sx);
      if (marked.has(index)) continue;
      marked.add(index);
      shade(v.x, v.y, 0.14, 0.14, 178);
      shade(v.x, v.y, 0.065, 0.065, 230);
    }
  }
  const map = keep(new T.DataTexture(pixels, n, n, T.RedFormat));
  map.magFilter = map.minFilter = T.LinearFilter;
  map.channel = 1;
  map.needsUpdate = true;
  for (const receiver of receivers) {
    // A shared mesh can occur at different world positions. Never overwrite
    // another instance's UVs or an imported PBR occlusion map.
    if (receiver.material.some((m) => m.aoMap)) continue;
    if (
      [...items.values()].some(
        (o) => o !== receiver && o.geometry === receiver.geometry,
      )
    )
      receiver.geometry = keep(receiver.geometry.clone());
    const attr = receiver.geometry.getAttribute("position");
    const uv = new Float32Array(attr.count * 2);
    for (let i = 0; i < attr.count; i++) {
      v.fromBufferAttribute(attr, i).applyMatrix4(receiver.matrixWorld);
      uv[i * 2] = (v.x - x0) / size.x;
      uv[i * 2 + 1] = (v.y - y0) / size.y;
    }
    receiver.geometry.setAttribute("uv1", new T.BufferAttribute(uv, 2));
    receiver.material = receiver.material.map((source) => {
      const material = keep(source.clone());
      material.aoMap = map;
      return material;
    });
    receiver.userData.normal = receiver.material;
  }
}

// The promenade and plaza have separate tiled surfaces at finished Z=0.
// Exclude the submerged water mesh and the raised curb from the receivers.
export function plazaLighting(items, keep) {
  for (const item of items.values()) {
    if (!item.name.startsWith("floor_")) continue;
    const box = new T.Box3().setFromObject(item);
    if (
      Math.abs(box.max.z) < 1e-5 &&
      Math.min(box.max.x - box.min.x, box.max.y - box.min.y) > 1
    )
      floorOcclusion(items, item, keep, true);
  }
}

export function roomLighting(scene, items, snapshot, keep) {
  const side = snapshot.windowSide;
  const rays = {
    west: [-1, -0.38, 0.61],
    east: [1, -0.32, 0.61],
    north: [-0.42, 1, 0.58],
  };
  let glazed = false,
    lamps = 0;
  const floor = items.get("floor_0001");
  for (const instance of snapshot.objects) {
    const obj = items.get(instance.objectId);
    const pane = instance.materialIds.indexOf("daylight_glass");
    if (pane >= 0 && instance.objectId.startsWith("wall_")) {
      glazed = true;
      // Exclude the pane alone from the directional shadow pass. Keep the
      // window frame, sill and the remainder of the wall as real occluders.
      obj.onBeforeShadow = (r, o, c, s, g, depth, group) => {
        if (group?.materialIndex === pane)
          depth.depthWrite = depth.colorWrite = false;
      };
      obj.onAfterShadow = (r, o, c, s, g, depth, group) => {
        if (group?.materialIndex === pane)
          depth.depthWrite = depth.colorWrite = true;
      };
    }
    if (lamps < 4 && instance.materialIds.includes("work_light")) {
      const b = new T.Box3().setFromObject(obj);
      const h = b.max.z - b.min.z;
      if (h < 0.6 || h > 2.6 || b.max.x - b.min.x > 1) continue;
      const lamp = keep(new T.PointLight(0xffcf95, 0.82 * h * h, h * 2));
      b.getCenter(lamp.position);
      lamp.position.z = b.max.z - h * 0.23;
      scene.add(lamp);
      lamps++;
    }
  }
  if (floor) floorOcclusion(items, floor, keep);
  if (!glazed || !rays[side]) return null;
  return new T.Vector3(...rays[side]);
}
