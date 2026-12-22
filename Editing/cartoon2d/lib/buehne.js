// Bühne: liest szene.json neben der Seite und zeichnet die Szene zu jedem Zeitpunkt t (Vertrag von engine/motion/render.mjs:
// window.FPS, window.NFRAMES, window.seek(t), window.READY, Fehler in window.__err).
//
// Zeitlisten: Jeder Wert darf eine Liste [[t, wert], …] sein. Zahlen werden weich überblendet, alles andere springt.
(function () {
  const C = window.CARTOON;
  const W = 1080, H = 1920;
  const f = n => Math.round(n * 10) / 10;
  const weich = x => x < .5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2;
  const feder = x => { if (x <= 0) return 0; if (x >= 1) return 1; return 1 + 2.2 * Math.pow(x - 1, 3) + 1.2 * Math.pow(x - 1, 2); };   // schießt einmal kurz drüber

  const istListe = v => Array.isArray(v) && v.length && Array.isArray(v[0]) && typeof v[0][0] === 'number';
  function wert(v, t) {
    if (!istListe(v)) return v;
    let i = 0; while (i + 1 < v.length && v[i + 1][0] <= t) i++;
    const [t0, a] = v[i]; if (t < t0) return a;
    const n = v[i + 1]; if (!n || typeof a !== 'number' || typeof n[1] !== 'number') return a;
    const dauer = n[2] != null ? n[2] : n[0] - t0;   // optional: [t, wert, übergangsdauer] = Übergang endet bei t
    const start = n[0] - dauer; if (t < start) return a;
    return a + (n[1] - a) * weich(Math.min(1, (t - start) / Math.max(1e-6, dauer)));
  }
  const loese = (o, t) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, wert(v, t)]));

  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const betont = s => esc(s).replace(/\*(.+?)\*/g, '<span class="box">$1</span>');

  function welt(sz, t) {
    const ort = (C.orte[sz.ort] || C.orte.studio)(t);
    const zeichne = d => { const z = loese(d, t), fn = C.dinge[z.typ]; if (!fn) return null; return { y: z.tiefe ?? z.y, ebene: z.ebene || (z.typ === 'zahlung' ? 'oben' : z.typ === 'sprechblase' ? 'ueber' : ''), svg: `<g transform="translate(${f(z.x ?? 540)} ${f(z.y ?? 0)}) scale(${z.skala || 1})">${fn(z, t)}</g>` }; };
    const alle = (sz.dinge || []).filter(d => t >= (typeof d.ab === 'number' ? d.ab : 0) && t < (d.bis ?? 1e9)).map(zeichne).filter(Boolean);
    const dinge = alle.filter(d => !d.ebene), ueber = alle.filter(d => d.ebene === 'ueber').map(d => d.svg).join(''), oben = alle.filter(d => d.ebene === 'oben').map(d => d.svg).join('');
    const figuren = (sz.figuren || []).filter(d => t >= (d.ab ?? 0) && t < (d.bis ?? 1e9)).map(d => {
      const z = loese(d, t); if (z.y == null) z.y = ort.boden; return { y: z.tiefe ?? z.y, svg: C.figur(z, t) };
    });
    const ebenen = [...dinge, ...figuren].filter(Boolean).sort((a, b) => a.y - b.y).map(e => e.svg).join('');
    const k = sz.kamera || {}, p = k.push || 0, m = k.mitte || [540, 1150];
    const s = f((1 + p * weich(Math.min(1, Math.max(0, t) / sz.dauer))) * 1000) / 1000;
    const tn = ort.toenung, toenung = tn ? `<defs><linearGradient id="tn-${sz.ort}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${tn[0]}"/><stop offset="1" stop-color="${tn[1]}"/></linearGradient></defs><rect width="${W}" height="${H}" fill="url(#tn-${sz.ort})" opacity="${tn[2]}" style="mix-blend-mode:multiply"/>` : '';
    const vignette = `<defs><radialGradient id="vig" cx=".5" cy=".46" r=".75"><stop offset=".55" stop-color="#0B1418" stop-opacity="0"/><stop offset="1" stop-color="#0B1418" stop-opacity="${sz.vignette ?? .42}"/></radialGradient></defs><rect width="${W}" height="${H}" fill="url(#vig)"/>`;
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">
      <g transform="translate(${m[0]} ${m[1]}) scale(${s}) translate(${-m[0]} ${-m[1]})">${ort.hinten}${ebenen}${ort.vorne}${toenung}<g style="mix-blend-mode:screen">${ort.licht}</g>${ueber}</g>${vignette}${oben}</svg>`;
  }

  // Texte: hook (Block oben), zeile (frei positioniert), endkarte (schwarz, Wort für Wort).
  function texte(sz, t) {
    return (sz.texte || []).filter(x => t >= x.ab && t < (x.bis ?? 1e9)).map(x => {
      const e = feder((t - x.ab) / 0.32), sk = f((0.9 + 0.1 * e) * 1000) / 1000, op = Math.min(1, (t - x.ab) / 0.12);
      const raus = x.bis != null ? Math.min(1, Math.max(0, (x.bis - t) / 0.15)) : 1;
      const y = x.y ?? (x.art === 'hook' ? 300 : 1560);
      return `<div class="t ${x.art || 'zeile'}" style="top:${y}px;opacity:${f(op * raus * 100) / 100};transform:translateX(-50%) scale(${sk})">${(x.zeilen || [x.text]).map(betont).join('<br>')}</div>`;
    }).join('');
  }

  C.buehne = { welt, texte, wert, loese, weich, feder, betont, esc };
  if (window.CARTOON_MODUS === 'film') return;   // film.js übernimmt die Seite

  (async () => {
    try {
      const sz = await (await fetch('szene.json')).json();
      await Promise.all(['700 60px "DM Sans"', '600 60px "DM Sans"'].map(x => document.fonts.load(x)));
      window.FPS = sz.fps || 30; window.NFRAMES = Math.round(sz.dauer * window.FPS);
      const bw = document.getElementById('welt'), bt = document.getElementById('texte');
      window.seek = async t => { bw.innerHTML = welt(sz, t); bt.innerHTML = texte(sz, t); };
      await window.seek(0); window.READY = true;
    } catch (e) { window.__err = String(e && e.stack || e); }
  })();
})();
