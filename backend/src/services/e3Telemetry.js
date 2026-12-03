"use strict";
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const repo = fs.realpathSync(path.resolve(__dirname, "../../.."));
const cfgPath = process.env.E3_TELEMETRY_CONFIG;
let config = null,
  fd = null,
  attempts = 0,
  reserved = 0,
  active = null,
  poisoned = false;
const starts = [];
const epoch = process.hrtime.bigint();
const elapsed = () => Number((process.hrtime.bigint() - epoch) / 1000000n);
const quotaKeys = [
  "billing_tier",
  "quota_rpm",
  "quota_tpm",
  "quota_rpd_remaining",
  "reserve_input_tokens_per_attempt",
  "max_attempts",
];
function quotaFields(c) {
  return Object.fromEntries(quotaKeys.map((k) => [k, c[k]]));
}
function posInt(v) {
  return Number.isSafeInteger(v) && v > 0;
}
function fail(message) {
  throw new Error("E3 telemetry: " + message);
}
function outside(p, exists) {
  if (typeof p !== "string" || !path.isAbsolute(p))
    fail("absolute private path required");
  const resolved = exists
    ? fs.realpathSync(p)
    : path.join(fs.realpathSync(path.dirname(p)), path.basename(p));
  const rel = path.relative(repo, resolved);
  if (
    !rel ||
    (!rel.startsWith(".." + path.sep) && rel !== ".." && !path.isAbsolute(rel))
  )
    fail("path inside repository");
  return resolved;
}
function append(event) {
  try {
    const line = Buffer.from(
      JSON.stringify({ utc: new Date().toISOString(), ...event }) + "\n",
      "utf8",
    );
    let offset = 0;
    while (offset < line.length) {
      const n = fs.writeSync(fd, line, offset, line.length - offset, null);
      if (n <= 0) throw new Error("short write");
      offset += n;
    }
    fs.fsyncSync(fd);
  } catch (_) {
    poisoned = true;
    fail("ledger write failed");
  }
}
function positive(v) {
  return typeof v === "number" && Number.isFinite(v) && v > 0;
}
function tokens(v) {
  return Number.isSafeInteger(v) && v >= 0 ? v : null;
}
function safeVersion(v) {
  return typeof v === "string" && /^[A-Za-z0-9._:/-]{1,160}$/.test(v)
    ? v
    : null;
}
if (cfgPath) {
  const raw = fs.readFileSync(outside(cfgPath, true));
  config = JSON.parse(raw.toString("utf8").replace(/^\uFEFF/, ""));
  if (
    config.billing_tier !== "free" ||
    !quotaKeys.slice(1).every((k) => posInt(config[k])) ||
    config.max_attempts > 600 ||
    config.max_attempts > config.quota_rpd_remaining ||
    config.reserve_input_tokens_per_attempt > config.quota_tpm ||
    !safeVersion(config.session_id)
  )
    fail("invalid approved Free Tier quota configuration");
  if (
    [
      "budget_vnd",
      "reserve_per_attempt_vnd",
      "input_vnd_per_million",
      "output_vnd_per_million",
    ].some((k) => config[k] !== 0)
  )
    fail("Free Tier requires zero monetary fields");
  const dest = outside(config.ledger_path, false);
  fd = fs.openSync(dest, "wx", 0o600); // no resume or budget reset via append/restart
  append({
    event: "session_start",
    session_id: config.session_id,
    pid: process.pid,
    config_sha256: crypto.createHash("sha256").update(raw).digest("hex"),
    budget_vnd: config.budget_vnd,
    reserve_per_attempt_vnd: config.reserve_per_attempt_vnd,
    max_attempts: config.max_attempts,
    input_vnd_per_million: config.input_vnd_per_million,
    output_vnd_per_million: config.output_vnd_per_million,
    ...quotaFields(config),
  });
}
function begin(attempt, retryWaitMs) {
  if (!config) return null;
  if (poisoned || active !== null)
    fail("ledger unsafe or concurrent provider invocation");
  if (!Number.isInteger(attempt) || attempt < 0 || attempt > 2)
    fail("unexpected application retry index");
  const now = elapsed();
  const recent = starts.filter((t) => now - t < 60000);
  const reason =
    attempts >= config.max_attempts
      ? "session_attempt_cap"
      : recent.length >= config.quota_rpm
        ? "rpm"
        : (recent.length + 1) * config.reserve_input_tokens_per_attempt >
            config.quota_tpm
          ? "tpm_reservation"
          : null;
  if (reason) {
    append({
      event: "quota_stop",
      attempts,
      reserved_vnd: reserved,
      monotonic_ms: now,
      reason,
    });
    poisoned = true;
    fail("Free Tier quota guard: " + reason);
  }
  starts.push(now);
  const ticket = {
    sequence: ++attempts,
    attempt,
    retry_wait_ms: retryWaitMs,
    start: process.hrtime.bigint(),
  };
  reserved += config.reserve_per_attempt_vnd;
  active = ticket;
  append({
    event: "attempt_start",
    sequence: ticket.sequence,
    attempt,
    retry_wait_ms: retryWaitMs,
    reserved_vnd: reserved,
    monotonic_ms: now,
  });
  return ticket;
}
function end(ticket, usage, version, error, succeeded) {
  if (!ticket) return;
  if (active !== ticket) {
    poisoned = true;
    fail("ledger attempt mismatch");
  }
  const input = tokens(usage?.promptTokenCount),
    output = tokens(usage?.candidatesTokenCount),
    thoughts = tokens(usage?.thoughtsTokenCount);
  const total = tokens(usage?.totalTokenCount),
    cached = tokens(usage?.cachedContentTokenCount);
  const tool = tokens(usage?.toolUsePromptTokenCount);
  const known =
    input !== null &&
    output !== null &&
    thoughts !== null &&
    (tool === null || tool === 0) &&
    (total === null || total === input + output + thoughts);
  const estimated = known
    ? (input * config.input_vnd_per_million +
        (output + thoughts) * config.output_vnd_per_million) /
      1e6
    : null;
  if (estimated !== null)
    reserved += estimated - config.reserve_per_attempt_vnd;
  const status = error?.status ?? error?.response?.status;
  append({
    event: "attempt_end",
    sequence: ticket.sequence,
    attempt: ticket.attempt,
    success: succeeded,
    http_status:
      Number.isInteger(status) && status >= 100 && status <= 599
        ? status
        : null,
    elapsed_ms: Number(process.hrtime.bigint() - ticket.start) / 1e6,
    model_version: safeVersion(version),
    input_tokens: input,
    output_tokens: output,
    thinking_tokens: thoughts,
    total_tokens: total,
    cached_tokens: cached,
    tool_prompt_tokens: tool,
    estimated_vnd: estimated,
    unknown_usage: !known,
    reserved_vnd: reserved,
  });
  active = null;
  if (input !== null && input > config.reserve_input_tokens_per_attempt) {
    append({
      event: "quota_stop",
      attempts,
      reserved_vnd: reserved,
      monotonic_ms: elapsed(),
      reason: "input_reservation_exceeded",
    });
    poisoned = true;
  }
}
module.exports = { begin, end };
