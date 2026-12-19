import { J, okKey } from "./_lib.js";
import { cleanParams, createJob } from "./_job.js";

export async function onRequest({ request, env }) {
  if (!okKey(request, env)) return J({ ok: false, error: "key" }, 401);
  const q = Object.fromEntries(new URL(request.url).searchParams);
  const c = cleanParams(q);
  if (c.error) return J({ ok: false, error: c.error }, 400);
  const day = new Date().toISOString().slice(0, 10), cap = Number(env.DAILY_CAP || 20);
  const u = await env.DB.prepare("INSERT INTO usage (d, n) VALUES (?, 1) ON CONFLICT(d) DO UPDATE SET n = n + 1 RETURNING n").bind(day).first();
  if (u.n > cap) return J({ ok: false, error: `Daily limit of ${cap} searches reached` }, 429);
  const r = await createJob(env, c.p);
  return r.error ? J({ ok: false, error: r.error }, 502) : J({ ok: true, id: r.id });
}
