// Ausfuhr der 3D-Bühne für einen zweiten Renderer (24.11.2026). Liest die fertige Szene aus motion/library/welt.js aus und schreibt sie als
// neutrale Beschreibung: Formen, Oberflächen, Lichter und für jedes Bild die Lage jedes Körpers, der Kamera und die Leuchtfarben.
// Die Bewegung wird also nur einmal gerechnet, hier. Wer die Beschreibung liest (blender/autocut_blender.py), spielt sie nur ab.
// Diese Datei gehört zum Programm (keine Blender-Schnittstelle). Aufruf über motion/welt-ausfuhr.mjs.
const r5 = v => Math.round(v * 1e5) / 1e5;
export function ausfuhr(W, spec, von, bis) {
  const fps = spec.fps || 24, tex = new Map(), geo = new Map(), mat = new Map(), objekte = [], texData = {};
  const texId = t => { if (!t || !t.image || !t.image.toDataURL) return null; if (!tex.has(t.uuid)) { const id = 't' + tex.size; tex.set(t.uuid, id); texData[id] = { url: t.image.toDataURL('image/png'), wdh: t.repeat ? [t.repeat.x, t.repeat.y] : [1, 1] }; } return tex.get(t.uuid); };
  const geoId = g => { if (!geo.has(g.uuid)) { if (!g.attributes.normal) g.computeVertexNormals(); const a = g.attributes; geo.set(g.uuid, { id: 'g' + geo.size, p: Array.from(a.position.array, r5), n: Array.from(a.normal.array, r5), uv: a.uv ? Array.from(a.uv.array, r5) : null, i: g.index ? Array.from(g.index.array) : null, von: g.drawRange.start, anz: g.drawRange.count }); } return geo.get(g.uuid).id; };
  const matId = m => { if (!mat.has(m.uuid)) mat.set(m.uuid, { id: 'm' + mat.size, licht: !!m.isMeshBasicMaterial, metall: m.metalness ?? 0, rau: m.roughness ?? .5, lack: m.clearcoat ?? 0, durchsichtig: !!m.transparent, beidseitig: m.side === 2 || m.side === 1, strich: !!m.roughnessMap }); return mat.get(m.uuid).id; };
  const sichtbar = o => { for (let q = o; q; q = q.parent) if (!q.visible) return false; return true; };
  for (let n = von; n < bis; n++) W.stelle(n / fps);   // Vorlauf: manche Körper entstehen erst, wenn sie gebraucht werden (Zahlen über Säulen, wechselnde Texte)
  const koerper = []; W.wurzel.traverse(o => { if (o.isMesh && !o.material.isShaderMaterial) koerper.push(o); });
  koerper.forEach((o, i) => objekte.push({ name: 'k' + i, geo: geoId(o.geometry), mat: matId(o.material), schatten: !!o.castShadow, boden: !!(o.material.isMeshStandardMaterial && !o.material.isMeshPhysicalMaterial) }));
  const lichter = []; W.szene.traverse(o => { if (o.isSpotLight || o.isPointLight) lichter.push(o); });
  const umgebung = W.us.children.filter(o => o.isMesh).map(o => { o.updateMatrixWorld(); return { geo: geoId(o.geometry), m: Array.from(o.matrixWorld.elements, r5), farbe: o.material.color.toArray().map(r5), tex: texId(o.material.map), innen: o.material.side === 1 }; });
  const bilder = [], v = new W.kam.position.constructor(), z = new W.kam.position.constructor();
  for (let n = von; n < bis; n++) {
    const t = n / fps, S = W.stelle(t); if (S.einschub) { bilder.push({ n, einschub: true }); continue; } W.szene.updateMatrixWorld(true); W.kam.position.copy(S.K.pos); W.kam.up.set(0, 1, 0); W.kam.lookAt(S.K.ziel); W.kam.updateMatrixWorld();
    const vor = z.set(0, 0, -1).transformDirection(W.kam.matrixWorld);
    bilder.push({ n, kamera: { m: Array.from(W.kam.matrixWorld.elements, r5), hoch: r5(S.hoch), fokus: r5(Math.max(.5, v.copy(S.K.f).sub(S.K.pos).dot(vor))) },
      k: koerper.map(o => sichtbar(o) && o.geometry.drawRange.count !== 0 ? { m: Array.from(o.matrixWorld.elements, r5), f: o.material.color.toArray().map(r5), e: o.material.emissive ? o.material.emissive.toArray().map(r5) : null, t: texId(o.material.map), d: o.material.opacity < 1 ? r5(o.material.opacity) : undefined, z: o.geometry.drawRange.count === Infinity ? undefined : o.geometry.drawRange.count } : null),
      l: lichter.map(o => { const p = o.getWorldPosition(v.clone()), q = o.isSpotLight ? o.target.getWorldPosition(z.clone()) : null; return { p: p.toArray().map(r5), q: q ? q.toArray().map(r5) : null, st: r5(o.intensity), f: o.color.toArray().map(r5) }; }) });
  }
  return { kopf: { fps, breite: spec.breite || 1080, hoehe: spec.hoehe || 1920, von, bis, verschluss: spec.verschluss ?? .35, bildwinkel: W.kam.fov, blende: (spec.welt || {}).blende ?? .04, lichtgroesse: (spec.welt || {}).licht_groesse ?? .9 },
    geometrien: [...geo.values()], materialien: [...mat.values()], objekte, lichter: lichter.map(o => ({ spot: !!o.isSpotLight, winkel: o.angle ?? 0, rand: o.penumbra ?? 0, schatten: !!o.castShadow, weite: o.distance || 0 })), umgebung, bilder, texturen: texData };
}
