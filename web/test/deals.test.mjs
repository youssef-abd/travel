// run: node web/test/deals.test.mjs
import { pairs, judge, best, median, addDays } from "../functions/api/_deals.js";
let bad = 0; const ok = (c, m) => { console.log(c ? "ok  " : "FAIL", m); if (!c) bad++; };
const f = (day, price, minutes = 360) => ({ day, price, minutes, dep: day + "T08:00", arr: day + "T14:00", link: "x" });
const out = ["2027-02-05", "2027-02-06", "2027-02-07"].map((d, i) => f(d, [30, 12, 20][i]));
const ret = ["2027-02-07", "2027-02-08", "2027-02-09", "2027-02-10", "2027-02-11"].map((d, i) => f(d, [50, 9, 40, 15, 70][i]));
const p = pairs(out, ret, 2, 4);
ok(p.every(x => x.nights >= 2 && x.nights <= 4), "nights stay inside 2-4");
ok(p[0].total === 21 && p[0].out.day === "2027-02-06" && p[0].ret.day === "2027-02-08", "cheapest pair = 12 + 9 (2 nights): " + p[0].total);
ok(!p.some(x => x.out.day === "2027-02-05" && x.ret.day === "2027-02-12"), "no pair without a return fare");
ok(pairs(out, [], 2, 4).length === 0, "no returns -> no pairs");
ok(addDays("2027-02-28", 2) === "2027-03-02", "addDays crosses month");
ok(median([1, 3, 2]) === 2 && median([1, 2, 3, 4]) === 2.5 && median([]) === null, "median");
// the expensive-return trap: cheap outbound, mad return must not win
const trap = pairs([f("2027-03-01", 5)], [f("2027-03-03", 140), f("2027-03-04", 22)], 2, 4);
ok(trap[0].total === 27 && trap[0].nights === 3, "picks the 3-night pair 5 + 22, not 5 + 140");
// judge: explore, cold start (no history)
const ex = { kind: "explore", max_price: 50 };
ok(judge({ total: 16, hours: 12 }, null, ex) === "cheap for the distance", "cold: 16 EUR for 12 h = 1.3/h -> deal"); ok(judge({ total: 27, hours: 12 }, null, ex) === null, "cold: 27 EUR for 12 h = 2.25/h -> no");
ok(judge({ total: 40, hours: 6 }, null, ex) === null, "cold: 40 EUR for 6 h = 6.7/h -> no");
ok(judge({ total: 60, hours: 40 }, null, ex) === null, "explore cap 50 respected");
// explore with history: needs 35 % under usual
ok(judge({ total: 30, hours: 6 }, 60, ex) !== null && judge({ total: 45, hours: 6 }, 60, ex) === null, "with usual 60: 30 yes (<=39), 45 no");
// route alert
const rt = { kind: "route", max_price: null };
ok(judge({ total: 20, hours: 6 }, null, rt) === null, "route without price or history: silent");
ok(judge({ total: 38, hours: 6 }, 60, rt) === "usually 60 €", "route: 38 <= 0.65*60 -> deal");
ok(judge({ total: 55, hours: 6 }, null, { kind: "route", max_price: 60 }) === "under your price", "route: under the user's price");
const b = best(pairs(out, ret, 2, 4), 40, { kind: "explore", max_price: 25 });
ok(b && b.pair.total === 21, "best() returns the cheapest qualifying pair");
// flights (round-trip totals)
const fl = { total: 42, hours: 3 };
ok(judge(fl, null, ex, true) === "cheap flight", "explore flight cold: 42 <= 50 -> deal");
ok(judge({ total: 70, hours: 3 }, null, ex, true) === null, "explore flight cold: 70 > 50 -> no");
ok(judge({ total: 70, hours: 3 }, 120, ex, true) === "usually 120 €", "explore flight with usual 120: 70 <= 78 -> deal");
ok(judge({ total: 110, hours: 3 }, 200, ex, true) === null, "explore flight: over twice the cap (100) -> no");
ok(judge({ total: 90, hours: 3 }, 100, { kind: "route", max_price: null }, true) === null, "route flight: 90 vs usual 100 -> no");
ok(judge({ total: 90, hours: 3 }, null, { kind: "route", max_price: 100 }, true) === "under your price", "route flight: under the user's 100");
// trains (cheapest train of each day, no time known for some days: hours is 0)
ok(judge({ total: 36, hours: 0 }, null, ex, "train") === "cheap train", "explore train cold: 36 <= 50 -> deal, even with no duration");
ok(judge({ total: 70, hours: 0 }, null, ex, "train") === null, "explore train cold: 70 > 50 -> no");
ok(judge({ total: 60, hours: 0 }, 100, ex, "train") === "usually 100 €", "explore train with usual 100: 60 <= 65 -> deal");
ok(judge({ total: 110, hours: 0 }, 400, ex, "train") === null, "explore train: over twice the cap (100) -> no");
ok(judge({ total: 90, hours: 0 }, null, { kind: "route", max_price: 100 }, "train") === "under your price", "route train: under the user's 100");
const tr = pairs([{ day: "2027-02-05", price: 18, minutes: null }], [{ day: "2027-02-08", price: 20, minutes: null }], 2, 4);
ok(tr.length === 1 && tr[0].total === 38 && tr[0].nights === 3 && tr[0].hours === 0, "train days pair like bus days (3 nights, 38 total, unknown time)");
ok(best(tr, null, ex, "train").why === "cheap train", "best() judges a train pair as a train");
process.exit(bad ? 1 : 0);
