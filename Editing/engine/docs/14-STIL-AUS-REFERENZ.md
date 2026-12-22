# Einen Editing-Style aus einem Referenzvideo übernehmen

Der Nutzer wirft im Workspace (Bereich Stil) ein oder mehrere Videos ein, deren Schnitt ihm gefällt. Daraus entsteht ein eigener Style, den er pro Video ansagt („Schneide Tag 12 im Stil spooner“) oder als seinen Standard übernimmt.

Übernommen wird die **Machart**: Aufbau des Bildes, Captions, Tempo, Zooms, Einblendungen, Sounds. Nie der Inhalt, die Texte, die Marke, Logos, Musik oder Ausschnitte des Referenzvideos.

## Ordner

```
eigene/referenzen/<name>/            die eingeworfenen Videos, dazu analyse/ (entsteht in Schritt 1)
eigene/styles/<name>/STIL.md         die Beschreibung des Styles in Klartext (Schritt 3)
eigene/styles/<name>/stil.json       die Werte, die das Programm direkt umsetzt (Schritt 4)
```

## Ablauf

### 1. Aufbereiten
`zsh pipeline/run ../engine/referenz.py vorbereiten <name>` legt pro Video `analyse/<video>/` an:
- `messung.json`: Länge, Format, Schnitte (auch Jump Cuts), Wechsel je Bildhälfte, Sprechtempo, Lautheit, dazu seit 26.11.2026 `rhythmus` (Schnitte in den ersten 3 s, Verteilung der Einstellungslängen), `kamera` (Zoom-Stärke und -Dauer je Einstellung), `ton` (siehe unten) und `herkunft` (welcher Wert gemessen, welcher geschätzt ist);
- `werte.md`: das Messblatt, jeder Wert mit Herkunft, zum Übernehmen in `STIL.md`;
- `stilwerte.json`: Vorschlag für `stil.json -> profil.sound` (Sounds an Schnitten und Einblendungen, Musikpegel);
- `ton-bilder/`: je gefundenem Sound ein Bild mit Wellenform und Spektrogramm (mit Ton-Zusatz oben das Instrumental ohne Stimme), zum Gegenprüfen;
- `transkript.txt`, `bilder/` (ein Bild kurz nach jedem Wechsel und alle 1,5 s), `bogen-N.jpg` (Kontaktbögen, „Wechsel“ rot markiert).

`--neu` rechnet schon aufbereitete Videos neu. Mehrere Vorbilder: `referenz.py vergleichen <name> [<name2> …]` legt `vergleich.md` an: je Größe die Werte aller Vorbilder, was kaum schwankt (Streuung unter 25 %) ist der Stil, was stark schwankt ist Geschmack; darunter der gemeinsame Stil. Übernimm in `stil.json` nur, was Stil ist, und nenn den Rest dem Nutzer als Spielraum.

**Ton zerlegen.** Du kannst nicht hören, aber `messung.json -> ton` sagt dir, was im Ton passiert:
- je Sound: Zeit, Spitze, Länge, Art (`whoosh`, `klick`, `schlag`, `ton`, `sonstig`, eine Einordnung aus Länge und Klangfarbe, kein Hören) und worauf er landet (`schnitt`, `einblendung`, `wort` mit dem Wort, `frei`);
- Anteil der Schnitte und Einblendungen mit Sound (gezielt an jeder Stelle geprüft);
- Musik: ja oder nein, Pegel unter der Stimme (in LU mit Ton-Zusatz, sonst geschätzt), Tempo, wo sie einsetzt, abfällt und aussetzt.

Zwei Stufen, sag dem Nutzer, welche lief (steht in `ton.verfahren` und im Messblatt):
- **ohne Ton-Zusatz** (immer da): Sounds nur außerhalb der Sprache, Musik aus den Sprechpausen geschätzt. Liegen die Sounds unter der Stimme, findet diese Stufe sie nicht (Probe 26.11.2026: 0 von 7).
- **mit Ton-Zusatz** (optional, `referenz.py ton-zusatz`): trennt Stimme und Instrumental (Modell UVR MDX-Net, rund 150 MB mit onnxruntime, rund 20 s Rechenzeit je Minute Video auf einem M-Chip). Probe: 7 von 7 Sounds unter der Stimme gefunden, aber 13 gemeldet (Stimmreste, Nachhall, Schläge der Musik). „Sounds je 10 s“ fällt deshalb bis doppelt so hoch aus, „Schnitte mit Sound“ (gezielt geprüft) ist verlässlicher. Musikpegel rund 2 LU zu leise gemessen. **Biete den Zusatz an, wenn das Vorbild Sounds oder Musik hat; laden nur nach seinem Ja**, vorher `referenz.py ton-zusatz` ohne `--ja` zeigen (Größe, Zeit). Danach `vorbereiten <name> --neu`.

Prüf die Sounds, die den Stil tragen, an ihren Bildern in `ton-bilder/` (Ausschlag im Instrumental auf der roten Linie = echter Sound; nur schwache Flecken = Stimmrest).

### 2. Ansehen und zerlegen
Erst alle Kontaktbögen ansehen, dann einzelne Bilder aus `bilder/` an den Stellen, an denen etwas passiert. Dazu `messung.json` und `transkript.txt` lesen. Für jedes Element festhalten, **was** es ist, **wann** es kommt (Auslöser im gesprochenen Text) und **wie** es aussieht:

| Element | Worauf achten |
|---|---|
| Bildaufbau | Vollbild-Sprecher, geteilt (wo liegt die Naht, was steht in welcher Hälfte), Karte, Wechsel zwischen Aufbauten und wie oft |
| Captions | Wörter pro Einblendung, Zeilen, Groß- oder Kleinschreibung, Schrift (Art, Gewicht), Farbe, Hervorhebung, Lage im Bild (in Prozent von unten), Schatten oder Box |
| Hook | Was in den ersten zwei Sekunden im Bild ist, Text am Anfang, wie lange er steht |
| Tempo | Wechsel pro 10 Sekunden, kürzeste und längste Einstellung, Wörter pro Minute, Pausen |
| Zoom und Bewegung | Zoomt das Kamerabild, wie stark, hart oder weich, an welchen Stellen |
| Einblendungen | Titel, Zahlen, Belege, Grafiken, B-Roll: Auslöser, Dauer, Lage, Ein- und Ausstieg |
| Farbe | warm oder kühl, Kontrast, dunkel oder hell, Hintergrund |
| Ton | Lautheit, Musik ja oder nein und wie laut unter der Stimme, Sounds je 10 s, ihre Art und worauf sie landen (alles aus `messung.json -> ton` und `werte.md`; selbst hören kannst du nicht: sag dem Nutzer, ob mit oder ohne Ton-Zusatz gemessen wurde) |
| Schluss | Wie endet das Video, Aufforderung, Schleife |

Was du nicht sicher erkennst, schreibst du als offen auf, statt zu raten.

### 3. `STIL.md` schreiben
Eine Seite in Klartext, so dass der Nutzer sie versteht und du beim nächsten Schnitt danach arbeiten kannst:

- **Kurz:** der Style in zwei Sätzen.
- **Elemente:** die Tabelle aus Schritt 2, ausgefüllt, mit Zeitstempeln aus dem Referenzvideo als Beleg. **Jeder Wert trägt in Klammern seine Herkunft:** (gemessen) aus `werte.md` und `messung.json`, (gesehen) was du im Bild abliest (Schrift, Farbe, Grafikart), (geschätzt) was unsicher ist oder du ableitest. Die Herkunft der Messwerte steht im Messblatt, übernimm sie unverändert.
- **So schneide ich in diesem Style:** Regeln für den Schnittplan (Captions pro Einblendung, wo Zooms, wann Titel, wie oft Einblendungen, Hook-Text ja oder nein, Sounds).
- **Geht mit dem Programm / geht noch nicht:** ehrlich getrennt. Was das Programm nicht kann (zum Beispiel animierte Grafik-Panels, Ein-Wort-Captions mit Animation), steht hier mit dem nächstbesten Ersatz.
- **Offen:** was du nicht erkennen konntest.

### 4. `stil.json` schreiben
Nur Werte, die das Programm umsetzt. Der Block `profil` hat denselben Aufbau wie `config/style-profile.json` und überschreibt beim Schnitt in diesem Style die Werte des Nutzers. Erlaubt sind die Abschnitte `captions`, `hook_text`, `grade`, `zoom`, `title_behind_head`, `cards`, `markers`, `layouts` und seit 26.11.2026 `sound`. Alles andere wird ignoriert.

Für `sound` übernimm den Vorschlag aus `stilwerte.json`:
- `auto` setzt Sounds an Schnitten und Einblendungen in der gemessenen Häufigkeit. Die Stellen werden gleichmäßig verteilt, mit der Spitze auf dem Ereignis. Wo der Schnittplan schon einen Sound hat, kommt keiner dazu.
- `music_below_dialogue_lu` ist der Musikpegel vor dem Ducken, das Ducken ist schon herausgerechnet. Musik selbst bringt der Style nicht mit, die Datei wählt der Nutzer (`EDIT-PLAN.music`).

Sounds auf einzelnen Wörtern (`landet: wort`) setzt das Programm nicht von allein: Schreib sie als Regel in `schnittplan` und setz sie im Schnittplan an passende Wörter.

```json
{
 "name": "spooner",
 "titel": "Spooner-Stil",
 "kurz": "Geteiltes Bild: Grafik oben, Sprecher unten, ein großes Wort als Caption.",
 "referenzen": ["ref_spooner_Dflz591Rb5x.mp4"],
 "profil": {
  "captions": {"preset": "helvetica", "size_px_at_1080": 84, "center": [0.5, 0.62], "lines": 1, "max_words": 1},
  "hook_text": {"use": false},
  "grade": {"preset": "moody"},
  "zoom": {"default_talking": [1.0, 1.04]}
 },
 "schnittplan": ["Captions: genau ein Wort, in Großbuchstaben geschrieben", "Kein Hook-Text", "Zahlen als Titel hinter dem Kopf"],
 "geht_noch_nicht": ["animierte Grafik-Panels in der oberen Bildhälfte"]
}
```

Werte nicht schätzen, sondern am Bild messen: Lage der Caption in Prozent der Bildhöhe von unten, Schriftgröße im Verhältnis zur Bildbreite (bei 1080 px Breite in px). Als Look nur einen vorhandenen nehmen (`assets/luts/presets.json` oder ein eigener in `eigene/looks/`).

### 5. Prüfen und zeigen
Im Workspace erscheint der Style unter „Eigene Styles“ mit Vorschau. Sag dem Nutzer in wenigen Sätzen, was du übernommen hast, was nicht geht und was offen ist. Bitte ihn, die Vorschau anzusehen.

## Einen Style verwenden

- **Für ein Video:** In `reels/<id>/reel.json` das Feld `"stil": "<name>"` setzen. `durchlauf.py fertig` legt dann die Werte aus `stil.json` über das Stilprofil dieser Version. Den Schnittplan schreibst du nach den Regeln aus `STIL.md`.
- **Als Standard:** Der Nutzer klickt im Workspace „Als meinen Standard übernehmen“, oder du trägst die Werte ins Stilprofil ein (mit Datum in `_changes`).
- Ohne Ansage gilt das Stilprofil des Nutzers.

## Eigene Bausteine

| Baustein | Ordner | Verwendung |
|---|---|---|
| Look (`.cube`) | `eigene/looks/` | erscheint im Workspace bei den Looks; `grade.preset` = Dateiname ohne Endung |
| Sound (`.wav`, `.mp3`, `.m4a`) | `eigene/sounds/` | im Schnittplan als `sfx` mit `file: "<voller Pfad>"`, oder als neue Sound-Art im Stilprofil unter `sound.kinds` |
| Referenzvideo | `eigene/referenzen/<name>/` | Grundlage für einen eigenen Style, siehe oben |

## Herkunft des Vorgehens

Die Tonzerlegung folgt in der Machart dem quelloffenen Projekt rea-video (Apache-2.0): Trennung über ein ONNX-Modell, Sounds als Pegelanstiege, Art aus Länge und Klangfarbe, Tempo aus der Autokorrelation. Code ist nicht übernommen, die Umsetzung in `engine/ton.py` ist eigene. Das Trennmodell (UVR MDX-Net Inst HQ 3, Modell-Verzeichnis des UVR-Projekts, Prüfsumme in `engine/ton.py`) liegt nicht im Paket. Es wird erst auf Wunsch des Nutzers geladen und nicht weitergegeben. Eine Lizenz nennt das UVR-Projekt für das Modell nicht ausdrücklich. Das zweite Modell aus rea-video (BandIt v2, CC BY-SA 4.0) ist bewusst nicht dabei, weil es nur aus der Veröffentlichung eines Dritten zu laden ist.

**Windows:** Die Stufe ohne Zusatz und die Bild-Zahlen laufen dort gleich (numpy, scipy, ffmpeg). Der Ton-Zusatz braucht onnxruntime, das es für Windows gibt; geladen wird es über `uv`. Unter Windows ist das ungeprüft.
