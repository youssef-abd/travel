/* Sample data for the mocks, modelled on the real Lyon -> Paris run of 2026-12-19 (prices are illustrative). */
window.TRIP = { from: "Lyon", to: "Paris", date: "Wed 13 Jan 2027", pax: "1 adult" };
window.SELLERS = [
  { id: "ouigo", name: "Ouigo", state: "ok" },
  { id: "sncf", name: "SNCF Connect", state: "ok" },
  { id: "bahn", name: "DB", state: "ok" },
  { id: "omio", name: "Omio", state: "ok" },
  { id: "opodo", name: "Opodo", state: "ok" },
  { id: "rail", name: "Rail Europe", state: "ok" },
  { id: "flix", name: "Flixbus", state: "ok" },
  { id: "cmb", name: "CheckMyBus", state: "pc" },
  { id: "tl", name: "Trainline", state: "pc" }
];
window.ROWS = [
  { id: 1, mode: "train", dep: "09:04", arr: "11:10", min: 126, ch: 0, via: "Ouigo Grande Vitesse", p: { ouigo: 16, sncf: 16 } },
  { id: 2, mode: "train", dep: "06:54", arr: "09:00", min: 126, ch: 0, via: "TGV INOUI", p: { bahn: 25.5, rail: 27.4, omio: 30, sncf: 29, tl: 28 } },
  { id: 3, mode: "train", dep: "11:27", arr: "13:35", min: 128, ch: 0, via: "TGV INOUI", p: { rail: 25.22, omio: 30, sncf: 31, tl: 29 } },
  { id: 4, mode: "train", dep: "19:54", arr: "22:02", min: 128, ch: 0, via: "TGV INOUI", p: { omio: 30, sncf: 34, bahn: 33, tl: 31 } },
  { id: 5, mode: "train", dep: "13:53", arr: "16:00", min: 127, ch: 0, via: "TGV INOUI", p: { omio: 36, rail: 37.37, sncf: 39, tl: 37 } },
  { id: 6, mode: "train", dep: "06:38", arr: "08:46", min: 128, ch: 0, via: "TGV INOUI", p: { opodo: 57.74, omio: 59, tl: 58, sncf: 62 } },
  { id: 7, mode: "train", dep: "07:04", arr: "09:10", min: 126, ch: 0, via: "TGV INOUI", p: { bahn: 60, sncf: 64, opodo: 66, omio: 63 } },
  { id: 8, mode: "bus", dep: "07:15", arr: "13:25", min: 370, ch: 0, via: "Flixbus", p: { cmb: 11.5, flix: 12.99 } },
  { id: 9, mode: "bus", dep: "23:30", arr: "05:55", min: 385, ch: 0, via: "Flixbus night", p: { flix: 9.99, cmb: 10.5 } }
];
window.T = {
  best: r => Math.min(...Object.values(r.p)),
  who: r => { const b = Math.min(...Object.values(r.p)); return Object.keys(r.p).find(k => r.p[k] === b); },
  name: id => (SELLERS.find(s => s.id === id) || {}).name || id,
  eur: v => (Number.isInteger(v) ? v : v.toFixed(2).replace(".", ",")) + " €",
  dur: m => Math.floor(m / 60) + "h" + String(m % 60).padStart(2, "0"),
  sorted: () => [...ROWS].sort((a, b) => T.best(a) - T.best(b)),
  hm: s => +s.slice(0, 2) * 60 + +s.slice(3)
};
