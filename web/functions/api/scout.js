import { J, okRunner } from "./_lib.js";
import { pairs, best, median, MIN_HIST } from "./_deals.js";
import { notifyPending } from "./_notify.js";

// runner <-> Worker for the cheap-trip alerts.
// GET  -> {alerts, scanned}: what to scan.   GET ?task=i -> task i of the flight plan.   POST ?op=plan {tasks} -> store the flight plan.
// POST {alert, dest, out, ret}  -> bus fares of one destination, paired + judged here.
// POST {alert, dest, train:true, out, ret} -> cheapest train of each day (Tictactrip's price calendar), same pairing, stored under "<dest> (train)".
// POST {alert, dest, flight:true, out_day, ret_day, fares:[{total,out,ret,link}]} -> round-trip flight fares of one date window (stored under "<dest> (flight)").
export async function onRequest({ request, env }) {
  if (!okRunner(request, env)) return J({ error: "no" }, 401);
  const url = new URL(request.url), now = Math.floor(Date.now() / 1000);
  if (request.method === "GET" && url.searchParams.has("task")) {
    const row = await env.DB.prepare("SELECT value FROM secrets WHERE name = 'ftasks'").first();
    const t = row ? JSON.parse(row.value)[+url.searchParams.get("task")] : null;
    return t ? J(t) : J({ error: "no task" }, 404);
  }
  if (request.method === "GET") {
    const { results: alerts } = await env.DB.prepare("SELECT id, kind, origin, dest, nmin, nmax, horizon, max_price FROM alerts WHERE active = 1").all();
    const { results: sc } = await env.DB.prepare("SELECT alert, dest, t, n FROM scanned").all();
    const scanned = {};
    for (const s of sc) (scanned[s.alert] ||= {})[s.dest] = { t: s.t, n: s.n };
    return J({ alerts, scanned, now });
  }
  if (request.method !== "POST") return J({ error: "method" }, 405);
  if (url.searchParams.get("op") === "plan") {
    const b = await request.json(), v = JSON.stringify((b.tasks || []).slice(0, 60));
    await env.DB.prepare("INSERT INTO secrets (name, value, t) VALUES ('ftasks', ?, ?) ON CONFLICT(name) DO UPDATE SET value = excluded.value, t = excluded.t").bind(v, now).run();
    return J({ ok: true });
  }
  const b = await request.json();
  const a = await env.DB.prepare("SELECT id, kind, origin, dest, nmin, nmax, max_price FROM alerts WHERE id = ? AND active = 1").bind(String(b.alert || "")).first();
  const name = String(b.dest || "").slice(0, 60);
  if (!a || !name) return J({ error: "unknown alert" }, 404);
  const flight = !!b.flight, train = !!b.train, dest = name + (flight ? " (flight)" : train ? " (train)" : "");
  let prs;
  if (flight) {
    const nights = Math.round((Date.parse(b.ret_day) - Date.parse(b.out_day)) / 864e5);
    prs = (b.fares || []).slice(0, 20).filter(f => f.total > 0 && f.out && f.ret).map(f => ({
      out: { day: b.out_day, dep: f.out.dep, arr: f.out.arr, minutes: f.out.minutes, changes: f.out.stops, link: f.link },
      ret: { day: b.ret_day, dep: f.ret.dep, arr: f.ret.arr, minutes: f.ret.minutes, link: f.link },
      nights, total: Math.round(f.total * 100) / 100, hours: ((f.out.minutes || 0) + (f.ret.minutes || 0)) / 60,
    })).sort((x, y) => x.total - y.total);
  } else prs = pairs((b.out || []).slice(0, 120), (b.ret || []).slice(0, 120), a.nmin, a.nmax);
  const st = [env.DB.prepare("INSERT INTO scanned (alert, dest, t, n) VALUES (?, ?, ?, ?) ON CONFLICT(alert, dest) DO UPDATE SET n = CASE WHEN excluded.t - scanned.t > 7200 THEN excluded.n ELSE MAX(scanned.n, excluded.n) END, t = excluded.t").bind(a.id, dest, now, prs.length)];
  let deal = null, usual = null;
  if (prs.length >= 3) {
    const { results: h } = await env.DB.prepare("SELECT med FROM usual WHERE alert = ? AND dest = ? AND t > ? ORDER BY t DESC LIMIT 60").bind(a.id, dest, now - 30 * 86400).all();
    usual = h.length >= MIN_HIST ? median(h.map(x => x.med)) : null;
    deal = best(prs, usual, a, flight ? true : train ? "train" : false);
    st.push(env.DB.prepare("INSERT INTO usual (alert, dest, t, med, lo, mins, chg) VALUES (?, ?, ?, ?, ?, ?, ?)").bind(a.id, dest, now, median(prs.map(p => p.total)), prs[0].total, prs[0].out.minutes || null, prs[0].out.changes ?? null));
    st.push(env.DB.prepare("DELETE FROM usual WHERE t < ?").bind(now - 45 * 86400));
  }
  // a flight window only replaces the deal of its own outbound day; the bus and train scans replace everything of their destination
  const scope = flight ? " AND out_day = ?" : "", sb = flight ? [a.id, dest, b.out_day] : [a.id, dest];
  const old = (await env.DB.prepare("SELECT out_day, ret_day, total, notified_t FROM deals WHERE alert = ? AND dest = ?" + scope).bind(...sb).all()).results;
  st.push(env.DB.prepare("DELETE FROM deals WHERE alert = ? AND dest = ?" + scope).bind(...sb));
  if (deal) {
    const { pair: p, why } = deal, o = old.find(x => x.out_day === p.out.day && x.ret_day === p.ret.day);
    const keep = o && p.total >= o.total - 5 ? o.notified_t : null;  // same deal as before: stay announced; a drop of 5 EUR or more announces it again
    st.push(env.DB.prepare("INSERT INTO deals (alert, dest, out_day, ret_day, total, why, usual, out_dep, out_arr, ret_dep, ret_arr, out_link, ret_link, seen_t, notified_t) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)")
      .bind(a.id, dest, p.out.day, p.ret.day, p.total, why, usual, p.out.dep || null, p.out.arr || null, p.ret.dep || null, p.ret.arr || null, p.out.link || null, p.ret.link || null, now, keep));
  }
  st.push(env.DB.prepare("DELETE FROM deals WHERE out_day < ?").bind(new Date(now * 1000).toISOString().slice(0, 10)));
  await env.DB.batch(st);
  const note = deal ? await notifyPending(env, now) : null;
  return J({ ok: true, pairs: prs.length, best: prs[0] ? prs[0].total : null, usual, deal: deal ? { total: deal.pair.total, why: deal.why } : null, note });
}
