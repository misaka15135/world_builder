import { $, bind, buttons, close, esc, modal } from "../dom";

// The same WIR examples can be opened offline or used as editable prompts.
// Filling the composer never starts an agent or changes the active project.
const scenes = [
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
  return (
    "<h4>打开离线示例</h4>" +
    gallery("打开", shown, (key) => key + "Demo") +
    "<h4>其他离线项目</h4>" +
    buttons(rest)
  );
}

export function promptDialog(state, fill) {
  const values = new Map(scenes.map(([key, , text]) => [key + "Prompt", text]));
  for (const key of Object.keys(builtins)) values.set(key, state.examples[key]);
  values.set("labPrompt", state.example);
  modal(
    "场景描述示例",
    '<p class="muted">选择后填入输入框，可以继续改写。提交时才会调用模型。</p>' +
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
