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
  } else if (b.op === "result") {
    const task = `${b.src}|${b.dir}|${b.day}`;
    await env.DB.prepare("INSERT OR REPLACE INTO results (job, task, src, dir, day, rows, error) VALUES (?, ?, ?, ?, ?, ?, ?)")
      .bind(id, task, b.src, b.dir, b.day, b.rows ? JSON.stringify(b.rows) : null, b.error ? String(b.error).slice(0, 200) : null).run();
  } else return J({ error: "op" }, 400);
  return J({ ok: true });
}
