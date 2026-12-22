// Prüfung einer Welt-Szene aus ihrer Geometrie, nicht aus dem Bild (02.12.2026). Läuft ohne Rendern: stellt die Szene auf eine Zeit,
// setzt die Kamera wie beim Render und rechnet mit den echten Körpern der Dinge. Gefunden wird, was im Storyboard leicht durchrutscht:
//   text        Beschriftung verdeckt, hinter der Kamera, außerhalb des Bildes oder der Safe Zone, von hinten zu sehen
//   ineinander  zwei Dinge stecken ineinander, obwohl sie nebeneinander stehen sollen
//   boden       ein Ding steckt im Boden oder schwebt
//   kamera      die Kamera fährt durch ein Ding oder unter den Boden (dicht abgetastet, das kostet kein Rendern)
// Aufruf aus welt.html: pruefung(WELT, spec, zeiten) -> Liste {t, art, wer, text}. engine/film.py ordnet sie den Szenen zu.
import * as THREE from './three/three.module.min.js';

const B = 1080, H = 1920, SAFE = { x0: 60, x1: 990, y0: 60, y1: 1860 };   // config/fixed-rules.json -> safe_zone_9x16
const FLACH = new Set(['feld', 'schrift']);   // liegen als Licht auf dem Boden: andere Dinge dürfen darauf stehen
const SCHWEBT_GEWOLLT = new Set(['zahl', 'clips', 'kopf']);   // Zähler steht frei im Raum, Clips und Kopf liegen auf ihrer Bahn
const cm = x => Math.round(x * 100);

function sichtbar(o) { for (let p = o; p; p = p.parent) if (!p.visible) return false; return true; }
const istText = m => m.isMesh && m.geometry?.type === 'PlaneGeometry' && m.material?.transparent && m.material?.map?.userData?.c;   // leuchtende Schrift; Bildschirme (Karten, Clips, Monitor) sind Bilder, keine Beschriftung
const istKoerper = m => m.isMesh && m.geometry?.type !== 'PlaneGeometry' && m.material?.depthWrite !== false;

function beschaeftigt(o, t) {   // ein Ding in Bewegung (rein, raus, fahren, heben …) wird für Boden und Überschneidung nicht bewertet
  if (Math.abs(o.gruppe.scale.x - 1) > .02) return true;
  return o.ev.some(e => e.t <= t + .02 && t - e.t < (e.dauer || 1.6) + .4 && e.was !== 'an' && e.was !== 'farbe' && e.was !== 'text');
}

// Hüllkasten der Körper eines Dings in seinem eigenen Rahmen (Drehung nur um die Hochachse), dazu Ort, Drehung, Größe in der Welt
function huelle(o) {
  o.gruppe.updateMatrixWorld(true); const inv = new THREE.Matrix4().copy(o.gruppe.matrixWorld).invert(), box = new THREE.Box3(), b = new THREE.Box3(), M = new THREE.Matrix4();
  o.gruppe.traverse(m => { if (!istKoerper(m) || !sichtbar(m)) return; if (!m.geometry.boundingBox) m.geometry.computeBoundingBox(); b.copy(m.geometry.boundingBox).applyMatrix4(M.multiplyMatrices(inv, m.matrixWorld)); box.union(b); });
  if (box.isEmpty()) return null;
  const p = new THREE.Vector3().setFromMatrixPosition(o.gruppe.matrixWorld), s = o.gruppe.scale.x, ry = o.gruppe.rotation.y;
  const ecken = [[box.min.x, box.min.z], [box.max.x, box.min.z], [box.max.x, box.max.z], [box.min.x, box.max.z]].map(([x, z]) => [p.x + s * (x * Math.cos(ry) + z * Math.sin(ry)), p.z + s * (-x * Math.sin(ry) + z * Math.cos(ry))]);
  return { box, p, s, ry, ecken, y0: p.y + s * box.min.y, y1: p.y + s * box.max.y };
}

function eindringen(a, b) {   // Trennachsen-Test zweier gedrehter Rechtecke im Grundriss, liefert die kleinste Eindringtiefe in Metern (0 = getrennt)
  let tief = Infinity;
  for (const q of [a.ecken, b.ecken]) for (let i = 0; i < 2; i++) {
    const [x0, z0] = q[i], [x1, z1] = q[i + 1], l = Math.hypot(x1 - x0, z1 - z0) || 1, ax = [(x1 - x0) / l, (z1 - z0) / l];
    const proj = e => e.map(([x, z]) => x * ax[0] + z * ax[1]), pa = proj(a.ecken), pb = proj(b.ecken);
    const ov = Math.min(Math.max(...pa), Math.max(...pb)) - Math.max(Math.min(...pa), Math.min(...pb)); if (ov <= 0) return 0; tief = Math.min(tief, ov);
  }
  const oy = Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0); return oy <= 0 ? 0 : Math.min(tief, oy);
}

function erlaubtZusammen(a, b) {   // was absichtlich ineinander liegt: Clips und Kopf auf ihrer Bahn, beide untereinander auf derselben Bahn
  const bahn = o => o.d.bahn || (o.d.art === 'bahn' ? o.id : null);
  return bahn(a) && bahn(a) === bahn(b);
}

function kameraStellen(kam, K, hoch) {   // genau wie beim Render: Lage, Blick, Bildverschiebung über die Untertitel
  kam.position.copy(K.pos); kam.up.set(0, 1, 0); kam.lookAt(K.ziel); kam.updateMatrixWorld(); kam.updateProjectionMatrix();
  kam.projectionMatrix.elements[9] -= hoch; kam.projectionMatrixInverse.copy(kam.projectionMatrix).invert(); kam.matrixWorldInverse.copy(kam.matrixWorld).invert();
}

function tinte(m) {   // wo auf der Fläche wirklich Schrift steht (aus dem gemalten Canvas, einmal je Bild gemerkt): Flächen sind breiter als ihr Wort
  const tex = m.material.map, c = tex.userData.c; if (tex.userData.tinte && tex.userData.tinteVon === tex.version) return tex.userData.tinte;
  let r = [-.5, .5, -.5, .5];
  try {
    const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let x0 = c.width, x1 = -1, y0 = c.height, y1 = -1;
    for (let y = 0; y < c.height; y += 2) for (let x = 0; x < c.width; x += 2) if (d[(y * c.width + x) * 4 + 3] > 40 && (d[(y * c.width + x) * 4] > 90 || d[(y * c.width + x) * 4 + 1] > 90 || d[(y * c.width + x) * 4 + 2] > 90)) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    if (x1 >= 0) r = [x0 / c.width - .5, (x1 + 2) / c.width - .5, .5 - (y1 + 2) / c.height, .5 - y0 / c.height];
  } catch { /* Canvas nicht lesbar: ganze Fläche */ }
  tex.userData.tinte = r; tex.userData.tinteVon = tex.version; return r;
}

function textName(m, o) { const t = m.userData.text ?? (o.d.text || o.d.titel || ''); return t ? `„${String(t).slice(0, 40)}“` : `die Beschriftung von ${o.id}`; }

export function pruefung(W, spec, zeiten = []) {
  const { dinge, kam, E } = W, funde = [], ray = new THREE.Raycaster(), fps = spec.fps || 24, dauer = spec.dauer || 0;
  const dazu = (t, art, wer, text) => funde.push({ t: Math.round(t * 100) / 100, art, wer, text });
  const einstellung = t => { let e = E[0]; for (const x of E) if (t >= x.von) e = x; return e; };

  for (const t of zeiten) {
    const st = W.stelle(t); if (st.einschub) continue;   // 2D-Einschub füllt das Bild, die Welt ist nicht zu sehen
    kameraStellen(kam, st.K, st.hoch); const e = einstellung(t + .35 / fps), auf = [].concat(e.auf || 'alles');
    const wichtig = o => auf.includes('alles') || auf.includes(o.id) || o.ev.some(v => v.t >= e.von - .01 && v.t <= t + .02);
    const H2 = {}; for (const o of Object.values(dinge)) if (o.gruppe.visible) H2[o.id] = huelle(o);
    const hinder = Object.values(dinge).filter(o => o.gruppe.visible && !FLACH.has(o.d.art)).map(o => { const l = []; o.gruppe.traverse(m => { if (istKoerper(m) && sichtbar(m)) l.push(m); }); return { o, l }; });

    // 1. Beschriftungen
    const kp = kam.position, vor = new THREE.Vector3(); kam.getWorldDirection(vor);
    // Beschriftungen: was die Kamera gerade zeigen soll (auf, Ereignisse dieser Einstellung) wird ganz geprüft. Von allem anderen und vom
    // Markenschriftzug nur, ob es angeschnitten im Bild steht: ein halbes Wort am Rand fällt auf, ein Ding außerhalb des Bildes nicht.
    const texte = [];
    for (const o of Object.values(dinge)) {
      if (!o.gruppe.visible || o.d.art === 'feld' || Math.abs(o.gruppe.scale.x - 1) > .02) continue;
      o.gruppe.traverse(m => { if (istText(m) && sichtbar(m)) texte.push({ m, o, ganz: wichtig(o) }); });
    }
    W.wurzel.children.forEach(m => { if (m.userData.marke && istText(m)) texte.push({ m, o: { id: 'marke', d: {} }, ganz: false }); });
    for (const { m, o, ganz } of texte) {
      m.updateMatrixWorld(true); const g = m.geometry.parameters, [u0, u1, v0, v1] = tinte(m), name = textName(m, o);
      const w = (u1 - u0) * g.width / 2, h = (v1 - v0) * g.height / 2, cx = (u0 + u1) / 2 * g.width, cy = (v0 + v1) / 2 * g.height;
      const lok = []; for (const a of [-.9, 0, .9]) for (const b of [-.9, 0, .9]) lok.push(new THREE.Vector3(cx + a * w, cy + b * h, 0));
      const welt = lok.map(v => v.clone().applyMatrix4(m.matrixWorld)), mitte = welt[4];
      const bild = welt.map(p => { if (p.clone().sub(kp).dot(vor) <= kam.near) return null; const q = p.clone().project(kam); return [(q.x + 1) / 2 * B, (1 - q.y) / 2 * H]; });
      const imBild = bild.map(q => !!q && q[0] >= 0 && q[0] <= B && q[1] >= 0 && q[1] <= H), drin = imBild.filter(Boolean).length;
      const verdeckt = j => { const d = welt[j].clone().sub(kp), l = d.length(); ray.set(kp, d.normalize()); ray.far = l - .02; const ids = hinder.filter(x => x.o !== o && ray.intersectObjects(x.l, false).length).map(x => x.o.id); return ids.length ? ids : null; };
      if (!drin) { if (ganz) dazu(t, 'text', o.id, bild.every(q => !q) ? `${name} liegt hinter der Kamera.` : `${name} liegt außerhalb des Bildes.`); continue; }
      const n = new THREE.Vector3(0, 0, 1).transformDirection(m.matrixWorld);
      if (m.material.side === THREE.FrontSide && n.dot(kp.clone().sub(mitte)) < 0) { if (ganz) dazu(t, 'text', o.id, `${name} zeigt von der Kamera weg und ist nicht zu lesen.`); continue; }
      if (drin < 9) { if (ganz || imBild.filter((x, j) => x && !verdeckt(j)).length >= 3) dazu(t, 'text', o.id, `${name} wird am Bildrand abgeschnitten.`); continue; }   // vom Rest nur, wenn man das halbe Wort auch sieht
      if (!ganz) continue;
      const xs = bild.map(q => q[0]), ys = bild.map(q => q[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
      if (x0 < SAFE.x0 - 2 || x1 > SAFE.x1 + 2 || y0 < SAFE.y0 - 2 || y1 > SAFE.y1 + 2) dazu(t, 'text', o.id, `${name} ragt aus der Safe Zone (x ${Math.round(x0)} bis ${Math.round(x1)}, y ${Math.round(y0)} bis ${Math.round(y1)}).`);
      const wer = new Set(); let zu = 0;
      welt.forEach((_, j) => { const ids = verdeckt(j); if (ids) { zu++; ids.forEach(i => wer.add(i)); } });
      if (zu >= 5) dazu(t, 'text', o.id, `${name} wird von ${[...wer].join(', ')} verdeckt.`);
      else if (zu >= 2) dazu(t, 'text', o.id, `${name} wird zum Teil von ${[...wer].join(', ')} verdeckt.`);
    }
    // 2. Dinge ineinander und 3. Boden
    const ruhig = Object.values(dinge).filter(o => H2[o.id] && !beschaeftigt(o, t));
    for (let i = 0; i < ruhig.length; i++) for (let j = i + 1; j < ruhig.length; j++) {
      const a = ruhig[i], b = ruhig[j]; if (FLACH.has(a.d.art) || FLACH.has(b.d.art) || erlaubtZusammen(a, b)) continue;
      const tief = eindringen(H2[a.id], H2[b.id]); if (tief <= .03) continue;
      const [x, y] = a.d.art === 'podest' ? [b, a] : [a, b];
      dazu(t, 'ineinander', x.id, y.d.art === 'podest' ? `${x.id} steht im Podest ${y.id} statt darauf (${cm(tief)} cm tief).` : `${x.id} und ${y.id} stecken ${cm(tief)} cm ineinander.`);
    }
    for (const o of ruhig) {
      if (FLACH.has(o.d.art) || SCHWEBT_GEWOLLT.has(o.d.art) || (o.d.art === 'schild' && o.d.stiel === false)) continue;
      const y0 = H2[o.id].y0;
      if (y0 < -.02) dazu(t, 'boden', o.id, `${o.id} steckt ${cm(-y0)} cm im Boden.`);
      else if (y0 > .03) dazu(t, 'boden', o.id, `${o.id} schwebt ${cm(y0)} cm über dem Boden.`);
    }
  }

  // 4. Kamera: zwölfmal je Sekunde über den ganzen Film, nur Rechnung, kein Bild
  const schritt = 1 / 12, inv = new THREE.Matrix4();
  for (let t = 0; t <= dauer + 1e-6; t += schritt) {
    const st = W.stelle(t); if (st.einschub) continue; const p = st.K.pos;
    if (p.y < .05) { dazu(t, 'kamera', 'kamera', `Die Kamera ist unter dem Boden.`); continue; }
    for (const o of Object.values(dinge)) {
      if (!o.gruppe.visible || FLACH.has(o.d.art)) continue; const hu = huelle(o); if (!hu) continue;
      const q = p.clone().applyMatrix4(inv.copy(o.gruppe.matrixWorld).invert()), r = .12 / hu.s;
      if (q.x > hu.box.min.x - r && q.x < hu.box.max.x + r && q.y > hu.box.min.y - r && q.y < hu.box.max.y + r && q.z > hu.box.min.z - r && q.z < hu.box.max.z + r) dazu(t, 'kamera', o.id, `Die Kamera fährt durch ${o.id}.`);
    }
  }
  // gleiche Meldung über mehrere Zeiten: einmal, mit erster Zeit und Anzahl
  const zus = new Map(); for (const f of funde) { const k = f.art + '|' + f.wer + '|' + f.text.replace(/\(.*?\)/g, '').replace(/\d+ cm/g, ''); const z = zus.get(k); if (z) { z.bis = f.t; z.mal++; } else zus.set(k, { ...f, bis: f.t, mal: 1 }); }
  return [...zus.values()];
}
