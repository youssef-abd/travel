import { J, okRunner } from "./_lib.js";
// the runner asks what to search (trip details never go through GitHub inputs or logs)
export async function onRequest({ request, env }) {
  if (!okRunner(request, env)) return J({ error: "no" }, 401);
  const id = new URL(request.url).searchParams.get("job") || "";
  const row = await env.DB.prepare("SELECT meta FROM jobs WHERE id = ?").bind(id).first();
  if (!row) return J({ error: "unknown job" }, 404);
  const m = JSON.parse(row.meta);
  return J(new URL(request.url).searchParams.get("full") ? m : m.params);
}
