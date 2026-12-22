# Animations-Library: Grafik-Bausteine für Videos

Die Library hat fertige, animierte Grafiken, die genau auf dem gesprochenen Wort erscheinen: Zähler, Checkliste, Warnung, Browser-Fenster, Code, Tacho und mehr. Es gibt sie in drei Formaten (siehe unten): als Karte über dem laufenden Bild, in der oberen Bildhälfte oder als Vollbild. Statt für jedes Video eine eigene Seite zu bauen, setzt du Bausteine mit Werten ein. Das ist schneller, sieht einheitlich aus und der Nutzer kann Farben und Schrift selbst bestimmen.

Nur im Hochformat.

## Formate

| Format | Wirkung | Wann |
|---|---|---|
| `karte` | Die Karte schwebt über dem laufenden Bild, der Sprecher bleibt, wie er ist. Sie darf mitten im Satz kommen und wieder gehen. | Standard. Eine Zahl, ein Stichwort, ein kurzer Beleg zum gesprochenen Satz. Ruhigste Variante, kein Wechsel des Bildaufbaus. |
| `oben` | Grafik in der oberen Bildhälfte, der Sprecher rutscht nach unten (Aufbau `split_top`), Captions an der Naht. | Wenn über mehrere Sätze hinweg Grafiken durchlaufen (Erklärfilm-Stil, wie der Style spooner). |
| `voll` | Die Grafik füllt das ganze Bild, solange der Satz läuft. Captions liegen darüber. | Selten und kurz: eine Aufzählung oder ein Ablauf, der die volle Aufmerksamkeit braucht. |

Das Format gilt für einen ganzen Satz (Take). Es steht in der spec als `format` für alle Sätze oder als Feld `format` an der ersten Szene eines Satzes. Bei `karte` bleiben Titel hinter dem Kopf und Belegkarten des Satzes erhalten, bei `oben` und `voll` entfallen sie. Die Karte sitzt im oberen Bilddrittel (`karte_y` = Mitte in Pixeln von oben bei 1920 Höhe, Standard 430; `karte_skala`, Standard 0,78). Liegt dort der Hook-Text oder der Kopf, die Lage anpassen und ein Standbild prüfen.

## Bausteine

`zsh pipeline/run ../engine/grafik.py bausteine` listet alle mit ihren Feldern. Stand 20.11.2026:

| Schlüssel | Was | Wichtige Felder |
|---|---|---|
| `wortmarke` | ein großes Wort als Motiv | `text`, `unter` |
| `aussage` | zwei starke Zeilen, die zweite in Akzentfarbe | `zeile1`, `zeile2` |
| `zaehler` | Zahl läuft hoch, Balken füllt sich | `titel`, `wert`, `einheit`, `nachkomma`, `von`, `unter` |
| `punkte` | Anteil als Punkte-Raster (69 von 100) | `titel`, `anteil`, `unter` |
| `warnung` | rote Karte mit Warnzeichen | `titel`, `chips` (eine Zeile je Stichwort) |
| `checkliste` | Schritte, die sich nacheinander aufdecken | `titel`, `punkte` (eine Zeile je Schritt), `sichtbar`, `erledigt`, `takt` |
| `fortschritt` | Balken läuft bis zu einem Wert | `titel`, `etikett`, `zeile`, `wert` |
| `browser` | eine Website als Fenster | `adresse`, `marke`, `ueberschrift`, `knopf` |
| `code` | Code erscheint Zeile für Zeile | `titel`, `zeilen`, `marke` |
| `tacho` | Zeiger schlägt aus, darunter ein Status | `titel`, `wert`, `text`, `chip` |
| `vergleich` | zwei Säulen nebeneinander | `titel`, `links`, `wert_links`, `rechts`, `wert_rechts`, `einheit` |
| `chat` | Sprechblasen poppen nacheinander auf | `nachrichten` (eine je Zeile, Antwort beginnt mit `>`) |
| `zitat` | ein Satz mit Quellenangabe | `text`, `quelle` |

Fehlende Felder nimmt der Baustein aus seinen Standardwerten. Zahlen, die im Bild stehen, müssen stimmen: nur zeigen, was der Nutzer sagt oder was belegt ist. Eine Quelle steht im Feld `quelle` der Szene.

## Ablauf

1. **Wörter ansehen:** `zsh pipeline/run ../engine/grafik.py woerter --reel <id>` zeigt je Take die Wörter mit Nummer und Sekunde. Dieselbe Zählung wie bei Captions und Titeln.
2. **`reels/<id>/grafik/spec.json` schreiben:**

```json
{"format": "karte",
 "szenen": [
  {"take": 2, "wort": 7, "baustein": "zaehler", "props": {"titel": "So viele Websites laufen auf PHP", "wert": 70}},
  {"take": 2, "wort": 17, "baustein": "warnung", "props": {"titel": "Massive Sicherheitslücke"}}
 ]}
```

   Eine Szene beginnt beim genannten Wort und steht, bis im selben Take die nächste kommt. Die erste Szene eines Takes steht ab dem Schnitt. `thema` nur eintragen, wenn dieses Video ein anderes Thema bekommen soll als der Standard des Nutzers.
3. **Prüfen:** `zsh pipeline/run ../engine/grafik.py standbild --reel <id> 12.5 14.0` legt Bilder nach `reels/<id>/grafik/stills/`. Ansehen, bevor du renderst.
4. **Rendern und eintragen:** `zsh pipeline/run ../engine/grafik.py film --reel <id> --eintragen` rendert je Take die Grafik nach `reels/<id>/grafik/` und trägt sie im Schnittplan ein: bei `oben` als `broll` mit `layout: split_top`, bei `karte` und `voll` als `motion` (Bildfolge über dem Bild).
5. **Wie gewohnt weiter:** `durchlauf.py korrektur` (wenn es schon einen Export gibt) und `durchlauf.py fertig`.

Voraussetzung: Die Version hat einen Schnitt-Vermerk (nach `rohschnitt` oder `fertig`). Ändert sich der Schnitt (anderer Take, Satz raus), verschieben sich die Zeiten: `grafik.py film` danach neu laufen lassen.

## Themen

Ein Thema legt Farben, Schrift, Ecken und Glas-Look aller Bausteine fest. Mitgeliefert: `glas-blau`, `nacht`, `hell`, `kontrast`. Der Nutzer passt sie im Workspace (Bereich Animationen) an und speichert eigene. Ablage: `eigene/animationen/themen.json`, der Standard steht in `eigene/animationen/einstellung.json`.

Sagt der Nutzer „mach die Grafiken in meinen Farben“, legst du ein eigenes Thema an (Felder wie in `themen.json`: `bg`, `glow`, `karte`, `karte_deckung`, `rand`, `text`, `text2`, `akzent`, `gut`, `schlecht`, `warn`, `schrift`, `radius`, `glas`, optional `basis`) und setzt es als Standard.

## Im Workspace

- **Bereich Animationen:** Galerie aller Bausteine, sie laufen dort live, mit Filter nach Schlagworten, Suche und „Meine“. Thema wählen, anpassen, speichern, als Standard setzen. Ein Klick auf einen Baustein öffnet ihn groß mit seinen Feldern. „Im Chat verfeinern“ schickt den Wunsch des Nutzers mit der richtigen Datei an dich, „+ Neuer Baustein“ beginnt einen neuen.
- **Bereich Schnitt, Reiter Material:** Bausteine lassen sich auf einen Satz in der Zeitleiste ziehen (sie landen als Karte). Werte und Format stellt der Nutzer im Reiter Auswahl ein. „Als neue Version rendern“ rendert Grafik und Video ohne Assistent.

## Eigene Bausteine: anpassen, verfeinern, neu bauen

Jeder Baustein ist eine Datei. Die mitgelieferten stehen in `motion/library/bausteine.js`, die des Nutzers einzeln in `eigene/animationen/bausteine/<schlüssel>.js`. Ein Verzeichnis pflegt niemand: Galerie, Filter und `grafik.py bausteine` lesen Name, Beschreibung, Schlagworte und Felder direkt aus den Dateien.

| Wunsch des Nutzers | Was du tust |
|---|---|
| „Mach den Zähler größer“, „Balken in Grün“, „weicher einblenden“ | Gibt es `eigene/animationen/bausteine/<schlüssel>.js` noch nicht: Der Workspace legt sie beim Klick auf „Im Chat verfeinern“ an (Kopie des Originals). Sonst kopierst du den Block des Bausteins aus `motion/library/bausteine.js` in eine neue Datei mit dem Kopf unten. Dann änderst du nur diese Datei. Gleicher Schlüssel = die Fassung des Nutzers ersetzt das Original. |
| „Ich brauche eine Grafik, die es nicht gibt“ | Neue Datei mit neuem Schlüssel (Kleinbuchstaben, Ziffern, Unterstrich, 2 bis 24 Zeichen). |
| „Zurück zum Original“ | Die Datei löschen. |

**Aufbau einer Datei**

```js
(() => { const { esc, a, kl, aus, weich, teil, zahl, liste, rgb } = ESLib.h;
ESLib.neu('preisschild', {
  name: 'Preisschild', kurz: 'Alter Preis durchgestrichen, neuer groß', tags: ['zahl', 'vergleich'],
  std: { titel: 'Nur diese Woche', alt: 99, neu: 49, einheit: '€' },
  felder: [['titel', 'Überschrift'], ['alt', 'Alter Preis', 'zahl'], ['neu', 'Neuer Preis', 'zahl'], ['einheit', 'Einheit']],
  html: (p, T) => `<div class="esl-ttl">${esc(p.titel)}</div> …`,
  zeig: (el, t, p, T) => { const e = aus(teil(t, .3, .8)); el.querySelector('.n').textContent = zahl(p.neu * e); }
});
})();
```

- `html(p, T)` baut den Inhalt einer Karte von 864 × 628 Pixeln. `p` = Werte der Felder, `T` = Thema (`T.akzent`, `T.text`, `T.text2`, `T.gut`, `T.schlecht`, `T.warn`, `T.karte`, `T.bg`, `T.schrift`, `T.radius`). Farben immer aus dem Thema nehmen, nie fest eintragen, sonst passt der Baustein nicht mehr zu den Farben des Nutzers.
- `zeig(el, t, p, T)` stellt den Zustand zur Zeit `t` (Sekunden seit Beginn der Szene). **Der Zustand hängt nur von `t` ab:** keine Zufallswerte, keine `setTimeout`, keine laufenden CSS-Animationen oder Übergänge. Sonst ruckelt oder springt es im Video.
- Helfer: `teil(t, start, dauer)` → 0 bis 1, `aus(x)` weich auslaufend, `weich(x)` weich an beiden Enden, `kl(x, min, max)`, `zahl(v, nachkomma)` deutsch formatiert, `liste(text)` Zeilen als Liste, `a(farbe, deckung)` Farbe mit Durchsicht, `esc(text)` für alles, was der Nutzer eingibt.
- `felder`: `[schlüssel, Beschriftung, Art]`, Art `zahl`, `lang` (mehrzeilig) oder leer für Text. `tags` (Schlagworte) aus: `text`, `zahl`, `liste`, `fenster`, `hinweis`, `vergleich`, `dialog`, `beleg`, `ablauf`, `hook`, `technik`. Neue sind erlaubt, sparsam.
- Fertige Klassen: `esl-ttl` (Überschrift), `esl-sub` (leise Zeile), `esl-feld` (eingelassene Fläche), `esl-chip` mit `gut`, `schlecht`, `warn`, `akzent`, `esl-balken`, `esl-mono`.
- Mit `ohneKarte: true` zeichnet der Baustein frei auf 1080 × 960 statt in eine Karte, mit `rot: true` bekommt die Karte die Warnfarbe.

**Immer ansehen, bevor du fertig meldest:** `zsh pipeline/run ../engine/grafik.py probe <schlüssel> 0.4 1.5 3 --format karte` legt Bilder nach `eigene/animationen/probe/`. Lies sie und prüf: Text nicht abgeschnitten, nichts überlappt, Zahl und Beschriftung lesbar, der Zustand am Ende ruhig. Meldet die Seite einen Fehler, steht er in der Ausgabe. Mit `--werte '{"wert": 1234567}'` prüfst du lange Werte.

Der Workspace lädt geänderte Bausteine nach deiner Antwort von selbst neu. Videos, die den Baustein schon enthalten, ändern sich erst beim nächsten Render ihrer Grafik.

## Fremde Animationen (Lottie)

Der Nutzer kann fertige Animationen im Lottie-Format hinzufügen (animierte Icons, Sticker, kleine Illustrationen): im Workspace unter Animationen → „+ Lottie-Datei“, mit Link zur Quelle. Annahme: `.json` oder `.lottie`, reine Vektor-Animation oder mit eingebetteten Bildern.

- Ablage: `eigene/animationen/lottie/<name>.json`, daneben `<name>.herkunft.json` (Quelle, Lizenz-Notiz, Datum). Die Herkunft nie löschen oder leeren.
- Jede Datei wird ein eigener Baustein mit dem Schlüssel `l_<name>` (steht in `grafik.py bausteine`). Felder: `titel` (Zeile darunter), `groesse` und `tempo` in Prozent, `schleife` (1 = wiederholen, 0 = einmal).
- Sie steht frei im Bild, ohne Karte. Am besten im Format `karte` (über dem laufenden Bild). Farben und Formen kommen aus der Datei, nicht aus dem Thema.
- Abgespielt wird mit lottie-web (MIT-Lizenz, `motion/library/lottie.min.js`), Bild für Bild über die Zeit gesteuert.
- Funktioniert nicht: Animationen, die Bilder von außen nachladen, und Expressions, die lottie-web nicht kennt. Deshalb vor dem Einsatz `grafik.py probe l_<name>` ansehen.

**Du lädst keine fremden Animationen von dir aus herunter.** Der Nutzer wählt und lädt sie selbst, weil er die Lizenz für seinen Zweck prüfen muss. Du darfst ihm sagen, wo er suchen kann und worauf er achten soll.

**Quellen und Lizenzen** (Stand 20.11.2026, bei Kundenprojekten selbst nachlesen):

| Quelle | Was | Lizenz laut Anbieter |
|---|---|---|
| lottiefiles.com (öffentliche Animationen) | Lottie-Animationen | „Lottie Simple License“ (https://lottiefiles.com/page/license, gelesen am 20.11.2026): Nutzung, Änderung und Veröffentlichung auch kommerziell erlaubt, Namensnennung nicht nötig. Weitergegebene Dateien behalten diese Lizenz. Nicht erlaubt: Dateien sammeln, um einen ähnlichen Dienst zu bauen. Für kostenpflichtige Animationen dort nicht geprüft. |
| Vorlagen für After Effects, Premiere, DaVinci (Mixkit, Adobe Stock, Motion Array) | Projektdateien | Technisch nicht nutzbar: Sie laufen nur in diesen Programmen. |
| Stock-Videos und Overlays (Mixkit, Pixabay) | Videodateien | Als B-Roll über `Belege/` nutzbar. Lizenz je Datei auf der Seite des Anbieters prüfen, hier nicht geprüft. |

Fremde Dateien werden nie mit dem Paket weitergegeben. Sie gehören dem Nutzer und liegen nur in seinem `eigene/`-Ordner.

## Wenn ein Baustein fehlt

**Vor dem Schnittplan bzw. Storyboard:** `zsh pipeline/run ../engine/grafik.py zaehlen --reel <id>` zeigt, welche Bausteine die letzten Videos dieses Profils wie oft nutzten, und die eigenen. Nimm einen Baustein nur, wenn er den Satz wirklich trägt, und nicht in jedem Video denselben an derselben Stelle. Will der Nutzer einen festen Look („immer meine drei Grafiken“), steht das in `GELERNT.md` und gilt.

**Braucht ein Satz eine Grafik, die es nicht gibt** (Kurve über Jahre, zwei Töpfe im Vergleich …), baust du sie als **eigenen Baustein** (Abschnitt oben), nicht als einmalige Seite: `eigene/animationen/bausteine/<schlüssel>.js` mit `name`, `kurz`, `tags`, `felder` und `herkunft: '<Titel des Videos>'`. Dann `grafik.py probe <schlüssel> …` und die Bilder prüfen. Erst wenn nichts abgeschnitten ist und nichts überlappt, nimmst du ihn ins Video. Was die Prüfung nicht besteht, bleibt nicht liegen (Datei löschen). Sag dem Nutzer in einem Satz: „Die Grafik ‚Zinseszins-Kurve‘ liegt jetzt in deiner Library.“ Sie steht in der Galerie unter „Meine“, er kann sie dort umbenennen oder löschen, und beim nächsten Video ist sie wählbar. Eine HTML-Seite mit fester Uhr (`docs/06`) nur für das, was kein Kartenformat sein kann.

## Bewegung „Feder“ und neue Helfer (seit 24.11.2026)

- Helfer für eigene Bausteine: `feder(t)` (gedämpfte Feder, schwingt rund 4 % über, ruhig nach 0,45 s; `feder(t, k, c, m)` für eigene Werte), `einaus(x)` (kubisch ein und aus, für alles, was über eine ganze Strecke fährt), `versatz(i, bilder)` (Startzeit des i-ten Elements einer Gruppe, 1 bis 3 Bilder Abstand). Gruppen nie gleichzeitig einblenden.
- Die Bühne kennt `bewegung: "feder"` (Einstieg per Feder, langsamer Kamerazug über die ganze Szene), `look: "studio"` (Abdunklung, Glühen, Körnung) und `untertitel_stil: "leise"`. Ohne diese Angaben sieht alles aus wie bisher. In Filmen ohne Kamera stehen sie in `film.json` (`docs/16`).
