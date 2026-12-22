// Orte (Hintergründe) für 2D-Cartoon-Szenen, 1080 x 1920.
// Jeder Ort liefert { hinten, vorne, licht, boden }: hinten = hinter den Figuren, vorne = vor ihnen, licht = Lichtflecken über allem,
// boden = y-Linie, auf der Figuren stehen (Vorschlag für die Szene).
(function () {
  const C = window.CARTOON, T = C.TINTE;
  const f = n => Math.round(n * 10) / 10;
  const glow = (id, farbe, a) => `<radialGradient id="${id}"><stop offset="0" stop-color="${farbe}" stop-opacity="${a}"/><stop offset=".45" stop-color="${farbe}" stop-opacity="${a * .35}"/><stop offset="1" stop-color="${farbe}" stop-opacity="0"/></radialGradient>`;

  const orte = {};

  // Neutraler Grund für Figurenbögen
  orte.studio = (t) => ({
    boden: 1500,
    hinten: `<defs><radialGradient id="st-l" cx=".5" cy=".42" r=".7"><stop offset="0" stop-color="#E4E8DF"/><stop offset="1" stop-color="#C2C8BC"/></radialGradient></defs>
      <rect width="1080" height="1920" fill="url(#st-l)"/>`,
    vorne: '', licht: '',
  });

  // Straße vor dem Haus in der Abenddämmerung
  orte['haus-abend'] = (t) => {
    const ferne = [[-30, 150, 150], [120, 170, 120], [300, 140, 165], [450, 180, 130], [640, 150, 175], [800, 170, 140], [960, 160, 160]]
      .map(([x, w, h], i) => {
        const y = 1300 - h, fenster = (i % 2 ? [[0.25, .45], [0.62, .45]] : [[0.4, .5]]).map(([fx, fy]) => `<rect x="${f(x + w * fx)}" y="${f(y + h * fy)}" width="18" height="22" rx="2" fill="#F4C46B" opacity="${i === 3 ? .4 : .9}"/>`).join('');
        return `<path d="M ${x} ${y} L ${x + w / 2} ${y - 62} L ${x + w} ${y} L ${x + w} 1300 L ${x} 1300 Z" fill="#2B434D"/>${fenster}`;
      }).join('');
    const baum = (x, y, s) => `<g transform="translate(${x} ${y}) scale(${s})"><rect x="-11" y="-120" width="22" height="140" fill="#4A3A30" stroke="${T}" stroke-width="4"/><circle cx="-44" cy="-150" r="62" fill="#4F6E58" stroke="${T}" stroke-width="4"/><circle cx="44" cy="-158" r="58" fill="#4F6E58" stroke="${T}" stroke-width="4"/><circle cx="0" cy="-206" r="70" fill="#587A61" stroke="${T}" stroke-width="4"/><path d="M -20 -240 q 20 -14 40 0" fill="none" stroke="#7FA184" stroke-width="6" stroke-linecap="round" opacity=".8"/></g>`;
    const latten = Array.from({ length: 19 }, (_, i) => `<line x1="-20" y1="${690 + i * 34}" x2="430" y2="${690 + i * 34}" stroke="#B4AC97" stroke-width="3"/>`).join('');
    const strich = Array.from({ length: 7 }, (_, i) => `<rect x="${-40 + i * 180}" y="1694" width="100" height="12" rx="6" fill="#E9E4D6" opacity=".85"/>`).join('');
    const fugen = Array.from({ length: 9 }, (_, i) => `<line x1="${60 + i * 130}" y1="1342" x2="${40 + i * 130}" y2="1456" stroke="#8A8B85" stroke-width="3"/>`).join('');
    const flackern = 0.92 + 0.08 * Math.sin(t * 9.1) * Math.sin(t * 3.7);
    return {
      boden: 1440,
      hinten: `<defs>
        <linearGradient id="ha-h" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#132B34"/><stop offset=".42" stop-color="#34505B"/><stop offset=".62" stop-color="#8C7A74"/><stop offset=".72" stop-color="#E2A579"/></linearGradient>
        ${glow('ha-s', '#FFE0A6', .95)}${glow('ha-l', '#FFD48A', .8)}${glow('ha-f', '#FFC870', .7)}
        <linearGradient id="ha-w" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#D8D0BA"/><stop offset="1" stop-color="#B9B19C"/></linearGradient>
      </defs>
      <rect width="1080" height="1340" fill="url(#ha-h)"/>
      <circle cx="820" cy="1170" r="420" fill="url(#ha-s)"/>
      ${ferne}
      ${baum(600, 1320, .9)}${baum(1010, 1330, 1.05)}
      <rect x="0" y="1296" width="1080" height="50" fill="#5A7660"/>
      <rect x="0" y="1340" width="1080" height="120" fill="#A4A49C"/>${fugen}
      <rect x="0" y="1456" width="1080" height="26" fill="#7C7D78" stroke="${T}" stroke-width="3"/>
      <rect x="0" y="1482" width="1080" height="438" fill="#40454B"/>${strich}
      <g>
        <rect x="-20" y="660" width="450" height="682" fill="url(#ha-w)" stroke="${T}" stroke-width="5"/>${latten}
        <path d="M -50 676 L 205 472 L 460 676 Z" fill="#33333C" stroke="${T}" stroke-width="5" stroke-linejoin="round"/>
        <path d="M 70 640 L 205 532 L 340 640" fill="none" stroke="#4A4A55" stroke-width="10" stroke-linecap="round"/>
        <rect x="36" y="770" width="120" height="146" rx="6" fill="#F6C96F" stroke="${T}" stroke-width="5"/>
        <path d="M 96 770 V 916 M 36 843 H 156" stroke="${T}" stroke-width="5"/>
        <rect x="228" y="1032" width="124" height="310" rx="6" fill="#6E4632" stroke="${T}" stroke-width="5"/>
        <rect x="252" y="1058" width="76" height="70" rx="5" fill="#F6C96F" stroke="${T}" stroke-width="4"/>
        <circle cx="330" cy="1196" r="8" fill="#E2B85C" stroke="${T}" stroke-width="3"/>
        <rect x="270" y="990" width="30" height="30" rx="6" fill="#FFE3A0" stroke="${T}" stroke-width="4"/>
        <rect x="200" y="1340" width="180" height="26" fill="#9A9890" stroke="${T}" stroke-width="4"/>
      </g>
      <g><rect x="946" y="880" width="16" height="590" fill="#2C3238" stroke="${T}" stroke-width="4"/>
        <path d="M 918 892 L 990 892 L 978 864 L 930 864 Z" fill="#2C3238" stroke="${T}" stroke-width="4" stroke-linejoin="round"/>
        <rect x="932" y="892" width="44" height="12" rx="4" fill="#FFE6AE"/></g>`,
      vorne: '',
      toenung: ['#5E7A9E', '#F2B98C', .2],
      licht: `<circle cx="96" cy="843" r="${f(230 * flackern)}" fill="url(#ha-f)"/>
        <circle cx="285" cy="1005" r="170" fill="url(#ha-l)"/>
        <circle cx="954" cy="900" r="${f(300 * flackern)}" fill="url(#ha-l)"/>
        <ellipse cx="954" cy="1460" rx="200" ry="40" fill="#FFD48A" opacity=".18"/>`,
    };
  };

  // ---------- Bausteine für Innenräume ----------
  const lampe = (x, y, id, farbe = '#E8B45A') => `<line x1="${x}" y1="0" x2="${x}" y2="${y - 40}" stroke="${T}" stroke-width="4"/>
    <path d="M ${x - 54} ${y} Q ${x - 50} ${y - 44} ${x} ${y - 48} Q ${x + 50} ${y - 44} ${x + 54} ${y} Z" fill="${farbe}" stroke="${T}" stroke-width="5" stroke-linejoin="round"/>
    <ellipse cx="${x}" cy="${y + 2}" rx="30" ry="8" fill="#FFF0C4"/>`;
  const uhr = (x, y, r, t, std = 6, min = 0) => {
    const zeiger = (w, l, b) => `<line x1="${x}" y1="${y}" x2="${f(x + Math.sin(w) * l)}" y2="${f(y - Math.cos(w) * l)}" stroke="${T}" stroke-width="${b}" stroke-linecap="round"/>`;
    return `<circle cx="${x}" cy="${y}" r="${r}" fill="#F4F1E8" stroke="${T}" stroke-width="5"/>` +
      Array.from({ length: 12 }, (_, i) => { const w = i * Math.PI / 6; return `<circle cx="${f(x + Math.sin(w) * r * .78)}" cy="${f(y - Math.cos(w) * r * .78)}" r="${i % 3 ? 2 : 3.5}" fill="${T}"/>`; }).join('') +
      zeiger((std % 12 + min / 60) * Math.PI / 6, r * .5, 6) + zeiger(min * Math.PI / 30, r * .7, 4) + zeiger(t * Math.PI / 30, r * .72, 2) + `<circle cx="${x}" cy="${y}" r="5" fill="${T}"/>`;
  };
  const dielen = (y0, farbe, linie) => `<rect x="0" y="${y0}" width="1080" height="${1920 - y0}" fill="${farbe}"/>` +
    Array.from({ length: 8 }, (_, i) => `<line x1="0" y1="${y0 + 30 + i * i * 9}" x2="1080" y2="${y0 + 30 + i * i * 9}" stroke="${linie}" stroke-width="3"/>`).join('');
  const sockel = (y, farbe) => `<rect x="0" y="${y - 26}" width="1080" height="26" fill="${farbe}" stroke="${T}" stroke-width="4"/>`;
  const gr = (id, stops) => `<linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1">${stops.map(([o, c]) => `<stop offset="${o}" stop-color="${c}"/>`).join('')}</linearGradient>`;

  // Café: warmes Holz, Regal mit Tassen, rundes Schild, drei Hängelampen. Tresen kommt als Ding „tresen“.
  orte.cafe = (t) => ({
    boden: 1520,
    hinten: `<defs>${gr('cf-w', [[0, '#3B2820'], [.55, '#7A5543'], [1, '#8B634E']])}${glow('cf-l', '#FFCF86', .85)}</defs>
      <rect width="1080" height="1530" fill="url(#cf-w)"/>
      ${Array.from({ length: 12 }, (_, i) => `<line x1="${45 + i * 90}" y1="1080" x2="${45 + i * 90}" y2="1510" stroke="#4E362B" stroke-width="4"/>`).join('')}
      <rect x="0" y="1066" width="1080" height="18" fill="#4E362B" stroke="${T}" stroke-width="4"/>
      <rect x="70" y="760" width="460" height="22" rx="4" fill="#4A3328" stroke="${T}" stroke-width="4"/>
      ${[0, 1, 2, 3, 4, 5].map(i => `<rect x="${92 + i * 72}" y="${712}" width="44" height="48" rx="8" fill="${i % 2 ? '#F4F1E8' : '#E9C9A4'}" stroke="${T}" stroke-width="4"/>`).join('')}
      <rect x="70" y="900" width="460" height="22" rx="4" fill="#4A3328" stroke="${T}" stroke-width="4"/>
      ${[0, 1, 2].map(i => `<rect x="${100 + i * 140}" y="${812}" width="70" height="88" rx="14" fill="#C9D8D0" fill-opacity=".55" stroke="${T}" stroke-width="4"/><rect x="${100 + i * 140}" y="${852}" width="70" height="48" rx="8" fill="#6B4A32" opacity=".8"/>`).join('')}
      <circle cx="790" cy="820" r="118" fill="#24312C" stroke="${T}" stroke-width="6"/>
      <path d="M 740 800 h 84 v 30 q 0 42 -42 42 q -42 0 -42 -42 Z" fill="none" stroke="#F3E3C3" stroke-width="7" stroke-linejoin="round"/>
      <path d="M 824 810 q 26 0 26 18 q 0 18 -28 18" fill="none" stroke="#F3E3C3" stroke-width="7"/>
      ${[0, 1].map(i => `<path d="M ${764 + i * 32} ${776 - (t * 18 + i * 9) % 14} q 10 -14 0 -28" fill="none" stroke="#F3E3C3" stroke-width="5" stroke-linecap="round" opacity=".8"/>`).join('')}
      ${dielen(1530, '#3A2A22', '#2C1F19')}
      ${lampe(220, 560, 'a')}${lampe(540, 500, 'b')}${lampe(860, 560, 'c')}`,
    vorne: '',
    toenung: ['#6A5A8E', '#F5B47E', .14],
    licht: `<circle cx="220" cy="600" r="300" fill="url(#cf-l)"/><circle cx="540" cy="540" r="330" fill="url(#cf-l)"/><circle cx="860" cy="600" r="300" fill="url(#cf-l)"/>`,
  });

  // Küche bei Nacht: dunkelblaue Wand, Fenster mit Mond, Wanduhr auf sechs, Hängelampe. Tisch kommt als Ding „tisch“.
  orte['kueche-nacht'] = (t) => ({
    boden: 1560,
    hinten: `<defs>${gr('kn-w', [[0, '#141D2A'], [1, '#2A3A52']])}${gr('kn-f', [[0, '#1B2A48'], [1, '#3C4F78']])}${glow('kn-l', '#FFD08A', .75)}${glow('kn-m', '#E8F0FF', .6)}</defs>
      <rect width="1080" height="1570" fill="url(#kn-w)"/>
      <rect x="560" y="430" width="360" height="430" rx="8" fill="url(#kn-f)" stroke="#EDE6D6" stroke-width="16"/>
      <circle cx="820" cy="540" r="42" fill="#F4F1E0"/><circle cx="804" cy="528" r="36" fill="#22345A" opacity=".0"/>
      ${[[620, 500], [700, 620], [880, 700], [650, 780], [760, 470]].map(([x, y], i) => `<circle cx="${x}" cy="${y}" r="${2.5 + (i % 2)}" fill="#FFFFFF" opacity="${f(.55 + .4 * Math.sin(t * 2 + i))}"/>`).join('')}
      <path d="M 560 800 L 650 730 L 720 790 L 800 720 L 920 800 L 920 860 L 560 860 Z" fill="#162238"/>
      <line x1="740" y1="430" x2="740" y2="860" stroke="#EDE6D6" stroke-width="10"/><line x1="560" y1="645" x2="920" y2="645" stroke="#EDE6D6" stroke-width="10"/>
      <rect x="540" y="860" width="400" height="26" rx="6" fill="#EDE6D6" stroke="${T}" stroke-width="4"/>
      ${uhr(250, 560, 70, t, 6, 0)}
      <rect x="0" y="1010" width="1080" height="20" fill="#1A2536"/>
      ${dielen(1570, '#1E2633', '#171D28')}
      ${lampe(300, 300, 'k', '#D9A441')}`,
    vorne: '',
    toenung: ['#3E5A8A', '#9E8AB0', .2],
    licht: `<circle cx="300" cy="330" r="330" fill="url(#kn-l)"/><circle cx="820" cy="540" r="150" fill="url(#kn-m)"/>`,
  });

  // Wohnzimmer am Tag: Salbeigrau, großes Fenster mit Hügeln, Regal mit Büchern, Pflanze, Sonnenfleck
  orte['wohnzimmer-tag'] = (t) => ({
    boden: 1560,
    hinten: `<defs>${gr('wz-w', [[0, '#DCE0D3'], [1, '#C5CBBB']])}${gr('wz-h', [[0, '#9ECDEB'], [1, '#D9EEF7']])}${glow('wz-s', '#FFF4D6', .8)}</defs>
      <rect width="1080" height="1570" fill="url(#wz-w)"/>
      <rect x="590" y="400" width="380" height="500" rx="8" fill="url(#wz-h)" stroke="#F7F5EE" stroke-width="18"/>
      <path d="M 590 760 Q 680 690 780 740 Q 870 680 970 730 L 970 900 L 590 900 Z" fill="#8DB07A"/><path d="M 590 820 Q 720 770 860 820 Q 920 800 970 810 L 970 900 L 590 900 Z" fill="#6E9460"/>
      <ellipse cx="${f(690 + (t * 6) % 300)}" cy="490" rx="44" ry="16" fill="#FFFFFF" opacity=".85"/>
      <line x1="780" y1="400" x2="780" y2="900" stroke="#F7F5EE" stroke-width="12"/>
      <rect x="570" y="900" width="420" height="26" rx="6" fill="#F7F5EE" stroke="${T}" stroke-width="4"/>
      ${uhr(240, 520, 66, t, 15, 10)}
      <rect x="60" y="820" width="330" height="20" rx="4" fill="#A27B5C" stroke="${T}" stroke-width="4"/>
      ${[['#1F4FFF', 26, 84], ['#E0703E', 22, 70], ['#5E7A5E', 30, 90], ['#F4F1E8', 20, 64], ['#8C5A7A', 26, 80]].map(([c, w, h], i, a) => { const x = 80 + a.slice(0, i).reduce((s, b) => s + b[1] + 6, 0); return `<rect x="${x}" y="${820 - h}" width="${w}" height="${h}" rx="3" fill="${c}" stroke="${T}" stroke-width="4"/>`; }).join('')}
      ${sockel(1572, '#B7BDAC')}
      ${dielen(1572, '#C9A57E', '#B48F69')}`,
    vorne: '',
    toenung: ['#FFF3DD', '#F2C9A0', .1],
    licht: `<path d="M 600 420 L 960 420 L 760 1700 L 240 1700 Z" fill="#FFF6DE" opacity=".16"/><circle cx="780" cy="640" r="380" fill="url(#wz-s)"/>`,
  });

  // Esstisch bei den Eltern: warme Tapete, gerahmtes Bild, große Lampe über dem Tisch
  orte.esstisch = (t) => ({
    boden: 1600,
    hinten: `<defs>${gr('et-w', [[0, '#4A2F26'], [.6, '#8A5E4A'], [1, '#7A503E']])}${glow('et-l', '#FFC877', .9)}</defs>
      <rect width="1080" height="1610" fill="url(#et-w)"/>
      ${Array.from({ length: 14 }, (_, i) => `<rect x="${i * 80}" y="0" width="34" height="1190" fill="#FFFFFF" opacity=".035"/>`).join('')}
      <rect x="0" y="1190" width="1080" height="420" fill="#5B3B2E"/><rect x="0" y="1180" width="1080" height="20" fill="#3E281F" stroke="${T}" stroke-width="4"/>
      <rect x="380" y="560" width="320" height="230" rx="6" fill="#C9A86A" stroke="${T}" stroke-width="6"/>
      <rect x="402" y="582" width="276" height="186" fill="#E6E0CF"/>
      <path d="M 402 740 L 480 660 L 540 710 L 610 640 L 678 720 L 678 768 L 402 768 Z" fill="#7E9A72"/><circle cx="630" cy="620" r="18" fill="#F2C96A"/>
      <line x1="540" y1="0" x2="540" y2="840" stroke="${T}" stroke-width="4"/>
      <path d="M 450 900 L 480 836 L 600 836 L 630 900 Z" fill="#D9A441" stroke="${T}" stroke-width="5" stroke-linejoin="round"/><ellipse cx="540" cy="902" rx="64" ry="10" fill="#FFF0C4"/>`,
    vorne: '',
    toenung: ['#6E5A8A', '#F0A870', .14],
    licht: `<circle cx="540" cy="930" r="520" fill="url(#et-l)"/>`,
  });

  // Gartenparty bei Nacht: Sternenhimmel, Lichterkette, Holzzaun, Rasen
  orte['party-nacht'] = (t) => {
    const kette = (y0, durch, phase) => Array.from({ length: 17 }, (_, i) => { const x = -20 + i * 70, y = y0 + durch * (1 - Math.pow((x - 540) / 560, 2)); return [x, y, .75 + .25 * Math.sin(t * 3 + i * 1.7 + phase)]; });
    const k1 = kette(600, 90, 0);
    return {
      boden: 1600,
      hinten: `<defs>${gr('pn-h', [[0, '#0B1522'], [1, '#1E3048']])}${glow('pn-b', '#FFD98C', .9)}</defs>
        <rect width="1080" height="1200" fill="url(#pn-h)"/>
        ${Array.from({ length: 26 }, (_, i) => `<circle cx="${(i * 397) % 1080}" cy="${(i * 211) % 560 + 60}" r="${1.5 + (i % 3) * .7}" fill="#FFFFFF" opacity="${f(.35 + .3 * Math.sin(t * 1.5 + i))}"/>`).join('')}
        <path d="M ${k1.map(([x, y]) => `${x} ${f(y - 10)}`).join(' L ')}" fill="none" stroke="#141A20" stroke-width="4"/>
        ${k1.map(([x, y, a]) => `<circle cx="${x}" cy="${f(y + 6)}" r="11" fill="#FFE3A3" opacity="${f(a)}" stroke="${T}" stroke-width="3"/>`).join('')}
        <rect x="0" y="1120" width="1080" height="320" fill="#4E3D31"/>
        ${Array.from({ length: 16 }, (_, i) => `<rect x="${i * 70}" y="1110" width="66" height="330" fill="#5C4838" stroke="${T}" stroke-width="4"/><path d="M ${i * 70} 1110 L ${i * 70 + 33} 1088 L ${i * 70 + 66} 1110" fill="#5C4838" stroke="${T}" stroke-width="4"/>`).join('')}
        <rect x="0" y="1200" width="1080" height="16" fill="#46362B"/><rect x="0" y="1360" width="1080" height="16" fill="#46362B"/>
        <rect x="0" y="1430" width="1080" height="490" fill="#2C4433"/>
        ${Array.from({ length: 30 }, (_, i) => `<path d="M ${(i * 137) % 1080} ${1500 + (i * 53) % 380} l 6 -16 l 6 16" fill="none" stroke="#3B5A43" stroke-width="4"/>`).join('')}`,
      vorne: '',
      toenung: ['#2C3E6A', '#4A6A50', .18],
      licht: k1.map(([x, y, a]) => `<circle cx="${x}" cy="${f(y + 6)}" r="${f(70 * a)}" fill="url(#pn-b)"/>`).join(''),
    };
  };

  // Veranda am Morgen: helles Haus, Stufen, Baum, Vögel. Figur sitzt mit "haltung": "sitzen" auf y 1395.
  orte['veranda-morgen'] = (t) => ({
    boden: 1395,
    hinten: `<defs>${gr('vm-h', [[0, '#8DBCE0'], [.7, '#F4E2C6'], [1, '#F7D9B0']])}${glow('vm-s', '#FFF1C8', .95)}</defs>
      <rect width="1080" height="1500" fill="url(#vm-h)"/>
      <circle cx="930" cy="260" r="360" fill="url(#vm-s)"/>
      ${[0, 1].map(i => { const x = f(760 + ((t * 40 + i * 120) % 500)), y = 360 + i * 60; return `<path d="M ${x - 14} ${y} q 7 -9 14 0 q 7 -9 14 0" fill="none" stroke="${T}" stroke-width="3.5" stroke-linecap="round"/>`; }).join('')}
      <g transform="translate(930 1430)"><rect x="-14" y="-300" width="28" height="320" fill="#5A4636" stroke="${T}" stroke-width="4"/><circle cx="-60" cy="-330" r="90" fill="#7FA36E" stroke="${T}" stroke-width="4"/><circle cx="60" cy="-350" r="86" fill="#7FA36E" stroke="${T}" stroke-width="4"/><circle cx="0" cy="-420" r="100" fill="#8DB07A" stroke="${T}" stroke-width="4"/></g>
      <rect x="0" y="1380" width="1080" height="540" fill="#8DB07A"/>
      <rect x="-20" y="280" width="720" height="1110" fill="#CBD5D8" stroke="${T}" stroke-width="5"/>
      ${Array.from({ length: 32 }, (_, i) => `<line x1="-20" y1="${314 + i * 34}" x2="700" y2="${314 + i * 34}" stroke="#B3BEC2" stroke-width="3"/>`).join('')}
      <rect x="460" y="520" width="170" height="210" rx="6" fill="#F6E7C2" stroke="${T}" stroke-width="5"/><path d="M 545 520 V 730 M 460 625 H 630" stroke="${T}" stroke-width="5"/>
      <rect x="150" y="860" width="190" height="400" rx="6" fill="#2F5B5E" stroke="${T}" stroke-width="5"/><circle cx="318" cy="1070" r="9" fill="#E2B85C" stroke="${T}" stroke-width="3"/>
      <rect x="60" y="1260" width="380" height="44" fill="#A9A59B" stroke="${T}" stroke-width="5"/>
      <rect x="40" y="1304" width="420" height="46" fill="#B6B2A8" stroke="${T}" stroke-width="5"/>
      <rect x="20" y="1350" width="460" height="48" fill="#C2BEB4" stroke="${T}" stroke-width="5"/>
      <path d="M 480 1398 L 1080 1398" stroke="#7FA36E" stroke-width="4"/>`,
    vorne: '',
    toenung: ['#FFF0D6', '#F6D2A6', .1],
    licht: `<path d="M 1080 0 L 1080 700 L 200 1500 L 0 1500 L 0 1200 Z" fill="#FFF3D8" opacity=".1"/>`,
  });

  C.orte = orte;
})();
