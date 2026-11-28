"""Schritt 4: Das Todesmodell – Kategorien, Zeitverläufe, räumliche Gewichte, Export für die App.

Zwei Teilmodelle:
  * „Tiefenzeit“ (1°-Krustenstücke, Plattenbewegung): alles außer Menschen und Nutztieren.
    Tote einer Kategorie in einem 5-Mio.-Jahres-Intervall werden auf die damals existierende
    Kruste verteilt – gewichtet nach Lebensraum (Land/Meer/Eis), Paläobreite (Klima) und Region.
    Der Anteil, der auf heute verschwundene (subduzierte) Ozeankruste fiel, wird mitgerechnet,
    aber nicht angezeigt.
  * „Jüngste Zeit“ (0,25°-Raster, heutige Positionen): Menschen, Nutztiere, Hühner.
    Tote je Zeit x Weltregion x Verteilungsmuster.

Alle Zahlen sind grobe Größenordnungs-Schätzungen; Quellen und Annahmen stehen in CATS.
"""
import csv
import json
import os

import numpy as np

from geo import RAW, BUILD, PUBLIC, EARTH_AREA_KM2, R_EARTH_KM, save_json

# ============================================================== Zeitachse Tiefenzeit
STEPS = np.concatenate([np.arange(0, 1001, 5.0), np.arange(1100, 4001, 100.0)])
K = len(STEPS)
LO = np.empty(K)
HI = np.empty(K)
for k, t in enumerate(STEPS):
    if t <= 1000:
        LO[k], HI[k] = max(0.0, t - 2.5), t + 2.5
    else:
        LO[k], HI[k] = t - 50, t + 50
HI[200] = 1050.0
GLACIAL_SHELF = 0.4  # Anteil der Zeit, in der Schelfe während der Eiszeiten trocken lagen

# Feines Zeitgitter (Mio. Jahre) für globale Kurven
GT = np.concatenate([[0.0], np.logspace(-6, np.log10(4050), 1500)])

# ============================================================== Klima-Zustand
# Treibhaus-Index g: 0 = Eishaus (heute), 1 = Treibhaus (Kreide/Eozän). Grob nach
# gängigen Rekonstruktionen der globalen Mitteltemperatur (z. B. Scotese et al. 2021).
G_TABLE = [(0, 0.0), (2.6, 0.15), (5, 0.35), (15, 0.45), (34, 0.55), (40, 0.8), (56, 1.0), (66, 0.9),
           (90, 1.0), (145, 0.75), (200, 0.8), (252, 1.0), (260, 0.5), (280, 0.1), (340, 0.15), (360, 0.6),
           (440, 0.65), (445, 0.2), (450, 0.8), (520, 0.9), (540, 0.6), (630, 0.5), (640, 0.0),
           (720, 0.0), (730, 0.5), (4050, 0.5)]


def greenhouse(t):
    xs, ys = zip(*G_TABLE)
    return np.interp(t, xs, ys)


def lat_tables():
    """Breitenfunktionen je Zeitschritt (Index |Breite| 0..90), quantisiert auf 8 Bit."""
    phi = np.radians(np.arange(91, dtype=float))
    s2 = np.sin(phi) ** 2
    tabs = {k: np.zeros((K, 91)) for k in ["land", "warmland", "sea", "warmsea", "flat"]}
    for k, t in enumerate(STEPS):
        g = greenhouse(t)
        dT = 42 - 20 * g
        T = 27 + 3 * g - dT * s2
        fT = np.clip((T + 10) / 30, 0, 1) ** 0.7
        d = np.degrees(phi)
        fP = 0.25 + 0.75 * np.clip(np.exp(-(d / 14) ** 2) + 0.6 * np.exp(-((d - 48) / 14) ** 2), 0, 1)
        land = fT * fP
        warm = np.clip((T - 5) / 15, 0, 1)
        sea = 0.5 + 0.35 * np.exp(-(d / 7) ** 2) + 0.45 * np.exp(-((d - 52) / 13) ** 2) - 0.25 * np.exp(-((d - 25) / 9) ** 2)
        icehouse = 1 - min(1.0, g / 0.5)
        sea = sea * (1 - 0.7 * icehouse * np.clip((d - 62) / 15, 0, 1))
        Tsea = 28 + 2 * g - (26 - 12 * g) * s2
        warmsea = sea * np.clip((Tsea - 10) / 10, 0, 1)
        if t > 1000:
            land = warm = sea = warmsea = np.ones(91)
        tabs["land"][k] = land / max(land.max(), 1e-9)
        tabs["warmland"][k] = land * warm / max((land * warm).max(), 1e-9)
        tabs["sea"][k] = sea / sea.max()
        tabs["warmsea"][k] = warmsea / max(warmsea.max(), 1e-9)
        tabs["flat"][k] = 1.0
    q = {k: np.round(np.clip(v, 0, 1) * 255).astype(np.uint8) for k, v in tabs.items()}
    return q, {k: v.astype(np.float64) / 255.0 for k, v in q.items()}


LAT_FNS = ["land", "warmland", "sea", "warmsea", "flat"]

# ============================================================== Hilfen für Zeitverläufe


def pw(points):
    """Stückweise lineare Funktion aus (t, Wert)-Paaren, außerhalb 0."""
    return sorted(points)


def integral_pw(points, a, b):
    """∫_a^b f(t) dt für stückweise lineare f (Einheit von t)."""
    if b <= a:
        return 0.0
    xs = np.array([p[0] for p in points], float)
    ys = np.array([p[1] for p in points], float)
    lo, hi = max(a, xs[0]), min(b, xs[-1])
    if hi <= lo:
        return 0.0
    grid = np.unique(np.concatenate([[lo, hi], xs[(xs > lo) & (xs < hi)]]))
    vals = np.interp(grid, xs, ys)
    return float(np.trapezoid(vals, grid))


def cumulative_young(points, ts, scale=1.0):
    """Y(t) = ∫_0^t f – Tote jünger als t (t aufsteigend)."""
    out = np.zeros(len(ts))
    acc = 0.0
    prev = 0.0
    for i, t in enumerate(ts):
        acc += integral_pw(points, prev, t) * scale
        out[i] = acc
        prev = t
    return out


# ============================================================== Kategorien
# Raten in Toten pro Jahr; Zeitpunkte in Mio. Jahren vor heute.
# land/sea: Gewicht und Breitenfunktion; shelf: Faktor für Flachmeere auf Kontinentalkruste;
# region: Gewichte je Regionscode (siehe 01_tracers.REGIONS); box: [lonMin, lonMax, latMin, latMax] (heute)

R = {n: i for i, n in enumerate(["Ozean", "Afrika", "Vorderasien", "Zentralasien", "Südasien", "Ostasien",
                                  "Südostasien", "Nordasien", "Europa", "Nordamerika", "Mittelamerika",
                                  "Südamerika", "Ozeanien", "Antarktis"])}


def regions(*names, default=0.0):
    w = [default] * 14
    for n in names:
        w[R[n]] = 1.0
    return w


DEEP = []  # Komponenten des Tiefenzeit-Modells


def comp(id, rate, land=(0, "land"), sea=(0, "sea"), shelf=1.0, ice=0.0, shelf_boost=0.0,
         region=None, box=None, sites=None):
    """box: [lonMin, lonMax, latMin, latMax, weicher Rand in Grad] oder eine Liste solcher Boxen.
    sites: Fundstellen [lon, lat, sigma in Grad]; das Gewicht fällt um jede Fundstelle glockenförmig ab."""
    if box is not None and isinstance(box[0], (int, float)):
        box = [box]
    DEEP.append(dict(id=id, rate=pw(rate), land_w=land[0], land_fn=land[1], sea_w=sea[0], sea_fn=sea[1],
                     shelf_w=shelf, ice_w=ice, shelf_boost=shelf_boost, region=region, box=box, sites=sites))


def box_weight(lon, lat, boxes):
    """Gewicht 0..1: 1 innerhalb einer Box, linear abfallend über den weichen Rand."""
    w = np.zeros(len(lon))
    for b in boxes:
        x0, x1, y0, y1 = b[:4]
        tp = b[4] if len(b) > 4 else 0
        if x1 <= 180:
            dx = np.maximum(np.maximum(x0 - lon, lon - x1), 0)
        else:
            inside = (lon >= x0) | (lon <= x1 - 360)
            dx = np.where(inside, 0, np.minimum(lon - (x1 - 360), x0 - lon))
        dy = np.maximum(np.maximum(y0 - lat, lat - y1), 0)
        d = np.maximum(dx, dy)
        bw = (d <= 0).astype(float) if tp <= 0 else np.clip(1 - d / tp, 0, 1)
        w = np.maximum(w, bw)
    return w


def site_weight(lon, lat, sites):
    """Gewicht 0..1 um Fundstellen: Gauß-Glocke mit Breite sigma (Großkreis-Grad), ab 3 sigma null."""
    w = np.zeros(len(lon))
    la, lo = np.radians(lat), np.radians(lon)
    for x, y, sg in sites:
        yr = np.radians(y)
        cosd = np.sin(la) * np.sin(yr) + np.cos(la) * np.cos(yr) * np.cos(lo - np.radians(x))
        d = np.degrees(np.arccos(np.clip(cosd, -1.0, 1.0)))
        w = np.maximum(w, np.where(d <= 3 * sg, np.exp(-0.5 * (d / sg) ** 2), 0.0))
    return w


# --- Mikroorganismen: Gesamtzahl je ~3×10^39 (Crockford et al. 2023: 10^39–10^40)
#     Verlauf ~ Primärproduktion: Archaikum gering, Proterozoikum mittel, Phanerozoikum hoch,
#     an Land vor den Landpflanzen nur Mikrobenmatten.
MICRO_TOTAL = 3e39
micro_sea = [(0, 1.0), (540, 1.0), (560, 0.4), (800, 0.4), (820, 0.2), (2400, 0.2), (2450, 0.07), (3800, 0.07)]
micro_land = [(0, 1.0), (400, 1.0), (470, 0.05), (3200, 0.05), (3200.01, 0.0)]
_ms = integral_pw(micro_sea, 0, 4000) * 1e6 * 0.7
_ml = integral_pw(micro_land, 0, 4000) * 1e6 * 0.3
_d0 = MICRO_TOTAL / (_ms + _ml)
comp("mikroben_meer", [(t, v * 0.7 * _d0) for t, v in micro_sea], sea=(1, "sea"), shelf=0.6, ice=0.02)
comp("mikroben_land", [(t, v * 0.3 * _d0) for t, v in micro_land], land=(1, "land"), ice=0.02)

# --- Bäume: heute 3,04 Bio. (Crowther et al. 2015), vor dem Menschen ~5,6 Bio.;
#     natürliche Sterblichkeit ~1,5 %/Jahr -> ~8×10^10 pro Jahr; ab ~385 Mio. J. (erste Wälder)
comp("baeume", [(0, 8.4e10), (350, 8.4e10), (385, 0.0)], land=(1, "land"))

# --- Landgliederfüßer (Insekten, Milben, Springschwänze, Spinnen …): ~1×10^19 Bodengliederfüßer
#     (Rosenberg et al. 2023) + oberirdische; mittlere Lebensdauer ~0,3 Jahre
comp("gliederfuesser", [(0, 4e19), (380, 4e19), (420, 0.0)], land=(1, "warmland"))
# --- Ameisen: ~2×10^16 (Schultheiss et al. 2022); Arbeiterinnen ~1 Jahr; ab ~140 Mio. J., häufig ab ~50
comp("ameisen", [(0, 2e16), (45, 2e16), (100, 2e15), (140, 0.0)], land=(1, "warmland"))
# --- Fadenwürmer: ~4,4×10^20 im Boden (van den Hoogen et al. 2019) + ähnlich viele im Meeresboden
#     (Annahme); Lebensdauer ~1 Monat
comp("nematoden_land", [(0, 4.4e21), (380, 4.4e21), (430, 0.0)], land=(1, "land"))
comp("nematoden_meer", [(0, 4.0e21), (500, 4.0e21), (545, 0.0)], sea=(1, "flat"), shelf=1.0)
# --- Krebstiere im Meer (v. a. Ruderfußkrebse): ~3×10^20 (Annahme aus ~1 Gt C Meeres-Gliederfüßern,
#     Bar-On et al. 2018), Lebensdauer ~2 Monate
comp("krebstiere", [(0, 2e21), (480, 2e21), (520, 0.0)], sea=(1, "sea"), shelf=0.8, shelf_boost=0.5)
# --- Fische: ~5×10^15 (aus ~0,7 Gt C Fischbiomasse, v. a. kleine Tiefseefische); Larven nicht mitgezählt
comp("fische", [(0, 5e15), (100, 5e15), (250, 3e15), (420, 1.5e15), (520, 1e14), (530, 0.0)],
     land=(0.004, "land"), sea=(1, "sea"), shelf=1.0, shelf_boost=1.0)
# --- Megalodon (Otodus megalodon, ~23–3,6 Mio. J.): angenommen ~30 000 Tiere, Lebenserwartung ~25 J.
comp("megalodon", [(3.6, 1200), (23, 1200)], sea=(1, "warmsea"), shelf=1.0, shelf_boost=1.0)
# --- Trilobiten (521–252 Mio. J.): Höhepunkt ~10^12 Tote/Jahr (sehr unsicher), danach Rückgang
comp("trilobiten", [(252, 2e10), (360, 5e10), (420, 2e11), (430, 1e12), (510, 1e12), (521, 0.0)],
     sea=(1, "warmsea"), shelf=2.0)
# --- Ammoniten (~409–66 Mio. J.): ~1,5×10^11 Tote/Jahr in guten Zeiten, Einbrüche bei Massenaussterben
comp("ammoniten", [(66, 1.5e11), (196, 1.5e11), (201, 2e10), (245, 1e11), (252, 1e10), (260, 1e11),
                   (380, 1e11), (409, 0.0)], sea=(1, "sea"), shelf=1.5)
# --- Amphibien: angenommen ~5×10^11 Tiere, Lebensdauer ~2 J.; ab ~370 Mio. J.
comp("amphibien", [(0, 2.5e11), (360, 2.5e11), (370, 0.0)], land=(1, "warmland"))
# --- Reptilien (ohne Dinosaurier und Vögel): angenommen ~5×10^11, Lebensdauer ~3 J.; ab ~315 Mio. J.
comp("reptilien", [(0, 1.7e11), (310, 1.7e11), (315, 0.0)], land=(1, "warmland"), sea=(0.03, "warmsea"))
# --- Dinosaurier (ohne Vögel, 233–66 Mio. J.): angenommen ~3×10^9 gleichzeitig lebende Tiere
#     (inkl. Jungtiere), mittlere Lebensdauer ~4 J.; in der Trias noch selten
comp("dinosaurier", [(66, 7.5e8), (201, 7.5e8), (205, 1.5e8), (233, 0.0)], land=(1, "land"))
# --- T. rex: 2,5 Mrd. insgesamt (Marshall et al. 2021), ~68,4–66,0 Mio. J., West-Nordamerika (Laramidia)
comp("trex", [(66.0, 2.5e9 / 2.4e6), (68.4, 2.5e9 / 2.4e6)], land=(1, "flat"),
     region=regions("Nordamerika"), box=[-128, -100, 28, 62, 3])
# --- Vögel (wild): ~5×10^10 (Callaghan et al. 2021), Lebensdauer ~2 J.; ab ~150 Mio. J.
comp("voegel", [(0, 2.5e10), (50, 2.5e10), (66, 2.5e9), (150, 2.5e9), (150.01, 0.0)],
     land=(1, "land"), sea=(0.05, "sea"))
# --- Säugetiere (wild): ~10^11 Tiere (v. a. Nagetiere, Fledermäuse; vgl. Greenspoon et al. 2023),
#     Lebensdauer ~1 J.; im Erdmittelalter klein und weniger zahlreich
comp("saeuger", [(0, 1e11), (56, 1e11), (66, 3e10), (210, 3e10), (210.01, 0.0)],
     land=(1, "land"), sea=(0.02, "sea"))
# --- Mammuts (Gattung Mammuthus): Bestände angenommen; Lebenserwartung ~22 J.
comp("mammut_afrika", [(1.5, 0), (2.0, 4500), (3.0, 9100), (5.0, 9100), (5.01, 0)], land=(1, "flat"),
     region=regions("Afrika"))
comp("mammut_eurasien", [(0.004, 0), (0.0045, 25), (0.011, 25), (0.015, 2500), (0.02, 27300), (0.8, 27300),
                         (0.85, 13600), (3.2, 13600), (3.21, 0)], land=(1, "flat"),
     region=regions("Europa", "Nordasien", "Zentralasien", "Vorderasien", "Ostasien", "Nordamerika"), box=[-12, 230, 30, 77])
comp("mammut_amerika", [(0.010, 0), (0.013, 13600), (0.8, 13600), (0.85, 6800), (1.5, 6800), (1.51, 0)],
     land=(1, "flat"), region=regions("Nordamerika", "Mittelamerika"), box=[-130, -50, 15, 72])
# --- Säbelzahnkatzen (Machairodontinae, ~16 Mio. J. – 10 000 J.): angenommen ~100 000 Tiere,
#     Lebenserwartung ~8 J.
comp("saebel_altewelt", [(0.03, 0), (0.035, 7500), (16, 7500), (16.01, 0)], land=(1, "land"),
     region=regions("Afrika", "Europa", "Vorderasien", "Zentralasien", "Südasien", "Ostasien", "Südostasien", "Nordasien"))
comp("saebel_nordamerika", [(0.010, 0), (0.011, 3750), (12, 3750), (12.01, 0)], land=(1, "land"),
     region=regions("Nordamerika", "Mittelamerika"))
comp("saebel_suedamerika", [(0.010, 0), (0.011, 1250), (2.5, 1250), (2.51, 0)], land=(1, "land"),
     region=regions("Südamerika"))

# --- Menschenarten und Vormenschen-Gattungen
#     Tote/Jahr = gleichzeitig Lebende ÷ Lebenserwartung (grobe Annahmen, siehe export.py).
#     Verteilt um die Fundstellen: Gauß-Glocke mit Breite sigma, ab 3 sigma null (Fundstellen [lon, lat]).
def around(points, sigma):
    return [[x, y, sigma] for x, y in points]


# Neandertaler: ~20 000 Ind. (Schätzungen 5 000–70 000), LE 20 J., ~300 000–40 000 J. vor heute
comp("neandertaler", [(0.039, 0), (0.040, 1000), (0.30, 1000)], land=(1, "land"),
     sites=around([(6.95, 51.23),      # Neandertal (Feldhofer Grotte)
                   (4.67, 50.48),      # Spy
                   (-3.45, 53.20),     # Pontnewydd
                   (1.0, 44.95),       # La Ferrassie, Le Moustier, La Chapelle-aux-Saints
                   (-5.35, 36.13),     # Gibraltar
                   (-5.33, 43.38),     # El Sidrón
                   (-8.6, 39.5),       # Almonda, Portugal
                   (13.08, 41.23),     # Grotta Guattari, Circeo
                   (16.55, 40.83),     # Altamura
                   (15.87, 46.16),     # Krapina, Vindija
                   (16.75, 49.40),     # Kůlna
                   (34.2, 44.95),      # Kiik-Koba, Krim
                   (40.0, 44.17),      # Mezmaiskaja, Kaukasus
                   (35.0, 32.6),       # Kebara, Amud, Tabun
                   (44.2, 36.83),      # Shanidar
                   (67.3, 38.2),       # Teshik-Tash
                   (83.0, 51.4)],      # Chagyrskaja, Okladnikov (Altai)
                  4.0))
# Homo erectus: ~25 000, LE 18, ~1,9 Mio.–110 000 J.
comp("erectus", [(0.11, 1389), (1.9, 1389)], land=(1, "land"),
     sites=around([(27.73, -26.0),     # Drimolen, Swartkrans (ältester H. erectus, 2,04 Mio.)
                   (35.35, -2.99),     # Olduvai
                   (36.0, 4.0),        # Turkana-Becken („Turkana-Junge“)
                   (40.5, 10.4),       # Middle Awash (Daka)
                   (0.35, 35.42),      # Tighennif, Algerien
                   (-7.6, 33.6),       # Casablanca (Thomas Quarry)
                   (35.55, 32.68),     # Ubeidiya
                   (44.34, 41.33),     # Dmanisi
                   (77.9, 22.85),      # Hathnora, Narmada-Tal
                   (101.87, 25.68),    # Yuanmou
                   (109.2, 34.2),      # Lantian
                   (115.92, 39.69),    # Zhoukoudian („Peking-Mensch“)
                   (118.2, 31.7),      # Hexian
                   (111.0, -7.4)],     # Java: Sangiran, Trinil, Ngandong
                  5.0))
# Denisova: ~15 000 Ind., LE 20 J., ~300 000–25 000 J. vor heute
comp("denisova", [(0.025, 750), (0.30, 750)], land=(1, "land"),
     sites=around([(84.68, 51.40),     # Denisova-Höhle, Altai
                   (102.57, 35.45),    # Baishiya-Karsthöhle, Tibet
                   (126.63, 45.75),    # Harbin
                   (119.6, 23.5),      # Penghu-Kanal, Taiwan
                   (103.41, 20.21)],   # Tam Ngu Hao 2, Laos
                  5.0))
# Homo heidelbergensis: ~30 000, LE 18, ~600 000–200 000 J. (Britannica)
comp("heidelbergensis", [(0.2, 1667), (0.6, 1667)], land=(1, "land"),
     sites=around([(8.80, 49.34),      # Mauer bei Heidelberg
                   (-0.71, 50.86),     # Boxgrove
                   (2.75, 42.81),      # Caune de l'Arago, Tautavel
                   (13.51, 41.55),     # Ceprano
                   (23.16, 40.37),     # Petralona
                   (40.5, 10.4),       # Bodo, Middle Awash
                   (35.1, -3.0),       # Ndutu
                   (28.45, -14.44),    # Kabwe (Broken Hill)
                   (18.15, -33.08)],   # Elandsfontein
                  6.0))
# Homo antecessor: ~5 000, LE 18, ~1,2–0,8 Mio. J.
comp("antecessor", [(0.8, 278), (1.2, 278)], land=(1, "land"),
     sites=around([(-3.52, 42.35),     # Gran Dolina, Atapuerca
                   (1.53, 52.82)],     # Happisburgh (Fußspuren)
                  4.0))
# Homo habilis/rudolfensis: ~15 000, LE 16, ~2,4–1,5 Mio. J.
comp("habilis", [(1.5, 938), (2.4, 938)], land=(1, "land"), region=regions("Afrika"),
     sites=around([(40.98, 11.43),     # Ledi-Geraru (ältester Homo, 2,8 Mio.)
                   (40.58, 11.10),     # Hadar
                   (36.0, 4.5),        # Omo und Turkana-Becken
                   (35.35, -2.99),     # Olduvai
                   (33.9, -10.0),      # Uraha, Malawi
                   (27.73, -26.02)],   # Sterkfontein
                  4.0))
# Homo floresiensis: ~2 000, LE 20, ~700 000–50 000 J., nur Flores
comp("floresiensis", [(0.05, 100), (0.7, 100)], land=(1, "flat"), region=regions("Südostasien"), box=[119.5, 123.5, -9.2, -8.0])
# Homo luzonensis: ~1 500, LE 20, ~700 000–50 000 J., nur Luzon
comp("luzonensis", [(0.05, 75), (0.7, 75)], land=(1, "flat"), region=regions("Südostasien"), box=[119.5, 124.5, 12.5, 18.7])
# Homo naledi: ~5 000, LE 18, Annahme ~500 000–230 000 J.
comp("naledi", [(0.23, 278), (0.5, 278)], land=(1, "land"), region=regions("Afrika"),
     sites=around([(27.73, -26.02)], 2.5))   # Rising-Star-Höhle
# Australopithecus: ~50 000 (mehrere Arten), LE 15, ~4,2–2,0 Mio. J.
comp("australopithecus", [(2.0, 3333), (4.2, 3333)], land=(1, "land"), region=regions("Afrika"),
     sites=around([(36.07, 2.32),      # Kanapoi (A. anamensis)
                   (40.58, 11.10),     # Hadar („Lucy“)
                   (36.0, 3.8),        # Turkana-Becken
                   (35.20, -3.23),     # Laetoli
                   (18.5, 16.0),       # Koro Toro, Tschad (A. bahrelghazali)
                   (24.75, -27.62),    # Taung
                   (27.73, -26.02),    # Sterkfontein, Malapa
                   (29.18, -24.15)],   # Makapansgat
                  5.0))
# Paranthropus: ~30 000, LE 15, ~2,6–1,2 Mio. J.
comp("paranthropus", [(1.2, 2000), (2.6, 2000)], land=(1, "land"), region=regions("Afrika"),
     sites=around([(36.0, 4.5),        # Omo und Turkana-Becken („Black Skull“)
                   (37.43, 5.35),      # Konso
                   (35.35, -2.99),     # Olduvai („Nussknacker-Mensch“)
                   (33.9, -10.0),      # Malema, Malawi
                   (27.73, -26.0)],    # Swartkrans, Kromdraai, Drimolen
                  4.0))
# Ardipithecus, Orrorin, Sahelanthropus: ~20 000, LE 15, ~7,2–4,4 Mio. J.
comp("ardipithecus", [(4.4, 1333), (7.2, 1333)], land=(1, "land"), region=regions("Afrika"),
     sites=around([(40.5, 10.45),      # Middle Awash und Gona („Ardi“)
                   (35.88, 0.88),      # Tugen Hills (Orrorin)
                   (17.48, 16.25)],    # Toros-Menalla, Tschad (Sahelanthropus)
                  4.0))

# ============================================================== Jüngste Zeit (Menschen usw.)
RT = np.concatenate([[0.0], np.logspace(0, np.log10(2.2e6), 460)])  # Jahre vor 2026
YEAR_NOW = 2026
PATTERNS = ["habit", "rural", "modern", "pastoral"]

# PRB (Kaneda & Haub 2022): Geburten zwischen Stichjahren; Tote = Geburten - Bevölkerungszuwachs
PRB = [(-190000, 0.0004e9), (-100000, 0.0004e9), (-50000, 0.002e9), (-8000, 0.005e9), (1, 0.300e9),
       (1200, 0.450e9), (1650, 0.500e9), (1750, 0.795e9), (1850, 1.265e9), (1900, 1.656e9),
       (1950, 2.499e9), (2000, 6.149e9), (2010, 6.986e9), (2022, 7.9635e9), (2026, 8.27e9)]
PRB_BIRTHS = {(-190000, -50000): 7.8561e9, (-50000, -8000): 1.13779e9, (-8000, 1): 46.02533e9,
              (1, 1200): 26.59134e9, (1200, 1650): 12.78200e9, (1650, 1750): 3.17193e9,
              (1750, 1850): 4.04624e9, (1850, 1900): 2.90024e9, (1900, 1950): 3.39020e9,
              (1950, 2000): 6.06499e9, (2000, 2010): 1.36400e9, (2010, 2022): 1.69028e9,
              (2022, 2026): 0.53e9}


def pop_human(year):
    """Weltbevölkerung (exponentiell zwischen Stichjahren)."""
    ys = np.array([p[0] for p in PRB], float)
    ps = np.array([p[1] for p in PRB], float)
    year = np.asarray(year, float)
    return np.exp(np.interp(year, ys, np.log(ps)))


def human_death_rate_table():
    """Tote pro Jahr auf feinem Jahresgitter (Jahre n. Chr.), periodengetreu nach PRB."""
    years = np.concatenate([np.linspace(-190000, -50000, 2000), np.linspace(-50000, -8000, 800),
                            np.linspace(-8000, 1, 1600), np.linspace(1, 2026, 4000)])
    years = np.unique(years)
    rate = np.zeros_like(years)
    P = pop_human(years)
    total = 0.0
    for (a, b), births in PRB_BIRTHS.items():
        dP = pop_human(b) - pop_human(a)
        deaths = births - dP
        m = (years >= a) & (years <= b)
        integ = np.trapezoid(P[m], years[m])
        rate[m] = P[m] * deaths / integ
        total += deaths
    return years, rate, total


def interp_shares(t_bp, table):
    """table: Liste (t_bp, {region: anteil}) – lineare Interpolation der Anteile."""
    ts = [x[0] for x in table]
    out = np.zeros(14)
    if t_bp >= ts[-1]:
        for r, v in table[-1][1].items():
            out[R[r]] = v
        return out
    if t_bp <= ts[0]:
        for r, v in table[0][1].items():
            out[R[r]] = v
        return out
    j = np.searchsorted(ts, t_bp)
    t0, t1 = ts[j - 1], ts[j]
    f = (t_bp - t0) / (t1 - t0)
    a, b = np.zeros(14), np.zeros(14)
    for r, v in table[j - 1][1].items():
        a[R[r]] = v
    for r, v in table[j][1].items():
        b[R[r]] = v
    return a * (1 - f) + b * f


# Ausbreitung des Homo sapiens vor Beginn der HYDE-Daten (Annahmen nach gängiger Chronologie)
SAPIENS_EARLY = [
    (13000, {"Afrika": .38, "Vorderasien": .07, "Südasien": .12, "Südostasien": .08, "Ostasien": .09, "Zentralasien": .02,
             "Nordasien": .02, "Europa": .06, "Ozeanien": .05, "Nordamerika": .06, "Mittelamerika": .02, "Südamerika": .03}),
    (16000, {"Afrika": .5, "Vorderasien": .06, "Südasien": .13, "Südostasien": .08, "Ostasien": .08, "Zentralasien": .02,
             "Nordasien": .02, "Europa": .06, "Ozeanien": .045, "Nordamerika": .005}),
    (30000, {"Afrika": .5, "Vorderasien": .06, "Südasien": .13, "Südostasien": .08, "Ostasien": .08, "Zentralasien": .02,
             "Nordasien": .02, "Europa": .06, "Ozeanien": .05}),
    (45000, {"Afrika": .6, "Vorderasien": .07, "Südasien": .12, "Südostasien": .08, "Ostasien": .05, "Zentralasien": .01,
             "Europa": .03, "Ozeanien": .04}),
    (60000, {"Afrika": .8, "Vorderasien": .05, "Südasien": .08, "Südostasien": .05, "Ozeanien": .02}),
    (70000, {"Afrika": .95, "Vorderasien": .03, "Südasien": .02}),
    (72000, {"Afrika": 1.0}),
]
SAPIENS_EARLY = sorted(SAPIENS_EARLY)

HYDE_CONT = {"Africa": [R["Afrika"]], "Asia": [R["Vorderasien"], R["Zentralasien"], R["Südasien"], R["Ostasien"], R["Südostasien"]],
             "Europe": [R["Europa"], R["Nordasien"]], "North and Central America": [R["Nordamerika"], R["Mittelamerika"]],
             "Oceania": [R["Ozeanien"]], "South America": [R["Südamerika"]]}


def load_hyde():
    rows = list(csv.DictReader(open(f"{RAW}/owid/Global Population by Region with projections - HYDE (2016) & UN (2017).csv")))
    col = "Combined historial and projected population by region (HYDE & UN)"
    data = {}
    for r in rows:
        v = r[col] or r["Global Population by Region (HYDE (2016) and UN (2017))"]
        if v:
            data.setdefault(r["Entity"], []).append((int(r["Year"]), float(v)))
    return {k: sorted(v) for k, v in data.items()}


def load_livestock():
    rows = list(csv.DictReader(open(f"{RAW}/owid/Livestock counts - HYDE & FAO (2017).csv")))
    keys = ["Buffalo", "Cattle", "Goats", "Pigs", "Sheep"]
    out = {}
    for r in rows:
        tot = 0.0
        for k in keys:
            col = [c for c in r if c.startswith(k)][0]
            tot += float(r[col] or 0)
        out.setdefault(r["Entity"], []).append((int(r["Year"]), tot))
    return {k: sorted(v) for k, v in out.items()}


def main():
    trc = np.load(f"{BUILD}/tracers.npz", allow_pickle=True)
    pal = np.load(f"{BUILD}/paleo.npz")
    rots = np.load(f"{BUILD}/rotations.npz")
    pat = np.load(f"{BUILD}/patterns.npz")
    n = len(trc["lat"])
    area = trc["area"]
    oceanic = trc["oceanic"]
    age = trc["age"]
    land, ice, shelf, npp = trc["land"], trc["ice"], trc["shelf"], trc["npp"]
    region = trc["region"].astype(int)
    lat0, lon0 = trc["lat"], trc["lon"]
    ice_start = trc["ice_start"]
    # Paläobreiten aus den quantisierten Quaternionen (genau wie in der App)
    Qq = np.round(np.clip(rots["Q"], -1, 1) * 32767) / 32767
    v0 = np.stack([np.cos(np.radians(trc["lat"])) * np.cos(np.radians(trc["lon"])),
                   np.cos(np.radians(trc["lat"])) * np.sin(np.radians(trc["lon"])), np.sin(np.radians(trc["lat"]))], -1)
    plat = np.zeros((201, n))
    for kk in range(201):
        q = Qq[rots["pidx"], kk]
        w, u = q[:, :1], q[:, 1:]
        tt = 2 * np.cross(u, v0)
        pv = v0 + w * tt + np.cross(u, tt)
        nrm = np.linalg.norm(pv, axis=1)
        plat[kk] = np.degrees(np.arcsin(np.clip(pv[:, 2] / nrm, -1, 1)))

    latq, lat = lat_tables()

    # Quantisierte Eingangsgrößen (so wie die App sie bekommt)
    q8 = lambda a: np.round(np.clip(a, 0, 1) * 255) / 255
    landq, iceq, shelfq, nppq = q8(land), q8(ice), q8(shelf), q8(npp)
    ageq = np.float32(age)

    # Sphärische Fläche je |Breite|-Band (beide Hemisphären)
    b = np.radians(np.arange(92, dtype=float))
    band = 2 * 2 * np.pi * R_EARTH_KM ** 2 * (np.sin(b[1:]) - np.sin(b[:-1]))  # 91 Bänder

    def latbin(k):
        kk = min(k, 200)
        src = plat[kk] if k > 0 else lat0
        return np.minimum(np.floor(np.abs(src) + 0.5).astype(int), 90)

    def ice_rule(k, lb):
        t = STEPS[k]
        r = ice_start > t
        if 635 < t < 720:
            r = np.ones(n, bool)
        if 260 <= t <= 340:
            r = r | (lb > 55)
        if t == 445:
            r = r | (lb > 60)
        return r

    def weights(c, k):
        t = STEPS[k]
        lb = latbin(k)
        Lf = lat[c["land_fn"]][k][lb]
        Mf = lat[c["sea_fn"]][k][lb]
        if k == 0:
            terr = landq * (1 - iceq) + GLACIAL_SHELF * shelfq
            seaf = np.clip(1 - landq - GLACIAL_SHELF * shelfq, 0, 1)
            icef = landq * iceq
            Lval = nppq if c["land_fn"] in ("land", "warmland") else Lf
            w = c["land_w"] * terr * Lval + c["sea_w"] * seaf * Mf * (1 + c["shelf_boost"] * shelfq) + c["ice_w"] * icef
        else:
            snow = 0.2 if 635 < t < 720 else 1.0
            ic = ice_rule(k, lb)
            w_cont = c["land_w"] * Lf + c["sea_w"] * c["shelf_w"] * Mf * snow
            w_oc = c["sea_w"] * Mf * snow
            w = np.where(oceanic, w_oc, np.where(ic, c["ice_w"], w_cont))
        if c["region"] is not None:
            w = w * np.array(c["region"])[region]
        if c["box"] is not None:
            w = w * box_weight(lon0, lat0, c["box"])
        if c["sites"] is not None:
            w = w * site_weight(lon0, lat0, c["sites"])
        w = w * (ageq >= t)
        return w

    def lost_weight(c, k):
        """Gewicht der heute verschwundenen (subduzierten) Ozeankruste."""
        if c["sea_w"] == 0 or k == 0 or c["region"] is not None or c["box"] is not None or c["sites"] is not None:
            return 0.0
        t = STEPS[k]
        lb = latbin(k)
        exist = ageq >= t
        have = np.bincount(lb[exist], weights=area[exist], minlength=91)
        lost = np.clip(band - have, 0, None)
        snow = 0.2 if 635 < t < 720 else 1.0
        return float((lost * c["sea_w"] * lat[c["sea_fn"]][k] * snow).sum())

    comps_out = []
    present_totals = {}
    for c in DEEP:
        deaths_k = np.array([integral_pw(c["rate"], LO[k], HI[k]) * 1e6 for k in range(K)])
        total = deaths_k.sum()
        a = np.zeros(K)
        shown = 0.0
        field = np.zeros(n)
        for k in range(K):
            if deaths_k[k] <= 0:
                continue
            w = weights(c, k)
            W = (w * area).sum() + lost_weight(c, k)
            if W <= 0:
                continue
            a[k] = deaths_k[k] / W
            field += a[k] * w
        shown = (field * area).sum()
        Y = cumulative_young(c["rate"], GT, scale=1e6)
        rate_gt = np.interp(GT, [p[0] for p in c["rate"]], [p[1] for p in c["rate"]], left=0, right=0)
        comps_out.append(dict(id=c["id"], landW=c["land_w"], landFn=LAT_FNS.index(c["land_fn"]),
                              seaW=c["sea_w"], seaFn=LAT_FNS.index(c["sea_fn"]), shelfW=c["shelf_w"],
                              iceW=c["ice_w"], shelfBoost=c["shelf_boost"], region=c["region"], box=c["box"], sites=c["sites"],
                              a=[float(f"{x:.6g}") for x in a], logY=[round(float(np.log10(y)), 5) if y > 0 else -99 for y in Y],
                              logRate=[round(float(np.log10(r)), 5) if r > 0 else -99 for r in rate_gt],
                              total=float(total), shown=float(shown)))
        present_totals[c["id"]] = (total, shown, field)
        print(f"{c['id']:22s} gesamt {total:9.2e}  auf heutiger Kruste {shown / total * 100:5.1f} %  max/km² {field.max():.2e}")

    np.savez_compressed(f"{BUILD}/ref_fields.npz", **{k: v[2] for k, v in present_totals.items()})

    # ============================================================== Menschen & Co.
    hyde = load_hyde()
    regq = pat["region"].astype(int)
    areaq = pat["area"]
    P = {k: pat[k] for k in PATTERNS}
    Z = np.zeros((14, len(PATTERNS)))  # Integral der Muster je Region
    for j, k in enumerate(PATTERNS):
        Z[:, j] = np.bincount(regq.ravel(), weights=(P[k] * areaq).ravel(), minlength=14)

    years, hrate, htotal = human_death_rate_table()
    print("Homo sapiens Tote gesamt (Mrd.):", htotal / 1e9)

    def hyde_cont_pop(year):
        out = {}
        for cont, rows in hyde.items():
            ys, vs = zip(*rows)
            out[cont] = float(np.exp(np.interp(year, ys, np.log(np.maximum(vs, 1)))))
        return out

    def sapiens_mix(t_bp):
        """Musteranteile [habit, rural, modern, pastoral] für Menschen zur Zeit t (Jahre vor 2026)."""
        year = YEAR_NOW - t_bp
        if t_bp > 11000:
            return np.array([1, 0, 0, 0.0])
        if t_bp > 6000:
            f = (11000 - t_bp) / 5000
            return np.array([1 - 0.9 * f, 0.85 * f, 0.05 * f, 0])
        if year < 1800:
            return np.array([0.1, 0.8, 0.1, 0])
        if year < 1950:
            f = (year - 1800) / 150
            return np.array([0.1 * (1 - f), 0.8 - 0.15 * f, 0.1 + 0.25 * f, 0])
        f = (year - 1950) / 76
        return np.array([0, 0.65 - 0.35 * f, 0.35 + 0.35 * f, 0])

    def regional_split(cont_pops, mix):
        """Verteilt Kontinentanteile auf Unterregionen nach Musterintegral (gemischt)."""
        tot = sum(cont_pops.values())
        sh = np.zeros(14)
        for cont, regs in HYDE_CONT.items():
            zr = np.array([(Z[r] * mix).sum() for r in regs])
            if zr.sum() <= 0:
                continue
            sh[regs] += cont_pops[cont] / tot * zr / zr.sum()
        return sh

    HYDE_START_BP = YEAR_NOW + 10000

    def sapiens_shares(t_bp):
        mix = sapiens_mix(t_bp)
        if t_bp >= 13000:
            return interp_shares(t_bp, SAPIENS_EARLY), mix
        hy = regional_split(hyde_cont_pop(max(YEAR_NOW - t_bp, -10000)), mix)
        if t_bp > HYDE_START_BP - 1000:  # sanfter Übergang 13 000 -> 11 026 Jahre vor heute
            f = (13000 - t_bp) / (13000 - (HYDE_START_BP - 1000))
            return (1 - f) * interp_shares(13000, SAPIENS_EARLY) + f * hy, mix
        return hy, mix

    def rate_sapiens(t_bp):
        return float(np.interp(YEAR_NOW - t_bp, years, hrate, left=0, right=0))

    def human_pop_total(t_bp):
        return float(pop_human(YEAR_NOW - t_bp))

    livestock = load_livestock()
    LS_MAP = {"Africa": [R["Afrika"]], "Asia": HYDE_CONT["Asia"], "Europe": HYDE_CONT["Europe"],
              "Canada": [R["Nordamerika"]], "United States": [R["Nordamerika"]],
              "Central America": [R["Mittelamerika"]], "South America": [R["Südamerika"]], "Oceania": [R["Ozeanien"]]}

    def k_livestock(t_bp):
        year = YEAR_NOW - t_bp
        return float(np.interp(year, [-8500, -6000, -3000, 1800, 1961, 2023, 2026],
                               [0, 0.08, 0.15, 0.15, 0.33, 0.40, 0.40], left=0, right=0.40))

    def americas_oceania_factor(t_bp, reg):
        year = YEAR_NOW - t_bp
        if reg in (R["Nordamerika"], R["Mittelamerika"], R["Südamerika"]):
            return float(np.interp(year, [1490, 1500, 1650], [0.05, 0.05, 1.0]))
        if reg == R["Ozeanien"]:
            return float(np.interp(year, [1780, 1788, 1850], [0.02, 0.02, 1.0]))
        return 1.0

    def livestock_shares(t_bp):
        year = YEAR_NOW - t_bp
        if year >= 1890:
            yr = min(year, 2014)
            sh = np.zeros(14)
            for ent, regs in LS_MAP.items():
                ys, vs = zip(*livestock[ent])
                v = float(np.interp(yr, ys, vs))
                zr = np.array([Z[r][3] for r in regs])
                sh[regs] += v * zr / max(zr.sum(), 1e-12)
            return sh / sh.sum()
        hs, mix = sapiens_shares(t_bp)
        sh = hs * np.array([americas_oceania_factor(t_bp, r) for r in range(14)])
        return sh / max(sh.sum(), 1e-12)

    def k_chicken(t_bp):
        year = YEAR_NOW - t_bp
        if year >= 1961:
            return 2.15 * np.exp(0.0244 * (year - 1961))
        return float(np.interp(year, [-1600, 0, 1900, 1940, 1961], [0.0, 0.15, 0.4, 0.9, 2.15], left=0))

    CHICKEN_MULT = {"Nordamerika": 3.0, "Mittelamerika": 1.5, "Südamerika": 2.8, "Europa": 1.4, "Ozeanien": 2.8,
                    "Vorderasien": 1.2, "Ostasien": 1.0, "Südostasien": 0.9, "Südasien": 0.35, "Zentralasien": 0.5,
                    "Nordasien": 1.3, "Afrika": 0.3}

    def chicken_avail(t_bp, reg):
        year = YEAR_NOW - t_bp
        asia = (R["Südostasien"], R["Ostasien"], R["Südasien"])
        if reg in asia:
            return float(np.interp(year, [-1650, -1000], [0, 1]))
        if reg in (R["Vorderasien"], R["Europa"], R["Zentralasien"]):
            return float(np.interp(year, [-1000, -500], [0, 1]))
        if reg == R["Afrika"]:
            return float(np.interp(year, [-800, 0], [0, 1]))
        if reg in (R["Nordamerika"], R["Mittelamerika"], R["Südamerika"]):
            return float(np.interp(year, [1495, 1600], [0, 1]))
        if reg == R["Ozeanien"]:
            return float(np.interp(year, [1000, 1300, 1788, 1850], [0, 0.2, 0.2, 1]))
        if reg == R["Nordasien"]:
            return float(np.interp(year, [1500, 1700], [0, 1]))
        return 0.0

    def chicken_shares(t_bp):
        hs, mix = sapiens_shares(t_bp)
        year = YEAR_NOW - t_bp
        m = np.ones(14)
        if year >= 1940:
            f = min(1.0, (year - 1940) / 21)
            for r, v in CHICKEN_MULT.items():
                m[R[r]] = 1 + (v - 1) * f
        sh = hs * m * np.array([chicken_avail(t_bp, r) for r in range(14)])
        return sh / max(sh.sum(), 1e-12)

    RECENT = []

    def recent(id, rate_fn, share_fn, mix_fn, t_start):
        """Tabellen A (kumuliert ab Beginn bis t) und Q (Rate) je Region×Muster auf RT."""
        ts = RT[RT <= t_start * 1.0001]
        fine = np.unique(np.concatenate([np.logspace(0, np.log10(t_start), 6000), [0.0, 0.5], RT[RT <= t_start]]))
        rates = np.array([rate_fn(t) for t in fine])
        shs = np.array([np.outer(share_fn(t), mix_fn(t)) for t in fine])  # (nf, 14, 4)
        dens = rates[:, None, None] * shs
        # Kumuliert von alt nach jung: A(t) = ∫_t^start
        seg = 0.5 * (dens[1:] + dens[:-1]) * np.diff(fine)[:, None, None]
        older = np.concatenate([np.cumsum(seg[::-1], axis=0)[::-1], np.zeros((1, 14, 4))])  # Tote älter als fine[i]
        A = np.zeros((len(RT), 14, 4))
        Q = np.zeros((len(RT), 14, 4))
        for i, t in enumerate(RT):
            if t > t_start:
                continue
            j = np.searchsorted(fine, t)
            j = min(j, len(fine) - 1)
            A[i] = older[j]
            Q[i] = dens[j]
        total = older[0].sum()
        RECENT.append(dict(id=id, A=A, Q=Q, total=total))
        print(f"{id:22s} gesamt {total:9.2e}")

    recent("sapiens", rate_sapiens, lambda t: sapiens_shares(t)[0], sapiens_mix, 192026)
    recent("nutztiere", lambda t: human_pop_total(t) * k_livestock(t), livestock_shares,
           lambda t: np.array([0, 0.4, 0, 0.6]), 10600)
    recent("huehner", lambda t: human_pop_total(t) * k_chicken(t) * (0.08 if YEAR_NOW - t < -1000 else 1.0),
           chicken_shares, lambda t: np.array([0, 0.5, 0.5, 0.0]), 3700)

    # ============================================================== Export
    from export import export_all
    export_all(trc, rots, latq, comps_out, RECENT, Z, areaq, regq, STEPS, LO, HI, GT, RT, PATTERNS)


if __name__ == "__main__":
    main()
