const fs = require('node:fs');
const {createServer} = require('./harness.cjs');
const wrapper = JSON.parse(fs.readFileSync(0,'utf8'));
const server = createServer();
server.setNow(JSON.parse(wrapper.payload).timestamp);
process.stdout.write(JSON.stringify(server.rawPost(wrapper)));
