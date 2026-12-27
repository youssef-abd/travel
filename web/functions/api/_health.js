// Circuit breaker per source (seller / scout). Pure functions, tested by web/test/health.test.mjs.
//   closed  -> working
//   open    -> paused until cool_until; the first run after that is ONE probe ("half-open")
//   needs_you -> cannot work until the owner does something (e.g. BlaBlaCar session capture); never retried by itself
// Errors are sorted into kinds with their own curves: a block (Cloudflare, bot check, "temporarily restricted") backs off from 1 h up to 24 h,
// a flaky error (timeout, page error) from 10 min up to 2 h. "benign" errors (no route, unknown city, no results) are about the trip, not the source: ignored.
// Each failure doubles the wait (step 1,2,3.. -> base * 2^(step-1)); each 2 successes lower the step by one (so a source that flaps stays careful), a success closes the breaker.
// A burst of reports within BURST seconds is one incident (24 parallel runners that all fail = one failure), and failures that arrive right after a success are ignored (the source mostly works).
export const CURVES = { blocked: { base: 3600, max: 86400 }, transient: { base: 600, max: 7200 } };
export const BURST = 600, MAX_STEP = 8, NEEDS_YOU_FOR = 14 * 86400;

export function classify(err) {
  const e = String(err || "");
  if (/no saved session|session expired|bbc_session/i.test(e)) return "needs_you";
  if (/BLOCKED|been blocked|temporarily restricted|are you a person|robot|captcha|datadome|humain|\b403\b|\b429\b|too many requests|access denied/i.test(e)) return "blocked";
  if (/no place id|no airport code|no city|not found|aucun r[ée]sultat|no flights returned|only serves|not served|no route|LookupError|unknown (city|station)|no place suggestions/i.test(e)) return "benign";
  return "transient";
}

export const fresh = () => ({ state: "closed", kind: null, fails: 0, step: 0, oks: 0, cool_until: 0, last_ok: null, last_fail: null, last_error: null });

export function report(row, ok, err, now, rnd = Math.random) {
  const r = { ...fresh(), ...row };
  if (ok) {
    const burst = r.last_ok != null && now - r.last_ok < BURST;
    r.last_ok = now; r.fails = 0; r.state = "closed"; r.cool_until = 0; r.kind = null;
    if (!burst) { r.oks += 1; if (r.oks >= 2) { r.step = Math.max(0, r.step - 1); r.oks = 0; } }
    return r;
  }
  const kind = classify(err);
  if (kind === "benign") return r;
  r.last_error = String(err || "").slice(0, 200);
  if (kind === "needs_you") { r.state = "needs_you"; r.kind = kind; r.last_fail = now; r.cool_until = now + NEEDS_YOU_FOR; return r; }
  if (r.last_ok != null && now - r.last_ok < BURST) return r;                               // it just worked: this one is a stray failure
  if (r.state === "open" && r.last_fail != null && now - r.last_fail < BURST) return r;     // same incident
  const c = CURVES[kind];
  r.fails += 1; r.oks = 0; r.step = Math.min(MAX_STEP, r.step + 1); r.kind = kind; r.last_fail = now; r.state = "open";
  r.cool_until = now + Math.round(Math.min(c.max, c.base * 2 ** (r.step - 1)) * (0.85 + 0.3 * rnd()));
  return r;
}

// what may run now? ok | paused (until, reason) | probe (one test run)
export function gate(row, now) {
  if (!row || row.state === "closed") return { mode: "ok" };
  if (row.state === "needs_you") return { mode: "paused", until: null, kind: "needs_you", reason: row.last_error };
  if (now < row.cool_until) return { mode: "paused", until: row.cool_until, kind: row.kind, reason: row.last_error };
  return { mode: "probe", kind: row.kind };
}
