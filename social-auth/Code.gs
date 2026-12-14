/** Separate from the license server. Facebook App Secret never leaves Script Properties. */
function brokerConfig_() {
  const p = PropertiesService.getScriptProperties();
  const c = {app: p.getProperty('FACEBOOK_APP_ID') || '', secret: p.getProperty('FACEBOOK_APP_SECRET') || '',
    redirect: p.getProperty('PUBLIC_URL') || '', signing: p.getProperty('BROKER_STATE_SECRET') || '',
    version: p.getProperty('GRAPH_VERSION') || 'v27.0'};
  if (!/^\d+$/.test(c.app) || !c.secret || c.signing.length < 32 || !/^v\d+\.0$/.test(c.version)
      || !/^https:\/\/script\.google\.com\/macros\/s\/[A-Za-z0-9_-]+\/exec$/.test(c.redirect)) throw Error('config');
  return c;
}

function setupSocialBroker() {
  const p = PropertiesService.getScriptProperties();
  if (!p.getProperty('BROKER_STATE_SECRET')) p.setProperty('BROKER_STATE_SECRET', Utilities.getUuid() + Utilities.getUuid());
  if (!p.getProperty('GRAPH_VERSION')) p.setProperty('GRAPH_VERSION', 'v27.0');
  // No credentials are printed or returned.
}

function b64_(bytes) { return Utilities.base64EncodeWebSafe(bytes).replace(/=+$/, ''); }
function equal_(a, b) {
  a = String(a); b = String(b);
  let result = a.length ^ b.length;
  for (let i = 0; i < Math.max(a.length, b.length); i++) result |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0);
  return result === 0;
}
function digest_(value) { return b64_(Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, value, Utilities.Charset.UTF_8)); }
function signed_(value, config) { return b64_(Utilities.computeHmacSha256Signature(value, config.signing, Utilities.Charset.UTF_8)); }
function json_(value) { return ContentService.createTextOutput(JSON.stringify(value)).setMimeType(ContentService.MimeType.JSON); }
function cache_() { return CacheService.getScriptCache(); }
function locked_(callback) {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) throw Error('busy');
  try { return callback(); } finally { lock.releaseLock(); }
}
function read_(id) {
  const text = cache_().get('social:' + id);
  if (!text) throw Error('expired');
  const value = JSON.parse(text);
  if (value.expires < Date.now()) throw Error('expired');
  return value;
}
function put_(id, value) {
  const text = JSON.stringify(value);
  if (text.length > 90000) throw Error('size');
  cache_().put('social:' + id, text, Math.max(1, Math.ceil((value.expires - Date.now()) / 1000)));
}
function query_(data) { return Object.keys(data).map(k => encodeURIComponent(k) + '=' + encodeURIComponent(String(data[k]))).join('&'); }

function brokerPost_(request) {
  const config = brokerConfig_();
  if (!request || !/^[A-Za-z0-9_-]{43}$/.test(request.id || '')) throw Error('invalid');
  if (request.action === 'begin') {
    if (!/^[A-Za-z0-9_-]{43}$/.test(request.challenge || '')) throw Error('invalid');
    return locked_(() => {
      const minute = String(Math.floor(Date.now() / 60000));
      const count = Number(cache_().get('social-rate:' + minute) || 0);
      if (count >= 60 || cache_().get('social:' + request.id)) throw Error('busy');
      cache_().put('social-rate:' + minute, String(count + 1), 120);
      const value = {challenge: request.challenge, expires: Date.now() + 600000, status: 'pending'};
      put_(request.id, value);
      const payload = request.id + '.' + value.challenge + '.' + value.expires;
      const state = payload + '.' + signed_(payload, config);
      return {url: 'https://www.facebook.com/' + config.version + '/dialog/oauth?' + query_({
        client_id: config.app, redirect_uri: config.redirect, state: state, response_type: 'code',
        scope: 'pages_show_list,pages_read_engagement,pages_manage_posts', auth_type: 'rerequest'})};
    });
  }
  if (!['poll', 'ack'].includes(request.action) || !/^[A-Za-z0-9_-]{43,128}$/.test(request.verifier || '')) throw Error('invalid');
  return locked_(() => {
    const value = read_(request.id);
    if (!equal_(digest_(request.verifier), value.challenge)) throw Error('invalid');
    if (request.action === 'ack') {
      cache_().remove('social:' + request.id);
      return {ok: true};
    }
    if (value.status === 'error') return {error: value.error || 'service'};
    if (value.status !== 'ready') return {pending: true};
    return value.result;
  });
}

function facebook_(url, token) {
  const response = UrlFetchApp.fetch(url, {muteHttpExceptions: true, followRedirects: false,
    headers: token ? {Authorization: 'Bearer ' + token} : {}});
  let value;
  try { value = JSON.parse(response.getContentText()); } catch (_) { throw Error('service'); }
  if (response.getResponseCode() !== 200 || value.error) throw Error('service');
  return value;
}

function brokerCallback_(params) {
  const config = brokerConfig_();
  const parts = String(params.state || '').split('.');
  if (parts.length !== 4 || !/^[A-Za-z0-9_-]{43}$/.test(parts[0]) || !/^[A-Za-z0-9_-]{43}$/.test(parts[1])
      || !/^\d{13}$/.test(parts[2]) || Number(parts[2]) < Date.now()
      || !equal_(signed_(parts.slice(0, 3).join('.'), config), parts[3])) throw Error('invalid');
  const id = parts[0];
  locked_(() => {
    const value = read_(id);
    if (value.status !== 'pending' || !equal_(value.challenge, parts[1]) || String(value.expires) !== parts[2]) throw Error('invalid');
    value.status = 'exchanging';
    put_(id, value);
  });
  try {
    if (params.error || !params.code || String(params.code).length > 8192) throw Error('denied');
    const graph = 'https://graph.facebook.com/' + config.version;
    const short = facebook_(graph + '/oauth/access_token?' + query_({
      client_id: config.app, client_secret: config.secret, redirect_uri: config.redirect, code: params.code}));
    const long = facebook_(graph + '/oauth/access_token?' + query_({grant_type: 'fb_exchange_token',
      client_id: config.app, client_secret: config.secret, fb_exchange_token: short.access_token}));
    if (!long.access_token) throw Error('service');
    let next = graph + '/me/accounts?fields=id,name,access_token,tasks&limit=25';
    const pages = [];
    // Up to 25 granted Pages per customer; filter by CREATE_CONTENT or MANAGE.
    for (let page = 0; page < 4 && next && pages.length < 25; page++) {
      const data = facebook_(next, long.access_token);
      for (const row of (data.data || [])) {
        if (row.access_token && (row.tasks || []).some(t => ['CREATE_CONTENT', 'MANAGE'].includes(t))) {
          pages.push({id: String(row.id), name: String(row.name).slice(0, 200), access_token: row.access_token});
          if (pages.length === 25) break;
        }
      }
      const after = data.paging && data.paging.cursors && data.paging.cursors.after;
      next = data.paging && data.paging.next && after ? graph + '/me/accounts?fields=id,name,access_token,tasks&limit=25&after=' + encodeURIComponent(after) : '';
    }
    if (!pages.length) throw Error('no_page');
    locked_(() => {
      const value = read_(id);
      value.status = 'ready';
      value.expires = Date.now() + 300000;
      value.result = {pages: pages, user_token: long.access_token, expires_in: Math.min(Number(long.expires_in || 3600), 5184000),
        app_id: config.app, graph_version: config.version};
      put_(id, value);
    });
    return true;
  } catch (error) {
    locked_(() => {
      const value = read_(id);
      value.status = 'error';
      value.error = error.message === 'denied' ? 'denied' : 'service';
      put_(id, value);
    });
    return false;
  }
}

function doPost(event) {
  try {
    const body = event && event.postData && event.postData.contents || '';
    if (body.length > 4096) throw Error('invalid');
    return json_(brokerPost_(JSON.parse(body)));
  } catch (_) { return json_({error: 'service'}); }
}

function doGet(event) {
  let success = false;
  try { success = brokerCallback_(event.parameter || {}); } catch (_) { /* Never log or echo the OAuth code, state or credentials. */ }
  return HtmlService.createHtmlOutput(success
    ? '<p>Video.O.T: Đã cấp quyền. Đóng tab này và quay lại ứng dụng. You may close this tab.</p>'
    : '<p>Video.O.T: Chưa hoàn tất kết nối. Quay lại ứng dụng và bấm Kết nối lần nữa. Return to the app and reconnect.</p>');
}
