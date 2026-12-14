#!/usr/bin/env node
// 真 GPU 逐步截图 + 联系表 + 过渡中途帧。Node 22+，无依赖（CDP 直连本机 Chrome）。
const USAGE = `用法：
  node shoot.mjs <deck.html 或 https://线上地址> [--from 1] [--to N] [--out shots] [--prefix s-]
                 [--size 1600x900] [--mobile] [--wechat] [--ua 字符串]
                 [--port 9335] [--wait 毫秒] [--reload] [--query a=1&b=2] [--sheet]
                 [--trans A:B[,C:D…]] [--at 300,650,950,1500,2600] [--min-font 12]

  --mobile  按真手机模拟：mobile:true（viewport meta 生效）+ 触屏 + 390x760@2x，
            并断言 innerWidth 等于设备宽度。只改视口尺寸的截图会漏掉真机白屏。
  --wechat  在 --mobile 基础上换成微信内置浏览器的 UA。
            手机模式每步还量一遍「手机上读不读得清」：屏幕里看得见的每段 DOM 文字按缩放后的
            真实字号算，小于 --min-font（默认 12px）的、被屏幕边（左右或上下）切掉的逐步列出，
            明细写 <out>/<prefix>phone.json。画进 canvas 的字量不到，只能靠眼看。
  --sheet   截完拼联系表 <out>/<prefix>sheet-K.png（--trans 模式写 <out>/<prefix>trans-sheet-K.png，
            不覆盖整场联系表；桌面每张 12 格，手机每张 18 格），编号写在每格下面。
  --trans   不截整场，只截「从第 A 步按到第 B 步」过渡中途的几帧（--at 给毫秒数），
            文件 <out>/<prefix>tAtoB-毫秒.png。用来确认是同一批砖在平移、倒下和变色的过程对不对。
            Chrome 窗口要留在前台、别被遮住，否则动画被降频，帧不可信。
  --reload  每一步都重新打开页面（#N）再等 --wait（默认 4500ms），最稳最慢。
            不加时只打开一次（首屏至少等 4500ms），之后每步调 window.__deck.go(N, true) 瞬时跳过去，
            再等 --wait（默认 2500ms；和逐步重载逐像素比过，差异 ≤0.04%）；
            页面若提供 window.__deck.ready（布尔），等它变 true 后再留 200ms 稳定时间就截，
            不再叠加 --wait（内置两套舞台都提供 ready）。截出来不对时加 --reload 对照。
  给线上地址时截的是线上那一份（部署后核对用）。
  并行会话各用各的 --port 和 --out，互不抢同一个 Chrome。只覆盖同名文件，从不清目录。
  一张都没截到、或步号超出页面总步数时退出码为 1。
  Chrome：环境变量 CHROME → 本平台常见安装位置 → PATH 里的 google-chrome/chromium；
  临时配置目录在系统临时目录下随机建、只删自己建的那一个。`;
import fs from 'fs';
import os from 'os';
import path from 'path';
import { spawn, execFileSync } from 'child_process';
import { pathToFileURL } from 'url';

const argv = process.argv.slice(2);
if (argv.includes('--help') || argv.includes('-h')) { console.log(USAGE); process.exit(0); }
if (!argv[0] || argv[0].startsWith('--')) { console.error(USAGE); process.exit(2); }
const remote = /^https?:\/\//.test(argv[0]);
const deck = remote ? argv[0] : path.resolve(argv[0]);
const RELOAD_WAIT = 4500, JUMP_WAIT = 2500;
const opt = { from: 1, to: 0, out: 'shots', prefix: 's-', size: '1600x900', port: 9335, wait: -1, reload: false, query: '', mobile: false, wechat: false, sheet: false, ua: '', trans: '', at: '300,650,950,1500,2600', 'min-font': 12 };
for (let i = 1; i < argv.length; i++) {
  const k = argv[i].replace(/^--/, '');
  if (!(k in opt)) { console.error('不认识的选项 ' + argv[i] + '\n' + USAGE); process.exit(2); }
  if (typeof opt[k] === 'boolean') {
    opt[k] = true;
  } else {
    if (i + 1 >= argv.length) { console.error(`选项 ${argv[i]} 缺少参数\n` + USAGE); process.exit(2); }
    const raw = argv[++i];
    if (typeof opt[k] === 'number') {
      const val = Number(raw);
      if (raw.trim() === '' || !Number.isFinite(val)) { console.error(`选项 --${k} 需要数字，收到「${raw}」`); process.exit(2); }
      opt[k] = val;
    } else {
      opt[k] = raw;
    }
  }
}
if (!Number.isInteger(opt.port) || opt.port < 1 || opt.port > 65535) { console.error(`--port 无效：${opt.port}`); process.exit(2); }
if (!Number.isInteger(opt.from) || opt.from < 1) { console.error(`--from 必须 >= 1，收到 ${opt.from}`); process.exit(2); }
if (!Number.isInteger(opt.to) || opt.to < 0) { console.error(`--to 必须 >= 0，收到 ${opt.to}`); process.exit(2); }
if (opt.to && opt.to < opt.from) { console.error(`--to (${opt.to}) 小于 --from (${opt.from})`); process.exit(2); }
if (opt.wait === -1) opt.wait = opt.reload ? RELOAD_WAIT : JUMP_WAIT;
else if (opt.wait < 0) { console.error(`--wait 不能为负：${opt.wait}`); process.exit(2); }
const sizeParts = opt.size.split(/[xX]/);
let [vw, vh] = sizeParts.map(Number), dsf = 1;
if (sizeParts.length !== 2 || !Number.isFinite(vw) || !Number.isFinite(vh) || vw <= 0 || vh <= 0) {
  console.error(`--size 格式应为 宽x高（如 1600x900），收到「${opt.size}」`); process.exit(2);
}
let times = [];
if (opt.trans) {
  const parts = opt.at.split(',').map(s => s.trim());
  if (!parts.length || parts.some(s => s === '' || !Number.isFinite(Number(s)) || Number(s) < 0)) {
    console.error(`--at 需要逗号分隔的非负毫秒数，收到「${opt.at}」`); process.exit(2);
  }
  times = parts.map(Number).sort((a, b) => a - b);
}
if (opt.wechat) { opt.mobile = true; opt.ua ||= 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.54(0x18003630) NetType/WIFI Language/zh_CN'; }
if (!remote && !fs.existsSync(deck)) { console.error('✗ 找不到 ' + deck); process.exit(1); }
if (opt.mobile) { if (opt.size === '1600x900') { vw = 390; vh = 760; } dsf = 2; }
// 与 deck.py find_chrome() 同一套顺序
const findChrome = () => {
  if (process.env.CHROME) return fs.existsSync(process.env.CHROME) ? process.env.CHROME : null;
  const cands = {
    darwin: ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Chromium.app/Contents/MacOS/Chromium'],
    win32: ['C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe', 'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
      ...(process.env.LOCALAPPDATA ? [path.join(process.env.LOCALAPPDATA, 'Google', 'Chrome', 'Application', 'chrome.exe')] : [])],
  }[process.platform] || [];
  for (const c of cands) if (fs.existsSync(c)) return c;
  for (const n of ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'chrome']) {
    try { const w = execFileSync(process.platform === 'win32' ? 'where' : 'which', [n], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).split(/\r?\n/)[0].trim(); if (w) return w; } catch {}
  }
  return null;
};
const CHROME = findChrome();
if (!CHROME) { console.error('✗ 找不到 Chrome/Chromium（用环境变量 CHROME 指定可执行文件；python3 deck.py doctor 可查）'); process.exit(1); }
const base = `http://127.0.0.1:${opt.port}`;
const sleep = ms => new Promise(r => setTimeout(r, ms));

// 手机可读性探针：屏幕里看得见的每段文字，按「计算字号 × 祖先缩放」算真实字号；被 overflow 祖先或屏幕裁到看不见的不算
const PHONE_PROBE = `(()=>{const VW=innerWidth,VH=innerHeight,out=[];
const vis=el=>{for(let e=el;e&&e.nodeType===1;e=e.parentElement){const cs=getComputedStyle(e);if(cs.display==='none'||cs.visibility==='hidden'||parseFloat(cs.opacity)<0.05)return false}return true};
const shown=(el,r)=>{let x0=Math.max(0,r.left),y0=Math.max(0,r.top),x1=Math.min(VW,r.right),y1=Math.min(VH,r.bottom);
 for(let e=el.parentElement;e&&e!==document.documentElement;e=e.parentElement){const cs=getComputedStyle(e);if(cs.overflowX!=='visible'||cs.overflowY!=='visible'){const b=e.getBoundingClientRect();x0=Math.max(x0,b.left);y0=Math.max(y0,b.top);x1=Math.min(x1,b.right);y1=Math.min(y1,b.bottom)}}
 return x1-x0>1&&y1-y0>1};
const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
while((n=w.nextNode())){const t=n.nodeValue.replace(/\\s+/g,' ').trim();if(!t)continue;const el=n.parentElement;
 if(!el||/^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|TITLE)$/.test(el.tagName)||!vis(el))continue;
 const rg=document.createRange();rg.selectNodeContents(n);const r=rg.getBoundingClientRect();if(r.width<1||r.height<1||!shown(el,r))continue;
 let box=el;while(box&&!box.offsetWidth)box=box.parentElement;if(!box)continue;
 const k=box.getBoundingClientRect().width/box.offsetWidth,fs=parseFloat(getComputedStyle(el).fontSize)*k;
 out.push({t:t.slice(0,18),fs:Math.round(fs*10)/10,y:Math.round(r.top),cut:r.left<-1||r.right>VW+1||r.top<-1||r.bottom>VH+1})}
return JSON.stringify(out)})()`;
fs.mkdirSync(opt.out, { recursive: true });

if (await fetch(base + '/json/version').then(() => true, () => false)) { console.error(`✗ 端口 ${opt.port} 已有 Chrome 在用，换一个 --port`); process.exit(1); }
const profile = fs.mkdtempSync(path.join(os.tmpdir(), `chrome-talkdeck-${opt.port}-`));  // 随机名，只删自己建的
const chromeArgs = [
  `--user-data-dir=${profile}`,
  `--remote-debugging-port=${opt.port}`,
  ...(process.platform === 'darwin' ? ['--use-angle=metal'] : []),
  '--no-first-run',
  '--no-default-browser-check',
  `--window-size=${Math.max(vw, 800)},${Math.max(vh, 600)}`,
  'about:blank',
];
const chrome = spawn(CHROME, chromeArgs, { stdio: 'ignore' });
const gone = new Promise(r => chrome.on('exit', r));
let ws = null;
let quitting = false;
const quit = async code => {
  if (quitting) return;
  quitting = true;
  try { if (ws && ws.readyState <= 1) ws.close(); } catch {}
  try { chrome.kill(); } catch {}
  const exited = await Promise.race([gone.then(() => true), sleep(4000).then(() => false)]);
  if (!exited) { try { chrome.kill('SIGKILL'); } catch {} await Promise.race([gone, sleep(2000)]); }
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch {}   // 本次 mkdtemp 建的临时配置目录
  process.exit(code);
};
process.on('SIGINT', () => quit(130));
process.on('SIGTERM', () => quit(143));

let fail = 0;
try {
  let up = false;
  for (let i = 0; i < 60 && !up; i++) { up = await fetch(base + '/json/version').then(() => true, () => false); if (!up) await sleep(500); }
  if (!up) { throw new Error('Chrome 没起来'); }

  let page = null;
  for (let i = 0; i < 20 && !page; i++) {
    const list = await (await fetch(base + '/json/list')).json();
    page = list.find(t => t.type === 'page' && t.webSocketDebuggerUrl);
    if (!page) await sleep(200);
  }
  if (!page) { throw new Error('Chrome 没建出可用页面'); }

  ws = new WebSocket(page.webSocketDebuggerUrl);
  let id = 0; const pend = {};
  const CDP_TIMEOUT = 60000;
  const send = (method, params = {}) => new Promise((res, rej) => {
    if (!ws || ws.readyState !== 1) { rej(new Error(`CDP 连接已断开，${method} 发不出去（Chrome 崩了？）`)); return; }
    const i = ++id;
    const t = setTimeout(() => { delete pend[i]; rej(new Error(`CDP ${method} 等了 ${CDP_TIMEOUT / 1000}s 没回：页面可能卡死`)); }, CDP_TIMEOUT);
    pend[i] = { res: v => { clearTimeout(t); res(v); }, rej: e => { clearTimeout(t); rej(e); } };
    ws.send(JSON.stringify({ id: i, method, params }));
  });
  const failAll = why => { for (const k of Object.keys(pend)) { pend[k].rej(new Error(why)); delete pend[k]; } };
  ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend[m.id]) { m.error ? pend[m.id].rej(new Error(m.error.message)) : pend[m.id].res(m.result); delete pend[m.id]; } };
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error('CDP WebSocket 连接失败')); });
  ws.onclose = () => failAll('CDP 连接断开（Chrome 退出或崩溃）');
  ws.onerror = () => failAll('CDP 连接出错');

  const evalJS = async expr => {
    const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true });
    if (r.exceptionDetails) {
      throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text || '页面脚本异常');
    }
    return r.result?.value;
  };
  const metrics = (w, h, mobile, s) => send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: s, mobile });
  const snap = async f => fs.writeFileSync(f, Buffer.from((await send('Page.captureScreenshot', { format: 'png' })).data, 'base64'));

  if (opt.ua) await send('Network.setUserAgentOverride', { userAgent: opt.ua });
  if (opt.mobile) await send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
  await metrics(vw, vh, opt.mobile, dsf);

  const ts = Date.now(), q = opt.query ? '&' + opt.query : '';
  const clean = remote ? deck.replace(/#.*$/, '') : '';
  const head = remote ? clean + (clean.includes('?') ? '&' : '?') : pathToFileURL(deck).href + '?';
  const url = n => `${head}v=${ts}${n}${q}#${n}`;
  const state = async () => {
    const raw = await evalJS('JSON.stringify({deck:!!window.__deck,iw:innerWidth,cur:window.__deck&&window.__deck.cur,steps:window.__deck&&window.__deck.steps,ready:window.__deck?window.__deck.ready:undefined})');
    return raw ? JSON.parse(raw) : { deck: false, iw: 0, cur: 0 };
  };
  // 页面提供 __deck.ready 时等它变 true（最多 10s），再留 200ms 稳定时间就截，不再叠加 --wait；
  // 没有 ready 的舞台仍按固定等待：刚打开页面至少等 RELOAD_WAIT（入场动画实测 2.5s 才落定），跳步等 --wait
  const loadWait = Math.max(opt.wait, RELOAD_WAIT);
  const READY_SETTLE = 200;
  const settle = async (ms = opt.wait) => {
    const st0 = await state();
    if (st0.ready === undefined) { await sleep(ms); return; }
    for (let i = 0; i < 100; i++) { const st = await state(); if (st.ready) break; await sleep(100); }
    await sleep(READY_SETTLE);
  };
  const waitDeck = async () => {  // 打开页面后等 window.__deck 出现（最多 15s）
    for (let i = 0; i < 75; i++) { const st = await state().catch(() => null); if (st && st.deck) return st; await sleep(200); }
    return state();
  };
  const files = [], phone = [];

  if (opt.trans) {
    for (const job of opt.trans.split(',')) {
      const [a, b] = job.split(':').map(Number);
      if (!a || !b) { console.error(`✗ --trans 写成 A:B（如 3:4），收到「${job}」`); fail++; continue; }
      await send('Page.navigate', { url: url(a) }); await waitDeck(); await settle(loadWait);
      const st = await state();
      if (!st.deck || st.cur !== a) { console.error(`✗ 第 ${a} 步没渲染出来（deck=${st.deck} cur=${st.cur}）`); fail++; continue; }
      if (b > st.steps) { console.error(`✗ --trans ${a}:${b}：页面只有 ${st.steps} 步`); fail++; continue; }
      const t0 = Date.now(); await evalJS(`window.__deck.go(${b})`);
      for (const ms of times) {
        const w = ms - (Date.now() - t0); if (w > 0) await sleep(w);
        const f = path.join(opt.out, `${opt.prefix}t${a}to${b}-${String(ms).padStart(4, '0')}.png`);
        await snap(f); files.push(f);
      }
      const end = await state();  // 过渡真的走到了第 B 步，截的才是这段过渡
      if (end.cur !== b) { console.error(`✗ 从第 ${a} 步按到第 ${b} 步后 cur=${end.cur}：过渡没发生，这组帧作废`); fail++; }
    }
    console.log(`${fail ? '✗' : '✓'} 过渡帧 ${files.length} 张 → ${opt.out}/${opt.prefix}tAtoB-毫秒.png（窗口被遮住时帧不可信）`);
  } else {
    // 先开第 1 步读总步数再查范围：直接开越界的 #N，有的引擎会在初始化时报错，误报成「页面没跑起来」
    await send('Page.navigate', { url: url(1) });
    const st0 = await waitDeck();
    if (!st0.deck) { throw new Error('页面没跑起来（15 秒内没有 window.__deck）：先跑 deck.py audit 看报错'); }
    const total = st0.steps || 0;
    if (!opt.to) opt.to = total;
    if (!opt.to) { throw new Error('window.__deck.steps 是 0：页面没有步骤'); }
    if (total && (opt.from > total || opt.to > total)) { throw new Error(`步号超出：页面共 ${total} 步，要截 ${opt.from}–${opt.to}`); }
    for (let n = opt.from; n <= opt.to; n++) {
      if (opt.reload) {
        if (n !== 1) { await send('Page.navigate', { url: url(n) }); await waitDeck(); }
        await settle();
      } else {
        if (n === opt.from) await settle(loadWait);  // 首屏入场动画走完
        if (n !== 1) { await evalJS(`window.__deck.go(${n}, true)`); await sleep(50); await settle(); }  // 留一拍给页面把 ready 置 false
      }
      const st = await state();
      if (!st.deck || st.cur !== n) { console.error(`✗ 第 ${n} 步没渲染出来（deck=${st.deck} cur=${st.cur}）`); fail++; continue; }
      if (opt.mobile && st.iw !== vw) { console.error(`✗ 第 ${n} 步 innerWidth=${st.iw}，应为 ${vw}：视口没锁住，真机会缩放甚至白屏`); fail++; }
      const f = path.join(opt.out, `${opt.prefix}${String(n).padStart(2, '0')}.png`);
      await snap(f); files.push(f);
      if (opt.mobile) {
        const txt = JSON.parse(await evalJS(PHONE_PROBE) || '[]');
        const small = txt.filter(x => x.fs < opt['min-font']), cut = txt.filter(x => x.cut);
        phone.push({ step: n, min: txt.length ? Math.min(...txt.map(x => x.fs)) : null, small, cut, texts: txt.length });
        const q = a => a.slice(0, 3).map(x => `「${x.t}」${x.fs}px`).join(' ');
        if (small.length) console.log(`⚠ 第 ${n} 步 ${small.length} 段字在手机上小于 ${opt['min-font']}px：${q(small.sort((a, b) => a.fs - b.fs))}`);
        if (cut.length) console.log(`⚠ 第 ${n} 步 ${cut.length} 段字被屏幕边切掉：${q(cut)}`);
      }
    }
    if (opt.mobile && phone.length) {
      fs.writeFileSync(path.join(opt.out, `${opt.prefix}phone.json`), JSON.stringify({ viewport: [vw, vh], minFont: opt['min-font'], steps: phone }, null, 1));
      const bad = phone.filter(p => p.small.length || p.cut.length).length;
      console.log(`${bad ? '⚠' : '✓'} 手机可读性：${phone.length} 步里 ${bad} 步有小字或切字（明细 ${opt.out}/${opt.prefix}phone.json；canvas 里的字量不到，靠眼看）`);
    }
    console.log(`${fail ? '✗' : '✓'} 截图 ${files.length} 张 → ${opt.out}/${opt.prefix}NN.png（${vw}x${vh}${opt.mobile ? ' 手机模拟' : ''}${opt.wechat ? ' 微信 UA' : ''}${remote ? ' 线上' : ''}${opt.reload ? ' 逐步重载' : ' 跳步'}）`);
  }

  if (opt.sheet && files.length) {
    if (opt.ua) await send('Network.setUserAgentOverride', { userAgent: '' });
    if (opt.mobile) await send('Emulation.setTouchEmulationEnabled', { enabled: false });
    // 编号写在每格下面的一条里，不盖住画面（章节条在左上角）
    const cols = opt.mobile ? 6 : 3, per = opt.mobile ? 18 : 12, cw = Math.floor(1600 / cols) - 2, cap = 20, ch = Math.round(cw * vh / vw) + cap;
    const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
    for (let k = 0; k * per < files.length; k++) {
      const part = files.slice(k * per, (k + 1) * per);
      const html = `<html><body style="margin:0;background:#888;display:grid;grid-template-columns:repeat(${cols},${cw}px);gap:2px">` + part.map(f => `<div><img src="${esc(pathToFileURL(path.resolve(f)).href)}" style="width:${cw}px;display:block"><div style="height:${cap}px;background:#222;color:#fff;font:13px/${cap}px monospace;padding:0 6px">${esc(path.basename(f, '.png'))}</div></div>`).join('') + '</body></html>';
      const tmp = path.join(opt.out, `.sheet-${opt.port}.html`); fs.writeFileSync(tmp, html);
      await metrics(1600, Math.ceil(part.length / cols) * (ch + 2), false, 1);
      await send('Page.navigate', { url: pathToFileURL(path.resolve(tmp)).href });
      let loaded = false;  // 等每张缩略图都解码完，不靠固定等待
      for (let i = 0; i < 100 && !loaded; i++) { await sleep(100); loaded = await evalJS('document.readyState==="complete"&&[...document.images].every(i=>i.complete&&i.naturalWidth>0)').catch(() => false); }
      if (!loaded) { console.error('✗ 联系表里有图没加载出来（10s）'); fail++; }
      const sheetName = opt.trans ? `${opt.prefix}trans-sheet-${k + 1}.png` : `${opt.prefix}sheet-${k + 1}.png`;
      const out = path.join(opt.out, sheetName);
      await snap(out);
      fs.unlinkSync(tmp); console.log('✓ 联系表 ' + out);
    }
  }
  if (!files.length) { console.error('✗ 一张都没截到'); fail++; }
} catch (err) {
  console.error('✗ ' + (err?.message || err));
  await quit(1);
}
await quit(fail ? 1 : 0);
