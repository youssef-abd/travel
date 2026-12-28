import { J, okKey } from "./_lib.js";
import { TRACK_SQL, trackOut, createHJob, used, spend, cap, cleanChoices, getSettings, STALE } from "./_hlib.js";
// GET -> {tracks, budget, settings} | POST ?id=&op=stop|resume|now|seen | POST ?settings=1 (json) | DELETE ?id=
export async function onRequest({ request, env }) {
  if (!okKey(request, env)) return J({ error: "key" }, 401);
  const url = new URL(request.url), id = url.searchParams.get("id") || "", now = Math.floor(Date.now() / 1000);
  if (request.method === "GET") {
    const { results } = await env.DB.prepare(TRACK_SQL + " ORDER BY t.created").all();
    return J({ tracks: results.map(r => trackOut(r, now)), budget: { used: await used(env), cap: cap(env) }, settings: await getSettings(env), now: now * 1000 });
  }
  if (request.method === "DELETE") {
    const t = await env.DB.prepare("SELECT last_job, ok_job FROM htracks WHERE id = ?").bind(id).first();
    if (t) for (const j of [t.last_job, t.ok_job].filter(Boolean)) for (const tb of ["hchunks", "hsrc", "hjobs"]) await env.DB.prepare(`DELETE FROM ${tb} WHERE ${tb === "hjobs" ? "id" : "job"} = ?`).bind(j).run();
    await env.DB.prepare("DELETE FROM htracks WHERE id = ?").bind(id).run();
    return J({ ok: true });
  }
  if (request.method !== "POST") return J({ error: "method" }, 405);
  if (url.searchParams.get("settings")) {
    const b = await request.json().catch(() => ({})), s = { notify: !!b.notify, quiet: !!b.quiet, choices: cleanChoices(b.choices) };
    await env.DB.prepare("INSERT INTO secrets (name, value, t) VALUES ('hsettings', ?, ?) ON CONFLICT(name) DO UPDATE SET value = excluded.value, t = excluded.t").bind(JSON.stringify(s), now).run();
    return J({ ok: true });
  }
  const op = url.searchParams.get("op"), row = await env.DB.prepare(TRACK_SQL + " WHERE t.id = ?").bind(id).first();
  if (!row) return J({ error: "unknown search" }, 404);
  if (op === "seen") await env.DB.prepare("UPDATE htracks SET unseen = 0 WHERE id = ?").bind(id).run();
  else if (op === "stop") await env.DB.prepare("UPDATE htracks SET active = 0 WHERE id = ?").bind(id).run();
  else if (op === "resume") {
    await env.DB.prepare("UPDATE htracks SET active = 1 WHERE id = ? AND ended = 0").bind(id).run();
    await env.DB.prepare("UPDATE htracks SET last_t = ? WHERE id = ?").bind(now - 365 * 86400, id).run();  // due at the next hourly tick
  } else if (op === "now") {
    if (row.jstage && row.jstage !== "done" && now - row.jt < STALE) return J({ ok: true, job: row.last_job, already: true });
    if ((await used(env)) >= cap(env)) return J({ error: `Daily limit reached: ${cap(env)} of ${cap(env)} runs used` }, 429);
    await spend(env);
    const r = await createHJob(env, id);
    return r.error ? J({ error: r.error }, 502) : J({ ok: true, job: r.id });
  } else return J({ error: "op" }, 400);
  return J({ ok: true });
}
