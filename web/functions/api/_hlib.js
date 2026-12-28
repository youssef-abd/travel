// Hotels: shared helpers. A track = one city + dates + choices; each check of it is a job = one GitHub run that only ever receives the job id (the repo is public).
import { rid } from "./_lib.js";
import { sendAll } from "./_push.js";
import { paris } from "./_notify.js";

export const HSRC = ["xotelo", "hostelworld", "airbnb", "booking", "agoda", "tripcom", "accor", "hrs", "trivago", "expedia"];  // same list as hotels/search.py CLOUD_SOURCES
export const ISO = /^\d{4}-\d{2}-\d{2}$/;
export const STALE = 40 * 60;  // a run that said nothing for this long is treated as dead
export const MAX_TRACKS = 8;
const ALL = ["hotel", "hostel", "apartment"];
export const norm = s => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, " ").trim();
export const today = () => new Date().toISOString().slice(0, 10);
export const cap = env => Number(env.HOTELS_CAP || 20);
export const used = async env => (await env.DB.prepare("SELECT n FROM usage WHERE d = ?").bind("h" + today()).first())?.n || 0;
export const spend = async env => (await env.DB.prepare("INSERT INTO usage (d, n) VALUES (?, 1) ON CONFLICT(d) DO UPDATE SET n = n + 1 RETURNING n").bind("h" + today()).first()).n;
const nights = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 864e5);

export function cleanChoices(c = {}) {
  const types = ALL.filter(t => (c.types || []).includes(t));
  const every = [0, 6, 12, 24].includes(+c.every) ? +c.every : 12;
  const mp = Math.round(+c.maxPrice || 0);
  return { types: types.length ? types : ALL, maxPrice: mp > 0 ? String(Math.min(mp, 5000)) : "", minRating: [3.5, 4, 4.5].includes(+c.minRating) ? +c.minRating : 0, every };
}
export function cleanTrip(b = {}) {
  const city = String(b.city || "").trim().replace(/\s+/g, " ").slice(0, 60), a = b.checkin, z = b.checkout;
  if (city.length < 2) return { error: "Type the city you are going to." };
  if (!ISO.test(a || "") || !ISO.test(z || "")) return { error: "Pick a check-in and a check-out date." };
  const y = new Date(Date.now() - 864e5).toISOString().slice(0, 10);
  if (a < y) return { error: "Check-in is in the past." };
  if (z <= a) return { error: "Check-out must be after check-in." };
  if (nights(a, z) > 30) return { error: "Stays are limited to 30 nights." };
  return { trip: { city, checkin: a, checkout: z, choices: cleanChoices(b.choices) } };
}
export const getSettings = async env => { const r = await env.DB.prepare("SELECT value FROM secrets WHERE name = 'hsettings'").first(); try { return { notify: true, quiet: true, ...(r ? JSON.parse(r.value) : {}) }; } catch { return { notify: true, quiet: true }; } };

// one track as the page wants it (the same field names the page's own code uses)
export function trackOut(r, now = Math.floor(Date.now() / 1000)) {
  const c = JSON.parse(r.choices), sm = r.summary ? JSON.parse(r.summary) : null;
  const checking = !!r.jstage && r.jstage !== "done" && now - r.jt < STALE, ended = !!r.ended, stopped = !r.active && !ended;
  return { id: r.id, key: r.id, city: r.city, in: r.checkin, out: r.checkout, nights: nights(r.checkin, r.checkout), choices: c, created: r.created * 1000, runs: r.runs, points: JSON.parse(r.points || "[]"),
    checking, job: r.last_job, nextAt: !checking && r.active && c.every && r.last_t ? (r.last_t + c.every * 3600) * 1000 : null, okIds: sm ? sm.okIds : null, okJob: r.ok_job || null, lastAt: r.ok_t ? r.ok_t * 1000 : null,
    stopped, ended, unseen: !!r.unseen, lastErr: r.err || "", summary: sm };
}
export const TRACK_SQL = "SELECT t.*, j.stage AS jstage, j.t AS jt FROM htracks t LEFT JOIN hjobs j ON j.id = t.last_job";

// store a new check of a track and start the cloud run (job id only)
export async function createHJob(env, trackId) {
  const id = rid(), now = Math.floor(Date.now() / 1000);
  await env.DB.prepare("INSERT INTO hjobs (id, track, t, stage) VALUES (?, ?, ?, 'starting')").bind(id, trackId, now).run();
  await env.DB.prepare("UPDATE htracks SET last_t = ?, last_job = ? WHERE id = ?").bind(now, id, trackId).run();
  // housekeeping: finished jobs older than 3 days, unless a track still points at them
  const keep = "(SELECT last_job FROM htracks WHERE last_job IS NOT NULL UNION SELECT ok_job FROM htracks WHERE ok_job IS NOT NULL)";
  for (const t of ["hchunks", "hsrc"]) await env.DB.prepare(`DELETE FROM ${t} WHERE job IN (SELECT id FROM hjobs WHERE t < ? AND id NOT IN ${keep})`).bind(now - 3 * 86400).run();
  await env.DB.prepare(`DELETE FROM hjobs WHERE t < ? AND id NOT IN ${keep}`).bind(now - 3 * 86400).run();
  const gh = await fetch(`https://api.github.com/repos/${env.REPO}/actions/workflows/${env.HOTELS_WORKFLOW || "hotels_job.yml"}/dispatches`, {
    method: "POST", headers: { authorization: `Bearer ${env.GH_TOKEN}`, accept: "application/vnd.github+json", "user-agent": "travelsearch", "x-github-api-version": "2022-11-28" },
    body: JSON.stringify({ ref: "main", inputs: { job: id } }) });
  if (!gh.ok) {
    const msg = `Could not start the cloud run (GitHub ${gh.status})`;
    await env.DB.prepare("UPDATE hjobs SET stage = 'done', error = ?, fin = ? WHERE id = ?").bind(msg, now, id).run();
    await env.DB.prepare("UPDATE htracks SET err = ? WHERE id = ?").bind(msg, trackId).run();
    return { error: msg };
  }
  return { id };
}

// called hourly by tick.js: stop tracks whose check-in has passed, start the checks that are due (never past the daily cap)
export async function hotelTick(env) {
  const now = Math.floor(Date.now() / 1000);
  await env.DB.prepare("UPDATE htracks SET active = 0, ended = 1 WHERE active = 1 AND checkin < ?").bind(today()).run();
  const { results } = await env.DB.prepare("SELECT t.id, t.choices, t.last_t, j.stage, j.t AS jt FROM htracks t LEFT JOIN hjobs j ON j.id = t.last_job WHERE t.active = 1").all();
  let started = 0;
  for (const r of results) {
    const c = JSON.parse(r.choices);
    if (!c.every || (r.stage && r.stage !== "done" && now - r.jt < STALE) || (r.last_t && now < r.last_t + c.every * 3600 - 300)) continue;
    if (await used(env) >= cap(env)) break;
    await spend(env);
    if (!(await createHJob(env, r.id)).error) started++;
  }
  return started;
}

// phone push when a check finished (none in the quiet hours 22:00-08:00 Paris time, none if the user switched them off)
export async function notifyDone(env, t, summary, before) {
  const st = await getSettings(env);
  if (!st.notify) return { sent: 0, why: "off" };
  const p = paris();
  if (st.quiet && (p.h >= 22 || p.h < 8)) return { sent: 0, why: "quiet hours" };
  const fail = !summary || !summary.okIds || !summary.okIds.length;
  const title = fail ? `${t.city}: nothing came back` : `${t.city}: new prices are in`;
  let body = fail ? "None of the sellers answered. Trying again in about an hour." : summary.n ? `${summary.n} place${summary.n === 1 ? "" : "s"} match your choices, cheapest ${summary.cheapest} € a night.` : "No place matches your choices yet. Loosen one of them in Settings.";
  if (!fail && summary.n && before != null && summary.cheapest < before) body += ` Down from ${before} €.`;
  return sendAll(env, { title, body, url: fail ? "/hotels/#/w" : `/hotels/#/r/${t.id}`, tag: `h${t.id}` });
}
