const {createServer}=require('./harness.cjs');
const server=createServer();
const grant=server.post();
console.log(JSON.stringify({public_key:server.publicKey,now:server.now,...grant}));
