# Editing: so wird hier geschnitten

Gesteuert wird alles aus dem Chat, es gibt keine App. Alle Befehle laufen aus dem Ordner `Editing System` heraus. Material liegt eine Ebene höher: Rohclips in `raw/`, B-Roll in `b-roll/`, Vorbilder in `references/`, fertige Videos in `exports/`, der Look in `Brand Kit/DESIGN.md`.

## Vier Werkbänke

| Werkbank | Was dort entsteht | Wo |
|---|---|---|
| Schnitt | Rohclip rein, Storyboard, fertiges Video | Autocut Kit, Projekte in `Editing/autocut-kit/projects/<name>/` |
| Motion-Grafik | Effekte, Karten, Text hinter dem Kopf | 67 Effekte und 9 Karten im Autocut Kit, eigene in `Editing/animationen/` |
| 3D | echte 3D-Szenen, als fertiger Clip | `Editing/3d/`, Befehl `Editing/werkzeuge/3d` |
| 2D-Cartoon | ganzes Video ohne Dreh: eigene Figuren, Orte, Erzählstimme, Untertitel | `Editing/cartoon2d/`, Befehl `Editing/werkzeuge/cartoon`, Anleitung `cartoon2d/LIES-MICH.md` |

Der Schnitt setzt zusammen. Eine 3D-Szene ist für ihn ein weiterer Clip, eine Motion-Grafik ein weiterer Effekt. Ein 2D-Cartoon ist schon fertig geschnitten und geht direkt nach `exports/`.

## Ordner in `Editing/`

- `stile/<name>/`: ein Ordner je Schnitt-Stil. Jedes Profil ist ein vollständiges Stilpaket des Autocut Kit.
- `autocut-kit/`: Arbeitsordner des Autocut Kit. `~/autocut-kit` ist ein Verweis hierher.
  - `autocut-kit/style` zeigt auf das aktive Profil in `stile/`.
  - `autocut-kit/fx` und `autocut-kit/cards` zeigen auf `animationen/effekte` und `animationen/karten`.
  - `plugin/`: das Plugin selbst. Nicht löschen oder verschieben.
  - `.venv/`, `vendor/`, `tools/`, `models/`: Werkzeuge, nicht anfassen.
- `autocut-karussell/`: Arbeitsordner des Autocut Karussell, `~/autocut-karussell` ist ein Verweis hierher. `plugin/` ist das Plugin selbst.
- `animationen/`: eigene Effekte und Karten. Updates überschreiben sie nicht.
- `3d/szenen/<name>/`: die 3D-Szenen, `3d/clips/`: die fertigen Clips.
- `cartoon2d/`: 2D-Cartoon-Werkstatt (flacher Look, alles im Code, keine Generierung). Filme in `cartoon2d/filme/<name>/`.
- `cartoon/<titel>/`: Arbeitsordner für KI-Cartoon-Videos (Skript, Figuren, Shotlist, Bilder, Clips, Ton). Ablauf in `cartoon/REZEPT.md`, der fertige Film geht als Rohclip nach `raw/`.
- `GENERIEREN.md`: welche Dienste faceless und animierte Videos brauchen (Bilder, Bewegung, Lippen, Stimme), was sie kosten und wie man sie anbindet. Vor jedem Video ohne Dreh lesen und erst prüfen, was angebunden ist.
- `engine/`: die Rechen-Engine für 3D und Ton-Messung. Nicht von Hand ändern. Anleitungen in `engine/docs/`.
- `library/`: Sammlung von Formaten (Erzählstrukturen) und Dreh-Stilen, Einstieg `library/README.md`.
- `werkzeuge/`: `einrichten`, `stil`, `3d`, `cartoon`, `stil-import`, `ton`, `generieren`.

## Drei Begriffe, nicht verwechseln

- **Format:** die Erzählstruktur des Skripts (Tutorial, Liste, Breakdown). Steht in `library/formate/`.
- **Dreh-Stil:** wie gedreht und aufgebaut wird (Split Screen, Greenscreen, Yap im Auto). Steht in `library/styles/`.
- **Stil-Profil:** wie geschnitten wird (Tempo, Captions, Effekte, Sounds). Steht in `stile/`.

## Stil-Profile

Ein Profil regelt, wie geschnitten wird: Hook, Caption-Rhythmus, Kamera, Dichte der Effekte, Sounds. Farben und Schrift kommen in jedem Profil aus dem Brand Kit.
Das erste Profil heißt `eigen` und entsteht bei der Einrichtung aus Brand Kit und 2 bis 3 Referenzvideos.

```bash
zsh Editing/werkzeuge/stil
```

Weiteres Profil, zum Beispiel für eine andere Art Video:
1. `zsh Editing/werkzeuge/stil neu <name>`: kopiert das aktive Profil unter neuem Namen und schaltet darauf um.
2. `/autocut-kit:autocut-kit-style` mit 2 bis 3 neuen Referenzvideos, ausgewertet nach `references/analyse/<name>`. Ändert nur das neue Profil.

Umschalten: `zsh Editing/werkzeuge/stil <name>`. Vor jedem neuen Video das passende Profil wählen, dann erst das Projekt anlegen. Jedes Projekt kopiert sich sein Profil beim Anlegen, späteres Umschalten ändert alte Videos nicht.
Nie Logos, Handles oder Signature-Grafiken eines Vorbilds übernehmen.

## Look ändern

Farben, Schrift, Karten, Hook, Captions oder Bewegung ändern sich nie per Beschreibung oder direkt in `style.json`, sondern über eine Runde im Geschmacks-Labor (`Editing/werkzeuge/geschmackslabor/`, Anleitung in dessen `LIES-MICH.md`). Der Mensch wählt dort aus, statt zu beschreiben.

1. Die Runde startet beim aktiven Profil: Vor dem Veröffentlichen die Wahl in der Datenbank des Labors (`labor/wahl`, Feld `pick`) auf das setzen, was `stile/<aktiv>/style.json` heute macht. So ändert er nur, was ihn stört.
2. Neue Varianten nur rund um das, was geändert werden soll. Was `style.json` und das Kit noch nicht können, bekommt „neu“.
3. Nach der Wahl: `Brand Kit/DESIGN.md` und `stile/<profil>/style.json` anpassen, `brand.css` neu erzeugen. Alles „neu“ ins Plugin, als Feld mit einem Standardwert, der das alte Verhalten ergibt. `plugin.json` direkt vor dem Hochzählen frisch lesen.
4. Danach ein Probevideo bis zum Storyboard, erst dann gilt der Look.

Wie geschnitten wird (Tempo, Caption-Rhythmus, Effekte, Sounds) ändert sich weiter über `/autocut-kit:autocut-kit-style`.

## Ablauf für ein Video

1. Rohclip liegt in `raw/`. Am besten in 4K hochkant gedreht: Nur dann geht die Nahaufnahme fürs große Wort 1,6- bis 2-fach ohne Unschärfe (aus 1080p erlaubt das Kit 1,25-fach).
2. Vor dem Schnitt die Titel in `learnings/` überfliegen. Dann den Ton prüfen: `zsh Editing/werkzeuge/ton pruefen <clip>`, was daraus folgt steht unter „Ton und Stimme“.
3. Profil umschalten.
4. Autocut Kit mit Modus starten: `/autocut-kit:hifi` (produziert), `/autocut-kit:lofi` (Handy-Look) oder `/autocut-kit:showcase` (viele Effekte), dazu den Clip. Transkribieren nie mit `pipeline/words.py`: Das erzwingt Englisch und übersetzt deutsche Clips. Stattdessen `~/autocut-kit/.venv/bin/python ~/autocut-kit/tools-local/words_de.py <projekt>`, auch nach `cut.py`. Nach einem Kit-Update `words.py` mit der Kopie vergleichen und Änderungen nachziehen.
5. Storyboard zeigen, Kommentare umsetzen, erst dann rendern. Zeigen heißt: als Artifact veröffentlichen mit `capabilities` = `{"comments": {"composer_only": true}}` und die Kommentare mit ArtifactComments lesen. Gibt es kein Artifact-Werkzeug, `serve.py` im Hintergrund starten und `http://127.0.0.1:8765` schicken, Notizen landen dann in `storyboard/notes.json`. Nie als Datei (`file://`) im Browser öffnen: dort ist das Kommentarfeld abgeschaltet. Ein privates Artifact ist eine Vorschau, kein Live-Deploy, die Regel „erst lokale Vorschau“ gilt hier also nicht.
6. Rendern immer mit `render.py <projekt> <name> --no-deliver`. Ohne das Flag kopiert das Kit das fertige Video neben den Rohclip, also nach `raw/`. Danach selbst nach `exports/` kopieren: `renders/<name>.mp4` als `<Datum> <Titel> V1.mp4` und die kleine Handy-Fassung `renders/<name>-phone.mp4` als `<Datum> <Titel> V1 (Handy).mp4`, zum Anschauen unterwegs. In `exports/` nie überschreiben: Ist der Name schon belegt, die nächste freie Nummer nehmen. Danach Caption und Posten: `posting/`. Beim ersten Video mit einem neuen oder geänderten Profil vorher den Stil-Check (Kit-Schritt 8b): Er misst das Video gegen die Vorbilder des Profils, ein fremder Prüfer bewertet, Fixes am Video setzt das System selbst um, Änderungen am Profil nur nach Okay.

Bei ChatGPT vor jeden Befehl des Autocut Kit: `AUTOCUT_KIT_HOME="$PWD/Editing/autocut-kit" AUTOCUT_KARUSSELL_HOME="$PWD/Editing/autocut-karussell"`.

## Ton und Stimme

Guter Ton fällt mehr auf als gutes Bild. Die meisten wissen nicht, dass sich da etwas machen lässt, und fragen deshalb nicht danach. Also von dir aus ansprechen: kurz, mit den Wegen und was sie kosten. Die Entscheidung trifft der Mensch. Ein Nein gilt für dieses Video, beim nächsten Anlass wieder anbieten.

**Er spricht selbst (Rohclip).** Der Schnitt bereinigt die Stimme immer schon selbst: Rumpeln raus, leichtes Entrauschen, etwas Präsenz, Kompressor, einheitliche Lautstärke. Vor dem Schnitt misst `zsh Editing/werkzeuge/ton pruefen <clip>`, wie weit die Stimme über dem Grundrauschen liegt:
- „sauber“: nichts tun. Beim allerersten Video in einem Satz sagen, dass es Wege für noch besseren Ton gibt, falls er einmal in einem lauten Raum dreht.
- „leichtes Rauschen“: einmal anbieten, nicht drängen.
- „verrauscht“: vor dem Schnitt aktiv vorschlagen. Auch dann, wenn er selbst sagt, der Ton sei dumpf, hallig oder verrauscht. Hall misst das Werkzeug nicht.

Die Wege, in dieser Reihenfolge nennen:
1. **Kostenlos, an der Quelle:** Mikro näher an den Mund (eine Handbreit), kleiner Raum mit Teppich oder Vorhang, Fenster zu. Das bringt mehr als jede Bereinigung.
2. **Kostenlos zum Ausprobieren:** ElevenLabs Voice Isolator. Im kostenlosen Tarif rund 10 Minuten Ton im Monat, aber nur für private Nutzung. Oder Adobe Podcast „Enhance Speech“ im Browser mit kostenlosem Adobe-Konto, die aktuellen Grenzen stehen dort.
3. **Bezahlt:** ElevenLabs Starter, laut Preisseite 6 $ im Monat, rund 30 Minuten, mit Lizenz für kommerzielle Nutzung. Wer postet, um Geld zu verdienen, braucht diesen Tarif. Stand Dezember 2026, Preise vorher auf der Seite prüfen: [ElevenLabs](https://elevenlabs.io/voice-isolator), [Adobe Podcast](https://podcast.adobe.com/enhance).

So kommt der saubere Ton ins Video, der Rohclip bleibt unberührt:
1. `zsh Editing/werkzeuge/ton tonspur <clip>` legt die Tonspur als WAV neben den Clip.
2. Er lädt sie beim Dienst hoch und legt das Ergebnis zurück in `raw/`. Ist `ELEVENLABS_API_KEY` im Schlüsselbund, kannst du das nach seinem Ja selbst machen. Vorher sagen, wie viele Minuten es vom Kontingent kostet.
3. `zsh Editing/werkzeuge/ton einsetzen <clip> <saubere-tonspur>` schreibt `<clip> sauber.mp4`. Diese Datei schneiden. Das Werkzeug bricht ab, wenn der Dienst die Länge verändert hat, sonst laufen Bild und Ton auseinander.

Nach dem Bereinigen eine Stelle anhören lassen. Zu stark bereinigt klingt eine Stimme nach Studio oder blechern, zu einem Handy-Video passt das oft schlechter als der Originalton.

**Er spricht nicht selbst (2D-Cartoon, faceless, KI-Cartoon).** Nie still die Standard-Stimme nehmen. Vor der ersten Stimme die Wege nennen, dann denselben Satz aus seinem Skript in zwei oder drei Stimmen erzeugen und ihn wählen lassen:
1. **Kostenlos:** Gemini (braucht nur den Schlüssel) oder ElevenLabs im kostenlosen Tarif mit den fertigen Stimmen Chris, Will, Brian. ElevenLabs klingt deutlich natürlicher, der kostenlose Tarif ist aber nur zum Testen: keine kommerzielle Nutzung, Namensnennung verlangt, 10.000 Zeichen im Monat. Ein Video von 40 Sekunden braucht rund 600 Zeichen.
2. **Bezahlt:** ElevenLabs Starter, 6 $ im Monat. Kommerzielle Lizenz und echte deutsche Sprecher aus der Bibliothek.
3. **Selbst einsprechen:** kostet nichts und klingt nach ihm.

Seine Wahl in `learnings/` festhalten, damit die Frage beim nächsten Video nur noch „wieder dieselbe Stimme?“ lautet. Einzelheiten zu den Diensten und zum Anbinden: `GENERIEREN.md`.

## Vorbild auswerten

Zwei Messungen, die sich ergänzen:
1. **Autocut Kit:** `~/autocut-kit/.venv/bin/python Editing/autocut-kit/plugin/skills/autocut-kit/onboarding/refs.py references/analyse/<profil> <Video oder Link> …`. Misst Schnitte, Sprechtempo, Pausen, Lautheit, Musik ja oder nein, Bewegung, Farben und zeichnet Bildbögen. Ergebnis in `references/analyse/<profil>/refN/`, je Profil ein eigener Unterordner, weil die Nummerierung immer bei ref1 beginnt. An den Bögen liest man Schrift, Captions und Aufbau ab.
2. **`zsh Editing/werkzeuge/stil-import <profil>/refN`:** einzelne Sounds mit Zeit, Art und worauf sie landen, Musikpegel, Zoom-Stärke und -Dauer, Schnitte in den ersten drei Sekunden. Ergebnis in `references/analyse/<profil>/refN/ton/werte.md`. Jeder Wert sagt, ob er gemessen oder geschätzt ist. Ohne Ton-Zusatz findet sie keine Sounds unter der Stimme: `zsh Editing/werkzeuge/stil-import zusatz` zeigt den Stand, laden mit `zusatz --ja`, nur auf ausdrückliches Ja (rund 150 MB).

Die Zahl der Sounds fällt bis doppelt so hoch aus, verlässlich sind die Anteile an Schnitten und Einblendungen. Bei der Musik können sich die beiden Messungen widersprechen: dann nachfragen oder hinhören lassen.
`zsh Editing/werkzeuge/stil-import vergleichen eigen/ref1 eigen/ref2` zeigt, was über mehrere Vorbilder gleich bleibt.

## 3D-Werkstatt

Eine feste 3D-Szene mit Dingen (Ablauf, Säulen, Karten, Schild, Monitor, Tafel), pro Satz eine neue Kamera-Lage.

```bash
zsh Editing/werkzeuge/3d neu <name>
```

Danach `Editing/3d/szenen/<name>/film.json` schreiben. Aufbau, alle Dinge, Ereignisse und Kamera-Lagen: `Editing/engine/docs/21-FILM-ALS-EINE-WELT.md`. Filme aus flachen Karten statt 3D: `Editing/engine/docs/16-FILM-OHNE-KAMERA.md`.

Reihenfolge, immer so:
1. `zsh Editing/werkzeuge/3d pruefen <name>`: prüft die Geometrie ohne Render. Jeden Fund beheben, bis „ohne Befund“ dasteht.
2. `zsh Editing/werkzeuge/3d storyboard <name>`: ein Bild je Szene. Zeigen, auf Okay warten.
3. `zsh Editing/werkzeuge/3d zeit <name>`: Renderdauer in einem Satz nennen.
4. `zsh Editing/werkzeuge/3d fertig <name>`: rendert, der Clip landet in `Editing/3d/clips/`.

Regeln:
- Für Clips, die ins Autocut Kit gehen: `"untertitel": false` und `"ton": null`. Captions und Ton macht der Schnitt. `3d neu` setzt beides schon so, `3d fertig` legt den Clip als H.264 ab.
- Farben: Akzentfarbe aus dem Brand Kit, die Variante für dunklen Grund. Die 3D-Szene ist immer ein dunkles Studio.
- Qualität: `entwurf` zum Prüfen, `normal` für die Abgabe, `fein` bei Nahaufnahmen. `"qualitaet": "blender"` geht nur mit installiertem Blender, ist 10- bis 20-mal langsamer und nur auf ausdrücklichen Wunsch. Vorher mit `--nur-zeit` messen.
- Name der Szene: kleine Buchstaben, Ziffern, Bindestrich.
- Ob ein 3D-Clip sauber als Karte im Autocut Kit sitzt, ist nicht oft getestet. Beim ersten Mal genau hinschauen.

## Karussells

Aus einem fertigen Video, irgendeinem Video oder einer Idee werden Instagram-Karussells auf einem Board, auf dem man Texte tippt, Fotos tauscht und PNGs exportiert.

- Start: `/autocut-karussell`, oder direkt nach einem Schnitt „mach daraus ein Karussell“.
- Eigenes Layout aus einem Screenshot: `/autocut-karussell:add-layout`.
- Nach Änderungen am Board „lern aus meinen Änderungen“ sagen, dann gelten sie für die nächsten.
- Der Look kommt aus dem aktiven Stil-Profil.
