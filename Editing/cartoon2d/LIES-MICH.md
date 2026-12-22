# 2D-Cartoon-Werkstatt

Flache 2D-Cartoon-Filme mit Erzählstimme: eigene Figuren, die atmen, blinzeln, den Ausdruck wechseln und sprechen, dazu Orte, Möbel und Einblendungen. Alles ist im Code gebaut, ohne Bild- oder Video-Generierung, und kostet nichts. Bewährtes Format: eine Woche von Montag bis Sonntag, eine Szene pro Tag, Pointe am Ende, schwarze Endkarte.

## Ablauf für ein Video

1. **Skript:** Ein Satz oder zwei pro Szene. Zahlen so schreiben, wie sie im Bild stehen sollen. Das Wort, das in den Kasten soll, steht zwischen Sternchen: `*Montag*.` (Satzzeichen hinter das Sternchen).
2. **Anlegen:** `zsh Editing/werkzeuge/cartoon neu <name>`, danach `Editing/cartoon2d/filme/<name>/film.json` schreiben (Aufbau unten).
3. **Storyboard:** `zsh Editing/werkzeuge/cartoon storyboard <name>` legt ein Bild je Szene auf einen Bogen (`storyboard.jpg`). Zeigen, auf Okay warten. Ohne Stimme sind die Zeiten geschätzt, das reicht fürs Storyboard.
4. **Stimme:** Drei Wege. Nicht still den Standard nehmen: die Wege und ihre Kosten nennen und ihn an einem Probesatz wählen lassen (`Editing/CLAUDE.md`, Abschnitt „Ton und Stimme“).
   - Selbst aufnehmen: `stimme.wav` in den Filmordner, in `film.json` unter `stimme` eintragen.
   - ElevenLabs (Standard, klingt am besten): `zsh Editing/werkzeuge/cartoon stimme <name> --elevenlabs`. Nimmt „Chris“ mit Modell `eleven_v4` auf Deutsch, zeigt vorher die Zeichen und das Restkontingent. Andere Stimme: `--stimme will|brian`, mit Starter-Tarif auch `ben` oder `otto` (echte deutsche Sprecher).
   - Gemini: ohne Zusatz, kostenlos. `--test` nimmt die Mac-Stimme, nur zum Ausprobieren der Kette.
5. **Fertig:** `zsh Editing/werkzeuge/cartoon fertig <name>` legt die Szenen auf die Stimme, rendert und mischt den Ton auf -14 LUFS. Ergebnis: `filme/<name>/<name>.mp4`. 25 Sekunden brauchen rund 2 Minuten. Danach als `exports/<Datum> <Titel> V1.mp4` ablegen.

Zwischendurch: `cartoon plan <name>` zeigt, wann welche Szene läuft, `cartoon standbild <name> 3.5 8` zieht Prüfbilder nach `stills/`.

## film.json

```json
{"titel": "Leise Firma",
 "stimme": "stimme.wav",
 "musik": null, "musik_pegel": 0.12,
 "szenen": [
  {"text": "Deine Firma spart *20 Stunden* pro Woche. Und keiner merkt, warum.",
   "ort": "haus-abend", "untertitel": false, "kamera": {"push": 0.05, "mitte": [540, 1250]},
   "figuren": [{"typ": "held", "x": 470, "y": 1448, "skala": 0.72, "ausdruck": [[0, "neutral"], ["w11", "laecheln"]]}],
   "dinge": [{"typ": "auto", "x": 850, "y": 1610, "skala": 0.92}],
   "texte": [{"art": "hook", "ab": 0.1, "y": 250, "zeilen": ["Deine Firma spart", "*20 Stunden* pro Woche."]},
             {"art": "hook", "ab": "w8", "y": 440, "text": "Und keiner merkt, warum."}]},
  {"art": "endkarte", "text": "Die Lautesten sind selten die, die *verdienen*."}
 ]}
```

- **Zeiten** in einer Szene zählen ab ihrem Beginn. `"w8"` heißt: wenn das achte Wort der Szene gesprochen wird.
- **Zeitlisten:** Jeder Wert darf `[[zeit, wert], …]` sein. Zahlen gleiten (Position, Blick), alles andere springt (Ausdruck, Armhaltung, Laptop-Inhalt). `[zeit, wert, dauer]` gleitet über `dauer` Sekunden bis `zeit`.
- **Szene:** `text` (gesprochen), `ort`, `figuren`, `dinge`, `texte`, `kamera` (`push` = Zoom über die Szene, `mitte`), `untertitel: false` (z. B. in der Hook-Szene, wenn oben schon der Hook steht), `untertitel_y` (Standard 1500).
- **Endkarte:** `{"art": "endkarte", "text": "…", "unterschrift": "@name"}`. Der Satz baut sich Wort für Wort im Takt der Stimme auf.
- **Reihenfolge im Bild:** nach `y` (weiter unten = weiter vorne). Mit `"tiefe": <zahl>` lässt sich das überschreiben, z. B. Laptop auf dem Tisch vor der Figur dahinter.

## Was es gibt

| Art | Namen |
|---|---|
| Figuren (`typ`) | `held` (Hauptfigur, Kobalt-Pulli), `freund`, `mutter`, `vater`, `angeber`, `barista`. Farben je Figur über `"farben": {"pulli": "#…"}` änderbar. |
| Ausdruck | `neutral`, `laecheln`, `grinsen`, `zufrieden`, `traurig`, `ueberrascht`, `skeptisch`, `genervt`, `stolz` |
| Arme | `haengen`, `hueften`, `tasse`, `winken`, `tippen`, `handy`, `zeigen`, `achsel` |
| Sonstiges an Figuren | `spricht: true` (Mund bewegt sich), `blick` (-1 links bis 1 rechts), `haltung: "sitzen"`, `spiegeln: true` |
| Orte | `haus-abend`, `cafe`, `kueche-nacht`, `wohnzimmer-tag`, `esstisch`, `party-nacht`, `veranda-morgen`, `studio` |
| Möbel | `tresen` (`hoehe`, `breite`, `maschine`), `tisch` (`hoehe`, `breite`, `teller`), `auto` |
| Dinge | `laptop` (`inhalt`: `dunkel`, `call`, `zahlen`), `handy-feed` (`motiv`: `uhr`, `auto`; `likes`, `text`) |
| Einblendungen | `zahlung` (oben im Bild, `art: "abgelehnt"` für Koralle, `zeile1`, `zeile2`), `sprechblase` (`x`/`y` = Mund der Figur, `seite`, `text` oder `zeilen`) |

Mund einer Figur liegt bei `y - 392 * skala` (Kopfmitte `y - 440 * skala`). Die Sprechblase dorthin setzen.

## Aufbau der Dateien

- `lib/figur.js` Figuren, `lib/orte.js` Orte, `lib/dinge.js` Möbel, Dinge und Einblendungen, `lib/buehne.js` eine Szene zu einem Zeitpunkt, `lib/film.js` Szenen hintereinander mit Überblendung, Untertiteln und Endkarte.
- `cartoon.py` die Befehle, `woerter.py` Wörter mit Zeiten aus der Stimme (Whisper aus dem Autocut Kit, weil der Engine Parakeet fehlt). Die Ausrichtung auf den Text macht `engine/engine/film.py` (`zeiten`).
- `vorlage/` Seiten und Vorlage für neue Filme, `filme/` die Filme.
- Gerendert wird mit `engine/motion/render.mjs` (Headless Chrome).

## Regeln

- Eigene Figuren, nie die eines Vorbilds nachzeichnen.
- Figuren gedämpft halten, die Stimmung kommt über `toenung` und `licht` des Ortes.
- Neue Orte und Dinge sofort in eine Szene setzen und im Storyboard ansehen, bevor sie in ein Video kommen.
- Untertitel dürfen über Beinen und Bauch liegen, nie über Gesichtern.
