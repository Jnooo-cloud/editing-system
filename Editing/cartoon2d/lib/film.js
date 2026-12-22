// Film: mehrere Szenen hintereinander, mit Überblendung, Untertiteln und Endkarte. Liest plan.json (erzeugt von cartoon.py plan).
// plan = { dauer, fps, szenen: [{ von, bis, dauer, wz, art, ort, figuren, dinge, texte, kamera, untertitel_y, … }], untertitel: [{ von, bis, woerter: [[wort, betont], …] }] }
(function () {
  const C = window.CARTOON, B = C.buehne;
  const UE = 0.45;   // Überblendung zwischen zwei Szenen, Sekunden
  const f = n => Math.round(n * 100) / 100;
  const glatt = x => { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); };

  function ebene(s, t) {
    if (s.art === 'endkarte') {
      const woerter = String(s.text || '').split(/\s+/).filter(Boolean), wz = s.wz || [];
      let offen = false;
      const teile = woerter.map((w, j) => {
        const an = (wz[j] ?? s.von) - s.von <= t + 0.02, auf = w.startsWith('*'), m = w.match(/\*([.,!?:;…]*)$/);
        const em = offen || auf; if (auf) offen = true; if (m) offen = false;
        const kern = w.replace(/\*[.,!?:;…]*$/, '').replace(/\*/g, '');
        return { an, em, kern, nach: m ? m[1] : '', ende: !!m || !em };
      });
      // Zusammenhängende Kasten-Wörter teilen sich einen Kasten: innen eckig, Leerzeichen im Kasten, Satzzeichen dahinter
      const html = teile.map((x, j) => {
        const o = `opacity:${x.an ? 1 : 0}`;
        if (!x.em) return `<span class="w" style="${o}">${B.esc(x.kern)}</span>`;
        const erst = !(teile[j - 1] && teile[j - 1].em && !teile[j - 1].ende), letzt = x.ende;
        const form = `${erst ? '' : 'padding-left:0;margin-left:0;border-top-left-radius:0;border-bottom-left-radius:0;'}${letzt ? '' : 'padding-right:0;margin-right:0;border-top-right-radius:0;border-bottom-right-radius:0;'}`;
        return `<span class="w box" style="${o};${form}">${erst ? '' : '&nbsp;'}${B.esc(x.kern)}</span>${x.nach ? `<span class="w" style="${o}">${B.esc(x.nach)}</span>` : ''}`;
      }).reduce((a, h, j) => a + (j && !(teile[j].em && teile[j - 1].em && !teile[j - 1].ende) ? ' ' : '') + h, '');
      return `<div class="endkarte"><div class="ek-text">${html}</div>${s.unterschrift ? `<div class="ek-sig">${B.esc(s.unterschrift)}</div>` : ''}</div>`;
    }
    return `<div class="lage">${B.welt(s, t)}</div><div class="lage">${B.texte(s, t)}</div>`;
  }

  function untertitel(plan, t, s) {
    if (!s || s.art === 'endkarte' || s.untertitel === false) return '';
    const u = plan.untertitel.find(x => t >= x.von && t < x.bis); if (!u) return '';
    const e = B.feder((t - u.von) / 0.22), sk = f(0.92 + 0.08 * e);
    let html = '', box = [];
    const leeren = () => { if (box.length) html += `<span class="box">${box.join(' ')}</span> `; box = []; };
    for (const [w, em] of u.woerter) {
      if (!em) { leeren(); html += B.esc(w) + ' '; continue; }
      const m = w.match(/^(.*?)([.,!?:;…]+)$/);   // Satzzeichen hinter den Kasten
      if (m) { box.push(B.esc(m[1])); html += `<span class="box">${box.join(' ')}</span>${B.esc(m[2])} `; box = []; } else box.push(B.esc(w));
    }
    leeren();
    return `<div class="t zeile cap" style="top:${s.untertitel_y ?? 1500}px;transform:translateX(-50%) scale(${sk})">${html.trim()}</div>`;
  }

  window.CARTOON_FILM = { ebene, untertitel };

  (async () => {
    try {
      const plan = await (await fetch('plan.json')).json();
      await Promise.all(['700 60px "DM Sans"', '600 60px "DM Sans"', '800 60px "DM Sans"'].map(x => document.fonts.load(x)));
      window.FPS = plan.fps || 30; window.NFRAMES = Math.round(plan.dauer * window.FPS);
      const ea = document.getElementById('a'), eb = document.getElementById('b'), ec = document.getElementById('cap');
      const sz = plan.szenen;
      window.seek = async t => {
        let i = sz.findIndex(s => t >= s.von && t < s.bis); if (i < 0) i = t < sz[0].von ? 0 : sz.length - 1;
        const s = sz[i], vor = sz[i - 1], nach = sz[i + 1];
        let a = s, b = null, mix = 0;
        if (vor && t < s.von + UE / 2) { a = vor; b = s; mix = glatt((t - (s.von - UE / 2)) / UE); }
        else if (nach && t > s.bis - UE / 2) { b = nach; mix = glatt((t - (s.bis - UE / 2)) / UE); }
        ea.innerHTML = ebene(a, t - a.von);
        if (b) { eb.innerHTML = ebene(b, Math.max(0, t - b.von)); eb.style.opacity = f(mix); } else { eb.innerHTML = ''; eb.style.opacity = 0; }
        ec.innerHTML = untertitel(plan, t, mix > 0.5 ? b : a);
      };
      await window.seek(0); window.READY = true;
    } catch (e) { window.__err = String(e && e.stack || e); }
  })();
})();
