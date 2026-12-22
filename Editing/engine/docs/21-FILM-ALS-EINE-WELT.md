# Film als eine Welt (3D-Stil)

Ein Film ohne Kamera, der nicht aus Folien besteht, sondern aus **einer festen 3D-Szene**: ein dunkles Studio mit Boden, Geräten, Karten und Schildern. Pro Satz springt die Kamera in eine neue Lage und fährt langsam weiter, Dinge erscheinen genau auf dem Wort, die Schärfe folgt dem neuesten Element. Gerechnet wird im Programm selbst (Three.js in der HTML-Engine), ohne zusätzliche Installation.

Grundlage ist `docs/16-FILM-OHNE-KAMERA.md`: Anlegen, Sprecherton, Storyboard, Rendern und Versionen laufen genauso. Dieses Dokument beschreibt nur, was im Stil „welt“ anders ist.

## Wann

- Der Nutzer sagt „mach den Film als eine Welt“, „im 3D-Stil“, „wie ein Produktfilm im Studio“, oder wählt „Eine Welt“, als du ihm die Stile gezeigt hast (`docs/13`).
- Das Skript erzählt **einen Ablauf mit wenigen wiederkehrenden Dingen** (etwas geht rein, etwas kommt raus, etwas wird mehr). Für lose Fakten ohne Zusammenhang sind die Karten-Bausteine besser.
- Im Workspace steht der Stil im Fach des Films unter „Animationsstil“. Umschalten von Karten auf Welt geht nur über den Chat, weil du die Szene bauen musst.

## Vor dem Render: Zeit nennen

`zsh pipeline/run ../engine/film.py zeit --reel <id>` misst drei Bilder und rechnet hoch. **Nenn dem Nutzer die Zahl in einem Satz, bevor du renderst.** Richtwerte auf einem Mac mit M4 (gemessen 24.11.2026, 20 s Film, 482 Bilder): siehe Tabelle in `engine/STAND.md`. `fertig` druckt dieselbe Schätzung als Zeile `ZEIT …`, bevor es losrechnet.

## film.json

```json
{"stil": "welt", "qualitaet": "normal", "ton": "sprecher.wav",
 "welt": {"marke": "Deine Marke", "marke_ort": [0, 3.6],
  "dinge": [
   {"id": "feld",    "art": "feld",    "text": "schnitt", "ort": [0, 0.5], "breite": 9.6, "tiefe": 3},
   {"id": "bahn",    "art": "bahn",    "ort": [0, 0.5], "laenge": 8.4, "spuren": 2, "text": "zeitleiste"},
   {"id": "bild",    "art": "clips",   "bahn": "bahn", "spur": 0,
    "teile": [{"l": 1.3, "text": "Hook"}, {"l": 0.5, "art": "pause"}, {"l": 1.6, "text": "Problem"}]},
   {"id": "kopf",    "art": "kopf",    "bahn": "bahn"},
   {"id": "monitor", "art": "monitor", "ort": [-2.5, -2.3], "text": "Zwanzig Minuten"}]},
 "szenen": [
  {"text": "Zwanzig Minuten Aufnahme, die Hälfte davon Pausen.", "blick": "schraeg", "auf": "bahn",
   "tu": [{"was": "legen", "wer": "bild", "wort": 1}, {"was": "an", "wer": "monitor", "wort": 1}]},
  {"text": "Autocut nimmt die Pausen raus.", "blick": "nah", "auf": "bahn", "weite": 1.5,
   "tu": [{"was": "rein", "wer": "kopf", "wort": 1}, {"was": "spielen", "wer": "kopf", "bis": 1, "wort": 2},
          {"was": "schneiden", "wer": "bild", "wort": 4}]}
 ]}
```

| Feld | Bedeutung |
|---|---|
| `stil: "welt"` | schaltet den Stil ein. Standard sind dann 24 Bilder pro Sekunde und leise Untertitel. |
| `qualitaet` | `entwurf` (8 Proben je Bild, zum Prüfen), `normal` (32), `fein` (96, für die Abgabe). Mehr Proben: weichere Unschärfe und Schatten, längerer Render. |
| `welt.dinge` | was in der Szene steht. `ort` ist `[x, z]` in Metern: x nach rechts, z zur Kamera hin. Die Szene passt gut in etwa 8 mal 8 Meter um den Nullpunkt. |
| `welt.marke` | Schriftzug als Licht auf dem Boden (`marke_ort`, `marke_breite`). Nur die Marke des Nutzers. |
| `szenen[].blick` | Kamera-Lage dieser Szene (unten). Fehlt sie, bleibt die Kamera in der Einstellung davor und fährt über beide Sätze durch. |
| `szenen[].auf` | worauf die Kamera schaut: eine `id`, mehrere, oder `"alles"`. |
| `szenen[].weite` | über 1 näher, unter 1 weiter weg. |
| `szenen[].tu` | was in diesem Satz passiert. `wort` = das wievielte Wort des Satzes der Auslöser ist (das Ereignis beginnt 1,5 Bilder davor), alternativ `sek` = Sekunden nach Szenenbeginn. |

### Dinge (`art`)

**Die Szene ist ein Baukasten, keine feste Bühne.** Lies das Skript und frag bei jedem Satz: Was ist hier die Sache, die man zeigen kann? Dann stell nur hinein, was das Skript braucht. Zwei, höchstens drei Motive in einem Film.

| Das Skript handelt von | Motiv | Dinge |
|---|---|---|
| Schnitt, Aufnahme, Länge, Pausen, Reihenfolge von Material | Schnittplatz | `bahn`, `clips`, `kopf`, `monitor` |
| einem Ablauf in Schritten, einer Reise von A nach B | Ablauf | `stationen` |
| Zahlen, vorher und nachher, mehr und weniger | Zahlen | `saeulen`, bei einer einzelnen Zahl `zahl` |
| einer Aufzählung, Regeln, erledigten Punkten | Liste | `tafel` |
| Mengen und Varianten desselben | Raster | `karten` mit `feld` |
| einem Zustand, einem Urteil (gut, schlecht, fertig) | Signal | `schild` |
| Zeit, die vergeht | Einschub | `uhr`, `kalender` |

**Eigene Motive:** Vor dem Bauen in `eigene/welt/motive/` nachsehen, ob ein früheres Motiv passt, und es wiederverwenden. Stellst du ein Motiv neu zusammen und der Film ist fertig, leg den `welt`-Teil aus `film.json` als `eigene/welt/motive/<name>.json` ab, ergänzt um `name`, `kurz` und `herkunft` (Titel des Films). Ein Update lässt `eigene/` stehen.

**So baust du eine Szene ohne Vorlage:** 1. Ein Hauptmotiv in die Mitte (`ort` nahe `[0, 0.5]`), 2. ein bis zwei Nebenmotive dahinter links und rechts (`ort` um `[-2.5, -2.4]` und `[2.5, -2.4]`, mit `dreh` 8 bis 12 Grad zur Mitte), 3. ein `feld` um das Hauptmotiv, eine `leiste` als Farbakzent, eine `schrift` als kleine Beschriftung, 4. `marke` mit dem Namen des Nutzers vorn. Abstand halten: Zwei Dinge brauchen mindestens die Summe ihrer halben Breiten plus einen halben Meter.

| Art | Was | Felder |
|---|---|---|
| `saeulen` | Säulen auf einem Sockel, mit Wert darüber und Namen davor | `werte`: Liste aus `{"wert": 240, "text": "von Hand", "farbe": "rot"}`, `einheit`, `hoch`, `abstand` |
| `stationen` | Ablauf: runde Stationen an einer Lichtschiene, jede mit Namensschild, eine leuchtende Marke läuft von Station zu Station | `schritte`: Liste von Namen (3 bis 5), `abstand`, `farbe`, `bei` |
| `tafel` | Liste: stehende Tafel mit Überschrift und Zeilen, jede Zeile mit Punkt | `text`, `zeilen`: Liste (bis 5), `breite`, `hoehe` |
| `bahn` | Zeitleiste als Schnitttisch: ein Block mit eingelassenen Spuren obenauf und Zeitmarken auf der Stirnseite. Steht vor den Clips in der Liste | `laenge`, `spuren`, `hoehe`, `text` |
| `clips` | Clips auf einer Bahn, Körper in der Länge ihrer Dauer | `bahn` (id), `spur` (0 = hinten), `teile`: Liste aus `{"l": Länge, "text": …, "art": "pause" oder "ton", "farbe": …}`, `farben`, `dunkel: true` |
| `kopf` | Abspielkopf: schmale Lichtklinge quer über die Bahn | `bahn` (id), `bei` (0 bis 1), `farbe` |
| `monitor` | Vorschau-Monitor auf einem Fuß, zeigt ein Bild mit einer Textzeile | `text`, `format: "quer"`, `etikett`, `farbe`, `aus: true`, `breite` |

| `kasten` | Gerät aus Metall mit kleiner leuchtender Beschriftung | `text`, `breite`, `hoehe`, `tiefe` |
| `karten` | Gruppe von Karten im Handy-Format mit leuchtendem Bildschirm | `anzahl`, `spalten`, `farben` (Liste, je Reihe), `farben_je: "spalte"`, `etikett`, `dunkel: true` |
| `schild` | Pille mit Text auf einem Stiel | `text`, `hoehe`, `breite`, `schrift: "mono"` |
| `zahl` | Zähler in Festbreitenschrift | `vor`, `nach`, `wert`, `breite`, `hoehe` |
| `podest` | flaches Podest als Unterbau | `breite`, `tiefe`, `hoehe` |
| `feld` | Bodenmarkierung: Umriss mit Eckwinkeln, Maßstrichen und kleiner Beschriftung. Ordnet eine Gruppe (zum Beispiel um die Karten) | `breite`, `tiefe`, `text` |
| `schrift` | kleine Beschriftung in Festbreitenschrift, liegt als Licht auf dem Boden | `text`, `breite` |
| `leiste` | schmale Lichtleiste auf dem Boden in einer Signalfarbe | `laenge`, `farbe`, `aus: true` |

Karten zeigen auf ihrem Bildschirm einen Titel und eine Zeile: `titel` und `zeilen` als Listen, ein Eintrag je Karte (fehlen sie, steht das `etikett` mit Nummer da). `dreh` dreht jedes Ding um seine Hochachse (Grad).

**Eine Szene wirkt erst voll, wenn sie Ordnung hat:** ein `feld` um jede Gruppe, ein `podest` unter Geräten, ein bis zwei `schrift`-Zeilen, eine `leiste` als Farbakzent. Vier lose Dinge auf leerem Boden sehen nach Rohbau aus.

Farben: `blau`, `gruen`, `orange`, `violett`, `rot`, `gelb`, `weiss`, `gut`, `schlecht` oder ein Hex-Wert.

### Ereignisse (`tu.was`)

| Was | Mit | Wirkung |
|---|---|---|
| `rein`, `raus` | allem | federt herein (bis dahin unsichtbar), schrumpft in 3 Bildern weg |
| `fahren` | allem | fährt weich an einen neuen Ort: `nach` = `[x, z]` oder eine `id`, `dauer` |
| `an` | `leiste`, `monitor` | Licht oder Bild geht an |
| `wachsen` | `saeulen` | Säulen federn nacheinander auf ihre Höhe, der Wert zählt mit |
| `weiter` | `stationen` | die Marke läuft zur nächsten Station (oder zu `bis`: Nummer der Station), die Station leuchtet auf. Für drei Schritte in einem Satz drei Ereignisse mit eigenem `wort` |
| `zeilen` | `tafel` | Zeilen federn nacheinander heraus |
| `haken` | `tafel` | Punkte werden grün, alle nacheinander oder nur `nr` |
| `legen` | `clips` | Clips setzen sich nacheinander auf die Bahn, einer alle 2 Bilder |
| `schneiden` | `clips` | Pausen glühen kurz rot, heben ab und verschwinden, der Rest rückt zusammen. `weg: [2, 4]` nimmt bestimmte Clips statt der Pausen |
| `spielen` | `kopf` | fährt an eine Stelle der Bahn: `bis` (0 bis 1), `dauer` |
| `farbe` | `schild` | Farbe springt in 2 Bildern um: `farbe` |
| `text` | `schild`, `monitor` | Schild klappt in 3 Bildern zu und federt mit neuem `text` heraus, der Monitor blendet kurz ab und zeigt die neue Zeile |
| `zaehlen` | `zahl` | läuft bis `bis` (`von`, `dauer`) |
| `raster` | `karten` | Karten fallen nacheinander ins Raster, eine alle 2 Bilder (`versatz`), auf Wunsch aus einem Ding heraus (`von_ding`, zum Beispiel aus dem Gerät) |
| `reihe` | `karten` | Karten klappen nacheinander auf |
| `leuchten`, `dimmen` | `karten`, `clips` (nur leuchten) | Bildschirme gehen als Welle an oder aus, 1 Bild Versatz. `nur: [1, 5, 9]` für einzelne Karten |
| `heben` | `karten`, `clips`, `saeulen` | eine Karte, ein Clip oder eine Säule (`nr`) tritt hervor, bei Säulen treten die anderen zurück |
| `fliegen` | `karten` | Karten fliegen zu einem oder mehreren Dingen (`zu`) und verschwinden dort |

### Kamera (`blick`)

`totale` (alles von schräg oben), `schraeg`, `aufsicht` (steil von oben, gut für Raster), `nah`, `seite`, `flach` (knapp über dem Boden). Jede Einstellung ist ein einziger langsamer Zug mit weichem Anfang und Ende, die Kamera steht nie.

## 2D-Einschübe

Ein Satz kann statt der Welt eine Strichgrafik zeigen, die das ganze Bild füllt: `"einschub": {"art": "uhr", "text": "ein halber tag", "wort": 4}`. Die Welt läuft darunter weiter, der nächste Satz springt zurück.

| Art | Was | Felder |
|---|---|---|
| `uhr` | Kreis zeichnet sich auf, Striche kommen einzeln, der Zeiger dreht eine Runde | `text`, `dauer` (Sekunden für die Runde), `runden` |
| `kalender` | Raster zeichnet sich als Umriss auf, die Felder füllen sich von innen, eines pro Bild | `spalten`, `reihen`, `gefuellt`, `farbe`, `text` |

Sparsam: höchstens zwei Einschübe in 30 Sekunden, für Zeit und Menge. Sie sind die Pause von der Welt, nicht ihr Ersatz.

## Regeln

- **Eine Einstellung dauert 2 bis 4 Sekunden** und beginnt am Satzanfang. Zwei kurze Sätze dürfen sich eine Einstellung teilen (zweiter Satz ohne `blick`).
- **Nie alles gleichzeitig.** Gruppen kommen versetzt, das macht der Stil selbst.
- **Wenig Farbe.** Die Szene ist schwarz und grau. Farbe nur als Signal: Rot für das Problem, Grün für das Ergebnis, die Kartenfarben für Varianten.
- **Untertitel bleiben lesbar, das regelt das Programm:** Das Ziel der Kamera rückt von selbst über die Untertitel-Zeile. Steht noch etwas anderes im Vordergrund, rückt das Bild weiter, soweit oben Platz ist. Reicht das nicht, wird der Streifen hinter dem Untertitel weich abgedunkelt. Schöner ist es trotzdem ohne Vordergrund: Im Storyboard nachsehen und im Zweifel „aufsicht“ oder „schraeg“ nehmen.
- **Den Schnitt von oben zeigen.** In „flach“ und „nah“ verdeckt der Abspielkopf die Clips dahinter. Für `legen` und `schneiden` nimm „aufsicht“ oder „schraeg“. „nah“ passt für Monitor, Gerät und Schild.
- **Storyboard ansehen**, bevor du renderst (`film.py storyboard`): Ist jedes Ding im Bild, liest man die Schilder, verdeckt nichts den Untertitel? Die Zeilen `PRUEFUNG …` darunter behebst du vorher (Abschnitt Prüfung).
- Zahlen und Texte auf Schildern müssen stimmen, wie in jedem Film.
- Nur eigene Inhalte des Nutzers: keine fremden Marken, Logos oder nachgebauten Szenen aus anderen Videos.

## Prüfung

Das Storyboard prüft die Welt-Szenen zusätzlich aus ihrer Geometrie, ohne zu rendern (`film.py pruefen --reel <id>` geht auch allein, rund 1 bis 3 Sekunden). `fertig` druckt dieselben Zeilen vor dem Render, sperrt aber nicht. Jede Zeile beginnt mit `PRUEFUNG Szene <n> bei <s> s:`, die Liste steht auch in `film/storyboard/pruefung.json`.

| Meldung | Was dahinter steckt | So behebst du es |
|---|---|---|
| … wird von X verdeckt / zum Teil verdeckt | Ein Körper steht zwischen Kamera und Schrift | anderes `blick` (meist `aufsicht` oder `schraeg`), Ding mit `ort` oder `dreh` versetzen |
| … liegt außerhalb des Bildes / hinter der Kamera | Das Ding ist Ziel der Einstellung oder bekommt in diesem Satz ein Ereignis, steht aber nicht im Bild | in `auf` aufnehmen, `weite` unter 1, Ereignis in einen anderen Satz |
| … wird am Bildrand abgeschnitten | Ein Wort steht halb im Bild | `weite` kleiner, Ding etwas zur Mitte, `blick` drehen |
| … ragt aus der Safe Zone | Schrift liegt im Rand, den Instagram oder TikTok verdecken (60 px, rechts 90 px) | wie beim Anschnitt; wenige Pixel bei einer Bodenmarke darfst du stehen lassen |
| … zeigt von der Kamera weg | Man sieht die Rückseite der Schrift | `dreh` um 180 Grad oder Kamera von der anderen Seite |
| X und Y stecken … cm ineinander | Körper überlappen | `ort` auseinander: mindestens die Summe der halben Breiten plus einen halben Meter |
| X steht im Podest Y statt darauf | Dinge stehen immer auf dem Boden, ein Podest hebt sie nicht an | Podest weglassen oder neben das Ding stellen; ist das Podest flach (unter 15 cm), fällt es im Bild kaum auf |
| X steckt im Boden / schwebt | negative `hoehe` beim Monitor, Schild ohne Stiel knapp über dem Boden | `hoehe` korrigieren, beim Schild `hoehe` über 0,2 (dann mit Stiel) oder `"stiel": false` für ein gewollt schwebendes Schild |
| Die Kamera fährt durch X | Ein großes Ding steht dort, wo die Kamera für diese Einstellung hinfährt | anderes `blick`, `weite` größer, Ding versetzen |

Was nicht geprüft wird: angeschnittene Körper ohne Schrift, Schrift auf Bildschirmen (Karten, Clips, Monitor), ob etwas den Untertitel verdeckt (das regelt das Programm selbst) und alles, was zwischen den Prüfzeiten passiert. Geprüft wird am Bild des Storyboards (bei 80 % jeder Szene), die Kamera zwölfmal je Sekunde. Bewegt sich ein Ding gerade (rein, raus, fahren, heben …), zählen Boden und Abstand dort nicht. Nach einer Änderung zieh das Storyboard neu: Die Funde müssen weg sein, ohne dass neue dazukommen.

## Qualität „Blender“ (Abgabe-Fassung)

`"qualitaet": "blender"` lässt dieselbe Szene von Blender rechnen (Cycles, echtes Licht, echte Spiegelungen). Das ist die Fassung für die Abgabe, nicht zum Ausprobieren.

- **Nur wenn Blender auf dem Rechner installiert ist.** Es liegt dem Paket nicht bei und ist kostenlos: https://www.blender.org/download/ (getestet mit 4.4.3). Fehlt es, sagt `film.py` das in einer Zeile (`HINWEIS …`) und rechnet den Film in Qualität fein. Sag dem Nutzer dann, wo er Blender bekommt, und frag, ob fein reicht.
- **Vorher die Zeit nennen:** `film.py zeit --reel <id>` rechnet zwei Bilder und sagt die Dauer. Richtwert auf einem Mac mit M4: 35 bis 45 s je Bild in voller Größe, also rund eine Viertelstunde je Sekunde Film. Mit `--skala 50` (halbe Größe, wird beim Zusammensetzen hochgerechnet) ein Viertel bis ein Drittel davon. **Warte auf das Okay des Nutzers, wenn es länger als eine halbe Stunde dauert.**
- **Abbrechen ist erlaubt:** Fertige Bilder bleiben in `reels/<id>/film/blender/bilder/` stehen, der nächste `fertig`-Lauf macht weiter. Ändert sich die Szene, beginnt er neu.
- Einschübe und Untertitel kommen auch in dieser Qualität aus der eigenen Engine.
- Ablauf: erst in normal oder fein abnehmen lassen, dann einmal in Blender rechnen.
- Lizenz: Das Steuerskript `blender/autocut_blender.py` ist ein eigenes Stück unter der GPL (`blender/LIESMICH.md`). Was der Nutzer damit rechnet, gehört ihm.

## Grenzen

- In normal und fein kein Raytracer (den gibt es nur mit Qualität „Blender“): Spiegelungen, weiche Schatten, Schärfentiefe und Bewegungsunschärfe entstehen durch das Mitteln vieler Proben je Bild. Das kommt einem Studio-Render nahe, erreicht ihn aber nicht (kein Licht, das von Flächen zurückwirft, kein Glas mit Brechung).
- Die Dinge sind ein fester Baukasten. Ein neues Ding (anderes Gerät, eigene Form) ist eine neue Klasse in `motion/library/welt.js`.
- Bausteine der Animations-Library, Bilder und Clips lassen sich in einem Welt-Film nicht mischen.
- Nur Hochformat.
- Lizenz: Three.js steht unter MIT (`motion/library/three/LICENSE`, liegt dem Paket bei).
