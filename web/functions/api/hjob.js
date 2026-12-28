import { J, okKey } from "./_lib.js";
import { HSRC, STALE } from "./_hlib.js";
// GET ?id=<job>: where a check is (stage, one entry per seller). The page polls this while a check runs.
export async function onRequest({ request, env }) {
  if (!okKey(request, env)) return J({ error: "key" }, 401);
  const id = new URL(request.url).searchParams.get("id") || "", now = Math.floor(Date.now() / 1000);
  const j = await env.DB.prepare("SELECT track, t, stage, fin, error FROM hjobs WHERE id = ?").bind(id).first();
  if (!j) return J({ error: "unknown job" }, 404);
  const { results } = await env.DB.prepare("SELECT src, started, done, rows, secs, error FROM hsrc WHERE job = ?").bind(id).all();
  const by = Object.fromEntries(results.map(r => [r.src, r])), stale = j.stage !== "done" && now - j.t > STALE;
  const srcs = HSRC.map(s => { const r = by[s]; return { id: s, state: !r ? "queued" : r.done ? (r.error || !r.rows ? "bad" : "ok") : "run", rows: r ? r.rows || 0 : 0, secs: r ? r.secs : null, error: r ? r.error : null }; });
  const done = j.stage === "done" || stale;
  return J({ id, track: j.track, stage: stale ? "done" : j.stage, done, error: j.error || (stale ? "The cloud run stopped answering" : null), srcs, elapsed: (j.fin || now) - j.t, now });
}
