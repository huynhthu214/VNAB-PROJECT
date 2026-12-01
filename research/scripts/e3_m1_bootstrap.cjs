// Start the existing backend on loopback with outbound HTTP disabled for M1.
const net = require("node:net");
const http = require("node:http");
const https = require("node:https");
const path = require("node:path");

const db = new URL(process.env.DATABASE_URL);
if (db.hostname !== "127.0.0.1" || db.port !== "55432" ||
    db.pathname !== "/vnab_e3" || db.username !== "e3_runner" ||
    process.env.PORT !== "3101" || process.env.DEBUG_PROMPT_LOG !== "0") {
  throw new Error("Expected the isolated E3 runtime");
}
const listen = net.Server.prototype.listen;
net.Server.prototype.listen = function (port, ready) {
  if (String(port) !== "3101") throw new Error("Unexpected E3 port");
  return listen.call(this, Number(port), "127.0.0.1", ready);
};
const denied = () => { throw new Error("Outbound HTTP is disabled for this M1 run"); };
globalThis.fetch = denied;
http.request = http.get = https.request = https.get = denied;
require(path.resolve(__dirname, "../../backend/src/index.js"));
