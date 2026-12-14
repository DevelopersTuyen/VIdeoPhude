const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

function broker() {
  const cache = new Map();
  const properties = new Map(Object.entries({FACEBOOK_APP_ID: '123456', FACEBOOK_APP_SECRET: 'server-only-secret',
    PUBLIC_URL: 'https://script.google.com/macros/s/test-deployment/exec', BROKER_STATE_SECRET: 'signing-test-secret-that-is-only-on-the-server'}));
  const calls = [];
  let fetch = url => {
    calls.push(url);
    let body;
    if (url.includes('/me/accounts')) body = {data: [
      {id: '1', name: 'Allowed Page', access_token: 'page-token', tasks: ['CREATE_CONTENT']},
      {id: '2', name: 'Not allowed', access_token: 'other', tasks: ['ANALYZE']}]};
    else body = {access_token: 'user-token', expires_in: 5184000};
    return {getResponseCode: () => 200, getContentText: () => JSON.stringify(body)};
  };
  const context = {
    PropertiesService: {getScriptProperties: () => ({getProperty: k => properties.get(k), setProperty: (k,v) => properties.set(k,v)})},
    CacheService: {getScriptCache: () => ({get: k => cache.get(k) || null, put: (k,v) => cache.set(k,v), remove: k => cache.delete(k)})},
    LockService: {getScriptLock: () => ({tryLock: () => true, releaseLock: () => {}})},
    Utilities: {getUuid: crypto.randomUUID, Charset: {UTF_8: 'utf8'}, DigestAlgorithm: {SHA_256: 'sha256'},
      base64EncodeWebSafe: b => Buffer.from(b).toString('base64url'),
      computeDigest: (_, value) => crypto.createHash('sha256').update(value).digest(),
      computeHmacSha256Signature: (value, secret) => crypto.createHmac('sha256', secret).update(value).digest()},
    UrlFetchApp: {fetch: (...args) => fetch(...args)},
    ContentService: {MimeType: {JSON: 'json'}, createTextOutput: text => ({setMimeType: () => text})},
    HtmlService: {createHtmlOutput: text => text},
  };
  vm.createContext(context);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../Code.gs'), 'utf8'), context);
  const id = crypto.randomBytes(32).toString('base64url');
  const verifier = crypto.randomBytes(48).toString('base64url');
  const challenge = crypto.createHash('sha256').update(verifier).digest('base64url');
  const begin = () => context.brokerPost_({action: 'begin', id, challenge});
  const poll = v => context.brokerPost_({action: 'poll', id, verifier: v || verifier});
  return {context, id, verifier, challenge, cache, properties, calls, begin, poll, setFetch: value => {fetch = value;}};
}

test('signed state, proof-bound polling, no secret in authorization URL', () => {
  const b = broker();
  const start = b.begin();
  const url = new URL(start.url);
  assert.equal(url.hostname, 'www.facebook.com');
  assert.equal(url.searchParams.get('client_id'), '123456');
  assert.ok(!start.url.includes('server-only-secret'));
  assert.equal(b.poll().pending, true);
  assert.throws(() => b.poll('wrong-verifier'.padEnd(64, 'x')));
  const state = url.searchParams.get('state');
  assert.equal(b.context.brokerCallback_({state, code: 'authorized-code'}), true);
  const result = b.poll();
  assert.equal(result.pages.length, 1);
  assert.equal(result.pages[0].id, '1');
  assert.equal(result.user_token, 'user-token');
  assert.ok(!JSON.stringify(result).includes('server-only-secret'));
  assert.equal(b.poll().pages[0].access_token, 'page-token'); // Lost HTTP receipt can be read again until ACK.
  b.context.brokerPost_({action: 'ack', id: b.id, verifier: b.verifier});
  assert.throws(() => b.poll());
});

test('tampered state is rejected before requesting any Facebook token', () => {
  const b = broker();
  const state = new URL(b.begin().url).searchParams.get('state');
  assert.throws(() => b.context.brokerCallback_({state: state.slice(0, -1) + (state.endsWith('a') ? 'b' : 'a'), code: 'x'}));
  assert.equal(b.calls.length, 0);
});

test('callback replay cannot exchange an authorization code twice', () => {
  const b = broker();
  const state = new URL(b.begin().url).searchParams.get('state');
  b.context.brokerCallback_({state, code: 'x'});
  const count = b.calls.length;
  assert.throws(() => b.context.brokerCallback_({state, code: 'x'}));
  assert.equal(b.calls.length, count);
});

test('denial is returned to the same desktop and never exposes code or state in HTML', () => {
  const b = broker();
  const state = new URL(b.begin().url).searchParams.get('state');
  const html = b.context.doGet({parameter: {state, error: 'access_denied', code: 'private-code'}});
  assert.equal(b.poll().error, 'denied');
  for (const value of [state, 'private-code', 'server-only-secret']) assert.ok(!html.includes(value));
  assert.equal(b.calls.length, 0);
});

test('missing server settings, oversized requests and expired callbacks fail closed', () => {
  const b = broker();
  b.properties.delete('FACEBOOK_APP_SECRET');
  assert.throws(b.begin);
  assert.equal(JSON.parse(b.context.doPost({postData: {contents: 'x'.repeat(5000)}})).error, 'service');
  const c = broker();
  const state = new URL(c.begin().url).searchParams.get('state');
  const row = JSON.parse(c.cache.get('social:' + c.id));
  row.expires = 1;
  c.cache.set('social:' + c.id, JSON.stringify(row));
  assert.throws(() => c.context.brokerCallback_({state, code: 'x'}));
  assert.equal(c.calls.length, 0);
});

test('Meta API error bodies are never returned to the desktop', () => {
  const b = broker();
  const state = new URL(b.begin().url).searchParams.get('state');
  b.setFetch(() => ({getResponseCode: () => 400,
    getContentText: () => JSON.stringify({error: {message: 'secret-token and auth-code'}})}));
  assert.equal(b.context.brokerCallback_({state, code: 'x'}), false);
  assert.equal(b.poll().error, 'service');
  assert.ok(!JSON.stringify(b.poll()).includes('secret-token'));
});
