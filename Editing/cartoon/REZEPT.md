# Rezept: KI-Cartoon-Video (Profil `cartoon`)

So entsteht ein KI-Cartoon-Video: stumme Story, Zeitsprung, dann ein Tutorial. Ein Profil `cartoon` regelt nur den Schnitt. Es entsteht beim ersten Cartoon: `zsh Editing/werkzeuge/stil neu cartoon`, dann `/autocut-kit:autocut-kit-style` mit 2 bis 3 Cartoon-Vorbildern, ausgewertet nach `references/analyse/cartoon`. Dieses Rezept regelt alles davor: Story, Figuren, Einstellungen, Bilder, Stimmen, Musik.

Ablauf, immer in dieser Reihenfolge. Nach jedem Schritt mit Okay zeigen, erst dann weiter.

| Schritt | Was rauskommt | Wo | Dauer (Schätzung) |
|---|---|---|---|
| 1. Story | Skript nach der 5-Akt-Schablone | `Editing/cartoon/<titel>/skript.md` | 15 Min |
| 2. Figuren | je Figur ein Referenzbild plus Beschreibung | `Editing/cartoon/<titel>/figuren/` | 30 Min |
| 3. Shotlist | Tabelle mit 25 bis 35 Einstellungen | `Editing/cartoon/<titel>/shotlist.md` | 20 Min |
| 4. Startbilder | ein Standbild je Einstellung | `Editing/cartoon/<titel>/bilder/` | 1 bis 2 h |
| 5. Clips | ein Bild-zu-Video-Clip je Einstellung, Lipsync für Dialog und Tutorial | `Editing/cartoon/<titel>/clips/` | 2 bis 3 h |
| 6. Ton | Stimmen je Figur, Musik für die Story | `Editing/cartoon/<titel>/ton/` | 30 Min |
| 7. Zusammensetzen | ein durchgehender Film als Rohclip | `raw/<titel>.mp4` | 20 Min |
| 8. Schnitt | Captions, Karten, Sounds im Kit | Autocut Kit, Profil `cartoon` | wie ein normales Video |

Werkzeuge für Schritt 4 bis 6 (Bildgenerator, Bild-zu-Video, Stimmen, Lipsync): welche es gibt, was sie kosten und wie man sie anbindet, steht in `Editing/GENERIEREN.md`. Vor dem Einrichten trotzdem die aktuelle Doku des Anbieters lesen.

## 1. Story: die 5-Akt-Schablone

| Akt | Länge | Inhalt | Ton | Schrift |
|---|---|---|---|---|
| 1. Stumme Story | 15 bis 20 s, 12 bis 15 Einstellungen | Zwei Figuren mit sichtbarem Gefälle (reich/arm, Profi/Anfänger, alt/jung). Eine hilft der anderen, mit Twist bei rund 3 s (die erwartete Hilfe bleibt aus, dann kommt eine bessere). Hilfe zur Selbsthilfe statt Geschenk. | nur Musik | keine |
| 2. Zeitsprung | 5 bis 7 s | Titel „X MONATE SPÄTER“ über einer Totale der neuen Welt. Die Figur, der geholfen wurde, hat es geschafft. Die Helferin taucht wieder auf, neues Outfit. | Musik, Whoosh am Titel | Zeitsprung-Titel |
| 3. Kippe | 10 bis 15 s, Dialog | Die Figur, der geholfen wurde, fragt stellvertretend für den Zuschauer: „Woher hast du …?“ Antwort in einem Satz, der das Thema nennt. Eine dritte Gruppe (Kinder, Kollegen, Passanten) fragt nach: „Wie hast du das gemacht?“ Die Helferin dreht sich zur Kamera. | Musik hart raus, Stimmen | Captions |
| 4. Tutorial | 20 bis 25 s | Helferin frontal, halbnah, ruhiger Hintergrund aus derselben Welt. 3 bis 5 Schritte, ein Satz je Schritt. Danach das Ergebnis zeigen. | trockene Stimme | Captions, Schritt-Karten |
| 5. CTA | 5 bis 6 s | Kommentar-Keyword plus Nutzen. Kein erfundener Rabatt, keine falsche Knappheit. | Stimme | CTA-Block |

Prüffragen zum Skript:
- Versteht man Akt 1 komplett ohne Ton und ohne Text?
- Liegt der Twist in den ersten 3 bis 4 Sekunden?
- Stellt eine Figur die Frage, die der Zuschauer im Kopf hat?
- Ist das Tutorial die Antwort auf genau diese Frage?
- Passt das CTA-Keyword zum Tutorial-Thema?

## 2. Figuren-Bibel

Je Figur eine Datei `figuren/<name>.md` plus ein Referenzbild (frontal, Ganzkörper, neutraler Hintergrund). Jede Einstellung wird aus diesem Bild generiert, sonst sieht die Figur in jedem Clip anders aus.

```
Name:
Rolle in der Story:
Alter, Statur, Gesicht (drei markante Merkmale, z. B. große Nase, buschige Brauen, Sommersprossen):
Haare:
Outfit Akt 1 (mit einem Erkennungsteil, z. B. Mütze mit Muster):
Outfit ab Akt 2 (bewusst anders, zeigt die vergangene Zeit):
Stimme (Alter, Klang, Tempo):
Grund-Emotionen pro Akt:
```

Höchstens drei Figuren mit Text. Statisten (Kinder, Käufer) ohne eigene Bibel.

## 3. Shotlist

Eine Zeile je Einstellung. Länge 1 bis 1,5 s in Akt 1 bis 3, Clips im Tutorial 2 bis 4 s (ein Satz je Clip).

| Nr | Akt | Größe | Was passiert | Emotion | Kamera | Ton | Länge |
|---|---|---|---|---|---|---|---|
| 01 | 1 | Totale | beide Figuren im Bild, Gefälle sofort sichtbar | Bitte | fest | Musik | 1,7 s |
| 02 | 1 | Insert | Hände, das Objekt der Hilfe (Geld, Werkzeug, Laptop) | Spannung | fest | Musik | 1,0 s |
| 03 | 1 | Halbnah | Helferin, der Twist | verschmitzt | langsamer Push-in | Musik | 1,8 s |
| 04 | 1 | Groß | Reaktion der anderen Figur | Enttäuschung | fest | Musik | 1,2 s |

Grammatik aus dem Vorbild:
- Jede Handlung in drei Bildern: Totale oder Halbnah, Insert auf Hände und Objekt, Reaktion in Großaufnahme.
- Nach jeder Handlung der Helferin eine Reaktion der anderen Figur.
- Pro Einstellung genau eine Emotion.
- Eine Kulisse mit Wahrzeichen als roter Faden in fast jedem Bild (bei uns nicht Paris: eigene Wahl pro Video).
- Langsame Push-ins nur auf Gesichter in emotionalen Momenten (im Vorbild bis 1,36x), sonst feste Kamera.
- Tutorial: immer dieselbe Kameraposition, Figur mittig, Brust frei für die Karten, oberes Drittel ruhig.

## 4. Bild-Bausteine

Look-Block (an jeden Prompt hängen):
```
stylized 3D animated film still, Pixar-like character design, expressive large eyes,
exaggerated facial features, soft subsurface skin, highly detailed fabric and fur textures,
cinematic lighting, shallow depth of field, vertical 9:16
```

Licht Akt 1: `golden hour, warm low sun, autumn, cream and amber palette, one strong colour accent`
Licht ab Akt 2: `blue hour or night, light snowfall, warm string lights and street lamps as bokeh, deep blue ambience`

Farb-Regel: In jeder Szene ein Objekt in Rost, Kupfer oder Bernstein (Blumen, Laterne, Tasse, Schal). So passen die Schritt-Karten in Rost (`#D9734E`) zur Szene, wie im Vorbild Pink zu Pink.

Nicht in die Bilder: Text, Logos, Wasserzeichen, echte Marken. Bildschirme in der Szene bleiben leer, Inhalte kommen als Karte im Schnitt dazu.

## 5. Clips

- Bild-zu-Video je Einstellung, Bewegung klein halten (Geste, Blick, Haare, langsamer Push-in). Große Bewegungen verformen die Figuren.
- Länge großzügig generieren (5 s) und im Zusammensetzen auf 1 bis 1,5 s kürzen.
- Dialog und Tutorial: Lipsync mit der fertigen Stimme, ein Clip je Satz. Die Sprünge zwischen den Clips sind gewollt, der Schnitt legt dort die Karten-Wechsel hin.
- Tutorial-Clips ohne Einblendungen generieren, Brust frei.

## 6. Ton

- Stimmen: je Figur eine feste Stimme, die ganze Folge über gleich. Pausen zwischen den Sätzen kurz (unter 0,5 s), die längste Pause gehört vor das Tutorial.
- Musik für Akt 1 und 2: emotional, getragen, mit Bass, rund 130 bis 140 BPM. Voll ausgesteuert von 0 s bis zur ersten gesprochenen Zeile, dort hart raus. Unter Dialog und Tutorial keine Musik.
- Geräusche aus der Szene nur, wo ein Objekt eine Rolle spielt (Kasse, Tür, Schritte im Schnee).
- Musik nur mit geklärter Lizenz. Für Instagram besser in der App nachlegen, dann den Story-Teil mit einer Temp-Musik schneiden und beim Posten tauschen.

## 7. Zusammensetzen zum Rohclip

Alle Clips in Shotlist-Reihenfolge zu einem Film: 1080x1920, 30 fps, H.264, Stimmen und Story-Musik angelegt, noch ohne Schrift und Effekte. Ablegen als `raw/<titel>.mp4`. Der Assistent macht das per ffmpeg aus der Shotlist.

## 8. Schnitt im Autocut Kit

1. `zsh Editing/werkzeuge/stil cartoon`
2. `/autocut-kit:lofi` mit `raw/<titel>.mp4`. Lo-fi ist der passende Modus: ein Wort je Caption, Karten als Overlays.
3. Im Schnitt:
   - `KEEP` deckt den ganzen Film ab, auch den stummen Story-Teil. Nichts als „tote Luft“ rausschneiden.
   - Eine einzige Bildgröße (der Film ist schon 9:16), keine Reframes, keine Zooms.
   - Keine Captions vor der ersten gesprochenen Zeile.
   - Zeitsprung-Titel als Text in Geist Semibold, Versalien, mittig auf halber Höhe, rund 2 s.
   - Schritt-Karten, Prompt-Karte, Ergebnis-Karte als eigene Effekte in `Editing/animationen/` (beim ersten Video bauen, danach wiederverwenden). Wechsel genau auf den Nahtstellen der Tutorial-Clips.
   - CTA-Block ab dem CTA-Satz bis zum Ende stehen lassen.
4. Storyboard zeigen, dann `render.py <projekt> <name> --no-deliver`, Ergebnis nach `exports/`.

Getestet am 8.12.2026: Teile ohne Sprache laufen sauber durch, wenn `KEEP` von Hand den ganzen Film abdeckt. Dazu keine Effekte hinter dem Kopf und Captions mit Kasten. Die Regeln stehen in `Editing/GENERIEREN.md`, Abschnitt „Videos ohne Sprecher im Kit“. Offen ist noch, wie gut eine Cartoon-Figur freigestellt wird.

## Grenzen

- Keine Figuren, Orte oder Grafiken aus Vorbild B 1:1 nachbauen. Übernommen wird der Aufbau.
- Wird ein Tool genannt, dann mit seinem echten Logo, sonst ohne.
- Kein erfundener Rabatt und keine falsche Knappheit im CTA.
