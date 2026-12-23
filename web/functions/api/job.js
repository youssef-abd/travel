import { J } from "./_lib.js";
const SELLERS = ["flixbus", "opodo", "govoyages", "trainpal", "tictactrip", "trenitalia", "raileurope", "omio", "ouigo", "sncf", "bahn", "checkmybus", "blablacar", "edreams", "skyscanner", "kiwi", "tripcom", "bookingflights", "ryanair"];

export async function onRequest({ request, env }) {
  const id = new URL(request.url).searchParams.get("id") || "";
  const row = await env.DB.prepare("SELECT t, meta FROM jobs WHERE id = ?").bind(id).first();
  if (!row) return J({ error: "unknown job" }, 404);
  const m = JSON.parse(row.meta), now = Math.floor(Date.now() / 1000);
  const { results } = await env.DB.prepare("SELECT task, src, dir, day, rows, error, t FROM results WHERE job = ?").bind(id).all();
  const progress = {}, legs = {};
  const { results: tm } = await env.DB.prepare("SELECT src, secs FROM timing").all();
  const typ = Object.fromEntries(tm.map(x => [x.src, Math.round(x.secs)]));
  for (const t of m.tasks) (progress[t.src] ||= { total: 0, done: 0, running: 0, rows: 0, error: null, fail: [] }).total++;
  for (const r of results) {
    const p = (progress[r.src] ||= { total: 0, done: 0, running: 0, rows: 0, error: null, fail: [] });
    if (r.rows == null && !r.error) { { p.running++; p.since = Math.min(p.since || now, r.t || now); p.typ = typ[r.src] || null; }; continue; }  // started, no answer yet
    p.done++;
    if (r.error) { p.error = r.error; p.fail.push(r.day); continue; }
    const rows = JSON.parse(r.rows || "[]");
    p.rows += rows.length;
    (legs[`${r.dir}|${r.day}`] ||= []).push(...rows.map(x => ({ ...x, seller: r.src })));
  }
  // a run that died without saying done: stop the page waiting forever
  const stale = m.stage !== "done" && now - row.t > 30 * 60;
  const fin = m.stage === "done" || stale, elapsed = m.fin ? m.fin - row.t : fin ? null : now - row.t;  // a finished run stops counting when it ended (older runs without that: no time)
  return J({ id, stage: stale ? "done" : m.stage, scan: m.scan, deep: m.deep, progress, legs, done: m.stage === "done" || stale, error: m.error || (stale ? "The cloud run stopped answering" : null), sellers: SELLERS, elapsed, now });
}
