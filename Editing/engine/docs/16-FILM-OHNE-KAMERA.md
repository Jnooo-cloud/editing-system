# Film ohne Kamera

Ein ganzes Video nur aus Animationen, Bildern und Clips, ohne Rohaufnahme. Gedacht für Erklärvideos, Firmenkanäle ohne Gesicht und Videos aus KI-B-Roll. Der Sprecherton gibt den Takt vor: Jede Szene steht, solange ihr Satz gesprochen wird.

## Ablauf

1. **Anlegen:** `zsh pipeline/run ../engine/film.py neu "<Titel>"`. Das legt `reels/<id>/film/film.json` mit zwei Beispiel-Szenen an und `Videos/<Titel>/Export/`.
2. **Skript:** Ein Satz pro Szene. Zahlen so schreiben, wie sie im Bild stehen sollen.
3. **Sprecherton:** Eine Datei (wav, mp3, m4a) nach `reels/<id>/film/` legen und in `film.json` unter `ton` eintragen. Das ist eine eigene Aufnahme des Nutzers oder eine Stimme aus einem verbundenen Dienst (siehe unten). Ohne Ton entsteht ein stummer Film mit geschätzten Längen, gut für einen ersten Blick.
4. **Szenen bauen:** Pro Satz eine Szene in `film.json` (Aufbau unten).
5. **Storyboard zeigen, bevor gerendert wird:** `film.py storyboard --reel <id>` legt ein Bild je Szene auf einen Bogen (`film/storyboard/`), auch ohne Sprecherton. Zeig dem Nutzer den Bogen mit den Sätzen in Reihenfolge. Dann wartest du auf sein Okay (er kann im Fach rechts Szenen anklicken, Notizen hinterlassen und „Passt so, weiter“ drücken), danach kommt die Station Stimme, erst dann `film.py fertig`. Nur bei „mach einfach durch“ renderst du gleich weiter und sagst in einem Satz, wo er Storyboard und Ton findet. Guthaben (Stimme, Bilder, Clips aus einem Dienst) nie ohne sein Ja. Hat er nur eine Idee und noch kein Skript: `docs/20`.
6. **Prüfen:** `film.py zeiten --reel <id>` zeigt, wann welche Szene läuft. `film.py standbild --reel <id> 2 8.5` zieht Prüfbilder und ab zwei Bildern einen Kontaktbogen (`film/stills/kontaktbogen.png`). Sieh dir den Bogen an, ein Einzelbild nur, wenn dort etwas nicht zu erkennen ist.
7. **Rendern:** `film.py fertig --reel <id>` (mit `--4k` in 2160 x 3840). Jeder Lauf ist eine neue Version in `Videos/<Titel>/Export/` und erscheint im Workspace. Ein Film von 60 Sekunden rechnet rund eine Minute.
8. **Ansehen wie jedes Video:** Kontaktbogen mit ein bis zwei Bildern pro Sekunde aus dem fertigen Video ziehen. Einzelne Standbilder übersehen Fehler in der Bewegung.

## film.json

```json
{"thema": "nacht",
 "ton": "sprecher.wav",
 "musik": "musik.mp3",
 "untertitel": true,
 "szenen": [
  {"text": "Achtzig Angebote im Monat.", "kopf": "*80* Angebote im Monat", "baustein": "zaehler", "props": {"titel": "Angebote", "wert": 80}},
  {"text": "So sieht das im Alltag aus.", "kopf": "Im *Alltag*", "clip": "buero.mp4", "ab": 2.0},
  {"text": "Nach sechs Monaten ist es bezahlt.", "bild": "kalender.png"},
  {"dauer": 2.5, "baustein": "wortmarke", "props": {"text": "Fertig"}}
 ]}
```

| Feld | Bedeutung |
|---|---|
| `thema` | Name eines Themas der Animations-Library (`glas-blau`, `nacht`, `hell`, `kontrast` oder ein eigenes) oder ein Objekt mit Werten. Fehlt es, gilt das Standard-Thema des Nutzers. |
| `ton` | Sprecherton. Der `text` jeder Szene muss dem entsprechen, was dort gesagt wird, in derselben Reihenfolge. |
| `musik` | Optional, läuft leise unter dem Sprecher (`musik_pegel`, Standard 0.12). Nur Musik, an der der Nutzer die Rechte hat. |
| `untertitel` | Wörter unten im Bild im Takt des Tons. Der Wortlaut kommt aus `text`, die Zeiten aus dem Ton. `false` schaltet sie ab. |
| `szenen[].text` | Der gesprochene Satz. Ohne Text braucht die Szene `dauer` in Sekunden. |
| `szenen[].kopf` | Überschrift über der Grafik. `*Wort*` steht in der Akzentfarbe. Kurz halten, sie darf nichts behaupten, was die Grafik darunter nicht zeigt. |
| `szenen[].baustein` + `props` | Ein Baustein der Animations-Library, auch ein eigener oder eine Lottie-Animation (`docs/15`). Liste: `../engine/grafik.py bausteine`. |
| `szenen[].bild` | Standbild im Vollbild mit langsamem Zoom (png, jpg, webp). `props`: `zoom` (Prozent, Standard 8), `dunkel` (Abdunkeln oben und unten, Standard 35). |
| `szenen[].clip` | Clip im Vollbild ohne seinen Ton (mp4, mov, m4v, webm), auf das Hochformat zugeschnitten. `ab`: Startsekunde im Clip. Ist der Clip kürzer als der Satz, bleibt sein letztes Bild stehen. |

Bilder, Clips und Ton findet das Programm mit ihrem Dateinamen in `reels/<id>/film/`, in `reels/<id>/film/material/` und im Belege-Ordner des Videos (`Videos/<Titel>/Belege/`).

## Gestaltung

- Pro Gedanke ein Motiv. Lieber eine große Zahl als eine Karte mit vier Zeilen Kleintext.
- Abwechseln: Nach zwei, drei Bausteinen ein Bild oder ein Clip, sonst wirkt der Film wie eine Folienfolge.
- Passt kein Baustein, einen eigenen bauen (`docs/15` → Eigene Bausteine) und mit `grafik.py probe` ansehen, bevor er in den Film kommt.
- Zahlen im Bild müssen stimmen. Beispielwerte als Beispiel kennzeichnen.

## Stimme, Bilder und Clips aus verbundenen Diensten

Hat der Nutzer einen Dienst verbunden und im Workspace unter „Assistent → Dienste“ angehakt (Stimme, Bildgenerator, Video-Generator wie Higgsfield), kann der Assistent Sprecherton, Bilder und Clips dort erzeugen lassen. Es gilt die Regel für verbundene Dienste: vorher in einem Satz sagen, was erzeugt wird und dass es Guthaben kostet, und auf das Ja warten, für jeden einzelnen Auftrag. Das Ergebnis mit `zsh pipeline/run holen.py --reel <id> "<Adresse oder Pfad>" --name "<Name>"` ablegen, dann mit dem Dateinamen in `film.json` eintragen. Für Clips das Hochformat 9:16 bestellen.

Nutzungsrechte liegen beim Nutzer: Manche Dienste erlauben gewerbliche Nutzung erst ab einem bezahlten Tarif.

## Grenzen

- Nur Hochformat (1080 x 1920, mit `--4k` doppelt).
- Keine Zeitleiste mit Spuren. Der Nutzer kann im Workspace aber selbst Hand anlegen: Im Fach rechts klappt ein Klick eine Szene auf, dort ändert er Überschrift, Baustein und dessen Felder, Bild oder Clip (aus dem vorhandenen Material), Thema und Untertitel, und rendert dann eine neue Version. Mit Sprecherton bleiben Text und Reihenfolge fest. Neue Szenen, eine andere Stimme und neues Material laufen weiter über den Chat. **Lies vor einer eigenen Änderung die aktuelle `film.json`**, damit du nichts überschreibst, was er von Hand geändert hat (Vermerke in `versions/<V>/NOTE.txt`).
- Keine technische Abnahme wie beim geschnittenen Video. Ansehen ist Pflicht.
- Der Text einer Szene muss zum Ton passen. Weicht er stark ab, meldet `zeiten` die Szene als nicht gefunden und hängt sie an die vorige.

## Animationsstile (seit 24.11.2026)

| Stil | In `film.json` | Wirkung | Rechenzeit |
|---|---|---|---|
| Motion-Grafik (`karten`, Standard) | nichts | wie bisher | rund 1 Minute je 60 s Film |
| Motion-Grafik mit Tiefe (`studio`) | `"bewegung": "feder", "look": "studio", "untertitel_stil": "leise", "fps": 24, "unschaerfe": 4` | dieselben Bausteine, aber Einstieg per Feder, Kamera fährt langsam, leise Untertitel, Film-Takt, Bewegungsunschärfe | gut zehnmal so lang, rund 27 s je Sekunde Film (gemessen: 4,7 s Film in 127 s statt 10 s) |
| 3D-Szene (`welt`) | `"stil": "welt"` plus Szene | feste 3D-Szene, pro Satz eine neue Kamera-Lage: `docs/21-FILM-ALS-EINE-WELT.md` | 5 bis 9 s je Sekunde Film in normal, je nach Fülle der Szene |

Hat der Nutzer den Stil nicht genannt, zeigst du ihm die Stile mit Bild und Rechenzeit, bevor du anlegst (`docs/13` → Stationen und Abstimmung). Später wählt er Motion-Grafik oder Motion-Grafik mit Tiefe im Workspace (Fach des Films, „Animationsstil“) oder sagt es im Chat. Eine Welt baust du auf Ansage („mach den Film als eine Welt“). **Vor jedem Render in Studio oder Welt nennst du die Zeit:** `film.py zeit --reel <id>`.

## Stile je Szene mischen (seit 26.11.2026)

Ein Film darf pro Szene einen eigenen Stil haben. Dafür trägt die Szene `"stil": "karten"`, `"studio"` oder `"welt"`; Szenen ohne `stil` haben den Stil des Films. Sobald mehr als ein Stil dabei ist, rendert `film.py` den Film in Abschnitten (aufeinanderfolgende Szenen gleichen Stils), jeden mit seiner Bühne, und verbindet sie mit einer Überblendung von 0,4 s, die die Länge nicht ändert. Die Zeiten kommen weiter aus dem ganzen Sprecherton.

```json
{"thema": "nacht", "ton": "sprecher.wav",
 "welt": {"dinge": [{"id": "schild", "art": "schild", "text": "Schnitt", "ort": [1.2, -1]}]},
 "szenen": [
  {"text": "Der Schnitt frisst den halben Tag.", "baustein": "zaehler", "props": {"wert": 4, "einheit": " h"}},
  {"stil": "studio", "text": "Dabei ist das meiste Routine.", "baustein": "aussage", "props": {"zeile1": "Pausen raus,", "zeile2": "Captions rein."}},
  {"stil": "welt", "text": "Am Ende steht das Video bereit.", "blick": "nah", "auf": "schild", "tu": [{"was": "text", "wer": "schild", "text": "fertig", "wort": 3}]}]}
```

- **Wann mischen:** wenn es dem Inhalt dient. Zahlen, Listen, Aussagen als Motion-Grafik; ein ruhiger Moment oder ein Angebot mit Tiefe; ein Ablauf, Mengen oder „rein und raus“ als 3D-Szene. Lieber zwei, drei längere Abschnitte als jede Szene anders: jeder Wechsel ist eine Überblendung.
- **Was für den ganzen Film gilt:** Takt (24 Bilder pro Sekunde, sobald Tiefe oder 3D dabei ist, sonst 30), Thema, Untertitel und Untertitel-Stil (leise, sobald Tiefe oder 3D dabei ist), Ton und Musik.
- **3D-Szenen** brauchen wie sonst `"welt": {"dinge": [...]}` oben im Film und je Szene `blick`, `auf`, `tu` (`docs/21`). Alle 3D-Abschnitte teilen sich dieselbe Welt. `"qualitaet": "blender"` gilt im gemischten Film nicht, die 3D-Abschnitte rechnen dann in „fein“.
- **Motion-Grafik und Tiefe** brauchen je Szene einen Baustein, ein Bild oder einen Clip.
- **Vorher sagen, wie lange es dauert:** `film.py zeit --reel <id>` schätzt je Abschnitt und zählt zusammen. `film.py zeiten` und `storyboard` zeigen den Stil je Szene in eckigen Klammern.
- **Im Workspace** steht der Stil an jeder Storyboard-Kachel. Der Nutzer stellt ihn im Szenen-Dialog um; mit „Änderungen umsetzen“ kommt bei dir „Szene 3: als 3D-Szene (stil welt)“ an. Dann trägst du `stil` ein und ergänzt, was der neue Stil braucht (bei `welt` Blick, Ziel, Ereignisse und, falls noch keine Welt da ist, die Dinge; bei `karten`/`studio` einen passenden Baustein), ziehst das Storyboard neu und zeigst es.
