# Einrichtung: Stationen für den Assistenten

Du führst den Menschen durch diese Stationen, eine nach der anderen. Er ist kein Entwickler.

Regeln:
- Lies zuerst `.einrichtung/stand.json`. Fehlt die Datei, leg sie an mit `{"erledigt": [], "fertig": false}`. Mach mit der ersten Station weiter, die nicht in `erledigt` steht.
- Nach jeder Station ihren Namen in `erledigt` eintragen, sofort, damit eine Pause oder ein neuer Chat nichts kaputt macht.
- Pro Station: in ein, zwei Sätzen sagen, was jetzt passiert und wie lange es dauert. Bei Downloads und Installationen auf sein Ja warten. Dann machen, dann prüfen, dann kurz sagen, was jetzt geht.
- Lange Schritte im Hintergrund laufen lassen. Nicht alle paar Sekunden den Stand melden.
- Klappt etwas nicht: Fehlermeldung lesen, selbst beheben, wenn es geht. Sonst in einem Satz sagen, was er tun muss.
- Alle Befehle laufen aus dem Ordner `Editing System` heraus.

## 1. begruessung
Sag in drei Sätzen, was das System kann (Rohclip rein, Storyboard, fertiges Video im eigenen Look, dazu Karussells, Captions, 3D) und dass die Einrichtung rund eine Stunde dauert, davon viel Warten auf Downloads. Frag, ob er mit Claude Code oder mit ChatGPT arbeitet, und trag es als `"assistent": "claude"` oder `"chatgpt"` in den Stand ein.
Dann `zsh Editing/werkzeuge/einrichten pruefen` und das Ergebnis in Alltagssprache zusammenfassen. Fehlt Platz oder ist es kein Mac mit Apple-Chip: offen sagen, was das heißt, und ihn entscheiden lassen.

## 2. verbinden
`zsh Editing/werkzeuge/einrichten links`. Dauert Sekunden. Legt zwei Verweise in seinem Benutzerordner an (`~/autocut-kit`, `~/autocut-karussell`), über die die Werkzeuge diesen Ordner finden.
Meldet der Befehl STOPP, gibt es schon eine ältere Installation. Erklär ihm das und frag, ob du sie umbenennen darfst (nicht löschen).

## 3. werkzeuge
Ankündigen: rund 3 GB Downloads (Python, ffmpeg, Node, ein Browser zum Rendern, Spracherkennung), 10 bis 20 Minuten, alles nur in seinem Benutzerordner, kein Passwort nötig. Auf sein Ja warten.
`zsh Editing/werkzeuge/einrichten autocut-kit` im Hintergrund. Jede Zeile mit MISSING bringt ihren Fix mit: selbst ausführen, dann den Befehl noch einmal. Fragt ein Fenster nach den Entwicklerwerkzeugen von Apple: ihm sagen, er soll auf Installieren klicken und warten. Fertig ist es bei READY.

## 4. engine
Ankündigen: rund 200 MB, 2 bis 4 Minuten. Das ist der Teil für 3D-Szenen und für die Ton-Messung an Vorbildern. Auf sein Ja warten.
`zsh Editing/werkzeuge/einrichten engine`.

## 5. assistent
- **Claude:** `zsh Editing/werkzeuge/einrichten plugins`. Danach muss er einen **neuen Chat** im selben Ordner öffnen, sonst fehlen die Befehle. Sag ihm genau das, und dass er dort wieder „Weiter“ schreiben soll. Station erst als erledigt eintragen, bevor du ihn in den neuen Chat schickst.
- **ChatGPT:** `zsh Editing/werkzeuge/einrichten chatgpt`, dann ihn durch das Hochladen der zwei Zips führen (Profilbild > Skills). Die Aufgabe muss in diesem Ordner laufen und vollen Zugriff haben, sonst kann sie nicht rendern. Für jeden Befehl des Autocut Kit gilt bei ChatGPT: `AUTOCUT_KIT_HOME="$PWD/Editing/autocut-kit" AUTOCUT_KARUSSELL_HOME="$PWD/Editing/autocut-karussell"` davor. Dieser Weg ist nicht so oft getestet wie Claude Code: bei Problemen genau hinschauen.

## 6. look
Sein eigener Stil, aus zwei Quellen zusammen:
- **Brand Kit:** Farben und Schriften. Hat er eins (Datei, PDF, Website), das nehmen. Sonst entsteht es aus den Referenzvideos.
- **2 bis 3 Referenzvideos:** Reels, deren Schnitt ihm gefällt. Als Link oder Datei. Sie bestimmen Tempo, Captions, Bewegung und Sounds.

Start mit `/autocut-kit:autocut-kit-style` (bei ChatGPT: „@autocut-kit build my style“). Die Referenzvideos dabei mit `refs.py` nach `references/analyse/eigen` auswerten statt in den Stil-Ordner, damit sie später auch `Editing/werkzeuge/stil-import eigen/ref1` findet. Jedes weitere Profil bekommt seinen eigenen Unterordner (`references/analyse/<profil>`), sonst überschreibt die Nummerierung ab ref1 die alten Auswertungen. Das endet mit einem Stil-Board, das er freigibt. Der Stil landet in `Editing/stile/eigen/`, das ist sein erstes Schnitt-Profil.
Danach: Liegt dort eine `DESIGN.md`, verschieb sie nach `Brand Kit/DESIGN.md` und leg in `Editing/stile/eigen/` einen Verweis darauf (`ln -s "../../../Brand Kit/DESIGN.md" DESIGN.md`). Dann ist das Brand Kit die eine Quelle.

## 7. profile
Kurz erklären, nicht bauen: Er hat jetzt ein Profil. Will er später einen zweiten Schnitt-Stil (zum Beispiel ruhig für Erklärvideos, dicht für Hooks), geht das jederzeit mit `zsh Editing/werkzeuge/stil neu <name>` und neuen Referenzvideos. Das Brand Kit bleibt dabei gleich.

## 8. captions
Frag, einzeln und kurz:
1. Sein Handle auf Instagram (und TikTok, falls anders).
2. Die Folge-Zeile unter jedem Post. Schlag eine vor, aus dem, was er macht: „Folg @handle für …“.
3. Zwei feste Hashtags für sein Thema.
4. Auf welchen Plattformen er postet.
Trag alles in `posting/CAPTIONS.md` unter „Feste Bausteine“ ein (die Platzhalter in spitzen Klammern ersetzen).

## 9. posten
Frag, wie er postet: von Hand in der App, oder über ein Planungswerkzeug. Nutzt er Zernio, führ ihn durch `posting/POSTEN.md`, Abschnitt „Zernio einrichten“. Den Schlüssel tippt er selbst in den Schlüsselbund, du siehst ihn nie. Ein anderes Werkzeug: in `posting/POSTEN.md` notieren, welches, und fertig.

## 10. erstes-video
Frag nach einem Rohclip: ein Video, in dem er 30 bis 60 Sekunden in die Kamera spricht, hochkant. Er soll ihn in `raw/` legen.
Dann: Profil wählen lassen (Vorschlag `eigen`), Modus wählen lassen (Hi-fi = produziert, Lo-fi = Handy-Look, Showcase = viele Effekte), schneiden nach `Editing/CLAUDE.md`. Storyboard zeigen, Kommentare umsetzen, rendern, nach `exports/`.
Danach eine Datei in `learnings/` zu dem, was er korrigiert hat.

## 11. extras
Kurz anbieten, nichts davon ist Pflicht:
- **Karussell** aus dem ersten Video: `/autocut-karussell`.
- **3D-Szene:** `zsh Editing/werkzeuge/3d neu probe`, Anleitung in `Editing/CLAUDE.md`. Mit Blender (falls installiert) in höherer Qualität, aber 10- bis 20-mal langsamer.
- **Ton-Messung an Vorbildern** mit Ton-Zusatz (rund 150 MB): erst auf sein Ja, `zsh Editing/werkzeuge/stil-import zusatz --ja`.
- **B-Roll:** Clips ohne Sprechen nach `b-roll/` werfen.
- **Besserer Ton:** Klingt seine Stimme verrauscht oder hallig, gibt es kostenlose und bezahlte Wege. Einmal erwähnen, Einzelheiten in `Editing/CLAUDE.md`, Abschnitt „Ton und Stimme“.

Dann `"fertig": true` in den Stand schreiben und ihm sagen, dass er ab jetzt einfach normal reden kann, und dass „Was kann das System?“ immer eine Übersicht bringt.
