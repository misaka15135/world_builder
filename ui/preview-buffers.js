// PreviewDelta-1 borrows immutable vertex/index streams and encoded images
// from the displayed Preview-1 only. The object tree and bindings stay fresh.
const arrays = ["positions", "indices", "normals", "uv0"];
const ref = (mesh) => mesh.meshId.split("@", 1)[0];
const digest = /^[a-f0-9]{64}$/;

function held(snapshot) {
  const cache = new Map();
  if (snapshot?.format !== "Preview-1") return cache;
  for (const mesh of snapshot.meshes) {
    const key = ref(mesh);
    if (
      !digest.test(key) ||
      cache.has(key) ||
      !mesh.positions ||
      !mesh.normals ||
      !mesh.indices
    )
      continue;
    const buffers = Object.fromEntries(
      arrays.filter((k) => mesh[k]).map((k) => [k, mesh[k]]),
    );
    const weight = Object.values(buffers).reduce((n, v) => n + v.length * 6, 0);
    cache.set(key, { buffers, weight });
  }
  for (const image of snapshot.textures) {
    if (digest.test(image.textureId) && image.dataBase64)
      cache.set(image.textureId, {
        image: image.dataBase64,
        weight: image.dataBase64.length,
      });
  }
  return cache;
}

function restore(snapshot, cache) {
  for (const mesh of snapshot.meshes) {
    if (!mesh.reuse) continue;
    const buffers = cache.get(mesh.reuse)?.buffers;
    if (!buffers || ref(mesh) !== mesh.reuse) return false;
    Object.assign(mesh, buffers);
    delete mesh.reuse;
  }
  for (const tex of snapshot.textures) {
    if (!tex.reuse) continue;
    const image = cache.get(tex.reuse)?.image;
    if (!image || tex.textureId !== tex.reuse) return false;
    tex.dataBase64 = image;
    delete tex.reuse;
  }
  snapshot.format = "Preview-1";
  return true;
}

export async function readScene(api, params, visible) {
  const cache = held(visible);
  if (!cache.size) return api("scene", params);
  const known = [...cache]
    .sort((a, b) => b[1].weight - a[1].weight)
    .slice(0, 48)
    .map(([id]) => id)
    .join(",");
  const result = await api("scene", { ...params, known });
  if (
    result.snap?.format === "PreviewDelta-1" &&
    !restore(result.snap, cache)
  ) {
    // A missing reference never makes it into the renderer. Re-read the
    // whole scene, so a version change cannot mix old and new bindings.
    return api("scene", params);
  }
  return result;
}
