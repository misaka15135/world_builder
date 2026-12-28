// Interior offers are measured in world metres by the generator. Never
// extrapolate a floor count from the bounding height of a roof or spire.
export function interiorOffer(object) {
  const offer = object?.interiorOffer;
  const structure = object?.geometry?.architecture;
  if (!offer && !structure) return null;
  const levels = [...new Set(offer?.levels || [])]
    .filter((n) => Number.isInteger(n) && n > 0)
    .sort((a, b) => a - b);
  return {
    available: offer?.available ?? !!structure,
    reason: offer?.reason,
    use:
      offer?.use ||
      structure?.interiorStudy?.venue?.use ||
      structure?.landmark?.use,
    coreM: offer?.coreM,
    entrance: structure?.retained
      ? structure.retained.entrance === true
      : offer?.entrance === true,
    built: !!structure?.plan.rooms.length,
    levels,
    recommended: levels.includes(offer?.recommended) ? offer.recommended : null,
  };
}

export function interiorPrompt(object, level) {
  const offer = interiorOffer(object);
  if (!offer?.available || offer.built) return "";
  const count = offer.levels.includes(Number(level)) ? Number(level) : null;
  const layout = count
    ? "按 " + count + " 层设计"
    : object.geometry?.architecture
      ? "按现有楼层设计"
      : "根据实际可用空间安排楼层";
  return (
    "请只为选中的这栋建筑生成内部，" +
    layout +
    "。结合原有用途布置房间、通道与配套陈设，保留外观、位置和其他物件。"
  );
}

// Daylight-1 records rays across the building envelope in local metres.
// It makes no claim about illuminance or obstructions beyond that wall.
export function windowAudit(object, level = "") {
  const structure = object?.geometry?.architecture;
  const room = structure?.retained?.infill;
  if (!structure?.infill || !room) return null;
  const check = room.windowCheck;
  const n = Number(level) || 0;
  const panes = room.windowsM?.filter((w) => !n || w.level === n);
  if (check?.version !== "Daylight-1")
    return panes ? { windows: panes.length } : { legacy: true };
  if (n && !panes) return null;
  const sum = (fn) => panes.reduce((total, w) => total + fn(w), 0);
  return {
    windows: n ? panes.length : check.windows,
    clear: n ? (check.byLevel?.[n] ?? 0) : check.clear,
    areaM2: n ? sum((w) => w.sizeM[0] * w.sizeM[1]) : check.areaM2,
    originalBays: n
      ? sum((w) => Number(!!(w.originalBay ?? w.match)))
      : (check.originalBays ?? check.matched),
    rays: check.raysPerWindow,
  };
}

const uses = {
  library: "图书室",
  banquet: "宴会厅",
  council: "议事厅",
  bedroom: "卧室",
  hall: "大厅",
  empty: "空房",
};

// Older proposals sometimes name a planned sport that changed when the
// floor was fitted. Read the assembled equipment for navigation and search.
export function courtLabel(structure, key) {
  const groups = structure?.evidence?.interiorLevels?.[key]?.groups;
  if (!groups || structure.landmark) return "";
  const courts = [];
  if (groups.badmintonCourt) courts.push("羽毛球场");
  if (groups.tableTennis) courts.push("乒乓球台");
  if (
    !courts.length ||
    (!groups.bleachers && structure.interiorStudy?.venue?.kind !== "gym")
  )
    return "";
  if (groups.bleachers) courts.push("看台");
  return courts.join("、");
}

// Counts come from measured components. Legacy WIR only recorded furniture
// groups, which can represent anything from a shelf to a bank of seats.
export function measuredSeats(record) {
  const n = record?.seats;
  return Number.isSafeInteger(n) && n >= 0 ? n : undefined;
}

export function roomSeats(structure, room) {
  if (!room?.id) return;
  const level = room.id.split("/")[0];
  const spaces = structure?.evidence?.interiorLevels?.[level]?.spaces || [];
  const match = spaces.find((r) => r.roomId === room.id);
  if (match) return measuredSeats(match);
  // Only use a legacy name match when unambiguous in both collections.
  const rooms = structure?.subdivision?.[level] || [];
  const named = spaces.filter((r) => r.room === room.name);
  if (
    named.length === 1 &&
    !named[0].roomId &&
    rooms.filter((r) => r.name === room.name).length === 1
  )
    return measuredSeats(named[0]);
}

export function interiorFloors(object, scale = [1, 1, 1]) {
  const structure = object?.geometry?.architecture;
  return (structure?.plan.rooms || []).map((use, index) => {
    const key = "level" + (index + 1);
    const rooms = structure.subdivision?.[key] || [];
    const record = structure.evidence?.interiorLevels?.[key];
    const spaces = record?.spaces || [];
    const seats = measuredSeats(record);
    const label =
      courtLabel(structure, key) ||
      rooms[0]?.purpose ||
      structure.landmark?.floors?.[index]?.name ||
      (rooms.length === 1 ? rooms[0].name : null) ||
      uses[use] ||
      use;
    const count = spaces.length || rooms.length;
    return {
      level: String(index + 1),
      label,
      count,
      ...(seats !== undefined ? { seats } : {}),
      area:
        spaces.reduce((sum, r) => sum + (r.areaM2 || 0), 0) *
        scale[0] *
        scale[1],
    };
  });
}

// Keep an edited building as the scope when new attached furniture would
// otherwise become the selected object. Do not jump on later edits or undo.
export function newInterior(state) {
  const c = state.candidate;
  if (
    state.view !== "candidate" ||
    !c?.lastTarget ||
    c.component ||
    c.diff?.length !== 2
  )
    return null;
  const [before, after] = c.diff;
  if (
    before.building?.plan?.rooms?.length ||
    !after.building?.plan?.rooms?.length
  )
    return null;
  return c.lastTarget;
}
