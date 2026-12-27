import { J, okKey, okRunner } from "./_lib.js";
// A browser session captured on the owner's PC (BlaBlaCar). POST/GET-status with x-key (the page owner), GET-full with x-runner (the cloud runner).
export async function onRequest({ request, env }) {
  const name = (new URL(request.url).searchParams.get("name") || "").replace(/[^a-z0-9_-]/gi, "").slice(0, 20);
  if (!name) return J({ error: "name" }, 400);
  if (request.method === "POST") {
    // the cloud runner may store only the session it minted itself; everything else needs the owner's key
    if (!(name === "bbc_runner" && okRunner(request, env)) && !okKey(request, env)) return J({ error: "key" }, 401);
    const body = await request.text();
    if (body.length > 60000) return J({ error: "too big" }, 413);
    await env.DB.prepare("INSERT INTO secrets (name, value, t) VALUES (?, ?, ?) ON CONFLICT(name) DO UPDATE SET value = excluded.value, t = excluded.t").bind(name, body, Math.floor(Date.now() / 1000)).run();
    if (name === "bbc") await env.DB.prepare("DELETE FROM health WHERE src = 'blablacar'").run();  // a fresh session capture clears "needs you"
    return J({ ok: true });
  }
  const row = await env.DB.prepare("SELECT value, t FROM secrets WHERE name = ?").bind(name).first();
  if (okRunner(request, env)) return row ? new Response(row.value, { headers: { "content-type": "application/json", "cache-control": "no-store" } }) : J({ error: "none" }, 404);
  if (okKey(request, env)) return J({ have: !!row, age_hours: row ? Math.round((Date.now() / 1000 - row.t) / 3600) : null });
  return J({ error: "no" }, 401);
}
