// Pairing + "is it cheap" rules, pure functions (tested by web/test/deals.test.mjs).
const DAY = 864e5;
export const addDays = (d, n) => new Date(Date.parse(d + "T00:00:00Z") + n * DAY).toISOString().slice(0, 10);
export const median = a => { if (!a.length) return null; const s = [...a].sort((x, y) => x - y), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };

// out / ret: [{day, price, minutes, dep, arr, link}] (cheapest ride of each day). Every outbound day is paired with every return day nmin..nmax nights later.
export function pairs(out, ret, nmin, nmax) {
  const byDay = new Map(ret.map(r => [r.day, r])), res = [];
  for (const o of out) for (let n = nmin; n <= nmax; n++) {
    const r = byDay.get(addDays(o.day, n));
    if (r && o.price > 0 && r.price > 0) res.push({ out: o, ret: r, nights: n, total: Math.round((o.price + r.price) * 100) / 100, hours: ((o.minutes || 0) + (r.minutes || 0)) / 60 });
  }
  return res.sort((a, b) => a.total - b.total);
}

export const RATIO = 0.65;      // cheap = at least 35 % under the destination's own usual price
export const MIN_HIST = 6;      // scans of history needed before "usual" means anything (about 3 days at 2 scans a day)
export const COLD_PER_HOUR = 1.5; // before history exists (explore only): at most 1.5 EUR per hour of bus, both ways

// alert: {kind: "route"|"explore", max_price}. usual: median of the destination's past scan medians, or null. flight = round-trip plane fare (eDreams) or "train" (Tictactrip train fares)
export function judge(pair, usual, alert, flight = false) {
  const cap = alert.max_price > 0 ? alert.max_price : null;
  if (alert.kind === "route") {
    if (cap && pair.total <= cap) return "under your price";
    if (usual && pair.total <= RATIO * usual) return "usually " + Math.round(usual) + " €";
    return null;
  }
  if (flight) {  // explore + flights or trains: the price cap is a bus budget, so they get twice of it; with no history the fare must be under the cap itself
    if (cap && pair.total > cap * 2) return null;
    if (usual) return pair.total <= RATIO * usual ? "usually " + Math.round(usual) + " €" : null;
    return pair.total <= (cap || 50) ? (flight === "train" ? "cheap train" : "cheap flight") : null;
  }
  if (cap && pair.total > cap) return null;
  if (usual) return pair.total <= RATIO * usual ? "usually " + Math.round(usual) + " €" : null;
  return pair.hours > 0 && pair.total / pair.hours <= COLD_PER_HOUR ? "cheap for the distance" : null;
}

// one deal per destination: the cheapest pair that qualifies
export function best(prs, usual, alert, flight = false) {
  for (const p of prs) { const why = judge(p, usual, alert, flight); if (why) return { pair: p, why }; }
  return null;
}
