// Rechen-Worker: Tiefenzeit-Modell (Plattentektonik, 1°) und Jüngste-Zeit-Modell (Menschen, 0,25°).
// Die Gewichtungsformeln entsprechen exakt pipeline/04_model.py.

let M; // model.json
let n, K, steps, LO, HI, GT, RT;
let age, plate, iceStart, oceanic, land, ice, shelf, npp, region;
let latF; // Float32Array [fn][k][91]
let latBins; // Uint8Array[201][n]
let lat0bin; // Uint8Array(n)
let deep = new Map(); // id -> Komponente
let pat = []; // Uint8Array je Muster (0,25°)
let regQ; // Uint8Array (0,25°)
let decodeLUT; // Float32Array(256)
let recentSeries = new Map(); // comp -> [{r,p,kind,data}]
let Z;
const NQ = 1440 * 720;

// Verbreitungsgebiet: Liste von Boxen [lonMin, lonMax, latMin, latMax, weicher Rand in Grad];
// 1 innerhalb, linear abfallend über den Rand (wie box_weight in pipeline/04_model.py)
function boxWeight(lo, la, boxes) {
  let w = 0;
  for (const b of boxes) {
    const [x0, x1, y0, y1] = b;
    const tp = b.length > 4 ? b[4] : 0;
    let dx;
    if (x1 <= 180) dx = Math.max(x0 - lo, lo - x1, 0);
    else dx = lo >= x0 || lo <= x1 - 360 ? 0 : Math.min(lo - (x1 - 360), x0 - lo);
    const d = Math.max(dx, Math.max(y0 - la, la - y1, 0));
    const bw = tp <= 0 ? (d <= 0 ? 1 : 0) : Math.min(1, Math.max(0, 1 - d / tp));
    if (bw > w) w = bw;
  }
  return w;
}

// Fundstellen [lon, lat, sigma]: Gauß-Glocke um jede Fundstelle, ab 3 sigma null (wie site_weight in 04_model.py)
function siteWeight(lo, la, sites) {
  const R = Math.PI / 180;
  const sla = Math.sin(la * R), cla = Math.cos(la * R);
  let w = 0;
  for (const [x, y, sg] of sites) {
    const yr = y * R;
    const cosd = sla * Math.sin(yr) + cla * Math.cos(yr) * Math.cos(lo * R - x * R);
    const d = Math.acos(Math.max(-1, Math.min(1, cosd))) / R;
    const sw = d <= 3 * sg ? Math.exp(-0.5 * (d / sg) * (d / sg)) : 0;
    if (sw > w) w = sw;
  }
  return w;
}

function toF32(buf, layout, name) {
  const L = layout.find((x) => x.name === name);
  const T = { float32: Float32Array, uint16: Uint16Array, uint8: Uint8Array }[L.type];
  return new T(buf, L.offset, L.length);
}

function init(d) {
  M = d.model;
  n = M.n;
  steps = Float64Array.from(M.steps);
  K = steps.length;
  LO = Float64Array.from(M.lo);
  HI = Float64Array.from(M.hi);
  GT = Float64Array.from(M.gt);
  RT = Float64Array.from(M.rt);
  const tb = d.tracers;
  age = toF32(tb, M.tracers, "age");
  plate = toF32(tb, M.tracers, "plate");
  iceStart = toF32(tb, M.tracers, "iceStart10");
  oceanic = toF32(tb, M.tracers, "oceanic");
  land = toF32(tb, M.tracers, "land");
  ice = toF32(tb, M.tracers, "ice");
  shelf = toF32(tb, M.tracers, "shelf");
  npp = toF32(tb, M.tracers, "npp");
  region = toF32(tb, M.tracers, "region");

  const lf = new Uint8Array(d.latfn);
  latF = new Float32Array(lf.length);
  for (let i = 0; i < lf.length; i++) latF[i] = lf[i] / 255;

  // Paläobreiten-Klassen je Zeitschritt aus den Plattenrotationen
  const rot = new Int16Array(d.rotations);
  const RS = M.rotSteps;
  const ux = new Float64Array(n), uy = new Float64Array(n), uz = new Float64Array(n);
  lat0bin = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    const r = Math.floor(i / 360), c = i % 360;
    const la = ((89.5 - r) * Math.PI) / 180, lo = ((-179.5 + c) * Math.PI) / 180;
    ux[i] = Math.cos(la) * Math.cos(lo);
    uy[i] = Math.cos(la) * Math.sin(lo);
    uz[i] = Math.sin(la);
    lat0bin[i] = Math.min(90, Math.floor(Math.abs(89.5 - r) + 0.5));
  }
  latBins = new Array(RS);
  for (let k = 0; k < RS; k++) {
    const b = new Uint8Array(n);
    for (let i = 0; i < n; i++) {
      const o = (plate[i] * RS + k) * 4;
      const w = rot[o] / 32767, x = rot[o + 1] / 32767, y = rot[o + 2] / 32767, z = rot[o + 3] / 32767;
      // v' = v + w*t + u×t, t = 2 u×v
      const vx = ux[i], vy = uy[i], vz = uz[i];
      const tx = 2 * (y * vz - z * vy), ty = 2 * (z * vx - x * vz), tz = 2 * (x * vy - y * vx);
      const px = vx + w * tx + (y * tz - z * ty);
      const py = vy + w * ty + (z * tx - x * tz);
      const pz = vz + w * tz + (x * ty - y * tx);
      const nr = Math.sqrt(px * px + py * py + pz * pz);
      const lat = (Math.asin(Math.max(-1, Math.min(1, pz / nr))) * 180) / Math.PI;
      b[i] = Math.min(90, Math.floor(Math.abs(lat) + 0.5));
    }
    latBins[k] = b;
  }

  for (const c of M.deep) {
    const comp = { ...c, a: Float64Array.from(c.a), mult: null, C0: null };
    comp.Y = c.logY.map((v) => (v < -90 ? 0 : Math.pow(10, v)));
    comp.R = c.logRate.map((v) => (v < -90 ? 0 : Math.pow(10, v)));
    if (c.region || c.box || c.sites) {
      const m = new Float32Array(n);
      for (let i = 0; i < n; i++) {
        let v = c.region ? c.region[region[i]] : 1;
        if (c.box) {
          const r = Math.floor(i / 360), cc = i % 360;
          v *= boxWeight(-179.5 + cc, 89.5 - r, c.box);
        }
        if (c.sites && v > 0) {
          const r = Math.floor(i / 360), cc = i % 360;
          v *= siteWeight(-179.5 + cc, 89.5 - r, c.sites);
        }
        m[i] = v;
      }
      comp.mult = m;
    }
    deep.set(c.id, comp);
  }

  // Jüngste Zeit
  pat = d.patterns.map((b) => new Uint8Array(b));
  regQ = new Uint8Array(d.regionQ);
  decodeLUT = new Float32Array(256);
  for (let b = 1; b < 256; b++) decodeLUT[b] = Math.pow(10, d.patternMeta.logLo + ((b - 1) / 254) * (d.patternMeta.logHi - d.patternMeta.logLo));
  Z = M.Z;
  const rb = d.recent;
  for (const s of M.recentSeries) {
    const arr = new Float32Array(rb, s.offset, RT.length);
    if (!recentSeries.has(s.comp)) recentSeries.set(s.comp, []);
    recentSeries.get(s.comp).push({ r: s.region, p: s.pattern, kind: s.kind, data: arr });
  }
}

// ------------------------------------------------------------ Hilfen Zeit
function interpGrid(grid, vals, x) {
  if (x <= grid[0]) return vals[0];
  const last = grid.length - 1;
  if (x >= grid[last]) return vals[last];
  let lo = 0, hi = last;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (grid[mid] <= x) lo = mid;
    else hi = mid;
  }
  const f = (x - grid[lo]) / (grid[hi] - grid[lo]);
  return vals[lo] + (vals[hi] - vals[lo]) * f;
}

function intervalOf(T) {
  // größtes k mit LO[k] <= T
  if (T <= 0) return 0;
  let lo = 0, hi = K - 1;
  if (T >= LO[hi]) return hi;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (LO[mid] <= T) lo = mid;
    else hi = mid;
  }
  return lo;
}

// ------------------------------------------------------------ Gewichte (wie 04_model.py)
function rowOffset(fn, k) {
  return (fn * K + k) * 91;
}

function addContrib(c, k, out, scale) {
  const a = c.a[k] * scale;
  if (a === 0) return;
  const t = steps[k];
  const lb = k === 0 ? lat0bin : latBins[Math.min(k, latBins.length - 1)];
  const Lo = rowOffset(c.landFn, k), Mo = rowOffset(c.seaFn, k);
  const landW = c.landW, seaW = c.seaW, shelfW = c.shelfW, iceW = c.iceW, sb = c.shelfBoost;
  const mult = c.mult;
  const useNpp = c.landFn === 0 || c.landFn === 1;
  if (k === 0) {
    for (let i = 0; i < n; i++) {
      const m = mult ? mult[i] : 1;
      if (m === 0) continue;
      const la = land[i] / 255, ic = ice[i] / 255, sh = shelf[i] / 255;
      const terr = la * (1 - ic) + 0.4 * sh;
      let seaf = 1 - la - 0.4 * sh;
      if (seaf < 0) seaf = 0;
      const b = lb[i];
      const Lval = useNpp ? npp[i] / 255 : latF[Lo + b];
      const w = landW * terr * Lval + seaW * seaf * latF[Mo + b] * (1 + sb * sh) + iceW * la * ic;
      out[i] += a * w * m;
    }
    return;
  }
  const snowball = t > 635 && t < 720;
  const snow = snowball ? 0.2 : 1;
  const lpia = t >= 260 && t <= 340;
  const hirn = t === 445;
  for (let i = 0; i < n; i++) {
    if (age[i] < t) continue;
    const m = mult ? mult[i] : 1;
    if (m === 0) continue;
    const b = lb[i];
    let w;
    if (oceanic[i]) {
      w = seaW * latF[Mo + b] * snow;
    } else {
      const isIce = iceStart[i] / 10 > t || snowball || (lpia && b > 55) || (hirn && b > 60);
      w = isIce ? iceW : landW * latF[Lo + b] + seaW * shelfW * latF[Mo + b] * snow;
    }
    out[i] += a * w * m;
  }
}

function weightAt(c, k, i) {
  const tmp = new Float64Array(1);
  // Einzelwert über dieselbe Formel (für Punktabfragen)
  const t = steps[k];
  const a = c.a[k];
  if (a === 0) return 0;
  const m = c.mult ? c.mult[i] : 1;
  if (m === 0) return 0;
  const b = k === 0 ? lat0bin[i] : latBins[Math.min(k, latBins.length - 1)][i];
  const Lo = rowOffset(c.landFn, k), Mo = rowOffset(c.seaFn, k);
  let w;
  if (k === 0) {
    const la = land[i] / 255, ic = ice[i] / 255, sh = shelf[i] / 255;
    const terr = la * (1 - ic) + 0.4 * sh;
    const seaf = Math.max(0, 1 - la - 0.4 * sh);
    const Lval = c.landFn === 0 || c.landFn === 1 ? npp[i] / 255 : latF[Lo + b];
    w = c.landW * terr * Lval + c.seaW * seaf * latF[Mo + b] * (1 + c.shelfBoost * sh) + c.iceW * la * ic;
  } else {
    if (age[i] < t) return 0;
    const snowball = t > 635 && t < 720;
    const snow = snowball ? 0.2 : 1;
    if (oceanic[i]) w = c.seaW * latF[Mo + b] * snow;
    else {
      const isIce = iceStart[i] / 10 > t || snowball || (t >= 260 && t <= 340 && b > 55) || (t === 445 && b > 60);
      w = isIce ? c.iceW : c.landW * latF[Lo + b] + c.seaW * c.shelfW * latF[Mo + b] * snow;
    }
  }
  tmp[0] = a * w * m;
  return tmp[0];
}

function C0(c) {
  if (!c.C0) {
    const f = new Float32Array(n);
    for (let k = 0; k < K; k++) addContrib(c, k, f, 1);
    c.C0 = f;
  }
  return c.C0;
}

function yAt(c, t) {
  return interpGrid(GT, c.Y, t);
}

function rateAt(c, t) {
  return interpGrid(GT, c.R, t);
}

// ------------------------------------------------------------ Zustand für schnelles Scrubben
let cache = { key: "", k: -1, base: null };

function baseFor(ids, k) {
  const key = ids.join(",");
  const comps = ids.map((id) => deep.get(id));
  if (cache.key === key && cache.base) {
    if (cache.k === k) return cache.base;
    const b = cache.base;
    if (k < cache.k) {
      for (const c of comps) for (let kk = k + 1; kk <= cache.k; kk++) addContrib(c, kk, b, 1);
    } else {
      for (const c of comps) for (let kk = cache.k + 1; kk <= k; kk++) addContrib(c, kk, b, -1);
    }
    cache.k = k;
    return b;
  }
  const b = new Float32Array(n);
  for (const c of comps) {
    if (k < K / 3) {
      const z = C0(c);
      for (let i = 0; i < n; i++) b[i] += z[i];
      for (let kk = 0; kk <= k; kk++) addContrib(c, kk, b, -1);
    } else {
      for (let kk = k + 1; kk < K; kk++) addContrib(c, kk, b, 1);
    }
  }
  cache = { key, k, base: b };
  return b;
}

function deepField(ids, T, mode) {
  const k = intervalOf(T);
  const out = new Float32Array(n);
  if (!ids.length) return out;
  if (mode === "cum") {
    const b = baseFor(ids, k);
    out.set(b);
    for (const id of ids) {
      const c = deep.get(id);
      const yl = yAt(c, LO[k]), yh = yAt(c, HI[k]);
      if (yh <= yl) continue;
      const f = (yh - yAt(c, Math.min(Math.max(T, LO[k]), HI[k]))) / (yh - yl);
      if (f > 0) addContrib(c, k, out, f);
    }
    for (let i = 0; i < n; i++) if (out[i] < 0) out[i] = 0;
  } else {
    for (const id of ids) {
      const c = deep.get(id);
      const deaths = (yAt(c, HI[k]) - yAt(c, LO[k]));
      if (deaths <= 0) continue;
      const r = rateAt(c, T); // Tote pro Jahr
      if (r > 0) addContrib(c, k, out, r / deaths);
    }
  }
  return out;
}

function recentCoef(ids, T, mode) {
  const coef = new Float32Array(14 * 4);
  const ty = T * 1e6;
  const kind = mode === "cum" ? "A" : "Q";
  for (const id of ids) {
    for (const s of recentSeries.get(id) || []) {
      if (s.kind !== kind) continue;
      const z = Z[s.r][s.p];
      if (!(z > 0)) continue;
      const v = interpGrid(RT, s.data, ty);
      if (v > 0) coef[s.r * 4 + s.p] += v / z;
    }
  }
  return coef;
}

function recentAt(coef, q) {
  const r = regQ[q];
  let v = 0;
  for (let p = 0; p < 4; p++) {
    const c = coef[r * 4 + p];
    if (c) v += c * decodeLUT[pat[p][q]];
  }
  return v;
}

function recentAgg1deg(coef) {
  // Mittelwert der 0,25°-Zellen je 1°-Zelle
  const out = new Float32Array(n);
  let any = false;
  for (let i = 0; i < 56; i++) if (coef[i]) any = true;
  if (!any) return out;
  for (let qr = 0; qr < 720; qr++) {
    const r = qr >> 2;
    for (let qc = 0; qc < 1440; qc++) {
      const v = recentAt(coef, qr * 1440 + qc);
      if (v) out[r * 360 + (qc >> 2)] += v / 16;
    }
  }
  return out;
}

function percentile(sorted, p) {
  if (!sorted.length) return 0;
  const i = Math.min(sorted.length - 1, Math.max(0, Math.round(p * (sorted.length - 1))));
  return sorted[i];
}

function combined(msg) {
  const T = msg.T;
  const dF = deepField(msg.deep, T, msg.mode);
  const coef = recentCoef(msg.recent, T, msg.mode);
  const rA = recentAgg1deg(coef);
  const comb = new Float32Array(n);
  for (let i = 0; i < n; i++) comb[i] = dF[i] + rA[i];
  return { dF, coef, comb };
}

function compute(msg) {
  const { dF, coef, comb } = combined(msg);
  const T = msg.T;
  const logs = [];
  let exist = 0, zero = 0, total = 0;
  const area = cellAreas();
  for (let i = 0; i < n; i++) {
    if (age[i] < T && T > 0) continue;
    exist += area[Math.floor(i / 360)];
    const v = comb[i];
    total += v * area[Math.floor(i / 360)];
    if (v > 0) logs.push(Math.log10(v));
    else zero += area[Math.floor(i / 360)];
  }
  logs.sort((a, b) => a - b);
  const deepLog = new Float32Array(n);
  for (let i = 0; i < n; i++) deepLog[i] = dF[i] > 0 ? Math.log10(dF[i]) : -99;
  return {
    deepLog, coef,
    lo: percentile(logs, 0.05), hi: percentile(logs, 0.998), max: logs.length ? logs[logs.length - 1] : 0,
    minPos: logs.length ? logs[0] : 0,
    zeroShare: exist > 0 ? zero / exist : 0, totalShown: total,
  };
}

let _areas;
function cellAreas() {
  if (!_areas) {
    _areas = new Float64Array(180);
    const R = 6371;
    for (let r = 0; r < 180; r++) {
      const la1 = ((90 - r) * Math.PI) / 180, la0 = ((89 - r) * Math.PI) / 180;
      _areas[r] = R * R * (Math.PI / 180) * (Math.sin(la1) - Math.sin(la0));
    }
  }
  return _areas;
}

function extremes(msg) {
  const { comb } = combined(msg);
  const T = msg.T;
  const idx = [];
  for (let i = 0; i < n; i++) if ((T <= 0 || age[i] >= T) && comb[i] > 0) idx.push(i);
  idx.sort((a, b) => comb[b] - comb[a]);
  const pick = (list) => {
    const res = [];
    for (const i of list) {
      const la = 89.5 - Math.floor(i / 360), lo = -179.5 + (i % 360);
      if (res.some((r) => angDist(r.lat, r.lon, la, lo) < 12)) continue;
      res.push({ i, lat: la, lon: lo, v: comb[i] });
      if (res.length >= 6) break;
    }
    return res;
  };
  return { top: pick(idx), bottom: pick(idx.slice().reverse()) };
}

function angDist(a1, o1, a2, o2) {
  const r = Math.PI / 180;
  const c = Math.sin(a1 * r) * Math.sin(a2 * r) + Math.cos(a1 * r) * Math.cos(a2 * r) * Math.cos((o1 - o2) * r);
  return (Math.acos(Math.max(-1, Math.min(1, c))) * 180) / Math.PI;
}

function point(msg) {
  // Aufschlüsselung je Kategorie an Krustenstück i (1°) und Feinzelle q (0,25°)
  const { i, q, T, mode, cats } = msg;
  const k = intervalOf(T);
  const res = [];
  for (const cat of cats) {
    let v = 0;
    for (const id of cat.deep) {
      const c = deep.get(id);
      if (mode === "cum") {
        for (let kk = k + 1; kk < K; kk++) v += weightAt(c, kk, i);
        const yl = yAt(c, LO[k]), yh = yAt(c, HI[k]);
        if (yh > yl) v += ((yh - yAt(c, Math.min(Math.max(T, LO[k]), HI[k]))) / (yh - yl)) * weightAt(c, k, i);
      } else {
        const deaths = yAt(c, HI[k]) - yAt(c, LO[k]);
        if (deaths > 0) v += (rateAt(c, T) / deaths) * weightAt(c, k, i);
      }
    }
    if (cat.recent.length) v += recentAt(recentCoef(cat.recent, T, mode), q);
    res.push({ id: cat.id, v });
  }
  return { res, age: age[i], oceanic: !!oceanic[i], land: land[i] / 255, ice: ice[i] / 255, region: region[i] };
}

self.onmessage = (e) => {
  const m = e.data;
  try {
    if (m.type === "init") {
      init(m);
      self.postMessage({ type: "ready" });
    } else if (m.type === "compute") {
      const r = compute(m);
      self.postMessage({ type: "computed", id: m.id, ...r }, [r.deepLog.buffer]);
    } else if (m.type === "extremes") {
      self.postMessage({ type: "extremes", id: m.id, ...extremes(m) });
    } else if (m.type === "point") {
      self.postMessage({ type: "point", id: m.id, ...point(m) });
    }
  } catch (err) {
    self.postMessage({ type: "error", id: m.id, message: String(err && err.stack || err) });
  }
};
