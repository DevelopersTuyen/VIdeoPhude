const test = require('node:test');
const assert = require('node:assert/strict');
const {createServer} = require('./harness.cjs');
const fields = {customer:'Khách mới',start:'30/11/2026',end:'30/12/2026',plan:'1 tháng',status:'Hoạt động',notes:'Ghi chú'};
const list = s => s.admin({operation:'list'}).claims.data;

test('admin authentication is independent of signing keys and returns no rows to unauthenticated clients',()=>{
  const s=createServer();s.properties.delete('SIGNING_PRIVATE_KEY');
  assert.equal(list(s).records.length,1);
  const before=JSON.stringify(s.main.values);
  const bad=s.admin({operation:'list'},'d'.repeat(64));
  assert.equal(bad.response.error,'admin_unauthorized');assert.equal(bad.response.payload,undefined);
  const tampered={...s.admin({operation:'list'}).wrapper,payload:'{}'};
  assert.equal(s.rawPost(tampered).error,'admin_unauthorized');
  assert.equal(JSON.stringify(s.main.values),before);
});
test('admin rejects replay, stale timestamps and an unknown product without mutation',()=>{
  const s=createServer();const r=s.admin({operation:'list'});
  assert.equal(JSON.parse(s.rawPost(r.wrapper).payload).error,'replay');
  assert.equal(s.admin({operation:'list',timestamp:s.now-301}).response.error,'admin_clock');
  assert.equal(s.admin({operation:'list',product_id:'unknown'}).claims.error,'product');
  s.busy(true);assert.equal(s.admin({operation:'list'}).claims.error,'busy');
  assert.equal(s.writes.length,0);
});
test('create validates dates, formulas and duplicate keys before a write',()=>{
  const s=createServer();const key='VOT-'+'D'.repeat(64);
  const r=s.admin({operation:'create',key,fields});assert.equal(r.claims.ok,true);
  assert.equal(s.main.values[2][1],'Khách mới');assert.equal(s.main.values[2][6],'');
  assert.equal(s.admin({operation:'create',key,fields}).claims.error,'duplicate');
  for(const [bad,error] of [[{...fields,end:'31/02/2026'},'invalid_dates'],[{...fields,notes:'=IMPORTXML("url")'},'invalid'],[{...fields,start:'01/01/2027'},'invalid_dates']]) {
    assert.equal(s.admin({operation:'create',key:'VOT-'+'E'.repeat(64),fields:bad}).claims.error,error);
  }
  assert.equal(s.main.getLastRow(),3);
});
test('owner edits preserve activation device and ledger, even if device was assigned after listing',()=>{
  const s=createServer();const row=list(s).records[0];const lease=s.post().claims;
  const before=JSON.stringify(s.bindings.values);
  const r=s.admin({operation:'save',key:s.key,revision:row.revision,fields});
  assert.equal(r.claims.ok,true);assert.equal(s.main.values[1][6],'a'.repeat(64));
  assert.equal(JSON.stringify(s.bindings.values),before);
  assert.equal(s.post('validate').claims.status,'active');assert.ok(lease.exp>s.now);
});
test('revision conflicts and row reordering cannot overwrite another customer',()=>{
  const s=createServer();const row=list(s).records[0];s.main.values[1][1]='Edited in Sheets';
  assert.equal(s.admin({operation:'save',key:s.key,revision:row.revision,fields}).claims.error,'conflict');
  assert.equal(s.main.values[1][1],'Edited in Sheets');
  const latest=list(s).records[0];
  s.main.values.splice(1,0,[2,'Another','01/11/2026','31/12/2026','1 tháng','VOT-'+'F'.repeat(64),'','Hoạt động','']);
  assert.equal(s.admin({operation:'save',key:s.key,revision:latest.revision,fields}).claims.ok,true);
  assert.equal(s.main.values[1][1],'Another');assert.equal(s.main.values[2][1],fields.customer);
});
test('status-only changes can lock an incomplete row without changing dates or device',()=>{
  const s=createServer();s.post();s.main.values[1][2]='';const row=list(s).records[0];
  const before=s.main.values[1].slice();
  assert.equal(s.admin({operation:'set_status',key:s.key,revision:row.revision,status:'Khóa'}).claims.ok,true);
  before[7]='Khóa';assert.deepEqual(s.main.values[1],before);
  assert.equal(s.post('validate').claims.status,'blocked');
});
test('admin device reset respects the outstanding offline lease',()=>{
  const s=createServer();const lease=s.post().claims;const row=list(s).records[0];
  const r=s.admin({operation:'reset_device',key:s.key,revision:row.revision});
  assert.equal(r.claims.data.transfer_after,lease.exp);assert.equal(s.main.values[1][6],'');
  assert.equal(s.post('activate','b'.repeat(64),'2'.repeat(64)).claims.status,'transfer_pending');
});
test('listing filters accent-insensitively and paginates without returning the hidden ledger',()=>{
  const s=createServer();
  for(let i=0;i<205;i++)s.main.values.push([i+2,'Khách hàng '+i,'01/11/2026','31/12/2026','1 tháng','VOT-'+String(i).padStart(64,'0'),'','Hoạt động','']);
  const first=s.admin({operation:'list',query:'khach hang'}).claims.data;
  assert.equal(first.total,205);assert.equal(first.records.length,200);
  assert.equal(s.admin({operation:'list',query:'khach hang',offset:200}).claims.data.records.length,5);
  assert.ok(first.records.every(row=>!('secret' in row)));
  s.main.values[1][7]='active';
  assert.equal(s.admin({operation:'list',status:'Hoạt động'}).claims.data.total,206);
});

test('random key generation retries collisions and does not write a row until saving',()=>{
  const s=createServer();
  const parts=[s.key.slice(4,36),s.key.slice(36),'E'.repeat(32),'F'.repeat(32)];
  s.setUuidSource(()=>parts.shift());
  const r=s.admin({operation:'generate_key'});
  assert.equal(r.claims.data.key,'VOT-'+'E'.repeat(32)+'F'.repeat(32));
  assert.equal(s.writes.length,0);
  s.setUuidSource(()=>s.key.slice(4,36));
  // A constant generator still cannot return an existing key.
  s.main.values.push([2,'Existing','','','', 'VOT-'+s.key.slice(4,36).repeat(2),'','','']);
  assert.equal(s.admin({operation:'generate_key'}).claims.error,'duplicate');
});

test('a key taken after generation cannot be assigned twice when saving',()=>{
  const s=createServer();const key=s.admin({operation:'generate_key'}).claims.data.key;
  assert.equal(s.admin({operation:'create',key,fields,auto_duration:true}).claims.ok,true);
  const before=JSON.stringify(s.main.values);
  assert.equal(s.admin({operation:'create',key,fields}).claims.error,'duplicate');
  assert.equal(JSON.stringify(s.main.values),before);
});

test('a customer without a key can receive one with calculated inclusive days',()=>{
  const s=createServer();s.main.values[1][5]='';const record=list(s).records[0];
  const key=s.admin({operation:'generate_key'}).claims.data.key;
  const r=s.admin({operation:'assign_key',key,row:record.row,revision:record.revision,fields:{...fields,plan:'wrong duration'},auto_duration:true});
  assert.equal(r.claims.ok,true);assert.equal(r.claims.data.plan,'31 ngày');
  assert.equal(s.main.getLastRow(),2);assert.equal(s.main.values[1][5],key);
  assert.equal(s.main.values[1][6],'');
  assert.equal(s.admin({operation:'assign_key',key,row:record.row,revision:record.revision,fields}).claims.error,'conflict');
});

test('assigning missing keys cannot rotate an issued key or overwrite a moved row',()=>{
  const s=createServer();const record=list(s).records[0];const key='VOT-'+'A'.repeat(64);
  assert.equal(s.admin({operation:'assign_key',key,row:record.row,revision:record.revision,fields}).claims.error,'conflict');
  assert.equal(s.main.values[1][5],s.key);
  s.main.values[1][5]='';const blank=list(s).records[0];
  s.main.values.splice(1,0,[2,'Different customer','','','','','','','']);
  assert.equal(s.admin({operation:'assign_key',key,row:blank.row,revision:blank.revision,fields}).claims.error,'conflict');
  assert.equal(s.main.values[1][1],'Different customer');assert.equal(s.main.values[1][5],'');
});

test('duration handles leap days, lifetime and preserved native Sheet date times',()=>{
  const s=createServer();let record=list(s).records[0];
  const save=updates=>s.admin({operation:'save',key:s.key,revision:record.revision,fields:{...fields,...updates},auto_duration:true});
  let result=save({start:'28/02/2028',end:'29/02/2028'});assert.equal(result.claims.data.plan,'2 ngày');
  record=result.claims.data;
  result=save({start:'29/02/2028',end:'29/02/2028'});assert.equal(result.claims.data.plan,'1 ngày');
  record=result.claims.data;
  result=save({start:'29/02/2028',end:'',plan:'Vĩnh viễn'});assert.equal(result.claims.data.plan,'Vĩnh viễn');
  s.main.values[1][2]=s.date('2026-11-30T08:30:00+07:00');
  s.main.values[1][3]=s.date('2026-12-30T16:45:00+07:00');
  record=list(s).records[0];const start=s.main.values[1][2];const end=s.main.values[1][3];
  result=save({start:record.start,end:record.end});assert.equal(result.claims.data.plan,'31 ngày');
  assert.equal(s.main.values[1][2],start);assert.equal(s.main.values[1][3],end);
});

test('customer names are free text and only normalized duplicate names are rejected',()=>{
  const s=createServer();
  const key='VOT-'+'D'.repeat(64);
  const name='@ Nguyễn  A + 😀 - thử nghiệm';
  const first=s.admin({operation:'create',key,fields:{...fields,customer:name}});
  assert.equal(first.claims.ok,true);assert.equal(first.claims.data.customer,name);
  assert.equal(s.main.values[2][1],name);
  const before=JSON.stringify(s.main.values);
  assert.equal(s.admin({operation:'create',key:'VOT-'+'E'.repeat(64),fields:{...fields,customer:'  @ NGUYỄN A + 😀 - THỬ NGHIỆM  '}}).claims.error,'duplicate_customer');
  assert.equal(JSON.stringify(s.main.values),before);
  const own=s.admin({operation:'save',key,revision:first.claims.data.revision,fields:{...fields,customer:name}});
  assert.equal(own.claims.ok,true);
  const other=list(s).records.find(row=>row.key===s.key);
  assert.equal(s.admin({operation:'save',key:s.key,revision:other.revision,fields:{...fields,customer:name}}).claims.error,'duplicate_customer');
});

test('formula-looking and long customer labels are stored literally, without format rejection',()=>{
  const s=createServer();
  const name='=IMPORTXML("example")';
  const result=s.admin({operation:'create',key:'VOT-'+'D'.repeat(64),fields:{...fields,customer:name}});
  assert.equal(result.claims.data.customer,name);assert.equal(s.main.values[2][1],name);
  assert.ok(s.writes.some(w=>w.type==='richtext' && w.value===name));
  assert.ok(!s.writes.some(w=>w.col===2 && w.type!=='richtext' && String(w.value||'').startsWith('=')));
  const long='Nhóm khách hàng 😀 '.repeat(30);
  assert.equal(s.admin({operation:'create',key:'VOT-'+'E'.repeat(64),fields:{...fields,customer:long}}).claims.ok,true);
});

test('missing status produces its own error and current API exposes its editing capability',()=>{
  const s=createServer();assert.equal(list(s).admin_api_version,4);
  const result=s.admin({operation:'create',key:'VOT-'+'D'.repeat(64),fields:{...fields,status:''}});
  assert.equal(result.claims.error,'invalid_status');assert.equal(s.main.getLastRow(),2);
  assert.equal(s.admin({operation:'create',key:'VOT-'+'D'.repeat(64),fields:{...fields,customer:''}}).claims.ok,true);
  assert.equal(s.admin({operation:'create',key:'VOT-'+'E'.repeat(64),fields:{...fields,customer:''}}).claims.error,'duplicate_customer');
});
