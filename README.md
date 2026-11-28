# Energymap

**How many lives ended here?** Ein 3D-Globus, der zeigt, wie viele Lebewesen an jedem Ort der Erde schon gestorben sind: Menschen und Vormenschen, Nutztiere, Dinosaurier, Mammuts, Säbelzahnkatzen, Fische, Insekten, Bäume, Mikroben … über 4 Milliarden Jahre und mit wandernden Kontinenten.

**Live:** https://suzukiboy.github.io/energymap/

![Alles eingeschaltet: Kontinente leuchten, die Mittelozeanischen Rücken bleiben dunkel](docs/alles.jpg)

## Was man sieht

- **Heatmap pro km²**, logarithmisch: dunkel = wenig, hell = sehr viele Tote.
- **Kategorien mit Unterkategorien**, jede mit eigenem Häkchen, z. B. Säugetiere (Mammuts, Säbelzahnkatzen), Dinosaurier (T. rex), Fische (Megalodon), Insekten (Ameisen), Trilobiten, Ammoniten, Bäume, Mikroorganismen. „Alles“ schaltet alles ein.
- **Menschen und Vormenschen:** die Gattung Homo mit Homo sapiens, Neandertaler, Denisova-Mensch, Homo heidelbergensis, Homo antecessor, Homo erectus, Homo habilis, Homo floresiensis („Hobbit“), Homo luzonensis und Homo naledi, dazu die Vormenschen-Gattungen Australopithecus („Lucy“), Paranthropus sowie Ardipithecus mit Orrorin und Sahelanthropus. Jede Art und Gattung lässt sich einzeln ein- und ausschalten; das Häkchen vor einer Gruppe schaltet alle ihre Einträge auf einmal.
- **Zeitachse** von vor 4 Mrd. Jahren bis heute. Die Kontinente bewegen sich nach dem Plattenmodell von Merdith et al. (2021), und die Toten wandern mit dem Stück Erdkruste, auf dem sie gestorben sind.
- **Zwei Modi:** „Insgesamt bis dahin“ (aufsummiert) und „Pro Jahr damals“.
- **„Wo am meisten?“ / „Wo fast nichts?“** springt zu den extremsten Orten der aktuellen Auswahl.
- **Klick auf den Globus** zeigt die Aufschlüsselung je Kategorie und die Wanderung dieses Stücks Erdkruste durch die Erdgeschichte.
- **Besondere Orte** (weiße Punkte), z. B. Surtsey, der Ostpazifische Rücken, die Wrangelinsel, Hell Creek, Hadar (Fundort von „Lucy“), die Denisova-Höhle oder Point Nemo.
- Ansichten lassen sich über die URL teilen (Zeit, Auswahl und Modus stehen im `#…`).

| Dinosaurier, Stand vor 35 Mio. Jahren | Menschen bis heute |
|---|---|
| ![Dinosaurier](docs/dinosaurier.jpg) | ![Menschen](docs/menschen.jpg) |

## Gibt es Orte, an denen fast nichts gestorben ist?

Ja: dort, wo die Erde gerade erst neu entsteht. Meeresboden bildet sich an den Mittelozeanischen Rücken ständig neu und verschwindet nach höchstens rund 200 Mio. Jahren wieder im Erdmantel. Junge Kruste hatte keine Zeit, Tote anzusammeln, während Kontinente teils über 3 Mrd. Jahre alt sind. Mit „Alles“ eingeschaltet zeichnen sich deshalb die Rücken als dunkle Linien ab. Für einzelne Gruppen gibt es außerdem echte Nullflächen, z. B. die Meere für Dinosaurier oder die Antarktis für Menschen.

## Wie gerechnet wird (kurz)

Niemand hat diese Toten gezählt. Die Zahlen sind Größenordnungen:

1. **Gesamtzahl je Gruppe:** gleichzeitig lebende Tiere ÷ mittlere Lebensdauer, aufsummiert über die Zeit, in der es die Gruppe gab. Wo es veröffentlichte Zahlen gibt, werden sie verwendet (Menschen: PRB; Hühner und Nutztiere: FAO; T. rex: Marshall et al. 2021; Mikroben: Crockford et al. 2023 …).
2. **Verteilung im Raum:** Die Erde ist in 64 800 Krustenstücke (1° × 1°) geteilt. Die Toten jedes 5-Mio.-Jahres-Abschnitts werden auf die damals vorhandene Kruste verteilt: nach Lebensraum (Land, Meer, Eis), Klima der damaligen Breite und Verbreitungsgebiet. Homo sapiens, Nutztiere und Hühner nutzen ein feineres 0,25°-Raster mit der Bevölkerungsgeschichte der Kontinente (HYDE). Ausgestorbene Menschenarten und Vormenschen werden um ihre bekannten Fundstellen verteilt.
3. **Verschwundene Kruste:** Was über inzwischen subduziertem Meeresboden starb, zählt in den Summen mit, kann aber keinem heutigen Ort zugeordnet werden (in der Vergangenheit gestreift dargestellt).

Ausführlich in der App unter **„So wird gerechnet“**, alle Zahlen mit Spannen und Quellen unter **„Zahlen & Quellen“**.

| Gruppe | Bestwert | Güte |
|---|---|---|
| Homo sapiens | ~109 Mrd. | Schätzung (PRB) |
| alle anderen Menschenarten zusammen | ~5 Mrd. | grobe Annahme |
| Vormenschen (Australopithecus, Paranthropus, Ardipithecus) | ~14 Mrd. | grobe Annahme |
| Hühner | ~2,6 Billionen | Schätzung (FAO) |
| Mammuts | ~100 Mrd. | grobe Annahme |
| Tyrannosaurus rex | ~2,5 Mrd. | Schätzung (Marshall et al. 2021) |
| Dinosaurier (ohne Vögel) | ~10¹⁷ | grobe Annahme |
| Fische | ~10²⁴ | grobe Annahme |
| Fadenwürmer | ~4 × 10³⁰ | Schätzung |
| Mikroorganismen | ~3 × 10³⁹ | Schätzung (Crockford et al. 2023) |

## Selbst starten

```bash
npm install
npm run dev        # Entwicklungsserver
npm run build      # fertige Seite in dist/
```

Die vorberechneten Daten liegen in `public/data/`. Um sie mit anderen Annahmen neu zu erzeugen (Python 3.11+):

```bash
pip install -r pipeline/requirements.txt
pipeline/fetch_data.sh     # Rohdaten laden (GitHub, npm)
pipeline/run_all.sh        # rechnet public/data/ neu (~1 Minute)
```

Die Annahmen je Tiergruppe stehen gut lesbar in `pipeline/04_model.py` (Abschnitt „Kategorien“), die Texte in `pipeline/export.py`.

## Veröffentlichen mit GitHub Pages

Einmalig in den Repository-Einstellungen: **Settings → Pages → Build and deployment → Source: „GitHub Actions“**. Danach baut der Workflow `.github/workflows/deploy.yml` die Seite bei jedem Push auf `main` und veröffentlicht sie unter `https://suzukiboy.github.io/energymap/`.

## Datenquellen und Lizenzen

Der Code steht unter der MIT-Lizenz (siehe `LICENSE`). Die verwendeten Daten gehören ihren Urheber*innen und werden mit Quellenangabe genutzt:

- **Plattenmodell:** Merdith et al. (2021), *A continuous, kinematic full-plate motion model from 1 Ga to present*, Earth-Science Reviews; offener Datensatz auf Zenodo, bezogen über das Repository GPlates/gplates-web-service.
- **Meeresboden-Alter und Kontinentalkruste:** Cao et al. (2024), Altersraster und „continental grid“ aus GPlates/gplately.
- **Küsten, Länder, Gletscher, Schelfe, Meeresnamen:** Natural Earth (gemeinfrei).
- **Satellitenbild und Relief:** NASA Blue Marble, über das npm-Paket three-globe (MIT).
- **Städte:** GeoNames (CC BY 4.0), über das Python-Paket geonamescache.
- **Bevölkerungs- und Viehgeschichte:** HYDE 3.2 (Klein Goldewijk et al.), über Our World in Data (CC BY 4.0).
- **Zahlen je Gruppe:** PRB 2022; FAO über Our World in Data; Marshall et al. 2021 (Science); Crockford et al. 2023 (Current Biology); Rosenberg et al. 2023 (Science Advances); Schultheiss et al. 2022 (PNAS); van den Hoogen et al. 2019 (Nature); Crowther et al. 2015 (Nature); Callaghan et al. 2021 (PNAS); Greenspoon et al. 2023 (PNAS); Bar-On et al. 2018 (PNAS); Bocquet-Appel & Degioanni 2013; Nogués-Bravo et al. 2008 (PLoS Biology); Dirks et al. 2017 (eLife, Alter von Homo naledi); Britannica (Zeittafel der menschlichen Vorfahren). Links in der App.
- **Schriften:** Alegreya und Alegreya Sans (SIL Open Font License), über Fontsource.

Alle Zahlen sind Schätzungen mit großer Unsicherheit, oft um den Faktor 10. Die Karte soll ein Gefühl für Größenordnungen vermitteln, keine exakten Werte.
