/* Stay (hotels): the real page. Same screens and look as the mock, but every number comes from the cloud: results are the merged hotels.json of a real run,
   a search is a TRACKED search kept by the Worker (it re-checks by itself until stopped), and the city is whatever is typed (nothing is built in).
   The Worker only ever tells GitHub a job id; the city and dates stay in the Worker's database. */
(() => {
  const C = window.Core, { esc, eur, ICON } = C, DATA = {};
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  /* map background: OpenFreeMap vector tiles drawn by MapLibre (free, no key, commercial use allowed with credit); the page keeps its own gestures and price pins on top */
  const MSTY = { streets: "https://tiles.openfreemap.org/styles/positron", dark: "https://tiles.openfreemap.org/styles/fiord" };
  const MATTR = '<a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a> · <a href="https://www.openmaptiles.org/" target="_blank" rel="noopener">© OpenMapTiles</a> · Data <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap contributors</a>';
  let glP = null, glLive = null;
  const glLoad = () => glP || (glP = new Promise((res, rej) => { const l = document.createElement("link"); l.rel = "stylesheet"; l.href = "vendor/maplibre-gl.css"; document.head.appendChild(l); const sc = document.createElement("script"); sc.src = "vendor/maplibre-gl.js"; sc.onload = () => res(window.maplibregl); sc.onerror = () => { glP = null; rej(new Error("maplibre")); }; document.head.appendChild(sc); }));
  const store = { get(k, d) { try { const v = JSON.parse(localStorage.getItem(k)); return v == null ? d : v; } catch { return d; } }, set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} } };
  const demo = { scenario: "normal" };
  const norm = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
  const today = () => new Date().toISOString().slice(0, 10);
  const ago = (iso) => { const m = Math.max(1, Math.round((Date.now() - new Date(iso)) / 60000)); return m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} day${Math.round(m / 1440) > 1 ? "s" : ""} ago`; };
  const ageH = (iso) => (Date.now() - new Date(iso)) / 36e5;
  const when = (iso) => { const d = new Date(iso); return `${d.getDate()} ${C.MON[d.getMonth()]}, ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`; };
  const view$ = $("#view"), toast = (msg, ms = 2600) => { const t = $("#toast"); t.textContent = msg; t.classList.add("on"); clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove("on"), ms); };
  const say = (msg) => { $("#live").textContent = ""; setTimeout(() => $("#live").textContent = msg, 30); };

  /* ---------- the Worker: every call carries the access key (asked once, kept on this device) ---------- */
  const kh = () => ({ "x-key": localStorage.getItem("tkey") || "" });
  async function api(path, opt = {}) {
    for (let tries = 0; tries < 2; tries++) {
      const res = await fetch(path, { ...opt, headers: { ...kh(), ...(opt.body ? { "content-type": "application/json" } : {}), ...(opt.headers || {}) } });
      if (res.status === 401 && tries === 0) { const k = prompt("Access key"); if (!k) throw new Error("This page needs its access key."); localStorage.setItem("tkey", k); continue; }
      return res;
    }
  }
  const apiJson = async (path, opt) => { const r = await api(path, opt), d = await r.json().catch(() => ({})); if (!r.ok) { const e = new Error(d.error || `The server answered ${r.status}`); e.status = r.status; throw e; } return d; };
  const post = (path, body) => apiJson(path, { method: "POST", body: body == null ? undefined : JSON.stringify(body) });

  /* ---------- the sets of sellers and the views of a place ---------- */
  const memo = new Map();
  const views = (key, set) => { const sig = key + "|" + [...set].sort().join(","); if (!memo.has(sig)) memo.set(sig, DATA[key].hotels.map((h) => C.view(h, set)).filter(Boolean)); return memo.get(sig); };
  const allOk = (key) => new Set(DATA[key].meta.sources.filter((s) => s.ok).map((s) => s.source));
  /* the seller's own photo, loaded straight from its image host without our address as referrer; a photo that fails to load simply disappears */
  /* the sellers' image hosts resize on request, so each spot asks for the size it really needs (sharp on 2-3x screens) instead of the one small copy that was stored; a failed request falls back to the stored URL */
  const sized = (u, w) => { try {
    const h = u.split("/")[2] || "", r = Math.round;
    if (h === "pix8.agoda.net") return u.replace(/s=\d+x\d+/, `s=${w}x${r(w * .75)}`);
    if (h === "a0.muscache.com") return u.replace(/im_w=\d+/, `im_w=${w}`);
    if (h === "images.trvl-media.com") return u.replace(/rw=\d+&rh=\d+/, `rw=${w}&rh=${r(w * .75)}`);
    if (h === "imgcy.trivago.com") return u.replace(/h_\d+,q_auto,w_\d+/, `h_${r(w * .67)},q_auto,w_${w}`);
    if (h === "foto.hrsstatic.com") return u.replace(/\/fotos\/0\/2\/\d+\/\d+\/80\//, `/fotos/0/2/${w}/${r(w * .8)}/80/`);
    if (h === "m.ahstatic.com") return u.replace(/\$\d+_\d+\$/, w > 500 ? "$1024_768$" : "$346_260$");
    if (h === "a.hwstatic.com") return u.replace(/w_\d+,h_\d+/, `w_${w},h_${r(w * .667)}`);
    if (h === "dynamic-media-cdn.tripadvisor.com") return u.replace(/photo-[a-z]\//, w > 400 ? "photo-w/" : w > 200 ? "photo-s/" : "photo-f/");
    if (h === "ak-d.tripcdn.com") return u.replace(/_R_\d+_\d+_R5_D/, w > 700 ? "_R_1024_768_R5_D" : w > 400 ? "_R_800_600_R5_D" : "_R_600_400_R5_D");
    if (h.endsWith("bstatic.com")) return u.replace(/\/(square\d+|max\d+x?\d*)\//, w > 500 ? "/max1280x900/" : w > 250 ? "/max500/" : "/square200/");
    if (h === "lh3.googleusercontent.com") return u.replace(/=w\d+-h\d+/, `=w${w}-h${r(w * .667)}`);
  } catch (e) { /* keep the stored URL */ } return u; };
  /* a small blurred copy of the same photo fills the frame, so the whole photo can sit on top uncropped */
  const bgs = (u, w = 48) => { const s = sized(u, w); return { st: esc(`--bg:url('${s.replace(/'/g, "%27")}')`), hb: s === u ? " hb" : "" }; };  /* a tiny copy stretched over the frame is already soft; a host that cannot resize gets a real blur */
  const photo = (v, cls) => { if (!v.image) return ""; if (cls === "cph") return `<div class="cph">${IMG(v.image, 480)}</div>`; const b = bgs(v.image); return `<div class="${cls}${b.hb}" style="${b.st}">${IMG(v.image, 1024)}</div>`; };
  function IMG(u, w) { return `<img src="${esc(sized(u, w))}" data-o="${esc(u)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer">`; }
  /* the panel's photos: one swipeable strip with arrows and a counter (up to 6, from every seller that had some) */
  const gallery = (v) => { const u = (v.images && v.images.length ? v.images : v.image ? [v.image] : []); if (!u.length) return ""; const many = u.length > 1;
    return `<div class="gwrap"><div class="sph gal atstart" data-n="${u.length}"><div class="gt" tabindex="-1">${u.map((x) => { const b = bgs(x, 120); return `<span class="sl${b.hb}" style="${b.st}">${IMG(x, 1200)}</span>`; }).join("")}</div>${many ? `<button class="gb prev" type="button" aria-label="Previous photo">&#8249;</button><button class="gb next" type="button" aria-label="Next photo">&#8250;</button><span class="gc" aria-live="polite">1 / ${u.length}</span>` : ""}</div>${many ? `<div class="gth">${u.map((x, i) => `<button type="button" class="${i ? "" : "on"}" aria-label="Photo ${i + 1} of ${u.length}">${IMG(x, 160)}</button>`).join("")}</div>` : ""}</div>`; };
  const thumb = (v) => (v.image ? `<span class="tb">${IMG(v.image, 200)}</span>` : "");
  const galSync = (b) => { const t = b.querySelector(".gt"); if (!t) return; const n = t.children.length, i = Math.min(n - 1, Math.round(t.scrollLeft / Math.max(1, t.clientWidth))), c = b.querySelector(".gc"); if (c) c.textContent = `${i + 1} / ${n}`; b.classList.toggle("atstart", i === 0); b.classList.toggle("atend", i === n - 1); const w = b.closest(".gwrap"); if (w) w.querySelectorAll(".gth button").forEach((x, k) => x.classList.toggle("on", k === i)); };
  const thumbsOf = (g) => { const w = g.closest(".gwrap"), s = w && w.querySelector(".gth"); if (!s) return; const sl = [...g.querySelectorAll(".gt .sl img")]; if (sl.length < 2) { s.remove(); return; } s.innerHTML = sl.map((x, k) => `<button type="button" aria-label="Photo ${k + 1} of ${sl.length}">${IMG(x.dataset.o || x.src, 160)}</button>`).join(""); };
  document.addEventListener("load", (e) => { const t = e.target; if (t && t.tagName === "IMG" && t.closest(".ph, .sph, .tb, .cph")) t.classList.add("ok"); }, true);
  document.addEventListener("error", (e) => {
    const t = e.target; if (!t || t.tagName !== "IMG") return;
    if (t.dataset.o && t.getAttribute("src") !== t.dataset.o) { t.src = t.dataset.o; return; }  /* the resized request failed: try the stored URL once */
    if (t.closest(".gth")) { const bt = t.closest("button"); if (bt) bt.remove(); return; }
    const g = t.closest(".gal");
    if (g) { (t.closest(".sl") || t).remove(); const left = g.querySelectorAll(".gt .sl").length, w = g.closest(".gwrap"); if (!left) (w || g).remove(); else { g.dataset.n = left; if (left < 2) { g.querySelectorAll(".gb, .gc").forEach((x) => x.remove()); const th = w && w.querySelector(".gth"); if (th) th.remove(); } else { thumbsOf(g); galSync(g); } } return; }
    const b = t.closest(".ph, .sph, .tb, .cph"); if (b) b.remove();
  }, true);
  document.addEventListener("scroll", (e) => { const t = e.target; if (t && t.classList && t.classList.contains("gt")) galSync(t.parentElement); }, true);
  document.addEventListener("click", (e) => { const th = e.target.closest && e.target.closest(".gth button"); if (th) { const gt = th.closest(".gwrap").querySelector(".gt"); gt.scrollTo({ left: [...th.parentElement.children].indexOf(th) * gt.clientWidth, behavior: reduce.matches ? "auto" : "smooth" }); return; } const b = e.target.closest && e.target.closest(".gb"); if (!b) return; const t = b.closest(".gal").querySelector(".gt"); t.scrollBy({ left: (b.classList.contains("next") ? 1 : -1) * t.clientWidth, behavior: reduce.matches ? "auto" : "smooth" }); });
  const night = (v, key) => Math.round(v.best.price_total / DATA[key].meta.nights);
  const unit = (v) => v.best_basis === "bed" ? "/ bed / night" : "/ night";
  const basisNote = (v) => v.best_basis === "bed" ? "per person, dorm bed" : v.best_basis === "listing" ? "whole place" : "room for 2";
  const lastKey = () => { const k = store.get("hotels.last", null); return k && trackOf(k) && trackOf(k).okIds ? k : (TR.find((t) => t.okIds) || {}).key || null; };
  const lastFor = (key) => { const t = trackOf(key); return t && t.okIds ? { key, in: t.in, out: t.out, okIds: t.okIds, at: t.lastAt, scenario: "run" } : null; };

  /* ---------- settings (defaults for new searches, kept by the Worker), tracked searches ---------- */
  const ALL_TYPES = ["hotel", "hostel", "apartment"];
  const SET0 = { types: ALL_TYPES, maxPrice: "", minRating: 0, every: 12, notify: true, quiet: true };
  let SET = { ...SET0 }, TR = [];
  const settings = () => SET;
  const tracks = () => TR;
  const trackOf = (key) => TR.find((t) => t.key === key);
  const patchTrack = (key, fn) => { const t = trackOf(key); if (t) fn(t); return t; };
  const trackSet = (t) => (t.okIds && t.okIds.length ? new Set(t.okIds) : allOk(t.key));
  const matchOf = (t) => (t.summary ? { n: t.summary.n, cheapest: t.summary.cheapest } : { n: 0, cheapest: null });
  const TYPE_NAME = { hotel: "Hotels", hostel: "Hostels", apartment: "Apartments" };
  const everyText = (h) => (!h ? "Check once" : h === 24 ? "Every day" : `Every ${h} hours`);
  const choiceChips = (c) => [c.types.length === 3 ? "All types" : c.types.map((x) => TYPE_NAME[x]).join(" + "), ...(c.maxPrice ? [`Up to ${eur(+c.maxPrice)} a night`] : []), ...(+c.minRating ? [`Rating ${c.minRating}+`] : []), everyText(c.every)];
  const untilText = (ms) => { const m = Math.max(1, Math.round(ms / 60000)); return m < 60 ? `${m} min` : m < 1440 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${Math.round(m / 1440)} days`; };
  const km = (la1, lo1, la2, lo2) => { const r = Math.PI / 180, a = Math.sin((la2 - la1) * r / 2) ** 2 + Math.cos(la1 * r) * Math.cos(la2 * r) * Math.sin((lo2 - lo1) * r / 2) ** 2; return 12742 * Math.asin(Math.sqrt(a)); };
  const saveSettingsObj = (o) => { SET = { ...SET0, ...o }; post("/api/htracks?settings=1", { notify: SET.notify, quiet: SET.quiet, choices: { types: SET.types, maxPrice: SET.maxPrice, minRating: SET.minRating, every: SET.every } }).catch(() => toast("Could not save the settings")); };
  const readSettings = (s) => { const c = (s && s.choices) || {}; SET = { ...SET0, ...c, notify: s && s.notify !== undefined ? s.notify : true, quiet: s && s.quiet !== undefined ? s.quiet : true }; };
  /* the merged result of a track (gzip from the Worker), loaded when a results screen needs it and again when a newer check replaced it */
  async function loadData(key) {
    const r = await api(`/api/hresult?track=${encodeURIComponent(key)}`); if (!r.ok) throw new Error("This search has no result yet.");
    const bin = atob(await r.text()), u8 = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
    const text = await new Response(new Blob([u8]).stream().pipeThrough(new DecompressionStream("gzip"))).text(), d = JSON.parse(text);
    d.job = trackOf(key) ? trackOf(key).okJob : null; DATA[key] = d; memo.clear(); return d;
  }

  /* a tiny skyline whose windows light up one after another, a scan beam, used on running tickets and live strips */
  const SCENE = (() => { const B = [[2, 14, 12], [17, 6, 14], [34, 12, 11], [48, 3, 15], [66, 16, 14]]; let w = "", i = 0, bl = "";
    B.forEach(([x, y, wd]) => { bl += `<rect x="${x}" y="${y}" width="${wd}" height="${32 - y}" rx="2"/>`; for (let cy = y + 4; cy < 28; cy += 6) for (let cx = x + 3; cx < x + wd - 3; cx += 5) w += `<rect class="w" x="${cx}" y="${cy}" width="2.6" height="3" style="--d:${((i++ * 37) % 17) / 10}"/>`; });
    return `<svg class="scn" viewBox="0 0 84 32" aria-hidden="true" focusable="false"><g class="bl">${bl}</g>${w}<rect class="beam" x="0" y="0" width="6" height="32"/></svg>`; })();

  /* ---------- router ---------- */
  const runs = {}; let tick = null, lastRoute = "";
  const parse = () => { const h = location.hash.slice(1) || "/", [path, qs] = h.split("?"); return { parts: path.split("/").filter(Boolean), q: Object.fromEntries(new URLSearchParams(qs || "")) }; };
  const go = (path) => { if (location.hash.slice(1) === path) render(); else location.hash = path; };
  const curKey = () => lastKey();
  const short = () => store.get("stay.short", {});
  const shortOf = (key) => short()[key] || [];
  function nav(active) {
    const key = curKey(), n = key ? shortOf(key).length : 0, wn = tracks().filter((t) => t.unseen).length;
    const items = [["search", "Search", ICON.search, "#/"], ["results", "Results", ICON.list, key ? `#/r/${key}` : "#/"], ["shortlist", "Shortlist", ICON.heart, key ? `#/s/${key}` : "#/s/none", n], ["watch", "Watch", ICON.bell, "#/w", wn]];
    const h = items.map(([id, label, ic, href, b]) => `<a href="${href}" ${active === id ? 'aria-current="page"' : ""}>${ic}<span>${label}</span>${b ? `<span class="badge">${b}</span>` : ""}</a>`).join("");
    $("#tabs").innerHTML = h; $("#dock").innerHTML = h; $("#dock").classList.add("glass");
  }
  const loadingScreen = (msg) => { view$.innerHTML = `<div class="screen"><div class="empty glass"><div class="ic">${SCENE}</div><h2>${esc(msg)}</h2></div></div>`; };
  function render() {
    closeAll(true); clearInterval(tick); tick = null; const r = parse(), [a, key] = r.parts; let screen = "search";
    window.scrollTo(0, 0);
    const sk = a === "s" ? (key && key !== "none" ? key : curKey()) : null, need = a === "r" ? key : sk;
    if (need) {
      const t = trackOf(need);
      if (!t || !t.okIds) { if (t && t.checking) { go(`/wait/${need}`); return; } toast(t ? "This search has no result yet." : "That search is not on this device's list any more."); location.hash = t ? "#/w" : "#/"; return; }
      if (!DATA[need] || DATA[need].job !== t.okJob) {
        loadingScreen("Loading the results…"); nav(a === "r" ? "results" : "shortlist");
        loadData(need).then(() => { const c = parse(); if (c.parts[1] === need) render(); }).catch((e) => { view$.innerHTML = `<div class="screen"><div class="empty glass"><div class="ic">${ICON.warn}</div><h2>Could not load the results</h2><p>${esc(e.message)}</p><div class="row"><a class="btn" href="#/w">Back to Watch</a></div></div></div>`; });
        return;
      }
    }
    if (!a) search(r.q); else if (a === "wait" && trackOf(key)) { screen = "search"; wait(key); } else if (a === "r") { screen = "results"; results(key, r.q); }
    else if (a === "s") { screen = "shortlist"; shortlist(sk); } else if (a === "w") { screen = "watch"; watchScreen(); } else search({});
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
  const lock = (on) => { $("#app").inert = on; $("#dock").inert = on; document.documentElement.classList.toggle("noscroll", on); };
  const focusables = (el) => $$('a[href],button:not([disabled]),input:not([disabled]),select,[tabindex]:not([tabindex="-1"])', el).filter((x) => x.offsetParent !== null || x === document.activeElement);
  addEventListener("keydown", (e) => {
    const box = openCard !== null || $("#sheet").classList.contains("on") ? $("#sheet") : modalOpen ? $("#modal") : null;
    if (e.key === "Escape") { if ($("#settings").classList.contains("on")) { toggleSettings(false); return; } if (box === $("#sheet")) { e.preventDefault(); closeSheet(true); } else if (box) { e.preventDefault(); closeModal(); } }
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
  const HSRC = ["xotelo", "hostelworld", "airbnb", "booking", "agoda", "tripcom", "accor", "hrs", "trivago", "expedia", "lastminute"];
  const choicesFrom = (st) => ({ types: st.types.length ? st.types.slice() : ALL_TYPES.slice(), maxPrice: st.maxPrice, minRating: +st.minRating || 0, every: +st.every });
  function search(q = {}) {
    const city = q.city || "", ci = q.in || "", co = q.out || "", saved = tracks().filter((t) => t.okIds);
    view$.innerHTML = `<div class="screen">
      <div class="hero"><h1>Where are you staying?</h1><p class="lede">Hotels, hostels and apartments from ten sellers in one list, each priced for your dates.</p></div>
      <form class="form glass" id="f" novalidate>
        <div class="fields">
          <div class="field" id="fc"><label for="city">City</label><input id="city" name="city" autocomplete="off" placeholder="Any city" value="${esc(city)}" aria-describedby="err" role="combobox" aria-expanded="false" aria-controls="sug" aria-autocomplete="list" aria-haspopup="listbox" spellcheck="false"><ul class="sug" id="sug" role="listbox" aria-label="City suggestions" hidden></ul></div>
          <div class="field" id="fi"><label for="in">Check-in</label><input id="in" type="date" min="${today()}" value="${ci}"></div>
          <div class="field" id="fo"><label for="out">Check-out</label><input id="out" type="date" min="${today()}" value="${co}"></div>
        </div>
        <div class="row"><span class="pill" id="nn">${ICON.clock}<span>${ci && co ? nightsText(ci, co) : "Pick your dates"}</span></span>
          <span class="guest"><button class="pill" type="button" id="gbtn" aria-expanded="false">${ICON.users}2 adults · 1 room ${ICON.info}</button><span class="note" id="gnote" hidden>Every seller is searched for 2 adults in 1 room. A guest picker would mean changing all ten sellers, so the app shows what it really searched instead of pretending to offer a choice.</span></span>
          <button class="btn" type="submit" id="go" style="margin-left:auto">${ICON.search} Search</button></div>
        <div class="errline" id="err" role="alert" aria-live="polite"></div>
      </form>
      <div class="how"><div class="glass"><b>About 8 minutes</b>Ten sellers are asked at the same time, from cloud servers. You can watch each one, or leave and come back.</div><div class="glass"><b>Same place, one row</b>The same hotel found on several sellers is merged, with a price per seller.</div><div class="glass"><b>Private by design</b>Your city and dates never appear in public logs: the cloud only receives a job id.</div></div>
      ${saved.length ? `<div class="sechd"><h2>Saved results</h2><span class="hint">Open instantly</span></div>
      <div class="saved">${saved.map((t) => `<button class="sv glass" type="button" data-open="${t.key}"><b>${esc(t.city)}</b><span class="small">${C.dateRange(t.in, t.out)} · ${t.nights} night${t.nights > 1 ? "s" : ""}</span><span class="a">${ICON.clock} Checked ${ago(new Date(t.lastAt).toISOString())} · ${t.summary ? t.summary.lodgings : ""} places</span></button>`).join("")}</div>` : ""}
    </div>`;
    const f = $("#f"), errEl = $("#err"), upd = () => { const a = $("#in").value, b = $("#out").value; $("#nn span").textContent = a && b ? nightsText(a, b) : "Pick your dates"; };
    $("#in").addEventListener("change", () => { const a = $("#in").value, b = $("#out"); if (a && (!b.value || b.value <= a)) { const d = C.pd(a); d.setUTCDate(d.getUTCDate() + 3); b.value = d.toISOString().slice(0, 10); } upd(); });
    $("#out").addEventListener("change", upd);
    $("#gbtn").addEventListener("click", () => { const n = $("#gnote"), open = n.hidden; n.hidden = !open; $("#gbtn").setAttribute("aria-expanded", String(open)); });
    $$("[data-open]").forEach((b) => b.addEventListener("click", () => go(`/r/${b.dataset.open}`)));
    /* ---- city suggestions: the same idea as every travel site, from the free Open-Meteo place search ---- */
    (() => {
      const inp = $("#city"), list = $("#sug"); if (!inp || !list) return;
      const REG = (() => { try { return new Intl.DisplayNames(["en"], { type: "region" }); } catch (e) { return null; } })();
      const plain = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
      let rows = [], act = -1, seq = 0, timer = 0, ctl = null;
      const close = () => { list.hidden = true; inp.setAttribute("aria-expanded", "false"); inp.removeAttribute("aria-activedescendant"); act = -1; };
      const mark = (name, q) => { const n = plain(q).length, ok = n && plain(name).startsWith(plain(q)); return ok ? `<b>${esc(name.slice(0, n))}</b>${esc(name.slice(n))}` : esc(name); };
      const show = (items, q, head) => {
        rows = items; act = -1; inp.removeAttribute("aria-activedescendant");
        list.innerHTML = (head ? `<li class="sh" role="presentation">${head}</li>` : "") + (items.length ? items.map((r, i) => `<li role="option" id="sg${i}" data-i="${i}" aria-selected="false"><span class="si">${r.recent ? ICON.clock : ICON.pin}</span><span class="stx"><span class="sn">${mark(r.name, q)}</span>${r.sub ? `<span class="ss">${esc(r.sub)}</span>` : ""}</span></li>`).join("") : `<li class="se" role="presentation">No city found for “${esc(q)}”. You can still search it as typed.</li>`);
        list.hidden = false; inp.setAttribute("aria-expanded", "true");
        if (!head || items.length) say(items.length ? `${items.length} suggestion${items.length > 1 ? "s" : ""}. Use the arrow keys.` : "No suggestions");
      };
      const recent = () => { const seen = new Set(), out = []; for (const t of tracks().slice().sort((a, b) => (b.lastAt || 0) - (a.lastAt || 0))) { const k = plain(t.city); if (k && !seen.has(k)) { seen.add(k); out.push({ name: t.city, sub: "Searched before", recent: true }); } if (out.length >= 4) break; } return out; };
      const pick = (r) => { inp.value = r.name; clearTimeout(timer); seq++; close(); const nx = $("#in"); if (nx) nx.focus(); };
      const go2 = (i) => { rows.forEach((_, k) => { const el = $("#sg" + k); if (el) el.setAttribute("aria-selected", String(k === i)); }); act = i; const el = $("#sg" + i); if (el) { inp.setAttribute("aria-activedescendant", el.id); el.scrollIntoView({ block: "nearest" }); } };
      async function ask(q) {
        const my = ++seq; if (ctl) ctl.abort(); ctl = new AbortController();
        const one = (lang) => fetch(`https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(q)}&count=8&language=${lang}&format=json`, { signal: ctl.signal }).then((r) => (r.ok ? r.json() : { results: [] })).then((j) => j.results || []);
        try {
          const [en, fr] = await Promise.all([one("en"), one("fr")]); if (my !== seq) return;
          const byId = new Map(); en.forEach((x) => byId.set(x.id, x)); fr.forEach((x) => { if (!byId.has(x.id)) byId.set(x.id, x); });
          let l = [...byId.values()].filter((x) => !x.feature_code || /^PPL/.test(x.feature_code)).sort((a, b) => (b.population || 0) - (a.population || 0)); const big = l.filter((x) => (x.population || 0) >= 3000); l = big.length ? big : l.slice(0, 4);
          const seen = new Set(), out = [];
          for (const x of l) { const k = plain(x.name); if (seen.has(k)) continue; seen.add(k); out.push({ name: x.name, sub: [x.admin1, REG && x.country_code ? REG.of(x.country_code) : x.country].filter(Boolean).join(" · ") }); if (out.length >= 6) break; }
          if (document.activeElement === inp || !list.hidden) show(out, q);
        } catch (e) { if (my === seq && e.name !== "AbortError") close(); }
      }
      inp.addEventListener("input", () => { clearTimeout(timer); const q = inp.value.trim(); if (q.length < 2) { seq++; if (ctl) ctl.abort(); if (!q) { const r = recent(); if (r.length) show(r, "", "Recent searches"); else close(); } else close(); return; } timer = setTimeout(() => ask(q), 180); });
      inp.addEventListener("focus", () => { const q = inp.value.trim(); if (!q) { const r = recent(); if (r.length) show(r, "", "Recent searches"); } else if (q.length >= 2 && !list.hidden) list.hidden = false; });
      inp.addEventListener("keydown", (e) => {
        if (list.hidden) { if (e.key === "ArrowDown" && inp.value.trim().length >= 2) { e.preventDefault(); ask(inp.value.trim()); } return; }
        const n = rows.length;
        if (e.key === "ArrowDown") { e.preventDefault(); if (n) go2((act + 1) % n); }
        else if (e.key === "ArrowUp") { e.preventDefault(); if (n) go2((act - 1 + n) % n); }
        else if (e.key === "Enter") { if (act >= 0 && rows[act]) { e.preventDefault(); pick(rows[act]); } else close(); }
        else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); }
        else if (e.key === "Tab") close();
      });
      list.addEventListener("pointerdown", (e) => e.preventDefault());  /* keep the focus in the field so the tap is not lost to a blur */
      list.addEventListener("click", (e) => { const li = e.target.closest("li[data-i]"); if (li && rows[+li.dataset.i]) pick(rows[+li.dataset.i]); });
      inp.addEventListener("blur", () => setTimeout(close, 120));
      f.addEventListener("submit", close);
    })();
    const fail = (msg, ...ids) => { errEl.innerHTML = `${ICON.warn}<span>${esc(msg)}</span>`; ["fc", "fi", "fo"].forEach((id) => $("#" + id).classList.toggle("bad", ids.includes(id))); };
    f.addEventListener("submit", async (e) => {
      e.preventDefault(); errEl.innerHTML = ""; $$(".field", f).forEach((x) => x.classList.remove("bad"));
      const ct = $("#city").value.trim(), a = $("#in").value, b = $("#out").value;
      if (ct.length < 2) return fail("Type the city you are going to.", "fc");
      if (!a || !b) return fail("Pick a check-in and a check-out date.", !a ? "fi" : "fo");
      if (a < today()) return fail("Check-in is in the past.", "fi");
      if (b <= a) return fail("Check-out must be after check-in.", "fo");
      const btn = $("#go"); btn.disabled = true;
      try { const d = await post("/api/hstart", { city: ct, checkin: a, checkout: b, choices: choicesFrom(settings()) }); await sync(true); go("/w"); toast(d.already ? `${ct} is already being checked` : `Tracking ${ct} · first check started`); }
      catch (err) { btn.disabled = false; fail(err.message, err.status === 429 ? "fc" : ""); }
    });
  }
  const nightsText = (a, b) => { const n = C.nightsBetween(a, b); return n > 0 ? `${n} night${n > 1 ? "s" : ""} · ${C.dayLabel(a)} to ${C.dayLabel(b)}` : "Check-out must be after check-in"; };

  /* ---- the push notice shown inside the page (the phone push comes from the Worker) ---- */
  const noticeEl = document.createElement("div"); noticeEl.className = "notice glass"; noticeEl.id = "notice"; noticeEl.setAttribute("role", "status"); document.body.appendChild(noticeEl);
  function showNotice(title, body, key) {
    noticeEl.innerHTML = `<div class="nh"><span class="ni">${ICON.hotel}</span><b>Stay</b><small>now</small><button class="nx" type="button" aria-label="Dismiss">${ICON.close}</button></div><div class="nt">${esc(title)}</div><div class="nb">${esc(body)}</div>${key ? `<div class="row"><button class="btn sm" type="button" data-open>${ICON.list} Open results</button></div>` : ""}`;
    noticeEl.classList.add("on"); clearTimeout(showNotice.t); showNotice.t = setTimeout(() => noticeEl.classList.remove("on"), 9000);
    $(".nx", noticeEl).addEventListener("click", () => noticeEl.classList.remove("on")); const ob = $("[data-open]", noticeEl); if (ob) ob.addEventListener("click", () => { noticeEl.classList.remove("on"); go(`/r/${key}`); });
  }
  function notify(t, kind) {
    if (!settings().notify || !t) return; const m = matchOf(t);
    const title = kind === "fail" ? `${t.city}: nothing came back` : `${t.city}: new prices are in`, body = kind === "fail" ? (t.lastErr || "None of the sellers answered.") : m.n ? `${m.n} place${m.n === 1 ? "" : "s"} match your choices, cheapest ${eur(m.cheapest)} a night.` : "No place matches your choices yet. Loosen one of them in Settings.";
    showNotice(title, body, kind === "fail" ? "" : t.key); say(`${title}. ${body}`);
  }

  /* ---- keeping in step with the Worker: tracks, their running checks, and what just finished ---- */
  let busy = false, first = true, ready = false, sig0 = "";
  const sigOf = () => JSON.stringify(TR.map((t) => [t.key, t.checking, t.okJob, t.runs, t.stopped, t.ended, t.unseen, t.lastErr, t.nextAt && Math.round(t.nextAt / 60000)]));
  async function sync(force) {
    if (busy) return; busy = true; lastSync = Date.now();
    try {
      const prev = new Map(TR.map((t) => [t.key, t])), d = await apiJson("/api/htracks");
      const wasReady = ready; ready = true; TR = d.tracks; readSettings(d.settings);
      await Promise.all(TR.filter((t) => t.checking && t.job).map(async (t) => { try { const st = await apiJson(`/api/hjob?id=${t.job}`); st.at = Date.now(); runs[t.key] = { job: t.job, st }; } catch {} }));
      Object.keys(runs).forEach((k) => { if (!trackOf(k) || !trackOf(k).checking) delete runs[k]; });
      if (!first) TR.forEach((t) => { const p = prev.get(t.key); if (p && ((p.checking && !t.checking) || p.okJob !== t.okJob)) justFinished(t, p); });
      first = false;
      const s = sigOf(); if (!wasReady) render(); else if (s !== sig0 || force) { sig0 = s; nav(activeOf(parse())); if (parse().parts[0] === "w") watchScreen(); }
    } catch (e) { if (force || first) { first = false; if (!ready) view$.innerHTML = `<div class="screen"><div class="empty glass"><div class="ic">${ICON.warn}</div><h2>Could not reach the server</h2><p>${esc(e.message)}</p><div class="row"><button class="btn" id="retry" type="button">Try again</button></div></div></div>`; const rb = $("#retry"); if (rb) rb.addEventListener("click", () => boot()); } }
    finally { busy = false; }
  }
  const nextDelay = () => (document.hidden ? 60000 : tracks().some((t) => t.checking) || parse().parts[0] === "wait" ? 3000 : 30000);
  let lastSync = 0; setInterval(() => { if (ready && Date.now() - lastSync >= nextDelay()) sync(); }, 1000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden && !first) sync(); });
  function markSeen(key) { const t = trackOf(key); if (t && t.unseen) { t.unseen = false; post(`/api/htracks?id=${key}&op=seen`).catch(() => {}); } }

  /* ================= WAIT ================= */
  const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  const STAGE = { starting: 0, searching: 1, merging: 2 };
  const elapsedOf = (r) => (r ? r.st.elapsed + (Date.now() - r.st.at) / 1000 : 0);
  function wait(key) {
    const t = trackOf(key), r = runs[key];
    if (!t.checking) return go(t.okIds ? `/r/${key}` : "/w");
    const cd = C.dateRange(t.in, t.out), nn = t.nights, srcs = (r && r.st.srcs) || HSRC.map((id) => ({ id, state: "queued" }));
    view$.innerHTML = `<div class="screen">
      <div class="waitHead"><div><h1>Searching ${esc(t.city)}</h1><p class="sub"><b>${cd}</b> · ${nn} night${nn > 1 ? "s" : ""} · 2 adults, 1 room</p></div>
        <div class="clock"><span id="clk">0:00</span><small>about 8 minutes in real time</small></div></div>
      <div class="stages" id="stages"><div class="stage" data-s="0"><i>1</i>Find the city</div><div class="stage" data-s="1"><i>2</i>Ask the sellers</div><div class="stage" data-s="2"><i>3</i>Merge the same place</div></div>
      <div class="bigbar" role="progressbar" aria-label="Search progress" aria-valuemin="0" aria-valuemax="100"><i id="pbar"></i></div>
      <div class="tickets" id="tickets">${srcs.map((s) => { const m = C.SRC[s.id] || { name: s.id }; return `<div class="tk glass queued" data-id="${s.id}">${C.logo(m.logo || m.name)}<b>${esc(m.name)}</b><span class="st"></span>${SCENE}</div>`; }).join("")}</div>
      <div class="waitFoot"><a class="btn ghost sm" href="#/w">Back to Watch</a><span class="demonote" id="wn">Closing this tab does not stop the search: the cloud keeps going and you find the result on the Watch page${settings().notify ? ", and your phone tells you when it is ready if notifications are on" : ""}.</span></div>
    </div>`;
    const upd = () => {
      const rr = runs[key]; if (!rr) return; const st = rr.st, tt = elapsedOf(rr), stage = STAGE[st.stage] ?? 1, doneN = st.srcs.filter((x) => x.state === "ok" || x.state === "bad").length;
      const pct = stage === 0 ? Math.min(8, 2 + tt / 15) : Math.min(97, 10 + doneN / st.srcs.length * 78 + (stage === 2 ? 8 : 0));
      $("#clk").textContent = mmss(tt); $("#pbar").style.width = pct + "%"; $(".bigbar").setAttribute("aria-valuenow", String(Math.round(pct)));
      $$(".stage").forEach((el, i) => { el.classList.toggle("on", i === stage); el.classList.toggle("done", i < stage); const ic = $("i", el); ic.innerHTML = i < stage ? ICON.check : String(i + 1); });
      st.srcs.forEach((s) => { const el = $(`.tk[data-id="${s.id}"]`); if (!el) return; const sp = $(".st", el); let cls, txt;
        if (s.state === "ok") { cls = "ok"; txt = `${ICON.check} ${s.rows} offers · ${Math.round(s.secs || 0)} s`; } else if (s.state === "bad") { cls = "bad"; txt = `${ICON.warn} ${esc(C.failReason(s.error, s.id))}`; }
        else if (s.state === "run") { cls = "run"; txt = "Searching…"; } else { cls = "queued"; txt = stage === 0 ? "Waiting for the city" : "Starting a cloud server"; }
        const sg = cls + txt; if (el.dataset.sig !== sg) { el.dataset.sig = sg; el.className = "tk glass " + cls; sp.innerHTML = txt; } });
    };
    upd(); tick = setInterval(upd, 400);
  }
  const activeOf = (cur) => (cur.parts[0] === "r" ? "results" : cur.parts[0] === "s" ? "shortlist" : cur.parts[0] === "w" ? "watch" : "search");
  /* a check ended: show the right thing for where the user is */
  function justFinished(t, p) {
    const cur = parse(), here = cur.parts[1] === t.key, onWait = cur.parts[0] === "wait" && here, viewing = onWait || (cur.parts[0] === "r" && here), city = t.city, fresh = t.okJob && t.okJob !== p.okJob;
    if (!fresh) {  // nothing new came back
      if (onWait) { clearInterval(tick); tick = null; view$.innerHTML = `<div class="screen"><div class="empty glass"><div class="ic">${ICON.warn}</div><h2>Nothing came back</h2><p>${esc(t.lastErr || "None of the sellers answered.")} Nothing was read, so no price changed. Try again in a few minutes.</p><div class="row"><button class="btn" id="again" type="button">${ICON.refresh} Try again</button><a class="btn ghost" href="#/w">Back to Watch</a></div></div></div>`;
        $("#again").addEventListener("click", async () => { try { await post(`/api/htracks?id=${t.key}&op=now`); await sync(true); go(`/wait/${t.key}`); } catch (e) { toast(e.message); } }); say("Nothing came back"); return; }
      toast("Nothing came back for " + city); notify(t, "fail"); return;
    }
    if (viewing) markSeen(t.key);
    if (onWait) go(`/r/${t.key}`); else if (cur.parts[0] === "r" && here) { delete DATA[t.key]; toast("Fresh prices are in"); render(); }
    else { toast(`Results for ${city} are ready`); if (!viewing) notify(t, "done"); }
  }

  /* ================= RESULTS ================= */
  const DEF = { cat: "all", sort: "price", q: "", pmin: "", pmax: "", rmin: "0", smin: "0", multi: "0", beds: "1", place: "", km: "0", area: "", view: "list", free: "0" };
  function results(key, q0) {
    const meta = DATA[key].meta, nights = meta.nights, L = lastFor(key), tr = trackOf(key);
    const isEarly = false;
    const set = L && L.okIds ? new Set(L.okIds) : allOk(key);
    const V = views(key, set); const p = { ...DEF, ...q0 }; let limit = 24, M = null;
    const FK = ["cat", "pmin", "pmax", "rmin", "smin", "multi", "beds", "q", "km", "area", "free"];
    if (tr && !FK.some((k) => k in q0)) { const c = tr.choices; if (c.types.length < 3) p.cat = c.types.join(","); if (c.maxPrice) p.pmax = String(c.maxPrice); if (+c.minRating) p.rmin = String(c.minRating); }
    markSeen(key); store.set("hotels.last", key);
    const ci = tr.in, co = tr.out;
    const atMs = L && L.at ? L.at : null, when_ = atMs ? new Date(atMs).toISOString() : meta.generated_at, stale = ageH(when_) > 6;
    const okN = set.size, totN = meta.sources.length, shortIds = new Set(shortOf(key));
    const emptyN = meta.sources.filter((s) => !(set.has(s.source) && s.ok) && C.noListing(s.error)).length;  /* answered with nothing for this city */
    const prices = V.map((v) => night(v, key)).sort((a, b) => a - b), lo = Math.floor((prices[0] || 0) / 10) * 10, hi = Math.max(lo + 10, Math.ceil((prices[Math.floor(prices.length * .92)] || 10) / 10) * 10);
    const pmin = () => (p.pmin === "" ? lo : +p.pmin), pmax = () => (p.pmax === "" ? hi : +p.pmax);
    const area = () => { const a = String(p.area || "").split(",").map(Number); return a.length === 4 && a.every(Number.isFinite) ? a : null; };
    const inArea = (v) => { const a = area(); return !a || (v.lat != null && v.lng != null && v.lng >= a[0] && v.lng <= a[2] && v.lat >= a[1] && v.lat <= a[3]); };
    const filt = (ignorePrice) => V.filter((v) => (!CS() || CS().has(v.category)) && (!p.q || v.name.toLowerCase().includes(p.q.toLowerCase())) && (ignorePrice || ((p.pmin === "" || night(v, key) >= +p.pmin) && (p.pmax === "" || +p.pmax >= hi || night(v, key) <= +p.pmax)))
      && (!+p.rmin || (v.rating || 0) >= +p.rmin) && (!+p.smin || (v.stars || 0) >= +p.smin) && (p.multi !== "1" || v.n >= 2) && (p.beds === "1" || v.best_basis !== "bed") && (!+p.km || (centreKm(v) != null && centreKm(v) <= +p.km)) && inArea(v));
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
        <div class="row"><button class="btn ghost sm" id="refresh" type="button">${ICON.refresh} Refresh prices</button><button class="btn ghost sm" id="watchBtn" type="button" aria-pressed="${!(tr && tr.stopped)}">${ICON.bell} ${tr && tr.stopped ? "Resume checking" : "On Watch"}</button></div></div>
      <div class="rmeta"><button class="pill ${okN + emptyN < totN ? "warn" : "ok"}" id="srcBtn" type="button">${okN + emptyN < totN ? ICON.warn : ICON.check} ${okN + emptyN} of ${totN} sellers answered${emptyN ? ` · ${emptyN} had nothing here` : ""}</button>
        <span class="pill ${stale ? "warn" : ""}">${ICON.clock} Prices as of ${when(when_)} · ${ago(when_)}</span><span class="pill">${V.length} places merged from ${meta.counts.rows} offers</span></div>
      ${isEarly ? `<div class="early glass">${ICON.warn}<div><b>Early results.</b> Only ${okN} of ${totN} sellers have answered so far, so prices may drop and more places will appear.</div><button class="btn sm" id="back2wait" type="button">Back to the wait</button></div>` : ""}
      ${stale && !isEarly ? `<div class="early glass">${ICON.clock}<div><b>These prices are ${ago(when_).replace(" ago", "")} old.</b> Hotel prices move. Refresh before you book.</div><button class="btn sm" id="refresh2" type="button">${ICON.refresh} Refresh</button></div>` : ""}
      <div class="controls"><div class="seg glass multi" id="seg" role="group" aria-label="Type"></div>
        <label class="search glass"><span class="sr">Search a place</span>${ICON.search}<input id="q" type="search" placeholder="Search a place" autocomplete="off" value="${esc(p.q)}"></label>
        <button class="fbtn glass" id="fbtn" type="button" aria-haspopup="dialog">${ICON.filter} Filters <span class="badge" id="fcount" hidden></span></button>
        <div class="seg glass" id="vw" role="group" aria-label="View"></div>
        <label class="selpill glass sortBox"><span class="sr">Sort by</span><select id="sort">${Object.keys(SORTS).map((k) => `<option value="${k}">${k === "price" ? "Cheapest first" : k === "priceDesc" ? "Most expensive first" : k === "rating" ? "Best rated" : k === "reviews" ? "Most reviewed" : k === "sources" ? "Most compared" : "Closest to the centre"}</option>`).join("")}</select>${ICON.chevron}</label></div>
      <div class="chipsRow" id="chips"></div>
      <div class="count" id="count"></div>
      <div class="grid" id="grid"></div><div class="more" id="more"></div>
      <div class="mapbox glass" id="mapbox" hidden><div class="mapw"><div class="mapc" id="mapc" tabindex="0" role="application" aria-label="Map of the places. Drag to move, hold Ctrl and scroll to zoom, or use the plus and minus keys. The list beside it has the same places."><div class="gl" id="gl"></div><div class="tiles" id="tiles"></div><div class="pins" id="pins"></div></div>
        <div class="mctl"><button id="mzi" type="button" aria-label="Zoom in">${ICON.plus}</button><button id="mzo" type="button" aria-label="Zoom out">${ICON.minus}</button><button id="mhome" type="button" aria-label="Show all places">${ICON.home}</button></div><form class="mgo glass" id="mgo" role="search"><label class="sr" for="mgoq">Go to a district</label>${ICON.search}<input id="mgoq" type="search" placeholder="Go to a district or street" autocomplete="off" enterkeyhint="go"></form>
          <div class="mstyle seg glass" id="mstyle" role="group" aria-label="Map style" hidden></div><span class="mfocus glass" id="mfocus" hidden></span><button class="btn sm marea" id="marea" type="button" hidden>${ICON.map} Search this area</button>
          <span class="mattr" id="mattr">Map: Esri, HERE, Garmin, © OpenStreetMap contributors</span><span class="mhint">Ctrl + scroll to zoom</span></div>
        <div class="mlist" id="mlist" aria-label="Places in view"></div></div><p class="hint" id="mnote" hidden style="margin:12px 2px 0"></p>
      <p class="hint" style="margin:30px 2px 0;max-width:62ch">No photos, address or cancellation terms yet: the sellers' search lists do not carry them, so open the seller to check before you book.</p></div>`;

    const cardHTML = (v, i) => { const S = v._s.filter((o) => !o.high), shown = S.slice(0, 3), on = shortIds.has(v.id), dk = centreKm(v);
      return `<article class="card glass" style="--i:${Math.min(i, 14)}" data-id="${v.id}"><button class="open" type="button" aria-label="Open ${esc(v.name)}, ${eur(night(v, key))} ${unit(v)}"></button>
        ${photo(v, "ph")}<div class="cbody"><div class="top"><span class="mark" style="--c:var(--${v.category})">${ICON[v.category]}${C.LABEL[v.category]}</span><span class="rt"><span class="rate">${v.rating ? ICON.star + v.rating.toFixed(1) : ""}${v.reviews ? `<small>${v.reviews.toLocaleString()}</small>` : ""}</span>
          <button class="heart" type="button" aria-pressed="${on}" aria-label="${on ? "Remove from" : "Add to"} shortlist: ${esc(v.name)}">${ICON.heart}</button></span></div>
        <h3>${esc(v.name)}</h3><div class="meta">${v.stars ? `<span class="st">${"★".repeat(v.stars)}</span>` : ""}<span>${basisNote(v)}</span>${dk != null ? `<span>${dk < 10 ? dk.toFixed(1) : Math.round(dk)} km from centre</span>` : ""}</div>
        <div class="priceRow"><div><div class="price">${eur(night(v, key))}<small>${unit(v)}</small></div><div class="total">${eur(v.best.price_total)} for the stay · ${nights} nights</div></div><div class="cnt2"><b>${v.n}</b>${v.n > 1 ? "sellers compared" : "seller, not cross-checked"}</div></div>
        <div class="chips" title="Price for the whole stay at each seller">${shown.map((o, k) => `<span class="chip ${k === 0 ? "first" : ""}">${C.logo(o.seller)}<b>${esc(o.seller)}</b> ${eur(o.price_total)}</span>`).join("")}${S.length > 3 ? `<span class="chip more">+${S.length - 3} more</span>` : ""}</div></div></article>`; };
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
      if (+p.rmin) add(`Rating ${p.rmin}+`, () => p.rmin = "0"); if (+p.smin) add(`${p.smin}+ stars`, () => p.smin = "0"); if (p.multi === "1") add("2+ sellers", () => p.multi = "0"); if (p.beds !== "1") add("No dorm beds", () => p.beds = "1"); if (+p.km) add(`Within ${p.km} km of the centre`, () => p.km = "0"); if (area()) add("This map area", () => p.area = "");
      $("#chips").innerHTML = chips.map(([t], i) => `<span class="fchip">${esc(t)}<button type="button" data-ci="${i}" aria-label="Remove filter ${esc(t)}">${ICON.close}</button></span>`).join("") + (chips.length > 1 ? '<button class="linkbtn" id="clrAll" type="button">Clear all</button>' : "");
      $$("[data-ci]").forEach((b) => b.addEventListener("click", () => { chips[+b.dataset.ci][1](); limit = 24; sync(); paint(); })); const ca = $("#clrAll"); if (ca) ca.addEventListener("click", () => { Object.assign(p, DEF, { cat: p.cat, view: p.view }); p.q = ""; $("#q").value = ""; limit = 24; sync(); paint(); });
      const fc = $("#fcount"), n = chips.filter((c) => !/^(Search|This map area)/.test(c[0])).length; fc.hidden = !n; fc.textContent = n; applyView(l); return l.length;
    };
    typeBar();
    { const so = $("#sort"); so.value = by[p.sort] ? p.sort : "price"; so.addEventListener("change", () => { p.sort = so.value; limit = 24; sync(); paint(); }); }
    segment($("#vw"), [["list", "List", ICON.list], ["map", "Map", ICON.map]], p.view === "map" ? "map" : "list", (v) => { p.view = v; sync(); applyView(); });
    $("#q").addEventListener("input", (e) => { p.q = e.target.value; limit = 24; sync(); paint(); });
    $("#srcBtn").addEventListener("click", () => sourcesModal(key, set));
    $("#refresh").addEventListener("click", () => refreshModal(key, ci, co)); const r2 = $("#refresh2"); if (r2) r2.addEventListener("click", () => refreshModal(key, ci, co));
    $("#watchBtn").addEventListener("click", () => watchBtnClick(key));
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
    const U0 = (x, y) => [Math.atan(Math.sinh(Math.PI * (1 - 2 * y / 256))) * 180 / Math.PI, x / 256 * 360 - 180];
    const W0 = (lat, lon) => { const sn = Math.sin(lat * Math.PI / 180); return [(lon + 180) / 360 * 256, (0.5 - Math.log((1 + sn) / (1 - sn)) / (4 * Math.PI)) * 256]; };
    const ctrW = meta.place && meta.place.lat != null ? W0(meta.place.lat, meta.place.lon) : null;
    function applyView(l) {
      const map = p.view === "map"; $("#grid").hidden = map; $("#more").hidden = map; $("#mapbox").hidden = !map; $("#mnote").hidden = !map;
      if (map) mapPaint(l || sort(filt(false)));
    }
    function mapPaint(l) {
      const pts = l.filter((v) => v.lat != null && v.lng != null).map((v) => { const [x, y] = W0(v.lat, v.lng); return { v, x, y, n: night(v, key) }; }), miss = l.length - pts.length;
      $("#mnote").textContent = !l.length ? "No place matches the filters, so the map is empty." : miss ? `${miss} of ${l.length} places have no coordinates from their sellers, so they are only in the list.` : `All ${l.length} places are on the map. Prices are per night, as in the list.`;
      if (!M) M = mapInit(); M.pts = pts; M.sorted = pts.slice().sort((a, b) => (by[p.sort] || by.price)(a.v, b.v)); M.W = M.el.clientWidth; M.H = M.el.clientHeight;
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
    function zoomAt(sx, sy, dz) { touchMap(); const z1 = Math.max(2, Math.min(18, M.z + dz)), wx = M.cx + (sx - M.W / 2) / 2 ** M.z, wy = M.cy + (sy - M.H / 2) / 2 ** M.z; M.z = z1; M.cx = wx - (sx - M.W / 2) / 2 ** z1; M.cy = wy - (sy - M.H / 2) / 2 ** z1; mapDraw(); }
    function drawNow() {
      const S = M; if (!S || !S.W || !S.H) return; const sc = 2 ** S.z, Zt = Math.max(1, Math.min(16, Math.round(S.z))), k = 2 ** (S.z - Zt), ts = 256 * k, tw = 256 / 2 ** Zt, n = 2 ** Zt;
      const left = S.cx - S.W / 2 / sc, right = S.cx + S.W / 2 / sc, top = S.cy - S.H / 2 / sc, bot = S.cy + S.H / 2 / sc;
      const i0 = Math.floor(left / tw), i1 = Math.floor(right / tw), j0 = Math.max(0, Math.floor(top / tw)), j1 = Math.min(n - 1, Math.floor(bot / tw)), need = new Set(), host = $("#tiles");
      if (S.useGL) glSync(S); else for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) { const ii = ((i % n) + n) % n, kk = `${Zt}/${i}/${j}`; need.add(kk); let im = S.tiles.get(kk);
        if (!im) { im = document.createElement("div"); im.className = "tl"; im.style.zIndex = Zt * 2; const url = (l) => `https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_${l}/MapServer/tile/${Zt}/${j}/${ii}`;
          [["Base", 0], ["Reference", 1]].forEach(([l, up]) => { const g = new Image(); g.alt = ""; g.draggable = false; g.decoding = "async"; g.src = url(l); g.onerror = () => { g.style.visibility = "hidden"; }; if (up) g.style.opacity = ".9"; im.appendChild(g); });
          host.appendChild(im); S.tiles.set(kk, im); }
        im.style.transform = `translate(${(i * ts - S.cx * sc + S.W / 2).toFixed(1)}px,${(j * ts - S.cy * sc + S.H / 2).toFixed(1)}px) scale(${k})`; }
      S.need = need; clearTimeout(S.pr); S.pr = setTimeout(() => { S.tiles.forEach((im, kk) => { if (!S.need.has(kk)) { im.remove(); S.tiles.delete(kk); } }); }, 700);
      const vis = []; S.sorted.forEach((q) => { const sx = (q.x - S.cx) * sc + S.W / 2, sy = (q.y - S.cy) * sc + S.H / 2; if (sx > -30 && sx < S.W + 30 && sy > -30 && sy < S.H + 30) vis.push({ q, sx, sy }); });
      /* no clusters: the first places in the current sort order get a price pill, and a pill never covers another; the rest are small dots you can still tap */
      S.cl = []; const taken = []; let html = "", dots = "", pills = "";
      const hit = (r) => taken.some((t) => r[0] < t[2] && r[2] > t[0] && r[1] < t[3] && r[3] > t[1]);
      if (ctrW) { const x = (ctrW[0] - S.cx) * sc + S.W / 2, y = (ctrW[1] - S.cy) * sc + S.H / 2, w = 44 + meta.city.length * 7.2; if (x > -w && x < S.W + w && y > -20 && y < S.H + 20) { taken.push([x - w / 2, y - 18, x + w / 2, y + 18]);
        html += `<span class="mk ctr" style="left:${x.toFixed(1)}px;top:${y.toFixed(1)}px" aria-hidden="true"><svg viewBox="0 0 24 24" width="14" height="14"><path fill="currentColor" d="M12 2a7 7 0 0 0-7 7c0 5 7 13 7 13s7-8 7-13a7 7 0 0 0-7-7zm0 9.5A2.5 2.5 0 1 1 12 6.500a2.500 2.500 0 0 1 0 5z"/></svg>${esc(meta.city)}</span>`; } }
      if (S.focus) { const f = S.focus; let x0 = (f.x0 - S.cx) * sc + S.W / 2, y0 = (f.y0 - S.cy) * sc + S.H / 2, x1 = (f.x1 - S.cx) * sc + S.W / 2, y1 = (f.y1 - S.cy) * sc + S.H / 2; const mx = (x0 + x1) / 2, my = (y0 + y1) / 2; if (x1 - x0 < 46) { x0 = mx - 23; x1 = mx + 23; } if (y1 - y0 < 46) { y0 = my - 23; y1 = my + 23; }
        html += `<span class="mfr" style="left:${x0.toFixed(1)}px;top:${y0.toFixed(1)}px;width:${(x1 - x0).toFixed(1)}px;height:${(y1 - y0).toFixed(1)}px" aria-hidden="true"><i>${esc(f.name)}</i></span>`; }
      const seen = new Set();
      vis.forEach((a) => { const v = a.q.v, t = eur(a.q.n), w = 34 + t.length * 7.4, r = [a.sx - w / 2 - 3, a.sy - 18, a.sx + w / 2 + 3, a.sy + 18];
        if (!hit(r)) { taken.push(r); pills += `<button class="mk pr" type="button" tabindex="-1" style="left:${a.sx.toFixed(1)}px;top:${a.sy.toFixed(1)}px;--c:var(--${v.category})" data-id="${v.id}" aria-label="${esc(v.name)}, ${eur(a.q.n)} a night"><i class="td"></i>${t}</button>`; }
        else { const ck = Math.round(a.sx / 11) + "," + Math.round(a.sy / 9); if (!seen.has(ck) && seen.size < 500) { seen.add(ck); dots += `<button class="mk dt" type="button" tabindex="-1" style="left:${a.sx.toFixed(1)}px;top:${a.sy.toFixed(1)}px" data-id="${v.id}" aria-label="${esc(v.name)}, ${t} a night"></button>`; } } });
      html += dots + pills;
      if (S.html !== html) { S.html = html; $("#pins").innerHTML = html; }
      clearTimeout(S.lt); S.lt = setTimeout(mapList, 140);
    }
    function glClean(g) { try { (g.getStyle().layers || []).forEach((l) => { if (l.type === "symbol" && l.layout && l.layout["icon-image"] && g.getLayoutProperty(l.id, "visibility") !== "none") g.setLayoutProperty(l.id, "visibility", "none"); }); } catch {} }
    function glSync(S) { const g = S.gl; if (!g) return; const ll = U0(S.cx, S.cy); g.jumpTo({ center: [ll[1], ll[0]], zoom: S.z - 1 }); if (g.redraw) g.redraw(); }
    function glStart(S) {
      const sk = store.get("hotels.mapstyle", "streets"); S.styleKey = MSTY[sk] ? sk : "streets";
      glLoad().then((ml) => { if (!S.el.isConnected) return; if (glLive) { try { glLive.remove(); } catch {} glLive = null; }
        let g; try { g = new ml.Map({ container: $("#gl"), style: MSTY[S.styleKey], center: [0, 0], zoom: 1, interactive: false, attributionControl: false, fadeDuration: 0, pixelRatio: Math.min(2, window.devicePixelRatio || 1), maxPitch: 0, renderWorldCopies: false }); } catch { return; }
        glLive = g; let up = false;
        g.on("styledata", () => glClean(g)); g.on("load", () => { up = true; glClean(g); S.gl = g; S.useGL = true; $("#tiles").hidden = true; $("#mstyle").hidden = false; S.el.classList.toggle("lt", S.styleKey === "streets"); S.el.parentElement.classList.toggle("lt", S.styleKey === "streets"); $("#mattr").innerHTML = MATTR; drawNow(); });
        g.on("error", () => { if (!up) { try { g.remove(); } catch {} if (glLive === g) glLive = null; } }); }).catch(() => {});
    }
    async function geocode(q) {
      const pts = V.filter((v) => v.lat != null && v.lng != null); let vb = "";
      if (pts.length) { const la = pts.map((v) => v.lat), lo = pts.map((v) => v.lng), px = .05; vb = [Math.min(...lo) - px, Math.max(...la) + px, Math.max(...lo) + px, Math.min(...la) - px].join(","); }
      const base = "https://nominatim.openstreetmap.org/search?format=jsonv2&limit=1&accept-language=en&q=";
      for (const url of [vb && `${base}${encodeURIComponent(q)}&viewbox=${vb}&bounded=1`, `${base}${encodeURIComponent(q + ", " + meta.city)}`].filter(Boolean)) { try { const r = await fetch(url); if (!r.ok) continue; const j = await r.json(); if (j && j[0]) return j[0]; } catch {} }
      return null;
    }
    async function goDistrict(S, q) {
      const r = await geocode(q); if (!r) { toast(`Could not find "${q}" near ${meta.city}`); return; }
      const bb = (r.boundingbox || []).map(Number), ok = bb.length === 4 && bb.every(Number.isFinite), a = ok ? W0(bb[1], bb[2]) : W0(+r.lat, +r.lon), b = ok ? W0(bb[0], bb[3]) : a, nm = String(r.name || r.display_name || q).split(",")[0];
      const bw = Math.max(b[0] - a[0], 1e-7), bh = Math.max(b[1] - a[1], 1e-7), pad = 64, z = Math.max(12, Math.min(16.5, Math.log2(Math.min((S.W - pad * 2) / bw, (S.H - pad * 2) / bh))));
      S.focus = { name: nm, x0: a[0], y0: a[1], x1: b[0], y1: b[1] }; const fc = $("#mfocus"); fc.hidden = false; fc.innerHTML = `<b>${esc(nm)}</b><button type="button" aria-label="Clear ${esc(nm)}">${ICON.close}</button>`;
      fc.querySelector("button").onclick = () => { S.focus = null; fc.hidden = true; mapDraw(); }; mapGo((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, z, true); touchMap();
    }
    const touchMap = () => { const b = $("#marea"); if (b && M) b.hidden = false; };
    function mapList() {
      if (!M || !M.el.isConnected) return; const S = M, sc = 2 ** S.z, inV = S.pts.filter((q) => { const sx = (q.x - S.cx) * sc + S.W / 2, sy = (q.y - S.cy) * sc + S.H / 2; return sx >= 0 && sx <= S.W && sy >= 0 && sy <= S.H; });
      const ord = sort(inV.map((q) => q.v)), show = ord.slice(0, 40);
      $("#mlist").innerHTML = `<h3>${inV.length} place${inV.length === 1 ? "" : "s"} in view</h3>` + (show.length ? show.map((v) => `<button class="mrow" type="button" data-id="${v.id}">${thumb(v) || C.logo(v._s[0] ? v._s[0].seller : "")}<span class="mn">${esc(v.name)}<small>${C.LABEL[v.category]}${v.rating ? " · " + v.rating.toFixed(1) + " ★" : ""}</small></span><b>${eur(night(v, key))}</b></button>`).join("") : `<p class="small">Nothing in this part of the map. Zoom out, or press the home button to see every place.</p>`) + (inV.length > 40 ? '<p class="small">Showing the first 40. Zoom in to see the rest.</p>' : "");
    }
    function mapInit() {
      const el = $("#mapc"), S = { el, cx: 128, cy: 128, z: 2, W: el.clientWidth, H: el.clientHeight, pts: [], sorted: [], tiles: new Map(), cl: [], fitted: false, dirty: false, hinted: false, need: new Set(), tw: 0, mo: 0 };
      new ResizeObserver(() => { S.W = el.clientWidth; S.H = el.clientHeight; if (S.gl) S.gl.resize(); if (S.W && S.H) { if (!S.fitted && S.pts.length) { M = S; mapFit(false); } mapDraw(); } }).observe(el);
      const pos = (e) => { const r = el.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }, ptrs = new Map(); let drag = null, pinch = null;
      el.addEventListener("pointerdown", (e) => { cancelAnimationFrame(S.tw); cancelAnimationFrame(S.mo); ptrs.set(e.pointerId, pos(e));
        if (ptrs.size === 1) drag = { id: e.pointerId, x0: e.clientX, y0: e.clientY, moved: false, hist: [] }; else if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; pinch = { d: Math.hypot(a[0] - b[0], a[1] - b[1]) || 1, z: S.z }; drag = null; } });
      el.addEventListener("pointermove", (e) => { if (!ptrs.has(e.pointerId)) return; const ps = pos(e), prev = ptrs.get(e.pointerId); ptrs.set(e.pointerId, ps);
        if (pinch && ptrs.size >= 2) { const [a, b] = [...ptrs.values()]; zoomAt((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, pinch.z + Math.log2(Math.hypot(a[0] - b[0], a[1] - b[1]) / pinch.d) - S.z); return; }
        if (!drag || e.pointerId !== drag.id) return; if (!drag.moved && Math.hypot(e.clientX - drag.x0, e.clientY - drag.y0) < 5) return;
        if (!drag.moved) { drag.moved = true; touchMap(); try { el.setPointerCapture(e.pointerId); } catch {} el.classList.add("drag"); }
        const dx = ps[0] - prev[0], dy = ps[1] - prev[1], now = performance.now(); S.cx -= dx / 2 ** S.z; S.cy -= dy / 2 ** S.z; drag.hist.push([now, dx, dy]); while (drag.hist.length && now - drag.hist[0][0] > 90) drag.hist.shift(); mapDraw(); });
      const up = (e) => { ptrs.delete(e.pointerId); if (ptrs.size < 2) pinch = null;
        if (drag && e.pointerId === drag.id) { const d = drag; drag = null; el.classList.remove("drag");
          if (d.moved && !reduce.matches && d.hist.length > 1) { const t = Math.max(16, performance.now() - d.hist[0][0]); let vx = d.hist.reduce((a, h) => a + h[1], 0) / t, vy = d.hist.reduce((a, h) => a + h[2], 0) / t, last = performance.now();
            const f = (now) => { const dt = Math.min(40, now - last); last = now; S.cx -= vx * dt / 2 ** S.z; S.cy -= vy * dt / 2 ** S.z; const dm = Math.pow(.94, dt / 16); vx *= dm; vy *= dm; drawNow(); if (Math.hypot(vx, vy) > .03) S.mo = requestAnimationFrame(f); }; S.mo = requestAnimationFrame(f); } } };
      el.addEventListener("pointerup", up); el.addEventListener("pointercancel", up);
      el.addEventListener("wheel", (e) => { if (!(e.ctrlKey || e.metaKey)) { if (!S.hinted) { S.hinted = true; toast("Hold Ctrl and scroll to zoom the map"); } return; } e.preventDefault(); const [sx, sy] = pos(e); zoomAt(sx, sy, -e.deltaY * .012); }, { passive: false });
      el.addEventListener("dblclick", (e) => { if (e.target.closest(".mk")) return; touchMap(); const [sx, sy] = pos(e); mapGo(S.cx + (sx - S.W / 2) / 2 ** S.z, S.cy + (sy - S.H / 2) / 2 ** S.z, S.z + 1, true); });
      el.addEventListener("keydown", (e) => { const st = 80 / 2 ** S.z; if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "+", "=", "-"].includes(e.key)) touchMap(); if (e.key === "ArrowLeft") S.cx -= st; else if (e.key === "ArrowRight") S.cx += st; else if (e.key === "ArrowUp") S.cy -= st; else if (e.key === "ArrowDown") S.cy += st;
        else if (e.key === "+" || e.key === "=") return void (mapGo(S.cx, S.cy, S.z + 1, true), e.preventDefault()); else if (e.key === "-") return void (mapGo(S.cx, S.cy, S.z - 1, true), e.preventDefault()); else if (e.key === "0" || e.key === "Home") return void (mapFit(true), e.preventDefault()); else return; e.preventDefault(); mapDraw(); });
      $("#mzi").addEventListener("click", () => { touchMap(); mapGo(S.cx, S.cy, S.z + 1, true); }); $("#mzo").addEventListener("click", () => { touchMap(); mapGo(S.cx, S.cy, S.z - 1, true); }); $("#mhome").addEventListener("click", () => { $("#marea").hidden = true; mapFit(true); });
      $("#pins").addEventListener("click", (e) => { const b = e.target.closest(".mk"); if (!b) return;
        if (b.dataset.id) { const v = V.find((x) => x.id === b.dataset.id); if (v) { p.place = v.id; sync(); openSheet(v, b, false); } }
      });
      $("#mlist").addEventListener("click", (e) => { const b = e.target.closest(".mrow"); if (!b) return; const v = V.find((x) => x.id === b.dataset.id); if (v) { p.place = v.id; sync(); openSheet(v, b, e.detail === 0); } });
      $("#mgo").addEventListener("submit", (e) => { e.preventDefault(); const q = $("#mgoq").value.trim(); if (q) goDistrict(S, q); });
      $("#marea").addEventListener("click", () => { const sc = 2 ** S.z, a = U0(S.cx - S.W / 2 / sc, S.cy - S.H / 2 / sc), b = U0(S.cx + S.W / 2 / sc, S.cy + S.H / 2 / sc);
        p.area = [a[1], b[0], b[1], a[0]].map((x) => x.toFixed(4)).join(","); limit = 24; $("#marea").hidden = true; sync(); paint(); });
      segment($("#mstyle"), [["streets", "Streets"], ["dark", "Dark"]], store.get("hotels.mapstyle", "streets") === "dark" ? "dark" : "streets", (v) => { S.styleKey = v; store.set("hotels.mapstyle", v); S.el.classList.toggle("lt", v === "streets"); S.el.parentElement.classList.toggle("lt", v === "streets"); if (S.gl) S.gl.setStyle(MSTY[v]); });
      glStart(S);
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
      if (!sheet.classList.contains("on")) return; const card = openCard && openCard.isConnected !== undefined ? openCard : null; openCard = null; p.place = ""; scrim.classList.remove("on"); sheet.classList.remove("in"); sheet.classList.add("closing");
      const dur = kb || instant || reduce.matches ? 0 : 400, to = card && card.isConnected ? clipFor(card) : "inset(40% 20% 40% 20% round 28px)"; if (anim) anim.cancel();
      /* the panel shrinks onto its card (ease in and out: no long slow tail), the card comes back underneath it, then the bare glass fades away: nothing pops */
      anim = sheet.animate([{ clipPath: "inset(0px 0px 0px 0px round 30px)", opacity: 1 }, { clipPath: to, opacity: 1, offset: .74 }, { clipPath: to, opacity: 0 }], { duration: dur, easing: "cubic-bezier(.5,0,.2,1)", fill: "both" });
      if (dur && card) setTimeout(() => card.classList.remove("lifted"), dur * .5);
      const done = () => { sheet.classList.remove("on", "closing"); lock(false); $$(".card.lifted").forEach((c) => c.classList.remove("lifted")); anim && anim.cancel(); if (!instant) sync(); if (retFocus && retFocus.isConnected && !instant) retFocus.focus({ preventScroll: true }); };
      dur ? (anim.onfinish = done) : done();
    };
    /* the cancellation line: only sellers that say "free cancellation" are named; silence from the others means unknown, never "not free" */
    function cancelText(v) {
      const names = [...new Set(v._s.filter((o) => !o.high && o.free_cancel).map((o) => o.seller))];
      return names.length ? `Free at ${esc(names.join(", "))}` : "Not shown by the sellers: check before you book";
    }
    /* address from the map pin, one lookup when a place is opened (OpenStreetMap reverse lookup, remembered for the session); Airbnb pins are moved a little on purpose, so say "near" */
    const ADDR = new Map();
    function addrLine(j, near) {
      const a = (j && j.address) || {}, st = a.road || a.pedestrian || a.footway || a.path, numFirst = ["fr", "gb", "ie", "us", "ca", "au", "nz"].includes(a.country_code), road = (numFirst ? [a.house_number, st] : [st, a.house_number]).filter(Boolean).join(" "), area = a.suburb || a.neighbourhood || a.quarter || a.city_district || "", town = a.city || a.town || a.village || a.municipality || "";
      const line = [road, area && area !== town ? area : "", [a.postcode, town].filter(Boolean).join(" ")].filter(Boolean).join(", ");
      return line ? (near ? "Near " : "") + line : "";
    }
    async function addressFor(v) {
      const box = $("#addr"); if (!box || v.lat == null || v.lng == null) return;
      const near = v.category === "apartment", k = v.id; let line = ADDR.get(k);
      if (line === undefined) {
        try { const r = await fetch(`https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=18&addressdetails=1&accept-language=en&lat=${v.lat}&lon=${v.lng}`); line = r.ok ? addrLine(await r.json(), near) : ""; } catch (e) { line = ""; }
        ADDR.set(k, line);
      }
      const now = $("#addr"), t = $("#stitle"); if (now && t && t.title === v.name) now.textContent = line ? line + " (from the map pin)" : "Not found for this pin: open a seller to see it";
    }
    function fill(v) {
      const S = v._s, max = Math.max(...S.filter((o) => !o.high).map((o) => o.price_total)), on = shortIds.has(v.id), per = night(v, key), ratio = S.filter((o) => !o.high).length > 1 ? (max / S.filter((o) => !o.high)[0].price_total) : 1;
      $("#shead").innerHTML = `${gallery(v)}<div class="top"><span class="mark" style="--c:var(--${v.category})">${ICON[v.category]}${C.LABEL[v.category]}</span><span class="rate">${v.rating ? ICON.star + v.rating.toFixed(1) : ""}${v.reviews ? `<small>${v.reviews.toLocaleString()} reviews</small>` : ""}</span></div>
        <h2 id="stitle" class="${v.name.length > 52 ? "long" : ""}" title="${esc(v.name)}">${esc(v.name)}</h2><div class="meta">${v.stars ? `<span class="st">${"★".repeat(v.stars)}</span>` : ""}<span>${esc(meta.city)} · ${C.dateRange(ci, co)}</span></div>`;
      $("#hbar").innerHTML = `<div class="hbtns"><button class="heart" type="button" aria-pressed="${on}" aria-label="${on ? "Remove from shortlist" : "Add to shortlist"}">${ICON.heart}</button><button class="x" type="button" aria-label="Close">${ICON.close}</button></div>`;
      $("#sbody").innerHTML = `<div class="best"><div><div class="lbl">Best price</div><div class="price"><span class="cnt" data-to="${per}"></span><small>${unit(v)}</small></div><div class="total">${eur(v.best.price_total)} total · ${basisNote(v)}</div></div>
          <a class="btn" target="_blank" rel="noopener" href="${esc(S[0].link || "#")}">Open on ${esc(S[0].open)} ${ICON.link}</a></div>
        <div class="facts"><div><b>${v.n}</b>seller${v.n > 1 ? "s" : ""} compared</div><div><b>${ratio > 1 ? "×" + ratio.toFixed(1) : "–"}</b>${ratio > 1 ? "dearest vs cheapest" : "only one price"}</div><div><b>${when(when_).split(", ")[1]}</b>prices as of</div></div>
        <div class="info"><div><span>Address</span><b id="addr" aria-live="polite">${v.lat != null && v.lng != null ? "Looking it up…" : "Not known: open a seller to see it"}</b></div><div><span>Cancellation</span><b>${cancelText(v)}</b></div></div>
        <div class="sec"><span>Compared across ${S.length} seller${S.length > 1 ? "s" : ""}</span><span>${nights} nights</span></div>
        <div class="offers">${S.map((o, i) => `<a class="offer ${i === 0 ? "top" : ""} ${o.high ? "hi" : ""}" target="_blank" rel="noopener" href="${esc(o.link || "#")}" style="--k:${i};--w:${o.high ? 100 : Math.max(12, o.price_total / max * 100)}%"><span class="bar2"></span><span class="nm">${C.logo(o.seller)}<span>${esc(o.seller)}${o.high ? "<small>looks wrong, not counted</small>" : (o.viaNote || o.free_cancel) ? `<small>${esc([o.viaNote, o.free_cancel ? "Free cancellation" : ""].filter(Boolean).join(" · "))}</small>` : ""}</span></span><span class="pr">${eur(o.price_total)}</span><span class="df">${i === 0 ? "cheapest" : "+" + eur(o.diff)}</span></a>`).join("")}</div>
        <p class="foot">Whole-stay prices, taxes included where the seller says so. ${v.best_basis === "bed" ? "Dorm beds are per person. " : ""}A price far above the others is shown but never used as the best price. Photos come from the sellers' own pages. The address is worked out from the place's map pin, and the cancellation line only lists sellers that say so: the room's own terms are on the seller's page, so check them before you book.</p>`;
      addressFor(v);
      $("#sbody").scrollTop = 0; $(".hbtns .x", sheet).addEventListener("click", () => closeSheet(false));
      $(".hbtns .heart", sheet).addEventListener("click", () => { toggleShort(key, v.id); });
    }
    if (q0.place) { const v = V.find((x) => x.id === q0.place); if (v) { p.place = v.id; requestAnimationFrame(() => openSheet(v, null, true)); } }
  }

  /* ---------- the sources sheet ---------- */
  function sourcesModal(key, set) {
    const meta = DATA[key].meta, row = (s) => { const m = C.SRC[s.source] || { name: s.source }, ok = set.has(s.source) && s.ok, running = !s.ok && false;
      const none = !ok && C.noListing(s.error);
      return `<div class="srow ${ok ? "ok" : none ? "none" : "bad"}">${C.logo(m.logo || m.name)}<div><b>${esc(m.name)}</b><small>${ok ? (m.sub ? esc(m.sub) + " · " : "") + `read in ${Math.round(s.secs || 0)} s` : none ? "Answered: it has nothing listed for this city, so nothing is missing from this list." : esc(C.failReason(s.error, s.source)) + ". Its places and prices are missing from this list."}</small></div><span class="r">${ok ? `${s.rows} offers` : none ? "Nothing listed" : "No answer"}</span></div>`; };
    openModal(`<p class="small" style="margin:0">Every seller is read from a cloud server at the same time. A seller that does not answer is never retried against a block or a robot check.</p>
      <div class="group"><b>Used in this search · ${meta.sources.length}</b>${meta.sources.map(row).join("")}</div>
      <div class="group"><b>Not used in the cloud</b>${C.NOT_CLOUD.map((s) => `<div class="srow off">${C.logo(s.name)}<div><b>${esc(s.name)}</b><small>${esc(s.why)}</small></div><span class="r">${esc(s.tag)}</span></div>`).join("")}</div>`, { title: "Sellers in this search" });
  }
  function refreshModal(key, a, b) {
    openModal(`<p style="margin:0;color:var(--text2)">Run the search again for ${esc(DATA[key].meta.city)}, ${C.dateRange(a, b)}? Fresh prices replace the ones you see now once the sellers have answered.</p>
      <div class="group"><div class="srow off">${ICON.clock}<div><b>About 8 minutes</b><small>You can leave: the result waits on your Watch page.</small></div></div></div>`,
      { title: "Refresh prices?", foot: `<button class="btn ghost" type="button" data-close>Not now</button><button class="btn" id="go" type="button">${ICON.refresh} Run it again</button>`, onOpen(m) { $$("[data-close]", m).forEach((b) => b.addEventListener("click", () => closeModal()));
        $("#go", m).addEventListener("click", async () => { closeModal(true); try { await post(`/api/htracks?id=${key}&op=now`); await sync(true); go(`/wait/${key}`); } catch (e) { toast(e.message); } }); } });
  }
  /* the "On Watch" button of the results screen: every search is already tracked, so it opens Watch (or resumes a stopped one) */
  function watchBtnClick(key) { const t = trackOf(key); if (t && t.stopped && !t.ended) post(`/api/htracks?id=${key}&op=resume`).then(() => sync(true)).then(() => { toast("Checking again"); const b = $("#watchBtn"); if (b) b.innerHTML = `${ICON.bell} On Watch`; }).catch((e) => toast(e.message)); else go("/w"); }

  /* ================= SHORTLIST + COMPARE ================= */
  function shortlist(key) {
    if (!key) { view$.innerHTML = `<div class="screen"><h1>Shortlist</h1><div class="empty glass"><div class="ic">${ICON.heart}</div><h2>Nothing to compare yet</h2><p>Search a city first, then tap the heart on the places you like. They are kept here, side by side.</p><div class="row"><a class="btn" href="#/">${ICON.search} Search</a></div></div></div>`; return; }
    const meta = DATA[key].meta, set = trackSet(trackOf(key)), V = views(key, set), ids = shortOf(key), items = ids.map((id) => V.find((v) => v.id === id)).filter(Boolean);
    let pick = store.get("stay.cmp." + key, null); pick = (pick || ids).filter((id) => ids.includes(id)).slice(0, 3); const nights = meta.nights;
    if (!items.length) { view$.innerHTML = `<div class="screen"><h1>Shortlist · ${esc(meta.city)}</h1><div class="empty glass"><div class="ic">${ICON.heart}</div><h2>No saved places yet</h2><p>Tap the heart on a card to keep it here, then compare up to three side by side.</p><div class="row"><a class="btn" href="#/r/${key}">${ICON.list} Back to results</a></div></div></div>`; return; }
    const table = () => { const P = pick.map((id) => items.find((v) => v.id === id)).filter(Boolean); if (P.length < 2) return `<p class="hint" style="margin-top:20px">Tick two or three places to compare their prices side by side.</p>`;
      const names = [...new Set(P.flatMap((v) => v._s.filter((o) => !o.high).map((o) => o.seller)))].sort((x, y) => Math.min(...P.map((v) => (v._s.find((o) => o.seller === x) || { price_total: 9e9 }).price_total)) - Math.min(...P.map((v) => (v._s.find((o) => o.seller === y) || { price_total: 9e9 }).price_total)));
      const best = Math.min(...P.map((v) => v.best.price_total));
      return `<div class="cmp glass"><table><thead><tr><td></td>${P.map((v) => `<th scope="col">${photo(v, "cph")}${esc(v.name)}<small>${C.LABEL[v.category]}${v.stars ? " · " + "★".repeat(v.stars) : ""}</small></th>`).join("")}</tr></thead><tbody>
        <tr><th scope="row">Best price / night</th>${P.map((v) => `<td class="${v.best.price_total === best ? "low" : ""}"><span class="big">${eur(night(v, key))}</span><br><span class="muted">${eur(v.best.price_total)} total</span></td>`).join("")}</tr>
        <tr><th scope="row">Rating</th>${P.map((v) => `<td>${v.rating ? v.rating.toFixed(1) + " ★" : "–"}${v.reviews ? `<br><span class="muted">${v.reviews.toLocaleString()} reviews</span>` : ""}</td>`).join("")}</tr>
        <tr><th scope="row">Type</th>${P.map((v) => `<td>${C.LABEL[v.category]}<br><span class="muted">${basisNote(v)}</span></td>`).join("")}</tr>
        ${names.map((n) => { const row = P.map((v) => v._s.find((o) => o.seller === n && !o.high)), lowv = Math.min(...row.filter(Boolean).map((o) => o.price_total)); return `<tr><th scope="row"><span class="lgs">${C.logo(n)}${esc(n)}</span></th>${row.map((o) => `<td class="${o && o.price_total === lowv && row.filter(Boolean).length > 1 ? "low" : ""}">${o ? `<a href="${esc(o.link || "#")}" target="_blank" rel="noopener" style="text-decoration:none">${eur(o.price_total)}</a>` : '<span class="muted">not listed</span>'}</td>`).join("")}</tr>`; }).join("")}</tbody></table></div>`; };
    view$.innerHTML = `<div class="screen"><h1>Shortlist · ${esc(meta.city)}</h1><p class="sub">${items.length} saved place${items.length > 1 ? "s" : ""}. Tick up to three to compare.</p>
      <div class="shl">${items.map((v) => `<div class="shr glass"><button class="cb" type="button" role="checkbox" aria-checked="${pick.includes(v.id)}" aria-label="Compare ${esc(v.name)}" data-c="${v.id}">${ICON.check}</button>${thumb(v) || '<span class="tb"></span>'}<div class="nm">${esc(v.name)}<small>${C.LABEL[v.category]} · ${eur(night(v, key))} ${unit(v)} · ${v.n} seller${v.n > 1 ? "s" : ""}</small></div><a class="btn ghost sm" href="#/r/${key}?place=${v.id}">Open</a><button class="x" type="button" data-rm="${v.id}" aria-label="Remove ${esc(v.name)}">${ICON.trash}</button></div>`).join("")}</div>
      <div id="tbl">${table()}</div></div>`;
    $$("[data-c]").forEach((b) => b.addEventListener("click", () => { const id = b.dataset.c, on = pick.includes(id); if (!on && pick.length >= 3) return toast("Compare up to 3 places at once"); pick = on ? pick.filter((x) => x !== id) : [...pick, id]; store.set("stay.cmp." + key, pick); b.setAttribute("aria-checked", String(!on)); $("#tbl").innerHTML = table(); }));
    $$("[data-rm]").forEach((b) => b.addEventListener("click", () => { const s = short(); s[key] = (s[key] || []).filter((x) => x !== b.dataset.rm); store.set("stay.short", s); toast("Removed from shortlist"); shortlist(key); nav("shortlist"); }));
  }

  /* ================= WATCH = your tracked searches ================= */
  function watchScreen() {
    const arr = tracks();
    const spark = (pts) => { if (pts.length < 2) return `<svg class="spark" viewBox="0 0 300 70" role="img" aria-label="One check so far"><line x1="8" y1="35" x2="292" y2="35" stroke="rgba(255,255,255,.12)" stroke-dasharray="3 5"/><circle cx="14" cy="35" r="5" fill="#9db0ff"/><text x="26" y="39">${pts.length ? "first check" : "no check yet"}</text></svg>`;
      const mn = Math.min(...pts), mx = Math.max(...pts), X = (i) => 10 + i / (pts.length - 1) * 280, Y = (v) => 58 - (mx === mn ? .5 : (v - mn) / (mx - mn)) * 46, d = pts.map((v, i) => `${i ? "L" : "M"}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`).join(" ");
      return `<svg class="spark" viewBox="0 0 300 70" role="img" aria-label="Cheapest room per night over ${pts.length} checks, from ${mx} to ${mn} euros"><path d="${d}" fill="none" stroke="#9db0ff" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/><circle cx="${X(pts.length - 1)}" cy="${Y(pts[pts.length - 1])}" r="4.5" fill="#fff"/><text x="10" y="12">${eur(mx)}</text><text x="10" y="68">${eur(mn)}</text></svg>`; };
    const status = (t) => { if (t.checking) return ["run", "Checking now"]; if (t.ended) return ["", "Ended: check-in has passed"]; if (t.stopped) return ["", "Stopped"]; if (t.nextAt && t.choices.every) return ["ok", `Next check in ${untilText(Math.max(60000, t.nextAt - Date.now()))}`]; return ["", t.runs ? "Done: one check" : "Waiting"]; };
    const card = (t) => { const live = t.checking, m = t.okIds ? matchOf(t) : null, [cls, txt] = status(t), pts = t.points.map((x) => x.v).filter((v) => v != null);
      return `<div class="wc glass" data-t="${t.key}"><div class="t"><div><b class="c">${esc(t.city)}</b><div class="small">${C.dateRange(t.in, t.out)} · ${t.nights} night${t.nights > 1 ? "s" : ""} · 2 adults, 1 room</div></div><span class="pill ${cls}" data-st="${t.key}">${cls === "run" ? '<i class="dot"></i>' : ""}<span>${esc(txt)}</span></span></div>
        <div class="cho">${choiceChips(t.choices).map((x) => `<span class="pill sm">${esc(x)}</span>`).join("")}</div>
        ${live ? `<div class="live" data-live="${t.key}">${SCENE}<div class="lt"><b data-lt>Finding the city</b><span data-ls></span><div class="bigbar"><i data-lp></i></div></div></div>` : ""}
        ${m ? `<div class="mline"><b>${m.n}</b> place${m.n === 1 ? "" : "s"} match your choices${m.cheapest != null ? ` · cheapest <b>${eur(m.cheapest)}</b> a night` : ""} ${t.unseen ? '<span class="tag">New</span>' : ""}</div><div class="small">Prices as of ${when(new Date(t.lastAt).toISOString())} · ${t.runs || 0} check${t.runs === 1 ? "" : "s"} done by this search</div>` : `<div class="small">No check has finished yet. The first one takes about 8 minutes.</div>`}
        ${t.lastErr ? `<div class="small err">${ICON.warn}<span>${esc(t.lastErr)}</span></div>` : ""}
        ${pts.length ? spark(pts) : ""}
        <div class="acts">${t.okIds ? `<a class="btn sm" href="#/r/${t.key}">${ICON.list} Open results</a>` : ""}${live ? `<a class="btn ghost sm" href="#/wait/${t.key}">${ICON.clock} Watch live</a>` : `<button class="btn ghost sm" type="button" data-now="${t.key}">${ICON.refresh} Check now</button>`}${t.choices.every && !t.ended ? `<button class="btn ghost sm" type="button" data-stop="${t.key}">${t.stopped ? ICON.play + " Resume" : ICON.stop + " Stop checking"}</button>` : ""}<button class="btn ghost sm" type="button" data-del="${t.key}" aria-label="Remove ${esc(t.city)} from Watch">${ICON.trash}</button></div></div>`; };
    view$.innerHTML = `<div class="screen"><div class="rhead"><div><h1>Your searches</h1><p class="lede">Press Search once and leave. Each search keeps checking by itself until you stop it, and tells you when a check finishes.</p></div>
      </div>
      ${arr.length ? `<div class="wcards" id="wcards">${arr.map(card).join("")}</div>`
        : `<div class="empty glass"><div class="ic">${ICON.bell}</div><h2>No searches yet</h2><p>Search a city and it appears here. It keeps checking on its own, so you can come back when you want and find the results waiting.</p><div class="row"><a class="btn" href="#/">${ICON.search} Search</a></div></div>`}</div>`;
    const box = $("#wcards"); if (box) box.addEventListener("click", async (e) => { const b = e.target.closest("button"); if (!b) return; const k = b.dataset.now || b.dataset.stop || b.dataset.del, t = trackOf(k); if (!t) return;
      try {
        if (b.dataset.now) { b.disabled = true; await post(`/api/htracks?id=${k}&op=now`); toast("Check started"); }
        else if (b.dataset.stop) { await post(`/api/htracks?id=${k}&op=${t.stopped ? "resume" : "stop"}`); toast(t.stopped ? "Checking again at the next round" : "Stopped checking"); }
        else { if (!confirm(`Remove ${t.city} from your searches?`)) return; await apiJson(`/api/htracks?id=${k}`, { method: "DELETE" }); const s = short(); delete s[k]; store.set("stay.short", s); toast(`Removed ${t.city}`); }
        await sync(true); watchScreen(); nav("watch");
      } catch (err) { toast(err.message); b.disabled = false; } });
    const upd = () => { arr.forEach((t0) => { const t = trackOf(t0.key); if (!t) return; const el = $(`[data-st="${t.key}"]`); if (!el) return; const [cls, txt] = status(t); el.className = "pill " + cls; const sp = $("span", el), dt = $(".dot", el); if (sp.textContent !== txt) sp.textContent = txt; if (cls === "run" && !dt) el.insertAdjacentHTML("afterbegin", '<i class="dot"></i>');
      const r = runs[t.key], lv = $(`[data-live="${t.key}"]`); if (r && lv) { const st = r.st, tt = elapsedOf(r), stage = STAGE[st.stage] ?? 1, dn = st.srcs.filter((x) => x.state === "ok" || x.state === "bad").length;
        $("[data-lt]", lv).textContent = stage === 0 ? "Finding the city" : stage === 1 ? "Asking the sellers" : "Merging the same place"; $("[data-ls]", lv).textContent = `${dn} of ${st.srcs.length} sellers answered · ${mmss(tt)}`; $("[data-lp]", lv).style.width = (stage === 0 ? 6 : Math.min(97, 10 + dn / st.srcs.length * 78 + (stage === 2 ? 8 : 0))) + "%"; } }); };
    upd(); tick = setInterval(upd, 500);
  }

  /* ================= SETTINGS PANEL (same look as the mock's Demo controls) ================= */
  const u8 = (b64) => { const s = (b64 + "=".repeat((4 - b64.length % 4) % 4)).replace(/-/g, "+").replace(/_/g, "/"); return Uint8Array.from(atob(s), (c) => c.charCodeAt(0)); };
  const pushSupported = () => "serviceWorker" in navigator && "PushManager" in window && typeof Notification !== "undefined";
  async function pushState() { try { if (!pushSupported()) return "unsupported"; const reg = await navigator.serviceWorker.getRegistration("/"); return reg && (await reg.pushManager.getSubscription()) ? "on" : "off"; } catch { return "off"; } }
  async function pushOn() { const reg = await navigator.serviceWorker.register("/sw.js"); await navigator.serviceWorker.ready; if ((await Notification.requestPermission()) !== "granted") throw new Error("Notifications were not allowed in this browser."); const k = await apiJson("/api/sub"); if (!k.key) throw new Error("Push is not set up on the server."); const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: u8(k.key) }); await post("/api/sub", sub.toJSON()); }
  async function pushOff() { const reg = await navigator.serviceWorker.getRegistration("/"), sub = reg && await reg.pushManager.getSubscription(); if (sub) { await api("/api/sub?endpoint=" + encodeURIComponent(sub.endpoint), { method: "DELETE" }); await sub.unsubscribe(); } }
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
      <div class="grp"><span class="lab">Phone notifications</span><span class="demonote" id="pstat" style="margin:0">Checking…</span><div class="row"><button class="btn ghost sm" id="p-on" type="button" hidden>Turn on for this device</button><button class="btn ghost sm" id="p-test" type="button" hidden>Send a test</button><button class="btn ghost sm" id="p-off" type="button" hidden>Turn off</button></div></div>
      <p class="demonote" style="margin:0">On iPhone, add this page to your Home Screen first (Share, then Add to Home Screen), then turn notifications on from the icon.</p>
      <div class="row"><button class="btn ghost sm" id="s-reset" type="button">Back to defaults</button></div>`;
    const save = (e) => { const ty = ALL_TYPES.filter((t) => $("#s-" + t).checked); if (!ty.length) { if (e && e.target && e.target.type === "checkbox") e.target.checked = true; toast("Pick at least one type"); return; }
      saveSettingsObj({ types: ty, maxPrice: $("#s-max").value, minRating: +$("#s-rt").value, every: +$("#s-ev").value, notify: $("#s-nt").checked, quiet: $("#s-q").checked }); };
    $$("select, input", el).forEach((x) => x.addEventListener("change", save)); $("#s-reset").addEventListener("click", () => { saveSettingsObj({}); settingsPanel(); el.classList.add("on"); toast("Back to defaults"); });
    const ps = async () => { const s = await pushState(), t = $("#pstat"); if (!t) return; $("#p-on").hidden = s !== "off"; $("#p-test").hidden = s !== "on"; $("#p-off").hidden = s !== "on";
      t.textContent = s === "unsupported" ? "This browser cannot receive push messages. On iPhone, add the page to your Home Screen first." : s === "on" ? "On: a message arrives on this device when a check finishes." : "Off on this device."; };
    ps();
    $("#p-on").addEventListener("click", async () => { try { await pushOn(); toast("Notifications are on for this device"); } catch (e) { toast(e.message); } ps(); });
    $("#p-off").addEventListener("click", async () => { try { await pushOff(); toast("Notifications are off for this device"); } catch (e) { toast(e.message); } ps(); });
    $("#p-test").addEventListener("click", async () => { try { const r = await post("/api/sub?test=1"); toast(r.ok ? "Test sent: it should arrive in a few seconds" : "The test did not go through"); } catch (e) { toast(e.message); } });
  }
  function toggleSettings(on) { const el = $("#settings"); on = on == null ? !el.classList.contains("on") : on; if (on) settingsPanel(); el.classList.toggle("on", on); $("#setBtn").setAttribute("aria-expanded", String(on)); if (on) $("select", el).focus(); }
  $(".brand i").innerHTML = ICON.hotel;
  { const sb = $("#setBtn"); sb.innerHTML = `${ICON.gear} Settings`; sb.addEventListener("click", () => toggleSettings()); }
  document.addEventListener("pointerdown", (e) => { const el = $("#settings"); if (el && el.classList.contains("on") && !el.contains(e.target) && !e.target.closest("#setBtn")) toggleSettings(false); });
  settingsPanel();
  loadingScreen("Opening your searches…");
  sync(true);
})();
