import { J, okKey } from "./_lib.js";
import { cleanParams, createJob } from "./_job.js";
const MAX = 5;

// saved trips, checked hourly by the cloud. GET list | POST add (json params) | POST ?id=&now=1 refresh now | DELETE ?id=
export async function onRequest({ request, env }) {
  if (!okKey(request, env)) return J({ error: "key" }, 401);
  const url = new URL(request.url), id = url.searchParams.get("id");
  const now = Math.floor(Date.now() / 1000);
  if (request.method === "GET") {
    const { results } = await env.DB.prepare("SELECT id, label, params, t, last_t, last_job, active FROM watches ORDER BY t").all();
    const out = [];
    for (const w of results) {
      const h = await env.DB.prepare("SELECT t, cheapest FROM history WHERE watch = ? ORDER BY t DESC LIMIT 72").bind(w.id).all();
      const job = w.last_job ? await env.DB.prepare("SELECT json_extract(meta,'$.stage') AS stage FROM jobs WHERE id = ?").bind(w.last_job).first() : null;
      out.push({ id: w.id, label: w.label, params: JSON.parse(w.params), last_t: w.last_t, last_job: w.last_job, running: !!job && job.stage !== "done", history: h.results.reverse() });
    }
    return J({ watches: out });
  }
  if (request.method === "DELETE") {
    await env.DB.prepare("DELETE FROM history WHERE watch = ?").bind(id).run();
    await env.DB.prepare("DELETE FROM watches WHERE id = ?").bind(id).run();
    return J({ ok: true });
  }
  if (request.method === "POST" && id) {  // refresh now
    const w = await env.DB.prepare("SELECT params FROM watches WHERE id = ?").bind(id).first();
    if (!w) return J({ error: "unknown" }, 404);
    const r = await createJob(env, JSON.parse(w.params), id);
    if (r.error) return J({ error: r.error }, 502);
    await env.DB.prepare("UPDATE watches SET last_t = ?, last_job = ? WHERE id = ?").bind(now, r.id, id).run();
    return J({ ok: true, job: r.id });
  }
  if (request.method === "POST") {
    const { n } = await env.DB.prepare("SELECT COUNT(*) AS n FROM watches").first();
    if (n >= MAX) return J({ error: `At most ${MAX} saved trips` }, 400);
    const b = await request.json();
    const c = cleanParams(b.params || {});
    if (c.error) return J({ error: c.error }, 400);
    const wid = [...crypto.getRandomValues(new Uint8Array(5))].map(x => x.toString(16).padStart(2, "0")).join("");
    const label = String(b.label || `${c.p.from} → ${c.p.to}`).slice(0, 60);
    await env.DB.prepare("INSERT INTO watches (id, label, params, t) VALUES (?, ?, ?, ?)").bind(wid, label, JSON.stringify(c.p), now).run();
    const r = await createJob(env, c.p, wid);
    if (!r.error) await env.DB.prepare("UPDATE watches SET last_t = ?, last_job = ? WHERE id = ?").bind(now, r.id, wid).run();
    return J({ ok: true, id: wid, job: r.id || null, error: r.error || null });
  }
  return J({ error: "method" }, 405);
}
