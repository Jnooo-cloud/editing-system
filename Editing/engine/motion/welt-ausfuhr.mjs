// Schreibt die Szene eines Welt-Films als neutrale Beschreibung für einen zweiten Renderer (szene.json und die Texturen daneben).
//   node welt-ausfuhr.mjs <welt.html> <ausgabeordner> [--from i --to j]
import { chromium } from 'playwright';
import { readFile, writeFile } from 'node:fs/promises';
import { mkdirSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const MOTION = path.dirname(fileURLToPath(import.meta.url)), [, , pageArg, outArg, ...rest] = process.argv;
if (!pageArg || !outArg) { console.log('Aufruf: node welt-ausfuhr.mjs <welt.html> <ausgabeordner> [--from i --to j]'); process.exit(2); }
const PAGE = path.resolve(pageArg), DIR = path.dirname(PAGE), OUT = path.resolve(outArg), opt = (k, d) => { const i = rest.indexOf('--' + k); return i >= 0 ? Number(rest[i + 1]) : d; };
const MIME = { html: 'text/html', json: 'application/json', png: 'image/png', jpg: 'image/jpeg', ttf: 'font/ttf', js: 'text/javascript' };
const browser = await chromium.launch({ executablePath: process.env.ES_CHROME || undefined,  args: [...(process.platform === 'darwin' ? ['--use-angle=metal'] : []), '--enable-gpu', '--ignore-gpu-blocklist'] }), page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
page.on('pageerror', e => console.log('[pageerror]', e.message));
await page.route('http://film.local/**', async r => { const p = decodeURIComponent(new URL(r.request().url()).pathname), file = p.startsWith('/kit/') || p.startsWith('/assets/') || p.startsWith('/library/') ? path.join(MOTION, p) : path.join(DIR, p);
  try { r.fulfill({ body: await readFile(file), contentType: MIME[p.split('.').pop().toLowerCase()] || 'application/octet-stream' }); } catch { r.fulfill({ status: 404 }); } });
await page.goto('http://film.local/' + path.basename(PAGE) + '?qualitaet=entwurf');
await page.waitForFunction(() => window.READY === true || window.__err, null, { timeout: 60000 });
const err = await page.evaluate(() => window.__err); if (err) { console.log('FEHLER in der Seite:', err); process.exit(1); }
const N = await page.evaluate(() => window.NFRAMES), von = opt('from', 0), bis = Math.min(N, opt('to', N));
const n = await page.evaluate(async ([a, b]) => { const { ausfuhr } = await import('/library/welt-ausfuhr.js'); window.__aus = ausfuhr(window.WELT, window.SPEC, a, b); return Object.keys(window.__aus.texturen).length; }, [von, bis]);
mkdirSync(path.join(OUT, 'tex'), { recursive: true });
const ids = await page.evaluate(() => Object.keys(window.__aus.texturen)), texturen = {};
for (const id of ids) { const t = await page.evaluate(i => window.__aus.texturen[i], id); await writeFile(path.join(OUT, 'tex', id + '.png'), Buffer.from(t.url.split(',')[1], 'base64')); texturen[id] = { datei: 'tex/' + id + '.png', wdh: t.wdh }; }
const rest2 = await page.evaluate(() => { const { texturen, bilder, ...x } = window.__aus; return x; }), bilder = [];
for (let i = 0; i < bis - von; i += 20) bilder.push(...await page.evaluate(([a, b]) => window.__aus.bilder.slice(a, b), [i, i + 20]));
await writeFile(path.join(OUT, 'szene.json'), JSON.stringify({ ...rest2, texturen, bilder }));
console.log(`AUSFUHR ${path.join(OUT, 'szene.json')}  ${bilder.length} Bilder, ${rest2.objekte.length} Körper, ${n} Texturen, ${bilder.filter(b => b.einschub).length} Bilder im Einschub`);
await browser.close();
