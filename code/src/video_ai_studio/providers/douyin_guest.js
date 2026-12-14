// Runs with the bundled Deno: only a loopback CDP connection, no filesystem/browser access.
const [endpoint, source, selected] = Deno.args;
if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(endpoint)) throw new Error('Invalid endpoint');
let wanted = selected || '';
let socket;
let sequence = 0;
const waiting = new Map();
const bodies = new Set();
let found;
let userAgent = '';
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
function rpc(method, params = {}, timeout = 8000) {
  const id = ++sequence;
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => { waiting.delete(id); reject(new Error('timeout')); }, timeout);
    waiting.set(id, {resolve, reject, timer});
    socket.send(JSON.stringify({id, method, params}));
  });
}
function search(value, id, depth = 0) {
  if (!value || typeof value !== 'object' || depth > 25) return null;
  if (String(value.aweme_id ?? value.awemeId ?? '') === id) {
    if (value.images?.length || value.image_post_info?.images?.length) return {id, photoPost: true};
    if (value.video) return {id, title: value.desc ?? value.caption ?? '', video: value.video};
  }
  for (const child of Object.values(value)) {
    const match = search(child, id, depth + 1);
    if (match) return match;
  }
  return null;
}
function inspect(id) {
  if (['douyin.com', 'www.douyin.com', 'www.iesdouyin.com', 'iesdouyin.com'].includes(location.hostname)
      && /^\/(?:share\/)?note\/\d{1,25}\/?$/.test(location.pathname))
    return JSON.stringify({photoPost: true});
  const search = SEARCH;
  const inputs = [window._ROUTER_DATA || {}];
  for (const script of document.querySelectorAll('script[type="application/json"]')) {
    try { inputs.push(JSON.parse(script.textContent)); }
    catch { try { inputs.push(JSON.parse(decodeURIComponent(script.textContent))); } catch {} }
  }
  return JSON.stringify({
    href: location.href, title: document.title, userAgent: navigator.userAgent,
    metadata: search(inputs, id),
    verification: /captcha|verifycenter/i.test(location.pathname)
      || /验证码|安全验证/.test(document.title),
  });
}
function selectedId(raw) {
  try {
    const url = new URL(raw);
    if (!['douyin.com', 'www.douyin.com', 'www.iesdouyin.com', 'iesdouyin.com'].includes(url.hostname)) return '';
    const ids = url.searchParams.getAll('modal_id');
    if (ids.length > 1) return '';
    const id = ids[0] ?? url.pathname.match(/\/(?:share\/)?video\/(\d+)/)?.[1] ?? '';
    return /^\d{1,25}$/.test(id) ? id : '';
  } catch { return ''; }
}
let response;
try {
  const target = await (await fetch(endpoint + '/json/new?about:blank', {method: 'PUT'})).json();
  socket = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    socket.addEventListener('open', resolve, {once: true});
    socket.addEventListener('error', reject, {once: true});
  });
  socket.addEventListener('message', event => {
    const message = JSON.parse(event.data);
    if (message.id) {
      const task = waiting.get(message.id);
      if (task) {
        clearTimeout(task.timer); waiting.delete(message.id);
        message.error ? task.reject(new Error('protocol')) : task.resolve(message.result);
      }
    } else if (message.method === 'Network.responseReceived') {
      const {response} = message.params;
      if (/aweme.*(?:detail|feed|list)/.test(response.url) && /json/.test(response.mimeType))
        bodies.add(message.params.requestId);
    } else if (message.method === 'Network.loadingFinished' && bodies.delete(message.params.requestId)) {
      rpc('Network.getResponseBody', {requestId: message.params.requestId}).then(data => {
        try {
          const raw = data.base64Encoded ? atob(data.body) : data.body;
          const match = search(JSON.parse(raw), wanted);
          if (match) found = match;
        } catch {}
      }).catch(() => {});
    }
  });
  await rpc('Page.enable');
  await rpc('Runtime.enable');
  await rpc('Network.enable');
  await rpc('Page.navigate', {url: wanted ? 'https://www.douyin.com/jingxuan?modal_id=' + wanted : source});
  for (let i = 0; i < 30; i++) {
    await sleep(1000);
    const expression = '(' + inspect.toString().replace('SEARCH', search.toString()) + ')(' + JSON.stringify(wanted) + ')';
    const result = await rpc('Runtime.evaluate', {expression, returnByValue: true});
    const page = JSON.parse(result.result.value || '{}');
    if (page.photoPost) throw new Error('douyin.photo_post');
    userAgent = page.userAgent || userAgent;
    if (page.verification) throw new Error('douyin.verification_required');
    if (!wanted) {
      const resolved = selectedId(page.href);
      if (resolved) {
        wanted = resolved;
        await rpc('Page.navigate', {url: 'https://www.douyin.com/jingxuan?modal_id=' + wanted});
      }
    }
    if (page.metadata) found = page.metadata;
    if (found?.photoPost) throw new Error('douyin.photo_post');
    if (found && found.id === wanted) break;
  }
  if (!found || found.id !== wanted) throw new Error('douyin.guest_unavailable');
  const urls = [];
  function collect(value) {
    if (typeof value === 'string' && value.startsWith('https://')) urls.push(value);
    else if (value && typeof value === 'object') for (const child of Object.values(value)) collect(child);
  }
  collect(found.video);
  const cookies = (await rpc('Network.getCookies', {urls: [...new Set(urls)].slice(0, 128)})).cookies;
  response = {ok: true, ...found, user_agent: userAgent, cookies};
} catch (error) {
  response = {ok: false, error: ['douyin.verification_required', 'douyin.guest_unavailable', 'douyin.photo_post'].includes(error.message)
    ? error.message : 'douyin.guest_unavailable'};
} finally {
  if (socket?.readyState === WebSocket.OPEN) {
    try { await rpc('Browser.close', {}, 2000); } catch {}
    socket.close();
  }
  for (const task of waiting.values()) { clearTimeout(task.timer); task.reject(new Error('closed')); }
  waiting.clear();
}
console.log(JSON.stringify(response));
