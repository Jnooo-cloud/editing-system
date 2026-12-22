// Animations-Library (20.11.2026): Grafik-Bausteine mit fester Uhr. Dieselbe Datei läuft im Workspace (Live-Vorschau) und im
// Renderer (motion/render.mjs, Bild für Bild). Kein Zufall, keine laufenden CSS-Animationen: Jeder Zustand hängt nur von der Zeit ab.
//
//   const b = ESLib.buehne(element, { thema, breite, hoehe, szenen: [{ von, baustein, props }] });   b.seek(sekunden)
//   Zusätze: transparent (ohne Hintergrund, für Karten über dem Kamerabild), karte: { skala, x, y } (Karte verkleinert, Mitte bei x/y in Pixeln der Bühne)
//   ESLib.BAUSTEINE   Liste aller Bausteine mit Namen, Schlagworten, Standardwerten und Feldern (für die Oberfläche)
//   ESLib.neu(key, { name, kurz, tags, std, felder, html, zeig })   eigener Baustein, siehe docs/15 (Dateien in eigene/animationen/bausteine/)
//   ESLib.THEMEN      mitgelieferte Themen; eigene kommen als Objekt mit denselben Feldern
// Eine Szene gilt von `von` bis zur nächsten Szene. Ein Baustein zeichnet in eine Karte von 864 x 628 (Bühne 1080 breit).
(function () {
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const kl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const aus = x => 1 - Math.pow(1 - kl(x), 3), weich = x => { x = kl(x); return x * x * (3 - 2 * x); };
  // Bewegung „Feder“ (24.11.2026): kubisches Ein-und-Aus für Kamerazüge, gedämpfte Feder für Einstiege (Steifigkeit k, Dämpfung c, Masse m:
  // rund 5 % Überschwingen, Ruhe nach 0,35 bis 0,45 s), Versatz in Bildern für Gruppen. Bestehende Bausteine nutzen weiter `aus` und `weich`.
  const einaus = x => { x = kl(x); return x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
  function feder(t, k = 160, c = 16, m = .8) {
    if (!(t > 0)) return 0;
    const w0 = Math.sqrt(k / m), z = c / (2 * Math.sqrt(k * m));
    if (z < 1) { const wd = w0 * Math.sqrt(1 - z * z); return 1 - Math.exp(-z * w0 * t) * (Math.cos(wd * t) + (z * w0 / wd) * Math.sin(wd * t)); }
    return 1 - Math.exp(-w0 * t) * (1 + w0 * t);
  }
  const versatz = (i, bilder = 2, fps = 0) => i * bilder / (fps || window.ES_FPS || 30);   // Startzeit des i-ten Elements einer Gruppe: ein Element alle 1 bis 3 Bilder
  const teil = (t, a, d) => kl((t - a) / d);   // Fortschritt 0..1 eines Abschnitts, der bei a beginnt und d dauert
  const zahl = (v, n = 0) => Number(v).toLocaleString(window.ES_ZAHLEN || 'de-DE', { minimumFractionDigits: n, maximumFractionDigits: n });
  const liste = v => Array.isArray(v) ? v : String(v ?? '').split('\n').map(s => s.trim()).filter(Boolean);

  const THEMEN = {
    'glas-blau': { name: 'Glas Blau', bg: '#121419', glow: '#567cd6', karte: '#6c8fd8', karte_deckung: 0.46, rand: '#cedeff', text: '#ffffff', text2: '#d6def5', akzent: '#9c98ff', gut: '#7ef0ad', schlecht: '#ff7d70', warn: '#ffd57e', schrift: 'Inter', radius: 46, glas: true },
    'nacht': { name: 'Nacht', bg: '#0b0c0f', glow: '#ff5a36', karte: '#171a21', karte_deckung: 1, rand: '#3a4150', text: '#f1f3f7', text2: '#9aa2b1', akzent: '#ff5a36', gut: '#3ecf8e', schlecht: '#ff5d5d', warn: '#f5b83d', schrift: 'Inter', radius: 34, glas: false },
    'hell': { name: 'Hell', bg: '#eef0f4', glow: '#b9c6ee', karte: '#ffffff', karte_deckung: 1, rand: '#d5d9e2', text: '#11141a', text2: '#5c6473', akzent: '#2563eb', gut: '#12a05c', schlecht: '#e0352b', warn: '#c98a00', schrift: 'Inter', radius: 40, glas: false },
    'kontrast': { name: 'Kontrast', bg: '#000000', glow: '#ffe500', karte: '#101010', karte_deckung: 1, rand: '#ffe500', text: '#ffffff', text2: '#c9c9c9', akzent: '#ffe500', gut: '#5dff9b', schlecht: '#ff4d4d', warn: '#ffe500', schrift: 'Montserrat', radius: 18, glas: false },
  };
  const SCHRIFTEN = { Inter: 'Inter-Variable.ttf', Montserrat: 'Montserrat-Variable.ttf', Poppins: 'Poppins-Bold.ttf' };
  const rgb = h => { h = String(h || '#000').replace('#', ''); if (h.length === 3) h = [...h].map(c => c + c).join(''); const n = parseInt(h, 16) || 0; return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
  const a = (h, d) => `rgba(${rgb(h).join(',')},${d})`;

  function css(T, fontBasis, deckend) {   // deckend: Karte über dem Kamerabild bekommt die Hintergrundfarbe des Themas als Untergrund, sonst scheint die Aufnahme durch
    const hell = rgb(T.bg).reduce((s, v) => s + v, 0) > 480;
    return `
@font-face{font-family:Inter;src:url(${fontBasis}Inter-Variable.ttf);font-weight:100 900}
@font-face{font-family:Montserrat;src:url(${fontBasis}Montserrat-Variable.ttf);font-weight:100 900}
.esl{position:relative;overflow:hidden;background:${T.bg};color:${T.text};font-family:${T.schrift},Inter,-apple-system,Helvetica,sans-serif;-webkit-font-smoothing:antialiased;line-height:1.15}
.esl *{box-sizing:border-box}
.esl-raum{position:absolute;left:0;top:0;width:1080px;transform-origin:0 0}
.esl-glow{position:absolute;left:-110px;top:-60px;width:1300px;height:1100px;border-radius:50%;background:radial-gradient(closest-side,${a(T.glow, hell ? .5 : .5)},${a(T.glow, .18)} 55%,${a(T.glow, 0)} 100%);filter:blur(10px)}
.esl-vign{position:absolute;inset:0;background:radial-gradient(120% 90% at 50% 55%,rgba(0,0,0,0) 55%,${hell ? 'rgba(120,130,150,.18)' : 'rgba(8,9,12,.72)'} 100%)}
.esl-szene{position:absolute;inset:0;display:none;will-change:opacity,transform}
.esl-karte{position:absolute;left:108px;width:864px;height:628px;border-radius:${T.radius}px;padding:46px 50px;overflow:hidden;
  background:${T.glas ? `linear-gradient(150deg,${a(T.karte, T.karte_deckung + .06)} 0%,${a(T.karte, T.karte_deckung - .06)} 45%,${a(T.karte, T.karte_deckung)} 100%)` : `linear-gradient(${a(T.karte, T.karte_deckung)},${a(T.karte, T.karte_deckung)})`}${deckend ? `,linear-gradient(${a(T.glow, .5)},${a(T.glow, .5)}),${T.bg}` : ''};
  border:1.5px solid ${a(T.rand, T.glas ? .3 : .9)};box-shadow:${T.glas ? 'inset 0 1.5px 0 rgba(255,255,255,.28),inset 0 -40px 80px rgba(20,30,70,.25),' : ''}0 40px 90px rgba(0,0,0,${hell ? .16 : .45})}
.esl-karte.rot{background:${T.glas ? `linear-gradient(150deg,${a(T.schlecht, .5)},${a(T.schlecht, .3)})` : `linear-gradient(${a(T.schlecht, .16)},${a(T.schlecht, .16)})`}${deckend ? `,${T.bg}` : ''};border-color:${a(T.schlecht, .6)}}
.esl-ttl{font-size:40px;font-weight:550;letter-spacing:-.3px} .esl-sub{font-size:25px;color:${T.text2};margin-top:8px}
.esl-feld{background:${a(hell ? '#000000' : T.glas ? '#10183c' : '#000000', hell ? .05 : .38)};border:1px solid ${a(T.text, .1)};border-radius:${Math.round(T.radius * .56)}px}
.esl-chip{display:inline-flex;align-items:center;gap:10px;padding:9px 18px;border-radius:999px;font-size:22px;font-weight:600;white-space:nowrap;border:1px solid}
.esl-chip i{width:12px;height:12px;border-radius:50%;background:currentColor;box-shadow:0 0 12px currentColor}
.esl-chip.schlecht{background:${a(T.schlecht, .18)};color:${T.schlecht};border-color:${a(T.schlecht, .45)}} .esl-chip.gut{background:${a(T.gut, .16)};color:${T.gut};border-color:${a(T.gut, .4)}}
.esl-chip.warn{background:${a(T.warn, .16)};color:${T.warn};border-color:${a(T.warn, .4)}} .esl-chip.akzent{background:${a(T.akzent, .18)};color:${T.akzent};border-color:${a(T.akzent, .45)}}
.esl-mono{font-family:Menlo,"SF Mono",monospace}
.esl-quelle{position:absolute;right:90px;font-size:17px;color:${a(T.text, .7)};letter-spacing:.2px}
.esl-balken{position:relative;height:16px;border-radius:8px;background:${a(T.text, .18)};overflow:hidden} .esl-balken i{position:absolute;left:0;top:0;bottom:0;border-radius:8px;background:${T.text};box-shadow:0 0 18px ${a(T.text, .5)}}
.esl-zeile{position:absolute;left:50px;right:50px;height:112px;display:flex;align-items:center;gap:28px;border-radius:${Math.round(T.radius * .6)}px;padding:0 26px;border:1px solid transparent}
.esl-zeile.aktiv{background:${a(T.text, .1)};border-color:${a(T.text, .16)}}
.esl-nr{flex:0 0 64px;height:64px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:30px;font-weight:700;background:${a(T.text, .1)};border:1.5px solid ${a(T.text, .28)}}
.esl-nr.ok{background:${a(T.gut, .26)};border-color:${a(T.gut, .7)};color:${T.gut}}
.esl-lab{font-size:31px;font-weight:550;flex:1} .esl-skel{height:22px;border-radius:11px;background:${a(T.text, .16)}}
.esl-blase{position:absolute;max-width:600px;padding:20px 28px;border-radius:34px;font-size:31px;font-weight:500;line-height:1.25}`;
  }

  // ---------- Bausteine: html(p) baut den Inhalt, zeig(el, t, p, T) stellt den Zustand zur Zeit t (Sekunden seit Szenenbeginn) ----------
  const B = {};
  B.wortmarke = { tags: ['text', 'hook'], name: 'Wortmarke', kurz: 'Ein großes Wort als Motiv', ohneKarte: true, std: { text: 'PHP', unter: '' }, felder: [['text', 'Wort'], ['unter', 'Zeile darunter']],
    html: (p, T) => `<div class="w" style="position:absolute;left:0;right:0;top:300px;text-align:center;font-size:${kl(1500 / Math.max(3, String(p.text).length), 90, 260)}px;font-weight:900;letter-spacing:-.03em;line-height:1;background:linear-gradient(180deg,${a(T.text, .95)} 0%,${T.akzent} 60%);-webkit-background-clip:text;background-clip:text;color:transparent;filter:drop-shadow(0 0 46px ${a(T.akzent, .45)})">${esc(p.text)}</div><div class="u esl-sub" style="position:absolute;left:0;right:0;top:600px;text-align:center;font-size:34px">${esc(p.unter)}</div>`,
    zeig: (el, t) => { const w = el.querySelector('.w'), e = aus(teil(t, 0, .5)); w.style.transform = `scale(${.86 + .14 * e + .02 * weich(teil(t, .5, 4))})`; w.style.opacity = e; el.querySelector('.u').style.opacity = aus(teil(t, .35, .4)); } };
  B.aussage = { tags: ['text'], name: 'Aussage', kurz: 'Zwei starke Zeilen, die zweite in Akzentfarbe', std: { zeile1: 'Das ändert', zeile2: 'alles.' }, felder: [['zeile1', 'Erste Zeile'], ['zeile2', 'Zweite Zeile (Akzent)']],
    html: (p, T) => `<div class="z1" style="position:absolute;left:50px;right:50px;top:170px;font-size:${kl(1300 / Math.max(8, String(p.zeile1).length), 54, 92)}px;font-weight:750;letter-spacing:-.02em;text-align:center">${esc(p.zeile1)}</div><div class="z2" style="position:absolute;left:50px;right:50px;top:300px;font-size:${kl(1500 / Math.max(6, String(p.zeile2).length), 64, 124)}px;font-weight:850;letter-spacing:-.03em;text-align:center;color:${T.akzent}">${esc(p.zeile2)}</div>`,
    zeig: (el, t) => { [['.z1', 0], ['.z2', .28]].forEach(([s, d]) => { const x = el.querySelector(s), e = aus(teil(t, d, .45)); x.style.opacity = e; x.style.transform = `translateY(${(1 - e) * 46}px)`; }); } };
  B.zaehler = { tags: ['zahl'], name: 'Zähler', kurz: 'Zahl läuft hoch, Balken füllt sich', std: { titel: 'So viele Websites laufen auf PHP', wert: 70, einheit: '%', nachkomma: 0, von: 100, unter: 'aller Websites' }, felder: [['titel', 'Überschrift'], ['wert', 'Zahl', 'zahl'], ['einheit', 'Einheit'], ['nachkomma', 'Nachkommastellen', 'zahl'], ['von', 'Balken voll bei', 'zahl'], ['unter', 'Zeile darunter']],
    html: p => `<div class="esl-ttl">${esc(p.titel)}</div><div style="position:absolute;left:50px;right:50px;top:170px;display:flex;align-items:baseline;gap:14px"><span class="n" style="font-size:210px;font-weight:850;letter-spacing:-.04em;font-variant-numeric:tabular-nums">0</span><span style="font-size:90px;font-weight:700;opacity:.8">${esc(p.einheit)}</span></div><div class="esl-sub" style="position:absolute;left:54px;top:430px;font-size:30px">${esc(p.unter)}</div><div class="esl-balken" style="position:absolute;left:50px;right:50px;top:520px"><i></i></div>`,
    zeig: (el, t, p) => { const e = aus(teil(t, .25, 1.3)); el.querySelector('.n').textContent = zahl(p.wert * e, +p.nachkomma || 0); el.querySelector('.esl-balken i').style.width = (100 * kl(p.wert / (+p.von || 100)) * e) + '%'; } };
  B.punkte = { tags: ['zahl'], name: 'Punkte-Raster', kurz: '69 von 100 als Punkte, die sich füllen', std: { titel: 'So viele sind betroffen', anteil: 69, unter: 'von 100' }, felder: [['titel', 'Überschrift'], ['anteil', 'Anteil (0 bis 100)', 'zahl'], ['unter', 'Zeile darunter']],
    html: (p, T) => `<div class="esl-ttl">${esc(p.titel)}</div><div style="position:absolute;left:50px;top:140px;width:440px;display:grid;grid-template-columns:repeat(10,1fr);gap:14px">${Array.from({ length: 100 }, () => `<i style="aspect-ratio:1;border-radius:50%;background:${a(T.text, .2)}"></i>`).join('')}</div><div style="position:absolute;left:540px;right:40px;top:200px;text-align:center"><div class="n" style="font-size:170px;font-weight:850;letter-spacing:-.04em;font-variant-numeric:tabular-nums">0</div><div class="esl-sub" style="font-size:32px">${esc(p.unter)}</div></div>`,
    zeig: (el, t, p, T) => { const n = Math.round(kl(+p.anteil, 0, 100) * aus(teil(t, .25, 1.4))); el.querySelector('.n').textContent = n; el.querySelectorAll('i').forEach((d, i) => d.style.background = i < n ? T.akzent : a(T.text, .2)); } };
  B.warnung = { tags: ['hinweis'], name: 'Warnung', kurz: 'Rote Karte mit Warnzeichen', rot: true, std: { titel: 'Massive Sicherheitslücke', chips: 'Betrifft PHP\nWebsites angreifbar' }, felder: [['titel', 'Text'], ['chips', 'Stichworte (eine Zeile je Stichwort)', 'lang']],
    html: (p, T) => `<div class="d" style="position:absolute;left:0;right:0;top:92px;text-align:center"><svg width="150" height="136" viewBox="0 0 150 136"><path d="M75 12L140 124H10z" fill="none" stroke="${T.schlecht}" stroke-width="9" stroke-linejoin="round"/><path d="M75 52v36" stroke="${T.schlecht}" stroke-width="10" stroke-linecap="round"/><circle cx="75" cy="106" r="6" fill="${T.schlecht}"/></svg></div><div class="t" style="position:absolute;left:40px;right:40px;top:280px;text-align:center;font-size:${kl(1500 / Math.max(10, String(p.titel).length), 46, 68)}px;font-weight:780;letter-spacing:-.02em">${esc(p.titel)}</div><div class="c" style="position:absolute;left:0;right:0;top:440px;display:flex;justify-content:center;gap:16px;flex-wrap:wrap">${liste(p.chips).map(c => `<span class="esl-chip schlecht"><i></i>${esc(c)}</span>`).join('')}</div>`,
    zeig: (el, t) => { const d = el.querySelector('.d'), e = aus(teil(t, 0, .35)); d.style.transform = `scale(${.6 + .4 * e}) rotate(${Math.sin(t * 38) * 5 * (1 - teil(t, 0, .6))}deg)`; el.querySelector('.t').style.opacity = aus(teil(t, .15, .35)); el.querySelectorAll('.esl-chip').forEach((c, i) => { const x = aus(teil(t, .45 + i * .18, .3)); c.style.opacity = x; c.style.transform = `translateY(${(1 - x) * 18}px)`; }); } };
  B.checkliste = { tags: ['liste'], name: 'Checkliste', kurz: 'Schritte, die sich nacheinander aufdecken', std: { titel: 'Das musst du jetzt tun', punkte: 'Prüfen, ob deine Website auf PHP läuft\nNeue Sicherheitsupdates einspielen\nHilfe holen, wenn du es nicht selbst kannst', sichtbar: 3, erledigt: 0, takt: 1.2 }, felder: [['titel', 'Überschrift'], ['punkte', 'Schritte (eine Zeile je Schritt, höchstens 4)', 'lang'], ['sichtbar', 'Wie viele aufgedeckt werden', 'zahl'], ['erledigt', 'Davon abgehakt', 'zahl'], ['takt', 'Sekunden zwischen den Schritten', 'zahl']],
    html: p => { const ps = liste(p.punkte).slice(0, 4), h = ps.length > 3 ? 104 : 124; return `<div class="esl-ttl">${esc(p.titel)}</div>` + ps.map((x, i) => `<div class="esl-zeile" style="top:${128 + i * h}px;height:${h - 12}px"><span class="esl-nr">${i + 1}</span><span class="esl-lab">${esc(x)}</span><span class="esl-skel" style="flex:1;max-width:${320 - i * 40}px"></span></div>`).join(''); },
    zeig: (el, t, p) => { const zs = [...el.querySelectorAll('.esl-zeile')], sicht = kl(+p.sichtbar || zs.length, 0, zs.length), takt = +p.takt || 1.2; zs.forEach((z, i) => { const e = teil(t, .3 + i * takt, .3), da = i < sicht && e > 0, ok = i < (+p.erledigt || 0), nr = z.querySelector('.esl-nr'); z.querySelector('.esl-lab').style.display = da ? '' : 'none'; z.querySelector('.esl-skel').style.display = da ? 'none' : ''; z.querySelector('.esl-lab').style.opacity = aus(e); z.classList.toggle('aktiv', da && !ok && (i === sicht - 1 || teil(t, .3 + (i + 1) * takt, .01) <= 0)); nr.classList.toggle('ok', da && ok); nr.textContent = da && ok ? '✓' : i + 1; }); } };
  B.fortschritt = { tags: ['zahl', 'ablauf'], name: 'Fortschritt', kurz: 'Balken läuft bis zu einem Wert', std: { titel: 'PHP-Sicherheitsupdate', etikett: 'Neu', zeile: 'Installation', wert: 85 }, felder: [['titel', 'Überschrift'], ['etikett', 'Etikett'], ['zeile', 'Beschriftung'], ['wert', 'Prozent', 'zahl']],
    html: p => `<div style="display:flex;justify-content:space-between;align-items:center"><div class="esl-ttl">${esc(p.titel)}</div>${p.etikett ? `<span class="esl-chip gut">${esc(p.etikett)}</span>` : ''}</div><div class="esl-feld" style="position:absolute;left:50px;right:50px;top:170px;padding:36px 36px 44px"><div style="display:flex;justify-content:space-between;font-size:30px;margin-bottom:26px"><span style="opacity:.8">${esc(p.zeile)}</span><span class="n esl-mono" style="font-weight:700">0 %</span></div><div class="esl-balken" style="height:22px;border-radius:11px"><i style="border-radius:11px"></i></div></div>`,
    zeig: (el, t, p) => { const v = kl(+p.wert, 0, 100) * aus(teil(t, .3, 1.6)); el.querySelector('.n').textContent = Math.round(v) + ' %'; el.querySelector('.esl-balken i').style.width = v + '%'; } };
  B.browser = { tags: ['fenster'], name: 'Browser-Fenster', kurz: 'Eine Website als Fenster', std: { adresse: 'deine-website.de', marke: 'Deine Firma', ueberschrift: 'Willkommen\nauf unserer Seite', knopf: 'Kontakt' }, felder: [['adresse', 'Adresse'], ['marke', 'Name oben'], ['ueberschrift', 'Überschrift', 'lang'], ['knopf', 'Knopf']],
    html: (p, T) => `<div style="position:absolute;left:50px;right:50px;top:40px;height:52px;display:flex;align-items:center;gap:10px"><i style="width:16px;height:16px;border-radius:50%;background:#ff5f57"></i><i style="width:16px;height:16px;border-radius:50%;background:#febc2e"></i><i style="width:16px;height:16px;border-radius:50%;background:#28c840"></i><span class="esl-feld esl-mono" style="flex:1;margin-left:14px;height:44px;border-radius:12px;display:flex;align-items:center;padding:0 18px;font-size:21px;color:${T.text2}">${esc(p.adresse)}</span></div><div class="s" style="position:absolute;left:50px;right:50px;top:116px;bottom:44px;border-radius:${Math.round(T.radius * .5)}px;padding:38px 42px;background:linear-gradient(135deg,${T.akzent},${T.schlecht});color:#fff"><div style="font-size:23px;font-weight:650;opacity:.95">${esc(p.marke)}</div><div style="font-size:56px;font-weight:780;letter-spacing:-.02em;margin-top:70px;line-height:1.1">${esc(p.ueberschrift).replace(/\n/g, '<br>')}</div>${p.knopf ? `<span style="display:inline-block;margin-top:34px;padding:14px 30px;border-radius:999px;background:#ffd54a;color:#1b1b1b;font-size:24px;font-weight:700">${esc(p.knopf)}</span>` : ''}</div>`,
    zeig: (el, t) => { const s = el.querySelector('.s'), e = aus(teil(t, .15, .5)); s.style.opacity = e; s.style.transform = `translateY(${(1 - e) * 30}px)`; } };
  B.code = { tags: ['fenster', 'technik'], name: 'Code', kurz: 'Code-Fenster, das Zeile für Zeile erscheint', std: { titel: 'Entdeckt im Code', zeilen: 'function seite($anfrage) {\n  $daten = lade($anfrage);\n  foreach ($daten as $zeile) {\n    echo format($zeile);\n  }\n  return $ausgabe;\n}', marke: 2 }, felder: [['titel', 'Überschrift'], ['zeilen', 'Code', 'lang'], ['marke', 'Hervorgehobene Zeile (0 = keine)', 'zahl']],
    html: (p, T) => `<div class="esl-ttl">${esc(p.titel)}</div><div class="esl-feld esl-mono" style="position:absolute;left:50px;right:50px;top:128px;bottom:44px;padding:24px 0;font-size:25px;line-height:1.75;overflow:hidden">${liste(String(p.zeilen).replace(/\t/g, '  ')).length ? String(p.zeilen).split('\n').slice(0, 9).map((z, i) => `<div class="z" style="padding:0 30px;white-space:pre;${i + 1 === +p.marke ? `background:${a(T.akzent, .22)};box-shadow:inset 4px 0 0 ${T.akzent}` : ''}">${esc(z) || ' '}</div>`).join('') : ''}</div>`,
    zeig: (el, t) => el.querySelectorAll('.z').forEach((z, i) => { const e = aus(teil(t, .25 + i * .16, .25)); z.style.opacity = e; z.style.transform = `translateX(${(1 - e) * -14}px)`; }) };
  B.tacho = { tags: ['zahl', 'hinweis'], name: 'Tacho', kurz: 'Zeiger schlägt aus, darunter ein Status', std: { titel: 'Status deiner Website', wert: 85, text: 'Zeitkritisch', chip: 'Update ausstehend' }, felder: [['titel', 'Überschrift'], ['wert', 'Ausschlag (0 bis 100)', 'zahl'], ['text', 'Großer Text'], ['chip', 'Etikett']],
    html: (p, T) => `<div class="esl-sub" style="text-align:center;margin:0;font-size:27px">${esc(p.titel)}</div><svg style="position:absolute;left:302px;top:112px" width="260" height="260" viewBox="0 0 260 260"><circle cx="130" cy="130" r="112" fill="none" stroke="${a(T.text, .22)}" stroke-width="10"/><circle class="k" cx="130" cy="130" r="112" fill="none" stroke="${T.schlecht}" stroke-width="10" stroke-linecap="round" stroke-dasharray="704" stroke-dashoffset="704" transform="rotate(-90 130 130)"/><g class="z"><path d="M130 130V44" stroke="${T.text}" stroke-width="8" stroke-linecap="round"/></g><circle cx="130" cy="130" r="13" fill="${T.text}"/></svg><div class="t" style="position:absolute;left:0;right:0;top:400px;text-align:center;font-size:62px;font-weight:800;letter-spacing:-.02em">${esc(p.text)}</div><div class="c" style="position:absolute;left:0;right:0;top:500px;text-align:center">${p.chip ? `<span class="esl-chip warn"><i></i>${esc(p.chip)}</span>` : ''}</div>`,
    zeig: (el, t, p) => { const v = kl(+p.wert, 0, 100) / 100, e = aus(teil(t, .2, 1.1)), w = v * e + Math.sin(t * 9) * .012 * teil(t, 1.3, .2); el.querySelector('.z').setAttribute('transform', `rotate(${w * 360} 130 130)`); el.querySelector('.k').setAttribute('stroke-dashoffset', 704 * (1 - v * e)); el.querySelector('.t').style.opacity = aus(teil(t, .5, .4)); el.querySelector('.c').style.opacity = aus(teil(t, .8, .4)); } };
  B.vergleich = { tags: ['zahl', 'vergleich'], name: 'Vergleich', kurz: 'Zwei Säulen nebeneinander', std: { titel: 'Vorher und nachher', links: 'Vorher', wert_links: 30, rechts: 'Nachher', wert_rechts: 85, einheit: '%' }, felder: [['titel', 'Überschrift'], ['links', 'Links'], ['wert_links', 'Wert links', 'zahl'], ['rechts', 'Rechts'], ['wert_rechts', 'Wert rechts', 'zahl'], ['einheit', 'Einheit']],
    html: (p, T) => `<div class="esl-ttl">${esc(p.titel)}</div>` + [['links', 'wert_links', a(T.text, .45), 110], ['rechts', 'wert_rechts', T.akzent, 470]].map(([k, w, f, x]) => `<div style="position:absolute;left:${x}px;width:284px;top:120px;bottom:42px"><div class="s" data-w="${w}" style="position:absolute;left:0;right:0;bottom:64px;height:0;border-radius:18px 18px 6px 6px;background:${f}"></div><div class="n" data-w="${w}" style="position:absolute;left:0;right:0;text-align:center;font-size:64px;font-weight:800;font-variant-numeric:tabular-nums">0</div><div style="position:absolute;left:0;right:0;bottom:0;text-align:center;font-size:30px;color:${T.text2};font-weight:550">${esc(p[k])}</div></div>`).join(''),
    zeig: (el, t, p) => { const mx = Math.max(+p.wert_links, +p.wert_rechts, 1); el.querySelectorAll('.s').forEach((s, i) => { const v = +p[s.dataset.w] || 0, e = aus(teil(t, .25 + i * .45, .9)), h = 330 * v / mx * e; s.style.height = h + 'px'; const n = el.querySelectorAll('.n')[i]; n.style.bottom = (74 + h) + 'px'; n.textContent = zahl(v * e) + (p.einheit ? ' ' + p.einheit : ''); }); } };
  B.chat = { tags: ['text', 'dialog'], name: 'Nachrichten', kurz: 'Sprechblasen, die nacheinander aufpoppen', std: { nachrichten: 'Ist meine Website betroffen?\n> Wenn sie auf PHP läuft: ja.\nWas mache ich jetzt?' }, felder: [['nachrichten', 'Nachrichten (eine je Zeile, Antwort mit > beginnen)', 'lang']],
    html: (p, T) => liste(p.nachrichten).slice(0, 4).map((n, i) => { const ich = !n.startsWith('>'); return `<div class="esl-blase" style="top:${50 + i * 138}px;${ich ? `right:50px;background:${T.akzent};color:${rgb(T.akzent).reduce((s, v) => s + v, 0) > 430 ? '#111' : '#fff'};border-bottom-right-radius:10px` : `left:50px;background:${a(T.text, .14)};border-bottom-left-radius:10px`}">${esc(n.replace(/^>\s*/, ''))}</div>`; }).join(''),
    zeig: (el, t) => el.querySelectorAll('.esl-blase').forEach((b, i) => { const e = aus(teil(t, .2 + i * .7, .3)); b.style.opacity = e; b.style.transform = `translateY(${(1 - e) * 24}px) scale(${.92 + .08 * e})`; b.style.transformOrigin = b.style.right ? '100% 100%' : '0 100%'; }) };
  B.zitat = { tags: ['text', 'beleg'], name: 'Quelle', kurz: 'Ein Satz mit Quellenangabe', std: { text: 'Die Lücke existiert seit zehn Jahren.', quelle: 'Sicherheitsbericht, Oktober 2026' }, felder: [['text', 'Satz', 'lang'], ['quelle', 'Quelle']],
    html: (p, T) => `<div style="position:absolute;left:50px;top:30px;font-size:190px;font-weight:900;color:${T.akzent};line-height:1">“</div><div class="t" style="position:absolute;left:54px;right:54px;top:200px;font-size:${kl(2300 / Math.max(20, String(p.text).length), 40, 62)}px;font-weight:650;letter-spacing:-.015em;line-height:1.22">${esc(p.text)}</div><div class="q esl-sub" style="position:absolute;left:54px;bottom:46px;font-size:26px">${esc(p.quelle)}</div>`,
    zeig: (el, t) => { const x = el.querySelector('.t'), e = aus(teil(t, .15, .5)); x.style.opacity = e; x.style.transform = `translateY(${(1 - e) * 26}px)`; el.querySelector('.q').style.opacity = aus(teil(t, .6, .4)); } };
  // Nur für Filme ohne Kamera (engine/film.py): füllen das ganze Bild und stehen nicht in der Galerie.
  B.bild = { versteckt: true, voll: true, tags: ['film'], name: 'Bild', kurz: 'Standbild im Vollbild mit langsamem Zoom', std: { datei: '', zoom: 8, dunkel: 35 }, felder: [['datei', 'Bilddatei'], ['zoom', 'Zoom in Prozent', 'zahl'], ['dunkel', 'Abdunkeln oben in Prozent', 'zahl']],
    html: p => `<img class="b" src="${esc(p.datei)}" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;transform-origin:50% 45%"><div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,${kl(p.dunkel / 100, 0, .9)}) 0%,rgba(0,0,0,0) 38%,rgba(0,0,0,0) 62%,rgba(0,0,0,${kl(p.dunkel / 100, 0, .9)}) 100%)"></div>`,
    zeig: (el, t, p, T, H, dauer) => { el.querySelector('.b').style.transform = `scale(${1 + kl(p.zoom / 100, 0, .5) * kl(t / Math.max(1, dauer || 6))})`; } };
  B.leer = { versteckt: true, voll: true, tags: ['film'], name: 'Leer', kurz: 'Nichts: Platz für einen Clip, der später darunter liegt', std: {}, felder: [], html: () => '', zeig: () => {} };
  // Verzeichnis für die Oberfläche: entsteht aus den Bausteinen selbst (Name, Beschreibung, Schlagworte, Felder), niemand pflegt es von Hand
  const BAUSTEINE = []; const FEST = new Set(Object.keys(B)); const ORIGINAL = {};
  function verzeichnis() {
    BAUSTEINE.length = 0;
    for (const [key, b] of Object.entries(B)) if (!b.versteckt) BAUSTEINE.push({ key, name: b.name || key, kurz: b.kurz || '', tags: b.tags || [], std: b.std || {}, eigen: !!b.eigen, angepasst: !!b.eigen && FEST.has(key), fehler: b.fehler || null, lottie: b.lottie || null, herkunft: b.herkunft || '',
      felder: (b.felder || []).map(([k, label, typ]) => ({ k, label, typ: typ || 'text' })) });
  }
  verzeichnis();
  const H = { esc, kl, aus, weich, einaus, feder, versatz, teil, zahl, liste, rgb, a };   // Helfer für eigene Bausteine (ESLib.h)
  // Eigener Baustein (eine Datei in eigene/animationen/bausteine/). Gleicher Schlüssel wie ein mitgelieferter = deine Fassung ersetzt ihn.
  function neu(key, def) {
    if (!/^[a-z0-9_]{2,24}$/.test(key) || !def || typeof def.html !== 'function') { console.warn('Baustein ' + key + ': Schlüssel oder html() fehlt'); return; }
    if (FEST.has(key) && !ORIGINAL[key] && !B[key].eigen) ORIGINAL[key] = B[key];
    B[key] = { felder: [], std: {}, zeig: () => {}, ...def, eigen: true }; verzeichnis();
  }
  function weg(key) { if (ORIGINAL[key]) B[key] = ORIGINAL[key]; else if (B[key] && B[key].eigen) delete B[key]; delete ORIGINAL[key]; verzeichnis(); }

  function thema(t) { const basis = THEMEN['glas-blau']; if (typeof t === 'string') return { ...basis, ...(THEMEN[t] || {}) }; return { ...basis, ...(t && t.basis && THEMEN[t.basis] || {}), ...(t || {}) }; }

  // Untertitel der Bühne. Stil fehlt = wie bisher (fett, groß, ganze Phrase). "leise" = dünn und klein (Helvetica Neue normal, 2,6 % der Bildhöhe,
  // Mitte bei 76,5 % von oben), höchstens 4 Wörter, kommende Wörter auf 44 % Deckkraft, gesprochene voll. Braucht je Phrase `woerter: [[Wort, Sekunde], …]`.
  function untertitel(raum, spec, Hd, T) {
    const uts = (spec.untertitel || []).map(u => ({ ...u, von: +u.von, bis: +u.bis })); if (!uts.length) return () => {};
    const leise = spec.untertitel_stil === 'leise', ut = document.createElement('div'); let letzter = null;
    ut.className = 'esl-ut'; ut.style.cssText = leise
      ? `position:absolute;left:60px;right:60px;top:${Math.round(Hd * .765 - Hd * .013)}px;text-align:center;font-family:"Helvetica Neue",Helvetica,Inter,Arial,sans-serif;font-size:${Math.round(Hd * .026)}px;line-height:1;font-weight:400;letter-spacing:-.2px;color:#fff;text-shadow:0 2px 3px rgba(0,0,0,.5);z-index:5`
      : `position:absolute;left:80px;right:80px;top:${Hd - 470}px;text-align:center;font-size:62px;font-weight:800;letter-spacing:-.02em;color:#fff;text-shadow:0 3px 18px rgba(0,0,0,.8),0 0 4px rgba(0,0,0,.7)`;
    raum.appendChild(ut);
    return t => {
      const u = uts.find(u => t >= u.von && t < u.bis);
      if (!leise) { ut.textContent = u ? u.text : ''; if (u) { const e = aus(teil(t, u.von, .1)); ut.style.transform = `scale(${.94 + .06 * e})`; ut.style.opacity = e; } return; }
      if (u !== letzter) { letzter = u; ut.innerHTML = u ? (u.woerter || u.text.split(/\s+/).map(w => [w, u.von])).map(w => `<span>${esc(w[0])}</span>`).join(' ') : ''; }
      if (u) [...ut.children].forEach((sp, i) => { const w = (u.woerter || [])[i]; sp.style.opacity = !w || t >= w[1] ? 1 : .44; });
    };
  }
  // Film-Look als Schicht über der ganzen Bühne (spec.look = "studio" oder { abdunklung, gluehen, koernung, streifen } je 0 bis 1). Fehlt die Angabe, gibt es keine Schicht.
  // Abdunklung oben und am Rand, Glühen um helle Flächen (unscharfe, aufgehellte Kopie des Bildes, nur die Lichter), Körnung mit fester Saat je Bild.
  function filmlook(root, spec, Wd, Hd) {
    const L = spec.look === 'studio' ? {} : (spec.look && typeof spec.look === 'object' ? spec.look : null); if (!L) return () => {};
    const ab = L.abdunklung ?? .8, gl = L.gluehen ?? .55, ko = L.koernung ?? .5, stf = L.streifen ?? .5, fps = +spec.fps || 30, d = document.createElement('div');
    d.className = 'esl-look'; d.style.cssText = 'position:absolute;inset:0;pointer-events:none;z-index:4';
    d.innerHTML = (gl > 0 ? `<div style="position:absolute;inset:0;backdrop-filter:blur(${Math.round(Wd * .022)}px) brightness(1.5) contrast(2.6) saturate(1.2);-webkit-backdrop-filter:blur(${Math.round(Wd * .022)}px) brightness(1.5) contrast(2.6);mix-blend-mode:screen;opacity:${(.5 * gl).toFixed(3)}"></div>` : '')
      + (stf > 0 ? `<div style="position:absolute;inset:0;background:linear-gradient(104deg,transparent 30%,rgba(255,60,60,${.04 * stf}) 36%,rgba(255,220,80,${.04 * stf}) 39%,rgba(80,255,160,${.04 * stf}) 42%,rgba(90,140,255,${.04 * stf}) 45%,transparent 51%);mix-blend-mode:screen"></div>` : '')
      + (ab > 0 ? `<div style="position:absolute;inset:0;background:radial-gradient(120% 85% at 50% 52%,rgba(0,0,0,0) 45%,rgba(0,0,0,${.78 * ab}) 100%),linear-gradient(rgba(0,0,0,${.8 * ab}),rgba(0,0,0,0) 30%)"></div>` : '')
      + (ko > 0 ? `<svg width="${Wd}" height="${Hd}" style="position:absolute;inset:0;opacity:${(.17 * ko).toFixed(3)};mix-blend-mode:overlay"><filter id="eslk${Wd}"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" seed="1"/><feColorMatrix type="saturate" values="0"/></filter><rect width="100%" height="100%" filter="url(#eslk${Wd})"/></svg>` : '');
    root.appendChild(d); const tb = d.querySelector('feTurbulence'); let alt = -1;
    return t => { if (!tb) return; const n = Math.floor(t * fps + 1e-6); if (n !== alt) { alt = n; tb.setAttribute('seed', 1 + (n % 997)); } };
  }
  function buehne(root, spec) {
    if (spec.zahlen) window.ES_ZAHLEN = spec.zahlen;   // Schreibweise von Zahlen (de-DE: 1.000,5 · en-US: 1,000.5), aus der Sprache der Oberfläche
    const T = thema(spec.thema), Wd = spec.breite || 1080, Hd = spec.hoehe || 960, fb = spec.schriften || '/assets/fonts/';
    const id = 'esl' + Math.random().toString(36).slice(2, 8); root.classList.add('esl', id); root.style.width = Wd + 'px'; root.style.height = Hd + 'px';
    const st = document.createElement('style'); st.textContent = css(T, fb, !!spec.transparent).replace(/\.esl\b(?!-)/g, '.esl.' + id).replace(/\.esl-/g, '.' + id + ' .esl-'); root.appendChild(st);
    const raum = document.createElement('div'); raum.className = 'esl-raum'; raum.style.height = Hd + 'px'; root.appendChild(raum);
    const oben = Math.max(40, Math.round((Hd - 628) / 2 + (Hd < 1200 ? 26 : 0)));
    raum.innerHTML = spec.transparent ? '' : `<div class="esl-glow" style="top:${oben - 322}px"></div><div class="esl-vign"></div>`;
    if (spec.transparent) root.style.background = 'transparent';
    if (spec.karte) { const k = spec.karte, y0 = oben + 314; raum.style.transformOrigin = `540px ${y0}px`; raum.style.transform = `translate(${(k.x ?? 540) - 540}px, ${(k.y ?? y0) - y0}px) scale(${k.skala ?? 1})`; }   // Karte über dem laufenden Bild: kleiner und an eine freie Stelle
    const sz = (spec.szenen || []).filter(s => B[s.baustein]).map(s => ({ ...s, von: +s.von || 0, p: { ...B[s.baustein].std, ...(s.props || {}) } })).sort((x, y) => x.von - y.von);
    sz.forEach((s, i) => {
      const b = B[s.baustein], el = document.createElement('div'); el.className = 'esl-szene';
      let innen = ''; try { innen = b.html(s.p, T, H); } catch (e) { innen = `<div style="font-size:26px;color:${T.schlecht}">Fehler im Baustein ${esc(s.baustein)}: ${esc(e.message)}</div>`; s.kaputt = true; window.__eslFehler = `${s.baustein}: ${e.message}`; }
      el.innerHTML = b.voll ? `<div class="i" style="position:absolute;inset:0">${innen}</div>` : b.ohneKarte ? `<div class="i" style="position:absolute;left:0;right:0;top:${oben - 262}px;height:960px">${innen}</div>` : `<div class="esl-karte ${b.rot ? 'rot' : ''} i" style="top:${oben}px">${innen}</div>`;
      if (s.kopf && Hd >= 1500) {   // Überschrift über der Grafik (Filme ohne Kamera): *Wort* steht in der Akzentfarbe
        const txt = esc(s.kopf).replace(/\*(.+?)\*/g, `<span style="color:${T.akzent}">$1</span>`).replace(/\n/g, '<br>'), gr = kl(2600 / Math.max(18, String(s.kopf).length), 58, 96);
        el.insertAdjacentHTML('beforeend', `<div class="esl-kopf" style="position:absolute;left:70px;right:70px;${b.voll ? 'top:230px' : `bottom:${Hd - oben + 64}px`};text-align:center;font-size:${gr}px;font-weight:800;letter-spacing:-.025em;line-height:1.08;${b.voll || spec.transparent ? 'text-shadow:0 3px 24px rgba(0,0,0,.75),0 0 4px rgba(0,0,0,.6);color:#fff' : ''}">${txt}</div>`);
      }
      if (s.quelle) el.insertAdjacentHTML('beforeend', `<div class="esl-quelle" style="top:${oben + 642}px">${esc(s.quelle)}</div>`);
      raum.appendChild(el); s.el = el; s.bis = s.bis != null ? +s.bis : (sz[i + 1] ? sz[i + 1].von : Infinity);
    });
    const fps = +spec.fps || 30; window.ES_FPS = fps;
    // text_fest (für Bewegungsunschärfe über Zwischenbilder): Text und Zahlen wechseln nur am Bildanfang, nie innerhalb des offenen Verschlusses.
    // Sonst liegen bei einem laufenden Zähler zwei Ziffern übereinander. Alles andere (Lage, Größe, Balken) verwischt weiter.
    const texte = el => { const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), out = []; let n; while ((n = w.nextNode())) out.push(n); return out; };
    // Bewegung: fehlt die Angabe, bleibt alles wie bisher. "feder" = Einstieg per Feder, Überschrift 2 Bilder versetzt, langsamer Kamerazug über die ganze Szene.
    const bw = spec.bewegung === 'feder' ? { einstieg: 'feder', kamerazug: true } : (spec.bewegung && typeof spec.bewegung === 'object' ? spec.bewegung : {});
    const fk = +bw.k || 160, fc = +bw.c || 16, fm = +bw.m || .8, zug = bw.kamerazug === true ? 6 : +bw.kamerazug || 0;   // kamerazug: Zoom in Prozent über die Szene (true = 6)
    const ut = untertitel(raum, spec, Hd, T);
    const look = filmlook(root, spec, Wd, Hd);
    function seek(t) {
      ut(t); look(t);
      for (const s of sz) {
        const an = t >= s.von && t < s.bis; s.el.style.display = an ? 'block' : 'none'; if (!an) continue;
        const lt = t - s.von, dauer = s.bis === Infinity ? 0 : s.bis - s.von, raus = s.bis === Infinity ? 0 : teil(lt, s.bis - s.von - .12, .12);
        let e, tr;
        if (bw.einstieg === 'feder') { e = feder(lt, fk, fc, fm); s.el.style.opacity = kl(lt * fps / 2) * (1 - raus); tr = `translateY(${(1 - e) * 30}px) scale(${.95 + .05 * e})`; }
        else { e = aus(teil(lt, 0, .32)); s.el.style.opacity = e * (1 - raus); tr = `translateY(${(1 - e) * 26}px) scale(${.965 + .035 * e})`; }
        if (zug) { const k = einaus(lt / (dauer || 6)); tr = `perspective(2600px) scale(${1 + zug / 100 * k}) rotateY(${(k - .5) * 2.4}deg) rotateX(${(.5 - k) * 1.2}deg) ` + tr; s.el.style.transformOrigin = '50% 46%'; }
        s.el.style.transform = tr;
        if (!s.kaputt) try { const ie = s.el.querySelector('.i'); let fest = null;
          if (spec.text_fest) { B[s.baustein].zeig(ie, Math.floor(t * fps + 1e-6) / fps - s.von, s.p, T, H, dauer); fest = texte(ie).map(n => n.nodeValue); }   // Stand am Bildanfang merken
          B[s.baustein].zeig(ie, lt, s.p, T, H, dauer);
          if (fest) { const jetzt = texte(ie); if (jetzt.length === fest.length) jetzt.forEach((n, i) => { if (n.nodeValue !== fest[i]) n.nodeValue = fest[i]; }); }
          const kf = s.el.querySelector('.esl-kopf'); if (kf) { const k = bw.einstieg === 'feder' ? feder(lt - 2 / fps, fk, fc, fm) : aus(teil(lt, .05, .4)); kf.style.opacity = bw.einstieg === 'feder' ? kl((lt - 2 / fps) * fps / 2) : k; kf.style.transform = `translateY(${(1 - k) * -22}px)`; } } catch (e) { s.kaputt = true; window.__eslFehler = `${s.baustein}: ${e.message}`; console.warn('Baustein ' + s.baustein + ': ' + e.message); }
      }
    }
    seek(0); return { seek, thema: T, szenen: sz };
  }
  // Fremde Animationen im Lottie-Format (eigene/animationen/lottie/*.json): jede Datei wird ein eigener Baustein, der frei im Bild steht.
  // Abgespielt wird mit lottie-web (MIT, motion/library/lottie.min.js), Bild für Bild über die Zeit gesteuert. LOTTIE[datei] = Inhalt der Datei.
  const LOTTIE = {};
  function lottieBaustein(key, datei, meta) {
    meta = meta || {};
    neu(key, { name: meta.name || datei, kurz: 'Lottie-Animation' + (meta.quelle ? ' · ' + String(meta.quelle).replace(/^https?:\/\/(www\.)?/, '').split('/')[0] : ''), tags: ['lottie'], lottie: { datei, quelle: meta.quelle || '', lizenz: meta.lizenz || '' }, ohneKarte: true,
      std: { titel: '', groesse: 100, tempo: 100, schleife: 1 }, felder: [['titel', 'Zeile darunter'], ['groesse', 'Größe in Prozent', 'zahl'], ['tempo', 'Tempo in Prozent', 'zahl'], ['schleife', 'Wiederholen (1 = ja, 0 = einmal)', 'zahl']],
      html: (p, T) => `<div class="lot" style="position:absolute;left:${540 - 300 * kl(p.groesse / 100, .2, 1.7)}px;top:${580 - 300 * kl(p.groesse / 100, .2, 1.7)}px;width:${600 * kl(p.groesse / 100, .2, 1.7)}px;height:${600 * kl(p.groesse / 100, .2, 1.7)}px"></div><div class="esl-sub" style="position:absolute;left:0;right:0;top:${590 + 300 * kl(p.groesse / 100, .2, 1.7)}px;text-align:center;font-size:36px;font-weight:600;color:${T.text};text-shadow:0 2px 14px rgba(0,0,0,.65),0 0 3px rgba(0,0,0,.5)">${esc(p.titel)}</div>`,
      zeig: (el, t, p) => {
        const box = el.querySelector('.lot'); if (!box) return;
        if (!box._a) { const d = LOTTIE[datei]; if (!d || !window.lottie) return; box._a = window.lottie.loadAnimation({ container: box, renderer: 'svg', loop: false, autoplay: false, animationData: JSON.parse(JSON.stringify(d)) }); }
        const A = box._a, n = Math.max(1, A.totalFrames || 1), fr = A.frameRate || 30; let f = t * kl(p.tempo / 100, .1, 4) * fr; f = +p.schleife ? f % n : Math.min(f, n - 1);
        A.goToAndStop(f, true); box.style.opacity = aus(teil(t, 0, .2));
      } });
  }
  window.ESLib = { buehne, untertitel, filmlook, BAUSTEINE, THEMEN, SCHRIFTEN, thema, neu, weg, h: H, LOTTIE, lottieBaustein };
})();
