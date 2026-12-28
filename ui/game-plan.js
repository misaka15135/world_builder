// Display labels only. The WIR values and the agent's correction draft
// continue to use the GameMap-1 enum keys.
export const gameOptions = {
  theme: {
    harbor: "现代城市",
    neon: "未来都会",
    frontier: "乡野边地",
    custom: "自定义题材",
  },
  layout: { blocks: "街巷网络", valley: "山野路径", campus: "园区环线" },
  setting: {
    preindustrial: "前工业时代",
    contemporary: "近现代",
    futuristic: "未来",
    mixed: "跨时代",
  },
  siting: {
    north: "北侧",
    south: "南侧",
    east: "东侧",
    west: "西侧",
    northeast: "东北",
    northwest: "西北",
    southeast: "东南",
    southwest: "西南",
    center: "中心",
    water: "临水",
    edge: "边缘",
    any: "不限",
  },
  time: { day: "白天", sunset: "夕照", night: "夜间" },
  water: { coast: "海岸", river: "河谷", dry: "陆地" },
  density: { light: "疏朗", balanced: "适中", dense: "密集" },
  role: {
    port: "码头",
    industry: "工厂仓储",
    core: "城市中心",
    homes: "居住片区",
    market: "市集",
    station: "交通站",
    square: "开放广场",
    park: "林地公园",
    town: "边地集镇",
    ranch: "农牧场",
    mine: "矿区",
    bluff: "观景岩峰",
    grove: "荒野林地",
  },
};

export const buildingGroups = {
  fortified: "防御城塞",
  palace: "宫殿建筑群",
  cloister: "围合院落",
  campus: "开放组团",
};

export function mapDetails(map, plan = {}) {
  return {
    主题: gameOptions.theme[map.theme],
    ...(plan.style ? { 风格: plan.style } : {}),
    ...(plan.setting ? { 时代: gameOptions.setting[plan.setting] } : {}),
    ...(plan.compound
      ? {
          主建筑群: [
            buildingGroups[plan.compound.style],
            plan.compound.courts + " 进院落",
            plan.compound.high ? "高台" : "",
          ]
            .filter(Boolean)
            .join(" · "),
        }
      : {}),
    ...(plan.layout ? { 布局: gameOptions.layout[plan.layout] } : {}),
    时段: gameOptions.time[map.time],
    ...(plan.water ? { 地表: gameOptions.water[plan.water] } : {}),
    ...(plan.density ? { 密度: gameOptions.density[plan.density] } : {}),
    地标: map.places.map((p) => p.name).join("、"),
    ...(plan.theme === "custom" && plan.districts
      ? {
          分区: plan.districts
            .map(
              (d) =>
                d.name + "（" + gameOptions.siting[d.siting] + "）" + d.purpose,
            )
            .join("、"),
        }
      : {}),
    路线: map.routes
      .map((r) => r.name + " " + Math.round(r.lengthM) + " m")
      .join("、"),
    漫游: "室外静态场景，支持路线漫游和自由移动。无驾驶物理、角色和任务。",
  };
}
