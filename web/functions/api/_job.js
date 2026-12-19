import { rid } from "./_lib.js";
export const ISO = /^\d{4}-\d{2}-\d{2}$/;
const clean = s => String(s || "").trim().slice(0, 60);
const span = (a, b) => Math.abs((Date.parse(b) - Date.parse(a)) / 864e5) + 1;

export function cleanParams(q) {
  const p = { from: clean(q.from), to: clean(q.to), out_a: q.out_a, out_b: q.out_b || q.out_a, ret_a: q.ret_a || null, ret_b: q.ret_b || q.ret_a || null };
  if (!p.from || !p.to || ![p.out_a, p.out_b].every(d => ISO.test(d || ""))) return { error: "Missing from, to or dates" };
  if (p.ret_a && !(ISO.test(p.ret_a) && ISO.test(p.ret_b || ""))) return { error: "Bad return dates" };
  if (span(p.out_a, p.out_b) > 21 || (p.ret_a && span(p.ret_a, p.ret_b) > 21)) return { error: "Ranges are limited to 21 days" };
  return { p };
}

// store the trip (private: never in a workflow input) and start the cloud run; a watch id links the run to a saved trip
export async function createJob(env, p, watch = null) {
  const id = rid(), now = Math.floor(Date.now() / 1000);
  const meta = { params: p, stage: "starting", scan: {}, deep: {}, tasks: [], dirs: {}, error: null, watch };
  await env.DB.prepare("INSERT INTO jobs (id, t, meta) VALUES (?, ?, ?)").bind(id, now, JSON.stringify(meta)).run();
  const keep = "(SELECT last_job FROM watches WHERE last_job IS NOT NULL)";
  await env.DB.prepare(`DELETE FROM results WHERE job IN (SELECT id FROM jobs WHERE t < ? AND id NOT IN ${keep})`).bind(now - 86400).run();
  await env.DB.prepare(`DELETE FROM jobs WHERE t < ? AND id NOT IN ${keep}`).bind(now - 86400).run();
  const gh = await fetch(`https://api.github.com/repos/${env.REPO}/actions/workflows/${env.WORKFLOW}/dispatches`, {
    method: "POST",
    headers: { authorization: `Bearer ${env.GH_TOKEN}`, accept: "application/vnd.github+json", "user-agent": "travelsearch", "x-github-api-version": "2022-11-28" },
    body: JSON.stringify({ ref: "main", inputs: { job: id } }),
  });
  if (!gh.ok) {
    meta.stage = "done"; meta.error = `Could not start the cloud run (GitHub ${gh.status})`;
    await env.DB.prepare("UPDATE jobs SET meta = ? WHERE id = ?").bind(JSON.stringify(meta), id).run();
    return { error: meta.error };
  }
  return { id };
}
