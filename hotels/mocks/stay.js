/* Stay mock: every screen of the lodging app on real recorded runs (stay-data-<city>.js). No city is built in: the city is whatever is typed,
   and only cities with a recorded run can show prices here (the real app runs any city). Screens: search, waiting, results, place panel,
   sources, filters, shortlist + compare, price watch, and every empty / error state. */
(() => {
  const C = window.Core, { esc, eur, ICON } = C, DATA = window.STAY_DATA, KEYS = Object.keys(DATA);
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  const store = { get(k, d) { try { const v = JSON.parse(localStorage.getItem(k)); return v == null ? d : v; } catch { return d; } }, set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} } };
  const demo = Object.assign({ scenario: "normal", speed: 24, train: false, example: false, night: false }, store.get("stay.demo", {}));
  const saveDemo = () => store.set("stay.demo", demo);
  const norm = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
  const lev = (a, b) => { const d = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)]); for (let j = 1; j <= b.length; j++) d[0][j] = j;
    for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1)); return d[a.length][b.length]; };
  function resolveCity(text) {
    const t = norm(text); if (!t) return { kind: "empty" };
    for (const k of KEYS) if (norm(DATA[k].meta.city) === t) return { kind: "ok", key: k };
    let best = null; for (const k of KEYS) { const dd = lev(t, norm(DATA[k].meta.city)); if (dd <= 2 && (!best || dd < best.dd)) best = { key: k, dd }; }
    return best ? { kind: "typo", key: best.key } : { kind: "unknown" };
  }
  const today = () => new Date().toISOString().slice(0, 10);
  const ago = (iso) => { const m = Math.max(1, Math.round((Date.now() - new Date(iso)) / 60000)); return m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} day${Math.round(m / 1440) > 1 ? "s" : ""} ago`; };
  const ageH = (iso) => (Date.now() - new Date(iso)) / 36e5;
  const when = (iso) => { const d = new Date(iso); return `${d.getDate()} ${C.MON[d.getMonth()]}, ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`; };
  const view$ = $("#view"), toast = (msg, ms = 2600) => { const t = $("#toast"); t.textContent = msg; t.classList.add("on"); clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove("on"), ms); };
  const say = (msg) => { $("#live").textContent = ""; setTimeout(() => $("#live").textContent = msg, 30); };

  /* ---------- the sets of sellers and the views of a place ---------- */
  const memo = new Map();
  const views = (key, set) => { const sig = key + "|" + [...set].sort().join(","); if (!memo.has(sig)) memo.set(sig, DATA[key].hotels.map((h) => C.view(h, set)).filter(Boolean)); return memo.get(sig); };
  const allOk = (key) => new Set(DATA[key].meta.sources.filter((s) => s.ok).map((s) => s.source));
  const night = (v, key) => Math.round(v.best.price_total / DATA[key].meta.nights);
  const unit = (v) => v.best_basis === "bed" ? "/ bed / night" : "/ night";
  const basisNote = (v) => v.best_basis === "bed" ? "per person, dorm bed" : v.best_basis === "listing" ? "whole place" : "room for 2";
  const lastReq = () => store.get("stay.lastReq", null);
  const lastRun = () => store.get("stay.last", null);

  /* ---------- settings (defaults for new searches), tracked searches, daily budget ---------- */
  const ALL_TYPES = ["hotel", "hostel", "apartment"], BUDGET = 20;
  const SET0 = { types: ALL_TYPES, maxPrice: "", minRating: 0, every: 12, notify: true, quiet: true };
  const settings = () => Object.assign({}, SET0, store.get("stay.settings", {}));
  const budget = () => { const b = store.get("stay.budget", null); return b && b.day === today() ? b.used : 0; };
  const spend = () => store.set("stay.budget", { day: today(), used: budget() + 1 });
  const tracks = () => store.get("stay.tracks", []);
  const saveTracks = (a) => store.set("stay.tracks", a);
  const trackOf = (key) => tracks().find((t) => t.key === key);
  const patchTrack = (key, fn) => { const a = tracks(), t = a.find((x) => x.key === key); if (t) { fn(t); saveTracks(a); } return t; };
  const lastFor = (key) => { const t = trackOf(key); if (t && t.okIds) return { key, in: t.in, out: t.out, okIds: t.okIds, at: t.lastAt, scenario: t.lastAt ? "run" : "recorded" }; const L = lastRun(); return L && L.key === key ? L : null; };
  const passes = (c, v, key) => c.types.includes(v.category) && (!c.maxPrice || night(v, key) <= +c.maxPrice) && (!c.minRating || (v.rating || 0) >= +c.minRating);
  const trackSet = (t) => (t.okIds && t.okIds.length ? new Set(t.okIds) : allOk(t.key));
  const matchOf = (t) => { const V = views(t.key, trackSet(t)).filter((v) => passes(t.choices, v, t.key)), rooms = V.filter((v) => v.best_basis !== "bed"), pool = rooms.length ? rooms : V; return { n: V.length, cheapest: pool.length ? Math.min(...pool.map((v) => night(v, t.key))) : null }; };
  const TYPE_NAME = { hotel: "Hotels", hostel: "Hostels", apartment: "Apartments" };
  const everyText = (h) => (!h ? "Check once" : h === 24 ? "Every day" : `Every ${h} hours`);
  const choiceChips = (c) => [c.types.length === 3 ? "All types" : c.types.map((x) => TYPE_NAME[x]).join(" + "), ...(c.maxPrice ? [`Up to ${eur(+c.maxPrice)} a night`] : []), ...(+c.minRating ? [`Rating ${c.minRating}+`] : []), everyText(c.every)];
  const untilText = (ms) => { const m = Math.max(1, Math.round(ms / 60000)); return m < 60 ? `${m} min` : m < 1440 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${Math.round(m / 1440)} days`; };
  const km = (la1, lo1, la2, lo2) => { const r = Math.PI / 180, a = Math.sin((la2 - la1) * r / 2) ** 2 + Math.cos(la1 * r) * Math.cos(la2 * r) * Math.sin((lo2 - lo1) * r / 2) ** 2; return 12742 * Math.asin(Math.sqrt(a)); };
  const isQuiet = () => { const h = demo.night ? 23 : new Date().getHours(); return settings().quiet && (h >= 22 || h < 8); };
  /* a tiny skyline whose windows light up one after another, a scan beam, used on running tickets and live strips */
  const SCENE = (() => { const B = [[2, 14, 12], [17, 6, 14], [34, 12, 11], [48, 3, 15], [66, 16, 14]]; let w = "", i = 0, bl = "";
    B.forEach(([x, y, wd]) => { bl += `<rect x="${x}" y="${y}" width="${wd}" height="${32 - y}" rx="2"/>`; for (let cy = y + 4; cy < 28; cy += 6) for (let cx = x + 3; cx < x + wd - 3; cx += 5) w += `<rect class="w" x="${cx}" y="${cy}" width="2.6" height="3" style="--d:${((i++ * 37) % 17) / 10}"/>`; });
    return `<svg class="scn" viewBox="0 0 84 32" aria-hidden="true" focusable="false"><g class="bl">${bl}</g>${w}<rect class="beam" x="0" y="0" width="6" height="32"/></svg>`; })();

  /* ---------- router ---------- */
  const runs = {}; let tick = null, lastRoute = "";
  const parse = () => { const h = location.hash.slice(1) || "/", [path, qs] = h.split("?"); return { parts: path.split("/").filter(Boolean), q: Object.fromEntries(new URLSearchParams(qs || "")) }; };
  const go = (path) => { if (location.hash.slice(1) === path) render(); else location.hash = path; };
  const curKey = () => (lastRun() && DATA[lastRun().key] ? lastRun().key : lastReq() && DATA[lastReq().key] ? lastReq().key : null);
  const short = () => store.get("stay.short", {});
  const shortOf = (key) => short()[key] || [];
  function nav(active) {
    const key = curKey(), n = key ? shortOf(key).length : 0, wn = tracks().filter((t) => t.unseen).length;
    const items = [["search", "Search", ICON.search, "#/"], ["results", "Results", ICON.list, key && lastRun() ? `#/r/${key}` : "#/"], ["shortlist", "Shortlist", ICON.heart, key ? `#/s/${key}` : "#/s/none", n], ["watch", "Watch", ICON.bell, "#/w", wn]];
    const h = items.map(([id, label, ic, href, b]) => `<a href="${href}" ${active === id ? 'aria-current="page"' : ""}>${ic}<span>${label}</span>${b ? `<span class="badge">${b}</span>` : ""}</a>`).join("");
    $("#tabs").innerHTML = h; $("#dock").innerHTML = h; $("#dock").classList.add("glass");
  }
  function render() {
    closeAll(true); clearInterval(tick); tick = null; const r = parse(), [a, key] = r.parts; let screen = "search";
    window.scrollTo(0, 0);
    if (!a) search(); else if (a === "wait" && DATA[key]) { screen = "search"; wait(key); } else if (a === "r" && DATA[key]) { screen = "results"; results(key, r.q); }
    else if (a === "s") { screen = "shortlist"; shortlist(DATA[key] ? key : curKey()); } else if (a === "w") { screen = "watch"; watchScreen(); } else search();
    nav(screen);
    const h = $("h1", view$); if (h) { h.tabIndex = -1; if (lastRoute !== a + key) h.focus({ preventScroll: true }); say(h.textContent); } lastRoute = a + key;
  }
  addEventListener("hashchange", render);

  /* ---------- tiny spring + segmented control (same as the glance mock) ---------- */
  class Spring {
    constructor(v, on) { this.x = v; this.v = 0; this.t = v; this.on = on; this.raf = 0; this.last = 0; }
    to(t, { damping = 1, response = .4 } = {}) { this.t = t; this.damping = damping; this.w = 2 * Math.PI / response; if (!this.raf) { this.last = performance.now(); this.raf = requestAnimationFrame((n) => this.tick(n)); } }
    set(v) { cancelAnimationFrame(this.raf); this.raf = 0; this.x = v; this.t = v; this.v = 0; this.on(v); }
    tick(now) { const dt = Math.min(.032, (now - this.last) / 1000); this.last = now; const steps = Math.ceil(dt / .004), h = dt / steps;
      for (let i = 0; i < steps; i++) { const a = -this.w * this.w * (this.x - this.t) - 2 * this.damping * this.w * this.v; this.v += a * h; this.x += this.v * h; }
      if (Math.abs(this.x - this.t) < .05 && Math.abs(this.v) < .5) { this.x = this.t; this.v = 0; this.raf = 0; this.on(this.x); return; } this.on(this.x); this.raf = requestAnimationFrame((n) => this.tick(n)); }
  }
  function segment(root, items, cur, pick) {
    root.innerHTML = '<span class="thumb"></span>'; const thumb = root.firstChild, sx = new Spring(0, (x) => thumb.style.transform = `translateX(${x}px)`), sw = new Spring(10, (w) => thumb.style.width = w + "px");
    const move = (first) => { const b = root.querySelector('[aria-pressed="true"]'); if (!b) return; const l = b.offsetLeft, w = b.offsetWidth; if (first || reduce.matches) { sx.set(l); sw.set(w); } else { sx.to(l, { damping: .82, response: .38 }); sw.to(w, { damping: .9, response: .34 }); } };
    items.forEach(([val, label, icon, n]) => { const b = document.createElement("button"); b.type = "button"; b.dataset.v = val; b.setAttribute("aria-pressed", String(cur === val));
      b.innerHTML = `${icon || ""}<span>${label}</span>${n != null ? `<span class="n">${n}</span>` : ""}`; root.appendChild(b);
      b.addEventListener("click", () => { root.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", String(x === b))); move(); pick(val); }); });
    requestAnimationFrame(() => move(true)); const ro = new ResizeObserver(() => move(true)); ro.observe(root); document.fonts && document.fonts.ready.then(() => move(true));
  }

  /* ---------- overlays: place panel + modal, with inert background, focus return and a focus trap ---------- */
  let openCard = null, anim = null, retFocus = null, modalOpen = false;
  const lock = (on) => { $("#app").inert = on; $("#dock").inert = on; };
  const focusables = (el) => $$('a[href],button:not([disabled]),input:not([disabled]),select,[tabindex]:not([tabindex="-1"])', el).filter((x) => x.offsetParent !== null || x === document.activeElement);
  addEventListener("keydown", (e) => {
    const box = openCard !== null || $("#sheet").classList.contains("on") ? $("#sheet") : modalOpen ? $("#modal") : null;
    if (e.key === "Escape") { if ($("#demo").classList.contains("on")) { toggleDemo(false); return; } if ($("#settings").classList.contains("on")) { toggleSettings(false); return; } if (box === $("#sheet")) { e.preventDefault(); closeSheet(true); } else if (box) { e.preventDefault(); closeModal(); } }
    if (e.key === "Tab" && box) { const f = focusables(box); if (!f.length) return; const first = f[0], last = f[f.length - 1];
      if (e.shiftKey && (document.activeElement === first || !box.contains(document.activeElement))) { e.preventDefault(); last.focus(); } else if (!e.shiftKey && (document.activeElement === last || !box.contains(document.activeElement))) { e.preventDefault(); first.focus(); } }
  });
  function closeAll(instant) { if ($("#sheet").classList.contains("on")) closeSheet(true, true); if (modalOpen) closeModal(true); }
  const sheet = $("#sheet"), scrim = $("#scrim"), modal = $("#modal");
  const clipFor = (card) => { const sr = sheet.getBoundingClientRect(); if (!card || !card.isConnected) return "inset(40% 20% 40% 20% round 28px)"; const cr = card.getBoundingClientRect(); return `inset(${cr.top - sr.top}px ${sr.right - cr.right}px ${sr.bottom - cr.bottom}px ${cr.left - sr.left}px round 28px)`; };
  function openModal(html, { title, onOpen, foot } = {}) {
    closeModal(true); retFocus = document.activeElement; modal.innerHTML = `<div class="mhead"><h2 id="mtitle">${esc(title)}</h2><button class="x" type="button" aria-label="Close" data-close>${ICON.close}</button></div><div class="mbody">${html}${foot ? `<div class="mfoot">${foot}</div>` : ""}</div>`;
    modal.className = "modal on"; modalOpen = true; scrim.classList.add("on"); lock(true); $("[data-close]", modal).addEventListener("click", () => closeModal()); onOpen && onOpen(modal);
    const f = focusables(modal); (f[1] || f[0]).focus({ preventScroll: true });
  }
  function closeModal(instant) {
    if (!modalOpen) return; modalOpen = false; const done = () => { modal.className = "modal"; modal.innerHTML = ""; };
    if (instant || reduce.matches) done(); else { modal.className = "modal off"; setTimeout(() => { if (!modalOpen) done(); }, 180); }
    if (!$("#sheet").classList.contains("on")) { scrim.classList.remove("on"); lock(false); if (retFocus && retFocus.isConnected && !instant) retFocus.focus({ preventScroll: true }); }
  }
  scrim.addEventListener("pointerdown", () => { if (modalOpen) closeModal(); else closeSheet(false); });

  /* ================= SEARCH ================= */
  function search() {
    const req = lastReq(); let city = "", ci = "", co = "", from = demo.train;
    if (from) { city = DATA.berlin.meta.city; ci = DATA.berlin.meta.checkin; co = DATA.berlin.meta.checkout; } else if (req && DATA[req.key]) { city = DATA[req.key].meta.city; ci = req.in; co = req.out; }
    const saved = KEYS.map((k) => ({ k, m: DATA[k].meta, n: views(k, allOk(k)).length }));
    view$.innerHTML = `<div class="screen">
      <div class="hero"><h1>Where are you staying?</h1><p class="lede">Hotels, hostels and apartments from ten sellers in one list, each priced for your dates.</p></div>
      ${from ? `<div class="banner glass" role="note">${ICON.train}<div><b>Prefilled from your train: Lyon → ${esc(city)}</b><span>Arrive Fri 5 Mar 14:20 · back Mon 8 Mar 09:10. Edit anything below.</span></div></div>` : ""}
      <form class="form glass" id="f" novalidate>
        <div class="fields">
          <div class="field" id="fc"><label for="city">City</label><input id="city" name="city" list="cities" autocomplete="off" placeholder="Any city" value="${esc(city)}" aria-describedby="err"><datalist id="cities">${KEYS.map((k) => `<option value="${esc(DATA[k].meta.city)}">`).join("")}</datalist></div>
          <div class="field" id="fi"><label for="in">Check-in</label><input id="in" type="date" min="${today()}" value="${ci}"></div>
          <div class="field" id="fo"><label for="out">Check-out</label><input id="out" type="date" min="${today()}" value="${co}"></div>
        </div>
        <div class="row"><span class="pill" id="nn">${ICON.clock}<span>${ci && co ? nightsText(ci, co) : "Pick your dates"}</span></span>
          <span class="guest"><button class="pill" type="button" id="gbtn" aria-expanded="false">${ICON.users}2 adults · 1 room ${ICON.info}</button><span class="note" id="gnote" hidden>Every seller is searched for 2 adults in 1 room. A guest picker would mean changing all ten sellers, so the app shows what it really searched instead of pretending to offer a choice.</span></span>
          <button class="btn" type="submit" style="margin-left:auto">${ICON.search} Search</button></div>
        <div class="errline" id="err" role="alert" aria-live="polite"></div>
      </form>
      <div class="how"><div class="glass"><b>About 8 minutes</b>Ten sellers are asked at the same time, from cloud servers. You can watch each one and open early results.</div><div class="glass"><b>Same place, one row</b>The same hotel found on several sellers is merged, with a price per seller.</div><div class="glass"><b>Private by design</b>Your city and dates never appear in public logs: the cloud only receives a job id.</div></div>
      <div class="sechd"><h2>Saved results</h2><span class="hint">Recorded runs, open instantly</span></div>
      <div class="saved">${saved.map((s) => `<button class="sv glass" type="button" data-open="${s.k}"><b>${esc(s.m.city)}</b><span class="small">${C.dateRange(s.m.checkin, s.m.checkout)} · ${s.m.nights} nights</span><span class="a">${ICON.clock} Ran ${ago(s.m.generated_at)} · ${s.n} places in this mock</span></button>`).join("")}</div>
    </div>`;
    const f = $("#f"), errEl = $("#err"), upd = () => { const a = $("#in").value, b = $("#out").value; $("#nn span").textContent = a && b ? nightsText(a, b) : "Pick your dates"; };
    $("#in").addEventListener("change", () => { const a = $("#in").value, b = $("#out"); if (a && (!b.value || b.value <= a)) { const d = C.pd(a); d.setUTCDate(d.getUTCDate() + 3); b.value = d.toISOString().slice(0, 10); } upd(); });
    $("#out").addEventListener("change", upd);
    $("#gbtn").addEventListener("click", () => { const n = $("#gnote"), open = n.hidden; n.hidden = !open; $("#gbtn").setAttribute("aria-expanded", String(open)); });
    $$("[data-open]").forEach((b) => b.addEventListener("click", () => { const k = b.dataset.open, m = DATA[k].meta; store.set("stay.lastReq", { key: k, in: m.checkin, out: m.checkout }); store.set("stay.last", { key: k, in: m.checkin, out: m.checkout, okIds: [...allOk(k)], at: Date.now(), scenario: "recorded" }); go(`/r/${k}`); }));
    const fail = (msg, ...ids) => { errEl.innerHTML = `${ICON.warn}<span>${msg}</span>`; ["fc", "fi", "fo"].forEach((id) => $("#" + id).classList.toggle("bad", ids.includes(id))); };
    f.addEventListener("submit", (e) => {
      e.preventDefault(); errEl.innerHTML = ""; $$(".field", f).forEach((x) => x.classList.remove("bad"));
      const ct = $("#city").value.trim(), a = $("#in").value, b = $("#out").value, r = resolveCity(ct);
      if (r.kind === "empty") return fail("Type the city you are going to.", "fc");
      if (!a || !b) return fail("Pick a check-in and a check-out date.", !a ? "fi" : "fo");
      if (a < today()) return fail("Check-in is in the past.", "fi");
      if (b <= a) return fail("Check-out must be after check-in.", "fo");
      if (demo.scenario === "limit" || budget() >= BUDGET) return fail("You have used all 20 searches for today, and the count starts again tomorrow. The saved results below still open.", "fc");
      if (r.kind === "typo") { errEl.innerHTML = `${ICON.warn}<span>We could not find “${esc(ct)}”. Did you mean <button class="linkbtn" type="button" id="fix">${esc(DATA[r.key].meta.city)}</button>?</span>`; $("#fc").classList.add("bad"); $("#fix").addEventListener("click", () => { $("#city").value = DATA[r.key].meta.city; f.requestSubmit(); }); return; }
      if (r.kind === "unknown") { errEl.innerHTML = `${ICON.info}<span>This mock only has recorded prices for ${KEYS.map((k) => `<button class="linkbtn" type="button" data-fill="${k}">${esc(DATA[k].meta.city)}</button>`).join(", ")}. The real app looks up any city first, then asks the sellers.</span>`; $("#fc").classList.add("bad");
        $$("[data-fill]", errEl).forEach((x) => x.addEventListener("click", () => { $("#city").value = DATA[x.dataset.fill].meta.city; f.requestSubmit(); })); return; }
      startTrack(r.key, a, b);
    });
  }
  const nightsText = (a, b) => { const n = C.nightsBetween(a, b); return n > 0 ? `${n} night${n > 1 ? "s" : ""} · ${C.dayLabel(a)} to ${C.dayLabel(b)}` : "Check-out must be after check-in"; };

  /* ================= WAIT ================= */
  function planRun(key, scenario) {
    const meta = DATA[key].meta; let seed = [...key].reduce((s, c) => s + c.charCodeAt(0), 7); const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const srcs = meta.sources.map((s) => { let ok = s.ok, err = s.error || ""; const secs = Math.max(2, Math.round(s.secs || 20));
      if (scenario === "partial" && (s.source === "expedia" || s.source === "trivago")) { ok = false; err = s.source === "expedia" ? "HTTP 429 Too Many Requests" : "robot check"; }
      if (scenario === "none") { ok = false; err = "runner did not start"; }
      const setup = scenario === "none" ? 8 + rnd() * 14 : 140 + rnd() * 120, start = 40 + setup; return { id: s.source, ok, err, rows: ok ? s.rows : 0, secs, start, fin: start + (scenario === "none" ? 6 : secs) }; });
    const last = Math.max(...srcs.map((x) => x.fin)); return { srcs, mergeAt: last + 4, done: scenario === "none" ? last + 6 : last + 60 };
  }
  /* ---- runs: several can be active at once (one per tracked city), each with its own clock ---- */
  const tNow = (r) => (r ? Math.min((performance.now() - r.t0) / 1000 * demo.speed, r.plan.done + 1) : 0);
  function startRun(key, a, b, auto) {
    if (runs[key] && !runs[key].finished) return runs[key];
    spend(); patchTrack(key, (t) => { t.checking = true; t.nextAt = null; }); if (!auto) store.set("stay.lastReq", { key, in: a, out: b });
    return (runs[key] = { key, in: a, out: b, t0: performance.now(), plan: planRun(key, demo.scenario), scenario: demo.scenario, finished: false, earlySet: null, auto: !!auto });
  }
  const choicesFrom = (st) => ({ types: st.types.length ? st.types.slice() : ALL_TYPES.slice(), maxPrice: st.maxPrice, minRating: +st.minRating || 0, every: +st.every });
  function makeTrack(key, a, b, seed) {
    const arr = tracks(); let t = arr.find((x) => x.key === key); const fresh = !t;
    if (fresh) { t = { id: Date.now(), key, city: DATA[key].meta.city, created: Date.now(), runs: 0, points: [], checking: false, nextAt: null, okIds: null, lastAt: null }; arr.push(t); }
    Object.assign(t, { in: a, out: b, nights: C.nightsBetween(a, b), choices: choicesFrom(settings()), stopped: false, ended: false, unseen: false, lastErr: "" });
    if (!fresh) Object.assign(t, { okIds: null, points: [], runs: 0, lastAt: null });
    if (seed && seed.okIds) { t.okIds = seed.okIds; t.lastAt = seed.at || null; const m = matchOf(t); t.points = [{ t: seed.at || Date.now(), v: m.cheapest, n: m.n }]; t.nextAt = t.choices.every ? Date.now() + t.choices.every * 36e5 : null; }
    saveTracks(arr); return t;
  }
  /* the Search button: make (or update) the tracked search for this city, start the first check, go to Watch */
  function startTrack(key, a, b) {
    makeTrack(key, a, b); delete runs[key]; startRun(key, a, b, false); go("/w"); toast(`Tracking ${DATA[key].meta.city} · first check started`);
  }
  /* ---- the push notice (simulated here: the real app sends a phone push; the iPhone needs Add to Home Screen first) ---- */
  const noticeEl = document.createElement("div"); noticeEl.className = "notice glass"; noticeEl.id = "notice"; noticeEl.setAttribute("role", "status"); document.body.appendChild(noticeEl);
  function showNotice(title, body, key) {
    noticeEl.innerHTML = `<div class="nh"><span class="ni">${ICON.hotel}</span><b>Stay</b><small>now</small><button class="nx" type="button" aria-label="Dismiss">${ICON.close}</button></div><div class="nt">${esc(title)}</div><div class="nb">${esc(body)}</div>${key ? `<div class="row"><button class="btn sm" type="button" data-open>${ICON.list} Open results</button></div>` : ""}`;
    noticeEl.classList.add("on"); clearTimeout(showNotice.t); showNotice.t = setTimeout(() => noticeEl.classList.remove("on"), 9000);
    $(".nx", noticeEl).addEventListener("click", () => noticeEl.classList.remove("on")); const ob = $("[data-open]", noticeEl); if (ob) ob.addEventListener("click", () => { noticeEl.classList.remove("on"); go(`/r/${key}`); });
  }
  function notify(t, kind) {
    const st = settings(); if (!st.notify || !t) return; const m = t.okIds ? matchOf(t) : { n: 0, cheapest: null };
    const title = kind === "fail" ? `${t.city}: nothing came back` : `${t.city}: new prices are in`, body = kind === "fail" ? "None of the sellers answered. Trying again in about an hour." : m.n ? `${m.n} place${m.n === 1 ? "" : "s"} match your choices, cheapest ${eur(m.cheapest)} a night.` : "No place matches your choices yet. Loosen one of them in Settings.";
    if (isQuiet()) return;
    showNotice(title, body, kind === "fail" ? "" : t.key); say(`${title}. ${body}`);
    try { if (typeof Notification !== "undefined" && Notification.permission === "granted") new Notification(title, { body }); } catch {}
  }
  /* ---- the background clock: finishes runs, starts the checks that are due, stops searches after check-in ---- */
  function bgTick() {
    Object.values(runs).forEach((r) => { if (!r.finished && tNow(r) >= r.plan.done) finish(r); });
    const now = Date.now(); let changed = false;
    tracks().forEach((t) => { if (t.checking || t.stopped || !t.nextAt || now < t.nextAt) return; changed = true;
      if (t.in < today()) return void patchTrack(t.key, (x) => { x.stopped = true; x.ended = true; x.nextAt = null; });
      if (budget() >= BUDGET || demo.scenario === "limit") return void patchTrack(t.key, (x) => { x.nextAt = now + 36e5; x.lastErr = "All 20 runs for today are used. Trying again in an hour."; });
      startRun(t.key, t.in, t.out, true); });
    if (changed && parse().parts[0] === "w") watchScreen();
  }
  const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  function wait(key) {
    const r = runs[key];
    if (!r || r.finished) { if (r && r.finished) return go(`/r/${key}`); return go(trackOf(key) ? "/w" : "/"); }
    const meta = DATA[key].meta, cd = C.dateRange(r.in, r.out), nn = C.nightsBetween(r.in, r.out);
    view$.innerHTML = `<div class="screen">
      <div class="waitHead"><div><h1>Searching ${esc(meta.city)}</h1><p class="sub"><b>${cd}</b> · ${nn} night${nn > 1 ? "s" : ""} · 2 adults, 1 room</p></div>
        <div class="clock"><span id="clk">0:00</span><small>about 8 minutes in real time · demo runs ×${demo.speed} faster</small></div></div>
      <div class="stages" id="stages"><div class="stage" data-s="0"><i>1</i>Find the city</div><div class="stage" data-s="1"><i>2</i>Ask the sellers</div><div class="stage" data-s="2"><i>3</i>Merge the same place</div></div>
      <div class="bigbar" role="progressbar" aria-label="Search progress" aria-valuemin="0" aria-valuemax="100"><i id="pbar"></i></div>
      <div class="tickets" id="tickets">${r.plan.srcs.map((s) => { const m = C.SRC[s.id] || { name: s.id }; return `<div class="tk glass queued" data-id="${s.id}">${C.logo(m.logo || m.name)}<b>${esc(m.name)}</b><span class="st"></span>${SCENE}</div>`; }).join("")}</div>
      <div class="waitFoot"><button class="btn" id="early" type="button" hidden>${ICON.list}<span></span></button><button class="btn ghost sm" id="cancel" type="button">Cancel</button><span class="demonote" id="wn">Closing this tab does not stop the search: the cloud keeps going and you find the result on the Watch page.</span></div>
    </div>`;
    $("#cancel").addEventListener("click", () => { delete runs[key]; patchTrack(key, (t) => { t.checking = false; t.nextAt = !t.stopped && t.choices.every ? Date.now() + t.choices.every * 36e5 : null; }); go(trackOf(key) ? "/w" : "/"); toast("Check cancelled"); });
    $("#early").addEventListener("click", () => { r.earlySet = okDone(r); go(`/r/${key}?early=1`); });
    const upd = () => {
      const t = tNow(r), p = r.plan; $("#clk").textContent = mmss(t); $("#pbar").style.width = Math.min(100, t / p.done * 100) + "%"; $(".bigbar").setAttribute("aria-valuenow", String(Math.round(Math.min(100, t / p.done * 100))));
      const stage = t < 40 ? 0 : t < p.mergeAt ? 1 : 2; $$(".stage").forEach((el, i) => { el.classList.toggle("on", i === stage); el.classList.toggle("done", i < stage); const ic = $("i", el); ic.innerHTML = i < stage ? ICON.check : String(i + 1); });
      p.srcs.forEach((s) => { const el = $(`.tk[data-id="${s.id}"]`), st = $(".st", el); let cls, txt;
        if (t >= s.fin) { cls = s.ok ? "ok" : "bad"; txt = s.ok ? `${ICON.check} ${s.rows} places · ${s.secs} s` : `${ICON.warn} ${esc(C.failReason(s.err, s.id))}`; }
        else if (t >= s.start) { cls = "run"; txt = "Searching…"; } else { cls = "queued"; txt = t < 40 ? "Waiting for the city" : "Starting a cloud server"; }
        const sig = cls + txt; if (el.dataset.sig !== sig) { el.dataset.sig = sig; el.className = "tk glass " + cls; st.innerHTML = txt; } });
      const done = okDone(r), btn = $("#early"); if (done.size >= 2 && t < p.done) { const n = views(key, done).length; btn.hidden = false; $("span", btn).textContent = `Show early results · ${n} places so far`; } else btn.hidden = true;
    };
    upd(); tick = setInterval(upd, 120);
  }
  const okDone = (r) => { const t = tNow(r); return new Set(r.plan.srcs.filter((s) => s.ok && t >= s.fin).map((s) => s.id)); };
  const activeOf = (cur) => (cur.parts[0] === "r" ? "results" : cur.parts[0] === "s" ? "shortlist" : cur.parts[0] === "w" ? "watch" : "search");
  function finish(r) {
    if (!r || r.finished) return; r.finished = true; const cur = parse(), key = r.key, city = DATA[key].meta.city, here = cur.parts[1] === key, onWait = cur.parts[0] === "wait" && here;
    if (onWait) { clearInterval(tick); tick = null; }
    const okIds = r.plan.srcs.filter((x) => x.ok).map((x) => x.id);
    if (!okIds.length) {
      patchTrack(key, (t) => { t.checking = false; t.lastErr = t.choices.every ? "None of the sellers answered. Trying again in about an hour." : "None of the sellers answered."; t.nextAt = !t.stopped && t.choices.every ? Date.now() + 36e5 : null; });
      if (!onWait) { toast("Nothing came back for " + city); notify(trackOf(key), "fail"); if (cur.parts[0] === "w") watchScreen(); nav(activeOf(cur)); return; }
      view$.innerHTML = `<div class="screen"><div class="empty glass"><div class="ic">${ICON.warn}</div><h2>Nothing came back</h2><p>None of the ${r.plan.srcs.length} sellers answered. The cloud servers never started, so no price was read. This did not use any seller's limit. Try again in a few minutes.</p><div class="row"><button class="btn" id="again" type="button">${ICON.refresh} Try again</button><a class="btn ghost" href="#/w">Back to Watch</a></div></div></div>`;
      $("#again").addEventListener("click", () => { delete runs[key]; startRun(key, r.in, r.out); go(`/wait/${key}`); }); say("Nothing came back"); return;
    }
    store.set("stay.last", { key, in: r.in, out: r.out, okIds, at: Date.now(), scenario: r.scenario });
    const viewing = onWait || (cur.parts[0] === "r" && here);
    const t = patchTrack(key, (x) => { x.checking = false; x.okIds = okIds; x.lastAt = Date.now(); x.runs = (x.runs || 0) + 1; x.lastErr = ""; x.nextAt = !x.stopped && x.choices.every ? Date.now() + x.choices.every * 36e5 : null; const m = matchOf(x); x.points.push({ t: Date.now(), v: m.cheapest, n: m.n }); x.unseen = !viewing; });
    if (onWait) go(`/r/${key}`); else if (cur.q.early && cur.parts[0] === "r" && here) { go(`/r/${key}`); toast("Final results are in"); }
    else { toast(`Results for ${city} are ready`); if (t && !viewing) notify(t, "done"); if (cur.parts[0] === "w") watchScreen(); nav(activeOf(cur)); }
  }

  /* ================= RESULTS ================= */
  const DEF = { cat: "all", sort: "price", q: "", pmin: "", pmax: "", rmin: "0", smin: "0", multi: "0", beds: "1", place: "", km: "0", view: "list", free: "0" };
  function results(key, q0) {
    const meta = DATA[key].meta, nights = meta.nights, req = lastReq(), L = lastFor(key), tr = trackOf(key), R = runs[key];
    const isEarly = !!q0.early && R && !R.finished && R.earlySet;
    const set = isEarly ? R.earlySet : (L && L.okIds ? new Set(L.okIds) : allOk(key));
    const V = views(key, set); const p = { ...DEF, ...q0 }; let limit = 24, M = null;
    const FK = ["cat", "pmin", "pmax", "rmin", "smin", "multi", "beds", "q", "km", "free"];
    if (tr && !FK.some((k) => k in q0)) { const c = tr.choices; if (c.types.length < 3) p.cat = c.types.join(","); if (c.maxPrice) p.pmax = String(c.maxPrice); if (+c.minRating) p.rmin = String(c.minRating); }
    if (tr && tr.unseen) patchTrack(key, (t) => { t.unseen = false; });
    const ci = (tr ? tr.in : req && req.key === key ? req.in : meta.checkin), co = (tr ? tr.out : req && req.key === key ? req.out : meta.checkout), moved = ci !== meta.checkin || co !== meta.checkout;
    const atMs = L && L.at && L.scenario !== "recorded" ? L.at : null, when_ = atMs ? new Date(atMs).toISOString() : meta.generated_at, stale = ageH(when_) > 6;
    const okN = set.size, totN = meta.sources.length, shortIds = new Set(shortOf(key));
    const prices = V.map((v) => night(v, key)).sort((a, b) => a - b), lo = Math.floor((prices[0] || 0) / 10) * 10, hi = Math.max(lo + 10, Math.ceil((prices[Math.floor(prices.length * .92)] || 10) / 10) * 10);
    const pmin = () => (p.pmin === "" ? lo : +p.pmin), pmax = () => (p.pmax === "" ? hi : +p.pmax);
    const filt = (ignorePrice) => V.filter((v) => (!CS() || CS().has(v.category)) && (!p.q || v.name.toLowerCase().includes(p.q.toLowerCase())) && (ignorePrice || ((p.pmin === "" || night(v, key) >= +p.pmin) && (p.pmax === "" || +p.pmax >= hi || night(v, key) <= +p.pmax)))
      && (!+p.rmin || (v.rating || 0) >= +p.rmin) && (!+p.smin || (v.stars || 0) >= +p.smin) && (p.multi !== "1" || v.n >= 2) && (p.beds === "1" || v.best_basis !== "bed") && (!+p.km || (centreKm(v) != null && centreKm(v) <= +p.km)));
    const CS = () => (p.cat === "all" ? null : new Set(p.cat.split(",")));
    const centreKm = (v) => (v.lat != null && v.lng != null && meta.place && meta.place.lat != null ? km(meta.place.lat, meta.place.lon, v.lat, v.lng) : null);
    const SORTS = { price: "cheapest first", priceDesc: "most expensive first", rating: "best rated first", reviews: "most reviewed first", sources: "most compared first", centre: "closest to the centre first" }, GR = () => p.sort === "price" || p.sort === "priceDesc";
    const by = { price: (a, b) => a.best.price_total - b.best.price_total, priceDesc: (a, b) => b.best.price_total - a.best.price_total, rating: (a, b) => (b.rating || 0) - (a.rating || 0) || a.best.price_total - b.best.price_total, reviews: (a, b) => (b.reviews || 0) - (a.reviews || 0) || a.best.price_total - b.best.price_total, sources: (a, b) => b.n - a.n || a.best.price_total - b.best.price_total,
      centre: (a, b) => { const x = centreKm(a), y = centreKm(b); return (x == null) - (y == null) || (x - y) || a.best.price_total - b.best.price_total; } };
    const sort = (l) => l.sort(by[p.sort] || by.price);
    const sync = () => { const sp = new URLSearchParams(); Object.keys(DEF).forEach((k) => { if (String(p[k]) !== DEF[k] && p[k] !== "" ) sp.set(k, p[k]); }); if (tr && ![...sp.keys()].some((k) => FK.includes(k))) sp.set("free", "1"); if (isEarly) sp.set("early", "1"); const s = sp.toString(); history.replaceState(null, "", `${location.pathname}${location.search}#/r/${key}${s ? "?" + s : ""}`); };
    const counts = { all: V.length, hotel: V.filter((v) => v.category === "hotel").length, hostel: V.filter((v) => v.category === "hostel").length, apartment: V.filter((v) => v.category === "apartment").length };

    view$.innerHTML = `<div class="screen">
      <div class="rhead"><div><h1>${esc(meta.city)}</h1><p class="sub"><b>${C.dateRange(ci, co)}</b> · ${C.nightsBetween(ci, co)} nights · 2 adults, 1 room</p></div>
        <div class="row"><button class="btn ghost sm" id="refresh" type="button">${ICON.refresh} Refresh prices</button><button class="btn ghost sm" id="watchBtn" type="button" aria-pressed="${!!tr}">${ICON.bell} ${tr ? "On Watch" : "Keep checking"}</button></div></div>
      <div class="rmeta"><button class="pill ${okN < totN ? "warn" : "ok"}" id="srcBtn" type="button">${okN < totN ? ICON.warn : ICON.check} ${okN} of ${totN} sellers answered</button>
        <span class="pill ${stale ? "warn" : ""}">${ICON.clock} Prices as of ${when(when_)} · ${ago(when_)}</span><span class="pill">${V.length} places merged from ${meta.counts.rows} offers</span></div>
      ${isEarly ? `<div class="early glass">${ICON.warn}<div><b>Early results.</b> Only ${okN} of ${totN} sellers have answered so far, so prices may drop and more places will appear.</div><button class="btn sm" id="back2wait" type="button">Back to the wait</button></div>` : ""}
      ${moved ? `<div class="early glass">${ICON.info}<div><b>Demo note.</b> The prices here are the recorded run for ${C.dateRange(meta.checkin, meta.checkout)}. A real search would price your dates.</div></div>` : ""}
      ${stale && !isEarly ? `<div class="early glass">${ICON.clock}<div><b>These prices are ${ago(when_).replace(" ago", "")} old.</b> Hotel prices move. Refresh before you book.</div><button class="btn sm" id="refresh2" type="button">${ICON.refresh} Refresh</button></div>` : ""}
      <div class="controls"><div class="seg glass multi" id="seg" role="group" aria-label="Type"></div>
        <label class="search glass"><span class="sr">Search a place</span>${ICON.search}<input id="q" type="search" placeholder="Search a place" autocomplete="off" value="${esc(p.q)}"></label>
        <button class="fbtn glass" id="fbtn" type="button" aria-haspopup="dialog">${ICON.filter} Filters <span class="badge" id="fcount" hidden></span></button>
        <div class="seg glass" id="vw" role="group" aria-label="View"></div>
        <label class="selpill glass sortBox"><span class="sr">Sort by</span><select id="sort">${Object.keys(SORTS).map((k) => `<option value="${k}">${k === "price" ? "Cheapest first" : k === "priceDesc" ? "Most expensive first" : k === "rating" ? "Best rated" : k === "reviews" ? "Most reviewed" : k === "sources" ? "Most compared" : "Closest to the centre"}</option>`).join("")}</select>${ICON.chevron}</label></div>
      <div class="chipsRow" id="chips"></div>
      <div class="count" id="count"></div>
      <div class="grid" id="grid"></div><div class="more" id="more"></div>
      <div class="mapbox glass" id="mapbox" hidden><div class="mapw"><div class="mapc" id="mapc" tabindex="0" role="application" aria-label="Map of the places. Drag to move, hold Ctrl and scroll to zoom, or use the plus and minus keys. The list beside it has the same places."><div class="tiles" id="tiles"></div><div class="pins" id="pins"></div></div>
        <div class="mctl"><button id="mzi" type="button" aria-label="Zoom in">${ICON.plus}</button><button id="mzo" type="button" aria-label="Zoom out">${ICON.minus}</button><button id="mhome" type="button" aria-label="Show all places">${ICON.home}</button></div><span class="mattr">Map: Esri, HERE, Garmin, © OpenStreetMap contributors</span><span class="mhint">Ctrl + scroll to zoom</span></div>
        <div class="mlist" id="mlist" aria-label="Places in view"></div></div><p class="hint" id="mnote" hidden style="margin:12px 2px 0"></p>
      <p class="hint" style="margin:30px 2px 0;max-width:62ch">Mock: a cut of the recorded run (${V.length} of ${meta.counts.lodgings} places). No photos, address or cancellation terms yet: the sellers' search lists do not carry them, so open the seller to check before you book.</p></div>`;

    const cardHTML = (v, i) => { const S = v._s.filter((o) => !o.high), shown = S.slice(0, 3), on = shortIds.has(v.id), dk = centreKm(v);
      return `<article class="card glass" style="--i:${Math.min(i, 14)}" data-id="${v.id}"><button class="open" type="button" aria-label="Open ${esc(v.name)}, ${eur(night(v, key))} ${unit(v)}"></button>
        <div class="top"><span class="mark" style="--c:var(--${v.category})">${ICON[v.category]}${C.LABEL[v.category]}</span><span class="rt"><span class="rate">${v.rating ? ICON.star + v.rating.toFixed(1) : ""}${v.reviews ? `<small>${v.reviews.toLocaleString()}</small>` : ""}</span>
          <button class="heart" type="button" aria-pressed="${on}" aria-label="${on ? "Remove from" : "Add to"} shortlist: ${esc(v.name)}">${ICON.heart}</button></span></div>
        <h3>${esc(v.name)}</h3><div class="meta">${v.stars ? `<span class="st">${"★".repeat(v.stars)}</span>` : ""}<span>${basisNote(v)}</span>${dk != null ? `<span>${dk < 10 ? dk.toFixed(1) : Math.round(dk)} km from centre</span>` : ""}</div>
        <div class="priceRow"><div><div class="price">${eur(night(v, key))}<small>${unit(v)}</small></div><div class="total">${eur(v.best.price_total)} for the stay · ${nights} nights</div></div><div class="cnt2"><b>${v.n}</b>${v.n > 1 ? "sellers compared" : "seller, not cross-checked"}</div></div>
        <div class="chips" title="Price for the whole stay at each seller">${shown.map((o, k) => `<span class="chip ${k === 0 ? "first" : ""}">${C.logo(o.seller)}<b>${esc(o.seller)}</b> ${eur(o.price_total)}</span>`).join("")}${S.length > 3 ? `<span class="chip more">+${S.length - 3} more</span>` : ""}</div></article>`; };
    const paint = () => {
      const l = sort(filt(false)), rooms = GR() ? l.filter((v) => v.best_basis !== "bed") : l, beds = GR() ? l.filter((v) => v.best_basis === "bed") : [], both = rooms.length && beds.length;
      const flat = [...rooms.map((v) => [v, 0]), ...beds.map((v) => [v, 1])].slice(0, limit); let h = "", last = -1;
      flat.forEach(([v, g], i) => { if (both && g !== last) h += `<div class="secTitle"><b>${g ? "Dorm beds" : "Rooms and whole places"}</b><span>${g ? "Priced per person, per night, so they are kept apart from room prices." : "Priced per night for the whole room or place."}</span></div>`; last = g; h += cardHTML(v, i); });
      const g = $("#grid"); g.innerHTML = h || `<div class="empty glass" style="grid-column:1/-1">${ICON.search ? `<div class="ic">${ICON.search}</div>` : ""}<h2>No place matches</h2><p>${V.length ? "Nothing fits all your filters. Loosen one of them." : "Nothing came back for this search."}</p><div class="row"><button class="btn" id="clr" type="button">Clear filters</button></div></div>`;
      const c = $("#clr"); if (c) c.addEventListener("click", () => { Object.assign(p, DEF, { cat: p.cat, view: p.view }); p.q = ""; $("#q").value = ""; limit = 24; sync(); paint(); });
      $("#count").innerHTML = p.view === "map" ? `<span>${l.length} place${l.length === 1 ? "" : "s"} on the map · ${SORTS[p.sort] || SORTS.price} in the list beside it</span>` : `<span>Showing ${flat.length} of ${l.length} place${l.length === 1 ? "" : "s"} · ${SORTS[p.sort] || SORTS.price}</span>${beds.length && !GR() ? '<span>Dorm beds are priced per person</span>' : ""}${both && GR() ? `<button class="linkbtn" id="jump" type="button">Jump to ${beds.length} dorm bed${beds.length > 1 ? "s" : ""} (per person)</button>` : ""}`;
      const jb = $("#jump"); if (jb) jb.addEventListener("click", () => { limit = Math.max(limit, rooms.length + 12); paint(); const t = $$(".secTitle")[1]; if (t) t.scrollIntoView({ behavior: reduce.matches ? "auto" : "smooth", block: "start" }); });
      $("#more").innerHTML = l.length > limit ? `<button class="btn ghost" id="moreBtn" type="button">Show ${Math.min(24, l.length - limit)} more · ${l.length - limit} left</button>` : ""; const mb = $("#moreBtn"); if (mb) mb.addEventListener("click", () => { limit += 24; paint(); });
      const chips = []; const add = (label, fn) => chips.push([label, fn]);
      if (p.q) add(`Search: ${p.q}`, () => { p.q = ""; $("#q").value = ""; }); if (p.pmin !== "" || (p.pmax !== "" && +p.pmax < hi)) add(p.pmin === "" ? `Up to ${eur(pmax()).replace(/\u00a0€/, "")} € / night` : `${eur(pmin()).replace(/\u00a0€/, "")}–${+p.pmax >= hi || p.pmax === "" ? "any" : eur(pmax()).replace(/\u00a0€/, "")} € / night`, () => { p.pmin = ""; p.pmax = ""; });
      if (+p.rmin) add(`Rating ${p.rmin}+`, () => p.rmin = "0"); if (+p.smin) add(`${p.smin}+ stars`, () => p.smin = "0"); if (p.multi === "1") add("2+ sellers", () => p.multi = "0"); if (p.beds !== "1") add("No dorm beds", () => p.beds = "1"); if (+p.km) add(`Within ${p.km} km of the centre`, () => p.km = "0");
      $("#chips").innerHTML = chips.map(([t], i) => `<span class="fchip">${esc(t)}<button type="button" data-ci="${i}" aria-label="Remove filter ${esc(t)}">${ICON.close}</button></span>`).join("") + (chips.length > 1 ? '<button class="linkbtn" id="clrAll" type="button">Clear all</button>' : "");
      $$("[data-ci]").forEach((b) => b.addEventListener("click", () => { chips[+b.dataset.ci][1](); limit = 24; sync(); paint(); })); const ca = $("#clrAll"); if (ca) ca.addEventListener("click", () => { Object.assign(p, DEF, { cat: p.cat, view: p.view }); p.q = ""; $("#q").value = ""; limit = 24; sync(); paint(); });
      const fc = $("#fcount"), n = chips.filter((c) => !/^Search/.test(c[0])).length; fc.hidden = !n; fc.textContent = n; applyView(l); return l.length;
    };
    typeBar();
    { const so = $("#sort"); so.value = by[p.sort] ? p.sort : "price"; so.addEventListener("change", () => { p.sort = so.value; limit = 24; sync(); paint(); }); }
    segment($("#vw"), [["list", "List", ICON.list], ["map", "Map", ICON.map]], p.view === "map" ? "map" : "list", (v) => { p.view = v; sync(); applyView(); });
    $("#q").addEventListener("input", (e) => { p.q = e.target.value; limit = 24; sync(); paint(); });
    $("#srcBtn").addEventListener("click", () => sourcesModal(key, set));
    $("#refresh").addEventListener("click", () => refreshModal(key, ci, co)); const r2 = $("#refresh2"); if (r2) r2.addEventListener("click", () => refreshModal(key, ci, co));
    $("#watchBtn").addEventListener("click", () => keepModal(key, ci, co, set, atMs));
    const bw = $("#back2wait"); if (bw) bw.addEventListener("click", () => go(`/wait/${key}`));
    $("#fbtn").addEventListener("click", () => filtersModal());
    $("#grid").addEventListener("click", (e) => { const hb = e.target.closest(".heart"), cardEl = e.target.closest(".card"); if (!cardEl) return; const v = V.find((x) => x.id === cardEl.dataset.id);
      if (hb) { toggleShort(key, v.id); const on = shortIds.has(v.id); hb.setAttribute("aria-pressed", String(on)); hb.setAttribute("aria-label", `${on ? "Remove from" : "Add to"} shortlist: ${v.name}`); return; }
      if (e.target.closest(".open")) { p.place = v.id; sync(); openSheet(v, cardEl, false); } });
    function toggleShort(k, id) { const s = short(), a = new Set(s[k] || []); if (a.has(id)) { a.delete(id); shortIds.delete(id); toast("Removed from shortlist"); } else { a.add(id); shortIds.add(id); toast(`Added to shortlist · ${a.size}`); } s[k] = [...a]; store.set("stay.short", s); nav("results"); if ($("#sheet").classList.contains("on")) syncHeart(); }
    function syncHeart() { const hb = $(".hbtns .heart"), id = p.place, on = shortIds.has(id); if (hb) { hb.setAttribute("aria-pressed", String(on)); hb.setAttribute("aria-label", on ? "Remove from shortlist" : "Add to shortlist"); } const cardHeart = $(`.card[data-id="${id}"] .heart`); if (cardHeart) cardHeart.setAttribute("aria-pressed", String(on)); }
    /* ---- the type bar: any one, any two, or all (a multi-select version of the same glass control) ---- */
    function typeBar() {
      const root = $("#seg"), items = [["all", "All", "", counts.all], ["hotel", "Hotels", ICON.hotel, counts.hotel], ["hostel", "Hostels", ICON.hostel, counts.hostel], ["apartment", "Apartments", ICON.apartment, counts.apartment]];
      const draw = () => { const cs = CS(); root.innerHTML = items.map(([v, t, ic, n]) => `<button type="button" data-v="${v}" aria-pressed="${v === "all" ? !cs : !!(cs && cs.has(v))}"${v === "apartment" ? ' title="Apartments and Airbnb"' : ""}>${ic}<span>${t}</span><span class="n">${n}</span></button>`).join(""); };
      root.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; const v = b.dataset.v;
        if (v === "all") p.cat = "all"; else { const st = new Set(CS() || []); st.has(v) ? st.delete(v) : st.add(v); p.cat = !st.size || st.size === 3 ? "all" : ALL_TYPES.filter((x) => st.has(x)).join(","); }
        limit = 24; draw(); sync(); paint(); });
      draw();
    }

    /* ---- the map: same ideas as the job desk (drag with momentum, pinch / Ctrl+scroll / buttons, bubbles that merge when they overlap) ---- */
    const W0 = (lat, lon) => { const sn = Math.sin(lat * Math.PI / 180); return [(lon + 180) / 360 * 256, (0.5 - Math.log((1 + sn) / (1 - sn)) / (4 * Math.PI)) * 256]; };
    const ctrW = meta.place && meta.place.lat != null ? W0(meta.place.lat, meta.place.lon) : null;
    function applyView(l) {
      const map = p.view === "map"; $("#grid").hidden = map; $("#more").hidden = map; $("#mapbox").hidden = !map; $("#mnote").hidden = !map;
      if (map) mapPaint(l || sort(filt(false)));
    }
    function mapPaint(l) {
      const pts = l.filter((v) => v.lat != null && v.lng != null).map((v) => { const [x, y] = W0(v.lat, v.lng); return { v, x, y, n: night(v, key) }; }), miss = l.length - pts.length;
      $("#mnote").textContent = !l.length ? "No place matches the filters, so the map is empty." : miss ? `${miss} of ${l.length} places have no coordinates from their sellers, so they are only in the list.` : `All ${l.length} places are on the map. Prices are per night, as in the list.`;
      if (!M) M = mapInit(); M.pts = pts; M.sorted = pts.slice().sort((a, b) => a.n - b.n); M.W = M.el.clientWidth; M.H = M.el.clientHeight;
      if (M.W && M.H) { if (!M.fitted) { if (pts.length) mapFit(false); else if (ctrW) { M.fitted = true; mapGo(ctrW[0], ctrW[1], 11, false); } } else if (pts.length && !pts.some((q) => { const sx = (q.x - M.cx) * 2 ** M.z + M.W / 2, sy = (q.y - M.cy) * 2 ** M.z + M.H / 2; return sx > 0 && sx < M.W && sy > 0 && sy < M.H; })) mapFit(true); }
      mapDraw();
    }
    function mapFit(anim) {
      if (!M.pts.length || !M.W) return; const q = M.pts, xs = q.map((a) => a.x).sort((a, b) => a - b), ys = q.map((a) => a.y).sort((a, b) => a - b), n = q.length, lo = n > 30 ? Math.floor(n * .03) : 0, hi = n > 30 ? Math.ceil(n * .97) - 1 : n - 1;
      const x0 = xs[lo], x1 = xs[hi], y0 = ys[lo], y1 = ys[hi], pad = 56, bw = Math.max(x1 - x0, 1e-7), bh = Math.max(y1 - y0, 1e-7), z = Math.min(16, Math.log2(Math.min((M.W - pad * 2) / bw, (M.H - pad * 2) / bh)));
      M.fitted = true; mapGo((x0 + x1) / 2, (y0 + y1) / 2, z, anim);
    }
    function mapGo(cx, cy, z, anim) {
      cancelAnimationFrame(M.tw); cancelAnimationFrame(M.mo); z = Math.max(2, Math.min(18, z));
      if (!anim || reduce.matches) { M.cx = cx; M.cy = cy; M.z = z; mapDraw(); return; }
      const c0 = M.cx, y0 = M.cy, z0 = M.z, t0 = performance.now(), D = 520;
      const step = (now) => { const k = Math.min(1, (now - t0) / D), e = k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2; M.cx = c0 + (cx - c0) * e; M.cy = y0 + (cy - y0) * e; M.z = z0 + (z - z0) * e; drawNow(); if (k < 1) M.tw = requestAnimationFrame(step); };
      M.tw = requestAnimationFrame(step);
    }
    function mapDraw() { if (!M || M.dirty) return; M.dirty = true; requestAnimationFrame(() => { if (!M) return; M.dirty = false; if (M.el.isConnected) drawNow(); }); }
    function zoomAt(sx, sy, dz) { const z1 = Math.max(2, Math.min(18, M.z + dz)), wx = M.cx + (sx - M.W / 2) / 2 ** M.z, wy = M.cy + (sy - M.H / 2) / 2 ** M.z; M.z = z1; M.cx = wx - (sx - M.W / 2) / 2 ** z1; M.cy = wy - (sy - M.H / 2) / 2 ** z1; mapDraw(); }
    function drawNow() {
      const S = M; if (!S || !S.W || !S.H) return; const sc = 2 ** S.z, Zt = Math.max(1, Math.min(16, Math.round(S.z))), k = 2 ** (S.z - Zt), ts = 256 * k, tw = 256 / 2 ** Zt, n = 2 ** Zt;
      const left = S.cx - S.W / 2 / sc, right = S.cx + S.W / 2 / sc, top = S.cy - S.H / 2 / sc, bot = S.cy + S.H / 2 / sc;
      const i0 = Math.floor(left / tw), i1 = Math.floor(right / tw), j0 = Math.max(0, Math.floor(top / tw)), j1 = Math.min(n - 1, Math.floor(bot / tw)), need = new Set(), host = $("#tiles");
      for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) { const ii = ((i % n) + n) % n, kk = `${Zt}/${i}/${j}`; need.add(kk); let im = S.tiles.get(kk);
        if (!im) { im = document.createElement("div"); im.className = "tl"; im.style.zIndex = Zt * 2; const url = (l) => `https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_${l}/MapServer/tile/${Zt}/${j}/${ii}`;
          [["Base", 0], ["Reference", 1]].forEach(([l, up]) => { const g = new Image(); g.alt = ""; g.draggable = false; g.decoding = "async"; g.src = url(l); g.onerror = () => { g.style.visibility = "hidden"; }; if (up) g.style.opacity = ".9"; im.appendChild(g); });
          host.appendChild(im); S.tiles.set(kk, im); }
        im.style.transform = `translate(${(i * ts - S.cx * sc + S.W / 2).toFixed(1)}px,${(j * ts - S.cy * sc + S.H / 2).toFixed(1)}px) scale(${k})`; }
      S.need = need; clearTimeout(S.pr); S.pr = setTimeout(() => { S.tiles.forEach((im, kk) => { if (!S.need.has(kk)) { im.remove(); S.tiles.delete(kk); } }); }, 700);
      const R = 44, vis = []; S.sorted.forEach((q) => { const sx = (q.x - S.cx) * sc + S.W / 2, sy = (q.y - S.cy) * sc + S.H / 2; if (sx > -30 && sx < S.W + 30 && sy > -30 && sy < S.H + 30) vis.push({ q, sx, sy }); });
      const cl = []; vis.forEach((a) => { let h = null; for (const c of cl) if (Math.abs(c.sx - a.sx) < R && Math.abs(c.sy - a.sy) < R * .8) { h = c; break; } if (h) h.m.push(a); else cl.push({ sx: a.sx, sy: a.sy, m: [a] }); });
      /* second pass: bubbles that still overlap on screen merge too, so nothing sits on top of anything */
      const rad = (c) => (c.m.length === 1 ? 28 : (42 + Math.min(22, Math.log2(c.m.length) * 6)) / 2), cen = (c) => [c.m.reduce((t, a) => t + a.sx, 0) / c.m.length, c.m.reduce((t, a) => t + a.sy, 0) / c.m.length];
      for (let again = true, g = 0; again && g < 6; g++) { again = false; for (let i = 0; i < cl.length; i++) for (let j = i + 1; j < cl.length; j++) { const x = cen(cl[i]), y = cen(cl[j]); if (Math.hypot(x[0] - y[0], x[1] - y[1]) < (rad(cl[i]) + rad(cl[j])) * .9) { cl[i].m.push(...cl[j].m); cl[i].m.sort((u, v) => u.q.n - v.q.n); cl.splice(j, 1); j--; again = true; } } }
      S.cl = cl;
      let html = ""; if (ctrW) { const x = (ctrW[0] - S.cx) * sc + S.W / 2, y = (ctrW[1] - S.cy) * sc + S.H / 2; if (x > -20 && x < S.W + 20 && y > -20 && y < S.H + 20) html += `<span class="mk ctr" style="left:${x.toFixed(1)}px;top:${y.toFixed(1)}px" aria-hidden="true"><i>Centre</i></span>`; }
      cl.forEach((c, i) => { const mn = c.m[0].q.n;
        if (c.m.length === 1) { const v = c.m[0].q.v; html += `<button class="mk pr" type="button" tabindex="-1" style="left:${c.sx.toFixed(1)}px;top:${c.sy.toFixed(1)}px;--c:var(--${v.category})" data-id="${v.id}" aria-label="${esc(v.name)}, ${eur(mn)} a night">${eur(mn)}</button>`; }
        else { const px = c.m.reduce((t, a) => t + a.sx, 0) / c.m.length, py = c.m.reduce((t, a) => t + a.sy, 0) / c.m.length, sz = Math.round(42 + Math.min(22, Math.log2(c.m.length) * 6)); html += `<button class="mk cl" type="button" tabindex="-1" style="left:${px.toFixed(1)}px;top:${py.toFixed(1)}px;--s:${sz}px" data-cl="${i}" aria-label="${c.m.length} places from ${eur(mn)} a night. Zoom in"><b>${c.m.length}</b><small>${eur(mn)}</small></button>`; } });
      if (S.html !== html) { S.html = html; $("#pins").innerHTML = html; }
      clearTimeout(S.lt); S.lt = setTimeout(mapList, 140);
    }
    function mapList() {
      if (!M || !M.el.isConnected) return; const S = M, sc = 2 ** S.z, inV = S.pts.filter((q) => { const sx = (q.x - S.cx) * sc + S.W / 2, sy = (q.y - S.cy) * sc + S.H / 2; return sx >= 0 && sx <= S.W && sy >= 0 && sy <= S.H; });
      const ord = sort(inV.map((q) => q.v)), show = ord.slice(0, 40);
      $("#mlist").innerHTML = `<h3>${inV.length} place${inV.length === 1 ? "" : "s"} in view</h3>` + (show.length ? show.map((v) => `<button class="mrow" type="button" data-id="${v.id}">${C.logo(v._s[0] ? v._s[0].seller : "")}<span class="mn">${esc(v.name)}<small>${C.LABEL[v.category]}${v.rating ? " · " + v.rating.toFixed(1) + " ★" : ""}</small></span><b>${eur(night(v, key))}</b></button>`).join("") : `<p class="small">Nothing in this part of the map. Zoom out, or press the home button to see every place.</p>`) + (inV.length > 40 ? '<p class="small">Showing the first 40. Zoom in to see the rest.</p>' : "");
    }
    function mapInit() {
      const el = $("#mapc"), S = { el, cx: 128, cy: 128, z: 2, W: el.clientWidth, H: el.clientHeight, pts: [], sorted: [], tiles: new Map(), cl: [], fitted: false, dirty: false, hinted: false, need: new Set(), tw: 0, mo: 0 };
      new ResizeObserver(() => { S.W = el.clientWidth; S.H = el.clientHeight; if (S.W && S.H) { if (!S.fitted && S.pts.length) { M = S; mapFit(false); } mapDraw(); } }).observe(el);
      const pos = (e) => { const r = el.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }, ptrs = new Map(); let drag = null, pinch = null;
      el.addEventListener("pointerdown", (e) => { cancelAnimationFrame(S.tw); cancelAnimationFrame(S.mo); ptrs.set(e.pointerId, pos(e));
        if (ptrs.size === 1) drag = { id: e.pointerId, x0: e.clientX, y0: e.clientY, moved: false, hist: [] }; else if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; pinch = { d: Math.hypot(a[0] - b[0], a[1] - b[1]) || 1, z: S.z }; drag = null; } });
      el.addEventListener("pointermove", (e) => { if (!ptrs.has(e.pointerId)) return; const ps = pos(e), prev = ptrs.get(e.pointerId); ptrs.set(e.pointerId, ps);
        if (pinch && ptrs.size >= 2) { const [a, b] = [...ptrs.values()]; zoomAt((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, pinch.z + Math.log2(Math.hypot(a[0] - b[0], a[1] - b[1]) / pinch.d) - S.z); return; }
        if (!drag || e.pointerId !== drag.id) return; if (!drag.moved && Math.hypot(e.clientX - drag.x0, e.clientY - drag.y0) < 5) return;
        if (!drag.moved) { drag.moved = true; try { el.setPointerCapture(e.pointerId); } catch {} el.classList.add("drag"); }
        const dx = ps[0] - prev[0], dy = ps[1] - prev[1], now = performance.now(); S.cx -= dx / 2 ** S.z; S.cy -= dy / 2 ** S.z; drag.hist.push([now, dx, dy]); while (drag.hist.length && now - drag.hist[0][0] > 90) drag.hist.shift(); mapDraw(); });
      const up = (e) => { ptrs.delete(e.pointerId); if (ptrs.size < 2) pinch = null;
        if (drag && e.pointerId === drag.id) { const d = drag; drag = null; el.classList.remove("drag");
          if (d.moved && !reduce.matches && d.hist.length > 1) { const t = Math.max(16, performance.now() - d.hist[0][0]); let vx = d.hist.reduce((a, h) => a + h[1], 0) / t, vy = d.hist.reduce((a, h) => a + h[2], 0) / t, last = performance.now();
            const f = (now) => { const dt = Math.min(40, now - last); last = now; S.cx -= vx * dt / 2 ** S.z; S.cy -= vy * dt / 2 ** S.z; const dm = Math.pow(.94, dt / 16); vx *= dm; vy *= dm; drawNow(); if (Math.hypot(vx, vy) > .03) S.mo = requestAnimationFrame(f); }; S.mo = requestAnimationFrame(f); } } };
      el.addEventListener("pointerup", up); el.addEventListener("pointercancel", up);
      el.addEventListener("wheel", (e) => { if (!(e.ctrlKey || e.metaKey)) { if (!S.hinted) { S.hinted = true; toast("Hold Ctrl and scroll to zoom the map"); } return; } e.preventDefault(); const [sx, sy] = pos(e); zoomAt(sx, sy, -e.deltaY * .012); }, { passive: false });
      el.addEventListener("dblclick", (e) => { if (e.target.closest(".mk")) return; const [sx, sy] = pos(e); mapGo(S.cx + (sx - S.W / 2) / 2 ** S.z, S.cy + (sy - S.H / 2) / 2 ** S.z, S.z + 1, true); });
      el.addEventListener("keydown", (e) => { const st = 80 / 2 ** S.z; if (e.key === "ArrowLeft") S.cx -= st; else if (e.key === "ArrowRight") S.cx += st; else if (e.key === "ArrowUp") S.cy -= st; else if (e.key === "ArrowDown") S.cy += st;
        else if (e.key === "+" || e.key === "=") return void (mapGo(S.cx, S.cy, S.z + 1, true), e.preventDefault()); else if (e.key === "-") return void (mapGo(S.cx, S.cy, S.z - 1, true), e.preventDefault()); else if (e.key === "0" || e.key === "Home") return void (mapFit(true), e.preventDefault()); else return; e.preventDefault(); mapDraw(); });
      $("#mzi").addEventListener("click", () => mapGo(S.cx, S.cy, S.z + 1, true)); $("#mzo").addEventListener("click", () => mapGo(S.cx, S.cy, S.z - 1, true)); $("#mhome").addEventListener("click", () => mapFit(true));
      $("#pins").addEventListener("click", (e) => { const b = e.target.closest(".mk"); if (!b) return;
        if (b.dataset.id) { const v = V.find((x) => x.id === b.dataset.id); if (v) { p.place = v.id; sync(); openSheet(v, b, false); } }
        else if (b.dataset.cl != null) { const c = S.cl[+b.dataset.cl]; if (!c) return; const xs = c.m.map((a) => a.q.x), ys = c.m.map((a) => a.q.y), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), pad = 70, bw = Math.max(x1 - x0, 1e-7), bh = Math.max(y1 - y0, 1e-7);
          mapGo((x0 + x1) / 2, (y0 + y1) / 2, Math.min(17, Math.max(S.z + 1, Math.log2(Math.min((S.W - pad * 2) / bw, (S.H - pad * 2) / bh)))), true); } });
      $("#mlist").addEventListener("click", (e) => { const b = e.target.closest(".mrow"); if (!b) return; const v = V.find((x) => x.id === b.dataset.id); if (v) { p.place = v.id; sync(); openSheet(v, b, e.detail === 0); } });
      return S;
    }

    const total = paint();

    /* ---- filters modal: changes apply behind it right away ---- */
    function filtersModal() {
      const base = filt(true), bins = 24, step = Math.max(1, (hi - lo) / bins), hist = Array.from({ length: bins }, (_, i) => base.filter((v) => { const n = night(v, key); return n >= lo + i * step && (i === bins - 1 ? true : n < lo + (i + 1) * step); }).length), mx = Math.max(...hist, 1);
      const opt = (k, items) => items.map(([v, t, ic]) => `<button class="opt" type="button" data-k="${k}" data-v="${v}" aria-pressed="${String(p[k]) === String(v)}">${ic || ""}${t}</button>`).join("");
      openModal(`<div class="group"><b>Price per night</b><div class="hist" id="hist" aria-hidden="true">${hist.map((n, i) => `<i style="height:${Math.max(6, n / mx * 100)}%" data-i="${i}"></i>`).join("")}</div>
          <div class="range"><div class="track"></div><div class="fill" id="fill"></div><input id="r1" type="range" min="${lo}" max="${hi}" step="5" value="${pmin()}" aria-label="Lowest price per night"><input id="r2" type="range" min="${lo}" max="${hi}" step="5" value="${pmax()}" aria-label="Highest price per night"></div>
          <div class="rv"><span><b id="v1"></b></span><span><b id="v2"></b></span></div></div>
        <div class="group"><b>Rating</b><div class="opts">${opt("rmin", [["0", "Any"], ["3.5", "3.5+", ICON.star], ["4", "4+", ICON.star], ["4.5", "4.5+", ICON.star]])}</div></div>
        <div class="group"><b>Stars</b><div class="opts">${opt("smin", [["0", "Any"], ["3", "3+", ICON.star], ["4", "4+", ICON.star], ["5", "5", ICON.star]])}</div></div>
        <div class="switch"><div><b>Found by 2 or more sellers</b><small>Prices you can compare</small></div><button class="tg" type="button" id="tg-multi" role="switch" aria-label="Found by 2 or more sellers" aria-pressed="${p.multi === "1"}"></button></div>
        <div class="switch"><div><b>Include dorm beds</b><small>Priced per person, shown apart from rooms</small></div><button class="tg" type="button" id="tg-beds" role="switch" aria-label="Include dorm beds" aria-pressed="${p.beds === "1"}"></button></div>
        <div class="group"><b>Distance from the centre</b><div class="opts">${opt("km", [["0", "Any"], ["1", "1 km"], ["2", "2 km"], ["5", "5 km"], ["10", "10 km"]])}</div><small class="hint">Places whose seller gave no coordinates are left out while this is on.</small></div>`,
      { title: "Filters", foot: `<button class="linkbtn" id="mreset" type="button">Reset all</button><button class="btn" id="mdone" type="button"></button>`, onOpen(m) {
        const r1 = $("#r1", m), r2 = $("#r2", m), fill = $("#fill", m), upd = () => { let a = +r1.value, b = +r2.value; if (a > b) { [a, b] = [b, a]; } fill.style.left = (a - lo) / (hi - lo) * 100 + "%"; fill.style.width = (b - a) / (hi - lo) * 100 + "%";
          $("#v1", m).textContent = eur(a); $("#v2", m).textContent = b >= hi ? `${eur(hi)} and up` : eur(b); $$("#hist i", m).forEach((el, i) => el.classList.toggle("in", lo + (i + 1) * step > a && lo + i * step <= b)); return [a, b]; };
        const apply = () => { const [a, b] = upd(); p.pmin = a <= lo ? "" : String(a); p.pmax = b >= hi ? "" : String(b); limit = 24; sync(); const n = paint(); $("#mdone", m).textContent = `Show ${n} place${n === 1 ? "" : "s"}`; };
        [r1, r2].forEach((r) => r.addEventListener("input", apply)); upd(); $("#mdone", m).textContent = `Show ${total} place${total === 1 ? "" : "s"}`;
        $$(".opt", m).forEach((b) => b.addEventListener("click", () => { p[b.dataset.k] = b.dataset.v; $$(`.opt[data-k="${b.dataset.k}"]`, m).forEach((x) => x.setAttribute("aria-pressed", String(x === b))); apply(); }));
        $("#tg-multi", m).addEventListener("click", (e) => { p.multi = p.multi === "1" ? "0" : "1"; e.currentTarget.setAttribute("aria-pressed", String(p.multi === "1")); apply(); });
        $("#tg-beds", m).addEventListener("click", (e) => { p.beds = p.beds === "1" ? "0" : "1"; e.currentTarget.setAttribute("aria-pressed", String(p.beds === "1")); apply(); });
        $("#mreset", m).addEventListener("click", () => { Object.assign(p, DEF, { cat: p.cat, q: p.q, view: p.view }); closeModal(true); sync(); paint(); filtersModal(); });
        $("#mdone", m).addEventListener("click", () => closeModal()); } });
    }

    /* ---- the card opens into the place panel ---- */
    window.__openPlace = (id) => { const v = V.find((x) => x.id === id); if (v) { p.place = id; openSheet(v, $(`.card[data-id="${id}"]`), true); } };
    function openSheet(v, card, kb) {
      retFocus = document.activeElement; openCard = card || {}; fill(v); sheet.scrollTop = 0; sheet.classList.add("on"); sheet.classList.remove("in"); scrim.classList.add("on"); lock(true);
      const from = clipFor(card); if (card) card.classList.add("lifted"); if (anim) anim.cancel();
      anim = sheet.animate([{ clipPath: from }, { clipPath: "inset(0px 0px 0px 0px round 30px)" }], { duration: kb || reduce.matches ? 0 : 480, easing: "cubic-bezier(.22,1,.36,1)", fill: "both" });
      requestAnimationFrame(() => { sheet.classList.add("in"); const c = $(".cnt"); if (c) c.style.setProperty("--n", c.dataset.to); }); $(".hbtns .x", sheet).focus({ preventScroll: true });
    }
    window.closeSheet = (kb, instant) => {
      if (!sheet.classList.contains("on")) return; const card = openCard && openCard.isConnected !== undefined ? openCard : null; openCard = null; p.place = ""; if (!instant) sync(); scrim.classList.remove("on"); sheet.classList.remove("in");
      const dur = kb || instant || reduce.matches ? 0 : 300, to = card && card.isConnected ? clipFor(card) : "inset(40% 20% 40% 20% round 28px)"; if (anim) anim.cancel();
      anim = sheet.animate([{ clipPath: "inset(0px 0px 0px 0px round 30px)" }, { clipPath: to }], { duration: dur, easing: "cubic-bezier(.32,.72,0,1)", fill: "both" });
      const done = () => { sheet.classList.remove("on"); lock(false); $$(".card.lifted").forEach((c) => c.classList.remove("lifted")); anim && anim.cancel(); if (retFocus && retFocus.isConnected && !instant) retFocus.focus({ preventScroll: true }); };
      dur ? (anim.onfinish = done) : done();
    };
    function fill(v) {
      const S = v._s, max = Math.max(...S.filter((o) => !o.high).map((o) => o.price_total)), on = shortIds.has(v.id), per = night(v, key), ratio = S.filter((o) => !o.high).length > 1 ? (max / S.filter((o) => !o.high)[0].price_total) : 1;
      $("#shead").innerHTML = `<div class="top"><span class="mark" style="--c:var(--${v.category})">${ICON[v.category]}${C.LABEL[v.category]}</span><span class="rate">${v.rating ? ICON.star + v.rating.toFixed(1) : ""}${v.reviews ? `<small>${v.reviews.toLocaleString()} reviews</small>` : ""}</span></div>
        <h2 id="stitle">${esc(v.name)}</h2><div class="meta">${v.stars ? `<span class="st">${"★".repeat(v.stars)}</span>` : ""}<span>${esc(meta.city)} · ${C.dateRange(ci, co)}</span></div>
        <div class="hbtns"><button class="heart" type="button" aria-pressed="${on}" aria-label="${on ? "Remove from shortlist" : "Add to shortlist"}">${ICON.heart}</button><button class="x" type="button" aria-label="Close">${ICON.close}</button></div>`;
      $("#sbody").innerHTML = `<div class="best"><div><div class="lbl">Best price</div><div class="price"><span class="cnt" data-to="${per}"></span><small>${unit(v)}</small></div><div class="total">${eur(v.best.price_total)} total · ${basisNote(v)}</div></div>
          <a class="btn" target="_blank" rel="noopener" href="${esc(S[0].link || "#")}">Open on ${esc(S[0].open)} ${ICON.link}</a></div>
        <div class="facts"><div><b>${v.n}</b>seller${v.n > 1 ? "s" : ""} compared</div><div><b>${ratio > 1 ? "×" + ratio.toFixed(1) : "–"}</b>${ratio > 1 ? "dearest vs cheapest" : "only one price"}</div><div><b>${when(when_).split(", ")[1]}</b>prices as of</div></div>
        <div class="sec"><span>Compared across ${S.length} seller${S.length > 1 ? "s" : ""}</span><span>${nights} nights</span></div>
        <div class="offers">${S.map((o, i) => `<a class="offer ${i === 0 ? "top" : ""} ${o.high ? "hi" : ""}" target="_blank" rel="noopener" href="${esc(o.link || "#")}" style="--k:${i};--w:${o.high ? 100 : Math.max(12, o.price_total / max * 100)}%"><span class="bar2"></span><span class="nm">${C.logo(o.seller)}<span>${esc(o.seller)}${o.high ? "<small>looks wrong, not counted</small>" : o.viaNote ? `<small>${esc(o.viaNote)}</small>` : ""}</span></span><span class="pr">${eur(o.price_total)}</span><span class="df">${i === 0 ? "cheapest" : "+" + eur(o.diff)}</span></a>`).join("")}</div>
        <p class="foot">Whole-stay prices, taxes included where the seller says so. ${v.best_basis === "bed" ? "Dorm beds are per person. " : ""}A price far above the others is shown but never used as the best price. No photos, address or cancellation terms are in the data yet, so check them on the seller's page.</p>`;
      $("#sbody").scrollTop = 0; $(".hbtns .x", sheet).addEventListener("click", () => closeSheet(false));
      $(".hbtns .heart", sheet).addEventListener("click", () => { toggleShort(key, v.id); });
    }
    if (q0.place) { const v = V.find((x) => x.id === q0.place); if (v) { p.place = v.id; requestAnimationFrame(() => openSheet(v, null, true)); } }
  }

  /* ---------- the sources sheet ---------- */
  function sourcesModal(key, set) {
    const meta = DATA[key].meta, row = (s) => { const m = C.SRC[s.source] || { name: s.source }, ok = set.has(s.source) && s.ok, running = !s.ok && false;
      return `<div class="srow ${ok ? "ok" : "bad"}">${C.logo(m.logo || m.name)}<div><b>${esc(m.name)}</b><small>${ok ? (m.sub ? esc(m.sub) + " · " : "") + `read in ${Math.round(s.secs || 0)} s` : esc(C.failReason(s.error, s.source)) + ". Its places and prices are missing from this list."}</small></div><span class="r">${ok ? `${s.rows} offers` : "No answer"}</span></div>`; };
    openModal(`<p class="small" style="margin:0">Every seller is read from a cloud server at the same time. A seller that does not answer is never retried against a block or a robot check.</p>
      <div class="group"><b>Used in this search · ${meta.sources.length}</b>${meta.sources.map(row).join("")}</div>
      <div class="group"><b>Not used in the cloud</b>${C.NOT_CLOUD.map((s) => `<div class="srow off">${C.logo(s.name)}<div><b>${esc(s.name)}</b><small>${esc(s.why)}</small></div><span class="r">${esc(s.tag)}</span></div>`).join("")}</div>`, { title: "Sellers in this search" });
  }
  function refreshModal(key, a, b) {
    openModal(`<p style="margin:0;color:var(--text2)">Run the search again for ${esc(DATA[key].meta.city)}, ${C.dateRange(a, b)}? Fresh prices replace the ones you see now once all sellers have answered.</p>
      <div class="group"><div class="srow off">${ICON.clock}<div><b>About 8 minutes</b><small>You can open early results while it runs.</small></div></div><div class="srow off">${ICON.refresh}<div><b>Counts as 1 of 20 searches today</b><small>The count starts again tomorrow.</small></div></div></div>`,
      { title: "Refresh prices?", foot: `<button class="btn ghost" type="button" data-close>Not now</button><button class="btn" id="go" type="button">${ICON.refresh} Run it again</button>`, onOpen(m) { $$("[data-close]", m).forEach((b) => b.addEventListener("click", () => closeModal())); $("#go", m).addEventListener("click", () => { closeModal(true); if (demo.scenario === "limit" || budget() >= BUDGET) { toast("Daily limit reached: 20 of 20 searches used"); return; } delete runs[key]; startRun(key, a, b); go(`/wait/${key}`); }); } });
  }
  function keepModal(key, a, b, set, atMs) {
    if (trackOf(key)) return go("/w");
    const ch = choicesFrom(settings());
    openModal(`<p style="margin:0;color:var(--text2)">Keep checking ${esc(DATA[key].meta.city)}, ${C.dateRange(a, b)}, and tell you when new prices are in. It appears on your Watch page.</p>
      <div class="group"><div class="srow off">${ICON.sliders}<div><b>Your choices</b><small>${esc(choiceChips(ch).join(" · "))}. Change them in Settings before you start a search.</small></div></div>
      <div class="srow off">${ICON.clock}<div><b>${esc(everyText(ch.every))}</b><small>Each check is a full run of about 8 cloud minutes and uses 1 of the 20 runs a day.</small></div></div></div>`,
      { title: "Keep checking?", foot: `<button class="btn ghost" type="button" data-close>Not now</button><button class="btn" id="ok" type="button">${ICON.bell} Keep checking</button>`, onOpen(m) { $$("[data-close]", m).forEach((x) => x.addEventListener("click", () => closeModal()));
        $("#ok", m).addEventListener("click", () => { makeTrack(key, a, b, { okIds: [...set], at: atMs }); closeModal(true); nav("results"); const wb = $("#watchBtn"); if (wb) { wb.setAttribute("aria-pressed", "true"); wb.innerHTML = `${ICON.bell} On Watch`; } toast(`On your Watch page · ${ch.every ? "next check in " + ch.every + " h" : "one check"}`); }); } });
  }

  /* ================= SHORTLIST + COMPARE ================= */
  function shortlist(key) {
    if (!key) { view$.innerHTML = `<div class="screen"><h1>Shortlist</h1><div class="empty glass"><div class="ic">${ICON.heart}</div><h2>Nothing to compare yet</h2><p>Search a city first, then tap the heart on the places you like. They are kept here, side by side.</p><div class="row"><a class="btn" href="#/">${ICON.search} Search</a></div></div></div>`; return; }
    const meta = DATA[key].meta, set = (lastRun() && lastRun().key === key && lastRun().okIds) ? new Set(lastRun().okIds) : allOk(key), V = views(key, set), ids = shortOf(key), items = ids.map((id) => V.find((v) => v.id === id)).filter(Boolean);
    let pick = store.get("stay.cmp." + key, null); pick = (pick || ids).filter((id) => ids.includes(id)).slice(0, 3); const nights = meta.nights;
    if (!items.length) { view$.innerHTML = `<div class="screen"><h1>Shortlist · ${esc(meta.city)}</h1><div class="empty glass"><div class="ic">${ICON.heart}</div><h2>No saved places yet</h2><p>Tap the heart on a card to keep it here, then compare up to three side by side.</p><div class="row"><a class="btn" href="#/r/${key}">${ICON.list} Back to results</a></div></div></div>`; return; }
    const table = () => { const P = pick.map((id) => items.find((v) => v.id === id)).filter(Boolean); if (P.length < 2) return `<p class="hint" style="margin-top:20px">Tick two or three places to compare their prices side by side.</p>`;
      const names = [...new Set(P.flatMap((v) => v._s.filter((o) => !o.high).map((o) => o.seller)))].sort((x, y) => Math.min(...P.map((v) => (v._s.find((o) => o.seller === x) || { price_total: 9e9 }).price_total)) - Math.min(...P.map((v) => (v._s.find((o) => o.seller === y) || { price_total: 9e9 }).price_total)));
      const best = Math.min(...P.map((v) => v.best.price_total));
      return `<div class="cmp glass"><table><thead><tr><td></td>${P.map((v) => `<th scope="col">${esc(v.name)}<small>${C.LABEL[v.category]}${v.stars ? " · " + "★".repeat(v.stars) : ""}</small></th>`).join("")}</tr></thead><tbody>
        <tr><th scope="row">Best price / night</th>${P.map((v) => `<td class="${v.best.price_total === best ? "low" : ""}"><span class="big">${eur(night(v, key))}</span><br><span class="muted">${eur(v.best.price_total)} total</span></td>`).join("")}</tr>
        <tr><th scope="row">Rating</th>${P.map((v) => `<td>${v.rating ? v.rating.toFixed(1) + " ★" : "–"}${v.reviews ? `<br><span class="muted">${v.reviews.toLocaleString()} reviews</span>` : ""}</td>`).join("")}</tr>
        <tr><th scope="row">Type</th>${P.map((v) => `<td>${C.LABEL[v.category]}<br><span class="muted">${basisNote(v)}</span></td>`).join("")}</tr>
        ${names.map((n) => { const row = P.map((v) => v._s.find((o) => o.seller === n && !o.high)), lowv = Math.min(...row.filter(Boolean).map((o) => o.price_total)); return `<tr><th scope="row"><span class="lgs">${C.logo(n)}${esc(n)}</span></th>${row.map((o) => `<td class="${o && o.price_total === lowv && row.filter(Boolean).length > 1 ? "low" : ""}">${o ? `<a href="${esc(o.link || "#")}" target="_blank" rel="noopener" style="text-decoration:none">${eur(o.price_total)}</a>` : '<span class="muted">not listed</span>'}</td>`).join("")}</tr>`; }).join("")}</tbody></table></div>`; };
    view$.innerHTML = `<div class="screen"><h1>Shortlist · ${esc(meta.city)}</h1><p class="sub">${items.length} saved place${items.length > 1 ? "s" : ""}. Tick up to three to compare.</p>
      <div class="shl">${items.map((v) => `<div class="shr glass"><button class="cb" type="button" role="checkbox" aria-checked="${pick.includes(v.id)}" aria-label="Compare ${esc(v.name)}" data-c="${v.id}">${ICON.check}</button><div class="nm">${esc(v.name)}<small>${C.LABEL[v.category]} · ${eur(night(v, key))} ${unit(v)} · ${v.n} seller${v.n > 1 ? "s" : ""}</small></div><a class="btn ghost sm" href="#/r/${key}?place=${v.id}">Open</a><button class="x" type="button" data-rm="${v.id}" aria-label="Remove ${esc(v.name)}">${ICON.trash}</button></div>`).join("")}</div>
      <div id="tbl">${table()}</div></div>`;
    $$("[data-c]").forEach((b) => b.addEventListener("click", () => { const id = b.dataset.c, on = pick.includes(id); if (!on && pick.length >= 3) return toast("Compare up to 3 places at once"); pick = on ? pick.filter((x) => x !== id) : [...pick, id]; store.set("stay.cmp." + key, pick); b.setAttribute("aria-checked", String(!on)); $("#tbl").innerHTML = table(); }));
    $$("[data-rm]").forEach((b) => b.addEventListener("click", () => { const s = short(); s[key] = (s[key] || []).filter((x) => x !== b.dataset.rm); store.set("stay.short", s); toast("Removed from shortlist"); shortlist(key); nav("shortlist"); }));
  }

  /* ================= WATCH = your tracked searches ================= */
  function watchScreen() {
    const arr = tracks(), used = budget(), ex = [58, 57, 57, 59, 61, 60, 56, 54, 54, 55, 52, 53, 51, 49];
    const spark = (pts, example) => { if (pts.length < 2) return `<svg class="spark" viewBox="0 0 300 70" role="img" aria-label="One check so far"><line x1="8" y1="35" x2="292" y2="35" stroke="rgba(255,255,255,.12)" stroke-dasharray="3 5"/><circle cx="14" cy="35" r="5" fill="#9db0ff"/><text x="26" y="39">${pts.length ? "first check" : "no check yet"}</text></svg>`;
      const mn = Math.min(...pts), mx = Math.max(...pts), X = (i) => 10 + i / (pts.length - 1) * 280, Y = (v) => 58 - (mx === mn ? .5 : (v - mn) / (mx - mn)) * 46, d = pts.map((v, i) => `${i ? "L" : "M"}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`).join(" ");
      return `<svg class="spark" viewBox="0 0 300 70" role="img" aria-label="Cheapest room per night over ${pts.length} checks, from ${mx} to ${mn} euros"><path d="${d}" fill="none" stroke="#9db0ff" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/><circle cx="${X(pts.length - 1)}" cy="${Y(pts[pts.length - 1])}" r="4.5" fill="#fff"/><text x="10" y="12">${eur(mx)}</text><text x="10" y="68">${eur(mn)}</text></svg>${example ? '<span class="tag">Example, not real data</span>' : ""}`; };
    const status = (t) => { const r = runs[t.key]; if (r && !r.finished) return ["run", "Checking now"]; if (t.ended) return ["", "Ended: check-in has passed"]; if (t.stopped) return ["", "Stopped"]; if (t.nextAt) return ["ok", `Next check in ${untilText(t.nextAt - Date.now())}`]; return ["", t.runs ? "Done: one check" : "Waiting"]; };
    const card = (t) => { const r = runs[t.key], live = r && !r.finished, m = t.okIds ? matchOf(t) : null, [cls, txt] = status(t), meta = DATA[t.key].meta, pts = t.points.map((x) => x.v).filter((v) => v != null);
      return `<div class="wc glass" data-t="${t.key}"><div class="t"><div><b class="c">${esc(t.city)}</b><div class="small">${C.dateRange(t.in, t.out)} · ${t.nights} night${t.nights > 1 ? "s" : ""} · 2 adults, 1 room</div></div><span class="pill ${cls}" data-st="${t.key}">${cls === "run" ? '<i class="dot"></i>' : ""}<span>${esc(txt)}</span></span></div>
        <div class="cho">${choiceChips(t.choices).map((x) => `<span class="pill sm">${esc(x)}</span>`).join("")}</div>
        ${live ? `<div class="live" data-live="${t.key}">${SCENE}<div class="lt"><b data-lt>Finding the city</b><span data-ls></span><div class="bigbar"><i data-lp></i></div></div></div>` : ""}
        ${m ? `<div class="mline"><b>${m.n}</b> place${m.n === 1 ? "" : "s"} match your choices${m.cheapest != null ? ` · cheapest <b>${eur(m.cheapest)}</b> a night` : ""} ${t.unseen ? '<span class="tag">New</span>' : ""}</div><div class="small">Prices as of ${when(t.lastAt ? new Date(t.lastAt).toISOString() : meta.generated_at)} · ${t.runs || 0} check${t.runs === 1 ? "" : "s"} done by this search</div>` : `<div class="small">No check has finished yet. The first one takes about 8 minutes.</div>`}
        ${t.lastErr ? `<div class="small err">${ICON.warn}<span>${esc(t.lastErr)}</span></div>` : ""}
        ${pts.length || demo.example ? spark(demo.example ? ex : pts, demo.example) : ""}
        <div class="acts">${t.okIds ? `<a class="btn sm" href="#/r/${t.key}">${ICON.list} Open results</a>` : ""}${live ? `<a class="btn ghost sm" href="#/wait/${t.key}">${ICON.clock} Watch live</a>` : `<button class="btn ghost sm" type="button" data-now="${t.key}">${ICON.refresh} Check now</button>`}${t.choices.every && !t.ended ? `<button class="btn ghost sm" type="button" data-stop="${t.key}">${t.stopped ? ICON.play + " Resume" : ICON.stop + " Stop checking"}</button>` : ""}<button class="btn ghost sm" type="button" data-del="${t.key}" aria-label="Remove ${esc(t.city)} from Watch">${ICON.trash}</button></div></div>`; };
    view$.innerHTML = `<div class="screen"><div class="rhead"><div><h1>Your searches</h1><p class="lede">Press Search once and leave. Each search keeps checking by itself until you stop it, and tells you when a check finishes.</p></div>
      <div class="row"><span class="pill ${used >= BUDGET ? "warn" : ""}">${ICON.clock} ${used} of ${BUDGET} runs used today</span></div></div>
      ${arr.length ? `<div class="wcards" id="wcards">${arr.map(card).join("")}</div><p class="hint" style="margin:18px 2px 0;max-width:62ch">Demo: a check reads the recorded run, so the price line stays flat. The real app reads the sellers again each time. The tag marked Example shows what a longer history looks like.</p>`
        : `<div class="empty glass"><div class="ic">${ICON.bell}</div><h2>No searches yet</h2><p>Search a city and it appears here. It keeps checking on its own, so you can come back when you want and find the results waiting.</p><div class="row"><a class="btn" href="#/">${ICON.search} Search</a></div></div>`}</div>`;
    const box = $("#wcards"); if (box) box.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; const k = b.dataset.now || b.dataset.stop || b.dataset.del, t = trackOf(k); if (!t) return;
      if (b.dataset.now) { if (budget() >= BUDGET || demo.scenario === "limit") return void toast("Daily limit reached: 20 of 20 runs used"); startRun(k, t.in, t.out); }
      else if (b.dataset.stop) { patchTrack(k, (x) => { x.stopped = !x.stopped; x.nextAt = x.stopped ? null : Date.now() + x.choices.every * 36e5; }); toast(t.stopped ? "Checking again" : "Stopped checking"); }
      else { delete runs[k]; saveTracks(tracks().filter((x) => x.key !== k)); toast(`Removed ${t.city}`); }
      watchScreen(); nav("watch"); });
    const upd = () => { arr.forEach((t0) => { const t = trackOf(t0.key); if (!t) return; const el = $(`[data-st="${t.key}"]`); if (!el) return; const [cls, txt] = status(t); el.className = "pill " + cls; const sp = $("span", el), dt = $(".dot", el); if (sp.textContent !== txt) sp.textContent = txt; if (cls === "run" && !dt) el.insertAdjacentHTML("afterbegin", '<i class="dot"></i>');
      const r = runs[t.key], lv = $(`[data-live="${t.key}"]`); if (r && !r.finished && lv) { const tt = tNow(r), p = r.plan, dn = p.srcs.filter((x) => tt >= x.fin).length; $("[data-lt]", lv).textContent = tt < 40 ? "Finding the city" : tt < p.mergeAt ? "Asking the sellers" : "Merging the same place"; $("[data-ls]", lv).textContent = `${dn} of ${p.srcs.length} sellers answered · ${mmss(tt)}`; $("[data-lp]", lv).style.width = Math.min(100, tt / p.done * 100) + "%"; } }); };
    upd(); tick = setInterval(upd, 500);
  }

  /* ================= DEMO PANEL + SETTINGS PANEL (same look) ================= */
  function demoPanel() {
    const el = $("#demo"); el.innerHTML = `<h2>Demo controls</h2><label>Scenario for the next search<select id="d-sc"><option value="normal">Normal: whatever the run really returned</option><option value="partial">Two sellers fail (Expedia, Trivago)</option><option value="none">Nothing answers</option><option value="limit">Daily limit reached</option></select></label>
      <label>Wait speed<select id="d-sp"><option value="24">×24 · about 20 s</option><option value="80">×80 · about 6 s</option></select></label>
      <label style="display:flex;gap:10px;align-items:center"><input type="checkbox" id="d-tr"> Arrive from a train result (prefilled form)</label>
      <label style="display:flex;gap:10px;align-items:center"><input type="checkbox" id="d-ex"> Show an example price history on Watch</label>
      <label style="display:flex;gap:10px;align-items:center"><input type="checkbox" id="d-ni"> Pretend it is night (quiet hours)</label>
      <div class="row"><button class="btn ghost sm" id="d-due" type="button">Make the next checks due now</button><button class="btn ghost sm" id="d-skip" type="button">Skip to the end of the wait</button><button class="btn ghost sm" id="d-reset" type="button">Reset saved data</button></div>
      <p class="demonote" style="margin:0">Prices come from real runs on Berlin, Lisbon and Paris (a cut of ~230 places each). Everything else on screen is the real flow.</p>`;
    $("#d-sc").value = demo.scenario; $("#d-sp").value = String(demo.speed); $("#d-tr").checked = demo.train; $("#d-ex").checked = demo.example; $("#d-ni").checked = demo.night;
    $("#d-sc").addEventListener("change", (e) => { demo.scenario = e.target.value; saveDemo(); }); $("#d-sp").addEventListener("change", (e) => { demo.speed = +e.target.value; saveDemo(); });
    $("#d-tr").addEventListener("change", (e) => { demo.train = e.target.checked; saveDemo(); if (!parse().parts.length) render(); }); $("#d-ex").addEventListener("change", (e) => { demo.example = e.target.checked; saveDemo(); if (parse().parts[0] === "w") render(); });
    $("#d-ni").addEventListener("change", (e) => { demo.night = e.target.checked; saveDemo(); });
    $("#d-due").addEventListener("click", () => { const a = tracks(); let n = 0; a.forEach((t) => { if (!t.stopped && !t.checking && t.choices.every) { t.nextAt = Date.now(); n++; } }); saveTracks(a); toast(n ? `${n} check${n > 1 ? "s" : ""} due now` : "No search is waiting for its next check"); toggleDemo(false); });
    $("#d-skip").addEventListener("click", () => { const act = Object.values(runs).filter((r) => !r.finished); if (act.length) { act.forEach((r) => { r.t0 = performance.now() - (r.plan.done + 1) / demo.speed * 1000; }); toggleDemo(false); } else toast("No search is running"); });
    $("#d-reset").addEventListener("click", () => { ["stay.lastReq", "stay.last", "stay.short", "stay.tracks", "stay.settings", "stay.budget"].forEach((k) => localStorage.removeItem(k)); Object.keys(localStorage).filter((k) => k.startsWith("stay.cmp.")).forEach((k) => localStorage.removeItem(k)); Object.keys(runs).forEach((k) => delete runs[k]); toggleDemo(false); go("/"); render(); toast("Saved data cleared"); });
  }
  function settingsPanel() {
    let el = $("#settings"); if (!el) { el = document.createElement("aside"); el.id = "settings"; el.className = "demo glass"; el.setAttribute("aria-label", "Settings"); document.body.appendChild(el); }
    const st = settings(), sel = (id, label, opts, val) => `<label>${label}<select id="${id}">${opts.map(([v, t]) => `<option value="${v}" ${String(v) === String(val) ? "selected" : ""}>${t}</option>`).join("")}</select></label>`;
    const cb = (id, label, on) => `<label style="display:flex;gap:10px;align-items:center"><input type="checkbox" id="${id}" ${on ? "checked" : ""}> ${label}</label>`;
    el.innerHTML = `<h2>Settings</h2><p class="demonote" style="margin:0">Your defaults for the next searches you start. A search you already started keeps the choices it began with.</p>
      <div class="grp"><span class="lab">Look for</span>${cb("s-hotel", "Hotels", st.types.includes("hotel"))}${cb("s-hostel", "Hostels", st.types.includes("hostel"))}${cb("s-apartment", "Apartments &amp; Airbnb", st.types.includes("apartment"))}</div>
      ${sel("s-max", "Highest price per night", [["", "Any"], [60, "60 €"], [80, "80 €"], [100, "100 €"], [130, "130 €"], [160, "160 €"], [200, "200 €"]], st.maxPrice)}
      ${sel("s-rt", "Lowest rating (places with no rating are left out)", [[0, "Any"], [3.5, "3.5 and up"], [4, "4 and up"], [4.5, "4.5 and up"]], st.minRating)}
      ${sel("s-ev", "Check again", [[0, "No, just once"], [6, "Every 6 hours"], [12, "Every 12 hours"], [24, "Every day"]], st.every)}
      ${cb("s-nt", "Tell me when a check finishes", st.notify)}${cb("s-q", "Stay quiet from 22:00 to 08:00", st.quiet)}
      <p class="demonote" style="margin:0">Runs used today: ${budget()} of ${BUDGET}. Each check uses one. Here the notice is simulated; the real app sends a push to your phone (on iPhone, add the app to your Home Screen first).</p>
      <div class="row"><button class="btn ghost sm" id="s-reset" type="button">Back to defaults</button></div>`;
    const save = (e) => { const ty = ALL_TYPES.filter((t) => $("#s-" + t).checked); if (!ty.length) { if (e && e.target && e.target.type === "checkbox") e.target.checked = true; toast("Pick at least one type"); return; }
      saveSettingsObj({ types: ty, maxPrice: $("#s-max").value, minRating: +$("#s-rt").value, every: +$("#s-ev").value, notify: $("#s-nt").checked, quiet: $("#s-q").checked });
      if (e && e.target && e.target.id === "s-nt" && e.target.checked && typeof Notification !== "undefined" && Notification.permission === "default") Notification.requestPermission().then((r) => toast(r === "granted" ? "Notifications allowed in this browser" : "Not allowed: you will still see the notice in the page")).catch(() => {}); };
    $$("select, input", el).forEach((x) => x.addEventListener("change", save)); $("#s-reset").addEventListener("click", () => { localStorage.removeItem("stay.settings"); settingsPanel(); el.classList.add("on"); toast("Back to defaults"); });
  }
  const saveSettingsObj = (o) => store.set("stay.settings", o);
  function toggleDemo(on) { const el = $("#demo"); on = on == null ? !el.classList.contains("on") : on; if (on) toggleSettings(false); el.classList.toggle("on", on); $("#demoBtn").setAttribute("aria-expanded", String(on)); if (on) $("select", el).focus(); }
  function toggleSettings(on) { const el = $("#settings"); on = on == null ? !el.classList.contains("on") : on; if (on) { toggleDemo(false); settingsPanel(); } el.classList.toggle("on", on); $("#setBtn").setAttribute("aria-expanded", String(on)); if (on) $("select", el).focus(); }
  $(".brand i").innerHTML = ICON.hotel; $("#demoBtn").innerHTML = `${ICON.sliders} Demo controls`; $("#demoBtn").addEventListener("click", () => toggleDemo());
  { const sb = document.createElement("button"); sb.className = "demoBtn"; sb.id = "setBtn"; sb.type = "button"; sb.setAttribute("aria-expanded", "false"); sb.setAttribute("aria-controls", "settings"); sb.innerHTML = `${ICON.gear} Settings`; $("#demoBtn").before(sb); sb.addEventListener("click", () => toggleSettings()); }
  document.addEventListener("pointerdown", (e) => { [["#demo", "#demoBtn", toggleDemo], ["#settings", "#setBtn", toggleSettings]].forEach(([pn, bn, fn]) => { const el = $(pn); if (el.classList.contains("on") && !el.contains(e.target) && !e.target.closest(bn)) fn(false); }); });
  /* a page that was closed during a check starts clean: the check is simply due again in a few seconds */
  saveTracks(tracks().map((t) => ({ ...t, checking: false, nextAt: t.checking && !t.stopped && t.choices && t.choices.every ? Date.now() + 5000 : t.nextAt })));
  demoPanel(); settingsPanel(); setInterval(bgTick, 250); render();
})();
