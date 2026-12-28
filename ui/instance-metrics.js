// Preview-1 stores metres in a column-major world transform. The same mesh
// may be reused at different scales, including scaled parent districts.
const extents = new WeakMap();

export function instanceScale(instance) {
  const m = instance?.worldMatrix;
  if (m?.length !== 16) return null;
  const scale = [0, 4, 8].map((i) => Math.hypot(m[i], m[i + 1], m[i + 2]));
  return scale.every((v) => Number.isFinite(v) && v > 0) ? scale : null;
}

export function instanceMetrics(snapshot, id) {
  const instance = snapshot?.objects.find((item) => item.objectId === id);
  const scale = instanceScale(instance);
  if (!scale) return null;
  const positions = snapshot.meshes.find(
    (mesh) => mesh.meshId === instance.meshId,
  )?.positions;
  if (!positions?.length || positions.length % 3) return null;
  let span = extents.get(positions);
  if (!span) {
    const min = [Infinity, Infinity, Infinity];
    const max = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < positions.length; i++) {
      const axis = i % 3;
      min[axis] = Math.min(min[axis], positions[i]);
      max[axis] = Math.max(max[axis], positions[i]);
    }
    span = max.map((v, i) => v - min[i]);
    if (!span.every(Number.isFinite)) return null;
    extents.set(positions, span);
  }
  return { sizeM: span.map((v, i) => v * scale[i]), scale };
}

export function dimensions(values) {
  return values.map((v) => Number(v.toFixed(3))).join(" × ");
}

const kits = {
  archive: "书架",
  bed: "床",
  singleBed: "住宿单人床",
  desk: "书桌椅",
  studyRow: "双席课桌椅",
  studyBank: "四席课桌椅",
  readingRow: "四席阅览桌椅",
  diningRow: "六席餐桌椅",
  altar: "展台",
  empty: "空房",
  fireplace: "壁炉",
  lounge: "沙发茶几",
  dining: "餐桌椅",
  meeting: "会议桌椅",
  lab: "实验台",
  reception: "接待柜台",
  screen: "显示终端",
  garden: "种植池",
  fitness: "健身器材",
  kitchen: "备餐台",
  locker: "储物柜",
  stage: "讲台",
  reading: "阅览长桌",
  divider: "屏风",
  pair: "双人小桌",
  workbench: "操作台",
  washroom: "盥洗设施",
  checkout: "收银台",
  coffeeBar: "咖啡吧台",
  floorLamp: "落地灯",
  bathPool: "公共浴池",
  plungePool: "浸浴池",
  changingBench: "更衣长凳",
  rinseStation: "双人冲洗台",
  steamBench: "蒸浴排凳",
  examBed: "诊疗床",
  chalkboard: "教学黑板",
  pew: "礼拜长椅",
  audienceRow: "剧场排椅",
  proscenium: "演出舞台",
  cinemaScreen: "电影银幕",
  audienceBank: "八座排椅",
  billiardTable: "台球桌",
  merchandiseRack: "双面商品货架",
  retailAisle: "四节双面货架",
  garmentRail: "成衣挂架",
  boutiqueDisplay: "精品展台",
  foodCounter: "餐饮档口",
  boothDining: "四人卡座",
  waitingBench: "候车长椅",
  shrine: "神龛与供台",
  ticketBooth: "售票窗",
  marketStall: "摊位",
  forge: "锻造炉",
  displayCase: "玻璃展柜",
  storageRack: "仓储货架",
  prayerRug: "礼拜毯",
};

export function placedKits(placed) {
  return Object.entries(placed)
    .filter(([, count]) => count > 0)
    .map(([key, count]) => (kits[key] || key) + " × " + count)
    .join("、");
}

export function roomMetrics(room, scale) {
  const [x0, y0, x1, y1] = room.boundsM;
  const width = (x1 - x0) * scale[0];
  const depth = (y1 - y0) * scale[1];
  return {
    平面尺寸: dimensions([width, depth]) + " m",
    分区面积: (width * depth).toFixed(2) + " m²",
    设计陈设: [room.fixture, ...(room.suite || [])]
      .map((key) => kits[key] || key)
      .join("、"),
  };
}

export function landmarkMetrics(program, structure) {
  const facade = {
    glass: "通透幕墙",
    frame: "竖向格栅",
    brick: "砖墙",
    civic: "公共柱列",
    terrace: "层叠挑檐",
    arcade: "沿街廊道",
  }[program.facade];
  const [w, d] = structure?.sizeM || program.sizeM;
  const levels = structure?.plan?.levels ?? program.levels;
  const plates = Array.from({ length: levels }, (_, i) => {
    const record = structure?.evidence?.interiorLevels?.["level" + (i + 1)];
    const rooms = record?.spaces || [];
    const area = rooms.reduce((sum, room) => sum + (room.areaM2 || 0), 0);
    const purpose = structure?.subdivision?.["level" + (i + 1)]?.[0]?.purpose;
    const label = purpose || program.floors?.[i]?.name || record?.use;
    return { label, area, rooms: rooms.length };
  });
  const mass = structure?.landmarkMassing;
  const offsets = mass?.insetsM;
  const [x, y] = mass?.courtM ?? [0, 0];
  const gross =
    offsets?.length === levels
      ? offsets.reduce(
          (sum, [front, back], i) =>
            sum + w * (d - front - back) - (i ? x * y : 0),
          0,
        )
      : w * d * levels;
  const stock = Object.values(structure?.evidence?.stockUnits || {});
  return {
    info: {
      建筑用途: program.use,
      立面设计: structure?.retained ? "保留原外观" : facade || "按建筑方案",
      [mass ? "建筑外廓" : "标准层外廓"]: dimensions([w, d]) + " m",
      ...(mass
        ? {
            体量:
              {
                cascade: "逐层退台",
                pavilion: "双向收分",
                courtyard: "深门廊与北侧露台",
                podium: "基座与上部退台",
                straight: "直墙",
              }[mass.strategy] || "按层变化",
          }
        : {}),
      估算总楼面: Math.round(gross).toLocaleString("zh-CN") + " m²",
      ...(x && y
        ? {
            中庭洞口: dimensions([x, y]) + " m",
            环廊预留: dimensions([mass.loopM]) + " m",
            静态扶梯: (structure.evidence?.counts?.escalators || 0) + " 台",
          }
        : {}),
      ...(stock.length
        ? {
            配套库陈设:
              stock.length +
              " 类 · " +
              stock.reduce((a, b) => a + b, 0) +
              " 组",
          }
        : {}),
      层高: dimensions([structure?.evidence?.pitchM ?? program.pitchM]) + " m",
    },
    plates,
  };
}
