import { J, okKey } from "./_lib.js";
import { median } from "./_deals.js";

// data for the Europe map: per origin and destination, what the scouts have seen in the last 30 days, per mode.
// GET -> {routes:[{origin, dest, mode: "bus"|"flight"|"train", typ, lo, mins, chg, n, last}], deals:[{origin, dest, mode, total}]}
//   typ = median of the scans' median round-trip price ("usually"), lo = cheapest round trip seen, mins/chg = one-way time and changes of that cheapest trip, n = scans.
const modeOf = d => /\(flight\)$/.test(d) ? "flight" : /\(train\)$/.test(d) ? "train" : "bus";
const bare = d => d.replace(/ \((flight|train)\)$/, "");
export async function onRequest({ request, env }) {
  if (!okKey(request, env)) return J({ error: "key" }, 401);
  const now = Math.floor(Date.now() / 1000), today = new Date().toISOString().slice(0, 10);
  const { results: rows } = await env.DB.prepare("SELECT a.origin, u.dest, u.t, u.med, u.lo, u.mins, u.chg FROM usual u JOIN alerts a ON a.id = u.alert WHERE a.active = 1 AND u.t > ? ORDER BY u.t").bind(now - 30 * 86400).all();
  const g = new Map();
  for (const r of rows) {
    const mode = modeOf(r.dest), dest = bare(r.dest), k = `${r.origin}|${dest}|${mode}`;
    const x = g.get(k) || { origin: r.origin, dest, mode, meds: [], lo: null, mins: null, chg: null, n: 0, last: 0 };
    x.meds.push(r.med); x.n++; x.last = Math.max(x.last, r.t);
    if (r.lo != null && (x.lo == null || r.lo <= x.lo)) { x.lo = r.lo; x.mins = r.mins; x.chg = r.chg; }
    g.set(k, x);
  }
  const routes = [...g.values()].map(x => ({ origin: x.origin, dest: x.dest, mode: x.mode, typ: Math.round(median(x.meds)), lo: x.lo, mins: x.mins, chg: x.chg, n: x.n, last: x.last }));
  const { results: d } = await env.DB.prepare("SELECT a.origin, d.dest, d.total FROM deals d JOIN alerts a ON a.id = d.alert WHERE a.active = 1 AND d.out_day >= ?").bind(today).all();
  const deals = d.map(x => ({ origin: x.origin, dest: bare(x.dest), mode: modeOf(x.dest), total: x.total }));
  return J({ routes, deals });
}
