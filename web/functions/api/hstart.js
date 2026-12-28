import { J, okKey, rid } from "./_lib.js";
import { cleanTrip, createHJob, used, spend, cap, norm, MAX_TRACKS, STALE } from "./_hlib.js";
// Search button: POST json {city, checkin, checkout, choices}. Makes (or restarts) the tracked search and starts the first check. The trip is stored here, never in a workflow input.
export async function onRequestPost({ request, env }) {
  if (!okKey(request, env)) return J({ error: "key" }, 401);
  const c = cleanTrip(await request.json().catch(() => ({})));
  if (c.error) return J({ error: c.error }, 400);
  const t = c.trip, now = Math.floor(Date.now() / 1000);
  const { results } = await env.DB.prepare("SELECT id, city, checkin, checkout, last_job FROM htracks").all();
  let track = results.find(r => norm(r.city) === norm(t.city) && r.checkin === t.checkin && r.checkout === t.checkout);
  if (!track && results.length >= MAX_TRACKS) return J({ error: `At most ${MAX_TRACKS} searches. Remove one on the Watch page first.` }, 400);
  if (track && track.last_job) {  // the same search is already being checked: do not start a second run
    const j = await env.DB.prepare("SELECT stage, t FROM hjobs WHERE id = ?").bind(track.last_job).first();
    if (j && j.stage !== "done" && now - j.t < STALE) { await env.DB.prepare("UPDATE htracks SET choices = ?, active = 1, ended = 0 WHERE id = ?").bind(JSON.stringify(t.choices), track.id).run(); return J({ ok: true, track: track.id, job: track.last_job, already: true }); }
  }
  if ((await used(env)) >= cap(env)) return J({ error: `You have used all ${cap(env)} runs for today. The count starts again tomorrow.` }, 429);
  if (track) await env.DB.prepare("UPDATE htracks SET choices = ?, active = 1, ended = 0, err = NULL WHERE id = ?").bind(JSON.stringify(t.choices), track.id).run();
  else { track = { id: rid().slice(0, 10) }; await env.DB.prepare("INSERT INTO htracks (id, city, checkin, checkout, choices, created) VALUES (?, ?, ?, ?, ?, ?)").bind(track.id, t.city, t.checkin, t.checkout, JSON.stringify(t.choices), now).run(); }
  await spend(env);
  const r = await createHJob(env, track.id);
  return r.error ? J({ error: r.error, track: track.id }, 502) : J({ ok: true, track: track.id, job: r.id });
}
