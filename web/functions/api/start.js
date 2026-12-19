import { J, okKey, rid } from "./_lib.js";
const ISO = /^\d{4}-\d{2}-\d{2}$/;
const clean = s => String(s || "").trim().slice(0, 60);

export async function onRequest({ request, env }) {
  if (!okKey(request, env)) return J({ ok: false, error: "key" }, 401);
  const q = new URL(request.url).searchParams;
  const p = { from: clean(q.get("from")), to: clean(q.get("to")), out_a: q.get("out_a"), out_b: q.get("out_b") || q.get("out_a"), ret_a: q.get("ret_a"), ret_b: q.get("ret_b") };
  if (!p.from || !p.to || ![p.out_a, p.out_b].every(d => ISO.test(d || ""))) return J({ ok: false, error: "Missing from, to or dates" }, 400);
  if (p.ret_a && !(ISO.test(p.ret_a) && ISO.test(p.ret_b || p.ret_a))) return J({ ok: false, error: "Bad return dates" }, 400);
  const span = (a, b) => Math.abs((Date.parse(b) - Date.parse(a)) / 864e5) + 1;
  if (span(p.out_a, p.out_b) > 21 || (p.ret_a && span(p.ret_a, p.ret_b || p.ret_a) > 21)) return J({ ok: false, error: "Ranges are limited to 21 days" }, 400);

  const day = new Date().toISOString().slice(0, 10), cap = Number(env.DAILY_CAP || 20);
  const u = await env.DB.prepare("INSERT INTO usage (d, n) VALUES (?, 1) ON CONFLICT(d) DO UPDATE SET n = n + 1 RETURNING n").bind(day).first();
  if (u.n > cap) return J({ ok: false, error: `Daily limit of ${cap} searches reached` }, 429);

  const id = rid(), now = Math.floor(Date.now() / 1000);
  const meta = { params: p, stage: "starting", scan: {}, deep: {}, tasks: [], dirs: {}, error: null };
  await env.DB.prepare("INSERT INTO jobs (id, t, meta) VALUES (?, ?, ?)").bind(id, now, JSON.stringify(meta)).run();
  await env.DB.prepare("DELETE FROM results WHERE job IN (SELECT id FROM jobs WHERE t < ?)").bind(now - 86400).run();
  await env.DB.prepare("DELETE FROM jobs WHERE t < ?").bind(now - 86400).run();

  const gh = await fetch(`https://api.github.com/repos/${env.REPO}/actions/workflows/${env.WORKFLOW}/dispatches`, {
    method: "POST",
    headers: { authorization: `Bearer ${env.GH_TOKEN}`, accept: "application/vnd.github+json", "user-agent": "travelsearch", "x-github-api-version": "2022-11-28" },
    body: JSON.stringify({ ref: "main", inputs: { job: id } }),
  });
  if (!gh.ok) {
    meta.stage = "done"; meta.error = `Could not start the cloud run (GitHub ${gh.status})`;
    await env.DB.prepare("UPDATE jobs SET meta = ? WHERE id = ?").bind(JSON.stringify(meta), id).run();
    return J({ ok: false, error: meta.error }, 502);
  }
  return J({ ok: true, id });
}
