// A studio reader sees committed state. Local workspaces have no edit lease.
export function canWrite(state) {
  return !state.studio || state.studio.writable === true;
}

export function editStatus(studio) {
  if (studio.writable) return "你正在编辑";
  return studio.writer ? studio.writer + " 正在编辑" : "可获取编辑权";
}

export async function sourcePayload(file, share) {
  if (!file || !/\.(txt|md)$/i.test(file.name) || file.size > 4_000_000)
    throw Error("请选择不超过 4 MB 的 TXT 或 MD 文本");
  if (Array.from(file.name).length > 128)
    throw Error("文件名过长，请缩短至 128 个字符以内");
  const bytes = await file.arrayBuffer();
  let text;
  try {
    text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    throw Error("请将资料另存为 UTF-8 文本后再上传");
  }
  if (!text.trim() || text.includes("\0"))
    throw Error("请选择有内容的纯文本资料");
  const body = text.trim();
  if (body.length > 1_000_000 && Array.from(body).length > 1_000_000)
    throw Error("正文超出 100 万字符，请拆分后上传");
  return { title: file.name, text, share };
}
