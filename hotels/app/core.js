/* Stay mock, shared helpers: icons, logos, seller cleaning, the "view" of a place for a given set of sellers.
   No city is known here: everything comes from the data of the run (window.STAY_DATA[key] = {meta, hotels}). */
(function () {
  const S = (d, extra = "") => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" ${extra}>${d}</svg>`;
  const ICON = {
    hotel: S('<path d="M5 20V5a1 1 0 0 1 1-1h8a1 1 0 0 1 1 1v15M15 10h3a1 1 0 0 1 1 1v9M3 20h18M8.5 8h3M8.5 12h3M8.5 16h3"/>'),
    hostel: S('<path d="M3 4v16M21 4v16M3 9h18M3 16h18M7 9V7.5A1.5 1.5 0 0 1 8.5 6H11a1.5 1.5 0 0 1 1.5 1.5V9M13 16v-1.5a1.5 1.5 0 0 1 1.5-1.5H17a1.5 1.5 0 0 1 1.5 1.5V16"/>'),
    apartment: S('<path d="M3.5 11 12 4l8.5 7M5.5 9.5V20h13V9.5M10 20v-5.5h4V20"/>'),
    star: '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="m12 3 2.6 5.6 6.1.7-4.5 4.2 1.2 6L12 16.5 6.6 19.5l1.2-6L3.3 9.3l6.1-.7z"/></svg>',
    search: S('<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4 4"/>'),
    list: S('<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>'),
    link: S('<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>'),
    close: S('<path d="M6 6l12 12M18 6 6 18"/>'),
    heart: S('<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/>'),
    filter: S('<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>'),
    refresh: S('<path d="M20 11a8 8 0 1 0-2.3 5.7M20 5v6h-6"/>'),
    check: S('<path d="m5 12.5 4.5 4.5L19 7.5"/>'),
    warn: S('<path d="M12 4 2.8 19.5h18.4zM12 10v4.5M12 17v.01"/>'),
    info: S('<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5M12 8v.01"/>'),
    arrow: S('<path d="M5 12h14M13 6l6 6-6 6"/>'),
    back: S('<path d="M19 12H5M11 6l-6 6 6 6"/>'),
    bell: S('<path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15zM10 21h4"/>'),
    columns: S('<rect x="4" y="4" width="7" height="16" rx="2"/><rect x="13" y="4" width="7" height="16" rx="2"/>'),
    train: S('<rect x="6" y="3" width="12" height="14" rx="3"/><path d="M6 11h12M9 21l2-4M15 21l-2-4"/>'),
    clock: S('<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>'),
    sliders: S('<path d="M5 5v14M12 5v14M19 5v14"/><circle cx="5" cy="9" r="2" fill="currentColor"/><circle cx="12" cy="15" r="2" fill="currentColor"/><circle cx="19" cy="8" r="2" fill="currentColor"/>'),
    chevron: S('<path d="m6 9 6 6 6-6"/>'),
    pc: S('<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>'),
    users: S('<circle cx="9" cy="8.5" r="3"/><path d="M3.5 19a5.5 5.5 0 0 1 11 0M16 5.8a3 3 0 0 1 0 5.4M17.5 14.3A5.5 5.5 0 0 1 20.5 19"/>'),
    pin: S('<path d="M12 21s7-6.2 7-11.5A7 7 0 0 0 5 9.5C5 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.4"/>'),
    gear: S('<circle cx="12" cy="12" r="3"/><path d="M19.4 14a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V20a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.9.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1H4a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.9.3H10a1.7 1.7 0 0 0 1-1.5V4a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9V10a1.7 1.7 0 0 0 1.5 1H20a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>'),
    map: S('<path d="M9 4 3.5 6v14L9 18l6 2 5.5-2V4L15 6zM9 4v14M15 6v14"/>'),
    plus: S('<path d="M12 5v14M5 12h14"/>'),
    minus: S('<path d="M5 12h14"/>'),
    stop: S('<rect x="6" y="6" width="12" height="12" rx="2.5"/>'),
    play: S('<path d="M8 5.5v13l11-6.5z"/>'),
    home: S('<path d="M4 11 12 4l8 7M6 10v10h12V10"/>'),
    trash: S('<path d="M5 7h14M10 7V5h4v2M7 7l1 12h8l1-12"/>')
  };
  const LABEL = { hotel: "Hotel", hostel: "Hostel", apartment: "Apartment" };
  const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const DOW = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const eur = (n) => `${Math.round(n).toLocaleString("en-US").replace(/,/g, "\u2009")}\u00a0€`;
  const pd = (s) => { const [y, m, d] = s.split("-").map(Number); return new Date(Date.UTC(y, m - 1, d)); };
  const nightsBetween = (a, b) => Math.round((pd(b) - pd(a)) / 864e5);
  const dateRange = (a, b) => { const x = pd(a), y = pd(b), same = x.getUTCMonth() === y.getUTCMonth() && x.getUTCFullYear() === y.getUTCFullYear();
    return same ? `${x.getUTCDate()}–${y.getUTCDate()} ${MON[x.getUTCMonth()]} ${x.getUTCFullYear()}` : `${x.getUTCDate()} ${MON[x.getUTCMonth()]} – ${y.getUTCDate()} ${MON[y.getUTCMonth()]} ${y.getUTCFullYear()}`; };
  const dayLabel = (s) => { const x = pd(s); return `${DOW[x.getUTCDay()]} ${x.getUTCDate()} ${MON[x.getUTCMonth()]}`; };

  /* source logos, same idea as the Travel page: the seller's own app icon (96 px, logos/), a letter when there is none */
  const LOGOS = [[/booking/i, "booking"], [/agoda/i, "agoda"], [/expedia/i, "expedia"], [/hotels\.com/i, "hotelscom"], [/trip\.com/i, "tripcom"], [/^hrs/i, "hrs"], [/trivago/i, "trivago"], [/hostelworld/i, "hostelworld"],
    [/airbnb/i, "airbnb"], [/accor/i, "accor"], [/abritel|vrbo/i, "abritel"], [/lastminute/i, "lastminute"], [/kayak/i, "kayak"], [/tripadvisor|xotelo/i, "tripadvisor"], [/google/i, "google"], [/stayforlong/i, "stayforlong"],
    [/prestigia/i, "prestigia"], [/zenhotels/i, "zenhotels"], [/algotels/i, "algotels"], [/priceline/i, "priceline"], [/^vio(\.com)?$/i, "vio"]];
  const logo = (name) => { const n = String(name || ""), hit = LOGOS.find(([re]) => re.test(n));
    if (hit) return `<img class="lg" src="logos/${hit[1]}.png" alt="" width="96" height="96" loading="lazy" decoding="async">`;
    if (/official/i.test(n)) return `<span class="lg lg0" aria-hidden="true">${ICON.hotel}</span>`;
    return `<span class="lg lg0" aria-hidden="true">${esc(n.trim().charAt(0).toUpperCase() || "?")}</span>`; };

  /* the sources the cloud run asks, in the order of the run; "id" is the key used in meta.sources */
  const SRC = {
    xotelo: { name: "Xotelo", sub: "Tripadvisor's sellers", logo: "Tripadvisor" }, hostelworld: { name: "Hostelworld" }, airbnb: { name: "Airbnb" }, booking: { name: "Booking.com" },
    agoda: { name: "Agoda" }, tripcom: { name: "Trip.com" }, accor: { name: "Accor" }, hrs: { name: "HRS" }, trivago: { name: "Trivago" }, expedia: { name: "Expedia" }, google_hotels: { name: "Google Hotels" }
  };
  /* sources that do not run in the cloud, with the plain reason (so the sources sheet is honest about them) */
  const NOT_CLOUD = [
    { name: "Google Hotels", why: "Google answers its own error page to cloud servers. Works from a home PC about 3 loads in 10.", tag: "Home PC only" },
    { name: "Kayak", why: "Shows a robot check ('I'm not a robot') that cloud servers cannot pass.", tag: "Home PC only" },
    { name: "Hotels.com", why: "Refuses cloud servers outright. Its prices still arrive through Xotelo, and Expedia is the same group.", tag: "Blocked" },
    { name: "Abritel", why: "Refuses cloud servers outright.", tag: "Blocked" },
    { name: "Lastminute", why: "Built, left out for now: it is slow and about 1 run in 3 returns only part of its pages.", tag: "Left out" }
  ];
  const srcId = (offerSource) => { const s = String(offerSource).split(">")[0].trim().toLowerCase();
    return s.startsWith("xotelo") ? "xotelo" : s.startsWith("trip.com") ? "tripcom" : s.startsWith("booking") ? "booking" : s.startsWith("hostelworld") ? "hostelworld" : s.startsWith("google") ? "google_hotels" : s; };
  /* the seller answered, it just has nothing for this place (a small town with no hostels, a city it does not list) */
  const noListing = (err) => /no city page|no hostels|no hotels (found|listed)/i.test(String(err || ""));
  const failReason = (err, id) => { const e = String(err || "");
    if (/showed no price/i.test(e)) return "Listed some places but showed no prices for these dates (small towns often show 'pay at the hotel' only)";
    if (/city '.*' not found/i.test(e)) return "Could not find this city on the site: its lookup missed it, so its places are missing"
    if (/no dated deals|form flow|calendar changed/i.test(e)) return "Its search page blocked or changed this time, so no prices were read";
    if (/429|too many/i.test(e)) return "Rate-limited: the site would not answer this server";
    if (/google/i.test(e) || id === "google_hotels") return "Google refuses cloud servers";
    if (/robot|captcha/i.test(e)) return "Asked for a robot check, which we never bypass";
    if (/runner|start/i.test(e)) return "The cloud server never started";
    return "Did not answer"; };

  const seller = (o) => (o.source.includes(">") ? o.source.split(">")[1].trim() : o.source);
  /* one line per seller, cheapest first. Xotelo is only the aggregator: its own line is dropped when it has sellers under it. */
  function sellers(v) {
    const hasSub = v.offers.some((o) => o.source.startsWith("Xotelo >")), m = new Map();
    v.offers.filter((o) => !(hasSub && o.source === "Xotelo")).filter((o) => v.best_basis === "bed" || o.basis !== "bed").forEach((o) => { const s = seller(o); if (!m.has(s) || o.price_total < m.get(s).price_total) m.set(s, { ...o, seller: s }); });
    const arr = [...m.values()].sort((x, y) => x.price_total - y.price_total), top = arr.find((o) => !o.suspicious_high) || arr[0];
    return arr.map((o) => ({ ...o, diff: o.price_total - (top ? top.price_total : 0), high: !!o.suspicious_high, open: o.via === "Xotelo" || o.source === "Xotelo" ? "Tripadvisor" : (o.via || o.seller), viaNote: o.via === "Xotelo" ? "via Tripadvisor" : o.via ? "via " + o.via : "" }));
  }
  /* a place as seen with only the sellers that answered: its offers are cut to those sellers and the best price is worked out again */
  function view(h, done) {
    const offers = h.offers.filter((o) => done.has(srcId(o.source)));
    if (!offers.length) return null;
    const bed = h.best_basis === "bed", pool = offers.filter((o) => bed || o.basis !== "bed"), base = pool.length ? pool : offers;
    const clean = base.filter((o) => !o.suspicious_high && !o.suspicious_low), c2 = clean.length ? clean : base, pref = bed ? c2.filter((o) => o.basis === "bed") : c2;
    const best = (pref.length ? pref : c2).reduce((a, b) => (b.price_total < a.price_total ? b : a));
    const v = { ...h, offers, best }; v._s = sellers(v); v.n = v._s.filter((o) => !o.high).length; v.sellerName = v._s.length ? v._s[0].seller : seller(best); return v;
  }
  window.Core = { noListing, ICON, LABEL, MON, esc, eur, pd, nightsBetween, dateRange, dayLabel, logo, SRC, NOT_CLOUD, srcId, failReason, seller, sellers, view };
})();
