// Figuren-Baukasten für 2D-Cartoon-Szenen.
// figur(spec, t) -> SVG-Gruppe. Ursprung = Mitte zwischen den Füßen, y nach oben negativ, Figur ist rund 600 Einheiten hoch.
// spec: { typ, x, y, skala, ausdruck, arme, blick, spricht, haltung, ... } (Zeitlisten erlaubt, siehe buehne.js: wert()).
(function () {
  const TINTE = '#1B2226', S = 5;

  // Typen: Grundwerte je Figur. Szenen können jeden Wert überschreiben.
  const TYPEN = {
    held:   { haut: '#F3CFB3', haar: '#3B2A22', frisur: 'tolle',  pulli: '#3A5AD6', bund: '#2E49B4', kragen: '#FAFBF7', hose: '#1E3A42', schuh: '#FAFBF7', wangen: .4 },
    freund: { haut: '#C98E66', haar: '#1E1714', frisur: 'kurz',   pulli: '#E0703E', bund: '#C25A2C', kragen: '#FAFBF7', hose: '#2B2F38', schuh: '#FAFBF7', wangen: .3 },
    mutter: { haut: '#F1D2BC', haar: '#8A6A55', frisur: 'dutt',   pulli: '#8C5A7A', bund: '#744863', kragen: '#FAFBF7', hose: '#3A3440', schuh: '#E9E4DC', wangen: .45 },
    vater:  { haut: '#EBC5A8', haar: '#B9B4AC', frisur: 'seiten', pulli: '#5E7A5E', bund: '#4C664D', kragen: '#FAFBF7', hose: '#34383A', schuh: '#E9E4DC', wangen: .3, brille: true },
    angeber:{ haut: '#F0C9A6', haar: '#D9B45A', frisur: 'stachel',pulli: '#D23F57', bund: '#B12E45', kragen: '#FAFBF7', hose: '#22262E', schuh: '#FAFBF7', wangen: .3, sonnenbrille: true },
    barista:{ haut: '#DDA982', haar: '#2A1E18', frisur: 'kurz',   pulli: '#3E7D6A', bund: '#326656', kragen: '#FAFBF7', hose: '#2B2F38', schuh: '#FAFBF7', wangen: .3, cap: '#3E7D6A' },
  };

  // Gesichtsausdrücke: Augen, Brauen [hoch, Drehung], Mund.
  const AUSDRUCK = {
    neutral:     { augen: 'offen', bl: [0, 0],    br: [0, 0],    mund: 'neutral' },
    laecheln:    { augen: 'offen', bl: [-3, 0],   br: [-3, 0],   mund: 'laecheln' },
    grinsen:     { augen: 'froh',  bl: [-7, -4],  br: [-7, 4],   mund: 'grinsen' },
    zufrieden:   { augen: 'zu',    bl: [-2, -3],  br: [-2, 3],   mund: 'laecheln' },
    traurig:     { augen: 'offen', bl: [-4, -14], br: [-4, 14],  mund: 'traurig' },
    ueberrascht: { augen: 'gross', bl: [-12, 0],  br: [-12, 0],  mund: 'o' },
    skeptisch:   { augen: 'offen', bl: [-9, -8],  br: [2, 6],    mund: 'schief' },
    genervt:     { augen: 'halb',  bl: [3, 6],    br: [3, -6],   mund: 'flach' },
    stolz:       { augen: 'zu',    bl: [-6, -6],  br: [-6, 6],   mund: 'grinsen' },
  };

  // Armhaltungen: Ellbogen und Hand je Seite (l = Bildseite links). null = Arm hängt.
  const ARME = {
    haengen:  { l: [[-116, -258], [-120, -186]], r: [[116, -258], [120, -186]] },
    hueften:  { l: [[-148, -250], [-86, -196]],  r: [[148, -250], [86, -196]] },
    tasse:    { l: [[-116, -258], [-120, -186]], r: [[118, -238], [52, -262]], ding: 'tasse' },
    winken:   { l: [[-116, -258], [-120, -186]], r: [[158, -318], [176, -428]], winkt: true },
    tippen:   { l: [[-112, -236], [-46, -226]],  r: [[112, -236], [46, -226]] },
    handy:    { l: [[-110, -240], [-30, -268]],  r: [[110, -240], [26, -262]], ding: 'handy' },
    zeigen:   { l: [[-116, -258], [-120, -186]], r: [[160, -300], [214, -330]] },
    achsel:   { l: [[-150, -268], [-168, -330]], r: [[150, -268], [168, -330]] },
  };

  // kleine Helfer
  const f = n => Math.round(n * 10) / 10;
  const hash = s => { let h = 2166136261; for (const c of String(s)) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return (h >>> 0) / 4294967295; };

  // Blinzeln: feste, pro Figur verschiedene Zeitpunkte, alle 2,4 bis 4,6 s, 0,13 s lang
  function blinzelt(id, t) {
    let z = 0.6 + hash(id) * 1.5, i = 0;
    while (z < t + 1) { if (t >= z && t < z + 0.13) return true; z += 2.4 + hash(id + ':' + i++) * 2.2; }
    return false;
  }

  // Mund beim Sprechen: Öffnung 0..1, unregelmäßig im Silbentakt (~7 Hz)
  function mundAuf(id, t) {
    const a = Math.sin(t * 2 * Math.PI * 6.8 + hash(id) * 6), b = Math.sin(t * 2 * Math.PI * 3.1 + 1.3);
    return Math.max(0, Math.min(1, 0.45 + 0.55 * a * (0.6 + 0.4 * b)));
  }

  function frisur(k, art, hinten) {
    const h = `fill="${k.haar}" stroke="${TINTE}" stroke-width="${S}" stroke-linejoin="round"`;
    switch (art) {
      case 'tolle': return hinten ? '' : `<path ${h} d="M -108 -452 C -120 -530 -72 -578 -22 -580 C -8 -606 36 -608 58 -588 C 100 -574 120 -528 108 -452 C 102 -476 92 -492 76 -500 C 40 -512 -12 -508 -52 -497 C -80 -489 -98 -474 -108 -452 Z"/><path d="M -4 -582 C 20 -560 30 -530 22 -508" fill="none" stroke="${TINTE}" stroke-width="4" stroke-linecap="round" opacity=".45"/><path d="M -70 -548 Q -50 -568 -26 -570" fill="none" stroke="#FFFFFF" stroke-width="7" stroke-linecap="round" opacity=".22"/>`;
      case 'kurz': return hinten ? '' : `<path ${h} d="M -108 -462 C -114 -534 -62 -566 0 -566 C 62 -566 114 -534 108 -462 C 96 -486 70 -500 40 -503 C 10 -500 -22 -505 -50 -504 C -80 -500 -100 -484 -108 -462 Z"/>`;
      case 'stachel': return hinten ? '' : `<path ${h} d="M -108 -470 L -112 -540 L -80 -520 L -70 -588 L -38 -540 L -10 -606 L 18 -544 L 50 -596 L 70 -534 L 104 -560 L 108 -470 C 90 -500 40 -508 0 -506 C -40 -508 -90 -500 -108 -470 Z"/>`;
      case 'dutt': return hinten
        ? `<circle cx="0" cy="-590" r="44" ${h}/>`
        : `<path ${h} d="M -110 -430 C -122 -522 -70 -572 0 -572 C 70 -572 122 -522 110 -430 C 104 -470 90 -494 60 -504 C 30 -486 -10 -492 -40 -512 C -70 -500 -100 -476 -110 -430 Z"/>`;
      case 'seiten': return hinten ? '' : `<path ${h} d="M -110 -420 C -118 -470 -112 -500 -96 -512 C -84 -492 -82 -462 -86 -420 Z"/><path ${h} d="M 110 -420 C 118 -470 112 -500 96 -512 C 84 -492 82 -462 86 -420 Z"/>`;
      case 'locken': return hinten ? '' : Array.from({ length: 9 }, (_, i) => { const a = Math.PI * (1.05 + i * 0.112); return `<circle cx="${f(Math.cos(a) * 92)}" cy="${f(-470 + Math.sin(a) * 92)}" r="34" ${h}/>`; }).join('');
      default: return '';
    }
  }

  function augen(k, ex, blink, blick) {
    const dx = f((blick || 0) * 7);
    const auge = (x) => {
      const cx = x + dx;
      if (blink || ex.augen === 'zu') return `<path d="M ${cx - 13} -440 Q ${cx} -452 ${cx + 13} -440" fill="none" stroke="${TINTE}" stroke-width="5.5" stroke-linecap="round"/>`;
      if (ex.augen === 'froh') return `<path d="M ${cx - 12} -436 Q ${cx} -458 ${cx + 12} -436 Z" fill="${TINTE}" stroke="${TINTE}" stroke-width="3" stroke-linejoin="round"/>`;
      const ry = ex.augen === 'gross' ? 19 : 15, rx = ex.augen === 'gross' ? 13 : 11;
      let s = `<ellipse cx="${cx}" cy="-440" rx="${rx}" ry="${ry}" fill="${TINTE}"/><circle cx="${f(cx - 3.5)}" cy="${-440 - ry * 0.4}" r="4.2" fill="#FFFFFF"/>`;
      if (ex.augen === 'halb') s += `<rect x="${cx - 16}" y="${-440 - ry - 4}" width="32" height="${ry + 2}" fill="${k.haut}"/><line x1="${cx - 14}" y1="-442" x2="${cx + 14}" y2="-442" stroke="${TINTE}" stroke-width="5" stroke-linecap="round"/>`;
      return s;
    };
    return auge(-42) + auge(42);
  }

  function brauen(k, ex) {
    const b = (x, [hoch, rot]) => `<rect x="${x - 17}" y="${-484 + hoch}" width="34" height="9" rx="4.5" fill="${k.haar === '#B9B4AC' ? '#8E8880' : TINTE}" transform="rotate(${rot} ${x} ${-480 + hoch})"/>`;
    return b(-42, ex.bl) + b(42, ex.br);
  }

  function mund(k, art, auf) {
    const st = `fill="none" stroke="${TINTE}" stroke-width="5.5" stroke-linecap="round"`;
    if (auf != null) {   // spricht
      const h = f(4 + auf * 16), w = f(13 + auf * 3);
      return `<ellipse cx="0" cy="${-392 + h / 2}" rx="${w}" ry="${h / 2 + 2}" fill="#5B1F24" stroke="${TINTE}" stroke-width="4.5"/>` + (auf > 0.5 ? `<ellipse cx="0" cy="${f(-386 + h * 0.75)}" rx="${f(w * 0.55)}" ry="${f(h * 0.22)}" fill="#E0727A"/>` : '');
    }
    switch (art) {
      case 'laecheln': return `<path d="M -22 -398 Q 0 -378 22 -398" ${st}/>`;
      case 'grinsen':  return `<path d="M -27 -402 Q 0 -360 27 -402 Z" fill="#5B1F24" stroke="${TINTE}" stroke-width="5" stroke-linejoin="round"/><path d="M -20 -399 L 20 -399 L 18 -392 L -18 -392 Z" fill="#FFFFFF"/>`;
      case 'traurig':  return `<path d="M -18 -384 Q 0 -400 18 -384" ${st}/>`;
      case 'o':        return `<ellipse cx="0" cy="-388" rx="11" ry="14" fill="#5B1F24" stroke="${TINTE}" stroke-width="4.5"/>`;
      case 'schief':   return `<path d="M -18 -392 Q 4 -392 20 -400" ${st}/>`;
      case 'flach':    return `<path d="M -16 -392 L 16 -392" ${st}/>`;
      default:         return `<path d="M -15 -394 Q 0 -389 15 -394" ${st}/>`;
    }
  }

  function arm(k, s, [e, h], extra) {
    const d = `M ${s[0]} ${s[1]} Q ${e[0]} ${e[1]} ${h[0]} ${h[1]}`;
    return `<path d="${d}" fill="none" stroke="${TINTE}" stroke-width="${46 + 2 * S}" stroke-linecap="round"/>` +
           `<path d="${d}" fill="none" stroke="${k.pulli}" stroke-width="46" stroke-linecap="round"/>` + (extra || '') +
           `<circle cx="${h[0]}" cy="${h[1]}" r="21" fill="${k.haut}" stroke="${TINTE}" stroke-width="${S}"/>`;
  }

  function ding(art, h, t, k) {
    if (art === 'tasse') {
      const [x, y] = h, dampf = [0, 1, 2].map(i => { const p = (t * 0.6 + i / 3) % 1; return `<path d="M ${x - 8 + i * 9} ${y - 40 - p * 40} q 6 -10 0 -20 q -6 -10 0 -20" fill="none" stroke="#FAFBF7" stroke-width="4" stroke-linecap="round" opacity="${f(0.6 * Math.sin(p * Math.PI))}"/>`; }).join('');
      return `<g>${dampf}<rect x="${x - 4}" y="${y - 38}" width="40" height="46" rx="7" fill="#FF7A6B" stroke="${TINTE}" stroke-width="${S}"/><path d="M ${x + 36} ${y - 28} q 16 0 16 12 q 0 12 -16 12" fill="none" stroke="${TINTE}" stroke-width="${S}"/></g>`;
    }
    if (art === 'handy') {
      const [x, y] = h;
      return `<rect x="${x - 34}" y="${y - 70}" width="62" height="104" rx="10" fill="${TINTE}" stroke="${TINTE}" stroke-width="${S}"/><rect x="${x - 28}" y="${y - 62}" width="50" height="86" rx="6" fill="#9FB6FF"/>`;
    }
    return '';
  }

  // Eine Figur zum Zeitpunkt t. z = Zustand mit bereits aufgelösten Werten (keine Zeitlisten mehr).
  function figur(z, t) {
    const k = Object.assign({}, TYPEN[z.typ] || TYPEN.held, z.farben || {});
    const id = z.id || z.typ, ex = AUSDRUCK[z.ausdruck] || AUSDRUCK.neutral, pose = ARME[z.arme] || ARME.haengen;
    const ph = hash(id) * 6.28, atem = Math.sin(t * 2 * Math.PI / 2.8 + ph);
    const hebe = f(-3.5 * atem), kopfNeig = f(1.4 * Math.sin(t * 2 * Math.PI / 5.3 + ph)), kopfHebe = f(-1.6 * Math.sin(t * 2 * Math.PI / 2.8 + ph + 0.5));
    const blink = blinzelt(id, t), auf = z.spricht ? mundAuf(id, t) : null;
    let r = pose.r;
    if (pose.winkt) { const w = Math.sin(t * 2 * Math.PI * 1.6) * 22; r = [r[0], [f(r[1][0] + w), r[1][1]]]; }

    const hinten = frisur(k, k.frisur, true);
    const sitzt = z.haltung === 'sitzen', tief = sitzt ? 100 : 0;
    const beine = sitzt
      ? [-40, 40].map(x => `<path d="M ${x - 25} -70 L ${x - 24} 72 Q ${x} 80 ${x + 24} 72 L ${x + 25} -70 Z" fill="${k.hose}" stroke="${TINTE}" stroke-width="${S}" stroke-linejoin="round"/>`).join('')
      : [-36, 36].map(x => `<path d="M ${x - 26} -150 L ${x - 24} -30 Q ${x} -22 ${x + 24} -30 L ${x + 26} -150 Z" fill="${k.hose}" stroke="${TINTE}" stroke-width="${S}" stroke-linejoin="round"/>`).join('');
    const knie = sitzt ? [-40, 40].map(x => `<path d="M ${x - 34} -150 Q ${x - 36} -196 ${x} -198 Q ${x + 36} -196 ${x + 34} -150 Q ${x + 30} -128 ${x} -126 Q ${x - 30} -128 ${x - 34} -150 Z" fill="${k.hose}" stroke="${TINTE}" stroke-width="${S}" stroke-linejoin="round"/>`).join('') : '';
    const schuhe = [-1, 1].map(s => `<g transform="translate(${s * 38} 0) scale(${s} 1)"><path d="M -30 -6 Q -34 -36 -2 -38 Q 34 -38 42 -14 Q 44 -2 30 -2 L -24 -2 Q -30 -2 -30 -6 Z" fill="${k.schuh}" stroke="${TINTE}" stroke-width="${S}" stroke-linejoin="round"/><path d="M -28 -12 L 40 -12" stroke="${TINTE}" stroke-width="3" opacity=".3"/></g>`).join('');
    const rumpf = `<path d="M -86 -352 C -104 -348 -114 -330 -114 -300 L -102 -152 Q -102 -138 -88 -138 L 88 -138 Q 102 -138 102 -152 L 114 -300 C 114 -330 104 -348 86 -352 Z" fill="${k.pulli}" stroke="${TINTE}" stroke-width="${S}" stroke-linejoin="round"/>` +
      `<path d="M -101 -168 L 101 -168 L 102 -152 Q 102 -140 88 -140 L -88 -140 Q -102 -140 -102 -152 Z" fill="${k.bund}"/>` +
      `<path d="M -101 -168 L 101 -168" stroke="${TINTE}" stroke-width="3" opacity=".35"/>` +
      `<path d="M -40 -352 Q 0 -318 40 -352 Z" fill="${k.kragen}" stroke="${TINTE}" stroke-width="4" stroke-linejoin="round"/>`;
    const ohren = [-1, 1].map(s => `<circle cx="${s * 106}" cy="-436" r="20" fill="${k.haut}" stroke="${TINTE}" stroke-width="${S}"/>`).join('');
    const kopf = `<rect x="-108" y="-536" width="216" height="192" rx="80" fill="${k.haut}" stroke="${TINTE}" stroke-width="${S}"/>`;
    const wangen = k.wangen ? [-1, 1].map(s => `<ellipse cx="${s * 66}" cy="-404" rx="15" ry="8" fill="#F08F7C" opacity="${k.wangen}"/>`).join('') : '';
    const nase = `<ellipse cx="0" cy="-416" rx="9" ry="6" fill="#A0583A" opacity=".22"/><ellipse cx="-2" cy="-419" rx="3" ry="2" fill="#FFFFFF" opacity=".45"/>`;
    let gesicht = brauen(k, ex) + augen(k, ex, blink, z.blick) + nase + mund(k, ex.mund, auf) + wangen;
    if (k.brille) gesicht += [-42, 42].map(x => `<circle cx="${x}" cy="-440" r="25" fill="#FFFFFF" fill-opacity=".18" stroke="${TINTE}" stroke-width="4.5"/>`).join('') + `<path d="M -17 -442 Q 0 -450 17 -442" fill="none" stroke="${TINTE}" stroke-width="4.5"/>`;
    if (k.sonnenbrille) gesicht += `<path d="M -76 -462 L 76 -462 L 70 -428 Q 42 -416 14 -430 L 0 -444 L -14 -430 Q -42 -416 -70 -428 Z" fill="${TINTE}"/><path d="M -60 -454 L -36 -454" stroke="#FFFFFF" stroke-width="4" stroke-linecap="round" opacity=".7"/>`;
    const muetze = k.cap ? `<path d="M -110 -470 C -114 -540 -60 -574 0 -574 C 60 -574 114 -540 110 -470 Z" fill="${k.cap}" stroke="${TINTE}" stroke-width="${S}" stroke-linejoin="round"/><path d="M -116 -470 L 150 -470 Q 158 -470 156 -462 L 150 -452 L -110 -456 Z" fill="${k.cap}" stroke="${TINTE}" stroke-width="${S}" stroke-linejoin="round"/>` : '';

    const armL = arm(k, [-96, -324], pose.l), armR = arm(k, [96, -324], r, '');
    const dingVorn = pose.ding ? ding(pose.ding, r[1], t, k) : '';
    const oben = `<g transform="translate(0 ${f(hebe + tief)})">` +
      `<g transform="translate(0 -138) scale(1 ${Math.round((1 + 0.012 * atem) * 1000) / 1000}) translate(0 138)">${rumpf}</g>` + knie +
      `<g transform="translate(0 ${kopfHebe}) rotate(${kopfNeig} 0 -345)">${hinten}${ohren}${kopf}${frisur(k, k.frisur, false)}${muetze}${gesicht}</g>` +
      `${armL}${pose.ding === 'tasse' || pose.ding === 'handy' ? armR + dingVorn : dingVorn + armR}</g>`;
    const sk = z.skala || 1, spiegel = z.spiegeln ? -1 : 1;
    const schatten = `<ellipse cx="0" cy="-4" rx="118" ry="16" fill="#000" opacity=".22"/>`;
    const unten = sitzt ? `<g transform="translate(0 102)">${schatten}</g>${beine}<g transform="translate(0 102)">${schuhe}</g>` : schatten + beine + schuhe;
    return `<g transform="translate(${f(z.x)} ${f(z.y)}) scale(${sk * spiegel} ${sk})">${unten}${oben}</g>`;
  }

  window.CARTOON = Object.assign(window.CARTOON || {}, { figur, TYPEN, AUSDRUCK, ARME, TINTE, hash });
})();
