const test=require('node:test');
const assert=require('node:assert/strict');
const {createServer}=require('./harness.cjs');

test('activation preserves administrator-owned dates, plan and status',()=>{
  const s=createServer();const row=s.main.values[1];const owned=[row[2],row[3],row[4],row[7]];
  const r=s.post();assert.equal(r.claims.status,'active');assert.equal(row[6],'a'.repeat(64));
  assert.deepEqual([row[2],row[3],row[4],row[7]],owned);
  assert.ok(!s.writes.some(w=>w.sheet==='Customers'&&[3,4,5,8].includes(w.col)));
  assert.equal(r.claims.exp-r.claims.iat,72*3600);
  assert.equal(s.post('validate').claims.status,'active');
});
test('second device and a replaced device proof cannot obtain a lease',()=>{
  const s=createServer();s.post();
  assert.equal(s.post('activate','b'.repeat(64),'2'.repeat(64)).claims.status,'device_mismatch');
  assert.equal(s.post('validate','a'.repeat(64),'2'.repeat(64)).claims.status,'device_mismatch');
  assert.equal(s.post('activate').claims.status,'active');
});
test('manual expiry, renewal, lock and revocation are authoritative without changing application',()=>{
  const s=createServer();s.post();const row=s.main.values[1];
  row[3]='01/11/2026';assert.equal(s.post('validate').claims.status,'expired');
  row[3]='31/12/2027';assert.equal(s.post('validate').claims.status,'active');
  row[7]='Khóa';assert.equal(s.post('validate').claims.status,'blocked');
  row[7]='Thu hồi';assert.equal(s.post('validate').claims.status,'revoked');
  row[7]='Hoạt động';assert.equal(s.post('validate').claims.status,'active');
});
test('inclusive ending date limits grace; future starts and incomplete data fail closed',()=>{
  const s=createServer();const row=s.main.values[1];row[3]='30/11/2026';
  assert.equal(s.post().claims.exp,Date.parse('2026-11-30T23:59:59+07:00')/1000);
  row[2]='01/12/2026';assert.equal(s.post().claims.status,'incomplete');
  row[3]='31/12/2026';assert.equal(s.post().claims.status,'not_started');
  row[2]='bad date';assert.equal(s.post().claims.status,'incomplete');
});
test('lifetime requires explicit plan and an invalid filled ending date is never unlimited',()=>{
  const s=createServer();const row=s.main.values[1];row[3]='';
  assert.equal(s.post().claims.status,'incomplete');
  row[4]='Vĩnh viễn';const r=s.post();assert.equal(r.claims.status,'active');assert.equal(r.claims.license_exp,null);
  row[3]='invalid';assert.equal(s.post().claims.status,'incomplete');
});
test('device transfer waits for the maximum offline lease already issued',()=>{
  const s=createServer();const lease=s.post().claims;
  const release=s.post('deactivate');assert.equal(release.claims.status,'deactivated');
  assert.equal(release.claims.transfer_after,lease.exp);
  assert.equal(s.post('activate','b'.repeat(64),'2'.repeat(64)).claims.status,'transfer_pending');
  s.setNow(lease.exp+1);const next=s.post('activate','b'.repeat(64),'2'.repeat(64));
  assert.equal(next.claims.status,'active');assert.ok(next.claims.iat>lease.exp);
});
test('clearing the device cell cannot bypass an outstanding offline lease',()=>{
  const s=createServer();const lease=s.post().claims;s.main.values[1][6]='';
  assert.equal(s.post('activate','b'.repeat(64),'2'.repeat(64)).claims.status,'transfer_pending');
  s.setNow(lease.exp+1);assert.equal(s.post('activate','b'.repeat(64),'2'.repeat(64)).claims.status,'active');
});
test('duplicate keys and another product cannot borrow a grant',()=>{
  const s=createServer();s.post();s.main.values.push([...s.main.values[1]]);
  assert.equal(s.post().claims.status,'invalid_key');
  assert.equal(s.post('activate','a'.repeat(64),'1'.repeat(64),'other-product').claims.status,'invalid_key');
  assert.equal(s.post('activate','a'.repeat(64),'1'.repeat(64),'unknown-product').claims.status,'wrong_product');
});
test('a busy script lock prevents binding changes',()=>{
  const s=createServer();s.busy(true);assert.equal(s.post().response.error,'server_busy');
  assert.equal(s.main.values[1][6],'');assert.equal(s.bindings.getLastRow(),1);
});
