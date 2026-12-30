import { J, okKey, rid } from "./_lib.js";
const MAX = 8, clean = s => String(s || "").trim().slice(0, 60);

// cheap-trip alerts. GET {alerts, deals} | POST add | DELETE ?id=
//   route alert:   {origin, dest, nmin, nmax, max_price?}  -> told when a round trip on that route is cheap, any dates in the next horizon days
//   explore alert: {origin, nmin, nmax, max_price?}        -> no destination: the cloud looks at many destinations and shows the pepites
export async function onRequest({ request, env }) {
  if (!okKey(request, env)) return J({ error: "key" }, 401);
  const url = new URL(request.url), now = Math.floor(Date.now() / 1000), today = new Date().toISOString().slice(0, 10);
  if (request.method === "GET") {
    const { results: alerts } = await env.DB.prepare("SELECT id, kind, origin, dest, nmin, nmax, horizon, max_price, t FROM alerts WHERE active = 1 ORDER BY t").all();
    for (const a of alerts) {
      const s = await env.DB.prepare("SELECT COUNT(*) AS n, MAX(t) AS last, COUNT(DISTINCT CASE WHEN n > 0 THEN REPLACE(REPLACE(dest, ' (flight)', ''), ' (train)', '') END) AS ok FROM scanned WHERE alert = ?").bind(a.id).first();
      const u = await env.DB.prepare("SELECT COUNT(DISTINCT dest) AS n FROM usual WHERE alert = ?").bind(a.id).first();
      a.scanned = s.n; a.last = s.last; a.with_fares = s.ok || 0; a.learning = u.n;
    }
    const { results: deals } = await env.DB.prepare(`SELECT d.alert, d.dest, d.out_day, d.ret_day, d.total, d.why, d.usual, d.out_dep, d.out_arr, d.ret_dep, d.ret_arr, d.out_link, d.ret_link, d.seen_t, a.origin
      FROM deals d JOIN alerts a ON a.id = d.alert WHERE a.active = 1 AND d.out_day >= ? AND d.seen_t > ? ORDER BY d.total / COALESCE(d.usual, d.total * 1.5) LIMIT 30`).bind(today, now - 3 * 86400).all();
    const { n: subs } = await env.DB.prepare("SELECT COUNT(*) AS n FROM subs").first();
    return J({ alerts, deals, subs });
  }
  if (request.method === "DELETE") {
    const id = url.searchParams.get("id") || "";
    for (const t of ["deals", "scanned", "usual"]) await env.DB.prepare(`DELETE FROM ${t} WHERE alert = ?`).bind(id).run();
    await env.DB.prepare("DELETE FROM alerts WHERE id = ?").bind(id).run();
    return J({ ok: true });
  }
  if (request.method !== "POST") return J({ error: "method" }, 405);
  const { n } = await env.DB.prepare("SELECT COUNT(*) AS n FROM alerts WHERE active = 1").first();
  if (n >= MAX) return J({ error: `At most ${MAX} alerts` }, 400);
  const b = await request.json();
  const origin = clean(b.origin), dest = clean(b.dest) || null;
  const nmin = Math.max(1, Math.min(14, parseInt(b.nmin) || 2)), nmax = Math.max(nmin, Math.min(14, parseInt(b.nmax) || 4));
  const max = parseFloat(b.max_price) > 0 ? Math.min(2000, parseFloat(b.max_price)) : null;
  if (!origin) return J({ error: "Where are you leaving from?" }, 400);
  const kind = dest ? "route" : "explore";
  const id = rid().slice(0, 10);
  await env.DB.prepare("INSERT INTO alerts (id, kind, origin, dest, nmin, nmax, horizon, max_price, t) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)")
    .bind(id, kind, origin, dest, nmin, nmax, 45, kind === "explore" && max == null ? 50 : max, now).run();
  return J({ ok: true, id });
}
