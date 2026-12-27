/* Shared by every mock: reads window.TRIP (sample.js = a real cut of hotels.json from the Berlin cloud run) and gives small helpers.
   The mocks differ only in design; the data and the three categories (hotel / hostel / apartment) are always the same. */
(function () {
  const T = window.TRIP, N = T.meta.nights;
  const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const d = (s) => { const [y, m, dd] = s.split("-").map(Number); return { y, m, d: dd }; };
  const a = d(T.meta.checkin), b = d(T.meta.checkout);
  const ICON = {
    hotel: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20V5.5A1.5 1.5 0 0 1 5.5 4h8A1.5 1.5 0 0 1 15 5.5V20M15 9h3.5A1.5 1.5 0 0 1 20 10.5V20M3 20h18M8 8h3M8 12h3M8 16h3"/></svg>',
    hostel: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M3 4v16M21 4v16M3 9h18M3 16h18M7 9V7.5A1.5 1.5 0 0 1 8.5 6H11a1.5 1.5 0 0 1 1.5 1.5V9M7 16v-1.5A1.5 1.5 0 0 1 8.5 13H11a1.5 1.5 0 0 1 1.5 1.5V16"/></svg>',
    apartment: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 11 12 4l8.5 7M5.5 9.5V20h13V9.5M10 20v-5.5h4V20"/></svg>',
    star: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="m12 3 2.6 5.6 6.1.7-4.5 4.2 1.2 6L12 16.5 6.6 19.5l1.2-6L3.3 9.3l6.1-.7z"/></svg>',
    search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4 4"/></svg>',
    link: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>',
    close: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>',
    pin: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s7-6.2 7-11.5A7 7 0 0 0 5 9.5C5 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.4"/></svg>'
  };
  const LABEL = { hotel: "Hotel", hostel: "Hostel", apartment: "Apartment" };
  const U = {
    trip: T, hotels: T.hotels, nights: N, ICON, LABEL,
    city: T.meta.city, country: T.meta.country,
    dates: a.m === b.m ? `${a.d}–${b.d} ${MON[a.m - 1]} ${a.y}` : `${a.d} ${MON[a.m - 1]} – ${b.d} ${MON[b.m - 1]} ${b.y}`,
    eur: (n) => `${Math.round(n).toLocaleString("en-US").replace(/,/g, "\u2009")}\u00a0€`,
    night: (h) => Math.round(h.best.price_total / N),
    seller: (o) => (o.source.includes(">") ? o.source.split(">")[1].trim() : o.source),
    /* one line per seller, cheapest first, with the gap to the cheapest. Xotelo is only the aggregator: its own line repeats its cheapest seller, so it is dropped
       when it has sellers under it, and its links go to Tripadvisor (said so, not passed off as the seller's own page). */
    sellers(h) {
      const hasSub = h.offers.some((o) => o.source.startsWith("Xotelo >"));
      const m = new Map();
      h.offers.filter((o) => !(hasSub && o.source === "Xotelo")).filter((o) => h.best_basis === "bed" || o.basis !== "bed").forEach((o) => { const s = U.seller(o); if (!m.has(s) || o.price_total < m.get(s).price_total) m.set(s, { ...o, seller: s }); });
      const arr = [...m.values()].sort((x, y) => x.price_total - y.price_total);
      return arr.map((o) => ({ ...o, diff: o.price_total - arr[0].price_total, high: !!o.suspicious_high, open: o.via === "Xotelo" || o.source === "Xotelo" ? "Tripadvisor" : (o.via || o.seller),
        viaNote: o.via === "Xotelo" ? "via Tripadvisor" : o.via ? "via " + o.via : "" }));
    },
    basisNote: (h) => (h.best_basis === "bed" ? "per person, dorm bed" : h.best_basis === "listing" ? "whole place" : "room for 2"),
    stars: (h) => (h.stars ? "★".repeat(h.stars) : ""),
    rating: (h) => (h.rating ? h.rating.toFixed(1) : "–"),
    count: (cat) => (cat === "all" ? T.hotels.length : T.hotels.filter((h) => h.category === cat).length),
    list(cat, sort, q) {
      let l = T.hotels.filter((h) => (cat === "all" || h.category === cat) && (!q || h.name.toLowerCase().includes(q.toLowerCase())));
      const by = { price: (x, y) => x.best.price_total - y.best.price_total, rating: (x, y) => (y.rating || 0) - (x.rating || 0), sources: (x, y) => y.n_sources - x.n_sources || x.best.price_total - y.best.price_total };
      return l.sort(by[sort] || by.price);
    },
    /* position on a 0..1 square from lat/lng, for the simple maps (no tiles, mock only) */
    bounds() {
      const la = T.hotels.map((h) => h.lat), lo = T.hotels.map((h) => h.lng);
      return { la0: Math.min(...la), la1: Math.max(...la), lo0: Math.min(...lo), lo1: Math.max(...lo) };
    },
    xy(h) { const B = U.bounds(); return { x: (h.lng - B.lo0) / (B.lo1 - B.lo0 || 1), y: 1 - (h.lat - B.la0) / (B.la1 - B.la0 || 1) }; },
    okSources: T.meta.sources.filter((s) => s.ok).length, totalSources: T.meta.sources.length,
    lodgings: T.meta.counts.lodgings, rows: T.meta.counts.rows,
    esc: (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]))
  };
  /* source logos, same idea as the Travel page: the seller's own app icon (96 px, logos/), a letter when there is none */
  const LOGOS = [[/booking/i, "booking"], [/agoda/i, "agoda"], [/expedia/i, "expedia"], [/hotels\.com/i, "hotelscom"], [/trip\.com/i, "tripcom"], [/^hrs/i, "hrs"], [/trivago/i, "trivago"], [/hostelworld/i, "hostelworld"],
    [/airbnb/i, "airbnb"], [/accor/i, "accor"], [/abritel|vrbo/i, "abritel"], [/lastminute/i, "lastminute"], [/kayak/i, "kayak"], [/tripadvisor/i, "tripadvisor"], [/google/i, "google"], [/stayforlong/i, "stayforlong"],
    [/prestigia/i, "prestigia"], [/zenhotels/i, "zenhotels"], [/algotels/i, "algotels"], [/priceline/i, "priceline"], [/^vio(\.com)?$/i, "vio"]];
  /* the seller shown on a card: the cheapest cleaned seller (Xotelo's own line is only the aggregator), same as the first row of the panel */
  U.bestSeller = (h) => { const x = U.sellers(h); return x.length ? x[0].seller : U.seller(h.best); };
  U.logo = (name) => { const n = String(name || ""), hit = LOGOS.find(([re]) => re.test(n));
    if (hit) return `<img class="lg" src="logos/${hit[1]}.png" alt="" width="96" height="96" loading="lazy" decoding="async">`;
    if (/official/i.test(n)) return `<span class="lg lg0" aria-hidden="true">${ICON.hotel}</span>`;
    return `<span class="lg lg0" aria-hidden="true">${U.esc(n.trim().charAt(0).toUpperCase() || "?")}</span>`; };
  window.U = U;
})();
