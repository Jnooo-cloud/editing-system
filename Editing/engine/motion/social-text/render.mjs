// Social-Text „Classic“ (TikTok / Edits, app-genau vermessen) und Caption-PNGs.
//   node render.mjs items.json ausgabeordner [--dpr 1|2]
// Schriften: motion/assets/fonts (alle SIL OFL, Helvetica = Systemschrift des Macs).
// Pro Eintrag {id, preset: tiktok|edits|nicolas|cinematic|gelb|zweizeilig, variant, text, cx, cy | baseline, scale, nowrap} ein transparentes PNG
// (1080x1920-Koordinaten; --dpr 2 = 2160x3840). Doku: docs/03-STIL-PERSONALISIEREN.md -> Hook-Text.
import { chromium } from 'playwright';
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const ROOT = path.dirname(fileURLToPath(import.meta.url)), args = process.argv.slice(2), MIME = { html: 'text/html', json: 'application/json', ttf: 'font/ttf', otf: 'font/otf' };
const di = args.indexOf('--dpr'), DPR = di >= 0 ? Number(args[di + 1]) : 2, [JS, OUT] = args.filter((a, i) => !a.startsWith('--') && args[i - 1] !== '--dpr');
const items = JSON.parse(await readFile(JS, 'utf8')); await mkdir(OUT, { recursive: true });
const b = await chromium.launch({ executablePath: process.env.ES_CHROME || undefined }), p = await b.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: DPR });
await p.route('http://st.local/**', async r => { const f = decodeURIComponent(new URL(r.request().url()).pathname); try { r.fulfill({ body: await readFile(f.startsWith('/assets/') ? path.join(ROOT, '..', f) : path.join(ROOT, f)), contentType: MIME[f.split('.').pop()] }); } catch { r.fulfill({ status: 404 }); } });
await p.goto('http://st.local/text.html'); await p.waitForFunction(() => window.READY === true);
for (const it of items) { const [sw, sh] = it.stage || [1080, 1920]; if (p.viewportSize().width !== sw || p.viewportSize().height !== sh) await p.setViewportSize({ width: sw, height: sh });   // Querformat: stage [1920, 1080]
  await p.evaluate(s => window.draw(s), it); await writeFile(path.join(OUT, it.id + '.png'), await p.screenshot({ omitBackground: true, type: 'png' })); console.log(it.id); }
await b.close();
