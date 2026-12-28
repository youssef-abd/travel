import { J, okRunner } from "./_lib.js";
import { createJob } from "./_job.js";
import { hotelTick } from "./_hlib.js";
// called hourly by .github/workflows/watch.yml: start a run for every saved trip that was not checked in the last 50 minutes and is not in the past
export async function onRequestPost({ request, env }) {
  if (!okRunner(request, env)) return J({ error: "no" }, 401);
  const now = Math.floor(Date.now() / 1000), today = new Date().toISOString().slice(0, 10);
  const { results } = await env.DB.prepare("SELECT id, params, last_job FROM watches WHERE active = 1 AND (last_t IS NULL OR last_t < ?)").bind(now - 3000).all();
  let started = 0;
  for (const w of results) {
    const p = JSON.parse(w.params);
    if ((p.ret_b || p.out_b) < today) { await env.DB.prepare("UPDATE watches SET active = 0 WHERE id = ?").bind(w.id).run(); continue; }
    const r = await createJob(env, p, w.id);
    if (r.error) continue;
    await env.DB.prepare("UPDATE watches SET last_t = ?, last_job = ? WHERE id = ?").bind(now, r.id, w.id).run();
    if (w.last_job) {  // only the latest run of a saved trip is kept
      await env.DB.prepare("DELETE FROM results WHERE job = ?").bind(w.last_job).run();
      await env.DB.prepare("DELETE FROM jobs WHERE id = ?").bind(w.last_job).run();
    }
    started++;
  }
  let hotels = 0; try { hotels = await hotelTick(env); } catch {}
  return J({ ok: true, started, hotels });
}
