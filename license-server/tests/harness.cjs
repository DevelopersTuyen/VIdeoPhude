const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function createServer() {
  const pair = crypto.generateKeyPairSync('rsa', {modulusLength: 2048});
  const privateKey = pair.privateKey.export({type:'pkcs8',format:'pem'});
  const publicKey = pair.publicKey.export({type:'spki',format:'pem'});
  const key = 'VOT-' + '1234567890ABCDEF'.repeat(4);
  let now = Date.parse('2026-11-30T10:00:00Z');
  let held = false, busy = false;
  const writes = [];
  class Sheet {
    constructor(id,name,values=[]) { this.id=id; this.name=name; this.values=values; }
    getSheetId() { return this.id; }
    getLastRow() { return this.values.length; }
    hideSheet() {}
    getRange(row,col,rows=1,cols=1) {
      const sheet=this;
      return {
        getValues:()=>Array.from({length:rows},(_,r)=>Array.from({length:cols},(_,c)=>sheet.values[row+r-1]?.[col+c-1]??'')),
        getValue:()=>sheet.values[row-1]?.[col-1]??'',
        setValue(value) { this.setValues([[value]]); },
        setRichTextValue(value) {
          if (!sheet.values[row-1]) sheet.values[row-1]=[];
          sheet.values[row-1][col-1]=value.getText();
          writes.push({sheet:sheet.name,row,col,type:'richtext',value:value.getText()});
        },
        setValues(values) {
          if (!held && ['_LicenseBindings', '_TrialBindings'].includes(sheet.name)) throw new Error('Binding write without script lock');
          values.forEach((items,r)=>items.forEach((v,c)=>{
            if (!sheet.values[row+r-1]) sheet.values[row+r-1]=[];
            sheet.values[row+r-1][col+c-1]=v;
            writes.push({sheet:sheet.name,row:row+r,col:col+c,value:v});
          }));
        },
      };
    }
  }
  const header=['STT','Tên Khách Hàng','Ngày kích hoạt','Ngày kết thúc','Thời gian','Key','Thiết bị','Tình trạng','Ghi chú'];
  const main=new Sheet(0,'Customers',[header,[1,'Test customer','01/11/2026','31/12/2026','1 tháng',key,'','Hoạt động','']]);
  const other=new Sheet(1,'Other product',[header]);
  const bindings=new Sheet(2,'_LicenseBindings',[['Product','LicenseHash','Device','SecretHash','LeaseUntil','HoldUntil','UpdatedAt']]);
  const sheets=[main,other,bindings];
  const spreadsheet={getSheets:()=>sheets,getSheetByName:name=>sheets.find(s=>s.name===name),
    insertSheet:name=>{const sheet=new Sheet(sheets.length,name);sheets.push(sheet);return sheet;},
    getSpreadsheetTimeZone:()=> 'Asia/Ho_Chi_Minh'};
  const properties=new Map(Object.entries({SPREADSHEET_ID:'unit-test-sheet',PRODUCT_SHEETS:'{"video-o-t":0,"other-product":1}',OFFLINE_HOURS:'72',SIGNING_KEY_ID:'test-v1',SIGNING_PRIVATE_KEY:privateKey,ADMIN_SECRET:'c'.repeat(64)}));
  const cached=new Map();
  const signedBytes=buffer=>Array.from(buffer,b=>b>127?b-256:b);
  const lock={tryLock:()=>{if(busy||held)return false;held=true;return true;},hasLock:()=>held,releaseLock:()=>{held=false;}};
  class ClockDate extends Date { static now() { return now; } }
  const context={Date:ClockDate,console,
    PropertiesService:{getScriptProperties:()=>({getProperty:key=>properties.get(key)||null})},
    LockService:{getScriptLock:()=>lock},
    CacheService:{getScriptCache:()=>({
      get:key=>{const item=cached.get(key);return item&&item.until>now?item.value:null;},
      put:(key,value,seconds)=>cached.set(key,{value,until:now+seconds*1000}),
    })},
    ContentService:{MimeType:{JSON:'json'},createTextOutput:content=>({content,setMimeType(){return this;}})},
    SpreadsheetApp:{openById:()=>spreadsheet,flush:()=>{},newRichTextValue:()=>({text:'',setText(value){this.text=value;return this;},build(){const text=this.text;return {getText:()=>text};}})},
    Utilities:{Charset:{UTF_8:'utf8'},DigestAlgorithm:{SHA_256:'sha256'},
      computeDigest:(_alg,value)=>signedBytes(crypto.createHash('sha256').update(value).digest()),
      computeRsaSha256Signature:(value,pem)=>signedBytes(crypto.sign('RSA-SHA256',Buffer.from(value),pem)),
      computeHmacSha256Signature:(value,secret)=>signedBytes(crypto.createHmac('sha256',secret).update(value).digest()),
      base64EncodeWebSafe:value=>(typeof value==='string'?Buffer.from(value):Buffer.from(value.map(b=>(b+256)%256))).toString('base64url'),
      formatDate:(date,_tz,format)=>{const iso=new Date(date.getTime()+7*3600000).toISOString();return format==='yyyy-MM-dd'?iso.slice(0,10):iso.slice(11,19).replace(/:/g,'');},
      getUuid:()=>crypto.randomUUID(),
    },
  };
  vm.createContext(context);
  vm.runInContext(fs.readFileSync(path.join(__dirname,'../Code.gs'),'utf8'),context);
  function post(action='activate',device='a'.repeat(64),secret='1'.repeat(64),product='video-o-t',license=key) {
    const request={version:1,action,product_id:product,license_key:license,device_id:device,device_secret:secret,nonce:crypto.randomBytes(24).toString('base64url')};
    const response=JSON.parse(context.doPost({postData:{contents:JSON.stringify(request)}}).content);
    if (!response.token) return {request,response};
    const parts=response.token.split('.');
    if (!crypto.verify('RSA-SHA256',Buffer.from(parts[0]+'.'+parts[1]),pair.publicKey,Buffer.from(parts[2],'base64url'))) throw new Error('Invalid signature');
    return {request,response,claims:JSON.parse(Buffer.from(parts[1],'base64url'))};
  }
  const rawPost=wrapper=>JSON.parse(context.doPost({postData:{contents:JSON.stringify(wrapper)}}).content);
  function admin(params,secret=properties.get('ADMIN_SECRET')) {
    const request={version:1,product_id:'video-o-t',timestamp:Math.floor(now/1000),nonce:crypto.randomBytes(24).toString('hex'),...params};
    const payload=JSON.stringify(request);
    const wrapper={action:'admin',payload,signature:crypto.createHmac('sha256',secret).update(payload).digest('hex')};
    const response=rawPost(wrapper);
    let claims;
    if(response.payload) {
      const assertSignature=crypto.createHmac('sha256',secret).update(response.payload).digest('hex');
      if(response.signature!==assertSignature)throw new Error('Invalid admin response signature');
      claims=JSON.parse(response.payload);
    }
    return {request,wrapper,response,claims};
  }
  return {post,rawPost,admin,key,publicKey,main,other,bindings,writes,properties,
    get trials(){return sheets.find(sheet=>sheet.name==='_TrialBindings');},
    setUuidSource: fn => {context.Utilities.getUuid=fn;}, date: value => new ClockDate(value),
    get now(){return Math.floor(now/1000);},setNow:seconds=>{now=seconds*1000;},busy:value=>{busy=value;}};
}
module.exports={createServer};
