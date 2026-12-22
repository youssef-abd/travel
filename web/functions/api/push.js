import { J, okRunner } from "./_lib.js";
// runner -> page: {op:"meta", patch:{stage,scan,deep,tasks,...}} or {op:"result", src, dir, day, rows|error}
export async function onRequestPost({ request, env }) {
  if (!okRunner(request, env)) return J({ error: "no" }, 401);
  const id = new URL(request.url).searchParams.get("job") || "";
  const b = await request.json();
  const row = await env.DB.prepare("SELECT meta FROM jobs WHERE id = ?").bind(id).first();
  if (!row) return J({ error: "unknown job" }, 404);
  if (b.op === "meta") {
    const m = { ...JSON.parse(row.meta), ...b.patch };
    if (b.patch.stage === "done" && !m.fin) m.fin = Math.floor(Date.now() / 1000);  // when the run ended: the page stops counting there
    await env.DB.prepare("UPDATE jobs SET meta = ? WHERE id = ?").bind(JSON.stringify(m), id).run();
    if (b.patch.stage === "done" && m.watch && !m.error) {  // a saved trip's run finished: remember its cheapest total for the price chart
      const { results } = await env.DB.prepare("SELECT dir, rows FROM results WHERE job = ? AND rows IS NOT NULL").bind(id).all();
      const low = {};
      for (const r of results) for (const x of JSON.parse(r.rows)) if (x.price > 0 && (low[r.dir] == null || x.price < low[r.dir])) low[r.dir] = x.price;
      const need = m.params.ret_a ? ["out", "ret"] : ["out"];
      if (need.every(k => low[k] != null)) await env.DB.prepare("INSERT INTO history (watch, t, cheapest, job) VALUES (?, ?, ?, ?)").bind(m.watch, Math.floor(Date.now() / 1000), Math.round(need.reduce((a, k) => a + low[k], 0) * 100) / 100, id).run();
    }
  } else if (b.op === "start") {
    await env.DB.prepare("INSERT OR IGNORE INTO results (job, task, src, dir, day, rows, error, t) VALUES (?, ?, ?, ?, ?, NULL, NULL, ?)")
      .bind(id, `${b.src}|${b.dir}|${b.day}${b.shard != null ? "|" + b.shard : ""}`, b.src, b.dir, b.day, Math.floor(Date.now() / 1000)).run();
  } else if (b.op === "result") {
    const task = `${b.src}|${b.dir}|${b.day}${b.shard != null ? "|" + b.shard : ""}`;
    const was = await env.DB.prepare("SELECT t FROM results WHERE job = ? AND task = ?").bind(id, task).first();
    if (was && was.t && !b.error) {  // remember how long this seller really takes, to drive the progress bar
      const secs = Math.floor(Date.now() / 1000) - was.t;
      await env.DB.prepare("INSERT INTO timing (src, secs, n) VALUES (?, ?, 1) ON CONFLICT(src) DO UPDATE SET secs = secs * 0.7 + excluded.secs * 0.3, n = n + 1").bind(b.src, secs).run();
    }
    await env.DB.prepare("INSERT OR REPLACE INTO results (job, task, src, dir, day, rows, error) VALUES (?, ?, ?, ?, ?, ?, ?)")
      .bind(id, task, b.src, b.dir, b.day, b.rows ? JSON.stringify(b.rows) : null, b.error ? String(b.error).slice(0, 200) : null).run();
  } else return J({ error: "op" }, 400);
  return J({ ok: true });
}
