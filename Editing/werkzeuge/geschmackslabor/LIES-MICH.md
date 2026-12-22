# Geschmacks-Labor

Eine Seite zum Auswählen statt Beschreiben: Schrift, Farbwelt, Grund, Karte, Ecken, Rand, Hook (Größe, Form, Fläche), Betonungswort, Untertitel und Bewegung (Einstieg, Tempo, Kurve, Kamera, Zahlen, Wechsel). Vier Szenen laufen live mit.

- Zeigen: `index.html` zusammen mit `still.jpg` als privates Artifact veröffentlichen. Gibt es kein Artifact-Werkzeug, den Ordner mit einem kleinen lokalen Server öffnen und die Wahl im Chat nennen lassen.
- Als Artifact landet die Wahl in dessen Datenbank unter `labor/wahl` (`pick`, `out` = aussortiert, `note`, `text`). Auslesen mit dem Artifact-Datenwerkzeug (`db_get`).
- Die Startwerte auf der Seite sind ein Beispiel-Look. Vor der ersten Runde auf das setzen, was `Editing/stile/<aktiv>/style.json` heute macht (siehe `Editing/CLAUDE.md`, Abschnitt „Look ändern“).
- „neu“ an einer Option heißt: style.json und das Kit können das noch nicht. Nach der Wahl kommt das ins Plugin (style.json-Feld, Token in brand.css, Ausnahme in den Briefs, Versionssprung).
- `still.jpg` ist ein Platzhalter. Besser ein Standbild aus einem eigenen Rohclip, 720 x 1280.
- Neue Runde: abgelehnte Optionen raus, neue Varianten rund um die Wahl rein, gleiche Seite neu veröffentlichen.
