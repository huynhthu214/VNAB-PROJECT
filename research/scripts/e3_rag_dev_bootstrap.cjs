// Isolated dev-only HTTP frontend reusing the existing production controller.
const { AsyncLocalStorage } = require("node:async_hooks");
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const { createRequire } = require("node:module");
const { MODEL, meter } = require("./e3_cohere_meter.cjs");

const root = path.resolve(__dirname, "../..");
const backend = createRequire(path.join(root, "backend/package.json"));
const scope = new AsyncLocalStorage();
const env = process.env;
const db = new URL(env.DATABASE_URL);
if (db.hostname !== "127.0.0.1" || db.port !== "55432" || db.pathname !== "/vnab_e3" ||
    db.username !== "e3_runner" || env.DEBUG_PROMPT_LOG !== "0" || !env.COHERE_API_KEY ||
    !env.E3_FREE_QUOTA_REFERENCE || env.E3_PROVIDER_APPROVAL !== "cohere-dev-free-only") {
  throw new Error("Verified free provider approval and the verified clone role are required");
}

const localRoot = path.join(root, "research/data");
const log = path.resolve(env.E3_PROVIDER_METER_LOG || "");
const relative = path.relative(localRoot, log);
if (!relative || relative.startsWith("..") || path.isAbsolute(relative)) {
  throw new Error("Provider meter must be in a fresh ignored research/data directory");
}
const frozen = path.join(root, "research/handoff/v1.0/qa_dev.jsonl");
const devBytes = fs.readFileSync(frozen);
const checksum = crypto.createHash("sha256").update(devBytes).digest("hex");
const config = JSON.parse(fs.readFileSync(env.E3_DEV_CONFIG, "utf8"));
if (config.status !== "dev_only_unlocked" || config.qa_dev_sha256 !== checksum || config.provider !== "cohere" ||
    config.provider_approval_reference !== env.E3_FREE_QUOTA_REFERENCE || config.quota?.budget_usd !== 0 ||
    config.quota?.total_outbound_attempt_cap !== Number(env.E3_COHERE_ATTEMPT_CAP) ||
    config.quota?.free_remaining_before_run !== Number(env.E3_COHERE_FREE_REMAINING) || env.NORMALIZE_VN !== "true" ||
    !(env.LOOKUP_NORMALIZE || "").split(",").includes("modular_rag")) {
  throw new Error("Frozen dev or agreed normalization settings mismatch");
}
const allowed = new Set(devBytes.toString("utf8").trimEnd().split(/\r?\n/).map(line => JSON.parse(line).question));
const meterFd = fs.openSync(log, "wx");
const originalFetch = globalThis.fetch.bind(globalThis);
const guard = meter({limit:Number(env.E3_COHERE_ATTEMPT_CAP), remaining:Number(env.E3_COHERE_FREE_REMAINING),
  fetch:originalFetch, append:entry=>fs.writeSync(meterFd, JSON.stringify(entry)+"\n")});

const {V2Client} = backend("cohere-ai/api/resources/v2/client/Client");
const chat = V2Client.prototype.chat;
V2Client.prototype.chat = function(request, options) {
  if (request.model !== MODEL) throw new Error("Unexpected Cohere model");
  this._options.fetch = (input, opts) => guard.countedFetch(scope.getStore(), input, opts);
  return chat.call(this, request, {...options, maxRetries:0, timeoutInSeconds:45});
};
globalThis.fetch = () => { throw new Error("Unmetered outbound fetch disabled"); };

const axios = backend("axios");
const axiosClient = axios.default || axios;
axiosClient.interceptors.request.use(cfg => {
  if (cfg.url !== "http://localhost:8001/embed" || cfg.method?.toLowerCase() !== "post" ||
      !allowed.has(cfg.data?.text) || Object.keys(cfg.data).length !== 1) {
    throw new Error("Only exact dev text may reach the local embedding adapter");
  }
  return {...cfg, url:"http://127.0.0.1:8001/embed", proxy:false, maxRedirects:0};
});

const pool = backend("./src/config/db.js");
const qa = backend("./src/controllers/qa.controller.js");
const health = backend("./src/controllers/health.controller.js");
const app = backend("express")();
app.use(backend("express").json({limit:"16kb"}));
app.get("/api/v1/health", health.check);
app.get("/api/v1/e3-budget", (_req, res) => res.json(guard.state()));
app.post("/api/v1/qa/ask", (req, res, next) => {
  const b = req.body || {};
  if (Object.keys(b).sort().join() !== "llm_provider,model,question" || b.llm_provider !== "cohere" ||
      !allowed.has(b.question) || !["naive_rag","modular_rag"].includes(b.model)) {
    return res.status(403).json({success:false,error_code:"DEV_ONLY"});
  }
  if (guard.state().halted || guard.state().used >= guard.state().limit) {
    return res.status(429).json({success:false,error_code:"E3_PROVIDER_BUDGET"});
  }
  scope.run({method:b.model, attempts:0}, () => qa.ask(req,res).catch(next));
});

Promise.all([
  pool.query("SELECT current_database() AS db, current_user AS role, has_table_privilege(current_user, 'qa_logs', 'INSERT') AS logs, has_table_privilege(current_user, 'unit_mapping', 'INSERT,UPDATE,DELETE') AS mapping"),
  originalFetch("http://127.0.0.1:8001/health", {redirect:"error", signal:AbortSignal.timeout(4000)})
    .then(reply => reply.json()),
]).then(([{rows:[r]}, embedding]) => {
    if (r.db !== "vnab_e3" || r.role !== "e3_runner" || !r.logs || r.mapping) {
      throw new Error("Clone role verification failed");
    }
    if (embedding.model !== "BAAI/bge-m3" || embedding.revision !== config.embedding_revision ||
        embedding.mode !== config.embedding_mode ||
        (config.embedding_mode === "colab_precomputed_cache" &&
         (!config.embedding_manifest_sha256 || embedding.manifest_sha256 !== config.embedding_manifest_sha256))) {
      throw new Error("Loopback adapter differs from the verified embedding configuration");
    }
    app.listen(3102, "127.0.0.1", () => console.log("E3 dev-only backend ready on loopback port 3102"));
  })
  .catch(() => { console.error("E3 clone or verified embedding preflight failed"); process.exitCode=1; pool.end(); });
