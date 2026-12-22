// Dinge (Requisiten) für 2D-Cartoon-Szenen. ding(spec, t) -> SVG. Ursprung = Mitte unten (Bodenkontakt).
(function () {
  const C = window.CARTOON, T = C.TINTE;
  const f = n => Math.round(n * 10) / 10;
  const dinge = {};

  // Kleiner Kombi, fährt nach rechts. Räder drehen sich mit der zurückgelegten Strecke (z.x).
  dinge.auto = (z, t) => {
    const farbe = z.farbe || '#D9A441', dreh = f((z.x || 0) / (2 * Math.PI * 34) * 360);
    const rad = x => `<g transform="translate(${x} -34)"><circle r="40" fill="#22262B" stroke="${T}" stroke-width="5"/><g transform="rotate(${dreh})"><circle r="19" fill="#B8BDC2" stroke="${T}" stroke-width="4"/><circle r="6" fill="#7C8389"/>${[0, 90, 180, 270].map(a => `<circle cx="${f(Math.cos(a * Math.PI / 180) * 12)}" cy="${f(Math.sin(a * Math.PI / 180) * 12)}" r="2.6" fill="#5A6066"/>`).join('')}</g></g>`;
    return `<ellipse cx="0" cy="-2" rx="230" ry="16" fill="#000" opacity=".25"/>
      <path d="M -214 -60 Q -220 -122 -176 -132 L -150 -136 Q -118 -214 -40 -220 L 70 -220 Q 124 -218 152 -150 L 196 -140 Q 226 -132 224 -92 L 222 -60 Q 220 -36 196 -36 L -190 -36 Q -214 -36 -214 -60 Z" fill="${farbe}" stroke="${T}" stroke-width="5" stroke-linejoin="round"/>
      <path d="M -132 -140 Q -106 -198 -44 -202 L -6 -202 L -6 -140 Z" fill="#A9C6D3" stroke="${T}" stroke-width="5" stroke-linejoin="round"/>
      <path d="M 10 -202 L 64 -202 Q 108 -198 130 -142 L 10 -140 Z" fill="#A9C6D3" stroke="${T}" stroke-width="5" stroke-linejoin="round"/>
      <path d="M -112 -150 L -84 -190" stroke="#FFFFFF" stroke-width="7" stroke-linecap="round" opacity=".55"/>
      <path d="M -214 -92 H 224" stroke="${T}" stroke-width="3" opacity=".3"/>
      <rect x="196" y="-124" width="26" height="18" rx="6" fill="#FFF1C2" stroke="${T}" stroke-width="4"/>
      <rect x="-214" y="-118" width="16" height="22" rx="4" fill="#FF7A6B" stroke="${T}" stroke-width="4"/>
      <path d="M -20 -126 H 6" stroke="${T}" stroke-width="5" stroke-linecap="round"/>
      ${rad(-128)}${rad(140)}`;
  };

  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const feder = x => { if (x <= 0) return 0; if (x >= 1) return 1; return 1 + 2.2 * Math.pow(x - 1, 3) + 1.2 * Math.pow(x - 1, 2); };
  const pop = (z, t, dauer = .35) => feder((t - (z.ab || 0)) / dauer);   // 0 -> 1 mit kurzem Überschwingen ab z.ab
  const schrift = (gew = 600) => `font-family="DM Sans" font-weight="${gew}"`;

  // Tresen (Café), Vorderansicht. Figuren mit kleinerem y stehen dahinter, mit größerem davor.
  dinge.tresen = (z) => {
    const b = z.breite || 1120, h = z.hoehe || 400, x0 = -b / 2;
    const latten = Array.from({ length: Math.floor(b / 80) }, (_, i) => `<line x1="${x0 + 40 + i * 80}" y1="${-h + 40}" x2="${x0 + 40 + i * 80}" y2="0" stroke="#523726" stroke-width="5"/>`).join('');
    const maschine = z.maschine === false ? '' : `<g transform="translate(${z.maschine_x ?? 250} ${-h})"><rect x="-90" y="-170" width="180" height="170" rx="16" fill="#C5CDD1" stroke="${T}" stroke-width="5"/><rect x="-70" y="-150" width="140" height="44" rx="8" fill="#2A3238"/><circle cx="-36" cy="-128" r="9" fill="#FF7A6B"/><circle cx="0" cy="-128" r="9" fill="#3CCB8A"/><rect x="-24" y="-100" width="48" height="24" rx="4" fill="#5A646B" stroke="${T}" stroke-width="4"/><rect x="-22" y="-52" width="44" height="52" rx="7" fill="#F4F1E8" stroke="${T}" stroke-width="4"/></g>`;
    return `${maschine}<rect x="${x0}" y="${-h}" width="${b}" height="${h}" fill="#6B4A35" stroke="${T}" stroke-width="5"/>${latten}
      <rect x="${x0 - 10}" y="${-h - 30}" width="${b + 20}" height="40" rx="6" fill="#C9A27A" stroke="${T}" stroke-width="5"/>`;
  };

  // Tisch, Vorderansicht mit Tischdecke. teller: Anzahl Teller, verteilt.
  dinge.tisch = (z) => {
    const b = z.breite || 980, h = z.hoehe || 330, x0 = -b / 2, decke = z.decke || '#5A3A2C', platte = z.platte || '#8E6248';
    const teller = Array.from({ length: z.teller || 0 }, (_, i) => { const x = x0 + b * (i + 1) / ((z.teller || 0) + 1); return `<ellipse cx="${f(x)}" cy="${-h + 4}" rx="62" ry="16" fill="#F4F1E8" stroke="${T}" stroke-width="4"/><ellipse cx="${f(x)}" cy="${-h + 2}" rx="34" ry="8" fill="#C4532F" opacity=".85"/>`; }).join('');
    return `<rect x="${x0}" y="${-h}" width="${b}" height="${h}" fill="${decke}" stroke="${T}" stroke-width="5"/>
      <rect x="${x0 - 14}" y="${-h - 24}" width="${b + 28}" height="34" rx="8" fill="${platte}" stroke="${T}" stroke-width="5"/>${teller}`;
  };

  // Laptop auf dem Tisch, Bildschirm zur Kamera. inhalt: dunkel | call | zahlen
  dinge.laptop = (z, t) => {
    const w = 380, h = 240;
    let bild = `<rect x="${-w / 2 + 14}" y="${-h - 6}" width="${w - 28}" height="${h - 28}" rx="6" fill="#1A2230"/><path d="M ${-w / 2 + 30} ${-h + 10} L ${-w / 2 + 110} ${-h + 10} L ${-w / 2 + 40} ${-50}" fill="#FFFFFF" opacity=".05"/>`;
    if (z.inhalt === 'call') {
      const kacheln = [['#E0703E', '#3B2A22', -86, -h + 50], ['#5E7A5E', '#B9B4AC', 86, -h + 50], ['#8C5A7A', '#2A1E18', 0, -h + 150]];
      bild += kacheln.map(([farbe, haar, x, y], i) => { const auf = feder((t - (z.start ?? z.ab ?? 0) - .15 * i) / .3); return `<g transform="translate(${x} ${y}) scale(${f(auf)})" opacity="${f(Math.min(1, auf))}"><rect x="-80" y="-48" width="160" height="96" rx="8" fill="${farbe}" opacity=".9"/><circle cx="0" cy="-2" r="26" fill="#EFCBB0" stroke="${T}" stroke-width="3"/><path d="M -26 -8 Q -24 -34 0 -34 Q 24 -34 26 -8 Q 10 -22 -26 -8 Z" fill="${haar}"/><circle cx="-9" cy="0" r="3" fill="${T}"/><circle cx="9" cy="0" r="3" fill="${T}"/><path d="M -8 10 Q 0 16 8 10" fill="none" stroke="${T}" stroke-width="3" stroke-linecap="round"/><path d="M -30 48 Q -30 24 0 24 Q 30 24 30 48 Z" fill="#2B2F38"/></g>`; }).join('');
    }
    if (z.inhalt === 'zahlen') bild += [60, 110, 160, 220].map((hh, i) => `<rect x="${-120 + i * 64}" y="${-40 - hh * Math.min(1, Math.max(0, (t - (z.start ?? z.ab ?? 0) - i * .12) / .4))}" width="40" height="${f(hh * Math.min(1, Math.max(0, (t - (z.start ?? z.ab ?? 0) - i * .12) / .4)))}" rx="4" fill="${i === 3 ? '#4D74FF' : '#3354A0'}"/>`).join('');
    return `<rect x="${-w / 2}" y="${-h - 20}" width="${w}" height="${h}" rx="14" fill="#C5CDD1" stroke="${T}" stroke-width="5"/>${bild}
      <path d="M ${-w / 2 - 30} -14 L ${w / 2 + 30} -14 L ${w / 2 + 14} 6 L ${-w / 2 - 14} 6 Z" fill="#AEB7BC" stroke="${T}" stroke-width="5" stroke-linejoin="round"/><circle cx="0" cy="${-h / 2 - 20}" r="0"/>`;
  };

  // Handy mit Feed-Beitrag (Uhr oder Auto), groß im Bild, gleitet über x herein
  dinge['handy-feed'] = (z, t) => {
    const w = 330, h = 620, motiv = z.motiv || 'uhr';
    const motive = {
      uhr: `<circle cx="0" cy="-330" r="62" fill="#D9A441" stroke="${T}" stroke-width="5"/><circle cx="0" cy="-330" r="46" fill="#F4F1E8" stroke="${T}" stroke-width="4"/><line x1="0" y1="-330" x2="0" y2="-362" stroke="${T}" stroke-width="5" stroke-linecap="round"/><line x1="0" y1="-330" x2="22" y2="-322" stroke="${T}" stroke-width="5" stroke-linecap="round"/><rect x="-26" y="-430" width="52" height="40" rx="6" fill="#7A5A3A" stroke="${T}" stroke-width="4"/><rect x="-26" y="-270" width="52" height="40" rx="6" fill="#7A5A3A" stroke="${T}" stroke-width="4"/>`,
      auto: `<path d="M -120 -300 Q -122 -330 -96 -334 L -80 -336 Q -60 -380 -16 -382 L 40 -382 Q 72 -380 86 -340 L 110 -334 Q 126 -330 124 -306 L 122 -296 Q 120 -284 106 -284 L -106 -284 Q -120 -284 -120 -300 Z" fill="#D23F57" stroke="${T}" stroke-width="5" stroke-linejoin="round"/><circle cx="-66" cy="-284" r="22" fill="#22262B" stroke="${T}" stroke-width="4"/><circle cx="74" cy="-284" r="22" fill="#22262B" stroke="${T}" stroke-width="4"/><path d="M -70 -340 Q -56 -370 -18 -372 L -4 -372 L -4 -340 Z M 8 -372 L 36 -372 Q 62 -370 72 -342 L 8 -340 Z" fill="#A9C6D3" stroke="${T}" stroke-width="4"/>`,
    };
    return `<g transform="rotate(${z.drehung ?? 4})"><rect x="${-w / 2}" y="${-h}" width="${w}" height="${h}" rx="40" fill="${T}"/>
      <rect x="${-w / 2 + 14}" y="${-h + 14}" width="${w - 28}" height="${h - 28}" rx="28" fill="#FAFBF7"/>
      <text x="${-w / 2 + 36}" y="${-h + 64}" ${schrift(700)} font-size="22" fill="${T}">Folge ich</text>
      <circle cx="${-w / 2 + 50}" cy="${-h + 108}" r="20" fill="${z.avatar || '#D23F57'}" stroke="${T}" stroke-width="3"/><rect x="${-w / 2 + 80}" y="${-h + 98}" width="110" height="12" rx="6" fill="#C9CEC4"/>
      <rect x="${-w / 2 + 14}" y="${-h + 140}" width="${w - 28}" height="290" fill="${z.grund || '#F2E4D2'}"/>${motive[motiv] || ''}
      <text x="${-w / 2 + 36}" y="-118" ${schrift(700)} font-size="22" fill="${T}">♥ ${esc(z.likes || '3.402')}</text>
      <text x="${-w / 2 + 36}" y="-84" ${schrift(500)} font-size="19" fill="#5D6558">${esc(z.text || 'endlich meins')}</text></g>`;
  };

  // Benachrichtigung oben im Bild (Bildschirm-Ebene): art "zahlung" (grün) oder "abgelehnt" (Koralle)
  dinge.zahlung = (z, t) => {
    const e = pop(z, t), w = 820, h = 150, ab = z.art === 'abgelehnt';
    const icon = ab ? '#FF7A6B' : '#3CCB8A', zeile1 = z.zeile1 || (ab ? 'Karte abgelehnt' : 'Zahlung eingegangen'), zeile2 = z.zeile2 || (ab ? 'Nicht genug Guthaben' : '+12.000,00 €');
    return `<g transform="translate(0 ${f(-40 * (1 - e))}) scale(${f(.85 + .15 * e)})" opacity="${f(Math.min(1, Math.max(0, (t - (z.ab || 0)) / .12)))}">
      <rect x="${-w / 2}" y="${-h / 2 + 8}" width="${w}" height="${h}" rx="34" fill="#0B1114" opacity=".25"/>
      <rect x="${-w / 2}" y="${-h / 2}" width="${w}" height="${h}" rx="34" fill="#FAFBF7"/>
      <rect x="${-w / 2 + 28}" y="-38" width="76" height="76" rx="20" fill="${icon}"/><text x="${-w / 2 + 66}" y="16" text-anchor="middle" ${schrift(800)} font-size="44" fill="#FFFFFF">${ab ? '!' : '€'}</text>
      <text x="${-w / 2 + 130}" y="-14" ${schrift(600)} font-size="28" fill="#5D6558">${esc(zeile1)}</text>
      <text x="${-w / 2 + 130}" y="36" ${schrift(800)} font-size="44" fill="${ab ? '#B8322A' : '#1A7A50'}">${esc(zeile2)}</text></g>`;
  };

  // Sprechblase, Spitze zeigt auf (0,0) = Mund der Figur. seite: links/rechts (wohin die Blase ragt)
  dinge.sprechblase = (z, t) => {
    const zeilen = z.zeilen || [z.text], gr = z.groesse || 40, w = z.breite || Math.max(...zeilen.map(s => String(s).length)) * gr * .52 + 70, h = zeilen.length * gr * 1.25 + 46;
    const s = z.seite === 'links' ? -1 : 1, by = -(z.abstand ?? 90) - h, e = pop(z, t, .3), sk = z.skala || 1, x = z.x ?? 540;
    let bx = s * (z.versatz ?? 40) - w / 2 + s * w * .3;
    bx = Math.max((36 - x) / sk, Math.min((1044 - x) / sk - w, bx));   // Blase bleibt im Bild
    const fx = Math.max(bx + 46, Math.min(bx + w - 46, s * 34));        // Fuß der Spitze nah an der Figur
    return `<g transform="scale(${f(.6 + .4 * e)})" opacity="${f(Math.min(1, Math.max(0, (t - (z.ab || 0)) / .1)))}">
      <path d="M ${f(fx - 20)} ${by + h - 4} L 0 0 L ${f(fx + 20)} ${by + h - 4} Z" fill="#FAFBF7" stroke="${T}" stroke-width="5" stroke-linejoin="round"/>
      <rect x="${f(bx)}" y="${f(by)}" width="${f(w)}" height="${f(h)}" rx="30" fill="#FAFBF7" stroke="${T}" stroke-width="5"/>
      <path d="M ${f(fx - 16)} ${by + h - 3} L ${f(fx + 16)} ${by + h - 3}" stroke="#FAFBF7" stroke-width="8"/>
      ${zeilen.map((l, i) => `<text x="${f(bx + w / 2)}" y="${f(by + 23 + gr * (i + 1) * 1.18)}" text-anchor="middle" ${schrift(700)} font-size="${gr}" fill="${T}">${esc(l)}</text>`).join('')}</g>`;
  };

  C.dinge = dinge;
})();
