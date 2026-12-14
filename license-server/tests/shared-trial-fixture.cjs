const {createServer}=require('./harness.cjs');
const server=createServer();
server.main.values[1][4]='Dùng thử chung';
server.main.values[1][3]='30/11/2026';
const grants=[server.post(),server.post('activate','b'.repeat(64),'2'.repeat(64))];
console.log(JSON.stringify({public_key:server.publicKey,now:server.now,grants}));
