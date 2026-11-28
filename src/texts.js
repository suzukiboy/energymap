// Texte für „So wird gerechnet“, „Zahlen & Quellen“ und die Kategorie-Infos.
import { fmtNum, fmtSci } from "./format.js";

const qClass = (q) => (q === "Schätzung" ? "Schätzung" : q.startsWith("grobe") ? "grobe" : "sehr");

export function catHTML(c, byId) {
  const parent = c.parent ? byId[c.parent] : null;
  const src = c.sources.length
    ? `<h3>Quellen</h3><ul>${c.sources.map((s) => `<li><a href="${s.u}" target="_blank" rel="noopener">${s.t}</a></li>`).join("")}</ul>`
    : `<h3>Quellen</h3><p class="muted">Für diese Gruppe gibt es keine veröffentlichte Gesamtzahl. Die Annahmen oben sind eine eigene Größenordnungs-Schätzung.</p>`;
  const lost = c.shownFraction < 0.995
    ? `<p class="muted">${Math.round((1 - c.shownFraction) * 100)} % davon starben über Meeresboden, der inzwischen im Erdmantel verschwunden ist (Subduktion). Sie zählen mit, erscheinen aber auf keinem heutigen Ort.</p>`
    : "";
  return `<h2>${c.icon} ${c.name}${c.extinct ? " †" : ""}</h2>
    ${parent ? `<p class="muted">Teil von: ${parent.name}</p>` : ""}
    <p><span style="font-family:var(--serif);font-size:26px">${fmtNum(c.total)}</span>
      <span class="muted">&nbsp;${fmtSci(c.total)} gestorben</span></p>
    <p class="muted">Plausible Spanne: ${fmtNum(c.range[0])} bis ${fmtNum(c.range[1])} <span class="q ${qClass(c.quality)}">${c.quality}</span></p>
    <h3>Woher die Zahl kommt</h3><p>${c.info}</p>${lost}${src}`;
}

export function numbersHTML(M, cats) {
  let rows = "";
  for (const c of cats) {
    rows += `<tr><td>${c.parent ? "&nbsp;&nbsp;↳ " : ""}${c.icon} ${c.name}${c.extinct ? " †" : ""}</td>
      <td class="n">${fmtNum(c.total)}</td><td class="n">${fmtNum(c.range[0])} – ${fmtNum(c.range[1])}</td>
      <td><span class="q ${qClass(c.quality)}">${c.quality}</span></td></tr>`;
  }
  return `<h2>Zahlen &amp; Quellen</h2>
    <p class="muted">Wie viele Lebewesen jeder Gruppe seit ihrem ersten Auftreten gestorben sind. Unterkategorien (↳) sind Teil der Gruppe darüber. „Schätzung“ heißt: gestützt auf veröffentlichte Zahlen; „grobe Annahme“ und „sehr unsicher“ sind Größenordnungen, die auch zehnmal größer oder kleiner sein können.</p>
    <table><thead><tr><th>Gruppe</th><th>Bestwert</th><th>Spanne</th><th>Güte</th></tr></thead><tbody>${rows}</tbody></table>
    <h3>Daten für Karte und Erdgeschichte</h3>
    <ul>
      <li>Plattenbewegungen der letzten 1 Mrd. Jahre: Merdith et al. 2021, Earth-Science Reviews (über das GPlates Web Service Repository, GPlates/pygplates)</li>
      <li>Alter des Meeresbodens: Cao et al. 2024, Altersraster aus GPlately</li>
      <li>Kontinentale Kruste: GPlately „continental grid“; uralte Kratone: Polygon-Alter im Plattenmodell (≥ 2,5 Mrd. Jahre)</li>
      <li>Küsten, Länder, Gletscher, Schelfe: Natural Earth (gemeinfrei)</li>
      <li>Satellitenbild: NASA Blue Marble (über three-globe)</li>
      <li>Städte: GeoNames (CC BY 4.0, über geonamescache)</li>
      <li>Bevölkerungs- und Viehgeschichte: HYDE 3.2 über Our World in Data (CC BY 4.0)</li>
    </ul>`;
}

export function methodHTML(M) {
  return `<h2>So wird gerechnet</h2>
  <p>Die Karte zeigt eine Schätzung: Wie viele Lebewesen einer Gruppe sind an einem Ort gestorben, gerechnet pro Quadratkilometer? Niemand hat diese Toten gezählt. Die Zahlen sind Größenordnungen, die aus veröffentlichten Bestandszahlen, Lebensdauern und Annahmen zusammengesetzt sind.</p>

  <h3>1. Wie viele sind insgesamt gestorben?</h3>
  <p>Für jede Gruppe gilt grob: <i>Tote pro Jahr = gleichzeitig lebende Tiere ÷ mittlere Lebensdauer</i>. Das wird über die Zeit aufsummiert, in der es die Gruppe gab. Beim Menschen stammen die Zahlen aus der bekannten Rechnung des Population Reference Bureau (rund 117 Mrd. Geburten, also etwa 109 Mrd. Tote), bei Hühnern und Nutztieren aus Schlachtzahlen der FAO, beim T. rex aus einer Studie in „Science“, bei Mikroben aus der Geschichte der Photosynthese (10<sup>39</sup> bis 10<sup>40</sup> Zellen). Für viele Tiergruppen gibt es keine veröffentlichte Gesamtzahl; dort stehen eigene, offen gelegte Annahmen.</p>

  <h3>2. Wo sind sie gestorben?</h3>
  <p>Die Erde ist in 64 800 Stücke von 1° × 1° geteilt. Für jedes Stück ist bekannt, auf welcher tektonischen Platte es liegt und wie alt seine Kruste ist. Die Toten eines Zeitabschnitts werden auf die damals vorhandene Kruste verteilt: Landtiere aufs Land, Meerestiere ins Meer, gewichtet nach dem Klima der damaligen geografischen Breite (Tropen produktiver als Polargebiete, Wüstengürtel trockener). Bestimmte Tiere sind auf ihre Regionen beschränkt, etwa T. rex auf den Westen Nordamerikas.</p>
  <p>Für Homo sapiens, Nutztiere und Hühner gibt es ein feineres Raster (0,25°): Die Bevölkerung jedes Kontinents in jedem Jahrhundert (HYDE) wird nach dem heutigen ländlichen Siedlungsmuster verteilt, in der Steinzeit nach dem Lebensraum von Jägern und Sammlern, einschließlich der Schelfe, die in der Eiszeit trocken lagen.</p>
  <p>Alle anderen Menschenarten und die Vormenschen (Australopithecus, Paranthropus, Ardipithecus) werden um ihre bekannten Fundstellen verteilt: Die Dichte fällt von jeder Fundstelle aus glockenförmig ab, bei den Neandertalern etwa von Gibraltar bis zum Altai, beim „Hobbit“ nur auf der Insel Flores. Fossilien bleiben nur dort erhalten, wo die Bedingungen günstig waren; die Arten lebten sicher auch dazwischen und darüber hinaus.</p>

  <h3>3. Die Kontinente wandern mit</h3>
  <p>„Hier“ heißt: auf diesem Stück Erdkruste. Ein Dinosaurier, der vor 150 Mio. Jahren auf dem Gebiet des heutigen Deutschlands starb, starb deutlich weiter südlich, und das Stück Kruste hat ihn mitgenommen. Die Plattenbewegungen stammen aus dem Modell von Merdith et al. (2021), das 1 Mrd. Jahre zurückreicht. Vor 1 Mrd. Jahren ist die Lage der Kontinente unbekannt; die Mikroben aus dieser Zeit werden gleichmäßig auf die Kruste verteilt, die es damals schon gab.</p>

  <h3>4. Warum es Orte gibt, an denen fast nichts gestorben ist</h3>
  <p>Ozeanboden entsteht an den Mittelozeanischen Rücken ständig neu und verschwindet nach höchstens rund 200 Mio. Jahren wieder im Erdmantel. Junger Meeresboden hatte schlicht keine Zeit, viele Tote anzusammeln. Kontinente dagegen sind teils über 3 Mrd. Jahre alt. Was über längst verschwundenem Meeresboden starb, zählt in den Gesamtzahlen mit, lässt sich aber keinem heutigen Ort mehr zuordnen. In der Vergangenheit erscheinen diese Gebiete gestreift.</p>

  <h3>5. Grenzen</h3>
  <ul>
    <li>Die Land-Meer-Verteilung der Urzeit ist vereinfacht: Kontinentalkruste gilt als Land oder Flachmeer. Echte Urzeitküsten (überflutete Kontinente, Gebirge) sind nicht abgebildet.</li>
    <li>Das Klima ist nur grob über die Breite und einen Treibhaus-Index pro Epoche modelliert.</li>
    <li>Viele Zahlen können zehnmal größer oder kleiner sein. Die Farbskala ist logarithmisch: Ein Farbschritt kann einen Faktor 10 bedeuten.</li>
    <li>Larven, Eier, Samen und Keimlinge sind nicht gezählt; mit ihnen wären es oft um ein Vielfaches mehr.</li>
    <li>Menschen auf See (Seeleute, Schiffbrüche) sind nicht berücksichtigt.</li>
  </ul>
  <p class="muted">Alle Rechenschritte liegen als Python-Skripte im Ordner <code>pipeline/</code> des Repositorys und lassen sich mit anderen Annahmen neu ausführen.</p>`;
}
