// run: node web/test/health.test.mjs
import { classify, report, gate, fresh, BURST } from "../functions/api/_health.js";
let bad = 0; const ok = (c, m) => { console.log(c ? "ok  " : "FAIL", m); if (!c) bad++; };
const mid = () => 0.5, T0 = 1_000_000;
ok(classify("RuntimeError: Omio showed no trips (Sorry, you have been blocked)") === "blocked", "classify: block page");
ok(classify("SNCF: Access is temporarily restricted") === "blocked", "classify: restricted");
ok(classify("TimeoutError: Page.wait_for_selector: Timeout 40000ms") === "transient", "classify: timeout");
ok(classify("LookupError: Omio: no place id for 'Foo' yet") === "benign", "classify: unknown city is benign");
ok(classify("BlaBlaCar: no saved session yet. Run bbc_session.cmd once") === "needs_you", "classify: needs you");
// escalation: blocked 1h, 2h, 4h ... capped at 24h
let r = fresh(), t = T0;
const waits = [];
for (let i = 0; i < 7; i++) { r = report(r, false, "you have been blocked", t, mid); waits.push(r.cool_until - t); t = r.cool_until + 1; }
ok(waits[0] === 3600 && waits[1] === 7200 && waits[2] === 14400 && waits[6] === 86400, "blocked escalates 1h,2h,4h..., capped at 24h: " + waits.join(","));
ok(gate(r, r.cool_until - 5).mode === "paused" && gate(r, r.cool_until + 5).mode === "probe", "paused until the end, then one probe");
// transient is gentler
let q = report(fresh(), false, "TimeoutError", T0, mid); ok(q.cool_until - T0 === 600, "transient starts at 10 min");
// burst of failures = one incident
let b = fresh(); for (let i = 0; i < 24; i++) b = report(b, false, "you have been blocked", T0 + i, mid);
ok(b.step === 1 && b.fails === 1, "24 parallel failures count once (step " + b.step + ")");
// stray failure right after a success is ignored
let s = report(fresh(), true, null, T0); s = report(s, false, "TimeoutError", T0 + 30, mid); ok(s.state === "closed", "a failure right after a success does not open it");
// recovery: success closes, step comes down slowly
let c = fresh(); for (let i = 0, tt = T0; i < 3; i++) { c = report(c, false, "blocked", tt, mid); tt = c.cool_until + 1; }
const stepBefore = c.step; c = report(c, true, null, c.cool_until + 100);
ok(c.state === "closed" && c.step === stepBefore, "a success closes the breaker but keeps the step (" + c.step + ")");
c = report(c, true, null, c.last_ok + 2 * BURST); ok(c.step === stepBefore - 1, "two spaced successes lower the step by one");
let f = report(c, false, "blocked", c.last_ok + 5 * BURST, mid); ok(f.step === c.step + 1 && f.state === "open", "a later failure resumes from the remembered step, not from 1");
// needs_you never retries on its own
let n = report(fresh(), false, "no saved session yet", T0); ok(gate(n, T0 + 10 * 86400).mode === "paused", "needs_you stays paused for days");
// benign changes nothing
ok(report(fresh(), false, "LookupError no airport code for X", T0).state === "closed", "benign errors are ignored");

// push texts on state changes
{
  const { healthNote } = await import("../functions/api/health.js");
  const base = { state: "closed", step: 0, kind: null, cool_until: 0, last_error: null };
  const open1 = { state: "open", step: 1, kind: "blocked", cool_until: 3600, last_error: "BLOCKED: Cloudflare" };
  const t = (n, c) => ok(c, n);
  t("pause note", /paused: blocked/.test(healthNote("omio", base, open1, 0).title));
  t("still failing note", /still failing/.test(healthNote("omio", open1, { ...open1, step: 2, cool_until: 7200 }, 0).title));
  t("back note", /is back/.test(healthNote("omio", open1, base, 0).title));
  t("needs you note", /needs you/.test(healthNote("blablacar", base, { ...base, state: "needs_you", last_error: "session expired" }, 0).title));
  t("nothing when still closed", healthNote("omio", base, base, 0) === null);
}

process.exit(bad ? 1 : 0);