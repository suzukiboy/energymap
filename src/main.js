import "@fontsource/alegreya/latin-500.css";
import "@fontsource/alegreya/latin-700.css";
import "@fontsource/alegreya/latin-400-italic.css";
import "@fontsource/alegreya-sans/latin-400.css";
import "@fontsource/alegreya-sans/latin-500.css";
import "@fontsource/alegreya-sans/latin-700.css";
import "./style.css";
import { Globe, toVec, toLatLon, CMAP_STOPS } from "./globe.js";
import { yearsAt, posOf, ERAS, EVENTS, TICKS, POIS } from "./content.js";
import { fmtNum, fmtSci, fmtDensity, fmtYearsAgo, fmtLat, fmtLon, fmtAgeMa } from "./format.js";
import { methodHTML, numbersHTML, catHTML } from "./texts.js";

const $ = (s) => document.querySelector(s);
const BASE = "data/";

// ------------------------------------------------------------ Laden
function fromB64(s) {
  s = s.trim();
  if (Uint8Array.fromBase64) return Uint8Array.fromBase64(s).buffer;
  const bin = atob(s);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out.buffer;
}

async function loadAll() {
  const files = ["model.json", "pattern_meta.json", "countries.json", "marine.json", "tracers.b64.txt", "rotations.b64.txt", "latfn.b64.txt", "recent.b64.txt"];
  const images = { earth: "earth.jpg", land: "landmask.png", cont: "contmask.png", relief: "relief.png" };
  const pats = ["pattern_habit.png", "pattern_rural.png", "pattern_modern.png", "pattern_pastoral.png", "region_q.png", "country_q.png", "marine_q.png"];
  const total = files.length + Object.keys(images).length + pats.length;
  let done = 0;
  const tick = () => { done++; $("#loading-bar").style.width = `${(done / total) * 100}%`; };
  const get = async (f) => {
    const r = await fetch(BASE + f);
    if (!r.ok) throw new Error(`${f}: ${r.status}`);
    const v = f.endsWith(".json") ? await r.json() : fromB64(await r.text());
    tick();
    return v;
  };
  const img = (f) => new Promise((res, rej) => {
    const im = new Image();
    im.onload = () => { tick(); res(im); };
    im.onerror = () => rej(new Error(f));
    im.src = BASE + f;
  });
  const pixels = async (f) => {
    const im = await img(f);
    const c = document.createElement("canvas");
    c.width = im.width; c.height = im.height;
    const g = c.getContext("2d", { willReadFrequently: true });
    g.drawImage(im, 0, 0);
    const d = g.getImageData(0, 0, im.width, im.height).data;
    const out = new Uint8Array(im.width * im.height);
    for (let i = 0; i < out.length; i++) out[i] = d[i * 4];
    return out;
  };
  const [model, patternMeta, countries, marine, tracers, rotations, latfn, recent] = await Promise.all(files.map(get));
  const imgs = {};
  await Promise.all(Object.entries(images).map(async ([k, f]) => { imgs[k] = await img(f); }));
  const pp = await Promise.all(pats.map(pixels));
  return { model, patternMeta, countries, marine, tracers, rotations, latfn, recent, images: imgs, patterns: pp.slice(0, 4), regionQ: pp[4], countryQ: pp[5], marineQ: pp[6] };
}

function arr(buf, layout, name) {
  const L = layout.find((x) => x.name === name);
  const T = { float32: Float32Array, uint16: Uint16Array, uint8: Uint8Array }[L.type];
  return new T(buf, L.offset, L.length);
}

// ------------------------------------------------------------ Zustand
const state = { sel: new Set(), T: 0, years: 0, mode: "cum", opacity: 0.8, lastPick: null, exMode: null };
let D, M, globe, worker;
let cats, catById;
const range = { lo: 0, hi: 1, tlo: 0, thi: 1, init: false };

function effectiveCats() {
  return cats.filter((c) => state.sel.has(c.id) && !(c.parent && state.sel.has(c.parent)));
}
function compsOf(list) {
  const deep = new Set(), recent = new Set();
  for (const c of list) for (const [e, id] of c.comps) (e === "deep" ? deep : recent).add(id);
  return { deep: [...deep], recent: [...recent] };
}

// ------------------------------------------------------------ Worker
let reqId = 0, inflight = false, pending = false;
const waiters = new Map();
function ask(msg) {
  const id = ++reqId;
  return new Promise((res) => { waiters.set(id, res); worker.postMessage({ ...msg, id }); });
}

function requestCompute() {
  if (inflight) { pending = true; return; }
  inflight = true;
  pending = false;
  const busyTimer = setTimeout(() => $("#busy").classList.remove("hidden"), 250);
  const { deep, recent } = compsOf(effectiveCats());
  const T = state.T, mode = state.mode;
  ask({ type: "compute", deep, recent, T, mode }).then((r) => {
    clearTimeout(busyTimer);
    $("#busy").classList.add("hidden");
    inflight = false;
    if (r.type === "error") { console.error(r.message); return; }
    globe.setDeep(r.deepLog);
    globe.setCoef(r.coef);
    const has = deep.length + recent.length > 0 && r.max > r.lo;
    globe.setHeat(has);
    if (has) {
      let lo = r.lo, hi = Math.max(r.hi, r.lo + 0.5);
      if (hi - lo > 6.5) lo = hi - 6.5;
      range.tlo = lo; range.thi = hi;
      if (!range.init) { range.lo = lo; range.hi = hi; range.init = true; }
    }
    state.stats = r;
    renderLegend();
    renderSummary();
    if (state.exMode) showExtremes(state.exMode, true);
    if (state.lastPick) showInfo(state.lastPick, true);
    if (pending) requestCompute();
  });
}

// ------------------------------------------------------------ Totale aus den Zeitkurven
function interp(grid, vals, x) {
  if (x <= grid[0]) return vals[0];
  const n = grid.length - 1;
  if (x >= grid[n]) return vals[n];
  let lo = 0, hi = n;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (grid[m] <= x) lo = m; else hi = m; }
  return vals[lo] + ((vals[hi] - vals[lo]) * (x - grid[lo])) / (grid[hi] - grid[lo]);
}
let deepMap, recentData;
function catTotalAt(cat, T, mode) {
  let s = 0;
  for (const [e, id] of cat.comps) {
    if (e === "deep") {
      const c = deepMap.get(id);
      if (mode === "cum") s += Math.max(0, c.total - interp(M.gt, c.Y, T));
      else s += interp(M.gt, c.R, T);
    } else {
      for (const ser of recentData.get(id) || []) {
        if (ser.kind === (mode === "cum" ? "A" : "Q")) s += interp(M.rt, ser.data, T * 1e6);
      }
    }
  }
  return s;
}

// ------------------------------------------------------------ Kategorien-Panel
function renderPresets() {
  const el = $("#presets");
  el.innerHTML = "";
  for (const p of [...M.presets, { id: "nichts", name: "Nichts", cats: [] }]) {
    const b = document.createElement("button");
    b.className = "chip";
    b.textContent = p.name;
    b.dataset.preset = p.id;
    b.onclick = () => { state.sel = new Set(p.cats); syncCats(); onSelection(); };
    el.appendChild(b);
  }
}

function renderCats() {
  const el = $("#cats");
  el.innerHTML = "";
  const groups = [...new Set(cats.filter((c) => !c.parent).map((c) => c.group))];
  for (const g of groups) {
    const gd = document.createElement("div");
    gd.className = "group";
    gd.dataset.group = g;
    gd.innerHTML = `<h3><label class="gtoggle"><input type="checkbox" class="gcb" aria-label="${g} alle ein- oder ausschalten"><span>${g}</span></label></h3>`;
    const gcb = gd.querySelector(".gcb");
    gcb.addEventListener("change", () => {
      for (const t of cats.filter((c) => c.group === g && !c.parent)) {
        if (gcb.checked) state.sel.add(t.id);
        else state.sel.delete(t.id);
        for (const ch of cats.filter((x) => x.parent === t.id)) state.sel.delete(ch.id);
      }
      syncCats();
      onSelection();
    });
    for (const c of cats.filter((x) => x.group === g && !x.parent)) {
      gd.appendChild(catRow(c, false));
      for (const ch of cats.filter((x) => x.parent === c.id)) gd.appendChild(catRow(ch, true));
    }
    el.appendChild(gd);
  }
  syncCats();
}

function catRow(c, child) {
  const row = document.createElement("div");
  row.className = "cat" + (child ? " child" : "");
  row.dataset.id = c.id;
  const id = `cb-${c.id}`;
  row.innerHTML = `<input type="checkbox" id="${id}"><span class="ico" aria-hidden="true">${c.icon}</span>
    <label class="name" for="${id}">${c.name}${c.extinct ? '<span class="dagger" title="ausgestorben">†</span>' : ""}</label>
    <span class="num" title="${fmtSci(c.total)}">${fmtNum(c.total)}</span>
    <button class="more" aria-label="Mehr über ${c.name}">ⓘ</button>`;
  row.querySelector("input").addEventListener("change", (e) => {
    if (e.target.checked) state.sel.add(c.id);
    else {
      state.sel.delete(c.id);
      if (c.parent && state.sel.has(c.parent)) {
        // Elternteil abwählen, übrige Kinder einzeln behalten
        state.sel.delete(c.parent);
        for (const s of cats.filter((x) => x.parent === c.parent && x.id !== c.id)) state.sel.add(s.id);
      }
    }
    if (!c.parent && e.target.checked) for (const ch of cats.filter((x) => x.parent === c.id)) state.sel.delete(ch.id);
    syncCats();
    onSelection();
  });
  row.querySelector(".more").onclick = () => openCat(c);
  return row;
}

function syncCats() {
  for (const c of cats) {
    const row = document.querySelector(`.cat[data-id="${c.id}"]`);
    if (!row) continue;
    const cb = row.querySelector("input");
    const implied = c.parent && state.sel.has(c.parent);
    cb.checked = state.sel.has(c.id) || implied;
    row.classList.toggle("implied", !!implied);
  }
  for (const gd of document.querySelectorAll(".group")) {
    const tops = cats.filter((c) => c.group === gd.dataset.group && !c.parent);
    const on = tops.filter((t) => state.sel.has(t.id)).length;
    const partial = tops.some((t) => !state.sel.has(t.id) && cats.some((x) => x.parent === t.id && state.sel.has(x.id)));
    const cb = gd.querySelector(".gcb");
    cb.checked = on === tops.length;
    cb.indeterminate = !cb.checked && (on > 0 || partial);
  }
  const tops = cats.filter((c) => !c.parent).map((c) => c.id);
  for (const b of document.querySelectorAll("#presets .chip")) {
    const p = [...M.presets, { id: "nichts", cats: [] }].find((x) => x.id === b.dataset.preset);
    const same = p.cats.length === state.sel.size && p.cats.every((x) => state.sel.has(x));
    b.classList.toggle("on", same);
  }
  void tops;
}

function onSelection() {
  range.init = false;
  requestCompute();
  writeHash();
}

let hashTimer;
function writeHash() {
  clearTimeout(hashTimer);
  hashTimer = setTimeout(() => {
    const p = new URLSearchParams();
    p.set("t", $("#time").value);
    p.set("k", [...state.sel].join(","));
    if (state.mode !== "cum") p.set("m", state.mode);
    try { history.replaceState(null, "", "#" + p.toString()); } catch { /* eingebettet: egal */ }
  }, 300);
}
function readHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  if (p.has("v")) {
    const [la, lo] = p.get("v").split(",").map(Number);
    if (isFinite(la) && isFinite(lo)) { globe.controls.autoRotate = false; globe.camera.position.copy(toVec(la, lo).multiplyScalar(globe.camera.position.length())); }
  }
  if (!p.has("t") && !p.has("k")) return false;
  // umbenannte Kategorien aus älteren geteilten Links
  const renamed = { menschen: "homo", fruehmenschen: "erectus" };
  if (p.has("k")) state.sel = new Set(p.get("k").split(",").map((id) => renamed[id] || id).filter((id) => catById[id]));
  if (p.get("m") === "rate") {
    state.mode = "rate";
    document.querySelectorAll(".seg button").forEach((x) => x.classList.toggle("on", x.dataset.mode === "rate"));
  }
  syncCats();
  setSlider(p.has("t") ? Math.min(1, Math.max(0, +p.get("t") / 1000)) : 1);
  return true;
}

function openCat(c) {
  $("#cat-body").innerHTML = catHTML(c, catById);
  $("#dlg-cat").showModal();
}

// ------------------------------------------------------------ Legende & Bilanz
function renderLegend() {
  const cv = $("#legend-bar"), g = cv.getContext("2d");
  const grad = g.createLinearGradient(0, 0, cv.width, 0);
  for (const [t, c] of CMAP_STOPS) grad.addColorStop(t, c);
  g.clearRect(0, 0, cv.width, cv.height);
  g.fillStyle = grad;
  g.fillRect(0, 0, cv.width, cv.height);
  const unit = state.mode === "cum" ? "Tote pro km², bis zu diesem Zeitpunkt" : "Tote pro km² und Jahr, zu diesem Zeitpunkt";
  $("#legend-title").textContent = unit;
  const lo = Math.pow(10, range.lo), hi = Math.pow(10, range.hi), mid = Math.pow(10, (range.lo + range.hi) / 2);
  const f = (x) => (x < 1 ? fmtDensity(x) : fmtNum(x));
  $("#legend-labels").innerHTML = `<span>${f(lo)}</span><span>${f(mid)}</span><span>${f(hi)}</span>`;
  const notes = [];
  if (state.T > 0.05 && state.T <= 1000) notes.push('<span class="sw"></span>Meeresboden, der heute nicht mehr existiert');
  if (state.stats && state.stats.zeroShare > 0.02 && effectiveCats().length)
    notes.push(`Auf ${Math.round(state.stats.zeroShare * 100)} % der Fläche ist laut Modell nichts davon gestorben.`);
  $("#legend-note").innerHTML = notes.join("<br>");
}

function renderSummary() {
  const list = effectiveCats();
  const el = $("#summary");
  const when = state.years < 0.5 ? "bis heute" : `bis ${fmtYearsAgo(state.years).main}`;
  if (!list.length) {
    el.innerHTML = `<div class="label">Nichts ausgewählt</div><div class="hint">Wähle links aus, wessen Tod du sehen willst, oder tippe auf „Alles“.</div>`;
    return;
  }
  let tot = 0;
  const parts = list.map((c) => [c, catTotalAt(c, state.T, state.mode)]);
  for (const [, v] of parts) tot += v;
  parts.sort((a, b) => b[1] - a[1]);
  const label = state.mode === "cum" ? `Gestorben ${when}` : `Gestorben pro Jahr, ${state.years < 0.5 ? "heute" : fmtYearsAgo(state.years).main}`;
  let hint = "";
  if (parts.length > 1 && tot > 0) {
    const [c, v] = parts[0];
    const share = v / tot;
    hint = share > 0.995 ? `Praktisch alles davon: ${c.name}.` : `Größter Anteil: ${c.name} (${Math.round(share * 100)} %).`;
  }
  el.innerHTML = `<div class="label">${label}</div><div class="big">${tot > 0 ? fmtNum(tot) : "noch nichts"}</div>
    <div class="sci">${tot > 0 ? fmtSci(tot) + " Lebewesen" : ""}</div><div class="hint">${hint}</div>`;
}

// ------------------------------------------------------------ Orte: Extreme & Info
function countryAt(lat, lon) {
  const r = Math.min(719, Math.max(0, Math.floor((90 - lat) / 0.25)));
  const c = Math.min(1439, Math.max(0, Math.floor((lon + 180) / 0.25)));
  const v = D.countryQ[r * 1440 + c];
  return v > 0 ? D.countries[v - 1] : null;
}
function placeName(lat, lon) {
  const q = Math.min(719, Math.floor((90 - lat) / 0.25)) * 1440 + Math.min(1439, Math.floor((lon + 180) / 0.25));
  const c = countryAt(lat, lon);
  if (c) return c;
  if (D.regionQ[q] === 13 && lat < -60) return "Antarktis";
  const sea = D.marineQ[q] > 0 ? D.marine[D.marineQ[q] - 1] : "Offenes Meer";
  const i = globe ? globe.tracerAt(lat, lon) : -1;
  if (i >= 0 && D.oceanic[i] && D.age[i] < 4) return `Mittelozeanischer Rücken, ${sea}`;
  return sea;
}

async function showExtremes(kind, silent = false) {
  state.exMode = kind;
  const { deep, recent } = compsOf(effectiveCats());
  const el = $("#ex-list");
  if (!deep.length && !recent.length) { el.innerHTML = '<p class="note">Erst etwas auswählen.</p>'; return; }
  if (!silent) el.innerHTML = '<p class="note">suche …</p>';
  const r = await ask({ type: "extremes", deep, recent, T: state.T, mode: state.mode });
  const list = kind === "most" ? r.top : r.bottom;
  const intro = kind === "most" ? "Hier ist laut Modell am meisten gestorben:" : "Hier ist am wenigsten gestorben (aber nicht nichts):";
  let html = `<p class="note">${intro}</p>`;
  for (const x of list.slice(0, 5)) {
    html += `<button class="ex-item" data-lat="${x.lat}" data-lon="${x.lon}"><span class="where">${placeName(x.lat, x.lon)}</span><span class="val">${fmtDensity(x.v)}</span></button>`;
  }
  if (kind === "least" && state.stats && state.stats.zeroShare > 0.02)
    html += `<p class="note">Dazu kommen ${Math.round(state.stats.zeroShare * 100)} % der Fläche, auf denen nach dem Modell gar nichts davon gestorben ist${zeroHint()}.</p>`;
  el.innerHTML = html;
  for (const b of el.querySelectorAll(".ex-item")) {
    b.onclick = () => {
      const lat = +b.dataset.lat, lon = +b.dataset.lon;
      globe.flyTo(globe.positionOf(lat, lon));
      const i = globe.tracerAt(lat, lon);
      showInfo({ i, lat, lon }, false);
    };
  }
}
function zeroHint() {
  const list = effectiveCats();
  const landOnly = list.every((c) => c.comps.every(([e, id]) => e === "recent" || (deepMap.get(id).seaW === 0)));
  return landOnly ? " (vor allem die Meere)" : "";
}

async function showInfo(hit, refresh) {
  state.lastPick = hit;
  const el = $("#info");
  el.classList.remove("hidden");
  if (window.innerWidth < 900) $("#right").classList.remove("collapsed-mobile");
  const list = [];
  for (const c of effectiveCats()) {
    if (c.sumOfChildren) list.push(...cats.filter((x) => x.parent === c.id));
    else list.push(c);
  }
  const q = Math.min(719, Math.floor((90 - hit.lat) / 0.25)) * 1440 + Math.min(1439, Math.floor((hit.lon + 180) / 0.25));
  const r = await ask({ type: "point", i: hit.i, q, T: state.T, mode: state.mode,
    cats: list.map((c) => ({ id: c.id, ...compsOf([c]) })) });
  const tot = r.res.reduce((s, x) => s + x.v, 0);
  const place = placeName(hit.lat, hit.lon);
  const crust = r.oceanic ? `ozeanische Kruste, ${fmtAgeMa(r.age)} alt` :
    r.age >= 1000 ? `Kontinentalkruste, älter als 1 Mrd. Jahre` : `Kontinentalkruste, im Modell seit ${fmtAgeMa(r.age)}`;
  const unit = state.mode === "cum" ? "" : " und Jahr";
  let rows = "";
  const sorted = r.res.filter((x) => x.v > 0).sort((a, b) => b.v - a.v);
  const maxv = sorted.length ? sorted[0].v : 0;
  const hidden = Math.max(0, sorted.length - 12);
  for (const x of sorted.slice(0, 12)) {
    const c = catById[x.id];
    const w = maxv > 0 && x.v > 0 ? Math.max(2, (Math.log10(x.v) - Math.log10(maxv) + 12) / 12 * 100) : 0;
    rows += `<tr><td>${c.icon} ${c.name}<div class="bar" style="width:${w}%"></div></td><td class="v">${fmtDensity(x.v)}</td></tr>`;
  }
  if (hidden) rows += `<tr><td colspan="2" class="v" style="text-align:left">und ${hidden} weitere mit weniger</td></tr>`;
  const perM2 = tot / 1e6;
  let fun = "";
  if (state.mode === "cum" && tot > 0) {
    fun = perM2 >= 1 ? `Das sind ${fmtNum(perM2)} pro Quadratmeter.` : `Rechnerisch 1 auf ${fmtNum(1 / perM2)} m².`;
  }
  // Wanderung des Krustenstücks
  const stops = [66, 150, 252, 400, 541, 750].filter((t) => t <= r.age && t <= 1000);
  let journey = "";
  if (stops.length) {
    journey = '<div class="journey"><b>Wanderung dieses Stücks Erdkruste:</b><br>' + stops.map((t) => {
      const p = toLatLon(globe.positionOf(hit.lat, hit.lon, t));
      return `vor ${t} Mio. J.: ${fmtLat(p.lat)}`;
    }).join(", ") + ` (heute ${fmtLat(hit.lat)}).</div>`;
  }
  el.innerHTML = `<button class="close-info" aria-label="Info schließen">×</button>
    <h3>${place}</h3>
    <div class="meta">${fmtLat(hit.lat)}, ${fmtLon(hit.lon)} (heutige Lage)<br>${crust}</div>
    <div class="dens">${tot > 0 ? fmtDensity(tot) + unit : "Hier ist davon nichts gestorben."}</div>
    <div class="sub">${tot > 0 ? fun : ""}</div>
    ${rows ? `<table>${rows}</table>` : ""}
    ${journey}`;
  el.querySelector(".close-info").onclick = () => { el.classList.add("hidden"); state.lastPick = null; pin.style.display = "none"; };
  pinAt = { lat: hit.lat, lon: hit.lon };
  void refresh;
}

// ------------------------------------------------------------ Zeitband
function buildTimeline() {
  const eras = $("#eras");
  eras.innerHTML = "";
  for (const [name, a, b, col] of ERAS) {
    const x0 = posOf(a), x1 = posOf(b);
    const dv = document.createElement("div");
    dv.style.width = `${(x1 - x0) * 100}%`;
    dv.style.background = col;
    dv.title = name;
    dv.innerHTML = `<span>${name.replace(" (Eiszeitalter)", "")}</span>`;
    eras.appendChild(dv);
  }
  const first = posOf(ERAS[0][1]);
  eras.style.left = `${first * 100}%`;
  layoutTicks();
}
function layoutTicks() {
  const tk = $("#ticks");
  tk.innerHTML = "";
  const W = $("#track").clientWidth;
  let last = -1e9;
  for (const [y, label] of TICKS) {
    const x = posOf(y) * W;
    if (x - last < 52 && label !== "heute") continue;
    const s = document.createElement("span");
    s.className = "tk";
    s.style.left = `${x}px`;
    s.textContent = label;
    tk.appendChild(s);
    last = x;
  }
  for (const [y, label] of EVENTS) {
    const e = document.createElement("span");
    e.className = "ev";
    e.style.left = `${posOf(y) * W}px`;
    e.title = `${label} (${fmtYearsAgo(y).main})`;
    e.onclick = () => setSlider(posOf(y));
    tk.appendChild(e);
  }
  // Schrift in den Erdzeitaltern nur, wenn Platz ist
  for (const dv of document.querySelectorAll("#eras div")) dv.querySelector("span").style.display = dv.clientWidth > 52 ? "" : "none";
}

function setSlider(s, fromInput = false) {
  if (!fromInput) $("#time").value = String(Math.round(s * 1000));
  state.years = yearsAt(s);
  state.T = state.years / 1e6;
  const t = fmtYearsAgo(state.years);
  $("#time-main").textContent = t.main;
  $("#time-sub").textContent = t.sub;
  globe.setTime(state.T);
  const pn = $("#paleo-note");
  if (state.T > 1000) {
    pn.textContent = "Vor über 1 Mrd. Jahren ist die Lage der Kontinente unbekannt. Gezeigt wird ihre Anordnung vor 1 Mrd. Jahren; damals lebten nur Mikroben.";
    pn.classList.remove("hidden");
  } else pn.classList.add("hidden");
  requestCompute();
  writeHash();
}

let playing = null;
function togglePlay() {
  if (playing) { cancelAnimationFrame(playing.raf); playing = null; $("#play").textContent = "▶"; return; }
  let s = +$("#time").value / 1000;
  if (s >= 0.999) s = 0;
  $("#play").textContent = "❚❚";
  const dur = 75000;
  let t0 = performance.now(), s0 = s;
  const step = (now) => {
    const s1 = Math.min(1, s0 + (now - t0) / dur);
    setSlider(s1);
    if (s1 >= 1) { playing = null; $("#play").textContent = "▶"; return; }
    playing.raf = requestAnimationFrame(step);
  };
  playing = { raf: requestAnimationFrame(step) };
}

// ------------------------------------------------------------ Marker (besondere Orte, Klickpunkt)
let pin, pinAt = null;
const poiEls = [];
function buildPois() {
  const layer = $("#labels");
  for (const p of POIS) {
    const el = document.createElement("div");
    el.className = "poi";
    el.innerHTML = `<div class="dot"></div><div class="lbl">${p.name}</div>`;
    el.title = p.name;
    el.onclick = () => {
      const i = globe.tracerAt(p.lat, p.lon);
      showInfo({ i, lat: p.lat, lon: p.lon }, false).then(() => {
        const box = $("#info");
        const note = document.createElement("p");
        note.className = "sub";
        note.style.marginTop = "10px";
        note.textContent = p.text;
        box.insertBefore(note, box.querySelector(".dens"));
        const h = box.querySelector("h3");
        if (h) h.textContent = p.name;
      });
      globe.flyTo(globe.positionOf(p.lat, p.lon));
    };
    layer.appendChild(el);
    poiEls.push([p, el, globe.tracerAt(p.lat, p.lon)]);
  }
  pin = document.createElement("div");
  pin.className = "pin";
  pin.style.display = "none";
  layer.appendChild(pin);
}
function updateMarkers() {
  for (const [p, el, i] of poiEls) {
    if (state.T > D.age[i]) { el.style.display = "none"; continue; }
    const pr = globe.project(globe.positionOf(p.lat, p.lon));
    el.style.display = pr.facing ? "" : "none";
    el.style.left = `${pr.x}px`;
    el.style.top = `${pr.y}px`;
  }
  if (pinAt) {
    const pr = globe.project(globe.positionOf(pinAt.lat, pinAt.lon));
    pin.style.display = pr.facing ? "" : "none";
    pin.style.left = `${pr.x}px`;
    pin.style.top = `${pr.y}px`;
  }
}

// ------------------------------------------------------------ Start
async function start() {
  try {
    D = await loadAll();
  } catch (e) {
    $("#loading-text").textContent = `Die Daten konnten nicht geladen werden (${e.message}). Bitte Seite neu laden.`;
    return;
  }
  M = D.model;
  cats = M.categories;
  catById = Object.fromEntries(cats.map((c) => [c.id, c]));
  deepMap = new Map(M.deep.map((c) => [c.id, { ...c, Y: c.logY.map((v) => (v < -90 ? 0 : 10 ** v)), R: c.logRate.map((v) => (v < -90 ? 0 : 10 ** v)) }]));
  recentData = new Map();
  for (const s of M.recentSeries) {
    if (!recentData.has(s.comp)) recentData.set(s.comp, []);
    recentData.get(s.comp).push({ ...s, data: new Float32Array(D.recent, s.offset, M.rt.length) });
  }
  D.n = M.n;
  D.plate = arr(D.tracers, M.tracers, "plate");
  D.age = arr(D.tracers, M.tracers, "age");
  D.oceanic = arr(D.tracers, M.tracers, "oceanic");
  D.rot = Float32Array.from(new Int16Array(D.rotations), (v) => v / 32767);
  D.nPlates = M.nPlates;
  D.rotSteps = M.rotSteps;
  const rgba = new Uint8Array(1440 * 720 * 4);
  for (let p = 0; p < 4; p++) for (let i = 0; i < 1440 * 720; i++) rgba[i * 4 + p] = D.patterns[p][i];
  D.patternsRGBA = rgba;

  worker = new Worker(new URL("./worker.js", import.meta.url), { type: "module" });
  worker.onmessage = (e) => {
    const w = waiters.get(e.data.id);
    if (w) { waiters.delete(e.data.id); w(e.data); }
    else if (e.data.type === "ready") readyResolve();
    else if (e.data.type === "error") console.error(e.data.message);
  };
  let readyResolve;
  const ready = new Promise((r) => (readyResolve = r));
  worker.postMessage({
    type: "init", model: M, tracers: D.tracers.slice(0), rotations: D.rotations.slice(0), latfn: D.latfn,
    recent: D.recent.slice(0), patterns: D.patterns.map((p) => p.buffer.slice(0)), regionQ: D.regionQ.buffer.slice(0),
    patternMeta: D.patternMeta,
  });

  globe = new Globe($("#globe"), D);
  buildPois();
  globe.on("frame", () => {
    // Farbskala weich nachführen
    range.lo += (range.tlo - range.lo) * 0.15;
    range.hi += (range.thi - range.hi) * 0.15;
    globe.setRange(range.lo, range.hi);
    updateMarkers();
  });
  globe.on("pick", (hit) => {
    if (hit.lost) {
      $("#info").classList.remove("hidden");
      $("#info").innerHTML = `<h3>Verschwundener Meeresboden</h3><p class="sub">Diese Erdkruste wurde später unter andere Platten geschoben (subduziert). Was hier starb, ist mit ihr im Erdmantel verschwunden; das Modell rechnet es mit, kann es aber keinem heutigen Ort zuordnen.</p>`;
      pinAt = null;
      return;
    }
    showInfo(hit, false);
  });

  renderPresets();
  renderCats();
  buildTimeline();
  window.addEventListener("resize", layoutTicks);
  $("#time").addEventListener("input", (e) => setSlider(+e.target.value / 1000, true));
  $("#play").onclick = togglePlay;
  for (const b of document.querySelectorAll(".seg button")) {
    b.onclick = () => {
      state.mode = b.dataset.mode;
      document.querySelectorAll(".seg button").forEach((x) => x.classList.toggle("on", x === b));
      range.init = false;
      requestCompute();
    };
  }
  $("#opacity").addEventListener("input", (e) => globe.setOpacity(+e.target.value));
  $("#btn-most").onclick = () => showExtremes("most");
  $("#btn-least").onclick = () => showExtremes("least");
  $("#btn-method").onclick = () => { $("#method-body").innerHTML = methodHTML(M); $("#dlg-method").showModal(); };
  $("#btn-numbers").onclick = () => { $("#numbers-body").innerHTML = numbersHTML(M, cats); $("#dlg-numbers").showModal(); };
  for (const b of document.querySelectorAll("[data-close]")) b.onclick = () => b.closest("dialog").close();
  for (const dlg of document.querySelectorAll("dialog")) dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
  $("#toggle-left").onclick = () => $("#left").classList.toggle("collapsed");
  if (window.innerWidth < 900) $("#left").classList.add("collapsed");

  await ready;
  window.__em = { ask, state, M, globe };
  const fromLink = readHash();
  if (!fromLink) {
    const alles = M.presets.find((p) => p.id === "alles");
    state.sel = new Set(alles.cats);
    syncCats();
    setSlider(1);
  }
  $("#loading").classList.add("done");
  // Der Einstiegshinweis beschreibt die Ansicht „Alles“; bei geteilten Links mit eigener Auswahl nicht zeigen
  if (!fromLink) showToast();
}

function showToast() {
  if (localStorageGet("energymap-intro")) return;
  const t = $("#toast");
  t.innerHTML = `Alles ist eingeschaltet. Mikroben übertreffen alle anderen Lebewesen um das Milliardenfache, darum leuchten die Kontinente: Hier wird seit Milliarden Jahren gestorben. Die dunklen Linien im Meer sind Mittelozeanische Rücken. Dort entsteht neuer Meeresboden, auf dem noch fast nichts gestorben ist.<br><button class="ghost" id="toast-ok">Verstanden</button>`;
  t.classList.remove("hidden");
  $("#toast-ok").onclick = () => { t.classList.add("hidden"); localStorageSet("energymap-intro", "1"); };
}
function localStorageGet(k) { try { return localStorage.getItem(k); } catch { return null; } }
function localStorageSet(k, v) { try { localStorage.setItem(k, v); } catch { /* egal */ } }

start();
