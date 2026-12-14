const test = require('node:test');
const assert = require('node:assert/strict');
const {createServer} = require('./harness.cjs');

function trial() {
  const server = createServer();
  server.main.values[1][4] = 'Dùng thử chung · 31 ngày';
  return server;
}
const device = index => index.toString(16).padStart(64, '0');
const secret = index => (index + 256).toString(16).padStart(64, '0');
const fields = {customer:'Dùng thử tháng 12',start:'30/11/2026',end:'07/12/2026',plan:'8 ngày',status:'Hoạt động',notes:'',shared_trial:true};

test('one shared trial key grants independent signed leases to more than thirty devices', () => {
  const s = trial(); const before = JSON.stringify(s.main.values);
  for (let i=1; i<=45; i++) {
    const grant = s.post('activate', device(i), secret(i));
    assert.equal(grant.claims.status, 'active');
    assert.equal(grant.claims.sub, device(i));
    assert.equal(s.post('validate',device(i),secret(i)).claims.status,'active');
    assert.ok(grant.claims.exp <= grant.claims.license_exp);
  }
  assert.equal(s.trials.values.length,46);
  assert.equal(new Set(s.trials.values.slice(1).map(row=>row[2])).size,45);
  assert.equal(JSON.stringify(s.main.values),before); // no ownership/date/status rewrites
});

test('every machine shares the fixed expiry, including leases issued just before it', () => {
  const s=trial();s.main.values[1][3]='30/11/2026';
  const a=s.post('activate',device(1),secret(1)).claims;
  s.setNow(a.license_exp-1);
  const b=s.post('activate',device(2),secret(2)).claims;
  assert.equal(a.exp,a.license_exp);assert.equal(b.exp,a.license_exp);
  assert.equal(b.exp-b.iat,1);
  s.setNow(a.license_exp);
  assert.equal(s.post('validate',device(1),secret(1)).claims.status,'expired');
  assert.equal(s.post('activate',device(3),secret(3)).claims.status,'expired');
});

test('renewal and status changes apply to all devices without replacing the key', () => {
  const s=trial();
  for(let i=1;i<=2;i++)assert.equal(s.post('activate',device(i),secret(i)).claims.status,'active');
  for(const [status,expected] of [['Khóa','blocked'],['Thu hồi','revoked'],['','inactive']]) {
    s.main.values[1][7]=status;
    for(let i=1;i<=2;i++)assert.equal(s.post('validate',device(i),secret(i)).claims.status,expected);
  }
  s.main.values[1][7]='Hoạt động';s.main.values[1][3]='30/11/2026';
  const old=s.post('validate',device(1),secret(1)).claims;
  s.main.values[1][3]='31/12/2026';
  assert.ok(s.post('validate',device(1),secret(1)).claims.exp>old.exp);
  assert.equal(s.post('validate',device(2),secret(2)).claims.status,'active');
});

test('shared trial requires valid finite dates and never grants before its start', () => {
  const s=trial();
  s.main.values[1][3]='';assert.equal(s.post().claims.status,'incomplete');
  s.main.values[1][3]='invalid';assert.equal(s.post().claims.status,'incomplete');
  s.main.values[1][3]='31/12/2026';s.main.values[1][2]='01/12/2026';
  assert.equal(s.post().claims.status,'not_started');
  assert.equal(s.main.values[1][6],'');
  assert.equal(s.trials.values.length,1);
});

test('proof and deactivation are per device and cannot release another trial participant', () => {
  const s=trial();
  const a=s.post('activate',device(1),secret(1)).claims;
  s.post('activate',device(2),secret(2));
  assert.equal(s.post('validate',device(1),secret(2)).claims.status,'device_mismatch');
  assert.equal(s.post('deactivate',device(1),secret(2)).claims.status,'device_mismatch');
  assert.equal(s.post('deactivate',device(1),secret(1)).claims.status,'deactivated');
  assert.equal(s.post('validate',device(2),secret(2)).claims.status,'active');
  assert.equal(s.post('activate',device(1),secret(1)).claims.status,'transfer_pending');
  s.setNow(a.exp+1);
  assert.equal(s.post('activate',device(1),secret(3)).claims.status,'active');
});

test('client cannot opt a paid key into shared mode', () => {
  const s=createServer();s.post();
  const request={...s.post().request,device_id:device(2),device_secret:secret(2),shared_trial:true};
  const response=s.rawPost(request);
  assert.equal(JSON.parse(Buffer.from(response.token.split('.')[1],'base64url')).status,'device_mismatch');
  s.main.values[1][4]='Dùng thử'; // not the explicit shared-trial plan
  assert.equal(s.post('activate',device(3),secret(3)).claims.status,'device_mismatch');
  assert.equal(s.trials,undefined);
});

test('duplicate keys and wrong products still fail closed for a shared key', () => {
  const s=trial();
  assert.equal(s.post('activate',device(1),secret(1),'other-product').claims.status,'invalid_key');
  s.main.values.push([...s.main.values[1]]);
  assert.equal(s.post().claims.status,'invalid_key');
  assert.equal(s.trials,undefined);
});

test('manual conversion back to paid must wait for outstanding trial leases', () => {
  const s=trial();const grant=s.post('activate',device(1),secret(1)).claims;
  s.post('activate',device(2),secret(2));s.main.values[1][4]='1 tháng';
  assert.equal(s.post('activate',device(3),secret(3)).claims.status,'transfer_pending');
  s.setNow(grant.exp+1);
  assert.equal(s.post('activate',device(3),secret(3)).claims.status,'active');
  assert.equal(s.post('activate',device(4),secret(4)).claims.status,'device_mismatch');
});

test('admin creates the explicit shared type and requires an end date', () => {
  const s=createServer();const key='VOT-'+ 'A'.repeat(64);
  const created=s.admin({operation:'create',key,fields,auto_duration:true}).claims;
  assert.equal(created.ok,true);assert.equal(created.data.shared_trial,true);
  assert.equal(created.data.plan,'Dùng thử chung · 8 ngày');
  assert.equal(s.admin({operation:'list'}).claims.data.admin_api_version,4);
  const bad=s.admin({operation:'create',key:'VOT-'+ 'B'.repeat(64),fields:{...fields,end:'',plan:'Vĩnh viễn'}}).claims;
  assert.equal(bad.error,'invalid_dates');
});

test('older admin clients preserve shared type when editing its dates', () => {
  const s=trial();const row=s.admin({operation:'list'}).claims.data.records[0];
  const oldFields={...fields,customer:row.customer};delete oldFields.shared_trial;
  const result=s.admin({operation:'save',key:s.key,revision:row.revision,fields:oldFields,auto_duration:true}).claims;
  assert.equal(result.ok,true);assert.equal(result.data.shared_trial,true);
  assert.match(result.data.plan,/^Dùng thử chung/);
});

test('issued key type is immutable and shared device reset is rejected without writes', () => {
  for(const shared of [false,true]) {
    const s=shared?trial():createServer();const row=s.admin({operation:'list'}).claims.data.records[0];
    const before=JSON.stringify(s.main.values);
    const result=s.admin({operation:'save',key:s.key,revision:row.revision,fields:{...fields,shared_trial:!shared},auto_duration:true}).claims;
    assert.equal(result.error,'license_type_immutable');assert.equal(JSON.stringify(s.main.values),before);
    if(shared)assert.equal(s.admin({operation:'reset_device',key:s.key,revision:row.revision}).claims.error,'trial_reset_unsupported');
  }
});

test('mode cannot be smuggled through plan text and shared requests still respect the script lock', () => {
  const s=createServer();const row=s.admin({operation:'list'}).claims.data.records[0];
  assert.equal(s.admin({operation:'save',key:s.key,revision:row.revision,fields:{...fields,shared_trial:false,plan:'Dùng thử chung'}}).claims.error,'license_type_immutable');
  s.main.values[1][4]='Shared trial';s.busy(true);
  assert.equal(s.post().response.error,'server_busy');assert.equal(s.trials,undefined);
});
