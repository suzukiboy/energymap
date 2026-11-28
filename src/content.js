// Inhalte: Zeitskala, Erdzeitalter, Ereignisse, besondere Orte, Klima-Index.

export const YEAR_NOW = 2026;

// Zeitachse: stückweise logarithmisch, damit Urzeit, Dinosaurier, Eiszeit und Geschichte Platz haben.
// [Schieberposition 0..1, Jahre vor heute]
const BREAKS = [
  [0.0, 4.0e9],
  [0.1, 5.41e8],
  [0.4, 6.6e7],
  [0.55, 2.58e6],
  [0.72, 1.17e4],
  [0.9, 226],
  [1.0, 0],
];

export function yearsAt(s) {
  s = Math.min(1, Math.max(0, s));
  for (let i = 1; i < BREAKS.length; i++) {
    const [s1, y1] = BREAKS[i];
    const [s0, y0] = BREAKS[i - 1];
    if (s <= s1) {
      const f = (s - s0) / (s1 - s0);
      const l0 = Math.log10(y0 + 1), l1 = Math.log10(y1 + 1);
      return Math.pow(10, l0 + (l1 - l0) * f) - 1;
    }
  }
  return 0;
}

export function posOf(years) {
  for (let i = 1; i < BREAKS.length; i++) {
    const [s1, y1] = BREAKS[i];
    const [s0, y0] = BREAKS[i - 1];
    if (years >= y1) {
      const l0 = Math.log10(y0 + 1), l1 = Math.log10(y1 + 1);
      return s0 + ((Math.log10(years + 1) - l0) / (l1 - l0)) * (s1 - s0);
    }
  }
  return 1;
}

// Erdzeitalter (Jahre vor heute) in den Farben der internationalen geologischen Zeittafel
export const ERAS = [
  ["Archaikum", 4.0e9, 2.5e9, "#F0047F"],
  ["Proterozoikum", 2.5e9, 538.8e6, "#F73563"],
  ["Kambrium", 538.8e6, 485.4e6, "#7FA056"],
  ["Ordovizium", 485.4e6, 443.8e6, "#009270"],
  ["Silur", 443.8e6, 419.2e6, "#B3E1B6"],
  ["Devon", 419.2e6, 358.9e6, "#CB8C37"],
  ["Karbon", 358.9e6, 298.9e6, "#67A599"],
  ["Perm", 298.9e6, 251.9e6, "#F04028"],
  ["Trias", 251.9e6, 201.4e6, "#812B92"],
  ["Jura", 201.4e6, 145e6, "#34B2C9"],
  ["Kreide", 145e6, 66e6, "#7FC64E"],
  ["Paläogen", 66e6, 23.03e6, "#FD9A52"],
  ["Neogen", 23.03e6, 2.58e6, "#FFE619"],
  ["Pleistozän (Eiszeitalter)", 2.58e6, 11700, "#FFF2AE"],
  ["Holozän", 11700, 0, "#FEF2E0"],
];

export function eraAt(years) {
  for (const e of ERAS) if (years <= e[1] && years >= e[2]) return e[0];
  return years > 4.0e9 ? "Hadaikum" : "Holozän";
}

export const EVENTS = [
  [3.8e9, "Erste Lebensspuren"],
  [2.4e9, "Große Sauerstoffkatastrophe"],
  [6.6e8, "Schneeball-Erde"],
  [5.388e8, "Kambrische Explosion: die Tiere erscheinen"],
  [4.45e8, "Massenaussterben am Ende des Ordoviziums"],
  [3.72e8, "Massenaussterben im Devon"],
  [2.519e8, "Größtes Massenaussterben (Perm/Trias)"],
  [2.33e8, "Erste Dinosaurier"],
  [2.014e8, "Massenaussterben Trias/Jura"],
  [1.8e8, "Pangäa zerbricht"],
  [6.6e7, "Asteroid: Ende der Dinosaurier"],
  [2.6e6, "Das Eiszeitalter beginnt"],
  [3.0e5, "Homo sapiens tritt auf"],
  [2.1e4, "Höhepunkt der letzten Kaltzeit"],
  [1.17e4, "Ende der Eiszeit, Beginn des Ackerbaus"],
  [5300, "Erste Städte und Schrift"],
  [2026, "Zeitenwende"],
  [226, "Industrialisierung"],
  [76, "Massentierhaltung"],
];

export const TICKS = [
  [4e9, "4 Mrd."], [2e9, "2 Mrd."], [1e9, "1 Mrd."], [5e8, "500 Mio."], [2.5e8, "250 Mio."],
  [1.5e8, "150 Mio."], [1e8, "100 Mio."], [6.6e7, "66 Mio."], [3e7, "30 Mio."], [1e7, "10 Mio."],
  [3e6, "3 Mio."], [1e6, "1 Mio."], [3e5, "300 000"], [1e5, "100 000"], [3e4, "30 000"],
  [1.17e4, "10 000 v. Chr."], [5026, "3000 v. Chr."], [2026, "Jahr 0"], [1026, "1000"], [526, "1500"],
  [226, "1800"], [126, "1900"], [76, "1950"], [0, "heute"],
];

// Treibhaus-Index (0 = Eishaus wie heute, 1 = Treibhaus) – identisch mit pipeline/04_model.py
const G_TABLE = [[0, 0.0], [2.6, 0.15], [5, 0.35], [15, 0.45], [34, 0.55], [40, 0.8], [56, 1.0], [66, 0.9],
  [90, 1.0], [145, 0.75], [200, 0.8], [252, 1.0], [260, 0.5], [280, 0.1], [340, 0.15], [360, 0.6],
  [440, 0.65], [445, 0.2], [450, 0.8], [520, 0.9], [540, 0.6], [630, 0.5], [640, 0.0], [720, 0.0], [730, 0.5], [4050, 0.5]];

export function greenhouse(tMa) {
  for (let i = 1; i < G_TABLE.length; i++) {
    const [t1, g1] = G_TABLE[i];
    const [t0, g0] = G_TABLE[i - 1];
    if (tMa <= t1) return g0 + ((g1 - g0) * (tMa - t0)) / (t1 - t0);
  }
  return 0.5;
}

// Besondere Orte (heutige Koordinaten). Die Marker wandern mit ihrer Platte.
export const POIS = [
  { name: "Ostpazifischer Rücken", lat: -12, lon: -110.5,
    text: "Hier entsteht laufend neuer Meeresboden, schneller als fast überall sonst. Auf so junger Erdkruste ist kaum etwas gestorben: Es gibt sie einfach noch nicht lange." },
  { name: "Surtsey (Island)", lat: 63.3, lon: -20.6,
    text: "Die Vulkaninsel tauchte 1963 aus dem Meer auf. An Land ist hier erst seit gut 60 Jahren überhaupt etwas gestorben; das ist zu klein für die 1°-Karte, aber ein echter Ort fast ohne Tote." },
  { name: "Pilbara (Australien)", lat: -21.0, lon: 119.6,
    text: "Hier liegen einige der ältesten Lebensspuren der Erde: rund 3,5 Mrd. Jahre alte Mikrobenmatten (Stromatolithen). Kaum ein Ort trägt so lange Tote in sich." },
  { name: "Hell Creek (Montana)", lat: 47.6, lon: -106.9,
    text: "Berühmte Fundstelle von Tyrannosaurus rex und Triceratops aus den letzten Jahrtausenden der Dinosaurier." },
  { name: "Chicxulub (Mexiko)", lat: 21.3, lon: -89.5,
    text: "Der Einschlagkrater des Asteroiden, der vor 66 Mio. Jahren das Ende der Dinosaurier einleitete." },
  { name: "Wrangelinsel", lat: 71.2, lon: -179.4,
    text: "Hier lebten die letzten Mammuts. Sie starben vor rund 4 000 Jahren aus, als in Ägypten schon Pyramiden standen." },
  { name: "Rancho La Brea (Los Angeles)", lat: 34.06, lon: -118.36,
    text: "In den Asphaltgruben blieben über die Jahrtausende Tiere stecken, darunter mehr als tausend Säbelzahnkatzen (Smilodon)." },
  { name: "Point Nemo", lat: -48.88, lon: -123.39,
    text: "Der landfernste Punkt der Erde. Hier sind kaum Menschen gestorben; ausgediente Raumstationen wie die Mir wurden in dieser Gegend versenkt." },
  { name: "Antarktis", lat: -80, lon: 30,
    text: "Seit etwa 34 Mio. Jahren unter Eis. Davor wuchsen hier Wälder, und im Erdmittelalter lebten auch Dinosaurier in der Antarktis." },
  { name: "Gangesebene", lat: 25.5, lon: 83.0,
    text: "Eine der am längsten und dichtesten besiedelten Gegenden der Welt. Hier sind besonders viele Menschen gestorben." },
  { name: "Doggerland (Nordsee)", lat: 54.6, lon: 2.8,
    text: "Bis vor rund 8 000 Jahren war hier Land. Fischer ziehen bis heute Mammutknochen und Steinzeit-Werkzeuge aus dem Meer." },
  { name: "Hadar (Äthiopien)", lat: 11.1, lon: 40.58,
    text: "Fundort von „Lucy“, einem rund 3,2 Mio. Jahre alten Skelett der Vormenschen-Art Australopithecus afarensis." },
  { name: "Liang Bua (Flores)", lat: -8.53, lon: 120.46,
    text: "In dieser Höhle wurde 2003 der „Hobbit“ Homo floresiensis gefunden, ein nur rund einen Meter großer Mensch." },
  { name: "Denisova-Höhle (Altai)", lat: 51.4, lon: 84.68,
    text: "Aus einem Fingerknochen aus dieser Höhle wurde 2010 eine bis dahin unbekannte Menschenform bestimmt: der Denisova-Mensch." },
  { name: "Burgess-Schiefer (Kanada)", lat: 51.43, lon: -116.47,
    text: "Weltberühmte Fossilien weichhäutiger Meerestiere aus dem Kambrium, rund 508 Mio. Jahre alt." },
];
