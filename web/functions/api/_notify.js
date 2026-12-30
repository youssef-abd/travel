import { sendAll } from "./_push.js";
const DAILY_PUSH = 3;

// Paris wall clock (quiet hours 22:00-08:00, "today" for the daily limit)
export function paris(now = Date.now()) {
  const f = new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Paris", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" }).formatToParts(new Date(now));
  const g = t => +f.find(p => p.type === t).value;
  return { h: g("hour"), sinceMidnight: g("hour") * 3600 + g("minute") * 60 + g("second") };
}
const fmtDay = d => new Date(d + "T00:00:00Z").toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });

// send the pending deals (never announced, still fresh) as push notifications, best discount first, at most DAILY_PUSH per day, none in quiet hours
export async function notifyPending(env, now = Math.floor(Date.now() / 1000)) {
  const p = paris(now * 1000);
  if (p.h >= 22 || p.h < 8) return { sent: 0, why: "quiet hours" };
  const today = new Date(now * 1000).toISOString().slice(0, 10);
  const { n } = await env.DB.prepare("SELECT COUNT(*) AS n FROM deals WHERE notified_t >= ?").bind(now - p.sinceMidnight).first();
  const room = DAILY_PUSH - n;
  if (room <= 0) return { sent: 0, why: "daily limit" };
  const { results } = await env.DB.prepare(`SELECT d.*, a.origin FROM deals d JOIN alerts a ON a.id = d.alert WHERE d.notified_t IS NULL AND d.seen_t >= ? AND d.out_day >= ? AND a.active = 1
    ORDER BY (COALESCE(d.usual, d.total * 1.5) - d.total) / COALESCE(d.usual, d.total * 1.5) DESC LIMIT ?`).bind(now - 10 * 3600, today, room).all();
  let sent = 0;
  for (const d of results) {
    const r = await sendAll(env, {
      title: `${d.origin} → ${d.dest} · ${Math.round(d.total)} € return`,
      body: `${fmtDay(d.out_day)} → ${fmtDay(d.ret_day)} · ${d.why || "cheap"} · ${/\(flight\)$/.test(d.dest) ? "eDreams" : /\(train\)$/.test(d.dest) ? "Tictactrip" : "Flixbus"}`,
      url: "/#deals", tag: `${d.alert}|${d.dest}|${d.out_day}|${d.ret_day}`,
    });
    if (r.sent > 0) { sent++; await env.DB.prepare("UPDATE deals SET notified_t = ? WHERE alert = ? AND dest = ? AND out_day = ? AND ret_day = ?").bind(now, d.alert, d.dest, d.out_day, d.ret_day).run(); }
  }
  return { sent };
}
