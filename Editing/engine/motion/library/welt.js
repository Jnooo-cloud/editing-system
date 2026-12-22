// Film „als eine Welt“ (24.11.2026): eine feste 3D-Szene im dunklen Studio, pro Satz eine neue Kamera-Lage, Schärfe folgt dem neuesten Element.
// Läuft in der HTML-Engine mit Three.js (MIT, motion/library/three/). Feste Uhr wie überall: window.seek(t) stellt genau den Zustand zur Zeit t.
//
// Bildqualität ohne Raytracer kommt aus dem Mitteln vieler Proben je Bild (Akkumulation). Jede Probe verschiebt
//   die Zeit im offenen Verschluss      -> echte Bewegungsunschärfe (Verschluss 0,35)
//   die Kamera auf der Blendenöffnung   -> echte Schärfentiefe, scharf bleibt nur die Schärfeebene
//   das Hauptlicht auf seiner Fläche    -> weiche Schatten wie von einer Softbox
//   die Spiegel-Ebene des Bodens        -> matte Spiegelung, die mit der Höhe weicher wird
//   das Bild um Bruchteile eines Pixels -> glatte Kanten
// Danach: Glühen nur über sehr hellen Stellen, Farbsaum am Rand, Abdunklung, Körnung mit fester Saat je Bild.
//
// Eingabe: welt.json neben der Seite (schreibt engine/film.py aus film.json), Aufbau siehe docs/21-FILM-ALS-EINE-WELT.md.
// Federwerte, kubisches Ein-und-Aus und Vorlauf folgen der Analyse in Research/reel-animationen_2026-11-24 (Machart, keine Inhalte).
import * as THREE from './three/three.module.min.js';

const kl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, k) => a + (b - a) * k;
const einaus = x => { x = kl(x); return x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
const aus = x => 1 - Math.pow(1 - kl(x), 3);
function feder(t, k = 160, c = 16, m = .8) {
  if (!(t > 0)) return 0;
  const w0 = Math.sqrt(k / m), z = c / (2 * Math.sqrt(k * m));
  if (z < 1) { const wd = w0 * Math.sqrt(1 - z * z); return 1 - Math.exp(-z * w0 * t) * (Math.cos(wd * t) + (z * w0 / wd) * Math.sin(wd * t)); }
  return 1 - Math.exp(-w0 * t) * (1 + w0 * t);
}
const halton = (i, b) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
const hash = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const V3 = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const FARBEN = { blau: '#4b8cff', gruen: '#3ecf8e', orange: '#ff7a45', violett: '#9a7bff', rot: '#ff4d42', gelb: '#ffc94a', weiss: '#eef3ff', gut: '#3ecf8e', schlecht: '#ff4d42' };
const farbe = f => new THREE.Color(FARBEN[f] || f || '#ffffff');
const MONO = '"SF Mono",Menlo,Consolas,"Courier New",monospace', SANS = 'Inter,"Helvetica Neue",Helvetica,Arial,sans-serif';

// Körper mit runden Kanten: jede Kante hat eine Fase und fängt Licht
function rkasten(b, h, t, r = .04, seg = 4) {
  r = Math.min(r, b / 2 - .001, h / 2 - .001, t / 2 - .001); const x = b / 2 - r, y = h / 2 - r, e = Math.max(.002, r * .5), s = new THREE.Shape();
  s.moveTo(-x + e, -y); s.lineTo(x - e, -y); s.quadraticCurveTo(x, -y, x, -y + e); s.lineTo(x, y - e); s.quadraticCurveTo(x, y, x - e, y); s.lineTo(-x + e, y); s.quadraticCurveTo(-x, y, -x, y - e); s.lineTo(-x, -y + e); s.quadraticCurveTo(-x, -y, -x + e, -y);
  const g = new THREE.ExtrudeGeometry(s, { depth: t - 2 * r, bevelEnabled: true, bevelThickness: r, bevelSize: r, bevelSegments: seg, curveSegments: 6 }); g.translate(0, 0, -(t - 2 * r) / 2); return g;
}
function leinwand(b, h, mal) {   // Text und Bildschirm-Inhalte: mit dem 2D-Canvas gemalt, als leuchtende Fläche in der Szene
  const c = document.createElement('canvas'); c.width = b; c.height = h; const x = c.getContext('2d'); mal(x, b, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; t.userData = { c, x, mal }; return t;
}
let BUERSTE = null;
function buerste() {   // feine Striche wie gebürstetes Metall: feste Saat, damit jedes Bild gleich aussieht
  if (BUERSTE) return BUERSTE; let z = 7; const zf = () => { z = (z * 16807) % 2147483647; return z / 2147483647; };
  BUERSTE = leinwand(512, 512, (x, w, h) => { x.fillStyle = '#9a9a9a'; x.fillRect(0, 0, w, h); for (let i = 0; i < 2600; i++) { const y = zf() * h, l = 60 + zf() * 400, x0 = zf() * w - 100, g = Math.floor(90 + zf() * 150); x.strokeStyle = `rgba(${g},${g},${g},${.25 + zf() * .4})`; x.lineWidth = .5 + zf() * 1.2; x.beginPath(); x.moveTo(x0, y); x.lineTo(x0 + l, y); x.stroke(); } });
  BUERSTE.colorSpace = THREE.NoColorSpace; BUERSTE.wrapS = BUERSTE.wrapT = THREE.RepeatWrapping; BUERSTE.repeat.set(1.5, 1.5); return BUERSTE;
}
const metall = (f = 0x9a9da3, rau = .34) => new THREE.MeshPhysicalMaterial({ color: f, metalness: 1, roughness: rau * 1.35, roughnessMap: buerste(), bumpMap: buerste(), bumpScale: .3, anisotropy: .8, envMapIntensity: 2.9 });
const lack = (f = 0x0c0e13) => new THREE.MeshPhysicalMaterial({ color: f, metalness: .1, roughness: .28, clearcoat: 1, clearcoatRoughness: .08, envMapIntensity: 1 });
const leucht = (tex, st = 1) => new THREE.MeshBasicMaterial({ map: tex, color: new THREE.Color(st, st, st), transparent: true, toneMapped: false });
function schatten(o) { o.traverse(m => { if (m.isMesh && !m.userData.ohneSchatten) { m.castShadow = true; m.receiveShadow = true; } }); return o; }

// ---------- Dinge der Welt. Jedes hat: gruppe (Object3D), mitte(), radius, hoehe, zeig(t, ereignisse), fokus(t, ereignis) ----------
class Ding {
  constructor(d) { this.d = d; this.id = d.id; this.gruppe = new THREE.Group(); this.ort = V3((d.ort || [0, 0])[0], 0, (d.ort || [0, 0])[1]); this.gruppe.position.copy(this.ort); this.gruppe.rotation.y = (d.dreh || 0) * Math.PI / 180; this.radius = 1; this.hoehe = 1; this.ev = []; }
  mitte() { return V3(this.ort.x, this.hoehe * .5, this.ort.z); }
  fokus() { return this.mitte(); }
  letzt(was, t) { let r = null; for (const e of this.ev) if (e.was === was && e.t <= t) r = e; return r; }
  // gemeinsam: „rein“ (federt herein), „raus“ (schrumpft in 3 Bildern), „fahren“ (kubisch ein und aus an einen neuen Ort)
  basis(t) {
    const rein = this.ev.find(e => e.was === 'rein'), raus = this.letzt('raus', t); let s = rein ? feder(t - rein.t, 165, 17) : 1;
    if (rein && t < rein.t) s = 0; if (raus) s *= 1 - kl((t - raus.t) * this.fps / 3);
    this.gruppe.visible = s > .002; this.gruppe.scale.setScalar(Math.max(.001, s)); const p = this.ort.clone(); let von = this.ort.clone();
    for (const e of this.ev) if (e.was === 'fahren' && e.t <= t) { const k = einaus((t - e.t) / (e.dauer || 1.2)); p.copy(von).lerp(e.ziel, k); von = e.ziel.clone(); }
    p.y += rein ? (1 - kl(s)) * .25 : 0; this.gruppe.position.copy(p); this.jetzt = p;
  }
  zeig(t) { this.basis(t); }
}
class Kasten extends Ding {   // Gerät aus gebürstetem Metall: eingelassene Front mit leuchtender Anzeige, Deckplatte, Füße
  constructor(d, W) {
    super(d); const b = d.breite || 2.2, h = d.hoehe || 1.15, tf = d.tiefe || 1.5; this.radius = Math.hypot(b, tf) / 2; this.hoehe = h;
    const k = new THREE.Mesh(rkasten(b, h - .08, tf, .07), metall(0xe4e6ea, .2)); k.position.y = h / 2 + .04; this.gruppe.add(k);
    const deck = new THREE.Mesh(rkasten(b * .9, .035, tf * .86, .015), metall(0x6f7278, .42)); deck.position.y = h + .012; this.gruppe.add(deck);
    for (const x of [-1, 1]) for (const z of [-1, 1]) { const f = new THREE.Mesh(new THREE.CylinderGeometry(.07, .08, .08, 16), new THREE.MeshPhysicalMaterial({ color: 0x0c0c0e, roughness: .6 })); f.position.set(x * (b / 2 - .16), .04, z * (tf / 2 - .16)); this.gruppe.add(f); }
    const front = new THREE.Mesh(rkasten(b * .8, h * .44, .03, .012), lack(0x050608)); front.position.set(0, h * .56, tf / 2 + .004); this.gruppe.add(front);
    const tex = leinwand(768, 400, (x, w, hh) => {   // Anzeige: Name, drei Statuspunkte, Balken
      x.clearRect(0, 0, w, hh); x.fillStyle = '#fff'; x.font = `600 84px ${MONO}`; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(String(d.text || '').toLowerCase(), w / 2, hh * .36);
      x.fillStyle = 'rgba(255,255,255,.92)'; x.fillRect(w * .16, hh * .66, w * .68, 7); x.fillStyle = 'rgba(255,255,255,.3)'; x.fillRect(w * .16, hh * .78, w * .68, 3);
      [farbe(d.farbe || 'gut'), new THREE.Color('#fff'), new THREE.Color('#fff')].forEach((c, i) => { x.fillStyle = '#' + c.getHexString(); x.globalAlpha = i ? .35 : 1; x.beginPath(); x.arc(w * .16 + 14 + i * 40, hh * .9, 9, 0, 7); x.fill(); }); x.globalAlpha = 1; });
    const s = new THREE.Mesh(new THREE.PlaneGeometry(b * .62, b * .62 * 400 / 768), leucht(tex, 2.3)); s.position.set(0, h * .56, tf / 2 + .022); s.userData.ohneSchatten = true; this.gruppe.add(s); this.schrift = s;
    const spalt = new THREE.Mesh(new THREE.PlaneGeometry(b * .7, .025), new THREE.MeshBasicMaterial({ color: new THREE.Color(3, 3.4, 4), toneMapped: false })); spalt.position.set(0, h * .16, tf / 2 + .072); spalt.userData.ohneSchatten = true; this.gruppe.add(spalt);
    schatten(this.gruppe);
  }
}
class Podest extends Ding {
  constructor(d) { super(d); const b = d.breite || 1.7, tf = d.tiefe || 1.7, h = d.hoehe || .14; this.radius = Math.hypot(b, tf) / 2; this.hoehe = h; const k = new THREE.Mesh(rkasten(b, h, tf, .035), metall(0x55585e, .42)); k.position.y = h / 2; this.gruppe.add(k); schatten(this.gruppe); }
}
class Schild extends Ding {   // Pille mit Text: „farbe“ springt in 2 Bildern um, „text“ klappt in 3 Bildern zu und federt mit neuem Text heraus
  constructor(d) {
    super(d); const b = this.b = d.breite || 2.1, h = this.h = d.hoch || .5; this.y0 = d.hoehe ?? 1.5; this.radius = b / 2; this.hoehe = this.y0 + h; this.koerper = new THREE.Mesh(rkasten(b, h, .16, h / 2 - .005, 6), new THREE.MeshPhysicalMaterial({ color: 0x0d0f14, roughness: .3, metalness: .2, clearcoat: 1, emissive: 0x000000 }));
    this.innen = new THREE.Group(); this.innen.position.y = this.y0 + h / 2; this.innen.add(this.koerper); this.gruppe.add(this.innen); this.texte = {}; this.fl = new THREE.Mesh(new THREE.PlaneGeometry(b * .9, h * .8), leucht(this.tex(d.text || ''), 2.4)); this.fl.position.z = .085; this.fl.userData.ohneSchatten = true; this.innen.add(this.fl);
    if (d.stiel !== false && this.y0 > .2) { const s = new THREE.Mesh(new THREE.CylinderGeometry(.025, .025, this.y0, 12), metall(0x6d7076, .35)); s.position.y = this.y0 / 2; this.gruppe.add(s); }
    schatten(this.gruppe); this.licht = new THREE.PointLight(0xffffff, 0, 5, 2); this.licht.position.set(0, this.y0 + h / 2, .5); this.gruppe.add(this.licht);
  }
  tex(s) { return this.texte[s] || (this.texte[s] = leinwand(1024, Math.round(1024 * this.h * .8 / (this.b * .9)), (x, w, h) => { x.clearRect(0, 0, w, h); x.fillStyle = '#fff'; let gr = h * .52; x.font = `600 ${gr}px ${this.d.schrift === 'mono' ? MONO : SANS}`; const br = x.measureText(s).width; if (br > w * .94) gr *= w * .94 / br; x.font = `600 ${gr}px ${this.d.schrift === 'mono' ? MONO : SANS}`; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(s, w / 2, h * .52); })); }
  mitte() { return V3(this.ort.x, this.y0 + this.h / 2, this.ort.z); }
  zeig(t) {
    this.basis(t); let txt = this.d.text || '', sx = 1; for (const e of this.ev) if (e.was === 'text' && e.t <= t) { const lt = t - e.t, zu = 3 / this.fps; if (lt < zu) sx = 1 - lt / zu; else { txt = e.text; sx = feder(lt - zu, 170, 15); } if (lt >= zu) txt = e.text; }
    this.fl.material.map = this.tex(txt); this.innen.scale.set(Math.max(.001, sx), 1, 1);
    const c = new THREE.Color(0, 0, 0); let st = 0; for (const e of this.ev) if (e.was === 'farbe' && e.t <= t) { const k = kl((t - e.t) * this.fps / 2); c.lerp(farbe(e.farbe), k); st = lerp(st, 1, k); }
    this.koerper.material.emissive.copy(c).multiplyScalar(.75 * st); this.koerper.material.color.set(0x0d0f14).lerp(c, .5 * st); this.licht.color.copy(c); this.licht.intensity = 5 * st;
  }
}
class Zahl extends Ding {   // Zähler in Festbreitenschrift, steht leuchtend im Raum: „zaehlen“ läuft bis zum Wert
  constructor(d) { super(d); this.b = d.breite || 3; this.y0 = d.hoehe ?? .7; this.radius = this.b / 2; this.hoehe = this.y0 + .5; this.texte = {}; this.fl = new THREE.Mesh(new THREE.PlaneGeometry(this.b, this.b / 5), leucht(this.tex(this.schrift(d.wert ?? 0)), 2.2)); this.fl.position.y = this.y0; this.fl.rotation.x = (d.neigung ?? -18) * Math.PI / 180; this.fl.userData.ohneSchatten = true; this.gruppe.add(this.fl); }
  schrift(v) { return `${this.d.vor || ''}${Math.round(v)}${this.d.nach ? ' ' + this.d.nach : ''}`; }
  tex(s) { return this.texte[s] || (this.texte[s] = leinwand(1000, 200, (x, w, h) => { x.clearRect(0, 0, w, h); x.fillStyle = '#fff'; x.font = `500 96px ${MONO}`; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(s, w / 2, h / 2); })); }
  mitte() { return V3(this.ort.x, this.y0, this.ort.z); }
  zeig(t) { this.basis(t); let v = this.d.wert ?? 0; for (const e of this.ev) if (e.was === 'zaehlen' && e.t <= t) v = lerp(e.von ?? 0, e.bis, aus((t - e.t) / (e.dauer || .9))); this.fl.material.map = this.tex(this.schrift(v)); }
}
class Karten extends Ding {   // Gruppe von Karten (Handy-Format) mit leuchtendem Bildschirm
  constructor(d, W) {
    super(d); const n = this.n = d.anzahl || 12, sp = this.sp = d.spalten || 4, rh = this.rh = Math.ceil(n / sp), kb = this.kb = d.kartenbreite || .6, kh = this.kh = kb * 1.72, lx = this.lx = kb * 1.3, lz = this.lz = kh * 1.16;
    this.radius = Math.hypot(sp * lx, rh * lz) / 2; this.hoehe = .1; const fl = d.farben || ['blau', 'gruen', 'orange', 'violett']; const geo = rkasten(kb, .07, kh, .03), sg = new THREE.PlaneGeometry(kb * .9, kh * .94); this.k = [];
    for (let i = 0; i < n; i++) {
      const r = Math.floor(i / sp), c = i % sp, f = farbe(fl[(d.farben_je === 'spalte' ? c : r) % fl.length]), g = new THREE.Group(), nr = String(i + 1).padStart(2, '0');
      const ttl = (d.titel || [])[i] ?? (d.etikett || '') + nr, zl = (d.zeilen || [])[i];
      const tex = leinwand(360, 620, (x, w, h) => {   // Bildschirm: Verlauf in der Kartenfarbe, Kopfzeile, Abspielzeichen, Titel, zwei Zeilen, Balken
        x.fillStyle = '#04050a'; x.fillRect(0, 0, w, h); const gr = x.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, '#' + f.getHexString()); gr.addColorStop(.72, 'rgba(0,0,0,0)'); x.globalAlpha = .92; x.fillStyle = gr; x.fillRect(0, 0, w, h); x.globalAlpha = 1;
        x.fillStyle = 'rgba(255,255,255,.75)'; x.font = `600 22px ${MONO}`; x.fillText(nr, 28, 48); x.fillRect(w - 92, 34, 64, 6); x.fillStyle = 'rgba(255,255,255,.35)'; x.fillRect(w - 92, 46, 40, 4);
        x.fillStyle = 'rgba(255,255,255,.16)'; x.beginPath(); x.arc(w / 2, h * .36, 58, 0, 7); x.fill(); x.fillStyle = '#fff'; x.beginPath(); x.moveTo(w * .455, h * .31); x.lineTo(w * .585, h * .36); x.lineTo(w * .455, h * .41); x.fill();
        x.font = `700 40px ${SANS}`; let t = String(ttl); while (t.length > 3 && x.measureText(t).width > w - 56) t = t.slice(0, -2) + '…'; x.fillText(t, 28, h * .66);
        x.fillStyle = 'rgba(255,255,255,.55)'; x.font = `500 24px ${SANS}`; if (zl) x.fillText(String(zl).slice(0, 24), 28, h * .73); else { x.fillRect(28, h * .715, w * .5, 8); } x.fillStyle = 'rgba(255,255,255,.28)'; x.fillRect(28, h * .78, w * .34, 8);
        x.fillStyle = 'rgba(255,255,255,.2)'; x.fillRect(28, h - 60, w - 56, 8); x.fillStyle = '#' + f.getHexString(); x.fillRect(28, h - 60, (w - 56) * (.3 + .6 * ((i * 37) % 10) / 10), 8); });
      const body = new THREE.Mesh(geo, lack()); const scr = new THREE.Mesh(sg, new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); scr.rotation.x = -Math.PI / 2; scr.position.y = .0365; scr.userData.ohneSchatten = true; g.add(body, scr); schatten(g); this.gruppe.add(g);
      this.k.push({ g, scr, r, c, ziel: V3((c - (sp - 1) / 2) * lx, .04, (r - (rh - 1) / 2) * lz) });
    }
  }
  mitte() { return V3(this.ort.x, .05, this.ort.z); }
  welt(i) { return this.k[i].ziel.clone().add(this.ort); }
  fokus(t, e) { if (!e) return this.mitte(); let i = 0; this.k.forEach((q, j) => { if (t >= e.t + this.vers(e, j)) i = j; }); if (e.was === 'heben') i = (e.nr || 1) - 1; const p = this.welt(kl(i, 0, this.n - 1)); if (e.was === 'heben') p.y = .7; return p; }
  vers(e, i) { return i * (e.versatz ?? (e.was === 'leuchten' ? 1 : 2)) / this.fps; }
  zeig(t) {
    this.basis(t); const ein = this.ev.find(e => e.was === 'raster' || e.was === 'reihe');
    this.k.forEach((q, i) => {
      let s = 1, da = !ein || t >= ein.t + this.vers(ein, i); const p = q.ziel.clone(); let kipp = 0, gr = 1, hell = this.d.dunkel ? .12 : .55, roll = 0;
      if (ein && ein.was === 'raster') {   // Karten fallen der Reihe nach ins Raster: Feder, im Flug gekippt, setzen sich mit kleinem Nachfedern
        const lt = t - ein.t - this.vers(ein, i); s = feder(lt, 150, 15); const q0 = ein.quelle ? ein.quelle.clone().sub(this.ort) : p.clone().add(V3(0, 2.6, -.6)); p.lerpVectors(q0, q.ziel, s); p.y += Math.max(0, 1 - s) * .5 + Math.abs(1 - s) * .9 * Math.exp(-Math.max(0, lt) * 3); kipp = (1 - kl(s)) * -1.0; gr = lerp(.4, 1, kl(s));
      } else if (ein) { const lt = t - ein.t - this.vers(ein, i); s = feder(lt, 160, 16); kipp = (1 - s) * -1.45; p.y += (1 - kl(s)) * .25; gr = lerp(.7, 1, kl(s)); }   // „reihe“: Karten klappen nacheinander auf
      for (const e of this.ev) {
        if (e.was === 'leuchten' && (!e.nur || e.nur.includes(i + 1))) { const k = kl(feder(t - e.t - this.vers(e, e.nur ? e.nur.indexOf(i + 1) : i), 130, 18), 0, 1.15); hell = lerp(hell, e.staerke ?? 2.4, k); }
        if (e.was === 'dimmen' && (!e.nur || e.nur.includes(i + 1))) hell = lerp(hell, .1, kl((t - e.t) * this.fps / 3));
        if (e.was === 'heben' && (e.nr || 1) - 1 === i) { const k = feder(t - e.t, 150, 14); p.y += .7 * k; kipp += -.5 * k; hell = lerp(hell, 2.8, kl(k)); }
        if (e.was === 'fliegen') { const lt = t - e.t - i * (e.versatz ?? 1) / this.fps, k = einaus(lt / (e.dauer || .5)); if (lt > 0) { const z = e.ziele[i % e.ziele.length].clone().sub(this.ort); const a = p.clone(); p.lerpVectors(a, z, k); p.y += Math.sin(Math.PI * k) * 1.1; gr *= 1 - .92 * k; roll = k * 1.2; if (k >= 1) da = false; } }
      }
      q.g.visible = da; q.g.position.copy(p); q.g.rotation.set(kipp, roll, 0); q.g.scale.setScalar(Math.max(.001, gr)); q.scr.material.color.setRGB(hell, hell, hell);
    });
  }
}
class Feld extends Ding {   // Bodenmarkierung: Umriss mit Eckwinkeln, Maßstrichen und kleiner Beschriftung. Ordnet eine Gruppe, wirft kein Licht
  constructor(d) {
    super(d); const b = d.breite || 4, tf = d.tiefe || 4; this.radius = Math.hypot(b, tf) / 2; this.hoehe = .02; const px = 180;
    const tex = leinwand(Math.round(b * px), Math.round(tf * px), (x, w, h) => { x.clearRect(0, 0, w, h); x.strokeStyle = 'rgba(255,255,255,.9)'; x.lineWidth = 4; x.strokeRect(10, 10, w - 20, h - 20); x.lineWidth = 3;
      for (let i = 1; i < 24; i++) { const p = 10 + (w - 20) * i / 24; x.beginPath(); x.moveTo(p, h - 10); x.lineTo(p, h - (i % 6 ? 24 : 40)); x.stroke(); } x.lineWidth = 9;
      for (const [cx, cy, sx, sy] of [[10, 10, 1, 1], [w - 10, 10, -1, 1], [10, h - 10, 1, -1], [w - 10, h - 10, -1, -1]]) { x.beginPath(); x.moveTo(cx + sx * 70, cy); x.lineTo(cx, cy); x.lineTo(cx, cy + sy * 70); x.stroke(); }
      if (d.text) { x.fillStyle = '#fff'; x.font = `500 34px ${MONO}`; x.fillText(String(d.text).toLowerCase(), 34, 62); } });
    const m = new THREE.Mesh(new THREE.PlaneGeometry(b, tf), new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, toneMapped: false, color: new THREE.Color(.85, .85, .85) })); m.rotation.x = -Math.PI / 2; m.position.y = .005; this.gruppe.add(m);
  }
}
class Schrift extends Ding {   // kleine Beschriftung in Festbreitenschrift, liegt als Licht auf dem Boden
  constructor(d) { super(d); const b = d.breite || 2; this.radius = b / 2; this.hoehe = .02; const tex = leinwand(800, 120, (x, w, h) => { x.clearRect(0, 0, w, h); x.fillStyle = '#fff'; let gr = 64; x.font = `500 ${gr}px ${MONO}`; const br = x.measureText(String(d.text || '')).width; if (br > w * .96) gr *= w * .96 / br; x.font = `500 ${gr}px ${MONO}`; x.textBaseline = 'middle'; x.fillText(String(d.text || '').toLowerCase(), 6, h / 2); });
    const m = new THREE.Mesh(new THREE.PlaneGeometry(b, b * .15), new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, toneMapped: false, color: new THREE.Color(1.3, 1.3, 1.3) })); m.rotation.x = -Math.PI / 2; m.position.y = .007; this.gruppe.add(m); }
}
class Leiste extends Ding {   // schmale Lichtleiste auf dem Boden, in einer Signalfarbe: „an“ schaltet sie ein
  constructor(d) { super(d); const l = this.l = d.laenge || 3; this.radius = l / 2; this.hoehe = .08; const sockel = new THREE.Mesh(rkasten(l, .06, .16, .02), metall(0x3c3e43, .4)); sockel.position.y = .03; this.gruppe.add(sockel);
    this.licht = new THREE.Mesh(rkasten(l - .1, .03, .06, .012), new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false })); this.licht.position.y = .07; this.licht.userData.ohneSchatten = true; this.gruppe.add(this.licht); this.pl = new THREE.PointLight(0xffffff, 0, 4, 2); this.pl.position.y = .3; this.gruppe.add(this.pl); schatten(this.gruppe); }
  zeig(t) { this.basis(t); const e = this.ev.find(e => e.was === 'an'), a = e ? kl(feder(t - e.t, 170, 20), 0, 1.2) : (this.d.aus ? 0 : 1), c = farbe(this.d.farbe || 'weiss'); this.licht.material.color.setRGB(c.r * (.04 + 4.5 * a), c.g * (.04 + 4.5 * a), c.b * (.04 + 4.5 * a)); this.pl.color.copy(c); this.pl.intensity = 3 * a; }
}
// ---------- Motiv „Schnittplatz“: die Zeitleiste als Bahn, Clips als Körper, ein Abspielkopf aus Licht, ein Monitor ----------
class Bahn extends Ding {   // Zeitleiste als Schnitttisch: ein Block mit eingelassenen Spuren obenauf und Zeitmarken auf der Stirnseite. Clips liegen darauf
  constructor(d) {
    super(d); const L = this.L = d.laenge || 8, n = this.n = Math.max(1, d.spuren || 1), sb = this.sb = .62, tf = this.tf = n * sb + .34, y0 = this.y0 = d.hoehe ?? .42; this.radius = L / 2; this.hoehe = y0 + .3;
    const grund = new THREE.Mesh(rkasten(L + .3, y0, tf, .04), metall(0x565960, .3)); grund.position.y = y0 / 2; this.gruppe.add(grund);
    const sockel = new THREE.Mesh(rkasten(L + .1, .05, tf - .14, .015), lack(0x050506)); sockel.position.y = .025; this.gruppe.add(sockel);
    for (let i = 0; i < n; i++) { const sp = new THREE.Mesh(rkasten(L, .02, sb - .1, .008), lack(0x08090c)); sp.position.set(0, y0 + .008, this.spurZ(i)); this.gruppe.add(sp); }
    for (const x of [-1, 1]) { const k = new THREE.Mesh(rkasten(.12, y0 + .14, tf + .08, .035), metall(0xdfe2e7, .2)); k.position.set(x * (L / 2 + .17), (y0 + .14) / 2, 0); this.gruppe.add(k); }
    const tex = leinwand(2048, 128, (x, w, h) => { x.fillStyle = '#06070a'; x.fillRect(0, 0, w, h); x.fillStyle = '#fff'; const sek = Math.max(4, Math.round(L * 2)); for (let i = 0; i <= sek * 4; i++) { const px = 10 + (w - 20) * i / (sek * 4), g = i % 4 === 0; x.globalAlpha = g ? .95 : .5; x.fillRect(px - 1.5, 0, 3, g ? 50 : 26); if (g) { x.font = `500 38px ${MONO}`; x.textAlign = i ? (i === sek * 4 ? 'right' : 'center') : 'left'; x.fillText(`0:${String(i / 4).padStart(2, '0')}`, px, 108); } } });
    const sh = Math.min(y0 * .62, L * 128 / 2048), sk = new THREE.Mesh(new THREE.PlaneGeometry(L, sh), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false, color: new THREE.Color(1.25, 1.25, 1.25) })); sk.position.set(0, y0 - sh / 2 - .05, tf / 2 + .002); sk.userData.ohneSchatten = true; this.gruppe.add(sk);
    if (d.text) { const t2 = leinwand(600, 90, (x, w, h) => { x.clearRect(0, 0, w, h); x.fillStyle = '#fff'; x.font = `500 52px ${MONO}`; x.textBaseline = 'middle'; x.fillText(String(d.text).toLowerCase(), 4, h / 2); }); const m = new THREE.Mesh(new THREE.PlaneGeometry(1.8, .27), new THREE.MeshBasicMaterial({ map: t2, transparent: true, depthWrite: false, toneMapped: false, color: new THREE.Color(1.2, 1.2, 1.2) })); m.rotation.x = -Math.PI / 2; m.position.set(-L / 2 + .9, .006, tf / 2 + .32); this.gruppe.add(m); }
    schatten(this.gruppe);
  }
  spurZ(i) { return (kl(i, 0, this.n - 1) - (this.n - 1) / 2) * this.sb; }
}
class Clips extends Ding {   // Clips auf einer Bahn: Körper in der Länge ihrer Dauer. „legen“ setzt sie nacheinander, „schneiden“ nimmt Pausen heraus und schiebt den Rest zusammen
  constructor(d, W, dinge) {
    super(d); const B = this.B = dinge && dinge[d.bahn]; if (B) { this.ort = B.ort.clone(); this.gruppe.position.copy(this.ort); this.gruppe.rotation.y = B.gruppe.rotation.y; }
    const L = B ? B.L : 8, z = B ? B.spurZ(d.spur || 0) : 0, lu = .05, teile = (d.teile || [1.4, .5, 1.8, .4, 1.2]).map(t => typeof t === 'number' ? { l: t } : { ...t }), sum = teile.reduce((a, t) => a + (+t.l || 1), 0), sk = Math.min(1, (L - .2 - lu * (teile.length - 1)) / sum);
    this.radius = L / 2; this.hoehe = .3; this.k = []; let x = -L / 2 + .1; const fl = d.farben || ['blau', 'violett', 'gruen', 'orange'];
    teile.forEach((t, i) => {
      const l = Math.max(.18, (+t.l || 1) * sk), pause = t.art === 'pause', ton = (t.art || d.art) === 'ton', f = farbe(pause ? '#7a7f8a' : t.farbe || fl[(d.spur || 0) % fl.length]), g = new THREE.Group();
      const kh = pause ? .1 : .26, body = new THREE.Mesh(rkasten(l, kh, .48, .035), lack(pause ? 0x15161a : 0x0b0c10)); const px = Math.max(96, Math.round(l * 300));
      const tex = leinwand(px, 144, (c, w, h) => {   // Oberseite: Filmstreifen mit kleinen Bildern oder Tonspur mit Pegeln, feste Saat je Clip
        c.fillStyle = '#05060a'; c.fillRect(0, 0, w, h); const gr = c.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, '#' + f.getHexString()); gr.addColorStop(1, 'rgba(0,0,0,.15)'); c.globalAlpha = pause ? .25 : .95; c.fillStyle = gr; c.fillRect(0, 0, w, h); c.globalAlpha = 1;
        if (pause) { c.strokeStyle = 'rgba(255,255,255,.35)'; c.lineWidth = 3; c.setLineDash([10, 9]); c.beginPath(); c.moveTo(8, h / 2); c.lineTo(w - 8, h / 2); c.stroke(); }
        else if (ton) { c.fillStyle = 'rgba(255,255,255,.85)'; for (let q = 0; q * 9 + 10 < w - 8; q++) { const a = 8 + 96 * Math.abs(Math.sin(q * 1.7 + i * 5.3) * Math.cos(q * .37 + i)); c.fillRect(10 + q * 9, h / 2 - a / 2, 5, a); } }
        else { for (let q = 0; q * 74 + 10 < w - 40; q++) { c.fillStyle = `rgba(255,255,255,${.16 + .14 * ((q * 7 + i * 3) % 4) / 3})`; c.fillRect(10 + q * 74, 44, 64, 90); c.fillStyle = 'rgba(255,255,255,.3)'; c.beginPath(); c.arc(42 + q * 74, 76, 13, 0, 7); c.fill(); c.fillRect(24 + q * 74, 96, 36, 38); } c.fillStyle = 'rgba(255,255,255,.9)'; c.font = `600 26px ${SANS}`; let s2 = String(t.text || ''); while (s2 && c.measureText(s2).width > w - 20) s2 = s2.slice(0, -1); c.fillText(s2, 10, 31); }
        c.fillStyle = 'rgba(255,255,255,.5)'; c.fillRect(0, 0, 4, h); c.fillRect(w - 4, 0, 4, h); });
      const scr = new THREE.Mesh(new THREE.PlaneGeometry(l * .96, .44), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); scr.rotation.x = -Math.PI / 2; scr.position.y = kh / 2 + .002; scr.userData.ohneSchatten = true; g.add(body, scr); schatten(g); this.gruppe.add(g);
      this.k.push({ g, scr, body, l, pause, x: x + l / 2, z, y: (B ? B.y0 : .07) + .02 + kh / 2 }); x += l + lu;
    });
    this.lu = lu;
  }
  mitte() { return V3(this.ort.x, .15, this.ort.z + (this.k[0] ? this.k[0].z : 0)); }
  weltp(q, x) { const p = V3(x ?? q.x, q.y, q.z).applyAxisAngle(V3(0, 1, 0), this.gruppe.rotation.y); return p.add(this.ort); }
  wegMenge(e) { return this.k.map((q, i) => (e.weg ? e.weg.includes(i + 1) : q.pause)); }
  fokus(t, e) { if (!e) return this.mitte(); let i = 0; if (e.was === 'legen') this.k.forEach((q, j) => { if (t >= e.t + j * (e.versatz ?? 2) / this.fps) i = j; }); else if (e.was === 'schneiden') { const w = this.wegMenge(e); i = Math.max(0, w.indexOf(true)); } else if (e.was === 'heben') i = (e.nr || 1) - 1; return this.weltp(this.k[kl(i, 0, this.k.length - 1)]); }
  zeig(t) {
    this.basis(t); const ein = this.ev.find(e => e.was === 'legen'), sn = this.ev.filter(e => e.was === 'schneiden');
    this.k.forEach((q, i) => {
      let da = true, x = q.x, y = q.y, gr = 1, kipp = 0, hell = this.d.dunkel ? .15 : .7, rot = 0;
      if (ein) { const lt = t - ein.t - i * (ein.versatz ?? 2) / this.fps, s = feder(lt, 155, 15); da = lt > 0; y += Math.max(0, 1 - s) * 1.1; kipp = (1 - kl(s)) * .5; gr = lerp(.6, 1, kl(s)); }
      for (const e of sn) {   // Schnitt: Pausen glühen kurz rot, heben ab und verschwinden; alles rechts davon rückt mit weichem Start und Ende nach
        const w = this.wegMenge(e); let nr = 0, luecke = 0;
        for (let j = 0; j < this.k.length; j++) { if (!w[j]) continue; const t0 = e.t + nr * (e.versatz ?? 3) / this.fps; nr++; if (j === i) { const lt = t - t0; rot = Math.max(rot, kl(lt * this.fps / 2)); const k = kl((lt - 3 / this.fps) * this.fps / 5); y += k * k * .7; gr *= 1 - k; if (k >= 1) da = false; } else if (j < i) luecke += (this.k[j].l + this.lu) * einaus((t - t0 - 4 / this.fps) / (e.dauer || .4)); }
        x -= luecke;
      }
      for (const e of this.ev) {
        if (e.was === 'leuchten') hell = lerp(hell, e.staerke ?? 2.2, kl(feder(t - e.t - i / this.fps, 130, 18), 0, 1.15));
        if (e.was === 'heben' && (e.nr || 1) - 1 === i) { const k = feder(t - e.t, 150, 14); y += .6 * k; hell = lerp(hell, 2.6, kl(k)); }
      }
      q.g.visible = da; q.g.position.set(x, y, q.z); q.g.rotation.set(kipp, 0, 0); q.g.scale.setScalar(Math.max(.001, gr)); q.scr.material.color.setRGB(hell * (1 + 2.5 * rot), hell * (1 - .75 * rot), hell * (1 - .8 * rot));
    });
  }
}
class Kopf extends Ding {   // Abspielkopf: schmale Lichtklinge quer über die Bahn. „spielen“ fährt ihn an eine Stelle der Bahn (0 = Anfang, 1 = Ende)
  constructor(d, W, dinge) {
    super(d); const B = this.B = dinge && dinge[d.bahn]; this.c = farbe(d.farbe || 'orange'); const tf = B ? B.tf + .2 : 1.2, h = d.hoehe || .62, yb = this.yb = B ? B.y0 : 0; this.radius = .6; this.hoehe = h; this.bei = d.bei ?? 0;
    this.klinge = new THREE.Mesh(rkasten(.035, h, tf, .012), new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false })); this.klinge.position.y = yb + h / 2 + .02; this.klinge.userData.ohneSchatten = true; this.gruppe.add(this.klinge);
    const griff = new THREE.Mesh(rkasten(.2, .16, .2, .05), metall(0xd9dce1, .22)); griff.position.set(0, yb + h + .1, tf / 2 - .1); this.gruppe.add(griff); schatten(this.gruppe);
    this.licht = new THREE.PointLight(0xffffff, 0, 4.5, 2); this.licht.position.set(.15, yb + .45, 0); this.gruppe.add(this.licht); this.hoehe = yb + h; if (B) this.gruppe.rotation.y = B.gruppe.rotation.y; this.ort = this.stelle(this.bei);
  }
  stelle(u) { const B = this.B; if (!B) return this.ort.clone(); return V3((kl(u) - .5) * B.L, 0, 0).applyAxisAngle(V3(0, 1, 0), B.gruppe.rotation.y).add(B.ort); }
  mitte() { return (this.jetzt || this.ort).clone().setY(this.hoehe * .5); }
  fokus() { return this.mitte(); }
  zeig(t) { this.basis(t); let u = this.bei; for (const e of this.ev) if (e.was === 'spielen' && e.t <= t) u = lerp(u, e.bis ?? 1, einaus((t - e.t) / (e.dauer || 1.6))); const p = this.stelle(u); p.y = this.gruppe.position.y; this.gruppe.position.copy(p); this.jetzt = p;
    const st = this.gruppe.visible ? 1 : 0; this.klinge.material.color.setRGB(this.c.r * 3.2, this.c.g * 3.2, this.c.b * 3.2); this.licht.color.copy(this.c); this.licht.intensity = 3.5 * st; }
}
class Monitor extends Ding {   // Vorschau-Monitor auf einem Fuß, hoch oder quer: zeigt ein Bild mit Untertitel-Zeile. „an“ schaltet ihn ein, „text“ wechselt die Zeile
  constructor(d) {
    super(d); const quer = d.format === 'quer', b = this.b = d.breite || (quer ? 2.6 : 1.5), h = this.h = quer ? b * 9 / 16 : b * 16 / 9, y0 = this.y0 = d.hoehe ?? .7; this.radius = b / 2 + .2; this.hoehe = y0 + h; this.c = farbe(d.farbe || 'blau'); this.texte = {};
    const rahmen = new THREE.Mesh(rkasten(b + .14, h + .14, .12, .05), metall(0xcfd2d7, .24)); rahmen.position.y = y0 + h / 2; this.gruppe.add(rahmen);
    const glas = new THREE.Mesh(rkasten(b, h, .02, .03), lack(0x040508)); glas.position.set(0, y0 + h / 2, .062); this.gruppe.add(glas);
    this.fl = new THREE.Mesh(new THREE.PlaneGeometry(b * .96, h * .97), new THREE.MeshBasicMaterial({ map: this.tex(d.text || ''), toneMapped: false })); this.fl.position.set(0, y0 + h / 2, .075); this.fl.userData.ohneSchatten = true; this.gruppe.add(this.fl);
    const fuss = new THREE.Mesh(new THREE.CylinderGeometry(.045, .045, y0, 16), metall(0x8a8d93, .3)); fuss.position.set(0, y0 / 2, -.04); const teller = new THREE.Mesh(new THREE.CylinderGeometry(.42, .46, .05, 40), metall(0x5d6066, .34)); teller.position.y = .025; this.gruppe.add(fuss, teller); schatten(this.gruppe);
    this.licht = new THREE.PointLight(0xffffff, 0, 6, 2); this.licht.position.set(0, y0 + h / 2, .9); this.gruppe.add(this.licht);
  }
  tex(s) { const quer = this.d.format === 'quer', c = this.c; return this.texte[s] || (this.texte[s] = leinwand(quer ? 960 : 540, quer ? 540 : 960, (x, w, h) => {
    const g = x.createLinearGradient(0, 0, w * .6, h); g.addColorStop(0, '#' + c.getHexString()); g.addColorStop(.75, '#06070b'); x.fillStyle = '#04050a'; x.fillRect(0, 0, w, h); x.globalAlpha = .85; x.fillStyle = g; x.fillRect(0, 0, w, h); x.globalAlpha = 1;
    x.fillStyle = 'rgba(255,255,255,.14)'; x.beginPath(); x.arc(w / 2, h * .36, w * .17, 0, 7); x.fill(); x.fillRect(w * .26, h * .52, w * .48, h * .3);   // angedeutete Person: Kopf und Schultern
    x.fillStyle = '#fff'; let gr = quer ? 44 : 50; x.font = `700 ${gr}px ${SANS}`; x.textAlign = 'center'; const br = x.measureText(s).width; if (br > w * .86) { gr *= w * .86 / br; x.font = `700 ${gr}px ${SANS}`; } x.fillText(s, w / 2, h * (quer ? .88 : .8));
    x.fillStyle = 'rgba(255,255,255,.3)'; x.fillRect(w * .08, h - 26, w * .84, 6); x.fillStyle = '#fff'; x.fillRect(w * .08, h - 26, w * .84 * .42, 6); x.font = `600 22px ${MONO}`; x.textAlign = 'left'; x.fillStyle = 'rgba(255,255,255,.8)'; x.fillText('● ' + (this.d.etikett || 'vorschau'), w * .08, 44); })); }
  mitte() { return V3(this.ort.x, this.y0 + this.h / 2, this.ort.z); }
  zeig(t) { this.basis(t); const e = this.ev.find(e => e.was === 'an'); let a = e ? kl(feder(t - e.t, 170, 20), 0, 1.2) : (this.d.aus ? 0 : 1), txt = this.d.text || '';
    for (const x of this.ev) if (x.was === 'text' && x.t <= t) { const lt = (t - x.t) * this.fps; if (lt >= 2) txt = x.text; a *= lt < 2 ? 1 - .7 * lt / 2 : lt < 5 ? .3 + .7 * (lt - 2) / 3 : 1; }
    this.fl.material.map = this.tex(txt); const hl = .04 + 1.9 * a; this.fl.material.color.setRGB(hl, hl, hl); this.licht.color.copy(this.c).lerp(new THREE.Color(1, 1, 1), .5); this.licht.intensity = 7 * a; }
}
// ---------- Motiv „Zahlen“: Säulen auf einem Sockel. Motiv „Ablauf“: Stationen an einer Lichtschiene. Motiv „Liste“: Tafel mit Zeilen ----------
function schild(text, b, h, gr = 60, schrift = SANS, st = 2.2, fett = 700) {   // kleine leuchtende Beschriftung als Fläche
  const tex = leinwand(Math.round(256 * b / h), 256, (x, w, hh) => { x.clearRect(0, 0, w, hh); x.fillStyle = '#fff'; let g = gr * 2.56; x.font = `${fett} ${g}px ${schrift}`; const br = x.measureText(text).width; if (br > w * .94) g *= w * .94 / br; x.font = `${fett} ${g}px ${schrift}`; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(text, w / 2, hh / 2); });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(b, h), leucht(tex, st)); m.userData.ohneSchatten = true; m.userData.text = text; return m;   // text: für die Prüfung (welt-pruefung.js)
}
class Saeulen extends Ding {   // Säulen für Zahlen und Vergleiche: „wachsen“ lässt sie nacheinander auf ihre Höhe federn, der Wert zählt mit
  constructor(d) {
    super(d); const W = this.W = (d.werte || [{ wert: 30, text: 'vorher' }, { wert: 70, text: 'nachher' }]).map(w => typeof w === 'number' ? { wert: w } : { ...w }), n = W.length, ab = this.ab = d.abstand || 1.25, max = Math.max(1e-6, ...W.map(w => Math.abs(+w.wert || 0))), H = this.H = d.hoch || 2.3;
    this.radius = Math.max(1.2, n * ab / 2 + .2); this.hoehe = H + .8; const fl = d.farben || ['blau', 'gruen', 'orange', 'violett'];
    const sockel = new THREE.Mesh(rkasten(n * ab + .5, .16, 1.5, .04), metall(0x565960, .3)); sockel.position.y = .08; this.gruppe.add(sockel);
    const kante = new THREE.Mesh(new THREE.PlaneGeometry(n * ab + .3, .02), new THREE.MeshBasicMaterial({ color: new THREE.Color(3, 3.3, 3.8), toneMapped: false })); kante.position.set(0, .08, .752); kante.userData.ohneSchatten = true; this.gruppe.add(kante);
    this.s = W.map((w, i) => { const c = farbe(w.farbe || fl[i % fl.length]), g = new THREE.Group(), h = Math.max(.12, H * Math.abs(+w.wert || 0) / max), x = (i - (n - 1) / 2) * ab;
      const koerper = new THREE.Mesh(rkasten(.78, 1, .78, .05), lack(0x0b0c10)); koerper.position.y = .5; const front = new THREE.Mesh(new THREE.PlaneGeometry(.6, .92), new THREE.MeshBasicMaterial({ map: leinwand(64, 256, (q, ww, hh) => { const gr = q.createLinearGradient(0, 0, 0, hh); gr.addColorStop(0, '#' + c.getHexString()); gr.addColorStop(1, 'rgba(0,0,0,.2)'); q.fillStyle = '#05060a'; q.fillRect(0, 0, ww, hh); q.fillStyle = gr; q.fillRect(0, 0, ww, hh); }), toneMapped: false })); front.position.set(0, .5, .392); front.userData.ohneSchatten = true;
      const deckel = new THREE.Mesh(rkasten(.7, .03, .7, .012), new THREE.MeshBasicMaterial({ color: c.clone().multiplyScalar(2.6), toneMapped: false })); deckel.userData.ohneSchatten = true; g.add(koerper, front); g.position.set(x, .16, 0); this.gruppe.add(g, deckel);
      const name = w.text ? schild(String(w.text), 1.1, .26, 46, SANS, 1.6, 600) : null; if (name) { name.rotation.x = -Math.PI / 2; name.position.set(x, .007, 1.05); this.gruppe.add(name); }
      return { g, deckel, front, h, x, c, w, texte: {}, zahl: null }; });
    this.einheit = d.einheit || ''; schatten(this.gruppe);
  }
  wert(q, v) { const t = `${Math.round(v)}${this.einheit ? ' ' + this.einheit : ''}`; if (!q.texte[t]) { q.texte[t] = schild(t, 1.15, .42, 74, SANS, 2.4, 800); q.texte[t].visible = false; this.gruppe.add(q.texte[t]); } return q.texte[t]; }
  fokus(t, e) { if (!e) return this.mitte(); let i = 0; this.s.forEach((q, j) => { if (t >= e.t + j * (e.versatz ?? 3) / this.fps) i = j; }); if (e.was === 'heben') i = (e.nr || 1) - 1; const q = this.s[kl(i, 0, this.s.length - 1)]; return V3(this.ort.x + q.x, q.h * .7, this.ort.z); }
  zeig(t) { this.basis(t); const e = this.ev.find(e => e.was === 'wachsen');
    this.s.forEach((q, i) => { const k = e ? feder(t - e.t - i * (e.versatz ?? 3) / this.fps, 120, 15) : 1, h = Math.max(.02, q.h * k); let hell = 1; for (const x of this.ev) if (x.was === 'heben') hell = lerp(hell, (x.nr || 1) - 1 === i ? 2.1 : .35, kl(feder(t - x.t, 150, 18)));
      q.g.scale.set(1, h, 1); q.deckel.position.set(q.x, .16 + h + .016, 0); q.deckel.material.color.copy(q.c).multiplyScalar(2.6 * hell); q.front.material.color.setRGB(hell, hell, hell);
      Object.values(q.texte).forEach(m => { m.visible = false; }); const z = this.wert(q, (+q.w.wert || 0) * kl(k)); z.visible = !e || t >= e.t + i * (e.versatz ?? 3) / this.fps; z.position.set(q.x, .16 + h + .36, 0); z.material.color.setRGB(2.4 * Math.max(.5, hell), 2.4 * Math.max(.5, hell), 2.4 * Math.max(.5, hell)); });
  }
}
class Stationen extends Ding {   // Ablauf: Stationen an einer Lichtschiene. „weiter“ schickt die Marke zur nächsten Station, die dann aufleuchtet
  constructor(d) {
    super(d); const S = this.S = (d.schritte || ['Idee', 'Skript', 'Schnitt', 'Fertig']).map(String), n = S.length, ab = this.ab = d.abstand || 1.9, L = (n - 1) * ab; this.radius = L / 2 + .7; this.hoehe = 1.15; this.c = farbe(d.farbe || 'orange');
    const schiene = new THREE.Mesh(rkasten(L + .5, .05, .14, .02), metall(0x45474d, .36)); schiene.position.y = .025; this.gruppe.add(schiene);
    this.linie = new THREE.Mesh(new THREE.PlaneGeometry(1, .035), new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false })); this.linie.rotation.x = -Math.PI / 2; this.linie.position.y = .055; this.linie.userData.ohneSchatten = true; this.gruppe.add(this.linie);
    this.st = S.map((t, i) => { const x = i * ab - L / 2, fuss = new THREE.Mesh(new THREE.CylinderGeometry(.5, .56, .2, 48), metall(0xdfe2e7, .22)); fuss.position.set(x, .1, 0);
      const ring = new THREE.Mesh(new THREE.TorusGeometry(.4, .022, 12, 64), new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false })); ring.rotation.x = Math.PI / 2; ring.position.set(x, .212, 0); ring.userData.ohneSchatten = true;
      const stab = new THREE.Mesh(new THREE.CylinderGeometry(.022, .022, .62, 12), metall(0x8a8d93, .3)); stab.position.set(x, .51, -.3); const platte = new THREE.Mesh(rkasten(1.25, .4, .06, .03), lack(0x08090c)); platte.position.set(x, .98, -.3);
      const txt = schild(t, 1.12, .3, 50, SANS, 2.2, 700); txt.position.set(x, .98, -.265); const nr = schild(String(i + 1).padStart(2, '0'), .5, .2, 60, MONO, 1.6, 500); nr.rotation.x = -Math.PI / 2; nr.position.set(x, .007, .82);
      this.gruppe.add(fuss, ring, stab, platte, txt, nr); return { x, ring, txt }; });
    this.marke = new THREE.Mesh(new THREE.SphereGeometry(.17, 32, 20), new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false })); this.marke.userData.ohneSchatten = true; this.gruppe.add(this.marke);
    this.licht = new THREE.PointLight(0xffffff, 0, 4, 2); this.gruppe.add(this.licht); schatten(this.gruppe);
  }
  stand(t) { let u = this.d.bei ?? 0; for (const e of this.ev) if (e.was === 'weiter' && e.t <= t) u = lerp(u, kl((e.bis ?? Math.floor(u + 1.001) + 1) - 1, 0, this.S.length - 1), einaus((t - e.t) / (e.dauer || .6))); return u; }
  fokus(t) { const u = this.stand(t); return V3(this.ort.x + u * this.ab - (this.S.length - 1) * this.ab / 2, .5, this.ort.z); }
  zeig(t) { this.basis(t); const u = this.stand(t), L = (this.S.length - 1) * this.ab, x = u * this.ab - L / 2, c = this.c;
    this.marke.position.set(x, .42 + .22 * Math.abs(Math.sin(Math.PI * (u % 1))), 0); this.marke.material.color.setRGB(c.r * 4, c.g * 4, c.b * 4); this.licht.position.copy(this.marke.position); this.licht.color.copy(c); this.licht.intensity = 3;
    this.linie.scale.x = Math.max(.001, u * this.ab); this.linie.position.x = -L / 2 + u * this.ab / 2; this.linie.material.color.setRGB(c.r * 3, c.g * 3, c.b * 3);
    this.st.forEach((s, i) => { const a = kl((u - i + .12) / .12); s.ring.material.color.setRGB(lerp(.35, c.r * 3.4, a), lerp(.35, c.g * 3.4, a), lerp(.38, c.b * 3.4, a)); const hl = lerp(.9, 2.6, a); s.txt.material.color.setRGB(hl, hl, hl); }); }
}
class Tafel extends Ding {   // Liste: stehende Tafel, die Zeilen federn nacheinander heraus („zeilen“), „haken“ setzt einen grünen Punkt
  constructor(d) {
    super(d); const Z = this.Z = (d.zeilen || ['Erstens', 'Zweitens', 'Drittens']).map(String), n = Z.length, b = this.b = d.breite || 2.7, zh = this.zh = .46, y0 = this.y0 = d.hoehe ?? .5, kopf = d.text ? .52 : .1, h = this.h = n * zh + kopf + .16; this.radius = b / 2 + .2; this.hoehe = y0 + h;
    const rahmen = new THREE.Mesh(rkasten(b + .16, h + .16, .12, .05), metall(0xcfd2d7, .24)); rahmen.position.y = y0 + h / 2; const glas = new THREE.Mesh(rkasten(b, h, .02, .03), lack(0x05060a)); glas.position.set(0, y0 + h / 2, .062); this.gruppe.add(rahmen, glas);
    for (const x of [-b / 2 + .3, b / 2 - .3]) { const f = new THREE.Mesh(new THREE.CylinderGeometry(.04, .04, y0, 14), metall(0x8a8d93, .3)); f.position.set(x, y0 / 2, -.04); const t = new THREE.Mesh(new THREE.CylinderGeometry(.22, .25, .04, 28), metall(0x5d6066, .34)); t.position.set(x, .02, -.04); this.gruppe.add(f, t); }
    if (d.text) { const k = schild(String(d.text), b * .9, .34, 56, SANS, 2.2, 800); k.position.set(0, y0 + h - .34, .08); this.gruppe.add(k); }
    this.r = Z.map((t, i) => { const g = new THREE.Group(), y = y0 + h - kopf - .08 - (i + .5) * zh, leiste = new THREE.Mesh(rkasten(b * .9, zh * .78, .06, .03), lack(0x10131a)); const txt = schild(t, b * .66, zh * .5, 54, SANS, 1.9, 600); txt.position.set(.16, 0, .036);
      const punkt = new THREE.Mesh(new THREE.CircleGeometry(.085, 28), new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false })); punkt.position.set(-b * .45 + .28, 0, .036); punkt.userData.ohneSchatten = true; g.add(leiste, txt, punkt); g.position.set(0, y, .1); schatten(g); this.gruppe.add(g); return { g, punkt, txt, y }; });
    schatten(this.gruppe);
  }
  mitte() { return V3(this.ort.x, this.y0 + this.h / 2, this.ort.z); }
  fokus(t, e) { if (!e) return this.mitte(); let i = 0; if (e.was === 'haken') i = (e.nr || 1) - 1; else this.r.forEach((q, j) => { if (t >= e.t + j * (e.versatz ?? 3) / this.fps) i = j; }); return V3(this.ort.x, this.r[kl(i, 0, this.r.length - 1)].y, this.ort.z + .2); }
  zeig(t) { this.basis(t); const e = this.ev.find(e => e.was === 'zeilen'), gut = farbe('gut');
    this.r.forEach((q, i) => { const lt = e ? t - e.t - i * (e.versatz ?? 3) / this.fps : 1, s = e ? feder(lt, 160, 16) : 1; q.g.visible = !e || lt > 0; q.g.position.z = .1 + (1 - kl(s)) * .5; q.g.scale.setScalar(Math.max(.001, lerp(.8, 1, kl(s)))); let a = 0; for (const x of this.ev) if (x.was === 'haken' && (!x.nr || x.nr - 1 === i)) a = Math.max(a, kl(feder(t - x.t - (x.nr ? 0 : i * 3 / this.fps), 170, 18), 0, 1.2));
      q.punkt.material.color.setRGB(lerp(.3, gut.r * 3.6, a), lerp(.3, gut.g * 3.6, a), lerp(.32, gut.b * 3.6, a)); const hl = lerp(1.5, 2.3, kl(a)); q.txt.material.color.setRGB(hl, hl, hl); }); }
}
const ARTEN = { saeulen: Saeulen, stationen: Stationen, tafel: Tafel, bahn: Bahn, clips: Clips, kopf: Kopf, monitor: Monitor, feld: Feld, schrift: Schrift, leiste: Leiste, kasten: Kasten, podest: Podest, schild: Schild, zahl: Zahl, karten: Karten };
export const DINGE = Object.keys(ARTEN), EREIGNISSE = ['rein', 'raus', 'fahren', 'an', 'farbe', 'text', 'zaehlen', 'raster', 'reihe', 'leuchten', 'dimmen', 'heben', 'fliegen', 'legen', 'schneiden', 'spielen', 'wachsen', 'weiter', 'zeilen', 'haken'];
// Kamera-Lagen: [Drehung von, bis, Höhe von, bis (Grad), Anteil der Bildbreite von, bis]. Jede Einstellung ist ein einziger Zug, kubisch ein und aus.
// 7. Wert: wie weit das Motiv über die Bildmitte rückt. Flache Blicke brauchen wenig, sonst liegt unten nur leerer Boden.
export const BLICKE = { totale: [-32, -20, 19, 17, 1.0, 1.1, .05], nah: [26, 14, 12, 10, .76, .84, .1], aufsicht: [-14, -3, 56, 52, 1.0, 1.1, .16], seite: [68, 57, 9, 8, 1.0, 1.1, .06], flach: [-18, -6, 5, 4.2, 1.02, 1.12, -.02], schraeg: [38, 27, 30, 27, 1.15, 1.27, .12] };
// ---------- 2D-Einschübe: Strichgrafik auf dunklem Raster, füllt das ganze Bild für die Dauer eines Satzes ----------
// Gebaut aus dünnen Flächen in einer eigenen Szene, damit dieselbe Mittelung greift: Ein drehender Zeiger wird von selbst zum unscharfen Keil.
export const EINSCHUEBE = ['uhr', 'kalender'];
function einschub(e, fps) {
  const sz = new THREE.Scene(); sz.background = new THREE.Color(0x14171d); const kam = new THREE.PerspectiveCamera(20, 1080 / 1920, 100, 20000), g = new THREE.Group(); kam.position.z = 960 / Math.tan(Math.PI / 18); sz.add(g);
  const hell = (st = 1.5, f = '#ffffff') => { const c = farbe(f); return new THREE.MeshBasicMaterial({ color: new THREE.Color(c.r * st, c.g * st, c.b * st), toneMapped: false, transparent: true, side: THREE.DoubleSide }); };
  const strich = (x0, y0, x1, y1, d = 3, m = hell(.5)) => { const l = Math.hypot(x1 - x0, y1 - y0), o = new THREE.Mesh(new THREE.PlaneGeometry(1, d), m), h = new THREE.Group(); o.position.x = .5; h.add(o); h.position.set(x0, y0, 0); h.rotation.z = Math.atan2(y1 - y0, x1 - x0); h.userData.l = l; h.scale.x = l; g.add(h); return h; };
  const text = (t, x, y, gr = 34, st = 1.2) => { const tex = leinwand(900, 90, (c, w, h) => { c.clearRect(0, 0, w, h); c.fillStyle = '#fff'; c.font = `500 60px ${MONO}`; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(String(t).toLowerCase(), w / 2, h / 2); }); const o = new THREE.Mesh(new THREE.PlaneGeometry(gr * 15, gr * 1.5), leucht(tex, st)); o.position.set(x, y, 1); g.add(o); return o; };
  { const tex = leinwand(512, 512, (c, w) => { c.fillStyle = '#191c23'; c.fillRect(0, 0, w, w); c.strokeStyle = 'rgba(255,255,255,.24)'; c.lineWidth = 1; for (let i = 0; i <= 8; i++) { const q = i * w / 8; c.beginPath(); c.moveTo(q, 0); c.lineTo(q, w); c.moveTo(0, q); c.lineTo(w, q); c.stroke(); } c.strokeStyle = 'rgba(255,255,255,.62)'; c.lineWidth = 4; c.strokeRect(0, 0, w, w); });
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(9, 16); tex.anisotropy = 16; const o = new THREE.Mesh(new THREE.PlaneGeometry(2100, 3733), new THREE.MeshBasicMaterial({ map: tex })); o.position.z = -1; g.add(o); }
  const hilf = [strich(-700, -330, 700, 620, 2, hell(.28)), strich(-700, 300, 700, 300, 2, hell(.28)), strich(-240, -1100, -240, 1100, 2, hell(.28)), strich(-700, 760, 700, -420, 2, hell(.22))], T = e.von + 2 / fps, T2 = Math.max(e.t ?? e.von, T + .3), cy = 150; let zeig;   // T: Umrisse zeichnen sich sofort auf, T2: das Stichwort löst Zeiger oder Füllung aus
  for (const [r, a0, n] of [[430, .3, 26], [560, 2.2, 34]]) for (let i = 0; i < n; i += 2) { const o = new THREE.Mesh(new THREE.RingGeometry(r - 1.5, r + 1.5, 6, 1, a0 + i * .05, .05), hell(.34)); o.position.y = cy; g.add(o); }   // gestrichelte Hilfsbögen
  if (e.art === 'uhr') {   // Kreis zeichnet sich in 0,25 s auf, Striche einzeln versetzt, der Zeiger dreht eine Runde mit weichem Start und Ende
    const r = 300, ring = new THREE.Mesh(new THREE.RingGeometry(r - 4, r + 4, 160, 1, Math.PI / 2, -Math.PI * 2), hell(1.7)); ring.position.y = cy; g.add(ring); const ticks = [];
    for (let i = 0; i < 12; i++) { const a = Math.PI / 2 - i * Math.PI / 6, l = i % 3 ? 26 : 48; ticks.push(strich(Math.cos(a) * (r - 20 - l), cy + Math.sin(a) * (r - 20 - l), Math.cos(a) * (r - 20), cy + Math.sin(a) * (r - 20), i % 3 ? 3 : 5, hell(1.4))); }
    const zeiger = strich(0, cy, 0, cy + r * .78, 9, hell(2.2)), kurz = strich(0, cy, r * .42, cy + r * .2, 9, hell(1.6)), nabe = new THREE.Mesh(new THREE.CircleGeometry(14, 32), hell(2)); nabe.position.set(0, cy, 2); g.add(nabe); const tx = e.text ? text(e.text, 0, cy - r - 110) : null;
    zeig = t => { const lt = t - T; ring.geometry.setDrawRange(0, 6 * Math.round(160 * kl(lt / .25))); ticks.forEach((h, i) => { h.scale.x = Math.max(.001, h.userData.l * feder(lt - .12 - i / fps, 170, 18)); });
      const an = kl((lt - .2) * fps / 2); zeiger.visible = kurz.visible = nabe.visible = an > 0; zeiger.rotation.z = Math.PI / 2 - Math.PI * 2 * einaus((t - T2) / (e.dauer || .9)) * (e.runden || 1); if (tx) tx.material.opacity = kl((lt - .3) * 5); };
  } else {   // Kalender: Umrisse zeichnen sich in 0,25 s auf, die Felder füllen sich von innen, eines pro Bild
    const sp = e.spalten || 7, rh = e.reihen || 4, b = 118, lu = 16, x0 = -(sp * (b + lu) - lu) / 2, y0 = cy + (rh * (b + lu) - lu) / 2, zel = [], voll = Math.min(sp * rh, e.gefuellt ?? sp * rh), fm = hell(1.5, e.farbe || 'gut');
    for (let r = 0; r < rh; r++) for (let c = 0; c < sp; c++) { const x = x0 + c * (b + lu), y = y0 - r * (b + lu), m = hell(.9); const k = [strich(x, y, x + b, y, 3, m), strich(x + b, y, x + b, y - b, 3, m), strich(x + b, y - b, x, y - b, 3, m), strich(x, y - b, x, y, 3, m)], f = new THREE.Mesh(new THREE.PlaneGeometry(b - 14, b - 14), fm); f.position.set(x + b / 2, y - b / 2, .5); g.add(f); zel.push({ k, f, i: r * sp + c }); }
    const tx = e.text ? text(e.text, 0, y0 - rh * (b + lu) - 70) : null, kopf = strich(x0, y0 + 34, x0 + sp * (b + lu) - lu, y0 + 34, 4, hell(1.3));
    zeig = t => { const lt = t - T; kopf.scale.x = Math.max(.001, kopf.userData.l * einaus(lt / .3)); zel.forEach(z => { const a = kl((lt - z.i * .004) / .25); z.k.forEach((h, j) => { h.scale.x = Math.max(.001, h.userData.l * kl(a * 4 - j)); }); const s = z.i < voll ? feder(t - T2 - z.i / fps, 170, 16) : 0; z.f.visible = s > .01; z.f.scale.setScalar(Math.max(.001, s)); }); if (tx) tx.material.opacity = kl((lt - .3) * 5); };
  }
  return { von: e.von, bis: e.bis, sz, kam, zeig: t => { const k = einaus((t - e.von) / Math.max(.3, e.bis - e.von)); hilf.forEach((h, i) => { h.scale.x = Math.max(.001, h.userData.l * einaus((t - e.von - i * 2 / fps) / .5)); }); g.scale.setScalar(1.0 + .06 * k); g.rotation.set(-.2 + .05 * k, .1 - .14 * k, (k - .5) * .035); g.position.set((.5 - k) * 24, (k - .5) * 16 + 30, 0); zeig(t); } };
}
export const QUALITAET = { entwurf: 8, normal: 32, fein: 96 };

const VOLL = `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }`;
function pass(frag, uniforms, extra = {}) { const m = new THREE.ShaderMaterial({ vertexShader: VOLL, fragmentShader: frag, uniforms, depthTest: false, depthWrite: false, ...extra }); const s = new THREE.Scene(); s.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), m)); return { s, m, u: uniforms }; }

export async function welt(canvas, spec) {
  const B = spec.breite || 1080, H = spec.hoehe || 1920, fps = spec.fps || 24, dpr = window.devicePixelRatio || 1, PR = Math.max(1, Math.round(spec.proben || QUALITAET[spec.qualitaet] || 24)), VS = spec.verschluss ?? .35;
  const L = { abdunklung: .5, gluehen: .8, koernung: .5, streifen: .5, ...(spec.look && typeof spec.look === 'object' ? spec.look : {}) }, Wd = spec.welt || {};
  const R = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' }); R.setPixelRatio(dpr); R.setSize(B, H, false); R.shadowMap.enabled = true; R.shadowMap.type = THREE.PCFShadowMap; R.toneMapping = THREE.NoToneMapping; R.autoClear = false;
  const pw = Math.round(B * dpr), ph = Math.round(H * dpr), ft = { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false };
  const rtP = new THREE.WebGLRenderTarget(pw, ph, { ...ft, depthBuffer: true }), rtS = new THREE.WebGLRenderTarget(pw, ph, { ...ft, depthBuffer: true }), rtA = new THREE.WebGLRenderTarget(pw, ph, { ...ft, type: THREE.FloatType });
  const bl = [2, 4, 8, 16, 32].map(f => [new THREE.WebGLRenderTarget(Math.ceil(pw / f), Math.ceil(ph / f), ft), new THREE.WebGLRenderTarget(Math.ceil(pw / f), Math.ceil(ph / f), ft)]);

  // Umgebung für Spiegelungen: schwarzer Raum mit Softbox oben hinten, zwei schmalen Lichtstreifen links und rechts, schwachem Aufheller
  const us = new THREE.Scene(); us.background = new THREE.Color(0); const flaeche = (b, h, st, p, zu) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(b, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(st, st, st * 1.04), side: THREE.DoubleSide })); m.position.copy(p); m.lookAt(zu || V3()); us.add(m); };
  flaeche(9, 5, 3.2, V3(0, 9, -6)); flaeche(.6, 10, 16, V3(-9, 3, 1)); flaeche(.6, 10, 16, V3(9, 3, -1)); flaeche(.5, 8, 10, V3(-5, 4, 8)); flaeche(.5, 8, 10, V3(6, 4, 7)); flaeche(10, 5, 1.2, V3(0, 3, 10)); flaeche(6, 1.2, 5, V3(2, 8, 5));
  { const hz = leinwand(8, 256, (x, w, h) => { const g = x.createLinearGradient(0, 0, 0, h); g.addColorStop(0, '#000'); g.addColorStop(.3, '#2a2b2f'); g.addColorStop(.42, '#8d9097'); g.addColorStop(.5, '#dfe2e8'); g.addColorStop(.555, '#4a4c52'); g.addColorStop(.7, '#141416'); g.addColorStop(1, '#050505'); x.fillStyle = g; x.fillRect(0, 0, w, h); });
    us.add(new THREE.Mesh(new THREE.CylinderGeometry(30, 30, 40, 48, 1, true), new THREE.MeshBasicMaterial({ map: hz, side: THREE.BackSide }))); }
  const pm = new THREE.PMREMGenerator(R), env = pm.fromScene(us, .03).texture;

  const szene = new THREE.Scene(); szene.background = new THREE.Color(0); szene.environment = env; szene.environmentIntensity = Wd.umgebung ?? 1.1;
  const wurzel = new THREE.Group(); wurzel.matrixAutoUpdate = false; szene.add(wurzel);
  // Boden: dunkel, matt, feines Raster. Der Lichtkegel kommt vom Hauptlicht, die Spiegelung aus einem zweiten Durchgang.
  const raster = leinwand(1024, 1024, (x, w) => { x.fillStyle = '#6c6d71'; x.fillRect(0, 0, w, w); x.strokeStyle = 'rgba(255,255,255,.6)'; x.lineWidth = 2.5; for (let i = 0; i <= 8; i++) { const p = i * w / 8; x.beginPath(); x.moveTo(p, 0); x.lineTo(p, w); x.moveTo(0, p); x.lineTo(w, p); x.stroke(); } x.strokeStyle = 'rgba(255,255,255,.95)'; x.lineWidth = 20; x.strokeStyle = '#fff'; x.strokeRect(0, 0, w, w); x.setLineDash([18, 22]); x.lineWidth = 3; x.strokeStyle = 'rgba(255,255,255,.7)'; x.beginPath(); x.moveTo(0, w); x.lineTo(w, 0); x.stroke(); x.setLineDash([]); });
  raster.wrapS = raster.wrapT = THREE.RepeatWrapping; raster.repeat.set(27, 27); raster.anisotropy = 16;
  const boden = new THREE.Mesh(new THREE.PlaneGeometry(80, 80), new THREE.MeshStandardMaterial({ color: 0x525257, map: Wd.raster === false ? null : raster, roughness: .66, metalness: 0, envMapIntensity: .05 })); boden.rotation.x = -Math.PI / 2; boden.receiveShadow = true; wurzel.add(boden);
  const spiegel = new THREE.Mesh(new THREE.PlaneGeometry(80, 80), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { tS: { value: rtS.texture }, res: { value: new THREE.Vector2(pw, ph) }, st: { value: Wd.spiegelung ?? .22 } },
    vertexShader: `varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `uniform sampler2D tS; uniform vec2 res; uniform float st; varying vec3 vW; void main(){ vec3 v = normalize(cameraPosition - vW); float f = .06 + .6 * pow(1. - clamp(v.y, 0., 1.), 3.); gl_FragColor = vec4(texture2D(tS, gl_FragCoord.xy / res).rgb * st * f * 2.2, 1.); }` })); spiegel.rotation.x = -Math.PI / 2; spiegel.position.y = .003; wurzel.add(spiegel);
  if (Wd.marke) {   // Schriftzug als Licht auf dem Boden
    const tex = leinwand(1600, 320, (x, w, h) => { x.clearRect(0, 0, w, h); x.fillStyle = '#fff'; let gr = 210; x.font = `800 ${gr}px ${SANS}`; const br = x.measureText(Wd.marke).width; if (br > w * .94) gr *= w * .94 / br; x.font = `800 ${gr}px ${SANS}`; x.textAlign = 'center'; x.textBaseline = 'middle'; x.shadowColor = '#fff'; x.shadowBlur = 26; x.fillText(Wd.marke, w / 2, h / 2); });
    const mb = Wd.marke_breite || 5, m = new THREE.Mesh(new THREE.PlaneGeometry(mb, mb / 5), new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, toneMapped: false, color: new THREE.Color(1.5, 1.5, 1.5) })); m.userData.marke = true; m.userData.text = Wd.marke; m.rotation.x = -Math.PI / 2; m.rotation.z = (Wd.marke_dreh || 0) * Math.PI / 180; const o = Wd.marke_ort || [0, 3.4]; m.position.set(o[0], .006, o[1]); wurzel.add(m);
  }
  // Licht wie im Fotostudio: Softbox von oben hinten (wirft die Schatten), zwei Streifen für Kanten, schwacher Aufheller
  const lo = Wd.licht_ort || [1.5, 11, -5.5], haupt = new THREE.SpotLight(0xffffff, Wd.licht ?? 1250, 40, .44, 1, 2); haupt.position.set(...lo); haupt.target.position.set(0, 0, .5); haupt.castShadow = true; haupt.shadow.mapSize.set(2048, 2048); haupt.shadow.bias = -.0004; haupt.shadow.normalBias = .02; haupt.shadow.camera.near = 3; haupt.shadow.camera.far = 30; wurzel.add(haupt, haupt.target);
  for (const [x, z, st] of [[-10, 2, 260], [10, -1, 260]]) { const s = new THREE.SpotLight(0xdfe8ff, st, 40, .2, 1, 2); s.position.set(x, 1.4, z); s.target.position.set(0, 1.6, 0); wurzel.add(s, s.target); }
  { const v = new THREE.SpotLight(0xeef2ff, Wd.vorderlicht ?? 420, 50, .5, 1, 2); v.position.set(-7, 7, 12); v.target.position.set(0, .6, 0); wurzel.add(v, v.target); }   // Vorderlicht: die Seiten zur Kamera liegen nicht im Schwarzen
  { const st = new THREE.SpotLight(0xfff4e6, Wd.streiflicht ?? 1500, 60, .62, 1, 2); st.position.set(11, 4.2, -12); st.target.position.set(-1, 0, 2.5); wurzel.add(st, st.target); }   // Streiflicht: flach von hinten rechts, legt einen hellen Schein quer über den Boden und Lichtkanten auf die Körper
  wurzel.add(new THREE.HemisphereLight(0x8090b0, 0x000000, .05));

  const dinge = {}; for (const d of Wd.dinge || []) { const K = ARTEN[d.art]; if (!K) { console.warn('Welt: unbekanntes Ding ' + d.art); continue; } const o = new K(d, Wd, dinge); o.fps = fps; dinge[d.id] = o; wurzel.add(o.gruppe); }
  const ortVon = z => Array.isArray(z) ? V3(z[0], z[2] ?? 0, z[1]) : dinge[z] ? dinge[z].mitte() : null;
  // Ereignisse: jedes gehört einem Ding und beginnt zu seiner Zeit t (engine/film.py setzt sie 1 bis 2 Bilder vor das Stichwort)
  const schluessel = [];
  for (const e of spec.ereignisse || []) { const o = dinge[e.wer]; if (!o) continue; const ev = { ...e }; if (e.nach) ev.ziel = ortVon(e.nach) || o.ort.clone(); if (ev.ziel && e.was === 'fahren') ev.ziel.y = 0; if (e.von_ding) ev.quelle = ortVon(e.von_ding); if (e.zu) ev.ziele = [].concat(e.zu).map(ortVon).filter(Boolean); if (e.was === 'fliegen' && !(ev.ziele || []).length) continue; o.ev.push(ev); schluessel.push({ t: e.t, o, ev }); }
  Object.values(dinge).forEach(o => o.ev.sort((a, b) => a.t - b.t)); schluessel.sort((a, b) => a.t - b.t);
  const alles = () => { const box = new THREE.Box3(); Object.values(dinge).forEach(o => { const m = o.mitte(); const r = o.radius * .7; box.expandByPoint(V3(m.x - r, 0, m.z - r)); box.expandByPoint(V3(m.x + r, o.hoehe, m.z + r)); }); const c = box.getCenter(V3()), g = box.getSize(V3()); return { mitte: V3(c.x, g.y * .3, c.z), radius: Math.max(1, Math.max(g.x, g.z) / 2) }; };
  const GES = alles();
  const kam = new THREE.PerspectiveCamera(Wd.bildwinkel || 33, B / H, .1, 200), hf = Math.atan(Math.tan(kam.fov * Math.PI / 360) * B / H);
  const E = (spec.einstellungen || [{ von: 0, bis: 1e9, blick: 'totale' }]).map(e => {
    const ziele = [].concat(e.auf || 'alles').map(a => dinge[a]).filter(Boolean); let z = GES;
    if (ziele.length === 1) z = { mitte: ziele[0].mitte(), radius: Math.max(.8, ziele[0].radius, ziele[0].hoehe * .44) };   // hohe Dinge (Monitor) brauchen Abstand nach ihrer Höhe, sonst füllen sie das Bild bis in die Untertitel
    else if (ziele.length > 1) { const box = new THREE.Box3(); ziele.forEach(o => { const m = o.mitte(); const r = o.radius * .7; box.expandByPoint(V3(m.x - r, m.y, m.z - r)); box.expandByPoint(V3(m.x + r, m.y, m.z + r)); }); const c = box.getCenter(V3()), g = box.getSize(V3()); z = { mitte: c, radius: Math.max(g.x, g.z) / 2 }; }
    return { ...e, z, zh: (ziele.length ? ziele : Object.values(dinge)).map(o => o.hoehe), b: Array.isArray(e.blick) ? e.blick : BLICKE[e.blick] || BLICKE.totale };
  });
  // tw = Zeit, nach der die Einstellung gewählt wird. Beim Rendern ist das für alle Proben eines Bildes dieselbe (Ende des Verschlusses):
  // Sonst mischt das Bild am Schnitt zwei Einstellungen und es entsteht ein Geisterbild.
  function kamera(t, tw = t) {   // Lage der Kamera und Schärfepunkt zur Zeit t
    let e = E[0]; for (const x of E) if (tw >= x.von) e = x; const k = einaus((t - e.von) / Math.max(.2, Math.min(e.bis, spec.dauer || 1e9) - e.von)), b = e.b;
    const az = lerp(b[0], b[1], k) * Math.PI / 180, el = lerp(b[2], b[3], k) * Math.PI / 180, d = e.z.radius / (lerp(b[4], b[5], k) * (e.weite || 1) * Math.tan(hf)), m = e.z.mitte;
    const pos = V3(m.x + d * Math.sin(az) * Math.cos(el), m.y + d * Math.sin(el), m.z + d * Math.cos(az) * Math.cos(el));
    // Schärfe folgt dem neuesten Element: vom Ziel der Einstellung weich (0,5 s) zum Ding des jüngsten Ereignisses dieser Einstellung
    let f = m.clone(); for (const s of schluessel) if (s.t <= t && s.t >= e.von - .01) { const p = s.o.fokus(t, s.ev); f.lerp(p, einaus((t - s.t) / .5)); }
    const zk = V3(pos.x - m.x, 0, pos.z - m.z).normalize(); return { pos, ziel: m, f, hoch: e.hoch ?? b[6] ?? .16, fuss: V3(m.x, 0, m.z).addScaledVector(zk, e.z.radius * .55), kopf: V3(m.x, Math.max(m.y * 2, ...(e.zh || [0])), m.z), frei: e.hoch == null, eigen: [].concat(e.auf || []) };
  }

  const samp = pass(`uniform sampler2D t; uniform float g; varying vec2 vUv; void main(){ gl_FragColor = vec4(texture2D(t, vUv).rgb * g, 1.); }`, { t: { value: rtP.texture }, g: { value: 1 / PR } }, { blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendEquation: THREE.AddEquation });
  const hell = pass(`uniform sampler2D t; uniform float schwelle; varying vec2 vUv; void main(){ vec3 c = texture2D(t, vUv).rgb; float l = max(c.r, max(c.g, c.b)); gl_FragColor = vec4(c * smoothstep(schwelle, schwelle * 1.6, l), 1.); }`, { t: { value: rtA.texture }, schwelle: { value: 1.15 } });
  const weich = pass(`uniform sampler2D t; uniform vec2 d; varying vec2 vUv; void main(){ vec3 c = texture2D(t, vUv).rgb * .227; c += (texture2D(t, vUv + d * 1.385).rgb + texture2D(t, vUv - d * 1.385).rgb) * .316; c += (texture2D(t, vUv + d * 3.231).rgb + texture2D(t, vUv - d * 3.231).rgb) * .0703; gl_FragColor = vec4(c, 1.); }`, { t: { value: null }, d: { value: new THREE.Vector2() } });
  const ende = pass(`uniform sampler2D t, b0, b1, b2, b3, b4; uniform float gl, ab, ko, stf, bild, ut; uniform vec2 res; varying vec2 vUv;
    float h(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
    vec3 agx(vec3 c){ c = max(c, 0.); vec3 a = c * (c + .0245786) - .000090537; vec3 b = c * (.983729 * c + .4329510) + .238081; return clamp(a / b, 0., 1.); }
    void main(){ vec2 m = vUv - .5; float r2 = dot(m, m);
      vec2 o = m * r2 * .012;   // Farbsaum nur am Rand
      vec3 c = vec3(texture2D(t, vUv + o).r, texture2D(t, vUv).g, texture2D(t, vUv - o).b);
      vec3 g = texture2D(b0, vUv).rgb * .9 + texture2D(b1, vUv).rgb * 1. + texture2D(b2, vUv).rgb * 1.1 + texture2D(b3, vUv).rgb * 1.1 + texture2D(b4, vUv).rgb * 1.;
      c += g * .16 * gl;
      float s = vUv.x * .97 + (1. - vUv.y) * .26; float w = smoothstep(.30, .40, s) * (1. - smoothstep(.42, .52, s));   // schwacher Farbstreifen schräg durchs Bild
      c += w * stf * .016 * (.5 + .5 * cos(6.2831 * ((s - .30) * 4.5 + vec3(0., .33, .67))));
      c *= 1. - ab * smoothstep(.18, .75, r2 * 1.5); c *= 1. - ab * .75 * smoothstep(.62, 1., vUv.y);   // Abdunklung am Rand und oben
      c = agx(c * .95); c = pow(c, vec3(1. / 2.2)); c = mix(c, c * c * (3. - 2. * c), .6);   // Farbwandlung mit weicher Schulter, etwas mehr Kontrast
      c *= 1. - ut * .62 * smoothstep(.11, .19, vUv.y) * (1. - smoothstep(.29, .39, vUv.y));   // Untertitel-Zone abdunkeln, wenn dort etwas steht
      c += (h(gl_FragCoord.xy + bild * 17.13) - .5) * .045 * ko;   // Körnung, Saat = Bildnummer
      gl_FragColor = vec4(c, 1.); }`, { t: { value: rtA.texture }, b0: { value: bl[0][0].texture }, b1: { value: bl[1][0].texture }, b2: { value: bl[2][0].texture }, b3: { value: bl[3][0].texture }, b4: { value: bl[4][0].texture }, gl: { value: L.gluehen }, ab: { value: L.abdunklung }, ko: { value: L.koernung }, stf: { value: L.streifen }, bild: { value: 0 }, ut: { value: 0 }, res: { value: new THREE.Vector2(pw, ph) } });
  const ok = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), eben = new THREE.Plane(V3(0, -1, 0), 0), rechts = V3(), oben = V3(), vor = V3(), I = new THREE.Matrix4();
  const blende = Wd.blende ?? .04, lichtR = Wd.licht_groesse ?? .9, rauh = Wd.boden_rauh ?? .13;

  function stell(t) { for (const o of Object.values(dinge)) o.zeig(t); }
  // Untertitel-Zone (Untertitel stehen bei 76,5 % der Bildhöhe). Drei Stufen, damit es bei jedem Skript stimmt:
  // 1. Das Ziel der Kamera rückt so weit nach oben, dass sein vorderer Fuß über der Zone bleibt, ohne oben anzuschneiden.
  // 2. Ragt danach noch ein anderes Ding in die Zone (es steht zwischen Kamera und Ziel), rückt das Bild weiter, soweit oben Platz ist.
  // 3. Reicht auch das nicht, wird die Zone weich abgedunkelt: Der Untertitel bleibt lesbar, egal was dahinter liegt.
  // Gerechnet wird mit den festen Umrissen aller Dinge (Ort, Radius, Höhe), nicht mit ihrem Zustand: so springt nichts, wenn etwas erscheint.
  const ZONE = { oben: -.40, unten: -.68, breit: .66 }; let UZ = { hoch: 0, band: 0, in: [] };
  function zone(K) {
    kam.position.copy(K.pos); kam.up.set(0, 1, 0); kam.lookAt(K.ziel); kam.updateMatrixWorld(); kam.updateProjectionMatrix(); kam.matrixWorldInverse.copy(kam.matrixWorld).invert();
    let hoch = K.hoch; const ky = K.kopf.clone().project(kam).y, platz = Math.max(K.hoch * .5, .9 - ky);
    if (K.frei) hoch = Math.max(K.hoch * .5, Math.min(Math.max(hoch, -.32 - K.fuss.clone().project(kam).y), platz));
    // das einzelne Ziel selbst regelt schon sein Fuß (Stufe 1), sein grober Umriss zählt hier nicht
    const rechtecke = Object.values(dinge).filter(o => o.hoehe > .12 && !(K.eigen.length === 1 && K.eigen[0] === o.id)).map(o => { const m = o.mitte(), r = o.radius * .7; let x0 = 9, x1 = -9, y0 = 9, y1 = -9, vorn = false;
      for (const dx of [-r, r]) for (const dz of [-r, r]) for (const y of [0, o.hoehe]) { const q = V3(m.x + dx, y, m.z + dz).project(kam); if (q.z > 1) continue; vorn = true; x0 = Math.min(x0, q.x); x1 = Math.max(x1, q.x); y0 = Math.min(y0, q.y); y1 = Math.max(y1, q.y); }
      return vorn ? { id: o.id, x0, x1, y0, y1 } : null; }).filter(Boolean);
    const trifft = h => rechtecke.filter(q => q.x1 > -ZONE.breit && q.x0 < ZONE.breit && q.y1 + h > ZONE.unten && q.y0 + h < ZONE.oben);
    if (K.frei) { const stoert = trifft(hoch); if (stoert.length) { const noetig = Math.max(...stoert.map(q => ZONE.oben - q.y0)); if (noetig <= platz + 1e-6) hoch = Math.max(hoch, noetig); } }
    const rest = trifft(hoch), tiefe = rest.length ? Math.max(...rest.map(q => Math.min(q.y1 + hoch, ZONE.oben) - Math.max(q.y0 + hoch, ZONE.unten))) : 0;
    return { hoch, band: kl(tiefe / .08), in: rest.map(q => q.id) };
  }
  const ES = (spec.einschuebe || []).filter(e => EINSCHUEBE.includes(e.art)).map(e => einschub(e, fps));
  function seek(t) {
    const bild = Math.round(t * fps); ende.u.bild.value = bild % 997; const dreh = hash(bild) * 6.2831, v1 = hash(bild + .5), v2 = hash(bild + .25);
    R.setRenderTarget(rtA); R.setClearColor(0, 1); R.clear(); const tw = (bild + VS) / fps, es = ES.find(e => tw >= e.von && tw < e.bis);
    for (let i = 0; i < PR; i++) {
      const ts = PR > 1 ? (bild + VS * (i + .5) / PR) / fps : t;
      if (es) { es.zeig(ts); es.kam.updateProjectionMatrix(); if (PR > 1) { es.kam.projectionMatrix.elements[8] += (halton(i + 1, 5) - .5) * 2 / pw; es.kam.projectionMatrix.elements[9] += (halton(i + 1, 7) - .5) * 2 / ph; } R.clippingPlanes = []; R.setRenderTarget(rtP); R.clear(); R.render(es.sz, es.kam); R.setRenderTarget(rtA); R.render(samp.s, ok); continue; }
      stell(ts); const K = kamera(ts, tw);
      const u1 = (halton(i + 1, 2) + v1) % 1, u2 = (halton(i + 1, 3) + v2) % 1, rr = Math.sqrt(u1), wi = 6.2831 * u2 + dreh, lx = PR > 1 ? rr * Math.cos(wi) : 0, ly = PR > 1 ? rr * Math.sin(wi) : 0;
      kam.position.copy(K.pos); kam.up.set(0, 1, 0); kam.lookAt(K.ziel); kam.updateMatrixWorld(); kam.matrixWorld.extractBasis(rechts, oben, vor);
      const fd = Math.max(.5, K.f.clone().sub(K.pos).dot(vor.clone().negate()));
      // Untertitel stehen bei 76,5 % der Bildhöhe: Der vordere Fuß des Motivs soll darüber bleiben (höchstens bei 66 %), sonst rückt das Bild weiter nach oben
      if (i === 0) UZ = zone(K); const hoch = UZ.hoch;
      kam.position.addScaledVector(rechts, lx * blende).addScaledVector(oben, ly * blende); kam.updateMatrixWorld(); kam.updateProjectionMatrix(); const P = kam.projectionMatrix.elements;
      P[8] += -P[0] * lx * blende / fd + (PR > 1 ? (halton(i + 1, 5) - .5) * 2 / pw : 0); P[9] += -P[5] * ly * blende / fd + (PR > 1 ? (halton(i + 1, 7) - .5) * 2 / ph : 0) - hoch;   // Blende: Schärfeebene bleibt stehen. hoch: Motiv sitzt über der Bildmitte, unten ist Platz für Untertitel
      kam.projectionMatrixInverse.copy(kam.projectionMatrix).invert();
      const a = (halton(i + 1, 11) - .5) * 2, b = (halton(i + 1, 13) - .5) * 2; haupt.position.set(lo[0] + (PR > 1 ? a * lichtR : 0), lo[1], lo[2] + (PR > 1 ? b * lichtR : 0));
      // 1. Spiegelbild der Szene unter dem Boden (leicht geschert je Probe: matte Spiegelung, die mit der Höhe weicher wird)
      const sa = PR > 1 ? (halton(i + 1, 17) - .5) * 2 * rauh : 0, sb = PR > 1 ? (halton(i + 1, 19) - .5) * 2 * rauh : 0;
      wurzel.matrix.set(1, sa, 0, 0, 0, -1, 0, 0, 0, sb, 1, 0, 0, 0, 0, 1); wurzel.matrixWorldNeedsUpdate = true; boden.visible = spiegel.visible = false; haupt.castShadow = false; R.clippingPlanes = [eben];
      R.setRenderTarget(rtS); R.clear(); R.render(szene, kam);
      // 2. die Szene selbst
      wurzel.matrix.copy(I); wurzel.matrixWorldNeedsUpdate = true; boden.visible = spiegel.visible = true; haupt.castShadow = true; R.clippingPlanes = [];
      R.setRenderTarget(rtP); R.clear(); R.render(szene, kam);
      R.setRenderTarget(rtA); R.render(samp.s, ok);
    }
    // Glühen: nur was heller als die Schwelle ist, in fünf Größen weichgezeichnet
    let q = rtA.texture; hell.u.t.value = q; R.setRenderTarget(bl[0][0]); R.clear(); R.render(hell.s, ok);
    for (let j = 0; j < bl.length; j++) {
      const [x, y] = bl[j]; if (j > 0) { weich.u.t.value = bl[j - 1][0].texture; weich.u.d.value.set(0, 0); R.setRenderTarget(x); R.clear(); R.render(weich.s, ok); }
      for (let n = 0; n < 2; n++) { weich.u.t.value = x.texture; weich.u.d.value.set(1 / x.width, 0); R.setRenderTarget(y); R.clear(); R.render(weich.s, ok); weich.u.t.value = y.texture; weich.u.d.value.set(0, 1 / x.height); R.setRenderTarget(x); R.clear(); R.render(weich.s, ok); }
    }
    ende.u.ut.value = es || !(spec.untertitel || []).length ? 0 : UZ.band;
    R.setRenderTarget(null); R.clear(); R.render(ende.s, ok); R.getContext().flush();
  }
  return { seek, dinge, kamera, proben: PR, zone: t => { stell(t); return zone(kamera(t)); }, stelle: t => { stell(t); const tw = t + VS / fps, K = kamera(t, tw), z = zone(K); return { K, hoch: z.hoch, band: z.band, einschub: !!ES.find(e => tw >= e.von && tw < e.bis) }; }, szene, kam, wurzel, us, lichter: { haupt }, E, ES, R };
}
