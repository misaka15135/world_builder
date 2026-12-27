import * as T from "three";

// Preview-1 only. The interior uses the building's local ENU metres. A cached
// light pass can resolve a window bar or a chair leg even on a kilometre map.
// No geometry, material or lighting is written back to the WIR document.
export function readFloor(raw, room, level) {
  const base = (level - 1) * room.pitchM;
  const boxes = [],
    lamps = [],
    accents = [];
  const vertex = new T.Vector3();
  for (const [key, [first, count]] of Object.entries(
    raw.components?.spans || {},
  )) {
    if (!key.startsWith("level" + level + "/")) continue;
    const box = new T.Box3();
    for (let i = first; i < first + count; i++)
      box.expandByPoint(vertex.fromArray(raw.positions, 3 * raw.indices[i]));
    if (box.isEmpty()) continue;
    const point = box.getCenter(new T.Vector3());
    if (/\/opal\d+$/.test(key) && point.z > base + 2) {
      point.z = box.min.z - 0.045;
      lamps.push(point);
    } else if (/\/shade\d+$/.test(key) && point.z < base + 2) {
      accents.push(point);
    }
    if (box.min.z < base + 0.81 && box.max.z > base + 0.205) boxes.push(box);
  }
  const windows = (room.windowsM || []).filter((w) => w.level === level);
  return { base, lamps, accents, boxes, windows };
}

// Soft contact from the footprints of individual supports, partitions and
// low furniture. Elevated shelves cast softer shadows than actual feet.
export function contactPixels(room, { base, boxes }, n) {
  const pixels = new Uint8Array(n * n).fill(255);
  const sx = room.widthM / n,
    sy = room.depthM / n;
  for (const { min, max } of boxes) {
    const gap = Math.max(0, min.z - base - 0.16);
    const blur = 0.19 + gap * 0.5,
      strength = 196 / (1 + gap * 4);
    const x0 = Math.max(0, Math.floor((min.x - blur) / sx + n / 2));
    const x1 = Math.min(n, Math.ceil((max.x + blur) / sx + n / 2));
    const y0 = Math.max(0, Math.floor((min.y - blur) / sy + n / 2));
    const y1 = Math.min(n, Math.ceil((max.y + blur) / sy + n / 2));
    for (let y = y0; y < y1; y++) {
      const py = (y + 0.5 - n / 2) * sy;
      const dy = Math.max(0, min.y - py, py - max.y);
      for (let x = x0; x < x1; x++) {
        const px = (x + 0.5 - n / 2) * sx;
        const dx = Math.max(0, min.x - px, px - max.x);
        const fade = Math.max(0, 1 - Math.hypot(dx, dy) / blur);
        const j = x + y * n;
        pixels[j] = Math.min(pixels[j], 255 - strength * fade * fade);
      }
    }
  }
  return pixels;
}

// Real occlusion through the *actual* facade. Prefer incident sun; for a
// shaded facade, use softer sky light from the largest opening.
export function windowSource(windows, sun, time) {
  let best = 0,
    result = null;
  for (const { normal, sizeM } of windows) {
    const out = new T.Vector3(normal[0], normal[1], 0).normalize();
    const incidence = out.dot(sun);
    const direct = incidence > 0.34 && time !== "night";
    const score = sizeM[0] * sizeM[1] * (direct ? incidence : 0.15);
    if (score <= best) continue;
    best = score;
    const direction = direct
      ? sun.clone()
      : new T.Vector3(
          out.x - 0.22 * out.y,
          out.y + 0.22 * out.x,
          0.68,
        ).normalize();
    const color =
      time === "night"
        ? [0.19, 0.35, 0.73]
        : !direct
          ? [0.8, 0.98, 1.28]
          : time === "sunset"
            ? [2.65, 1.26, 0.57]
            : [2.1, 1.85, 1.36];
    result = { direction, color };
  }
  return result;
}

const declarations = `
varying vec3 roomP, roomN;
uniform vec4 roomBounds; // width, depth, finished floor, clear height
uniform float roomMix;
uniform sampler2D roomContact;
uniform highp sampler2DShadow lampDepth, secondDepth, skyDepth;
uniform mat4 lampClip, secondClip, skyClip;
uniform vec3 lampPosition, secondPosition, skyDirection, skyPower;
uniform vec4 accents[4];
uniform vec4 glazing[6];

float visibility(highp sampler2DShadow depth, mat4 clip, vec3 point, float blur) {
  vec4 q = clip * vec4(point, 1.);
  if(q.w <= 0.) return 0.;
  vec3 uv = .5 + .5 * q.xyz / q.w;
  if(any(lessThan(uv,vec3(0.))) || any(greaterThan(uv,vec3(1.)))) return 0.;
  vec2 d = vec2(blur, blur * 0.38);
  return .25 * (texture(depth, vec3(uv.xy + d, uv.z)) + texture(depth, vec3(uv.xy - d, uv.z)) +
    texture(depth, vec3(uv.x + d.y, uv.y - d.x, uv.z)) + texture(depth, vec3(uv.x - d.y, uv.y + d.x, uv.z)));
}

float fixtureLight(highp sampler2DShadow depth, mat4 clip, vec3 source, vec3 n) {
  if(source.z <= roomBounds.z) return 0.;
  vec3 delta = source - roomP;
  float power = .90 * pow(source.z-roomBounds.z, 2.)/(dot(delta,delta)+.85);
  vec3 lightDir = normalize(delta);
  float ndl = max(0.,dot(n,lightDir));
  float cone = smoothstep(.265,.70,lightDir.z);
  float shadow = visibility(depth, clip, roomP+.009*n, .0014);
  return power * (.045 + cone * ndl * shadow);
}
`;

const lighting = `
if (roomMix > .001) {
  vec3 n = normalize(roomN);
  float h = roomP.z - roomBounds.z;
  vec2 edge = roomBounds.xy * .5 - abs(roomP.xy);
  float rim = min(edge.x, edge.y);
  if (h > -.08 && h < roomBounds.w + .05 && rim > -.12) {
    float contact = texture2D(roomContact, .5 + roomP.xy / roomBounds.xy).r;
    float floorAO = mix(1., contact, max(0., n.z) * (1. - smoothstep(.01,.13,h)));
    float wallAO = mix(1.,.62 + .38*smoothstep(.0,.49,min(h,roomBounds.w-h)),1.-abs(n.z));
    float corner = min(edge.x+abs(n.x),edge.y+abs(n.y));
    float edgeAO = .54 + .46 * smoothstep(0.,.55,corner);
    float ao = floorAO * wallAO * edgeAO;
    vec3 fill = (reflectedLight.indirectDiffuse * vec3(.35,.39,.44) + reflectedLight.indirectSpecular * .82);
    vec3 irradiance = vec3(.085,.077,.068);
    float overhead = fixtureLight(lampDepth,lampClip,lampPosition,n) + fixtureLight(secondDepth,secondClip,secondPosition,n);
    irradiance += vec3(1.,.82,.63) * overhead;
    if(skyPower.b > .0) {
      float shadow = visibility(skyDepth, skyClip, roomP+.012*n, .0016);
      irradiance += skyPower * shadow * max(0.,dot(n,skyDirection));
      // Diffuse sky fill through the nearest apertures. The projected
      // direct beam above still uses every actual opening and mullion.
      for(int i=0;i<6;i++) {
        vec3 d = glazing[i].xyz - roomP;
        float light = glazing[i].w / (dot(d,d) + glazing[i].w + .08);
        irradiance += vec3(.16,.24,.36) * min(1.,skyPower.r) * light * max(0.,dot(n,normalize(d)));
      }
    }
    for(int i=0;i<4;i++) {
      vec3 d = accents[i].xyz - roomP;
      irradiance += vec3(1.,.59,.28) * accents[i].w * (.2+.8*max(0.,dot(n,normalize(d))))/(dot(d,d)+.098);
    }
    vec3 lit = fill * ao + diffuseColor.rgb * (1. - metalnessFactor) * irradiance * sqrt(ao);
    // Soft shoulder even on night maps, which bypass global tone mapping.
    lit /= 1. + .38 * max(0.,max(max(lit.r,lit.g),lit.b)-.62);
    outgoingLight = mix(outgoingLight, lit + totalEmissiveRadiance, roomMix);
  }
}
`;

function shadowPass(keep, renderer, size) {
  const depthTexture = new T.DepthTexture(size, size);
  depthTexture.minFilter = depthTexture.magFilter = T.LinearFilter;
  depthTexture.compareFunction = T.LessEqualCompare;
  const target = keep(new T.WebGLRenderTarget(size, size, { depthTexture }));
  renderer.initRenderTarget(target);
  const clip = new T.Matrix4();
  return {
    depthTexture,
    clip,
    render(scene, camera) {
      const prev = renderer.getRenderTarget();
      try {
        renderer.setRenderTarget(target);
        renderer.render(scene, camera);
        clip.multiplyMatrices(
          camera.projectionMatrix,
          camera.matrixWorldInverse,
        );
      } finally {
        renderer.setRenderTarget(prev);
      }
    },
  };
}

const uniform = (value) => ({ value });

export function interiorLight(renderer, snapshot, items, keep, sun) {
  const rows = snapshot.objects.filter((o) => o.interior);
  if (!rows.length) return null;
  const n = 384;
  const contact = keep(
    new T.DataTexture(new Uint8Array(n * n), n, n, T.RedFormat),
  );
  contact.magFilter = contact.minFilter = T.LinearFilter;
  const lamp = shadowPass(keep, renderer, 768);
  const second = shadowPass(keep, renderer, 768);
  const sky = shadowPass(keep, renderer, 1024);
  const depthScene = new T.Scene();
  const caster = keep(
    new T.ShaderMaterial({
      // These are closed building solids. Rendering their exit faces prevents
      // grazing-angle self-shadow stripes on floors and walls.
      side: T.BackSide,
      colorWrite: false,
      vertexShader:
        "void main(){ gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.); }",
      fragmentShader: "void main(){ gl_FragColor=vec4(1.); }",
    }),
  );
  const passThrough = keep(caster.clone());
  passThrough.visible = false;
  const u = {
    roomBounds: uniform(new T.Vector4()),
    roomContact: uniform(contact),
    lampClip: uniform(lamp.clip),
    lampDepth: uniform(lamp.depthTexture),
    secondClip: uniform(second.clip),
    secondDepth: uniform(second.depthTexture),
    skyClip: uniform(sky.clip),
    skyDepth: uniform(sky.depthTexture),
    lampPosition: uniform(new T.Vector3()),
    secondPosition: uniform(new T.Vector3()),
    skyDirection: uniform(new T.Vector3()),
    skyPower: uniform(new T.Vector3()),
    accents: uniform(
      Array.from({ length: 4 }, () => new T.Vector4(0, 0, 0, 0)),
    ),
    glazing: uniform(
      Array.from({ length: 6 }, () => new T.Vector4(0, 0, 0, 0)),
    ),
  };
  const meshes = new Map(snapshot.meshes.map((m) => [m.meshId, m]));
  const buildings = rows.map(({ objectId, interior, meshId, materialIds }) => {
    const obj = items.get(objectId),
      mix = uniform(0);
    const pane = materialIds.indexOf("display_glass");
    if (pane >= 0) {
      // Keep reveals and glazing bars in both shadow passes.
      obj.onBeforeShadow = (r, o, c, s, g, depth, group) => {
        if (group?.materialIndex === pane)
          depth.depthWrite = depth.colorWrite = false;
      };
      obj.onAfterShadow = (r, o, c, s, g, depth, group) => {
        if (group?.materialIndex === pane)
          depth.depthWrite = depth.colorWrite = true;
      };
    }
    obj.material = obj.userData.normal = obj.material.map((source, i) => {
      const m = keep(source.clone());
      if (i === pane) {
        m.opacity = Math.min(0.13, m.opacity);
        return m;
      }
      m.customProgramCacheKey = () => "interior-light-1";
      m.onBeforeCompile = (shader) => {
        Object.assign(shader.uniforms, u, { roomMix: mix });
        shader.vertexShader =
          "varying vec3 roomP, roomN;\n" +
          shader.vertexShader.replace(
            "#include <project_vertex>",
            "#include <project_vertex>\n roomP = position; roomN = normal;",
          );
        shader.fragmentShader =
          declarations +
          shader.fragmentShader.replace(
            "#include <opaque_fragment>",
            lighting + "\n#include <opaque_fragment>",
          );
      };
      return m;
    });
    return {
      obj,
      mix,
      room: interior,
      raw: meshes.get(meshId),
      inverse: obj.matrix.clone().invert(),
    };
  });
  const local = new T.Vector3(),
    lightDir = sun.position.clone().sub(sun.target.position).normalize();
  let active, storey, floor;
  const fixtures = [
    { pass: lamp, position: u.lampPosition.value },
    { pass: second, position: u.secondPosition.value },
  ];
  return (position, isolated) => {
    if (active) active.mix.value = 0;
    for (const b of buildings) {
      if (isolated) continue;
      const { widthM: w, depthM: d, pitchM: pitch, levels } = b.room;
      local.copy(position).applyMatrix4(b.inverse);
      const depth = Math.min(
        w / 2 - Math.abs(local.x),
        d / 2 - Math.abs(local.y),
        local.z,
        pitch * levels - local.z,
      );
      if (depth < -0.35) continue;
      b.mix.value = T.MathUtils.smoothstep(depth, -0.35, 0.45);
      const level = T.MathUtils.clamp(
        1 + Math.floor((local.z - 0.5) / pitch),
        1,
        levels,
      );
      if (active !== b || storey !== level) {
        active = b;
        storey = level;
        floor = readFloor(b.raw, b.room, level);
        contact.image.data = contactPixels(b.room, floor, n);
        contact.needsUpdate = true;
        u.roomBounds.value.set(w, d, floor.base + 0.16, pitch - 0.16);
        for (const light of fixtures) {
          light.point = null;
          light.position.set(0, 0, 0);
        }
        u.skyPower.value.set(0, 0, 0);
        u.accents.value.forEach((v, i) => {
          const point = floor.accents[i];
          if (point) v.set(point.x, point.y, point.z, 0.31);
          else v.set(0, 0, 0, 0);
        });
        depthScene.clear();
        const occluders = b.obj.material.map((m) =>
          m.transparent ? passThrough : caster,
        );
        depthScene.add(new T.Mesh(b.obj.geometry, occluders));
        const source = windowSource(
          floor.windows,
          lightDir.clone().transformDirection(b.inverse),
          snapshot.gameMap.time,
        );
        if (source) {
          floor.windows.sort(
            (a, b) =>
              local.distanceToSquared(new T.Vector3(...a.centerM)) -
              local.distanceToSquared(new T.Vector3(...b.centerM)),
          );
          u.glazing.value.forEach((v, i) => {
            const w = floor.windows[i];
            if (w) v.set(...w.centerM, w.sizeM[0] * w.sizeM[1]);
            else v.set(0, 0, 0, 0);
          });
          const r = Math.hypot(w, d, pitch) * 0.54,
            c = new T.Vector3(0, 0, floor.base + pitch * 0.5);
          const camera = new T.OrthographicCamera(-r, r, r, -r, 0.05, 4 * r);
          camera.position.copy(c).addScaledVector(source.direction, r * 2);
          camera.lookAt(c);
          sky.render(depthScene, camera);
          u.skyDirection.value.copy(source.direction);
          u.skyPower.value.fromArray(source.color);
        }
      }
      // Keep both emitters in a shared room stable. In larger plans use a
      // hysteresis band when changing the two cached shadow projections.
      for (const light of fixtures) {
        let nearest = light.point;
        for (const point of floor.lamps) {
          if (fixtures.some((slot) => slot.point === point)) continue;
          if (
            !nearest ||
            local.distanceTo(point) + 0.8 < local.distanceTo(nearest)
          )
            nearest = point;
        }
        if (nearest && nearest !== light.point) {
          light.point = nearest;
          light.position.copy(nearest);
          const camera = new T.PerspectiveCamera(150, 1, 0.12, pitch + 1);
          camera.position.copy(nearest);
          light.pass.render(depthScene, camera);
        }
      }
      break;
    }
  };
}
