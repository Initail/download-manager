const el = id => document.getElementById(id);
const quick = el('instruction').textContent;
const shell = el('shell').textContent;
let timer;
function notice(message) {
  clearTimeout(timer);
  el('toast').textContent = message;
  timer = setTimeout(() => { el('toast').textContent = ''; }, 3500);
}
const tabs = document.querySelectorAll('[data-client]');
for (const tab of tabs) tab.addEventListener('click', () => {
  const client = tab.dataset.client;
  for (const item of tabs) item.setAttribute('aria-pressed', String(tab === item));
  el('instruction').textContent = client === 'codex' ? quick :
    client === 'claude' ? quick.replace('当前 Agent', 'Claude Code') :
    '请按 https://initail.github.io/download-manager/install.md 的 json 模式安装 FetchDeck，生成本机 MCP 配置，不改动其他服务。';
  el('shell').textContent = shell.replace(/codex$/, client);
  el('next').textContent = client === 'json' ? '将生成的 mcpServers 条目合并进支持本机 stdio 的客户端，再重新连接。' :
    '重新打开对话，发送「检查下载助手连接」。看到 connected 就可以使用了。';
});
for (const button of document.querySelectorAll('[data-copy]')) button.addEventListener('click', async () => {
  const key = button.dataset.copy;
  const target = el(key === 'shell' ? 'shell' : 'instruction');
  if (key === 'quick') tabs[0].click();
  try {
    await navigator.clipboard.writeText(target.textContent);
    notice(key === 'shell' ? '已复制，请粘贴到终端' : '已复制，请粘贴到 Agent 对话中');
  } catch {
    const range = document.createRange();
    range.selectNodeContents(target);
    window.getSelection().removeAllRanges();
    window.getSelection().addRange(range);
    target.scrollIntoView({block:'center'});
    notice('浏览器未授权剪贴板。已选中内容，请手动复制。');
  }
});
