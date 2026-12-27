import { createElement, Footprints } from "lucide";
import { WalkWorld, walkableSurface } from "./game-walk.js";

// Ordinary scenes have no authored spawn. Expose the action only after
// measuring a supported, collision-free eye and an unobstructed first step.
export function sceneWalker(port) {
  const { snapshot: s, host, walkSite, records } = port;
  const anchor = host.parentElement.querySelector("#fly");
  if (!anchor || !walkSite?.sizeM || s.buildId || s.gameMap || !records) return;
  const rows = s.objects.map((row) => ({
    objectId: row.objectId,
    materialIds: row.materialIds,
    kind: records.get(row.objectId)?.kind,
  }));
  if (!rows.some(walkableSurface)) return;
  const button = document.createElement("button");
  button.id = "sceneWalk";
  button.type = "button";
  button.title = "贴地步行，右键环视，WASD 移动，Shift 快走，Esc 退出";
  button.setAttribute("aria-label", "步行探索");
  button.setAttribute("aria-pressed", "false");
  const icon = createElement(Footprints);
  icon.classList.add("lucide");
  icon.setAttribute("aria-hidden", "true");
  button.append(icon, "步行");
  const { camera, controls } = port;
  const walker = {
    walking: false,
    update() {
      const hidden = !!(port.isolated || port.selectedPart || port.inContext);
      if (button.hidden !== hidden) button.hidden = hidden;
    },
    stopWalking() {
      if (!this.walking) return;
      this.walking = false;
      camera.fov = this.previousFov;
      camera.updateProjectionMatrix();
      button.setAttribute("aria-pressed", "false");
    },
    dispose() {
      cancelAnimationFrame(this.pending);
      this.stopWalking();
      button.remove();
    },
  };
  walker.pending = requestAnimationFrame(() => {
    if (port.snapshot !== s) return;
    const items = new Map();
    for (const [id, obj] of port.items)
      items.set(id, {
        name: obj.name,
        visible: true,
        matrix: obj.matrix,
        geometry: obj.userData.whole || obj.geometry,
      });
    const world = new WalkWorld(walkSite, items, rows);
    const authored =
      walkSite.parametric?.settlement?.camera ||
      walkSite.parametric?.relief?.camera;
    const street =
      s.streetCamera ||
      (authored ? { eye: authored[0], target: authored[1] } : null);
    const spawn = world.spawn(street);
    if (!spawn) return;
    walker.world = world;
    button.onclick = () => {
      if (walker.walking) {
        port.fly(false);
        port.draw();
        return;
      }
      const eye = camera.position;
      const landing = port.flying ? world.landing(eye, 1.6) : null;
      port.fly(true);
      walker.previousFov = camera.fov;
      walker.walking = true;
      port.autoFrame = null;
      if (!landing) {
        eye.copy(spawn.eye);
        controls.target.copy(spawn.target);
      } else {
        controls.target.sub(eye).add(landing);
        eye.copy(landing);
      }
      camera.fov = 68;
      camera.updateProjectionMatrix();
      camera.lookAt(controls.target);
      button.setAttribute("aria-pressed", "true");
      port.onFly?.(true, false, true);
      port.draw();
    };
    walker.update();
    anchor.before(button);
  });
  return walker;
}
