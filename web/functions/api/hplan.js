import { J, okRunner } from "./_lib.js";
// runner -> Worker: what to search. The city and dates never go through GitHub inputs or logs. ?src=<seller> -> that seller's saved answer as raw text (for the merge step)
export async function onRequestGet({ request, env }) {
  if (!okRunner(request, env)) return J({ error: "no" }, 401);
  const q = new URL(request.url).searchParams, job = q.get("job") || "";
  const j = await env.DB.prepare("SELECT track, place FROM hjobs WHERE id = ?").bind(job).first();
  if (!j) return J({ error: "unknown job" }, 404);
  if (q.get("src")) {  // one seller's saved answer, as the raw JSON text (parsed by the runner, not here)
    const { results } = await env.DB.prepare("SELECT data FROM hchunks WHERE job = ? AND kind = ? ORDER BY seq").bind(job, "src:" + q.get("src").slice(0, 30)).all();
    return new Response(results.map(r => r.data).join("") || "null", { headers: { "content-type": "application/json", "cache-control": "no-store" } });
  }
  const t = await env.DB.prepare("SELECT city, checkin, checkout, choices FROM htracks WHERE id = ?").bind(j.track).first();
  if (!t) return J({ error: "search was removed" }, 404);
  return J({ city: t.city, checkin: t.checkin, checkout: t.checkout, choices: JSON.parse(t.choices), place: j.place });
}
