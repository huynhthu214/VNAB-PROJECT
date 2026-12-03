// Count actual outbound attempts at the injected SDK fetch boundary.
const { setTimeout: sleep } = require("node:timers/promises");
const MODEL = "command-a-plus-05-2026";

function meter({limit, remaining, fetch, append, minIntervalMs=3400, now=Date.now, wait=sleep}) {
  if (!Number.isInteger(limit) || limit < 1 || limit > 118 ||
      !Number.isInteger(remaining) || remaining < limit || minIntervalMs < 0) {
    throw new Error("Verified free quota and a cap of 1–118 are required");
  }
  let used = 0, halted = false, last = null, active = false;
  const state = () => ({used, limit, halted, active});
  async function countedFetch(scope, input, options) {
    const url = new URL(typeof input === "string" ? input : input.url || input);
    if (url.href !== "https://api.cohere.com/v2/chat" || options?.method?.toUpperCase() !== "POST" ||
        !scope || !["naive_rag","modular_rag"].includes(scope.method) || scope.attempts !== 0) {
      throw new Error("Unapproved provider route or retry");
    }
    if (active || halted || used >= limit) throw new Error("Provider circuit closed or quota exhausted");
    active = true;
    try {
      const delay = last === null ? 0 : Math.max(0, minIntervalMs - (now() - last));
      if (delay) await wait(delay);
      const number = used + 1;
      // Write the cost-bearing intent before dispatch. If the log cannot be written, fail closed.
      append({event:"attempt", number, method:scope.method, at:new Date(now()).toISOString()});
      scope.attempts += 1;
      used = number;
      last = now();
      try {
        const result = await fetch(input, {...options, redirect:"error"});
        if ([401,402,403,429].includes(result.status)) halted = true;
        append({event:"result", number, status:result.status, elapsed_ms:now()-last});
        return result;
      } catch (err) {
        halted = true;
        append({event:"transport_outcome_unknown", number, elapsed_ms:now()-last});
        throw err;
      }
    } finally {
      active = false;
    }
  }
  return {state, countedFetch};
}

module.exports = {MODEL, meter};
