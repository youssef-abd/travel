import { okKey, J } from "./_lib.js";
// GET ?track=<id> (its latest good check) or ?job=<id>: the merged result {meta, hotels}, gzip as base64 text (the browser decodes and unpacks it: the free plan gives a Worker about 10 ms of CPU)
export async function onRequestGet({ request, env }) {
  if (!okKey(request, env)) return J({ error: "key" }, 401);
  const q = new URL(request.url).searchParams;
  let job = q.get("job");
  if (!job) { const t = await env.DB.prepare("SELECT ok_job FROM htracks WHERE id = ?").bind(q.get("track") || "").first(); job = t && t.ok_job; }
  if (!job) return J({ error: "no result yet" }, 404);
  const { results } = await env.DB.prepare("SELECT data FROM hchunks WHERE job = ? AND kind = 'final' ORDER BY seq").bind(job).all();
  if (!results.length) return J({ error: "no result yet" }, 404);
  return new Response(results.map(r => r.data).join(""), { headers: { "content-type": "text/plain", "cache-control": "private, max-age=60", "x-job": job } });
}
