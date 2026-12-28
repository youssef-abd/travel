import { J, okRunner } from "./_lib.js";
import { notifyDone, TRACK_SQL } from "./_hlib.js";
// runner -> Worker. ops: place | meta | start | chunk | srcdone | final
export async function onRequestPost({ request, env }) {
  if (!okRunner(request, env)) return J({ error: "no" }, 401);
  const job = new URL(request.url).searchParams.get("job") || "", b = await request.json(), now = Math.floor(Date.now() / 1000);
  const j = await env.DB.prepare("SELECT track, stage FROM hjobs WHERE id = ?").bind(job).first();
  if (!j) return J({ error: "unknown job" }, 404);
  if (b.op === "place") await env.DB.prepare("UPDATE hjobs SET place = ? WHERE id = ?").bind(String(b.data || "").slice(0, 200000), job).run();
  else if (b.op === "meta") await env.DB.prepare("UPDATE hjobs SET stage = ? WHERE id = ? AND stage != 'done'").bind(String(b.stage || "searching").slice(0, 20), job).run();
  else if (b.op === "start") await env.DB.prepare("INSERT OR REPLACE INTO hsrc (job, src, started) VALUES (?, ?, ?)").bind(job, String(b.src), now).run();
  else if (b.op === "chunk") await env.DB.prepare("INSERT OR REPLACE INTO hchunks (job, kind, seq, data) VALUES (?, ?, ?, ?)").bind(job, String(b.kind).slice(0, 40), +b.seq, String(b.data)).run();
  else if (b.op === "srcdone") await env.DB.prepare("INSERT INTO hsrc (job, src, started, done, rows, secs, error) VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(job, src) DO UPDATE SET done = excluded.done, rows = excluded.rows, secs = excluded.secs, error = excluded.error")
    .bind(job, String(b.src), now, now, +b.rows || 0, +b.secs || 0, b.error ? String(b.error).slice(0, 200) : null).run();
  else if (b.op === "final") {
    if (j.stage === "done") return J({ ok: true, again: true });
    const s = b.summary || null, good = !!(s && s.okIds && s.okIds.length), tr = await env.DB.prepare("SELECT * FROM htracks WHERE id = ?").bind(j.track).first();
    await env.DB.prepare("DELETE FROM hchunks WHERE job = ? AND kind LIKE 'src:%'").bind(job).run();
    if (!tr) { await env.DB.prepare("DELETE FROM hchunks WHERE job = ?").bind(job).run(); await env.DB.prepare("UPDATE hjobs SET stage = 'done', fin = ? WHERE id = ?").bind(now, job).run(); return J({ ok: true }); }
    const ch = JSON.parse(tr.choices), before = tr.summary ? JSON.parse(tr.summary).cheapest : null;
    if (good) {
      if (tr.ok_job && tr.ok_job !== job) await env.DB.prepare("DELETE FROM hchunks WHERE job = ? AND kind = 'final'").bind(tr.ok_job).run();
      const pts = JSON.parse(tr.points || "[]"); pts.push({ t: now * 1000, v: s.cheapest, n: s.n });
      await env.DB.prepare("UPDATE htracks SET ok_job = ?, ok_t = ?, summary = ?, runs = runs + 1, err = NULL, unseen = 1, points = ? WHERE id = ?").bind(job, now, JSON.stringify(s), JSON.stringify(pts.slice(-60)), tr.id).run();
      await env.DB.prepare("UPDATE hjobs SET stage = 'done', fin = ? WHERE id = ?").bind(now, job).run();
    } else {
      const msg = String(b.error || (ch.every ? "None of the sellers answered. Trying again in about an hour." : "None of the sellers answered.")).slice(0, 200);
      await env.DB.prepare("DELETE FROM hchunks WHERE job = ?").bind(job).run();
      await env.DB.prepare("UPDATE hjobs SET stage = 'done', fin = ?, error = ? WHERE id = ?").bind(now, msg, job).run();
      await env.DB.prepare("UPDATE htracks SET err = ?, last_t = ? WHERE id = ?").bind(msg, ch.every ? now - ch.every * 3600 + 3600 : tr.last_t, tr.id).run();  // retry at the next tick after an hour
    }
    const row = await env.DB.prepare(TRACK_SQL + " WHERE t.id = ?").bind(tr.id).first();
    if (!b.silent) try { await notifyDone(env, { id: tr.id, city: tr.city }, good ? s : null, before); } catch {}
    return J({ ok: true, row: !!row });
  } else return J({ error: "op" }, 400);
  return J({ ok: true });
}
