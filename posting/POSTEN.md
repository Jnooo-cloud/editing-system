# Posten

**Regel:** Nichts geht ohne ausdrückliches Okay raus. Immer erst zeigen (Video, Caption, Uhrzeit, Konten), dann auf das Ja warten. Ein Okay gilt für genau diesen Post.

## Wie hier gepostet wird

<wird bei der Einrichtung eingetragen: von Hand in der App, oder über welches Planungswerkzeug>

Von Hand: Video und Caption-Datei bereitlegen, der Mensch lädt hoch. Am besten am Vorabend als Entwurf in der App, morgens auf Posten drücken. Jeden Tag ungefähr zur selben Uhrzeit, für Deutschland morgens.

## Zernio einrichten (nur wenn er Zernio nutzt)

1. Er braucht ein Konto bei zernio.com mit verbundenen Social-Konten.
2. Kommandozeile installieren: `npm install -g @zernio/cli` (Node ist durch die Einrichtung da).
3. Den Schlüssel aus seinem Zernio-Konto legt **er selbst** in den Schlüsselbund. Du siehst ihn nie, er tippt ihn auch nicht in den Chat. Gib ihm diesen Befehl, er führt ihn im Terminal aus und fügt den Schlüssel ein, wenn er gefragt wird:
   `security add-generic-password -a "$USER" -s "zernio-api-key" -w`
4. Dann verbinden: `zernio auth:set --key "$(security find-generic-password -a "$USER" -s "zernio-api-key" -w)"` und `zernio auth:check`.
5. Konten auflisten: `zernio accounts:list --pretty`. Die IDs hier eintragen:

| Konto | ID |
|---|---|
| <Plattform @handle> | <ID> |

## Karussell oder Bild als Entwurf (Zernio)

1. Jede Slide in der richtigen Reihenfolge hochladen: `zernio media:upload slide_01.png`, die zurückgegebene `url` merken.
2. `zernio posts:create --draft --accounts "<ID>" --media "url1,url2,…" --text "$(cat caption.txt)" --pretty`
3. Prüfen: `zernio posts:list --pretty`, Status `draft`.

## Reel oder Video (Zernio)

`posts:create` kann kein eigenes Cover, keinen ersten Kommentar und keine Trial Reels. Dafür die Schnittstelle direkt: `POST https://zernio.com/api/v1/posts`, Kopfzeile `Authorization: Bearer <Schlüssel aus ~/.zernio/config.json>`. Video vorher mit `zernio media:upload` hochladen.

```json
{ "content": "<Caption>",
  "scheduledFor": "2026-12-05T07:30:00", "timezone": "Europe/Berlin",
  "mediaItems": [{ "type": "video", "url": "<Video-URL>" }],
  "platforms": [
    { "platform": "instagram", "accountId": "<ID>", "platformSpecificData": { "shareToFeed": true } },
    { "platform": "tiktok", "accountId": "<ID>", "customContent": "<TikTok-Caption>" } ] }
```

- Planen: `scheduledFor` (nicht `scheduledAt`) plus `timezone`. Sofort posten: stattdessen `"publishNow": true`.
- Trial Reel: bei Instagram in `platformSpecificData` zusätzlich `"trialParams": { "graduationStrategy": "MANUAL" }`.
- Das Objekt nicht in `{ "posts": [] }` einpacken.
- Stand prüfen: `zernio posts:get <ID> --pretty`.

Mehrere Fassungen eines Reels testen geht auch mit `/autocut-kit:trials`.
