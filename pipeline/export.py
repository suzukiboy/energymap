"""Export der Modelldaten für die Web-App (public/data)."""
import base64
import os
import re

import numpy as np

from geo import PUBLIC, save_json

SRC = {
    "prb": ("Kaneda & Haub (PRB 2022): How Many People Have Ever Lived on Earth?",
            "https://www.prb.org/articles/how-many-people-have-ever-lived-on-earth/"),
    "hyde": ("HYDE 3.2 (Klein Goldewijk et al.), via Our World in Data",
             "https://github.com/owid/owid-datasets"),
    "fao": ("FAO-Schlachtzahlen, via Our World in Data",
            "https://ourworldindata.org/grapher/land-animals-slaughtered-for-meat"),
    "owid_chicken": ("Our World in Data: Hühner pro Person seit 1961",
                     "https://ourworldindata.org/data-insights/global-chicken-consumption-per-person-has-quadrupled-since-1961"),
    "marshall": ("Marshall et al. 2021, Science: Absolute abundance of Tyrannosaurus rex",
                 "https://doi.org/10.1126/science.abc8300"),
    "starrfelt": ("Starrfelt & Liow 2016: ~2000 Dinosaurierarten insgesamt",
                  "http://rstb.royalsocietypublishing.org/content/371/1691/20150219"),
    "crockford": ("Crockford et al. 2023, Current Biology: The geologic history of primary productivity",
                  "https://doi.org/10.1016/j.cub.2023.09.040"),
    "rosenberg": ("Rosenberg et al. 2023, Science Advances: Global number of terrestrial arthropods",
                  "https://doi.org/10.1126/sciadv.abq4049"),
    "schultheiss": ("Schultheiss et al. 2022, PNAS: The abundance of ants on Earth",
                    "https://doi.org/10.1073/pnas.2201550119"),
    "hoogen": ("van den Hoogen et al. 2019, Nature: Soil nematode abundance",
               "https://doi.org/10.1038/s41586-019-1418-6"),
    "crowther": ("Crowther et al. 2015, Nature: Mapping tree density at a global scale",
                 "https://doi.org/10.1038/nature14967"),
    "callaghan": ("Callaghan et al. 2021, PNAS: ~50 Mrd. Vögel",
                  "https://www.unsw.edu.au/newsroom/news/2021/05/from-avocet-to-zebra-finch--big-data-study-finds-more-than-50-bi"),
    "greenspoon": ("Greenspoon et al. 2023, PNAS: The global biomass of wild mammals",
                   "https://doi.org/10.1073/pnas.2204892120"),
    "baron": ("Bar-On, Phillips & Milo 2018, PNAS: The biomass distribution on Earth",
              "https://doi.org/10.1073/pnas.1711842115"),
    "bocquet": ("Bocquet-Appel & Degioanni 2013: Neanderthal Demographic Estimates (5 000–70 000)",
                "https://hal.archives-ouvertes.fr/hal-00922961"),
    "jorde": ("Huff et al. 2010 / Scientific American: frühe Menschen max. ~55 500",
              "https://www.scientificamerican.com/article/early-human-population-size-genetic-diversity/"),
    "nogues": ("Nogués-Bravo et al. 2008, PLoS Biology: Mammut-Dichten 0,1–4 pro km²",
               "https://doi.org/10.1371/journal.pbio.0060079"),
    "denisova": ("EarthSky: Denisova-Menschen lebten ~285 000 bis 25 000 Jahre vor heute",
                 "https://earthsky.org/earth/extinct-humans-denisovans-tibet/"),
    "naledi": ("Dirks et al. 2017, eLife: Homo naledi 335 000–236 000 Jahre alt",
               "https://elifesciences.org/articles/24231"),
    "hominins": ("Britannica: Zeittafel der menschlichen Vorfahren", "https://www.britannica.com/list/human-ancestors"),
    "irigoien": ("Irigoien et al. 2014: Biomasse der Tiefseefische",
                 "https://pmc.ncbi.nlm.nih.gov/articles/PMC3926006"),
}

C = []


def nobreak(text):
    """Tausendergruppen wie „20 000“ mit schmalem geschütztem Leerzeichen, damit sie nicht umbrechen."""
    while True:
        t = re.sub(r"(\d) (\d{3})(?!\d)", "\\1\u202f\\2", text)
        if t == text:
            return t
        text = t


def cat(id, name, icon, color, comps, rng, quality, info, src, parent=None, group=None, extinct=False):
    info = nobreak(info)
    C.append(dict(id=id, name=name, icon=icon, color=color, comps=comps, range=rng, quality=quality,
                  info=info, sources=[{"t": SRC[s][0], "u": SRC[s][1]} for s in src], parent=parent,
                  group=group, extinct=extinct))


D, Rc = "deep", "recent"
G0, G1, G2, G3, G4 = "Menschen und Vormenschen", "Nutztiere", "Wildtiere mit Wirbeln", "Wirbellose", "Pflanzen & Mikroben"

HOMO = ["sapiens", "neandertaler", "denisova", "heidelbergensis", "antecessor", "erectus", "habilis",
        "floresiensis", "luzonensis", "naledi"]
HOMO_COMPS = [(Rc, "sapiens"), (D, "neandertaler"), (D, "denisova"), (D, "heidelbergensis"), (D, "antecessor"),
              (D, "erectus"), (D, "habilis"), (D, "floresiensis"), (D, "luzonensis"), (D, "naledi")]

cat("homo", "Homo (Menschen)", "🧍", "#ff7a6b", HOMO_COMPS, [8e10, 1.4e11], "Schätzung",
    "Alle Arten der Gattung Homo zusammen. Fast alle Toten davon sind Homo sapiens; alle älteren Menschenarten "
    "zusammen kommen nach diesen Annahmen auf einige Milliarden.", ["prb"], group=G0)
cat("sapiens", "Homo sapiens (wir)", "🧑", "#ff7a6b", [(Rc, "sapiens")], [7e10, 1.15e11], "Schätzung",
    "Rund 117 Mrd. Menschen wurden seit etwa 190 000 v. Chr. geboren (PRB); abzüglich der heute "
    "Lebenden sind etwa 109 Mrd. gestorben. Die räumliche Verteilung folgt der Bevölkerungsgeschichte "
    "der Kontinente (HYDE) und innerhalb davon dem heutigen ländlichen Siedlungsmuster; vor der "
    "Landwirtschaft dem Lebensraum von Jägern und Sammlern (inkl. damals trockener Schelfe).",
    ["prb", "hyde"], parent="homo")
cat("neandertaler", "Neandertaler", "🪨", "#e3926f", [(D, "neandertaler")], [5e7, 1.2e9], "grobe Annahme",
    "Homo neanderthalensis. Annahme: ~20 000 Neandertaler gleichzeitig (Schätzungen 5 000–70 000), "
    "Lebenserwartung ~20 Jahre, 300 000 bis 40 000 Jahre vor heute in Europa und West-/Zentralasien, verteilt um rund 17 Fundstellen von Gibraltar bis zum Altai.",
    ["bocquet"], parent="homo", extinct=True)
cat("denisova", "Denisova-Mensch", "🏔️", "#d98a73", [(D, "denisova")], [3e7, 2e9], "grobe Annahme",
    "Asiatische Schwestergruppe der Neandertaler, bekannt aus dem Altai, aus Tibet, Nordchina, Taiwan und Laos, "
    "etwa 300 000 bis 25 000 Jahre vor heute. Annahme: ~15 000 gleichzeitig, Lebenserwartung ~20 Jahre, verteilt um diese Fundstellen. Erbgutspuren in heutigen Menschen deuten darauf hin, dass sie auch in Südostasien lebten.",
    ["denisova", "hominins"], parent="homo", extinct=True)
cat("heidelbergensis", "Homo heidelbergensis", "🪵", "#d0946a", [(D, "heidelbergensis")], [1e8, 5e9], "grobe Annahme",
    "Benannt nach dem Unterkiefer von Mauer bei Heidelberg; etwa 600 000 bis 200 000 Jahre vor heute in Afrika "
    "und Europa, gilt als möglicher Vorfahr von Neandertalern und uns. Annahme: ~30 000 gleichzeitig, "
    "Lebenserwartung ~18 Jahre, verteilt um Fundstellen wie Mauer, Boxgrove, Tautavel, Petralona, Bodo und Kabwe.", ["hominins"], parent="homo", extinct=True)
cat("antecessor", "Homo antecessor", "🦴", "#c98f72", [(D, "antecessor")], [1e7, 5e8], "grobe Annahme",
    "Aus der Sierra de Atapuerca in Spanien, etwa 1,2 Mio. bis 800 000 Jahre vor heute; einer der frühesten "
    "Menschen in Europa. Annahme: ~5 000 gleichzeitig, Lebenserwartung ~18 Jahre, verteilt um Atapuerca und "
    "Happisburgh in England, wo ähnlich alte Fußspuren gefunden wurden.", [], parent="homo", extinct=True)
cat("erectus", "Homo erectus", "🔥", "#c98b6b", [(D, "erectus")], [5e8, 1e10], "grobe Annahme",
    "Von etwa 1,9 Mio. bis 110 000 Jahre vor heute in Afrika und Asien, die letzten auf Java; der erste Mensch "
    "außerhalb Afrikas. Annahme: ~25 000 gleichzeitig, Lebenserwartung ~18 Jahre (die Genetik spricht für "
    "höchstens ~55 000 frühe Menschen). Verteilt um Fundstellen von Südafrika über Dmanisi in Georgien bis "
    "China und Java.", ["jorde", "hominins"], parent="homo", extinct=True)
cat("habilis", "Homo habilis", "🔨", "#bf8a70", [(D, "habilis")], [1e8, 4e9], "grobe Annahme",
    "Homo habilis und Homo rudolfensis, die frühesten Menschen (der älteste Homo-Fund ist ~2,8 Mio. Jahre alt), "
    "etwa 2,4 bis 1,5 Mio. Jahre vor heute in Ost- und Südafrika. Annahme: ~15 000 gleichzeitig, "
    "Lebenserwartung ~16 Jahre, verteilt um die Fundstellen in Äthiopien, Kenia, Tansania, Malawi und Südafrika.", ["hominins"], parent="homo", extinct=True)
cat("floresiensis", "Homo floresiensis („Hobbit“)", "🏝️", "#d6a07a", [(D, "floresiensis")], [1e7, 3e8], "grobe Annahme",
    "Rund einen Meter großer Mensch von der indonesischen Insel Flores, etwa 700 000 bis 50 000 Jahre vor heute. "
    "Annahme: auf der kleinen Insel ~2 000 gleichzeitig, Lebenserwartung ~20 Jahre.", ["hominins"], parent="homo", extinct=True)
cat("luzonensis", "Homo luzonensis", "🌴", "#d39d80", [(D, "luzonensis")], [5e6, 3e8], "grobe Annahme",
    "Von der philippinischen Insel Luzon; die Fossilien sind mindestens 50 000 Jahre alt, Steinwerkzeuge auf "
    "Luzon 709 000 Jahre. Annahme: ~1 500 gleichzeitig, 700 000 bis 50 000 Jahre vor heute.", [],
    parent="homo", extinct=True)
cat("naledi", "Homo naledi", "🕳️", "#c79a82", [(D, "naledi")], [1e7, 5e8], "grobe Annahme",
    "Aus der Rising-Star-Höhle in Südafrika: kleines Gehirn, aber die Fossilien sind nur 335 000 bis 236 000 "
    "Jahre alt. Annahme: die Art lebte ~500 000 bis 230 000 Jahre vor heute rund um die Höhle, ~5 000 gleichzeitig.",
    ["naledi"], parent="homo", extinct=True)
cat("australopithecus", "Australopithecus („Lucy“)", "🦶", "#b88866", [(D, "australopithecus")], [1e9, 3e10], "grobe Annahme",
    "Vormenschen-Gattung mit mehreren Arten, darunter „Lucy“ (A. afarensis), etwa 4,2 bis 2,0 Mio. Jahre vor heute "
    "in Ost- und Südafrika und im Tschad; sie gingen aufrecht, kletterten aber noch viel. Annahme: ~50 000 "
    "gleichzeitig, Lebenserwartung ~15 Jahre, verteilt um die Fundstellen von Kanapoi und Hadar bis Taung.", ["hominins"], group=G0, extinct=True)
cat("paranthropus", "Paranthropus", "🥜", "#a98468", [(D, "paranthropus")], [4e8, 1.5e10], "grobe Annahme",
    "Robuste Vormenschen mit riesigen Backenzähnen (P. boisei, der „Nussknacker-Mensch“), etwa 2,6 bis 1,2 Mio. "
    "Jahre vor heute in Ost- und Südafrika, zeitgleich mit den ersten Homo. Annahme: ~30 000 gleichzeitig, Lebenserwartung ~15 Jahre, "
    "verteilt um die Fundstellen in Äthiopien, Kenia, Tansania, Malawi und Südafrika.",
    ["hominins"], group=G0, extinct=True)
cat("ardipithecus", "Ardipithecus und frühere", "🌳", "#9c8a66", [(D, "ardipithecus")], [3e8, 2e10], "grobe Annahme",
    "Ardipithecus („Ardi“, 5,8–4,4 Mio. Jahre) und die noch älteren möglichen Vormenschen Orrorin (Kenia, "
    "~6 Mio. Jahre) und Sahelanthropus (Tschad, ~7 Mio. Jahre). Annahme: ~20 000 gleichzeitig, "
    "Lebenserwartung ~15 Jahre, verteilt um diese drei Fundgebiete.", ["hominins"], group=G0, extinct=True)

cat("nutztiere", "Nutztiere", "🐄", "#f2b84b", [(Rc, "nutztiere"), (Rc, "huehner")], [2e12, 4e12], "Schätzung",
    "Geschlachtete Säugetiere und Hühner seit Beginn der Landwirtschaft.", ["fao"], group=G1)
cat("nutzsaeuger", "Rinder, Schweine, Schafe, Ziegen", "🐖", "#f2b84b", [(Rc, "nutztiere")], [2e11, 8e11], "Schätzung",
    "Heute werden jährlich rund 3 Mrd. Säugetiere geschlachtet (FAO), 1961 waren es rund 1 Mrd. "
    "Davor angenommen: ~0,15 Schlachtungen pro Mensch und Jahr seit der Jungsteinzeit; regionale "
    "Verteilung ab 1890 nach HYDE-Viehbeständen.", ["fao", "hyde"], parent="nutztiere")
cat("huehner", "Hühner", "🐔", "#f7d26a", [(Rc, "huehner")], [1.8e12, 3e12], "Schätzung",
    "2023 wurden 76 Mrd. Hühner geschlachtet (FAO), 1961 rund 2 pro Mensch. Seit 1950 starben so mehr "
    "Hühner als je Menschen gelebt haben. Ohne getötete Küken und Legehennen.",
    ["fao", "owid_chicken"], parent="nutztiere")

cat("saeugetiere", "Säugetiere (wild)", "🐾", "#e8a87c", [(D, "saeuger")], [1e18, 1e20], "grobe Annahme",
    "Heute ~10^11 wilde Säugetiere, über 90 % davon Nagetiere und Fledermäuse; Lebensdauer ~1 Jahr. "
    "Seit ~210 Mio. Jahren, im Erdmittelalter klein und weniger zahlreich (Annahme 30 %).",
    ["greenspoon"], group=G2)
cat("mammuts", "Mammuts", "🦣", "#b07d62", [(D, "mammut_afrika"), (D, "mammut_eurasien"), (D, "mammut_amerika")],
    [1e10, 5e11], "grobe Annahme",
    "Gattung Mammuthus: vor ~5 Mio. Jahren in Afrika, ab ~3 Mio. Jahren in Eurasien, ab ~1,5 Mio. Jahren in "
    "Nordamerika; die letzten starben vor ~4 000 Jahren auf der Wrangelinsel. Annahme: bis zu ~1 Mio. "
    "Tiere gleichzeitig (Dichten 0,1–4/km² werden diskutiert), Lebenserwartung ~22 Jahre.",
    ["nogues"], parent="saeugetiere", extinct=True)
cat("saebelzahn", "Säbelzahnkatzen („Säbelzahntiger“)", "🐅", "#d9895b",
    [(D, "saebel_altewelt"), (D, "saebel_nordamerika"), (D, "saebel_suedamerika")], [2e10, 1e12], "grobe Annahme",
    "Machairodontinae (z. B. Smilodon, Homotherium) von ~16 Mio. bis ~10 000 Jahre vor heute in Afrika, "
    "Eurasien und Amerika. Annahme: ~100 000 Tiere gleichzeitig, Lebenserwartung ~8 Jahre.", [],
    parent="saeugetiere", extinct=True)
cat("voegel", "Vögel (wild)", "🐦", "#7cc6e8", [(D, "voegel")], [5e17, 1e19], "grobe Annahme",
    "Heute ~50 Mrd. wilde Vögel (Callaghan et al. 2021), Lebensdauer ~2 Jahre. Seit ~150 Mio. Jahren, "
    "vor dem Aussterben der Dinosaurier deutlich seltener.", ["callaghan"], group=G2)
cat("dinosaurier", "Dinosaurier (ohne Vögel)", "🦕", "#9bd36b", [(D, "dinosaurier")], [1e16, 1e18], "grobe Annahme",
    "233 bis 66 Mio. Jahre vor heute, insgesamt ~2 000 Arten. Annahme: ~3 Mrd. Tiere gleichzeitig "
    "(inklusive Jungtiere), mittlere Lebensdauer ~4 Jahre, in der Trias noch selten.",
    ["starrfelt", "marshall"], group=G2, extinct=True)
cat("trex", "Tyrannosaurus rex", "🦖", "#6fbf5a", [(D, "trex")], [1.4e8, 4.2e10], "Schätzung",
    "Rund 2,5 Mrd. T. rex lebten in ~2,4 Mio. Jahren im Westen Nordamerikas, etwa 20 000 gleichzeitig "
    "(Marshall et al. 2021; Spanne 140 Mio. bis 42 Mrd.).", ["marshall"], parent="dinosaurier", extinct=True)
cat("reptilien", "Reptilien (ohne Dinos & Vögel)", "🦎", "#5fbf9b", [(D, "reptilien")], [1e19, 3e20], "grobe Annahme",
    "Annahme: ~5×10^11 Echsen, Schlangen, Schildkröten usw. gleichzeitig, Lebensdauer ~3 Jahre, seit ~315 Mio. Jahren.",
    [], group=G2)
cat("amphibien", "Amphibien", "🐸", "#4fb39c", [(D, "amphibien")], [1e19, 1e21], "grobe Annahme",
    "Annahme: ~5×10^11 Frösche, Molche usw. gleichzeitig (ohne Kaulquappen), Lebensdauer ~2 Jahre, seit ~370 Mio. Jahren.",
    [], group=G2)
cat("fische", "Fische", "🐟", "#4f9de0", [(D, "fische")], [1e23, 1e25], "grobe Annahme",
    "Heute einige Billiarden Fische, vor allem kleine Tiefseefische (Biomasse ~0,7 Gt Kohlenstoff); "
    "Lebensdauer ~1 Jahr. Fischlarven sind nicht mitgezählt, sonst wären es um ein Vielfaches mehr.",
    ["baron", "irigoien"], group=G2)
cat("megalodon", "Megalodon", "🦈", "#3f7fc0", [(D, "megalodon")], [1e9, 1e11], "grobe Annahme",
    "Otodus megalodon, ~23 bis 3,6 Mio. Jahre vor heute in warmen Meeren. Annahme: ~30 000 Tiere "
    "gleichzeitig, Lebenserwartung ~25 Jahre.", [], parent="fische", extinct=True)
cat("gliederfuesser", "Insekten, Spinnen & Co.", "🐜", "#c9a0e8", [(D, "gliederfuesser")], [3e27, 1e29], "Schätzung",
    "Heute ~10^19 Gliederfüßer allein im Boden, vor allem Milben und Springschwänze (Rosenberg et al. "
    "2023); Lebensdauer ~4 Monate. Seit ~420 Mio. Jahren an Land.", ["rosenberg"], group=G3)
cat("ameisen", "Ameisen", "🐜", "#a77fd0", [(D, "ameisen")], [3e23, 3e24], "Schätzung",
    "Heute ~20 Billiarden Ameisen (Schultheiss et al. 2022), Arbeiterinnen leben ~1 Jahr. Ameisen gibt "
    "es seit ~140 Mio. Jahren, häufig wurden sie vor ~50 Mio. Jahren.", ["schultheiss"], parent="gliederfuesser")
cat("krebstiere", "Krebstiere im Meer", "🦐", "#7f9cf0", [(D, "krebstiere")], [1e29, 1e31], "grobe Annahme",
    "Vor allem Ruderfußkrebse (Copepoden), die zahlreichsten Tiere im Meer. Annahme: ~3×10^20 "
    "gleichzeitig, Lebensdauer ~2 Monate, seit ~520 Mio. Jahren.", ["baron"], group=G3)
cat("trilobiten", "Trilobiten", "🪲", "#b39a7a", [(D, "trilobiten")], [1e18, 1e21], "sehr unsicher",
    "Urzeitliche Meeres-Gliederfüßer von 521 bis 252 Mio. Jahren, am häufigsten im Kambrium und "
    "Ordovizium. Die Zahl ist eine reine Größenordnungs-Annahme.", [], group=G3, extinct=True)
cat("ammoniten", "Ammoniten", "🐚", "#d8b46a", [(D, "ammoniten")], [1e18, 1e21], "sehr unsicher",
    "Kopffüßer mit Spiralgehäuse, ~409 bis 66 Mio. Jahre vor heute, mit Einbrüchen bei den "
    "Massenaussterben. Die Zahl ist eine reine Größenordnungs-Annahme.", [], group=G3, extinct=True)
cat("nematoden", "Fadenwürmer", "🪱", "#e88fb0", [(D, "nematoden_land"), (D, "nematoden_meer")], [1e29, 1e31], "Schätzung",
    "Die zahlreichsten Tiere: ~4,4×10^20 allein im Oberboden (van den Hoogen et al. 2019), dazu "
    "ähnlich viele im Meeresboden (Annahme); Lebensdauer ~1 Monat.", ["hoogen"], group=G3)
cat("baeume", "Bäume", "🌳", "#5aa55a", [(D, "baeume")], [1e19, 1e20], "Schätzung",
    "Heute 3,04 Bio. Bäume, vor dem Menschen fast doppelt so viele (Crowther et al. 2015). Annahme: "
    "~1,5 % sterben pro Jahr. Bäume gibt es seit ~385 Mio. Jahren.", ["crowther"], group=G4)
cat("mikroben", "Mikroorganismen", "🦠", "#9ee6d0", [(D, "mikroben_meer"), (D, "mikroben_land")], [1e39, 1e40], "Schätzung",
    "Bakterien, Archaeen und Einzeller: 10^39 bis 10^40 Zellen haben bisher auf der Erde gelebt "
    "(Crockford et al. 2023), seit ~3,8 Mrd. Jahren. Sie stellen alles andere um Größenordnungen in den Schatten.",
    ["crockford"], group=G4)

PRESETS = [
    {"id": "alles", "name": "Alles", "cats": [c["id"] for c in C if c["parent"] is None]},
    {"id": "tiere", "name": "Alle Tiere", "cats": [c["id"] for c in C if c["parent"] is None and c["group"] in (G0, G1, G2, G3)]},
    {"id": "menschen", "name": "Menschen", "cats": [c["id"] for c in C if c["parent"] is None and c["group"] == G0]},
    {"id": "ausgestorben", "name": "Ausgestorben", "cats": [c["id"] for c in C if c["extinct"] and
                                                             (c["parent"] is None or not next(p for p in C if p["id"] == c["parent"])["extinct"])]},
]


def write_b64(name, data):
    """Binärdaten als Base64-Text (wird von jedem statischen Hoster ausgeliefert)."""
    with open(f"{PUBLIC}/{name}.b64.txt", "w") as f:
        f.write(base64.b64encode(bytes(data)).decode("ascii"))
    old = f"{PUBLIC}/{name}.bin"
    if os.path.exists(old):
        os.remove(old)


def export_all(trc, rots, latq, comps, recent, Z, areaq, regq, STEPS, LO, HI, GT, RT, PATTERNS):
    n = len(trc["lat"])
    # ---------------- Krustenstücke
    q8 = lambda a: np.round(np.clip(a, 0, 1) * 255).astype(np.uint8)
    parts = [
        ("age", np.asarray(trc["age"], np.float32)),
        ("plate", np.asarray(rots["pidx"], np.uint16)),
        ("iceStart10", np.round(trc["ice_start"] * 10).astype(np.uint16)),
        ("oceanic", trc["oceanic"].astype(np.uint8)),
        ("land", q8(trc["land"])), ("ice", q8(trc["ice"])), ("shelf", q8(trc["shelf"])),
        ("npp", q8(trc["npp"])), ("region", trc["region"].astype(np.uint8)),
    ]
    layout, buf, off = [], bytearray(), 0
    for name, arr in parts:
        b = arr.tobytes()
        layout.append({"name": name, "type": arr.dtype.name, "offset": off, "length": int(arr.size)})
        buf += b
        off += len(b)
        pad = (-off) % 4
        buf += b"\0" * pad
        off += pad
    write_b64("tracers", buf)

    # ---------------- Rotationen (Quaternionen, Int16)
    Q = rots["Q"]
    write_b64("rotations", np.round(np.clip(Q, -1, 1) * 32767).astype(np.int16).tobytes())

    # ---------------- Breitenfunktionen
    names = ["land", "warmland", "sea", "warmsea", "flat"]
    write_b64("latfn", np.stack([latq[k] for k in names]).astype(np.uint8).tobytes())

    # ---------------- Jüngste Zeit: dünn besetzte Tabellen
    series, rbuf, roff = [], bytearray(), 0
    for rc in recent:
        for r in range(14):
            for p in range(len(PATTERNS)):
                A = rc["A"][:, r, p]
                if A.max() <= 0 and rc["Q"][:, r, p].max() <= 0:
                    continue
                for kind, arr in (("A", A), ("Q", rc["Q"][:, r, p])):
                    b = np.asarray(arr, np.float32).tobytes()
                    series.append({"comp": rc["id"], "region": r, "pattern": p, "kind": kind, "offset": roff})
                    rbuf += b
                    roff += len(b)
    write_b64("recent", rbuf)

    totals = {c["id"]: c["total"] for c in comps}
    totals.update({rc["id"]: float(rc["total"]) for rc in recent})
    shown = {c["id"]: c["shown"] for c in comps}
    shown.update({rc["id"]: float(rc["total"]) for rc in recent})
    cats = []
    for c in C:
        tot = sum(totals[i] for _, i in c["comps"])
        sh = sum(shown[i] for _, i in c["comps"])
        kids = [k for k in C if k["parent"] == c["id"]]
        sum_kids = bool(kids) and sorted(i for k in kids for _, i in k["comps"]) == sorted(i for _, i in c["comps"])
        cats.append({**c, "total": tot, "shownFraction": sh / tot if tot > 0 else 0, "sumOfChildren": sum_kids})

    meta = {
        "version": 1,
        "n": n, "nx": 360, "ny": 180,
        "steps": STEPS.tolist(), "lo": LO.tolist(), "hi": HI.tolist(), "rotSteps": 201,
        "nPlates": int(Q.shape[0]), "glacialShelf": 0.4,
        "tracers": layout, "latFns": names,
        "gt": [float(f"{x:.7g}") for x in GT], "rt": [float(f"{x:.7g}") for x in RT], "patterns": PATTERNS,
        "regions": ["Ozean", "Afrika", "Vorderasien", "Zentralasien", "Südasien", "Ostasien", "Südostasien",
                    "Nordasien", "Europa", "Nordamerika", "Mittelamerika & Karibik", "Südamerika", "Ozeanien", "Antarktis"],
        "Z": [[float(f"{v:.7g}") for v in row] for row in Z],
        "deep": comps, "recentSeries": series, "recentComps": [rc["id"] for rc in recent],
        "categories": cats, "presets": PRESETS,
    }
    save_json(f"{PUBLIC}/model.json", meta)
    for f in ["tracers.b64.txt", "rotations.b64.txt", "latfn.b64.txt", "recent.b64.txt", "model.json"]:
        print(f"{f:14s} {os.path.getsize(f'{PUBLIC}/{f}') / 1024:8.1f} KB")
