// Zahlen und Zeiten auf Deutsch (lange Skala: Million, Milliarde, Billion, Billiarde …)
import { YEAR_NOW, eraAt } from "./content.js";

const NAMES = [
  [1e42, "Septillion", "Septillionen"],
  [1e39, "Sextilliarde", "Sextilliarden"],
  [1e36, "Sextillion", "Sextillionen"],
  [1e33, "Quintilliarde", "Quintilliarden"],
  [1e30, "Quintillion", "Quintillionen"],
  [1e27, "Quadrilliarde", "Quadrilliarden"],
  [1e24, "Quadrillion", "Quadrillionen"],
  [1e21, "Trilliarde", "Trilliarden"],
  [1e18, "Trillion", "Trillionen"],
  [1e15, "Billiarde", "Billiarden"],
  [1e12, "Billion", "Billionen"],
  [1e9, "Mrd.", "Mrd."],
  [1e6, "Mio.", "Mio."],
];

const nf = (d) => new Intl.NumberFormat("de-DE", { maximumFractionDigits: d, minimumFractionDigits: 0 });

export function fmtNum(x, opts = {}) {
  if (!isFinite(x) || x <= 0) return "0";
  if (x < 1e6) {
    if (x < 0.01) return nf(4).format(x);
    if (x < 1) return nf(2).format(x);
    if (x < 100) return nf(x < 10 ? 1 : 0).format(x);
    return nf(0).format(Math.round(x / (x < 1e4 ? 1 : 100)) * (x < 1e4 ? 1 : 100));
  }
  for (const [v, sg, pl] of NAMES) {
    if (x >= v) {
      const m = x / v;
      const s = nf(m < 10 ? 1 : 0).format(m);
      const unit = m < 1.05 && !opts.plural ? sg : pl;
      return `${s} ${unit}`;
    }
  }
  return nf(0).format(x);
}

const SUP = { "-": "⁻", 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹" };
export function fmtSci(x) {
  if (!isFinite(x) || x <= 0) return "0";
  const e = Math.floor(Math.log10(x));
  const m = x / Math.pow(10, e);
  const exp = String(e).split("").map((c) => SUP[c]).join("");
  return `${nf(1).format(m)} × 10${exp}`;
}

export function fmtDensity(x) {
  if (!isFinite(x) || x <= 0) return "nichts";
  if (x < 1) {
    const per = 1 / x;
    return `1 auf ${fmtNum(per)} km²`;
  }
  return `${fmtNum(x)} pro km²`;
}

export function fmtYearsAgo(years) {
  const y = Math.max(0, years);
  let main;
  if (y < 0.5) main = "heute";
  else if (y < 1.5) main = "vor 1 Jahr";
  else if (y < 1e6) main = `vor ${nf(0).format(roundNice(y))} Jahren`;
  else if (y < 1e9) main = `vor ${nf(y < 1e7 ? 1 : 0).format(y / 1e6)} Mio. Jahren`;
  else main = `vor ${nf(2).format(y / 1e9)} Mrd. Jahren`;
  let sub = eraAt(y);
  if (y < 15000) {
    const yr = Math.round(YEAR_NOW - y);
    sub = yr > 0 ? `${eraAt(y)}, um ${nf(0).format(roundNice(yr, true))} n. Chr.` : `${eraAt(y)}, um ${nf(0).format(roundNice(-yr + 1, true))} v. Chr.`;
    if (y < 0.5) sub = `${eraAt(y)}, ${YEAR_NOW}`;
  }
  return { main, sub };
}

function roundNice(v, year = false) {
  if (v < 100) return Math.round(v);
  if (v < 1000) return Math.round(v / (year ? 1 : 10)) * (year ? 1 : 10);
  if (v < 10000) return Math.round(v / 50) * 50;
  if (v < 100000) return Math.round(v / 500) * 500;
  return Math.round(v / 5000) * 5000;
}

export function fmtLat(lat) {
  return `${nf(1).format(Math.abs(lat))}° ${lat >= 0 ? "N" : "S"}`;
}
export function fmtLon(lon) {
  return `${nf(1).format(Math.abs(lon))}° ${lon >= 0 ? "O" : "W"}`;
}

export function fmtAgeMa(ma) {
  if (ma < 1) return `${nf(0).format(Math.round(ma * 1000) * 1000)} Jahre`;
  if (ma < 1000) return `${nf(0).format(ma)} Mio. Jahre`;
  return `${nf(1).format(ma / 1000)} Mrd. Jahre`;
}
