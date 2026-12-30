import { J, okKey, okRunner } from "./_lib.js";
import { report, gate, fresh } from "./_health.js";
import { sendAll } from "./_push.js";
import { paris } from "./_notify.js";

const NAMES = { ttcal: "Tictactrip prices (deal alerts)", flixbus: "Flixbus", edreams: "eDreams", skyscanner: "Skyscanner", kiwi: "Kiwi", tripcom: "Trip.com", bookingflights: "Booking.com", ryanair: "Ryanair", omio: "Omio", opodo: "Opodo", govoyages: "Go Voyages", trainpal: "TrainPal", tictactrip: "Tictactrip", trenitalia: "Trenitalia", raileurope: "Rail Europe", bahn: "DB", ouigo: "Ouigo", sncf: "SNCF Connect", blablacar: "BlaBlaCar", checkmybus: "CheckMyBus", trainline: "Trainline" };
const dur = s => { const m = Math.max(1, Math.round(s / 60)); return m < 90 ? m + " min" : Math.round(m / 60) + " h"; };
const WHY = { blocked: "blocked by the site", transient: "errors", needs_you: "needs you" };

// the push text for a state change of one source, or null when nothing worth telling happened
export function healthNote(src, before, after, now) {
  const name = NAMES[src] || src, bad = x => x.state !== "closed";
  if (after.state === "needs_you" && before.state !== "needs_you") return { title: `${name} needs you`, body: (after.last_error || "action needed").slice(0, 140) };
  if (after.state === "open" && before.state === "closed") return { title: `${name} paused: ${WHY[after.kind] || "errors"}`, body: `Cooling down ${dur(after.cool_until - now)}, then one test search. ${(after.last_error || "").slice(0, 100)}`.trim() };
  if (after.state === "open" && before.state === "open" && after.step > before.step) return { title: `${name} still failing`, body: `Test search failed (${WHY[after.kind] || "errors"}). Next try in ${dur(after.cool_until - now)}.` };
  if (after.state === "closed" && bad(before)) return { title: `${name} is back`, body: before.state === "needs_you" ? "It works again." : "The test search worked. Still on watch: it needs 2 more good checks to be trusted fully." };
  return null;
}

// GET (x-key or x-runner) -> {now, sources: {src: {mode, state, step, fails, until, kind, reason, last_ok, last_fail}}}   (only sources that have a row)
// POST (x-runner) {src, ok, error} -> report one outcome to that source's circuit breaker.   DELETE ?src= (x-key) -> reset it by hand.
export async function onRequest({ request, env }) {
  const now = Math.floor(Date.now() / 1000), url = new URL(request.url);
  const runner = okRunner(request, env), owner = okKey(request, env);
  if (!runner && !owner) return J({ error: "no" }, 401);
  if (request.method === "GET") {
    const { results } = await env.DB.prepare("SELECT * FROM health").all();
    const sources = {};
    for (const r of results) { const g = gate(r, now); sources[r.src] = { ...g, state: r.state, step: r.step, fails: r.fails, last_ok: r.last_ok, last_fail: r.last_fail, kind: r.kind, reason: r.last_error }; }
    return J({ now, sources });
  }
  if (request.method === "DELETE" && owner) { await env.DB.prepare("DELETE FROM health WHERE src = ?").bind(url.searchParams.get("src") || "").run(); return J({ ok: true }); }
  if (request.method !== "POST" || !runner) return J({ error: "method" }, 405);
  const b = await request.json(), src = String(b.src || "").replace(/[^a-z0-9_-]/gi, "").slice(0, 24);
  if (!src) return J({ error: "src" }, 400);
  const row = (await env.DB.prepare("SELECT * FROM health WHERE src = ?").bind(src).first()) || fresh();
  const n = report(row, !!b.ok, b.error, now);
  await env.DB.prepare(`INSERT INTO health (src, state, kind, fails, step, oks, cool_until, last_ok, last_fail, last_error) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(src) DO UPDATE SET state = excluded.state, kind = excluded.kind, fails = excluded.fails, step = excluded.step, oks = excluded.oks, cool_until = excluded.cool_until, last_ok = excluded.last_ok, last_fail = excluded.last_fail, last_error = excluded.last_error`)
    .bind(src, n.state, n.kind, n.fails, n.step, n.oks, n.cool_until, n.last_ok, n.last_fail, n.last_error).run();
  const note = healthNote(src, row, n, now);
  if (note) { const p = paris(now * 1000); if (!(p.h >= 22 || p.h < 8) || n.state === "needs_you") { try { await sendAll(env, { ...note, url: "/#srcs", tag: "health|" + src }); } catch (e) {} } }
  return J({ ok: true, state: n.state, until: n.state === "open" ? n.cool_until : null });
}
