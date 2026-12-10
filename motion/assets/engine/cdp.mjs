// cdp.mjs — 零依赖 CDP 渲染器
// 用 Node 22 自带的 WebSocket + fetch 驱动 Edge/Chrome 无头，逐帧截图。
// 不依赖 puppeteer / playwright，装完技能即可跑。
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const sleep = ms => new Promise(r => setTimeout(r, ms));

export const BROWSER_CANDIDATES = [
  'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  process.env.LOCALAPPDATA ? path.join(process.env.LOCALAPPDATA, 'Google/Chrome/Application/chrome.exe') : '',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
  '/usr/bin/chromium-browser',
].filter(Boolean);

export function findBrowser() {
  if (process.env.BROWSER_EXE && fs.existsSync(process.env.BROWSER_EXE)) return process.env.BROWSER_EXE;
  for (const p of BROWSER_CANDIDATES) if (fs.existsSync(p)) return p;
  throw new Error('未找到 Edge / Chrome。请设置环境变量 BROWSER_EXE 指向浏览器可执行文件。');
}

class CDP {
  constructor(ws) {
    this.ws = ws; this.id = 0; this.waiters = new Map(); this.listeners = new Map();
  }
  static async connect(url) {
    const ws = new WebSocket(url);
    const self = Object.create(CDP.prototype);
    self.ws = ws; self.id = 0; self.waiters = new Map(); self.listeners = new Map();
    ws.addEventListener('message', ev => {
      const msg = JSON.parse(ev.data);
      if (msg.id && self.waiters.has(msg.id)) {
        const { res, rej } = self.waiters.get(msg.id);
        self.waiters.delete(msg.id);
        msg.error ? rej(new Error(msg.error.message)) : res(msg.result);
      } else if (msg.method) {
        (self.listeners.get(msg.method) || []).forEach(f => f(msg.params));
      }
    });
    await new Promise((res, rej) => {
      ws.addEventListener('open', res, { once: true });
      ws.addEventListener('error', () => rej(new Error('CDP 连接失败')), { once: true });
    });
    return self;
  }
  on(method, fn) {
    if (!this.listeners.has(method)) this.listeners.set(method, []);
    this.listeners.get(method).push(fn);
  }
  once(method, timeout = 90000) {
    return new Promise((res, rej) => {
      const t = setTimeout(() => rej(new Error('等待 ' + method + ' 超时')), timeout);
      this.on(method, p => { clearTimeout(t); res(p); });
    });
  }
  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((res, rej) => {
      this.waiters.set(id, { res, rej });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  async eval(expression, awaitPromise = false) {
    const r = await this.send('Runtime.evaluate', { expression, awaitPromise, returnByValue: true });
    if (r.exceptionDetails) {
      const d = r.exceptionDetails.exception?.description || r.exceptionDetails.text;
      throw new Error('页面 JS 报错 → ' + d);
    }
    return r.result.value;
  }
}

export async function openPage({ url, width = 1080, height = 1920, timeout = 90000, transparent = false }) {
  const exe = findBrowser();
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'koubo-prof-'));
  // 每次运行用独立端口，避免上一轮残留的浏览器把新任务拖死
  const DEBUG_PORT = Number(process.env.KOUBO_DEBUG_PORT || (9300 + (process.pid % 500)));
  const FALLBACK_PORT = Number(process.env.KOUBO_FALLBACK_PORT || 9333);

  async function probe(port) {
    try {
      const v = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json();
      return v && v.webSocketDebuggerUrl ? String(port) : null;
    } catch (e) { return null; }
  }

  // 1) 本进程内第二次 openPage 会直接复用第一次起的浏览器；否则起一个干净的
  let port = await probe(DEBUG_PORT);
  let reuse = !!port;
  let proc = null;

  if (!port) {
    proc = spawn(exe, [
      '--headless=new', '--remote-debugging-port=' + DEBUG_PORT, '--user-data-dir=' + profile,
      '--allow-file-access-from-files', '--hide-scrollbars', '--mute-audio',
      '--autoplay-policy=no-user-gesture-required',
      '--force-device-scale-factor=1', '--font-render-hinting=none', '--disable-lcd-text',
      '--disable-gpu', '--no-first-run', '--no-default-browser-check',
      '--disable-breakpad', '--disable-crash-reporter', '--disable-features=CalculateNativeWinOcclusion,Translate',
      '--run-all-compositor-stages-before-draw',
      `--window-size=${width},${height}`,
      'about:blank'
    ], { stdio: 'ignore', windowsHide: true });

    // 2) 等端口。Windows/Edge 上 DevToolsActivePort 可能不落盘，直接探 HTTP 端口
    for (let i = 0; i < 200 && !port; i++) {
      port = await probe(DEBUG_PORT);
      if (!port) await sleep(100);
    }

    // 3) 起不来（受限环境会拦截浏览器子进程）就退回复用外部已启动的浏览器
    if (!port) {
      try { proc.kill(); } catch (e) { }
      port = await probe(FALLBACK_PORT);
      reuse = !!port;
      proc = null;
    }
  }
  if (!port) throw new Error('浏览器未能启动调试端口：可在外部先启动 Edge/Chrome（--remote-debugging-port=9333）后重试，或设置 BROWSER_EXE');

  let target = null;
  if (reuse) {
    // 复用外部浏览器时，必须新开一个 target，否则两次 openPage 会抢同一页
    for (let i = 0; i < 40 && !target; i++) {
      try {
        const r = await fetch(`http://127.0.0.1:${port}/json/new?${encodeURIComponent(url)}`, { method: 'PUT' });
        const j = await r.json();
        if (j && j.webSocketDebuggerUrl) target = j;
      } catch (e) { /* 老版本浏览器可能不支持 PUT */ }
      if (!target) await sleep(150);
    }
  }
  for (let i = 0; i < 120 && !target; i++) {
    try {
      const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
      target = list.find(t => t.type === 'page');
    } catch (e) { /* 端口还没起来 */ }
    if (!target) await sleep(100);
  }
  if (!target) { try { proc.kill(); } catch (e) { } throw new Error('未找到可用的页面 target'); }

  const cdp = await CDP.connect(target.webSocketDebuggerUrl);
  await cdp.send('Page.enable');
  await cdp.send('Runtime.enable');
  await cdp.send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false });
  if (transparent) {
    await cdp.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  }

  const loaded = cdp.once('Page.loadEventFired', timeout);
  await cdp.send('Page.navigate', { url });
  await loaded;
  await sleep(120);

  return {
    cdp,
    close() {
      try { cdp.ws.close(); } catch (e) { }
      // 复用外部浏览器时只关这个标签页；自己起的浏览器整棵进程树一起收掉，别留孤儿
      if (reuse && target.id) {
        fetch(`http://127.0.0.1:${port}/json/close/${target.id}`).catch(() => { });
      } else if (proc) {
        try {
          if (process.platform === 'win32') {
            spawn('taskkill', ['/PID', String(proc.pid), '/T', '/F'], { stdio: 'ignore', windowsHide: true });
          } else {
            proc.kill();
          }
        } catch (e) { }
      }
    }
  };
}

export async function waitReady(cdp, timeout = 60000) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeout) {
    if (await cdp.eval('window.__ready === true').catch(() => false)) return;
    await sleep(80);
  }
  throw new Error('页面 60s 内仍未就绪（window.__ready 未置 true）');
}

export async function shot(cdp) {
  const r = await cdp.send('Page.captureScreenshot', {
    format: 'jpeg', quality: 95, optimizeForSpeed: true, captureBeyondViewport: false
  });
  return Buffer.from(r.data, 'base64');
}

export async function shotPNG(cdp) {
  const r = await cdp.send('Page.captureScreenshot', {
    format: 'png', optimizeForSpeed: true, captureBeyondViewport: false
  });
  return Buffer.from(r.data, 'base64');
}
