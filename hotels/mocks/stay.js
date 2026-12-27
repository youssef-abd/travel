/* Stay mock: every screen of the lodging app on real recorded runs (stay-data-<city>.js). No city is built in: the city is whatever is typed,
   and only cities with a recorded run can show prices here (the real app runs any city). Screens: search, waiting, results, place panel,
   sources, filters, shortlist + compare, price watch, and every empty / error state. */
(() => {
  const C = window.Core, { esc, eur, ICON } = C, DATA = window.STAY_DATA, KEYS = Object.keys(DATA);
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  const store = { get(k, d) { try { const v = JSON.parse(localStorage.getItem(k)); return v == null ? d : v; } catch { return d; } }, set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} } };
  const demo = Object.assign({ scenario: "normal", speed: 24, train: false, example: false }, store.get("stay.demo", {}));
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

  /* ---------- router ---------- */
  let run = null, tick = null, lastRoute = "";
  const parse = () => { const h = location.hash.slice(1) || "/", [path, qs] = h.split("?"); return { parts: path.split("/").filter(Boolean), q: Object.fromEntries(new URLSearchParams(qs || "")) }; };
  const go = (path) => { if (location.hash.slice(1) === path) render(); else location.hash = path; };
  const curKey = () => (lastRun() && DATA[lastRun().key] ? lastRun().key : lastReq() && DATA[lastReq().key] ? lastReq().key : null);
  const short = () => store.get("stay.short", {});
  const shortOf = (key) => short()[key] || [];
  function nav(active) {
    const key = curKey(), n = key ? shortOf(key).length : 0, wn = store.get("stay.watch", []).length;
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
    if (e.key === "Escape") { if ($("#demo").classList.contains("on")) { toggleDemo(false); return; } if (box === $("#sheet")) { e.preventDefault(); closeSheet(true); } else if (box) { e.preventDefault(); closeModal(); } }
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
      if (demo.scenario === "limit") return fail("You have used all 20 searches for today, and the count starts again tomorrow. The saved results below still open.", "fc");
      if (r.kind === "typo") { errEl.innerHTML = `${ICON.warn}<span>We could not find “${esc(ct)}”. Did you mean <button class="linkbtn" type="button" id="fix">${esc(DATA[r.key].meta.city)}</button>?</span>`; $("#fc").classList.add("bad"); $("#fix").addEventListener("click", () => { $("#city").value = DATA[r.key].meta.city; f.requestSubmit(); }); return; }
      if (r.kind === "unknown") { errEl.innerHTML = `${ICON.info}<span>This mock only has recorded prices for ${KEYS.map((k) => `<button class="linkbtn" type="button" data-fill="${k}">${esc(DATA[k].meta.city)}</button>`).join(", ")}. The real app looks up any city first, then asks the sellers.</span>`; $("#fc").classList.add("bad");
        $$("[data-fill]", errEl).forEach((x) => x.addEventListener("click", () => { $("#city").value = DATA[x.dataset.fill].meta.city; f.requestSubmit(); })); return; }
      startRun(r.key, a, b);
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
  let bg = null;
  function startRun(key, a, b) {
    store.set("stay.lastReq", { key, in: a, out: b }); const plan = planRun(key, demo.scenario);
    run = { key, in: a, out: b, t0: performance.now(), plan, scenario: demo.scenario, finished: false, earlySet: null }; clearInterval(bg); bg = setInterval(checkRun, 250); go(`/wait/${key}`);
  }
  const checkRun = () => { if (!run || run.finished) { clearInterval(bg); return; } if (tNow() >= run.plan.done) finish(); };
  const tNow = () => run ? Math.min((performance.now() - run.t0) / 1000 * demo.speed, run.plan.done + 1) : 0;
  const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  function wait(key) {
    if (!run || run.key !== key || run.finished) { if (run && run.finished && run.key === key) return go(`/r/${key}`); return go("/"); }
    const meta = DATA[key].meta, cd = C.dateRange(run.in, run.out), nn = C.nightsBetween(run.in, run.out);
    view$.innerHTML = `<div class="screen">
      <div class="waitHead"><div><h1>Searching ${esc(meta.city)}</h1><p class="sub"><b>${cd}</b> · ${nn} night${nn > 1 ? "s" : ""} · 2 adults, 1 room</p></div>
        <div class="clock"><span id="clk">0:00</span><small>about 8 minutes in real time · demo runs ×${demo.speed} faster</small></div></div>
      <div class="stages" id="stages"><div class="stage" data-s="0"><i>1</i>Find the city</div><div class="stage" data-s="1"><i>2</i>Ask the sellers</div><div class="stage" data-s="2"><i>3</i>Merge the same place</div></div>
      <div class="bigbar" role="progressbar" aria-label="Search progress" aria-valuemin="0" aria-valuemax="100"><i id="pbar"></i></div>
      <div class="tickets" id="tickets">${run.plan.srcs.map((s) => { const m = C.SRC[s.id] || { name: s.id }; return `<div class="tk glass queued" data-id="${s.id}">${C.logo(m.logo || m.name)}<b>${esc(m.name)}</b><span class="st"></span></div>`; }).join("")}</div>
      <div class="waitFoot"><button class="btn" id="early" type="button" hidden>${ICON.list}<span></span></button><button class="btn ghost sm" id="cancel" type="button">Cancel</button><span class="demonote" id="wn">Closing this tab does not stop the search: the cloud keeps going and the result is waiting in Saved results.</span></div>
    </div>`;
    $("#cancel").addEventListener("click", () => { run = null; go("/"); toast("Search cancelled"); });
    $("#early").addEventListener("click", () => { run.earlySet = okDone(); go(`/r/${key}?early=1`); });
    const upd = () => {
      const t = tNow(), p = run.plan; $("#clk").textContent = mmss(t); $("#pbar").style.width = Math.min(100, t / p.done * 100) + "%"; $(".bigbar").setAttribute("aria-valuenow", String(Math.round(Math.min(100, t / p.done * 100))));
      const stage = t < 40 ? 0 : t < p.mergeAt ? 1 : 2; $$(".stage").forEach((el, i) => { el.classList.toggle("on", i === stage); el.classList.toggle("done", i < stage); const ic = $("i", el); ic.innerHTML = i < stage ? ICON.check : String(i + 1); });
      p.srcs.forEach((s) => { const el = $(`.tk[data-id="${s.id}"]`), st = $(".st", el); let cls, txt;
        if (t >= s.fin) { cls = s.ok ? "ok" : "bad"; txt = s.ok ? `${ICON.check} ${s.rows} places · ${s.secs} s` : `${ICON.warn} ${esc(C.failReason(s.err, s.id))}`; }
        else if (t >= s.start) { cls = "run"; txt = "Searching…"; } else { cls = "queued"; txt = t < 40 ? "Waiting for the city" : "Starting a cloud server"; }
        const sig = cls + txt; if (el.dataset.sig !== sig) { el.dataset.sig = sig; el.className = "tk glass " + cls; st.innerHTML = txt; } });
      const done = okDone(), btn = $("#early"); if (done.size >= 2 && t < p.done) { const n = views(key, done).length; btn.hidden = false; $("span", btn).textContent = `Show early results · ${n} places so far`; } else btn.hidden = true;
    };
    upd(); tick = setInterval(upd, 120);
  }
  const okDone = () => { const t = tNow(); return new Set(run.plan.srcs.filter((s) => s.ok && t >= s.fin).map((s) => s.id)); };
  function finish() {
    if (!run || run.finished) return; run.finished = true; clearInterval(tick); tick = null; clearInterval(bg); const okIds = run.plan.srcs.filter((s) => s.ok).map((s) => s.id), cur = parse(), onWait = cur.parts[0] === "wait";
    if (!okIds.length) { if (!onWait) return toast("Nothing came back for " + DATA[run.key].meta.city); view$.innerHTML = `<div class="screen"><div class="empty glass"><div class="ic">${ICON.warn}</div><h2>Nothing came back</h2><p>None of the ${run.plan.srcs.length} sellers answered. The cloud servers never started, so no price was read. This did not use any seller's limit. Try again in a few minutes.</p><div class="row"><button class="btn" id="again" type="button">${ICON.refresh} Try again</button><a class="btn ghost" href="#/">Back to search</a></div></div></div>`;
      $("#again").addEventListener("click", () => { const r = run; run = null; startRun(r.key, r.in, r.out); }); say("Nothing came back"); return; }
    store.set("stay.last", { key: run.key, in: run.in, out: run.out, okIds, at: Date.now(), scenario: run.scenario });
    if (onWait) go(`/r/${run.key}`); else if (cur.q.early) { go(`/r/${run.key}`); toast("Final results are in"); } else { toast(`Results for ${DATA[run.key].meta.city} are ready`); nav(cur.parts[0] === "r" ? "results" : cur.parts[0] === "s" ? "shortlist" : cur.parts[0] === "w" ? "watch" : "search"); }
  }

  /* ================= RESULTS ================= */
  const DEF = { cat: "all", sort: "price", q: "", pmin: "", pmax: "", rmin: "0", smin: "0", multi: "0", beds: "1", place: "" };
  function results(key, q0) {
    const meta = DATA[key].meta, nights = meta.nights, req = lastReq(), L = lastRun();
    const isEarly = !!q0.early && run && run.key === key && !run.finished && run.earlySet;
    const set = isEarly ? run.earlySet : (L && L.key === key && L.okIds ? new Set(L.okIds) : allOk(key));
    const V = views(key, set); const p = { ...DEF, ...q0 }; let limit = 24;
    const ci = (req && req.key === key ? req.in : meta.checkin), co = (req && req.key === key ? req.out : meta.checkout), moved = ci !== meta.checkin || co !== meta.checkout;
    const when_ = L && L.key === key && L.at && L.scenario !== "recorded" ? new Date(L.at).toISOString() : meta.generated_at, stale = ageH(when_) > 6;
    const okN = set.size, totN = meta.sources.length, shortIds = new Set(shortOf(key)), watching = store.get("stay.watch", []).some((w) => w.key === key && w.in === ci && w.out === co);
    const prices = V.map((v) => night(v, key)).sort((a, b) => a - b), lo = Math.floor((prices[0] || 0) / 10) * 10, hi = Math.max(lo + 10, Math.ceil((prices[Math.floor(prices.length * .92)] || 10) / 10) * 10);
    const pmin = () => (p.pmin === "" ? lo : +p.pmin), pmax = () => (p.pmax === "" ? hi : +p.pmax);
    const filt = (ignorePrice) => V.filter((v) => (p.cat === "all" || v.category === p.cat) && (!p.q || v.name.toLowerCase().includes(p.q.toLowerCase())) && (ignorePrice || ((p.pmin === "" || night(v, key) >= +p.pmin) && (p.pmax === "" || +p.pmax >= hi || night(v, key) <= +p.pmax)))
      && (!+p.rmin || (v.rating || 0) >= +p.rmin) && (!+p.smin || (v.stars || 0) >= +p.smin) && (p.multi !== "1" || v.n >= 2) && (p.beds === "1" || v.best_basis !== "bed"));
    const by = { price: (a, b) => a.best.price_total - b.best.price_total, rating: (a, b) => (b.rating || 0) - (a.rating || 0) || a.best.price_total - b.best.price_total, sources: (a, b) => b.n - a.n || a.best.price_total - b.best.price_total };
    const sort = (l) => l.sort(by[p.sort] || by.price);
    const sync = () => { const sp = new URLSearchParams(); Object.keys(DEF).forEach((k) => { if (String(p[k]) !== DEF[k] && p[k] !== "" ) sp.set(k, p[k]); }); if (isEarly) sp.set("early", "1"); const s = sp.toString(); history.replaceState(null, "", `${location.pathname}${location.search}#/r/${key}${s ? "?" + s : ""}`); };
    const counts = { all: V.length, hotel: V.filter((v) => v.category === "hotel").length, hostel: V.filter((v) => v.category === "hostel").length, apartment: V.filter((v) => v.category === "apartment").length };

    view$.innerHTML = `<div class="screen">
      <div class="rhead"><div><h1>${esc(meta.city)}</h1><p class="sub"><b>${C.dateRange(ci, co)}</b> · ${C.nightsBetween(ci, co)} nights · 2 adults, 1 room</p></div>
        <div class="row"><button class="btn ghost sm" id="refresh" type="button">${ICON.refresh} Refresh prices</button><button class="btn ghost sm" id="watchBtn" type="button" aria-pressed="${watching}">${ICON.bell} ${watching ? "Watching" : "Watch daily"}</button></div></div>
      <div class="rmeta"><button class="pill ${okN < totN ? "warn" : "ok"}" id="srcBtn" type="button">${okN < totN ? ICON.warn : ICON.check} ${okN} of ${totN} sellers answered</button>
        <span class="pill ${stale ? "warn" : ""}">${ICON.clock} Prices as of ${when(when_)} · ${ago(when_)}</span><span class="pill">${V.length} places merged from ${meta.counts.rows} offers</span></div>
      ${isEarly ? `<div class="early glass">${ICON.warn}<div><b>Early results.</b> Only ${okN} of ${totN} sellers have answered so far, so prices may drop and more places will appear.</div><button class="btn sm" id="back2wait" type="button">Back to the wait</button></div>` : ""}
      ${moved ? `<div class="early glass">${ICON.info}<div><b>Demo note.</b> The prices here are the recorded run for ${C.dateRange(meta.checkin, meta.checkout)}. A real search would price your dates.</div></div>` : ""}
      ${stale && !isEarly ? `<div class="early glass">${ICON.clock}<div><b>These prices are ${ago(when_).replace(" ago", "")} old.</b> Hotel prices move. Refresh before you book.</div><button class="btn sm" id="refresh2" type="button">${ICON.refresh} Refresh</button></div>` : ""}
      <div class="controls"><div class="seg glass" id="seg" role="group" aria-label="Type"></div>
        <label class="search glass"><span class="sr">Search a place</span>${ICON.search}<input id="q" type="search" placeholder="Search a place" autocomplete="off" value="${esc(p.q)}"></label>
        <button class="fbtn glass" id="fbtn" type="button" aria-haspopup="dialog">${ICON.filter} Filters <span class="badge" id="fcount" hidden></span></button>
        <div class="seg glass sortBox" id="sort" role="group" aria-label="Sort"></div></div>
      <div class="chipsRow" id="chips"></div>
      <div class="count" id="count"></div>
      <div class="grid" id="grid"></div><div class="more" id="more"></div>
      <p class="hint" style="margin:30px 2px 0;max-width:62ch">Mock: a cut of the recorded run (${V.length} of ${meta.counts.lodgings} places). No photos, address or cancellation terms yet: the sellers' search lists do not carry them, so open the seller to check before you book.</p></div>`;

    const cardHTML = (v, i) => { const S = v._s.filter((o) => !o.high), shown = S.slice(0, 3), on = shortIds.has(v.id);
      return `<article class="card glass" style="--i:${Math.min(i, 14)}" data-id="${v.id}"><button class="open" type="button" aria-label="Open ${esc(v.name)}, ${eur(night(v, key))} ${unit(v)}"></button>
        <div class="top"><span class="mark" style="--c:var(--${v.category})">${ICON[v.category]}${C.LABEL[v.category]}</span><span class="rt"><span class="rate">${v.rating ? ICON.star + v.rating.toFixed(1) : ""}${v.reviews ? `<small>${v.reviews.toLocaleString()}</small>` : ""}</span>
          <button class="heart" type="button" aria-pressed="${on}" aria-label="${on ? "Remove from" : "Add to"} shortlist: ${esc(v.name)}">${ICON.heart}</button></span></div>
        <h3>${esc(v.name)}</h3><div class="meta">${v.stars ? `<span class="st">${"★".repeat(v.stars)}</span>` : ""}<span>${basisNote(v)}</span></div>
        <div class="priceRow"><div><div class="price">${eur(night(v, key))}<small>${unit(v)}</small></div><div class="total">${eur(v.best.price_total)} for the stay · ${nights} nights</div></div><div class="cnt2"><b>${v.n}</b>${v.n > 1 ? "sellers compared" : "seller, not cross-checked"}</div></div>
        <div class="chips" title="Price for the whole stay at each seller">${shown.map((o, k) => `<span class="chip ${k === 0 ? "first" : ""}">${C.logo(o.seller)}<b>${esc(o.seller)}</b> ${eur(o.price_total)}</span>`).join("")}${S.length > 3 ? `<span class="chip more">+${S.length - 3} more</span>` : ""}</div></article>`; };
    const paint = () => {
      const l = sort(filt(false)), rooms = p.sort === "price" ? l.filter((v) => v.best_basis !== "bed") : l, beds = p.sort === "price" ? l.filter((v) => v.best_basis === "bed") : [], both = rooms.length && beds.length;
      const flat = [...rooms.map((v) => [v, 0]), ...beds.map((v) => [v, 1])].slice(0, limit); let h = "", last = -1;
      flat.forEach(([v, g], i) => { if (both && g !== last) h += `<div class="secTitle"><b>${g ? "Dorm beds" : "Rooms and whole places"}</b><span>${g ? "Priced per person, per night, so they are kept apart from room prices." : "Priced per night for the whole room or place."}</span></div>`; last = g; h += cardHTML(v, i); });
      const g = $("#grid"); g.innerHTML = h || `<div class="empty glass" style="grid-column:1/-1">${ICON.search ? `<div class="ic">${ICON.search}</div>` : ""}<h2>No place matches</h2><p>${V.length ? "Nothing fits all your filters. Loosen one of them." : "Nothing came back for this search."}</p><div class="row"><button class="btn" id="clr" type="button">Clear filters</button></div></div>`;
      const c = $("#clr"); if (c) c.addEventListener("click", () => { Object.assign(p, DEF, { cat: p.cat }); p.q = ""; $("#q").value = ""; limit = 24; sync(); paint(); });
      $("#count").innerHTML = `<span>Showing ${flat.length} of ${l.length} place${l.length === 1 ? "" : "s"} · ${p.sort === "price" ? "cheapest first" : p.sort === "rating" ? "best rated first" : "most compared first"}</span>${beds.length && p.sort !== "price" ? '<span>Dorm beds are priced per person</span>' : ""}${both && p.sort === "price" ? `<button class="linkbtn" id="jump" type="button">Jump to ${beds.length} dorm bed${beds.length > 1 ? "s" : ""} (per person)</button>` : ""}`;
      const jb = $("#jump"); if (jb) jb.addEventListener("click", () => { limit = Math.max(limit, rooms.length + 12); paint(); const t = $$(".secTitle")[1]; if (t) t.scrollIntoView({ behavior: reduce.matches ? "auto" : "smooth", block: "start" }); });
      $("#more").innerHTML = l.length > limit ? `<button class="btn ghost" id="moreBtn" type="button">Show ${Math.min(24, l.length - limit)} more · ${l.length - limit} left</button>` : ""; const mb = $("#moreBtn"); if (mb) mb.addEventListener("click", () => { limit += 24; paint(); });
      const chips = []; const add = (label, fn) => chips.push([label, fn]);
      if (p.q) add(`Search: ${p.q}`, () => { p.q = ""; $("#q").value = ""; }); if (p.pmin !== "" || (p.pmax !== "" && +p.pmax < hi)) add(`${eur(pmin()).replace(/\u00a0€/, "")}–${+p.pmax >= hi || p.pmax === "" ? "any" : eur(pmax()).replace(/\u00a0€/, "")} € / night`, () => { p.pmin = ""; p.pmax = ""; });
      if (+p.rmin) add(`Rating ${p.rmin}+`, () => p.rmin = "0"); if (+p.smin) add(`${p.smin}+ stars`, () => p.smin = "0"); if (p.multi === "1") add("2+ sellers", () => p.multi = "0"); if (p.beds !== "1") add("No dorm beds", () => p.beds = "1");
      $("#chips").innerHTML = chips.map(([t], i) => `<span class="fchip">${esc(t)}<button type="button" data-ci="${i}" aria-label="Remove filter ${esc(t)}">${ICON.close}</button></span>`).join("") + (chips.length > 1 ? '<button class="linkbtn" id="clrAll" type="button">Clear all</button>' : "");
      $$("[data-ci]").forEach((b) => b.addEventListener("click", () => { chips[+b.dataset.ci][1](); limit = 24; sync(); paint(); })); const ca = $("#clrAll"); if (ca) ca.addEventListener("click", () => { Object.assign(p, DEF, { cat: p.cat }); p.q = ""; $("#q").value = ""; limit = 24; sync(); paint(); });
      const fc = $("#fcount"), n = chips.filter((c) => !/^Search/.test(c[0])).length; fc.hidden = !n; fc.textContent = n; return l.length;
    };
    segment($("#seg"), [["all", "All", "", counts.all], ["hotel", "Hotels", ICON.hotel, counts.hotel], ["hostel", "Hostels", ICON.hostel, counts.hostel], ["apartment", "Apartments", ICON.apartment, counts.apartment]], p.cat, (v) => { p.cat = v; limit = 24; sync(); paint(); });
    segment($("#sort"), [["price", "Price"], ["rating", "Rating"], ["sources", "Most compared"]], p.sort, (v) => { p.sort = v; limit = 24; sync(); paint(); });
    $("#q").addEventListener("input", (e) => { p.q = e.target.value; limit = 24; sync(); paint(); });
    $("#srcBtn").addEventListener("click", () => sourcesModal(key, set));
    $("#refresh").addEventListener("click", () => refreshModal(key, ci, co)); const r2 = $("#refresh2"); if (r2) r2.addEventListener("click", () => refreshModal(key, ci, co));
    $("#watchBtn").addEventListener("click", () => watchModal(key, ci, co, V));
    const bw = $("#back2wait"); if (bw) bw.addEventListener("click", () => go(`/wait/${key}`));
    $("#fbtn").addEventListener("click", () => filtersModal());
    $("#grid").addEventListener("click", (e) => { const hb = e.target.closest(".heart"), cardEl = e.target.closest(".card"); if (!cardEl) return; const v = V.find((x) => x.id === cardEl.dataset.id);
      if (hb) { toggleShort(key, v.id); const on = shortIds.has(v.id); hb.setAttribute("aria-pressed", String(on)); hb.setAttribute("aria-label", `${on ? "Remove from" : "Add to"} shortlist: ${v.name}`); return; }
      if (e.target.closest(".open")) { p.place = v.id; sync(); openSheet(v, cardEl, false); } });
    function toggleShort(k, id) { const s = short(), a = new Set(s[k] || []); if (a.has(id)) { a.delete(id); shortIds.delete(id); toast("Removed from shortlist"); } else { a.add(id); shortIds.add(id); toast(`Added to shortlist · ${a.size}`); } s[k] = [...a]; store.set("stay.short", s); nav("results"); if ($("#sheet").classList.contains("on")) syncHeart(); }
    function syncHeart() { const hb = $(".hbtns .heart"), id = p.place, on = shortIds.has(id); if (hb) { hb.setAttribute("aria-pressed", String(on)); hb.setAttribute("aria-label", on ? "Remove from shortlist" : "Add to shortlist"); } const cardHeart = $(`.card[data-id="${id}"] .heart`); if (cardHeart) cardHeart.setAttribute("aria-pressed", String(on)); }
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
        <div class="switch soon"><div><b>Distance from the centre</b><small>Comes with the map</small></div><button class="tg" type="button" disabled aria-label="Distance from the centre, not available yet"></button></div>`,
      { title: "Filters", foot: `<button class="linkbtn" id="mreset" type="button">Reset all</button><button class="btn" id="mdone" type="button"></button>`, onOpen(m) {
        const r1 = $("#r1", m), r2 = $("#r2", m), fill = $("#fill", m), upd = () => { let a = +r1.value, b = +r2.value; if (a > b) { [a, b] = [b, a]; } fill.style.left = (a - lo) / (hi - lo) * 100 + "%"; fill.style.width = (b - a) / (hi - lo) * 100 + "%";
          $("#v1", m).textContent = eur(a); $("#v2", m).textContent = b >= hi ? `${eur(hi)} and up` : eur(b); $$("#hist i", m).forEach((el, i) => el.classList.toggle("in", lo + (i + 1) * step > a && lo + i * step <= b)); return [a, b]; };
        const apply = () => { const [a, b] = upd(); p.pmin = a <= lo ? "" : String(a); p.pmax = b >= hi ? "" : String(b); limit = 24; sync(); const n = paint(); $("#mdone", m).textContent = `Show ${n} place${n === 1 ? "" : "s"}`; };
        [r1, r2].forEach((r) => r.addEventListener("input", apply)); upd(); $("#mdone", m).textContent = `Show ${total} place${total === 1 ? "" : "s"}`;
        $$(".opt", m).forEach((b) => b.addEventListener("click", () => { p[b.dataset.k] = b.dataset.v; $$(`.opt[data-k="${b.dataset.k}"]`, m).forEach((x) => x.setAttribute("aria-pressed", String(x === b))); apply(); }));
        $("#tg-multi", m).addEventListener("click", (e) => { p.multi = p.multi === "1" ? "0" : "1"; e.currentTarget.setAttribute("aria-pressed", String(p.multi === "1")); apply(); });
        $("#tg-beds", m).addEventListener("click", (e) => { p.beds = p.beds === "1" ? "0" : "1"; e.currentTarget.setAttribute("aria-pressed", String(p.beds === "1")); apply(); });
        $("#mreset", m).addEventListener("click", () => { Object.assign(p, DEF, { cat: p.cat, q: p.q }); closeModal(true); sync(); paint(); filtersModal(); });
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
      { title: "Refresh prices?", foot: `<button class="btn ghost" type="button" data-close>Not now</button><button class="btn" id="go" type="button">${ICON.refresh} Run it again</button>`, onOpen(m) { $$("[data-close]", m).forEach((b) => b.addEventListener("click", () => closeModal())); $("#go", m).addEventListener("click", () => { closeModal(true); if (demo.scenario === "limit") { toast("Daily limit reached: 20 of 20 searches used"); return; } startRun(key, a, b); }); } });
  }
  function watchModal(key, a, b, V) {
    const ws = store.get("stay.watch", []), ex = ws.findIndex((w) => w.key === key && w.in === a && w.out === b);
    if (ex >= 0) { ws.splice(ex, 1); store.set("stay.watch", ws); nav("results"); $("#watchBtn").setAttribute("aria-pressed", "false"); $("#watchBtn").innerHTML = `${ICON.bell} Watch daily`; return toast("Stopped watching"); }
    if (ws.length >= 3) return openModal(`<p style="margin:0;color:var(--text2)">You can watch up to 3 searches. Stop one on the Watch page first.</p>`, { title: "Watch limit reached", foot: `<a class="btn" href="#/w">Open Watch</a>` });
    openModal(`<p style="margin:0;color:var(--text2)">Check ${esc(DATA[key].meta.city)}, ${C.dateRange(a, b)} every morning at 07:00 and keep the cheapest price each day, so you can see whether it goes up or down.</p>
      <div class="group"><div class="srow off">${ICON.clock}<div><b>One search a day</b><small>Each check is a full run, about 8 cloud minutes. It stops by itself after check-in.</small></div></div><div class="srow off">${ICON.bell}<div><b>No alert yet</b><small>The history only fills in as days pass. Nothing is invented.</small></div></div></div>`,
      { title: "Watch these prices?", foot: `<button class="btn ghost" type="button" data-close>Not now</button><button class="btn" id="ok" type="button">${ICON.bell} Watch daily</button>`, onOpen(m) { $$("[data-close]", m).forEach((x) => x.addEventListener("click", () => closeModal()));
        $("#ok", m).addEventListener("click", () => { const rooms = V.filter((v) => v.best_basis !== "bed").map((v) => night(v, key)), first = Math.min(...rooms); ws.push({ id: Date.now(), key, city: DATA[key].meta.city, in: a, out: b, since: Date.now(), points: [{ t: Date.now(), v: first }] }); store.set("stay.watch", ws);
          closeModal(true); nav("results"); $("#watchBtn").setAttribute("aria-pressed", "true"); $("#watchBtn").innerHTML = `${ICON.bell} Watching`; toast("Watching · first check saved"); }); } });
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

  /* ================= WATCH ================= */
  function watchScreen() {
    const ws = store.get("stay.watch", []);
    const spark = (pts, example) => { if (pts.length < 2) return `<svg class="spark" viewBox="0 0 300 70" role="img" aria-label="One check so far"><line x1="8" y1="35" x2="292" y2="35" stroke="rgba(255,255,255,.12)" stroke-dasharray="3 5"/><circle cx="14" cy="35" r="5" fill="#9db0ff"/><text x="26" y="39">first check</text></svg>`;
      const mn = Math.min(...pts), mx = Math.max(...pts), X = (i) => 10 + i / (pts.length - 1) * 280, Y = (v) => 58 - (mx === mn ? .5 : (v - mn) / (mx - mn)) * 46, d = pts.map((v, i) => `${i ? "L" : "M"}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`).join(" ");
      return `<svg class="spark" viewBox="0 0 300 70" role="img" aria-label="Cheapest room per night over ${pts.length} days, from ${mx} to ${mn} euros"><path d="${d}" fill="none" stroke="#9db0ff" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/><circle cx="${X(pts.length - 1)}" cy="${Y(pts[pts.length - 1])}" r="4.5" fill="#fff"/><text x="10" y="12">${eur(mx)}</text><text x="10" y="68">${eur(mn)}</text></svg>${example ? '<span class="tag">Example, not real data</span>' : ""}`; };
    const ex = [58, 57, 57, 59, 61, 60, 56, 54, 54, 55, 52, 53, 51, 49];
    view$.innerHTML = `<div class="screen"><h1>Price watch</h1><p class="lede">One search a day for the trips you are still deciding on. Only the cheapest room per night is kept.</p>
      ${ws.length ? `<div class="wcards">${ws.map((w) => { const cur = w.points[w.points.length - 1]; return `<div class="wc glass"><div class="t"><div><b class="c">${esc(w.city)}</b><div class="small">${C.dateRange(w.in, w.out)} · checked daily at 07:00</div></div><span class="pill ok">${ICON.check} Watching</span></div>
        <div><div class="small">Cheapest room per night</div><div class="price" style="margin-top:6px">${eur(demo.example ? ex[ex.length - 1] : cur.v)}<small>/ night</small></div></div>
        ${spark(demo.example ? ex : w.points.map((x) => x.v), demo.example)}
        <p class="small" style="margin:0">${demo.example ? "A line like this appears once a second daily check has run." : `Day 1 saved on ${when(new Date(w.since).toISOString())}. A line appears after the second daily check.`} Each check is one search of the 20 a day.</p>
        <div class="row"><a class="btn ghost sm" href="#/r/${w.key}">${ICON.list} Open results</a><button class="btn ghost sm" type="button" data-stop="${w.id}">${ICON.trash} Stop watching</button></div></div>`; }).join("")}</div>`
      : `<div class="empty glass"><div class="ic">${ICON.bell}</div><h2>Nothing watched yet</h2><p>Open a result and press “Watch daily”. You can watch up to 3 searches, and a watch stops by itself after check-in.</p><div class="row"><a class="btn" href="#/">${ICON.search} Search</a></div></div>`}</div>`;
    $$("[data-stop]").forEach((b) => b.addEventListener("click", () => { store.set("stay.watch", ws.filter((w) => String(w.id) !== b.dataset.stop)); toast("Stopped watching"); watchScreen(); nav("watch"); }));
  }

  /* ================= DEMO PANEL ================= */
  function demoPanel() {
    const el = $("#demo"); el.innerHTML = `<h2>Demo controls</h2><label>Scenario for the next search<select id="d-sc"><option value="normal">Normal: whatever the run really returned</option><option value="partial">Two sellers fail (Expedia, Trivago)</option><option value="none">Nothing answers</option><option value="limit">Daily limit reached</option></select></label>
      <label>Wait speed<select id="d-sp"><option value="24">×24 · about 20 s</option><option value="80">×80 · about 6 s</option></select></label>
      <label style="display:flex;gap:10px;align-items:center"><input type="checkbox" id="d-tr"> Arrive from a train result (prefilled form)</label>
      <label style="display:flex;gap:10px;align-items:center"><input type="checkbox" id="d-ex"> Show an example price history on Watch</label>
      <div class="row"><button class="btn ghost sm" id="d-skip" type="button">Skip to the end of the wait</button><button class="btn ghost sm" id="d-reset" type="button">Reset saved data</button></div>
      <p class="demonote" style="margin:0">Prices come from real runs on Berlin, Lisbon and Paris (a cut of ~230 places each). Everything else on screen is the real flow.</p>`;
    $("#d-sc").value = demo.scenario; $("#d-sp").value = String(demo.speed); $("#d-tr").checked = demo.train; $("#d-ex").checked = demo.example;
    $("#d-sc").addEventListener("change", (e) => { demo.scenario = e.target.value; saveDemo(); }); $("#d-sp").addEventListener("change", (e) => { demo.speed = +e.target.value; saveDemo(); });
    $("#d-tr").addEventListener("change", (e) => { demo.train = e.target.checked; saveDemo(); if (!parse().parts.length) render(); }); $("#d-ex").addEventListener("change", (e) => { demo.example = e.target.checked; saveDemo(); if (parse().parts[0] === "w") render(); });
    $("#d-skip").addEventListener("click", () => { if (run && !run.finished) { run.t0 = performance.now() - (run.plan.done + 1) / demo.speed * 1000; toggleDemo(false); } else toast("No search is running"); });
    $("#d-reset").addEventListener("click", () => { ["stay.lastReq", "stay.last", "stay.short", "stay.watch"].forEach((k) => localStorage.removeItem(k)); Object.keys(localStorage).filter((k) => k.startsWith("stay.cmp.")).forEach((k) => localStorage.removeItem(k)); toggleDemo(false); go("/"); render(); toast("Saved data cleared"); });
  }
  function toggleDemo(on) { const el = $("#demo"); on = on == null ? !el.classList.contains("on") : on; el.classList.toggle("on", on); $("#demoBtn").setAttribute("aria-expanded", String(on)); if (on) $("select", el).focus(); }
  $(".brand i").innerHTML = ICON.hotel; $("#demoBtn").innerHTML = `${ICON.sliders} Demo controls`; $("#demoBtn").addEventListener("click", () => toggleDemo());
  document.addEventListener("pointerdown", (e) => { const el = $("#demo"); if (el.classList.contains("on") && !el.contains(e.target) && !$("#demoBtn").contains(e.target)) toggleDemo(false); });
  demoPanel(); render();
})();
