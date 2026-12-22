import { J, okRunner } from "./_lib.js";
import { pairs, best, median, MIN_HIST } from "./_deals.js";
import { notifyPending } from "./_notify.js";

// runner <-> Worker for the cheap-trip alerts.
// GET  -> {alerts, scanned}: what to scan. POST {alert, dest, out:[...], ret:[...]} -> the fares of one destination, evaluated here (pairs, usual price, deal, push).
export async function onRequest({ request, env }) {
  if (!okRunner(request, env)) return J({ error: "no" }, 401);
  const now = Math.floor(Date.now() / 1000);
  if (request.method === "GET") {
    const { results: alerts } = await env.DB.prepare("SELECT id, kind, origin, dest, nmin, nmax, horizon, max_price FROM alerts WHERE active = 1").all();
    const { results: sc } = await env.DB.prepare("SELECT alert, dest, t, n FROM scanned").all();
    const scanned = {};
    for (const s of sc) (scanned[s.alert] ||= {})[s.dest] = { t: s.t, n: s.n };
    return J({ alerts, scanned, now });
  }
  if (request.method !== "POST") return J({ error: "method" }, 405);
  const b = await request.json();
  const a = await env.DB.prepare("SELECT id, kind, origin, dest, nmin, nmax, max_price FROM alerts WHERE id = ? AND active = 1").bind(String(b.alert || "")).first();
  const dest = String(b.dest || "").slice(0, 60);
  if (!a || !dest) return J({ error: "unknown alert" }, 404);
  const out = (b.out || []).slice(0, 120), ret = (b.ret || []).slice(0, 120);
  const prs = pairs(out, ret, a.nmin, a.nmax);
  const st = [env.DB.prepare("INSERT INTO scanned (alert, dest, t, n) VALUES (?, ?, ?, ?) ON CONFLICT(alert, dest) DO UPDATE SET t = excluded.t, n = excluded.n").bind(a.id, dest, now, prs.length)];
  let deal = null, usual = null;
  if (prs.length >= 3) {
    const { results: h } = await env.DB.prepare("SELECT med FROM usual WHERE alert = ? AND dest = ? AND t > ? ORDER BY t DESC LIMIT 60").bind(a.id, dest, now - 30 * 86400).all();
    usual = h.length >= MIN_HIST ? median(h.map(x => x.med)) : null;
    deal = best(prs, usual, a);
    st.push(env.DB.prepare("INSERT INTO usual (alert, dest, t, med) VALUES (?, ?, ?, ?)").bind(a.id, dest, now, median(prs.map(p => p.total))));
    st.push(env.DB.prepare("DELETE FROM usual WHERE t < ?").bind(now - 45 * 86400));
  }
  const old = (await env.DB.prepare("SELECT out_day, ret_day, total, notified_t FROM deals WHERE alert = ? AND dest = ?").bind(a.id, dest).all()).results;
  st.push(env.DB.prepare("DELETE FROM deals WHERE alert = ? AND dest = ?").bind(a.id, dest));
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
