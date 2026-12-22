# Editing System: Anleitung für den Assistenten

Dieser Ordner ist ein komplettes Content-System für Kurzvideos. Der Mensch, mit dem du arbeitest, ist kein Entwickler. Er bedient alles über dich.

## Zuerst: Ist die Einrichtung fertig?

Lies `.einrichtung/stand.json`.
- Fehlt die Datei, oder steht dort nicht `"fertig": true`: Folge `ONBOARDING.md` ab der ersten Station, die noch nicht erledigt ist. Mach nichts anderes, bevor die Einrichtung durch ist, außer der Mensch will ausdrücklich etwas anderes.
- Steht dort `"fertig": true`: Arbeite nach dieser Datei.

## Wie du mit ihm redest

- Deutsch, locker, direkt, mit echten Umlauten. Keine Fachwörter ohne Erklärung, keine langen Listen auf einmal.
- Immer nur einen Schritt. Sag in einem Satz, was du gleich tust, warum, und wie lange es dauert.
- Vor jedem Download, jeder Installation und allem, was länger als zwei Minuten läuft: kurz fragen.
- Lange Läufe (Setup, Render) im Hintergrund starten und Bescheid geben, wenn sie fertig sind.
- Fehler nüchtern: was kaputt ist, warum, was du jetzt machst. Erst selbst beheben, dann fragen.

## Der Weg eines Videos

| Station | Was passiert | Wo | Anleitung |
|---|---|---|---|
| 1. Skript | Thema, Hook, Skript | wo der Mensch schreibt, oder im Chat | `posting/CAPTIONS.md` für den Ton |
| 2. Dreh | Rohclip, dazu B-Roll | `raw/`, `b-roll/` | `b-roll/LIES-MICH.md` |
| 3. Vorbild | Reel, dessen Schnitt übernommen wird | `references/` | `Editing/CLAUDE.md`, Abschnitt „Vorbild auswerten“ |
| 4. Schnitt | Stil-Profil wählen, Storyboard, Render | `Editing/` | `Editing/CLAUDE.md` |
| 5. Fertig | das freigegebene Video | `exports/` | Name `<Datum> <Titel> V1.mp4` |
| 6. Karussell | aus dem fertigen Video | `Editing/autocut-karussell/` | `Editing/CLAUDE.md`, Abschnitt „Karussells“ |
| 7. Caption | Text unter dem Post | `posting/entwuerfe/` | `posting/CAPTIONS.md` |
| 8. Posten | von Hand oder über ein Planungswerkzeug | | `posting/POSTEN.md` |

## Ordner

- `Brand Kit/DESIGN.md`: der Look (Farben, Schrift, Formen). Die eine Quelle, alles andere verweist darauf.
- `raw/`: Rohclips mit Sprechen. Nie verändern oder umbenennen.
- `b-roll/`: Clips ohne Sprechen (`arbeit/`, `bildschirm/`, `sonstiges/`).
- `references/`: Vorbilder anderer Creator und ihre Auswertung.
- `Editing/`: Schnittsystem, Stil-Profile, Effekte, 3D, Karussells, Format-Sammlung.
- `exports/`: fertige Videos.
- `posting/`: Caption-Regeln, Anleitung zum Posten, Caption-Entwürfe.
- `learnings/`: was beim Arbeiten gelernt wurde.
- `.einrichtung/`: Stand der Einrichtung. Nicht von Hand ändern.

## Regeln für jede Station

- Nichts geht ohne das Okay des Menschen nach draußen: kein Post, kein Entwurf in einem Planungswerkzeug.
- Erst Storyboard oder Entwurf zeigen, dann rendern oder posten.
- Keine Logos, Handles oder Signature-Grafiken anderer Creator. Wird in einer Grafik eine Marke genannt, dann mit ihrem echten Logo, nie mit einem Buchstaben als Platzhalter.
- Rohclips, B-Roll und Vorbilder nie verändern.

## Learnings

Ordner `learnings/`: eine Datei je Erkenntnis, Name `JJJJ-MM-TT-kurzer-titel.md`, höchstens eine Seite, mit **Problem** (eine Zeile), **Vorgehen**, **Bewusst nicht gemacht** und **Regel** (der eine Satz fürs nächste Mal).

Eine Datei entsteht nach jedem fertigen Video (was der Mensch korrigiert hat und warum), wenn etwas kaputtging und der Grund gefunden ist, und wenn ein Profil oder Effekt sich anders verhält als gedacht.
Vor jedem Schnitt die Titel überfliegen und die passenden lesen. Taucht dieselbe Korrektur zum zweiten Mal auf, gehört sie ins Stil-Profil (`STYLE.md` des Profils, über `/autocut-kit:autocut-kit-style`) oder in die Caption-Regeln.

## „Was kann das System?“

Antworte mit einer kurzen Übersicht: Schneiden (`/autocut-kit:hifi`, `/autocut-kit:lofi`, `/autocut-kit:showcase`), Effekte ansehen (`/autocut-kit:effect-list`), neuer Effekt aus einem fremden Video (`/autocut-kit:effect`), Trial Reels testen (`/autocut-kit:trials`), Look ändern (`/autocut-kit:autocut-kit-style`), Karussells (`/autocut-karussell`, `/autocut-karussell:add-layout`), Stil-Profile anlegen und umschalten (`Editing/werkzeuge/stil`), 3D-Szenen (`Editing/werkzeuge/3d`), 2D-Cartoon-Videos ohne Dreh mit eigenen Figuren (`Editing/werkzeuge/cartoon`), Vorbild messen (`Editing/werkzeuge/stil-import`), besserer Ton und Stimmen (`Editing/werkzeuge/ton`, `Editing/CLAUDE.md` Abschnitt „Ton und Stimme“), Captions, Posten. Danach fragen, womit er anfangen will.
