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
    await env.DB.prepare("UPDATE jobs SET meta = ? WHERE id = ?").bind(JSON.stringify(m), id).run();
    if (b.patch.stage === "done" && m.watch && !m.error) {  // a saved trip's run finished: remember its cheapest total for the price chart
      const { results } = await env.DB.prepare("SELECT dir, rows FROM results WHERE job = ? AND rows IS NOT NULL").bind(id).all();
      const low = {};
      for (const r of results) for (const x of JSON.parse(r.rows)) if (x.price > 0 && (low[r.dir] == null || x.price < low[r.dir])) low[r.dir] = x.price;
      const need = m.params.ret_a ? ["out", "ret"] : ["out"];
      if (need.every(k => low[k] != null)) await env.DB.prepare("INSERT INTO history (watch, t, cheapest, job) VALUES (?, ?, ?, ?)").bind(m.watch, Math.floor(Date.now() / 1000), Math.round(need.reduce((a, k) => a + low[k], 0) * 100) / 100, id).run();
    }
  } else if (b.op === "start") {
    await env.DB.prepare("INSERT OR IGNORE INTO results (job, task, src, dir, day, rows, error) VALUES (?, ?, ?, ?, ?, NULL, NULL)")
      .bind(id, `${b.src}|${b.dir}|${b.day}`, b.src, b.dir, b.day).run();
  } else if (b.op === "result") {
    const task = `${b.src}|${b.dir}|${b.day}`;
    await env.DB.prepare("INSERT OR REPLACE INTO results (job, task, src, dir, day, rows, error) VALUES (?, ?, ?, ?, ?, ?, ?)")
      .bind(id, task, b.src, b.dir, b.day, b.rows ? JSON.stringify(b.rows) : null, b.error ? String(b.error).slice(0, 200) : null).run();
  } else return J({ error: "op" }, 400);
  return J({ ok: true });
}
