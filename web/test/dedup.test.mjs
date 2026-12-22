// node web/test/dedup.test.mjs : tests the trip merging in app/index.html (synthetic rows only, this repo is public)
import fs from "node:fs";
import vm from "node:vm";
const html = fs.readFileSync(new URL("../../app/index.html", import.meta.url), "utf8");
const src = html.slice(html.indexOf("/* DEDUP START"), html.indexOf("/* DEDUP END */"));
const ctx = {}; vm.createContext(ctx); vm.runInContext(src + ";this.tripsOf=tripsOf;this.clusterRows=clusterRows;", ctx);
const brandOf = () => [];
const R = (seller, mode, d, a, price, extra = {}) => ({ seller, mode, depart: "2027-01-12T" + d, arrive: "2027-01-12T" + a, minutes: 130, price, label: "", link: "#", changes: 0, ...extra });
let bad = 0; const ok = (c, m) => { if (!c) { bad++; console.log("FAIL", m); } };
const T = rows => ctx.tripsOf(rows, brandOf);

let t = T([R("sncf", "train", "08:00", "10:10", 30), R("bahn", "train", "08:00", "10:10", 28), R("omio", "train", "08:01", "10:12", 31)]);
ok(t.length === 1 && Object.keys(t[0].p).length === 3, "same trip, 0-2 min apart, 3 sellers -> 1 row");
t = T([R("sncf", "train", "06:30", "08:34", 30), R("bahn", "train", "06:34", "08:30", 28)]);
ok(t.length === 2, "4 min apart stays two trips");
t = T([R("bahn", "train", "06:34", "08:30", 28, { label: "DB TGV 6642" }), R("sncf", "train", "06:38", "08:35", 30, { label: "TGV INOUI 6642" })]);
ok(t.length === 1, "same train number merges even when minutes differ (4 / 5 min)");
t = T([R("bahn", "train", "08:00", "10:10", 28, { label: "TGV 6602" }), R("sncf", "train", "08:00", "10:10", 30, { label: "TGV 6604" })]);
ok(t.length === 2, "different train numbers never merge");
t = T([R("flixbus", "bus", "08:00", "13:00", 20), R("sncf", "train", "08:00", "13:00", 40)]);
ok(t.length === 2, "bus and train at the same time stay apart");
t = T([R("blablacar", "bus", "08:00", "13:00", 20), R("blablacar", "carpool", "08:00", "13:00", 31, { label: "Carpool Lyon → Paris" })]);
ok(t.length === 2, "bus and carpool stay apart");
t = T([R("edreams", "plane", "10:00", "11:10", 80), R("skyscanner", "plane", "10:00", "11:10", 85)]);
ok(t.length === 1 && t[0].p.edreams === 80 && t[0].p.skyscanner === 85, "flights from two sellers merge with each seller's price");
// time zone suffix on one side only
t = T([{ ...R("edreams", "plane", "10:00", "11:10", 80), depart: "2027-01-12T10:00:00+01:00", arrive: "2027-01-12T11:10:00+01:00" }, R("skyscanner", "plane", "10:00", "11:10", 85)]);
ok(t.length === 1, "an offset suffix on one seller does not stop the merge");
// unlabelled 'other' rows from CheckMyBus: joins the train it matches, else classed by speed
t = T([R("bahn", "train", "08:00", "10:10", 28, { minutes: 130 }), R("checkmybus", "other", "08:01", "10:11", 30, { label: "Omio", minutes: 130 })]);
ok(t.length === 1 && t[0].mode === "train", "'other' row matching a train merges and is a train");
t = T([R("bahn", "train", "08:00", "10:10", 28, { minutes: 130 }), R("checkmybus", "other", "09:00", "12:10", 22, { label: "Omio", minutes: 190 }), R("checkmybus", "other", "09:30", "11:45", 40, { label: "Omio", minutes: 135 })]);
ok(t.length === 3 && t.find(x => x.dep === "09:00").mode === "bus" && t.find(x => x.dep === "09:30").mode === "train", "lone 'other' rows: slower than 1.4x the fastest train = bus, else train");
t = T([R("checkmybus", "other", "10:00", "11:10", 90, { label: "Kiwi.com", minutes: 70 })]);
ok(t[0].mode === "plane", "Kiwi rows are flights");
// the same seller twice (two partners): lowest price kept
t = T([R("checkmybus", "other", "08:00", "10:10", 33, { label: "Omio" }), R("checkmybus", "other", "08:00", "10:10", 29, { label: "Tictactrip" })]);
ok(t.length === 1 && t[0].p.checkmybus === 29, "one seller, two partners: cheapest kept");
// changes: the larger count wins, and a zero price is ignored
t = T([R("omio", "train", "08:00", "10:10", 30, { changes: 1 }), R("bahn", "train", "08:00", "10:10", 28, { changes: 0 }), R("sncf", "train", "08:00", "10:10", 0)]);
ok(t.length === 1 && t[0].ch === 1 && !("sncf" in t[0].p), "changes = max, price 0 ignored");
console.log(bad ? bad + " failed" : "all dedup tests ok");
process.exit(bad ? 1 : 0);
