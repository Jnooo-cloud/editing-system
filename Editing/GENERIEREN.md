# Faceless und animierte Videos: was du dafür anbinden musst

Für ein normales Video reicht ein Rohclip, in dem du sprichst. Für ein Video ohne Gesicht oder einen KI-Cartoon gibt es keinen Dreh: Bilder, Bewegung und Stimme werden generiert. Dafür braucht das System Zugang zu ein paar Diensten. Hier steht, welche es gibt, was sie kosten und wie du sie anbindest.

Stand: Dezember 2026. Preise ändern sich oft, deshalb vor dem ersten Einsatz auf der Seite des Anbieters nachsehen. Der Assistent zeigt vor jeder Generierung, was sie kostet, und wartet auf dein Ja.

## Was du für welchen Teil brauchst

| Teil | Wofür | Dienste |
|---|---|---|
| Bilder | Figuren, Szenen, Startbilder für jede Einstellung | Gemini (Google), OpenAI |
| Bewegung | aus einem Startbild wird ein Clip | Gemini Omni Flash (Google), Kling, Higgsfield |
| Sprechende Figur | Lippen passen zur Stimme | Gemini Omni Flash (Ton und Lippen in einem), HeyGen, Kling Avatar |
| Stimme | Sprecher, Dialoge | ElevenLabs, OpenAI, Gemini |

Musik musst du nicht generieren. Die meisten legen sie erst in der Posting-App drunter.

## Die Dienste

**Gemini (Google): Bilder, Video, Stimme mit einem Schlüssel.** Den API-Schlüssel gibt es in Google AI Studio. Kostenlos geht damit nur die Stimme. Für Bilder und Video musst du in AI Studio die Abrechnung einschalten und Guthaben aufladen (mindestens 5 $).
- Bilder: Gemini 3.1 Flash Image, rund 0,07 $ pro Bild.
- Video: Gemini Omni Flash (`gemini-omni-1.2-flash`), 3 bis 15 Sek pro Clip mit Ton und Lippen, in 720p rund 0,07 $ pro Sekunde. Bis zu 6 Referenzbilder halten eine Figur über alle Clips gleich. Englisch ist voll unterstützt, andere Sprachen laut Google nicht geprüft. Bei deutschen Dialogen also erst testen, sonst Stimme separat machen und HeyGen oder Kling für die Lippen nehmen.
- Veo 3.1 gibt es in der Gemini-API nicht mehr (abgeschaltet am 22.10.2026), nur noch über Google Cloud.
- Harte Kostengrenze: Guthaben aufladen und Auto-Reload ausschalten. Bei 0 $ stoppt Google alle Keys sofort. [Preise](https://ai.google.dev/gemini-api/docs/pricing), [Abrechnung](https://ai.google.dev/gemini-api/docs/billing), [Omni Flash](https://ai.google.dev/gemini-api/docs/omni)

**OpenAI: Bilder und Stimme.** Schlüssel unter platform.openai.com. Video geht hier nicht mehr: Die Sora-API wurde am 24.09.2026 eingestellt.

**ElevenLabs: die natürlichsten Stimmen.** Der kostenlose Tarif reicht zum Testen, ist aber nicht für kommerzielle Nutzung gedacht und verlangt eine Namensnennung. Sobald Videos gepostet werden, mindestens auf Starter wechseln. Der enthält die kommerzielle Lizenz und kostet laut Preisseite 6 $ im Monat. Im kostenlosen Tarif gehen per API nur die fertigen Stimmen (Chris, Will, Brian …, sprechen mit `eleven_v4` sauberes Deutsch). Stimmen aus der Bibliothek, also echte deutsche Sprecher, und Voice Design sperrt die API erst ab Starter (getestet 9.12.2026). Anbinden geht über den Schlüssel oder den offiziellen Connector (siehe unten). [Preise](https://elevenlabs.io/pricing), [Connector](https://elevenlabs.io/docs/eleven-api/resources/mcp-server)

**Higgsfield: viele Video-Modelle hinter einem Login.** Offizieller Connector, kein Schlüssel nötig, du meldest dich einfach an. Jede Generierung über den Connector kostet Credits, egal welcher Tarif. Adresse: `https://mcp.higgsfield.ai/mcp`. [Anleitung](https://higgsfield.ai/mcp)

**HeyGen: fertige Avatare, die einen Text sprechen.** Offizieller Connector mit Anmeldung statt Schlüssel, er nutzt die Credits deines HeyGen-Tarifs. Adresse: `https://mcp.heygen.com/mcp/v1/`. Über die API gibt es seit Februar 2026 keine Gratis-Credits mehr, dort zahlst du vorab auf ein Guthaben. [Doku](https://developers.heygen.com/docs/mcp/overview), [Preise](https://www.heygen.com/api-pricing)

**Kling: Bild plus Stimme wird zur sprechenden Figur.** Läuft am einfachsten über fal.ai mit einem fal-Schlüssel. Kling AI Avatar v2 kostet dort rund 0,06 $ pro Sekunde (Standard) oder 0,12 $ (Pro). [Kling auf fal](https://fal.ai/models/fal-ai/kling-video/ai-avatar/v2/pro)

## So bindest du an

**Ein API-Schlüssel** kommt in den Schlüsselbund deines Macs. Den Schlüssel tippst nur du, der Assistent sieht ihn nie. Im Terminal, den Namen passend zum Dienst:

```
security add-generic-password -a "$USER" -s GEMINI_API_KEY -w
```

Danach fragt das Terminal nach dem Schlüssel: einfügen, Enter. Die Namen, die das System kennt: `GEMINI_API_KEY`, `OPENAI_API_KEY`, `ELEVENLABS_API_KEY`, `FAL_KEY`.

**Ein Connector** (Higgsfield, HeyGen, ElevenLabs):
- Claude-App: Einstellungen, Connectors, „Add custom connector“, Adresse einfügen, anmelden.
- Claude Code: `claude mcp add --transport http <name> <adresse>`, danach beim ersten Aufruf anmelden.

## Womit du anfängst

- **Kleinster Einstieg:** nur Gemini. Ein Schlüssel, Abrechnung an, und du hast Bilder, Bewegung mit Lippen und Stimme. Generiert wird über `Editing/werkzeuge/generieren`, das vor jedem Aufruf die Kosten zeigt und am Budget stoppt. Für bessere Stimmen kommt ElevenLabs Starter dazu.
- **Mehr Auswahl bei Video:** Higgsfield dazu, ein Login für viele Modelle.
- **Sprecher ohne eigenes Gesicht:** HeyGen, ein fertiger Avatar spricht dein Skript.

Der Assistent prüft vor jedem Video, was angebunden ist, und schlägt den Weg vor, der damit geht.

## Wie es weitergeht

Der Ablauf für einen KI-Cartoon steht in `Editing/cartoon/REZEPT.md`. Am Ende entsteht ein Film, der wie ein normaler Rohclip ins Autocut Kit geht.

## Videos ohne Sprecher im Kit (getestet am 8.12.2026)

Getestet mit einem Film ohne Person: 8 Sek nur Musik, danach eine deutsche Stimme über Animation und tippenden Händen. Alle Schritte laufen durch, vom Anlegen bis zum Render (`Editing/autocut-kit/tools-local/faceless-test/`). Drei Regeln:

- **Den Schnitt nicht am ersten Wort beginnen lassen.** Normal schneidet das Kit ab kurz vor dem ersten Wort. Ein Einstieg nur mit Musik oder Bild fliegt dann raus. Bei faceless und Cartoon `KEEP` von Hand über den ganzen Film setzen, auch über die Teile ohne Sprache.
- **Keine Effekte hinter dem Kopf.** Ohne Person stellt die Freistellung irgendetwas frei: Würfel, Formen, Hände, bis zur Hälfte des Bildes. Also keine Effekte mit Ebene `behind` (word-stamp, kinetic-hook, magazine-cover …) und keine `CUT_WINDOWS`. Gut gehen Effekte mit Ebene `top` und `over` und Vollbild-Karten.
- **Captions mit Kasten.** Auf hellen, bunten Animationen sind einzelne weiße Wörter ohne Kasten kaum lesbar. Im Profil `captions.box` auf `true`.

Noch nicht getestet: eine Cartoon-Figur, die freigestellt wird. Dafür braucht es generierte Figuren, also Bilder oder Video mit Abrechnung.
