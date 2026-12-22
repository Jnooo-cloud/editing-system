// Deterministischer Renderer für HTML-Motion (Hook, Demos, Glaskarten …): pro Frame `await seek(t)`, Screenshot, weiter.
// Die Seite liegt in einem beliebigen Ordner (z. B. reels/<id>/motion/<name>/hook.html). Dateien werden relativ zu diesem Ordner
// ausgeliefert, `/kit/…` und `/assets/…` kommen aus motion/ (Kamera-Kit, Glas-Referenz, Collage-Assets).
// Die Seite setzt window.NFRAMES, window.FPS (optional) und window.READY = true; Fehler in window.__err.
//
//   node render.mjs <seite.html> stills 0.5 2.1 …            -> <ordner>/stills/<t>.png   (+ --safezone: Overlay der sicheren Zone)
//   node render.mjs <seite.html> frames <ausgabeordner>      -> f-0000.png … (PNG-Sequenz mit Alpha, für Resolve/Fusion)
//   node render.mjs <seite.html> film <ausgabe.mov|.mp4>     -> ProRes 422 HQ (.mov) bzw. H.264 (.mp4)
// Optionen: --dpr 1|2 (1 = 1080x1920, 2 = 4K), --from i --to j (Frames), --captions (Seite bekommt ?pass=captions, transparente Ausgabe)
//           --zwischenbilder N --verschluss 0.35 (Bewegungsunschärfe, seit 24.11.2026: N Aufnahmen je Bild, verteilt über den offenen Verschluss, ffmpeg mittelt sie;
//           Bilder, in denen sich nichts bewegt, werden nur zweimal aufgenommen. Seiten, die selbst mitteln, setzen window.EIGENE_UNSCHAERFE = true)
//           --w 1920 --h 1080 (Bühne im Querformat, seit 1.1; Standard 1080x1920), --safe x0,y0,x1,y1 (sichere Zone für --safezone und Meldungen)
import { chromium } from 'playwright';
import { readFile, writeFile } from 'node:fs/promises';
import { spawn } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const MOTION = path.dirname(fileURLToPath(import.meta.url));
const MIME = { html: 'text/html', json: 'application/json', png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp',
  svg: 'image/svg+xml', ttf: 'font/ttf', otf: 'font/otf', woff2: 'font/woff2', js: 'text/javascript', css: 'text/css', mp4: 'video/mp4' };
const [, , pageArg, mode, ...rest] = process.argv;
if (!pageArg || !mode) { console.log('Aufruf: node render.mjs <seite.html> stills|frames|film …'); process.exit(2); }
const PAGE = path.resolve(pageArg), DIR = path.dirname(PAGE);
const opt = (k, d) => { const i = rest.indexOf('--' + k); return i >= 0 ? Number(rest[i + 1]) : d; };
const CAPS = rest.includes('--captions'), SAFE = rest.includes('--safezone');
const pos = rest.filter((a, i) => !a.startsWith('--') && !(rest[i - 1] || '').match(/^--(dpr|from|to|w|h|safe|zwischenbilder|verschluss)$/));
const VW = opt('w', 1080), VH = opt('h', 1920), si = rest.indexOf('--safe');
const SB = si >= 0 ? rest[si + 1].split(',').map(Number) : VW > VH ? [96, 54, 1824, 1010] : [60, 60, 990, 1860];   // sichere Zone (fixed-rules.json)

const browser = await chromium.launch({ executablePath: process.env.ES_CHROME || undefined,  args: [...(process.platform === 'darwin' ? ['--use-angle=metal'] : []), '--enable-gpu', '--ignore-gpu-blocklist'] });   // Metal gibt es nur auf dem Mac
const page = await browser.newPage({ viewport: { width: VW, height: VH }, deviceScaleFactor: opt('dpr', 1) });
page.on('console', m => console.log('[page]', m.text()));
page.on('pageerror', e => console.log('[pageerror]', e.message));
await page.route('http://film.local/**', async r => {
  const p = decodeURIComponent(new URL(r.request().url()).pathname);
  const file = p.startsWith('/kit/') || p.startsWith('/assets/') || p.startsWith('/library/') ? path.join(MOTION, p) : path.join(DIR, p);   // /library/ = Animations-Library (motion/library)
  try { r.fulfill({ body: await readFile(file), contentType: MIME[p.split('.').pop().toLowerCase()] || 'application/octet-stream' }); }
  catch { r.fulfill({ status: 404 }); }
});
await page.goto('http://film.local/' + path.basename(PAGE) + (CAPS ? '?pass=captions' : ''));
await page.waitForFunction(() => window.READY === true || window.__err, null, { timeout: 60000 });
const err = await page.evaluate(() => window.__err);
if (err) { console.log('FEHLER in der Seite:', err); process.exit(1); }
const FPS = await page.evaluate(() => window.FPS || 30000 / 1001), N = await page.evaluate(() => window.NFRAMES);
// Safe Zones 9:16: Seiten, die window.SAFE_REPORT setzen (Hook-Vorlage), werden vor dem Rendern geprüft
const SR = await page.evaluate(() => window.SAFE_REPORT || null);
if (SR) {
  const bad = SR.filter(x => !x.ok); console.log('SAFE_REPORT', JSON.stringify(SR));
  if (bad.length && mode !== 'stills' && !rest.includes('--ignore-safezone')) {
    console.log(`SAFE-ZONE-FEHLER (x ${SB[0]}-${SB[2]}, y ${SB[1]}-${SB[3]}):`, bad.map(x => `${x.text} ${x.box}`).join(' | ')); process.exit(3);
  }
}
if (SAFE) await page.evaluate(([x0, y0, x1, y1, vh]) => {   // sichere Zone (hoch x 60-990 / y 60-1860, quer x 96-1824 / y 54-1010) nur in Standbildern einblenden
  const d = document.createElement('div'); d.style.cssText = `position:fixed;left:${x0}px;top:${y0}px;width:${x1 - x0}px;height:${y1 - y0}px;border:3px solid #22ff88;z-index:99999;pointer-events:none`;
  const s = document.createElement('div'); s.style.cssText = `position:fixed;inset:0;z-index:99998;pointer-events:none;background:linear-gradient(#ff03,#ff03) 0 0/100% ${y0}px no-repeat,linear-gradient(#ff03,#ff03) 0 ${y1}px/100% ${vh - y1}px no-repeat,linear-gradient(#ff03,#ff03) 0 0/${x0}px 100% no-repeat,linear-gradient(#ff03,#ff03) ${x1}px 0/100% 100% no-repeat`;
  document.body.append(s, d);
}, [...SB, VH]);

async function shot(t, tries = 0) {
  let uhr; const halt = new Promise((_, nein) => { uhr = setTimeout(() => nein(new Error(`seek(${t}) antwortet seit 60 s nicht`)), 60000); });
  try { await Promise.race([page.evaluate(t => window.seek(t), t), halt]); } finally { clearTimeout(uhr); }   // eine hängende Seite bricht den Render ab statt ewig zu warten
  try { return await page.screenshot({ type: 'png', animations: 'disabled', caret: 'hide', timeout: 15000, omitBackground: CAPS || mode === 'frames' }); }
  catch (e) { if (tries > 3) throw e; console.log('retry', t); return shot(t + 1e-4, tries + 1); }
}

const i0 = opt('from', 0), i1 = opt('to', N);
// Bewegungsunschärfe über Zwischenbilder: Bild i ist das Mittel aus ZW Aufnahmen zu den Zeiten (i + VS * (k + 0,5) / ZW) / FPS, k = 0 … ZW-1.
const EIGEN = await page.evaluate(() => !!window.EIGENE_UNSCHAERFE);
const ZW = EIGEN ? 1 : Math.max(1, Math.min(32, Math.round(opt('zwischenbilder', 1)))), VS = Math.max(.01, Math.min(1, opt('verschluss', .35)));
const zeit = (i, k) => (i + VS * (k + .5) / ZW) / FPS;
let gespart = 0;
async function gruppe(i) {   // die ZW Aufnahmen eines Bildes; steht das Bild über den Verschluss still, genügen die erste und die letzte
  if (ZW < 2) return [await shot(i / FPS)];
  const a = await shot(zeit(i, 0)), z = await shot(zeit(i, ZW - 1));
  if (a.equals(z)) { gespart++; return Array(ZW).fill(a); }
  const out = [a]; for (let k = 1; k < ZW - 1; k++) out.push(await shot(zeit(i, k))); out.push(z); return out;
}
const MITTEL = ZW > 1 ? ['-vf', `tmix=frames=${ZW},select='not(mod(n+1\,${ZW}))',setpts=N/(${FPS}*TB)`, '-r', String(FPS)] : [];
async function schreib(ff, bufs) { for (const b of bufs) if (!ff.stdin.write(b)) await new Promise(r => ff.stdin.once('drain', r)); }
const zu = ff => { ff.stdin.end(); return new Promise(r => ff.on('close', c => { if (c) { console.log(`FEHLER: ffmpeg endete mit Code ${c}`); process.exit(4); } r(c); })); };   // ein gescheitertes ffmpeg ist kein fertiger Render
if (mode === 'stills') {
  mkdirSync(path.join(DIR, 'stills'), { recursive: true });
  for (const s of pos) {
    const t0 = Date.now(), ziel = path.join(DIR, 'stills', `${s}.png`);
    if (ZW > 1) {   // Standbild mit Unschärfe: dieselbe Mittelung wie im Film
      const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS * ZW), '-i', '-', ...MITTEL, '-frames:v', '1', '-update', '1', ziel], { stdio: ['pipe', 'inherit', 'inherit'] });
      await schreib(ff, await gruppe(Math.round(Number(s) * FPS))); await zu(ff);
    } else await writeFile(ziel, await shot(Number(s)));
    console.log('still', s, Date.now() - t0, 'ms');
  }
} else if (mode === 'frames') {
  const out = path.resolve(pos[0]); mkdirSync(out, { recursive: true }); const t0 = Date.now();
  const ff = ZW > 1 ? spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS * ZW), '-i', '-', ...MITTEL, '-pix_fmt', 'rgba', '-start_number', String(i0), path.join(out, 'f-%04d.png')], { stdio: ['pipe', 'inherit', 'inherit'] }) : null;
  for (let i = i0; i < i1; i++) {
    if (ff) await schreib(ff, await gruppe(i)); else await writeFile(path.join(out, `f-${String(i).padStart(4, '0')}.png`), await shot(i / FPS));
    if (i % 30 === 0) console.log(`frame ${i}/${N}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  if (ff) await zu(ff);
  console.log('fertig', out, N, 'Frames');
} else if (mode === 'film') {
  const out = path.resolve(pos[0]); mkdirSync(path.dirname(out), { recursive: true });
  const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS * ZW), '-i', '-', ...MITTEL,
    ...(out.endsWith('.mp4') ? ['-c:v', process.env.ES_H264_ENCODER || 'h264_videotoolbox', '-b:v', '24M', '-pix_fmt', 'yuv420p', '-movflags', '+faststart']   // Apples Encoder statt x264 (GPL), seit 19.11.2026
      : CAPS ? ['-c:v', 'prores_ks', '-profile:v', '4', '-pix_fmt', 'yuva444p10le'] : ['-c:v', 'prores_ks', '-profile:v', '3', '-pix_fmt', 'yuv422p10le']), out], { stdio: ['pipe', 'inherit', 'inherit'] });
  const t0 = Date.now();
  for (let i = i0; i < i1; i++) {
    await schreib(ff, await gruppe(i));
    if (i % 30 === 0) console.log(`frame ${i}/${N}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  await zu(ff);
  console.log('fertig', out, ZW > 1 ? `(${ZW} Zwischenbilder, ${gespart} von ${i1 - i0} Bildern standen still)` : '');
} else { console.log('Unbekannter Modus', mode); process.exit(2); }
await browser.close();
