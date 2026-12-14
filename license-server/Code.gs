/** Video.O.T license service. C/D/E/H are administrator-owned; API never changes them. */
const LICENSE_HEADERS = ['STT', 'Tên Khách Hàng', 'Ngày kích hoạt', 'Ngày kết thúc', 'Thời gian', 'Key', 'Thiết bị', 'Tình trạng', 'Ghi chú'];
const BINDING_HEADERS = ['Product', 'LicenseHash', 'Device', 'SecretHash', 'LeaseUntil', 'HoldUntil', 'UpdatedAt'];
const ISSUER = 'video-o-t-license-v1';

function normalize_(value) {
  return String(value || '').trim().toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd').replace(/\s+/g, ' ');
}

function hash_(value) {
  return Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, value, Utilities.Charset.UTF_8)
    .map(b => ('0' + ((b + 256) % 256).toString(16)).slice(-2)).join('');
}

function settings_() {
  const properties = PropertiesService.getScriptProperties();
  const map = JSON.parse(properties.getProperty('PRODUCT_SHEETS') || '{}');
  const hours = Number(properties.getProperty('OFFLINE_HOURS') || 72);
  if (!Number.isInteger(hours) || hours < 1 || hours > 168) throw new Error('Invalid offline hours');
  return {
    spreadsheetId: properties.getProperty('SPREADSHEET_ID'), products: map,
    privateKey: (properties.getProperty('SIGNING_PRIVATE_KEY') || '').replace(/\\n/g, '\n'),
    kid: properties.getProperty('SIGNING_KEY_ID') || 'v1', offlineSeconds: hours * 3600,
  };
}

function encode_(value) {
  return Utilities.base64EncodeWebSafe(value, Utilities.Charset.UTF_8).replace(/=+$/, '');
}

function token_(claims, config) {
  const header = encode_(JSON.stringify({alg: 'RS256', typ: 'JWT', kid: config.kid}));
  const body = encode_(JSON.stringify(claims));
  const signature = Utilities.computeRsaSha256Signature(header + '.' + body, config.privateKey, Utilities.Charset.UTF_8);
  return header + '.' + body + '.' + Utilities.base64EncodeWebSafe(signature).replace(/=+$/, '');
}

function output_(value) {
  return ContentService.createTextOutput(JSON.stringify(value)).setMimeType(ContentService.MimeType.JSON);
}

function validRequest_(request) {
  return request && request.version === 1 && ['activate', 'validate', 'deactivate'].includes(request.action)
    && /^[a-z0-9][a-z0-9-]{1,63}$/.test(request.product_id || '')
    && /^[A-Z0-9-]{20,100}$/.test(request.license_key || '')
    && /^[a-f0-9]{64}$/.test(request.device_id || '')
    && /^[a-f0-9]{64}$/.test(request.device_secret || '')
    && /^[A-Za-z0-9_-]{20,100}$/.test(request.nonce || '');
}

function doGet() {
  return output_({service: 'Video.O.T licensing', version: 1});
}

function doPost(event) {
  let request;
  try {
    const raw = event && event.postData && event.postData.contents;
    if (typeof raw !== 'string' || raw.length > 32768) return output_({error: 'bad_request'});
    request = JSON.parse(raw);
    if (request && request.action === 'admin') return adminPost_(request);
    if (raw.length > 4096) return output_({error: 'bad_request'});
    if (!validRequest_(request)) return output_({error: 'bad_request'});
  } catch (_) { return output_({error: 'bad_request'}); }
  const lock = LockService.getScriptLock();
  try {
    const config = settings_();
    if (!config.spreadsheetId || !config.privateKey) return output_({error: 'server_unconfigured'});
    if (!lock.tryLock(5000)) return output_({error: 'server_busy'});
    const result = authorize_(request, config, Math.floor(Date.now() / 1000));
    return output_({token: token_(result, config)});
  } catch (_) {
    // Never log request bodies, license keys or signing keys.
    return output_({error: 'server_error'});
  } finally { if (lock.hasLock()) lock.releaseLock(); }
}

function claim_(request, now, status, extra) {
  return Object.assign({
    version: 1, iss: ISSUER, aud: request.product_id, sub: request.device_id,
    license_id: hash_(request.license_key), nonce: request.nonce, action: request.action,
    iat: now, exp: now + 60, status: status,
  }, extra || {});
}

function date_(value, end, timezone) {
  if (value instanceof Date && Number.isFinite(value.getTime())) {
    let ms = value.getTime();
    // Spreadsheet date-only cells are inclusive through the selected ending day.
    if (end && Utilities.formatDate(value, timezone, 'HHmmss') === '000000') ms += 86400000 - 1;
    return Math.floor(ms / 1000);
  }
  const raw = String(value || '').trim();
  let match = raw.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
  let day, month, year;
  if (match) { day = +match[1]; month = +match[2]; year = +match[3]; }
  else {
    match = raw.match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (!match) return null;
    year = +match[1]; month = +match[2]; day = +match[3];
  }
  const probe = new Date(Date.UTC(year, month - 1, day));
  if (year < 1970 || year > 2200 || probe.getUTCFullYear() !== year || probe.getUTCMonth() !== month - 1 || probe.getUTCDate() !== day) return null;
  // Text dates follow Vietnamese local time; native Sheet date values retain their timezone.
  return Math.floor((probe.getTime() - 7 * 3600000 + (end ? 86400000 - 1 : 0)) / 1000);
}

function findRow_(sheet, key) {
  const count = sheet.getLastRow() - 1;
  if (count < 1) return null;
  if (count > 20000) throw new Error('License table too large');
  const keys = sheet.getRange(2, 6, count, 1).getValues();
  const matches = keys.map((row, index) => ({number: index + 2, key: row[0]}))
    .filter(item => String(item.key).trim().toUpperCase() === key);
  if (matches.length !== 1) return null; // Duplicate keys fail closed.
  const number = matches[0].number;
  return {number: number, values: sheet.getRange(number, 1, 1, 9).getValues()[0]};
}

function sharedTrial_(plan) {
  return /^(dung thu chung|shared trial)(?:\s*·\s*[1-9][0-9]*\s+(ngay|days?))?$/.test(normalize_(plan));
}

function bindingSheet_(spreadsheet, name) {
  name = name || '_LicenseBindings';
  let sheet = spreadsheet.getSheetByName(name);
  if (!sheet) {
    sheet = spreadsheet.insertSheet(name);
    sheet.getRange(1, 1, 1, BINDING_HEADERS.length).setValues([BINDING_HEADERS]);
    sheet.hideSheet();
  }
  return sheet;
}

function binding_(spreadsheet, product, licenseId, trialDevice) {
  const sheet = bindingSheet_(spreadsheet, trialDevice ? '_TrialBindings' : '_LicenseBindings');
  const count = sheet.getLastRow() - 1;
  const rows = count > 0 ? sheet.getRange(2, 1, count, 7).getValues() : [];
  const index = rows.findIndex(row => row[0] === product && row[1] === licenseId
    && (!trialDevice || row[2] === trialDevice));
  const values = index >= 0 ? rows[index] : [product, licenseId, trialDevice || '', '', 0, 0, 0];
  return {sheet: sheet, row: index >= 0 ? index + 2 : sheet.getLastRow() + 1,
    product: product, id: licenseId, device: String(values[2] || ''), secret: String(values[3] || ''),
    lease: Number(values[4]) || 0, hold: Number(values[5]) || 0};
}

function saveBinding_(binding, now) {
  binding.sheet.getRange(binding.row, 1, 1, 7).setValues([[
    binding.product, binding.id, binding.device, binding.secret, binding.lease, binding.hold, now,
  ]]);
}

function authorize_(request, config, now) {
  const deny = (status, extra) => claim_(request, now, status, extra);
  const cache = CacheService.getScriptCache();
  const rateKey = 'rate:' + hash_(request.license_key + ':' + request.device_id);
  const attempts = Number(cache.get(rateKey)) || 0;
  if (attempts >= 30) return deny('rate_limited');
  cache.put(rateKey, String(attempts + 1), 60);
  if (!Object.prototype.hasOwnProperty.call(config.products, request.product_id)) return deny('wrong_product');
  const spreadsheet = SpreadsheetApp.openById(config.spreadsheetId);
  const sheet = spreadsheet.getSheets().find(s => s.getSheetId() === Number(config.products[request.product_id]));
  if (!sheet) throw new Error('Missing product sheet');
  const item = findRow_(sheet, request.license_key);
  if (!item) return deny('invalid_key');
  const shared = sharedTrial_(item.values[4]);
  const binding = binding_(spreadsheet, request.product_id, hash_(request.license_key), shared ? request.device_id : null);
  const proof = hash_(request.device_secret);
  if (request.action === 'deactivate') {
    if (binding.device !== request.device_id || binding.secret !== proof) return deny('device_mismatch');
    binding.hold = Math.max(binding.hold, binding.lease);
    if (!shared) {
      binding.device = '';
      sheet.getRange(item.number, 7).setValue('');
    }
    binding.secret = '';
    saveBinding_(binding, now);
    SpreadsheetApp.flush();
    return deny('deactivated', {transfer_after: Math.max(now, binding.hold)});
  }
  const status = normalize_(item.values[7]);
  if (['khoa', 'tam khoa', 'locked', 'blocked'].includes(status)) return deny('blocked');
  if (['thu hoi', 'revoked'].includes(status)) return deny('revoked');
  if (!['hoat dong', 'dang hoat dong', 'active', 'kich hoat', 'con han', 'mo'].includes(status)) return deny('inactive');
  const start = date_(item.values[2], false, spreadsheet.getSpreadsheetTimeZone());
  const plan = String(item.values[4] || '').trim();
  const lifetime = ['vinh vien', 'tron doi', 'lifetime', 'perpetual'].includes(normalize_(plan));
  const end = date_(item.values[3], true, spreadsheet.getSpreadsheetTimeZone());
  const endFilled = String(item.values[3] || '').trim() !== '';
  if (start === null || ((shared || !lifetime || endFilled) && end === null) || (end !== null && end < start)) return deny('incomplete');
  if (now < start) return deny('not_started', {valid_from: start});
  // An explicitly filled end date always limits access, including lifetime-labelled rows.
  if (end !== null && now >= end) return deny('expired', {license_exp: end});
  if (shared) {
    if (!binding.secret && binding.hold > now) return deny('transfer_pending', {transfer_after: binding.hold});
    if (binding.secret && binding.secret !== proof && binding.lease > now) return deny('device_mismatch');
    if (request.action === 'validate' && binding.secret !== proof) return deny('activation_required');
    const until = Math.min(now + config.offlineSeconds, end);
    binding.secret = proof; binding.hold = 0; binding.lease = Math.max(binding.lease, until);
    saveBinding_(binding, now);
    // A later manual conversion to a one-device plan must respect outstanding trial leases.
    const guard = binding_(spreadsheet, request.product_id, hash_(request.license_key));
    guard.device = 'shared-trial'; guard.secret = '';
    guard.lease = Math.max(guard.lease, until);
    saveBinding_(guard, now);
    SpreadsheetApp.flush();
    return claim_(request, now, 'active', {
      customer: String(item.values[1] || '').slice(0, 200), plan: plan.slice(0, 80),
      valid_from: start, license_exp: end, exp: until,
      refresh_after: Math.min(until, now + 12 * 3600),
    });
  }
  const visibleDevice = String(item.values[6] || '').trim();
  if (binding.device && visibleDevice !== binding.device) {
    binding.hold = Math.max(binding.hold, binding.lease);
    binding.device = visibleDevice; binding.secret = '';
    saveBinding_(binding, now);
  }
  if (binding.hold > now && !binding.secret) return deny('transfer_pending', {transfer_after: binding.hold});
  const assigned = binding.device || visibleDevice;
  if (assigned && assigned !== request.device_id) return deny('device_mismatch');
  if (binding.secret && binding.secret !== proof) return deny('device_mismatch');
  if (request.action === 'validate' && !binding.secret) return deny('activation_required');
  const until = Math.min(now + config.offlineSeconds, end === null ? Infinity : end);
  const success = claim_(request, now, 'active', {
    customer: String(item.values[1] || '').slice(0, 200), plan: plan.slice(0, 80),
    valid_from: start, license_exp: end, exp: until,
    refresh_after: Math.min(until, now + 12 * 3600),
  });
  // All writes happen under one script lock, after row eligibility and device proof checks.
  binding.device = request.device_id; binding.secret = proof; binding.hold = 0;
  binding.lease = Math.max(binding.lease, until);
  saveBinding_(binding, now);
  if (visibleDevice !== request.device_id) sheet.getRange(item.number, 7).setValue(request.device_id);
  SpreadsheetApp.flush();
  return success;
}

function onOpen() {
  SpreadsheetApp.getUi().createMenu('Video.O.T License')
    .addItem('Thiết lập bảng đang chọn', 'setupLicenseSheet')
    .addItem('Tạo Key cho dòng đang chọn', 'createSelectedKeys')
    .addItem('Đặt lại thiết bị của dòng đang chọn', 'resetSelectedDevices')
    .addToUi();
}

function setupLicenseSheet() {
  const spreadsheet = SpreadsheetApp.getActiveSpreadsheet();
  const sheet = spreadsheet.getActiveSheet();
  if (sheet.getLastRow() === 0) sheet.getRange(1, 1, 1, 9).setValues([LICENSE_HEADERS]);
  else {
    const headers = sheet.getRange(1, 1, 1, 9).getValues()[0].map(normalize_);
    if (headers[5] !== 'key' || !['thiet bi', 'device'].includes(headers[6])) throw new Error('Cột F phải là Key, G là Thiết bị. Không đổi dữ liệu bảng.');
  }
  const properties = PropertiesService.getScriptProperties();
  const map = JSON.parse(properties.getProperty('PRODUCT_SHEETS') || '{}');
  map['video-o-t'] = sheet.getSheetId();
  properties.setProperty('SPREADSHEET_ID', spreadsheet.getId());
  properties.setProperty('PRODUCT_SHEETS', JSON.stringify(map));
  if (!properties.getProperty('OFFLINE_HOURS')) properties.setProperty('OFFLINE_HOURS', '72');
  sheet.setFrozenRows(1);
  bindingSheet_(spreadsheet);
  SpreadsheetApp.getUi().alert('Đã nối bảng cho video-o-t. Tự điền cột C/D/E/H. Cài SIGNING_PRIVATE_KEY và SIGNING_KEY_ID trong Script Properties rồi triển khai Web App.');
}

function createSelectedKeys() {
  const sheet = SpreadsheetApp.getActiveSheet();
  const range = sheet.getActiveRange();
  const first = Math.max(2, range.getRow());
  const last = Math.min(first + 99, range.getLastRow());
  const lock = LockService.getScriptLock(); lock.waitLock(5000);
  try {
    for (let row = first; row <= last; row++) {
      if (!sheet.getRange(row, 6).getValue()) {
        const random = Utilities.getUuid().replace(/-/g, '') + Utilities.getUuid().replace(/-/g, '');
        sheet.getRange(row, 6).setValue('VOT-' + random.toUpperCase());
      }
    }
  } finally { lock.releaseLock(); }
}

function resetSelectedDevices() {
  const ui = SpreadsheetApp.getUi();
  if (ui.alert('Đặt lại thiết bị', 'Máy mới phải chờ hết giấy phép offline đã cấp cho máy cũ. Ngày và trạng thái không đổi. Tiếp tục?', ui.ButtonSet.YES_NO) !== ui.Button.YES) return;
  const spreadsheet = SpreadsheetApp.getActiveSpreadsheet();
  const sheet = spreadsheet.getActiveSheet();
  const config = settings_();
  const product = Object.keys(config.products).find(id => Number(config.products[id]) === sheet.getSheetId());
  if (!product) throw new Error('Bảng chưa đăng ký sản phẩm');
  const selected = sheet.getActiveRange();
  const lock = LockService.getScriptLock(); lock.waitLock(5000);
  try {
    const now = Math.floor(Date.now() / 1000);
    for (let row = Math.max(2, selected.getRow()); row <= Math.min(selected.getLastRow(), selected.getRow() + 99); row++) {
      if (sharedTrial_(sheet.getRange(row, 5).getValue())) continue;
      const key = String(sheet.getRange(row, 6).getValue() || '').trim().toUpperCase();
      if (!key) continue;
      const binding = binding_(spreadsheet, product, hash_(key));
      binding.hold = Math.max(binding.lease, binding.hold);
      binding.device = ''; binding.secret = '';
      saveBinding_(binding, now);
      sheet.getRange(row, 7).setValue('');
    }
    SpreadsheetApp.flush();
  } finally { lock.releaseLock(); }
}

// Owner-only management API. ADMIN_SECRET is independent of the customer signing key.
function adminMac_(payload, secret) {
  return Utilities.computeHmacSha256Signature(payload, secret, Utilities.Charset.UTF_8)
    .map(b => ('0' + ((b + 256) % 256).toString(16)).slice(-2)).join('');
}

function adminEqual_(left, right) {
  if (typeof left !== 'string' || typeof right !== 'string' || left.length !== right.length) return false;
  let difference = 0;
  for (let i = 0; i < left.length; i++) difference |= left.charCodeAt(i) ^ right.charCodeAt(i);
  return difference === 0;
}

function adminPost_(wrapper) {
  const secret = PropertiesService.getScriptProperties().getProperty('ADMIN_SECRET') || '';
  if (!/^[a-f0-9]{64}$/.test(secret) || typeof wrapper.payload !== 'string' || wrapper.payload.length > 24000
      || !adminEqual_(adminMac_(wrapper.payload, secret), wrapper.signature)) return output_({error: 'admin_unauthorized'});
  let request;
  try { request = JSON.parse(wrapper.payload); } catch (_) { return output_({error: 'bad_request'}); }
  const now = Math.floor(Date.now() / 1000);
  if (!request || request.version !== 1 || !Number.isInteger(request.timestamp)
      || Math.abs(request.timestamp - now) > 300 || !/^[a-f0-9]{48}$/.test(request.nonce || '')) return output_({error: 'admin_clock'});
  const respond = value => {
    const payload = JSON.stringify(Object.assign({version: 1, nonce: request.nonce, operation: request.operation}, value));
    return output_({payload: payload, signature: adminMac_(payload, secret)});
  };
  const lock = LockService.getScriptLock();
  try {
    if (!lock.tryLock(5000)) return respond({ok: false, error: 'busy'});
    const cache = CacheService.getScriptCache();
    const replay = 'admin:' + request.nonce;
    if (cache.get(replay)) return respond({ok: false, error: 'replay'});
    cache.put(replay, '1', 600);
    const config = settings_();
    if (!Object.prototype.hasOwnProperty.call(config.products, request.product_id || '')) return respond({ok: false, error: 'product'});
    const spreadsheet = SpreadsheetApp.openById(config.spreadsheetId);
    const sheet = spreadsheet.getSheets().find(s => s.getSheetId() === Number(config.products[request.product_id]));
    if (!sheet || sheet.getLastRow() > 20001) return respond({ok: false, error: 'configuration'});
    const data = adminExecute_(request, spreadsheet, sheet, now);
    return respond({ok: true, data: data});
  } catch (error) {
    const known = ['invalid', 'duplicate', 'conflict', 'missing', 'operation', 'duplicate_customer', 'invalid_dates', 'invalid_status', 'license_type_immutable', 'trial_reset_unsupported'];
    return respond({ok: false, error: known.includes(error.message) ? error.message : 'server'});
  } finally { if (lock.hasLock()) lock.releaseLock(); }
}

function adminDateText_(value, timezone) {
  if (value instanceof Date && Number.isFinite(value.getTime())) return Utilities.formatDate(value, timezone, 'yyyy-MM-dd');
  return String(value || '').trim();
}

function adminStatus_(value) {
  const text = normalize_(value);
  if (['hoat dong', 'dang hoat dong', 'active', 'kich hoat', 'con han', 'mo'].includes(text)) return 'active';
  if (['khoa', 'tam khoa', 'locked', 'blocked'].includes(text)) return 'blocked';
  if (['thu hoi', 'revoked'].includes(text)) return 'revoked';
  return text;
}

function adminRecord_(row, number, timezone) {
  // Revision excludes G: ordinary edits must preserve the latest device assigned by activation.
  const managed = row.map((value, index) => index === 6 ? '' : value instanceof Date ? value.getTime() : String(value));
  return {row: number, serial: String(row[0] || ''), customer: String(row[1] || ''),
    start: adminDateText_(row[2], timezone), end: adminDateText_(row[3], timezone), plan: String(row[4] || ''),
    key: String(row[5] || '').trim().toUpperCase(), device: String(row[6] || ''),
    status: String(row[7] || ''), notes: String(row[8] || ''), shared_trial: sharedTrial_(row[4]), revision: hash_(JSON.stringify(managed))};
}

function adminFields_(fields, timezone, oldRow, autoDuration) {
  if (!fields || typeof fields !== 'object') throw new Error('invalid');
  if (typeof fields.customer !== 'string') throw new Error('invalid');
  if (fields.shared_trial !== undefined && typeof fields.shared_trial !== 'boolean') throw new Error('invalid');
  const shared = fields.shared_trial === undefined ? !!(oldRow && sharedTrial_(oldRow[4])) : fields.shared_trial;
  if (oldRow && String(oldRow[5] || '').trim() && shared !== sharedTrial_(oldRow[4])) throw new Error('license_type_immutable');
  const limits = {start: 32, end: 32, plan: 80, status: 40, notes: 2000};
  for (const name of Object.keys(limits)) {
    if (typeof fields[name] !== 'string' || fields[name].length > limits[name]) throw new Error('invalid');
    // Customer names are free text; other fields retain their structural checks.
    if (/^[=+@\-\t\r]/.test(fields[name].trimStart())) throw new Error('invalid');
  }
  const active = ['hoat dong', 'dang hoat dong', 'active', 'kich hoat', 'con han', 'mo'];
  const states = active.concat(['khoa', 'tam khoa', 'locked', 'blocked', 'thu hoi', 'revoked']);
  if (!states.includes(normalize_(fields.status))) throw new Error('invalid_status');
  const preserve = (name, index) => oldRow && fields[name] === adminDateText_(oldRow[index], timezone) ? oldRow[index] : fields[name].trim();
  const startValue = preserve('start', 2), endValue = preserve('end', 3);
  const start = date_(startValue, false, timezone), end = date_(endValue, true, timezone);
  const lifetime = ['vinh vien', 'tron doi', 'lifetime', 'perpetual'].includes(normalize_(fields.plan));
  if (start === null || (end === null && (shared || !lifetime || fields.end.trim())) || (end !== null && end < start)) throw new Error('invalid_dates');
  let plan = fields.plan.trim();
  if (autoDuration && end !== null) {
    const first = date_(adminDateText_(startValue, timezone), false, timezone);
    const last = date_(adminDateText_(endValue, timezone), false, timezone);
    if (first === null || last === null || last < first) throw new Error('invalid_dates');
    plan = String(Math.round((last - first) / 86400) + 1) + ' ngày';
  }
  if (shared) plan = 'Dùng thử chung' + (autoDuration ? ' · ' + plan : '');
  else if (sharedTrial_(plan)) throw new Error('license_type_immutable');
  return [fields.customer, startValue, endValue, plan, fields.status.trim(), fields.notes.trim()];
}

function adminCustomerName_(value) {
  return String(value || '').normalize('NFC').trim().replace(/\s+/g, ' ').toLowerCase();
}

function adminUniqueCustomer_(sheet, customer, excludingRow) {
  const count = sheet.getLastRow() - 1;
  const rows = count > 0 ? sheet.getRange(2, 1, count, 9).getValues() : [];
  const name = adminCustomerName_(customer);
  if (rows.some((row, index) => index + 2 !== excludingRow && (String(row[1] || '') || String(row[5] || ''))
      && adminCustomerName_(row[1]) === name)) throw new Error('duplicate_customer');
}

function adminWriteRow_(sheet, number, row) {
  const output = row.slice();
  const literal = /^[=+@'\-]/.test(row[1].trimStart());
  // A rich-text value keeps arbitrary names literal, including '=' and '@',
  // without rejecting them or ever evaluating their text as a formula.
  if (literal) output[1] = '';
  sheet.getRange(number, 1, 1, 9).setValues([output]);
  if (literal) sheet.getRange(number, 2).setRichTextValue(SpreadsheetApp.newRichTextValue().setText(row[1]).build());
}

function adminKeys_(sheet) {
  const count = sheet.getLastRow() - 1;
  return new Set(count > 0 ? sheet.getRange(2, 6, count, 1).getValues().map(row => String(row[0] || '').trim().toUpperCase()).filter(Boolean) : []);
}

function adminExecute_(request, spreadsheet, sheet, now) {
  const timezone = spreadsheet.getSpreadsheetTimeZone();
  if (request.operation === 'generate_key') {
    const keys = adminKeys_(sheet);
    for (let attempt = 0; attempt < 16; attempt++) {
      const key = 'VOT-' + (Utilities.getUuid() + Utilities.getUuid()).replace(/-/g, '').toUpperCase();
      if (!keys.has(key)) return {key: key};
    }
    throw new Error('duplicate');
  }
  if (request.operation === 'list') {
    const offset = request.offset === undefined ? 0 : request.offset;
    if (!Number.isInteger(offset) || offset < 0 || offset > 20000 || typeof (request.query || '') !== 'string'
        || (request.query || '').length > 200 || typeof (request.status || '') !== 'string') throw new Error('invalid');
    const query = normalize_(request.query), filter = adminStatus_(request.status);
    const count = sheet.getLastRow() - 1;
    const rows = count > 0 ? sheet.getRange(2, 1, count, 9).getValues() : [];
    const records = rows.map((row, i) => adminRecord_(row, i + 2, timezone))
      .filter(row => row.key || row.customer)
      .filter(row => !query || normalize_([row.customer, row.key, row.notes, row.device].join(' ')).includes(query))
      .filter(row => !filter || adminStatus_(row.status) === filter);
    return {records: records.slice(offset, offset + 200), total: records.length, offset: offset, page_size: 200, server_time: now, admin_api_version: 4};
  }
  if (!/^[A-Z0-9-]{20,100}$/.test(request.key || '')) throw new Error('invalid');
  if (!['create', 'save', 'assign_key', 'set_status', 'reset_device'].includes(request.operation)) throw new Error('operation');
  if (request.operation === 'create') {
    if (sheet.getLastRow() >= 20001) throw new Error('invalid');
    const count = sheet.getLastRow() - 1;
    const values = count > 0 ? sheet.getRange(2, 1, count, 9).getValues() : [];
    if (values.some(row => String(row[5]).trim().toUpperCase() === request.key)) throw new Error('duplicate');
    const fields = adminFields_(request.fields, timezone, null, request.auto_duration === true);
    adminUniqueCustomer_(sheet, fields[0], null);
    const serial = values.reduce((maximum, row) => Math.max(maximum, Number(row[0]) || 0), 0) + 1;
    const number = sheet.getLastRow() + 1;
    const row = [serial, fields[0], fields[1], fields[2], fields[3], request.key, '', fields[4], fields[5]];
    adminWriteRow_(sheet, number, row);
    SpreadsheetApp.flush();
    return adminRecord_(row, number, timezone);
  }
  let item;
  if (request.operation === 'assign_key') {
    if (!Number.isInteger(request.row) || request.row < 2 || request.row > sheet.getLastRow()) throw new Error('invalid');
    item = {number: request.row, values: sheet.getRange(request.row, 1, 1, 9).getValues()[0]};
    if (String(item.values[5] || '').trim() || String(item.values[6] || '').trim()) throw new Error('conflict');
    if (adminKeys_(sheet).has(request.key)) throw new Error('duplicate');
  } else {
    item = findRow_(sheet, request.key);
  }
  if (!item) throw new Error('missing');
  const current = adminRecord_(item.values, item.number, timezone);
  if (typeof request.revision !== 'string' || current.revision !== request.revision) throw new Error('conflict');
  if (request.operation === 'set_status') {
    if (!['Hoạt động', 'Khóa', 'Thu hồi'].includes(request.status)) throw new Error('invalid');
    sheet.getRange(item.number, 8).setValue(request.status);
    SpreadsheetApp.flush();
    item.values[7] = request.status;
    return adminRecord_(item.values, item.number, timezone);
  }
  if (request.operation === 'reset_device') {
    if (sharedTrial_(item.values[4])) throw new Error('trial_reset_unsupported');
    const binding = binding_(spreadsheet, request.product_id, hash_(request.key));
    binding.hold = Math.max(binding.lease, binding.hold);
    binding.device = ''; binding.secret = '';
    saveBinding_(binding, now);
    sheet.getRange(item.number, 7).setValue('');
    SpreadsheetApp.flush();
    return {transfer_after: Math.max(now, binding.hold)};
  }
  const fields = adminFields_(request.fields, timezone, item.values, request.auto_duration === true);
  adminUniqueCustomer_(sheet, fields[0], item.number);
  const row = item.values.slice();
  [row[1], row[2], row[3], row[4], row[7], row[8]] = fields;
  if (request.operation === 'assign_key') row[5] = request.key;
  // G and the ledger remain untouched by ordinary customer/date/status changes.
  adminWriteRow_(sheet, item.number, row);
  SpreadsheetApp.flush();
  return adminRecord_(row, item.number, timezone);
}
