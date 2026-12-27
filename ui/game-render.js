import * as T from "three";

// Keep the source meshes as pick targets. Only the GPU draw list is batched.
// Detached meshes retain their world matrix for bounds, ray hits and focus.
export function batchMap(scene, items, keep) {
  const byBinding = new Map();
  for (const obj of items.values()) {
    if (
      obj.material.some((m) => m.transparent) ||
      obj.matrix.determinant() <= 0
    )
      continue;
    const key = [obj.geometry.id, ...obj.material.map((m) => m.id)].join("/");
    if (!byBinding.has(key)) byBinding.set(key, []);
    byBinding.get(key).push(obj);
  }
  const batches = [];
  for (const members of byBinding.values()) {
    if (members.length < 2) continue;
    const { geometry, material } = members[0];
    const mesh = keep(new T.InstancedMesh(geometry, material, members.length));
    mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);
    mesh.castShadow = mesh.receiveShadow = true;
    mesh.frustumCulled = false;
    // The preview root has an identity transform and WIR matrices are absolute.
    for (const obj of members) {
      obj.updateMatrixWorld(true);
      obj.removeFromParent();
    }
    scene.add(mesh);
    batches.push({ members, mesh, active: [] });
  }
  const clip = new T.Matrix4(),
    frustum = new T.Frustum();
  return (camera, updateShadows) => {
    camera.updateMatrixWorld();
    frustum.setFromProjectionMatrix(
      clip.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse),
    );
    for (const { members, mesh, active } of batches) {
      let count = 0,
        changed = false;
      for (const obj of members) {
        // Isolating an editable component temporarily swaps its geometry.
        // Draw that source mesh alone, returning it to the batch on restore.
        if (obj.geometry !== mesh.geometry) {
          if (obj.parent !== scene) scene.add(obj);
          continue;
        }
        if (obj.parent === scene) obj.removeFromParent();
        // An off-screen building can still cast a shadow. All casters are
        // submitted for the cached shadow pass, then clipped on moving frames.
        if (!obj.visible || (!updateShadows && !frustum.intersectsObject(obj)))
          continue;
        if (obj !== active[count]) {
          mesh.setMatrixAt(count, obj.matrixWorld);
          active[count] = obj;
          changed = true;
        }
        count++;
      }
      if (changed) mesh.instanceMatrix.needsUpdate = true;
      mesh.count = count;
      mesh.visible = count > 0;
    }
  };
}

// Sample the emissive surfaces themselves, including neon trim and lamps.
// A single depth-tested point draw replaces per-lamp lights and full-size
// floating-point bloom targets. Suppress duplicate samples within 1.6 m.
export function mapLights(scene, items, keep, night) {
  const positions = [],
    colors = [],
    occupied = new Set();
  const a = new T.Vector3(),
    b = a.clone(),
    c = a.clone();
  for (const obj of items.values()) {
    const { attributes, groups, index } = obj.geometry;
    for (const group of groups) {
      const m = obj.material[group.materialIndex];
      if (!m.emissiveIntensity || !m.emissive.getHex()) continue;
      const { start, count } = group;
      for (let i = start; i < start + count; i += 3) {
        a.fromBufferAttribute(attributes.position, index.getX(i));
        b.fromBufferAttribute(attributes.position, index.getX(i + 1));
        c.fromBufferAttribute(attributes.position, index.getX(i + 2));
        a.add(b)
          .add(c)
          .multiplyScalar(1 / 3)
          .applyMatrix4(obj.matrix);
        const cell =
          Math.floor(a.x / 1.6) +
          4096 * Math.floor(a.y / 1.6) +
          16777216 * Math.floor(a.z / 1.6);
        if (occupied.has(cell)) continue;
        occupied.add(cell);
        positions.push(a.x, a.y, a.z);
        colors.push(m.emissive.r, m.emissive.g, m.emissive.b);
      }
    }
  }
  if (!positions.length) return null;
  const geometry = keep(new T.BufferGeometry());
  geometry.setAttribute("position", new T.Float32BufferAttribute(positions, 3));
  geometry.setAttribute("tint", new T.Float32BufferAttribute(colors, 3));
  const material = keep(
    new T.ShaderMaterial({
      transparent: true,
      blending: T.AdditiveBlending,
      depthWrite: false,
      uniforms: {
        height: { value: 512 },
        opacity: { value: night ? 0.43 : 0.2 },
      },
      vertexShader: `
      #include <common>
      #include <logdepthbuf_pars_vertex>
      attribute vec3 tint;
      uniform float height;
      varying vec3 color;
      varying float fade;
      void main() {
        vec4 v = modelViewMatrix * vec4(position,1.);
        float d = -v.z;
        // Offset just enough to clear a lamp's own cover.
        v.z += min(0.24, d*0.04);
        gl_Position = projectionMatrix * v;
        gl_PointSize = clamp(1.76 * height * projectionMatrix[1][1] / d, 1., 155.);
        color = tint;
        fade = smoothstep(0.2, 2.8, d) * (1.0 - smoothstep(100., 320., d));
        #include <logdepthbuf_vertex>
      }`,
      fragmentShader: `
      #include <logdepthbuf_pars_fragment>
      uniform float opacity;
      varying vec3 color;
      varying float fade;
      void main() {
        vec2 uv = 2. * gl_PointCoord - 1.;
        float r = dot(uv, uv);
        if (r > 1. || fade == 0.) discard;
        #include <logdepthbuf_fragment>
        float halo = 0.76 * exp(-11. * r) + 0.24 * exp(-3.9 * r);
        gl_FragColor = vec4(color, opacity * fade * halo);
        #include <colorspace_fragment>
      }`,
    }),
  );
  const lights = new T.Points(geometry, material);
  lights.onBeforeRender = (renderer) => {
    material.uniforms.height.value = renderer.domElement.height;
  };
  scene.add(lights);
  return lights;
}

// Linear-light sky gradient and distance haze. The sky stays centred on the
// eye, outside scene bounds and picking, with no full-screen bloom pass.
const skyColors = {
  day: [0xd9eef7, 0x7eb9de, 0x377cb5, 0xfff2cc],
  sunset: [0xffc394, 0xd68e84, 0x435981, 0xffd79c],
  night: [0x3b3e67, 0x172244, 0x080c23, 0x95cbff],
};

// Ease the eye adaptation across a doorway, including after a floor jump.
// Transform a single camera point, not the building or its mesh buffers.
export function interiorExposure(snapshot, items) {
  const rooms = [];
  for (const row of snapshot.objects) {
    if (!row.interior) continue;
    const { widthM, depthM, levels, pitchM } = row.interior;
    rooms.push({
      inverse: items.get(row.objectId).matrix.clone().invert(),
      x: widthM * 0.5,
      y: depthM * 0.5,
      z: levels * pitchM,
    });
  }
  const p = new T.Vector3();
  return (position) => {
    let inside = 0;
    for (const room of rooms) {
      p.copy(position).applyMatrix4(room.inverse);
      const depth = Math.min(
        room.x - Math.abs(p.x),
        room.y - Math.abs(p.y),
        p.z,
        room.z - p.z,
      );
      inside = Math.max(inside, T.MathUtils.smoothstep(depth, -0.3, 0.55));
    }
    return inside;
  };
}

export function mapSky(scene, map, sun, keep) {
  const [horizon, haze, zenith, glow] = (
    skyColors[map.time] || skyColors.day
  ).map((hex) => new T.Color(hex));
  const scale = Math.hypot(...map.sizeM);
  // Keep aerial overview legible. Ground-level depth cues increase as the
  // camera descends into the streets.
  const fog = (scene.fog = new T.FogExp2(horizon, 0.1 / scale));
  const material = keep(
    new T.ShaderMaterial({
      side: T.BackSide,
      depthWrite: false,
      depthTest: true,
      uniforms: {
        horizon: { value: horizon },
        haze: { value: haze },
        zenith: { value: zenith },
        glow: { value: glow },
        lightDirection: {
          value: sun.position.clone().sub(sun.target.position).normalize(),
        },
        night: { value: map.time === "night" },
      },
      vertexShader: `
      varying vec3 direction;
      void main() {
        direction = position;
        gl_Position = (projectionMatrix * vec4(mat3(viewMatrix) * position, 1.0)).xyww;
      }`,
      fragmentShader: `
      uniform vec3 horizon, haze, zenith, glow, lightDirection;
      uniform bool night;
      varying vec3 direction;
      float hash(vec2 p) {
        return fract(sin(dot(p, vec2(39.31, 103.17))) * 35813.62);
      }
      float cloud(vec2 p) {
        vec2 cell = floor(p), f = smoothstep(vec2(0.),vec2(1.),fract(p));
        float a = mix(hash(cell),hash(cell+vec2(1.,0.)),f.x);
        float b = mix(hash(cell+vec2(0.,1.)),hash(cell+vec2(1.)),f.x);
        return mix(a,b,f.y);
      }
      void main() {
        vec3 d = normalize(direction);
        float h = max(0.0, d.z);
        vec3 sky = mix(horizon, haze, smoothstep(0.0, 0.26, h));
        sky = mix(sky, zenith, smoothstep(0.12, 0.91, h));
        sky = mix(sky, mix(haze,zenith,0.44), smoothstep(0.,0.9,-d.z));
        if (h > 0.04) {
          vec2 p = d.xy / (0.15+h);
          if (night) {
            vec2 star = 105. * p;
            float brightness = hash(floor(star));
            float point = 1.0 - smoothstep(0.,0.23,length(fract(star)-0.5));
            sky += vec3(0.32,0.42,0.65) * point * smoothstep(0.991,1.,brightness) * smoothstep(.09,.64,h);
          } else {
            vec2 c = p * vec2(2.4,4.2);
            float cover = cloud(c)*.55 + cloud(c*2.25)*.28 + cloud(c*4.3)*.17;
            float film = smoothstep(.53,.78,cover) * smoothstep(.04,.26,h);
            sky = mix(sky,glow,film*.26);
          }
        }
        float alignment = max(0.0, dot(lightDirection, d));
        sky += glow * pow(alignment, 18.) * (night ? 0.08 : 0.36);
        sky += glow * pow(alignment, 380.) * 0.32;
        sky = mix(sky, glow * 1.6, smoothstep(0.99969, 0.9998, alignment));
        gl_FragColor = vec4(sky, 1.);
        #include <colorspace_fragment>
      }`,
    }),
  );
  const sky = new T.Mesh(keep(new T.SphereGeometry(1, 28, 16)), material);
  sky.frustumCulled = false;
  sky.renderOrder = 1000;
  scene.add(sky);
  const background = scene.background;
  const ambient = scene.environmentIntensity;
  const paper = new T.Color(0xe9eff1);
  return (camera) => {
    const section = !!scene.userData.section;
    sky.visible = !section;
    scene.background = section ? paper : background;
    const inside = scene.userData.interiorExposure?.(camera.position) || 0;
    scene.environmentIntensity = section
      ? 0.9
      : T.MathUtils.lerp(ambient, Math.max(ambient, 0.68), inside);
    if (section) {
      fog.density = 0;
      return;
    }
    const ground =
      1 - T.MathUtils.smoothstep(camera.position.z, scale * 0.07, scale * 0.56);
    fog.density = (0.1 + ground * (map.time === "night" ? 1.3 : 1.03)) / scale;
  };
}
