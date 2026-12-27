import { $, bind, buttons, close, esc, modal } from "../dom";

// The same WIR examples can be opened offline or used as editable prompts.
// Filling the composer never starts an agent or changes the active project.
const scenes = [
  [
    "gameNeon",
    "游戏地图 · 霓虹高架",
    "游戏地图，做一座夜间的未来都市，东西、南北各 600 米。让玩家从车站出发，沿着霓虹招牌下的小摊走到市集，再去市中心看高塔。外围有仓库和住宅，另设一条能从高处看夜景的高架路。",
  ],
  [
    "gameHarbor",
    "游戏地图 · 晴日海港",
    "游戏地图，我想在白天沿海开车。建一座 800 米见方的现代港口城市，从码头的岸吊和货柜出发，经过仓库区到市中心，再穿过有街边商铺的广场去住宅区。留一条可以步行抄近路的小巷。",
  ],
  [
    "gameFrontier",
    "游戏地图 · 夕照河谷",
    "游戏地图，夕阳下的西部河谷，约一公里见方。从有木屋和酒馆的集镇出发，骑马过桥去矿场，沿着山路看红岩峰，再穿过松林回到有风车的牧场。除了大环线，再安排一条穿过河谷的近路。",
  ],
  [
    "gamePolar",
    "游戏地图 · 极地科考站",
    "游戏地图，自定义题材。在宽 500 米、深 420 米的雪原上建极地科考站。沿园区环线从中央维修库出发，去西岭看带天线的观测塔，再经过北坡的圆顶温室和东边的能源站。用亮橙色标出设备和入口，雪地少植被。",
  ],
  [
    "gameAbbey",
    "游戏地图 · 隐修山谷",
    "游戏地图，自定义题材。做一片 760 米见方的中世纪隐修山谷。白天从溪畔的水车磨坊出发，过桥走到有红瓦钟楼的石砌修道院，再穿过北坡的残破石拱门，沿着松林和木屋之间的山路返回。",
  ],
  [
    "cafe",
    "街角咖啡馆",
    "想做一家安静的街角咖啡馆，屋里是浅色木地板，靠窗放两张小圆桌，每桌配两把椅子。里面有咖啡吧台和一台咖啡机，摆几盆绿植，让入口宽敞些。",
  ],
  [
    "bedroom",
    "温馨主卧",
    "想做一间温馨的主卧，双人床的床头靠北墙，两边各一个浅橡木床头柜。衣柜放在西墙边，东边有窗户，窗边摆一盆绿植。地面铺浅木地板，进门到床边留出过道。",
  ],
  [
    "park",
    "河畔广场",
    "做一个傍晚的河边小广场，一条石板步道沿着水边，路边有三张长椅、几盏暖色路灯和一排树。留出一块可以散步的空地。",
  ],
  [
    "studio",
    "窗边画室",
    "做一个明亮的小画室，靠窗摆一架画架和一张小木凳，墙边有放颜料的木架，中央留空，地面铺浅色木板。",
  ],
  [
    "living",
    "北欧客厅",
    "做一个温馨的北欧风小客厅，有米白色双人沙发、木质茶几、窗边的落地灯和一盆绿植，沙发前铺一块浅灰色地毯。",
  ],
  [
    "shop",
    "两层书店",
    "帮我做一栋两层的社区书店，一楼临街有玻璃橱窗、收银台和书架，二楼是安静的阅读区，有几张桌椅和一盏落地灯。楼梯靠墙，外墙用暖红砖。",
  ],
];
const builtins = {
  hall: "阅览厅",
  town: "运河城",
  inside: "机械展馆",
  outside: "科研基地",
  fortress: "城堡群",
  landscape: "丘陵大学城",
  urban: "立交山城",
};
function gallery(action, items, idOf) {
  return (
    '<div class="gallery">' +
    items
      .map(
        ([key, title, words]) =>
          '<button id="' +
          idOf(key) +
          '" title="' +
          esc(action + title + " · " + words) +
          '"><img width="735" height="430" alt="" src="/gallery/' +
          key +
          '.jpg"><span>' +
          esc(title) +
          "</span></button>",
      )
      .join("") +
    "</div>"
  );
}

export function exampleList(examples) {
  const shown = scenes.filter(([key]) => examples[key + "Demo"]);
  const rest = { ...examples };
  for (const [key] of shown) delete rest[key + "Demo"];
  const inside = {};
  for (const key of Object.keys(rest)) {
    if (!key.startsWith("infill")) continue;
    inside[key] = rest[key];
    delete rest[key];
  }
  return (
    "<h4>打开离线示例</h4>" +
    (Object.keys(inside).length
      ? '<p class="muted">从左下角「传送到地标」的「已建室内」进入建筑，右上角可切换楼层。</p>' +
        buttons(inside)
      : "") +
    (shown.some(([key]) => key.startsWith("game"))
      ? '<p class="muted">打开游戏地图后，点左下角「开始漫游」即可出发。离线示例无需配置模型。</p>'
      : "") +
    gallery("打开", shown, (key) => key + "Demo") +
    "<h4>其他离线项目</h4>" +
    buttons(rest)
  );
}

export function promptDialog(state, fill) {
  const values = new Map(scenes.map(([key, , text]) => [key + "Prompt", text]));
  for (const key of Object.keys(builtins)) values.set(key, state.examples[key]);
  values.set("labPrompt", state.example);
  values.set(
    "gameCustomPrompt",
    "游戏地图，自定义题材。做一座面向海湾的天文研究园，约 720 米见方，傍晚开放。沿园区环线从南侧访客中心出发，经过中央的星象展厅、临水的科研码头，再去北侧有大型望远镜的观测站。建筑用白色金属穹顶和深蓝玻璃，步道边有低矮的暖色引导灯。",
  );
  modal(
    "场景描述示例",
    '<p class="muted">选择后填入输入框，可以继续改写。提交时才会调用模型。</p>' +
      '<button id="gameCustomPrompt">自定义游戏地图 · 海湾天文研究园</button>' +
      gallery("填入", scenes, (key) => key + "Prompt") +
      "<h4>其他描述</h4>" +
      buttons({ labPrompt: "研究室", ...builtins }) +
      '<p id="previewPrompt" aria-live="polite"></p>',
  );
  for (const [key, text] of values) {
    const show = () => {
      $("previewPrompt").textContent = text;
    };
    $(key).onfocus = $(key).onpointerenter = show;
    bind(key, () => {
      close();
      fill(text);
    });
  }
}
