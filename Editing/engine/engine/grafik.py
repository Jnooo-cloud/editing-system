"""Grafiken aus der Animations-Library in ein Video bringen (20.11.2026).

Die Library (motion/library/bausteine.js) hat fertige Bausteine: Zähler, Checkliste, Warnung, Browser-Fenster, Code, Tacho und mehr,
in einem Thema (Farben, Schrift, Ecken). Pro Video steht in reels/<id>/grafik/spec.json, welcher Baustein bei welchem Wort kommt:

  {"thema": "glas-blau", "format": "oben",
   "szenen": [{"take": 2, "wort": 7, "baustein": "zaehler", "props": {"titel": "So viele Websites laufen auf PHP", "wert": 70}},
              {"take": 2, "wort": 17, "baustein": "warnung"}]}

thema: Name eines mitgelieferten oder eigenen Themas (eigene/animationen/themen.json) oder ein Objekt mit Werten; fehlt es, gilt der Standard des Nutzers.
format (für alle Sätze, oder je Szene als Feld `format`; es gilt das der ersten Szene eines Satzes):
  "oben"  = Grafik in der oberen Bildhälfte, Sprecher rutscht nach unten
  "karte" = Karte schwebt über dem laufenden Bild, der Sprecher bleibt, wie er ist (Lage: karte_y, Größe: karte_skala in der spec)
  "voll"  = Grafik füllt das ganze Bild
Eine Szene steht, bis im selben Take die nächste kommt.

Aufruf (immer mit `zsh pipeline/run ../engine/grafik.py …`):
  bausteine                                   Liste aller Bausteine mit Schlagworten und Feldern (mitgelieferte und eigene)
  probe <schlüssel> [sek …] [--format karte|oben|voll] [--werte '{…}']   Prüfbilder eines einzelnen Bausteins nach eigene/animationen/probe/
  woerter --reel <id>                         Wörter je Take mit Nummer und Sekunde (dieselbe Zählung wie Captions und Titel)
  film --reel <id> [--takes 2,5] [--eintragen]  rendert je Take mit Szenen die Grafik nach reels/<id>/grafik/ (oben: takeNN.mp4, karte und voll: Bildfolge tNN/);
                                              --eintragen trägt sie im Schnittplan ein (oben: broll mit split_top, karte und voll: motion)
  standbild --reel <id> <sek> [<sek> …]       Prüfbilder nach reels/<id>/grafik/stills/
Danach wie gewohnt: durchlauf.py korrektur und fertig. Voraussetzung: Die Version hat einen Schnitt-Vermerk (nach rohschnitt oder fertig).
"""
import json, os, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; REELS = ROOT / 'reels'; MOTION = ROOT / 'motion'
sys.path.insert(0, str(ROOT / 'workspace'))


def arg(n, d=None): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


def node_env():
    env = dict(os.environ); ff = ROOT / 'verkauf' / 'ffmpeg-lgpl' / 'bin'
    sys.path.insert(0, str(ROOT / 'pipeline')); import plattform; env['PATH'] = plattform.suchpfad([ff] if (ff / 'ffmpeg').exists() else [])
    if (ROOT / 'tools' / 'playwright').exists(): env['PLAYWRIGHT_BROWSERS_PATH'] = str(ROOT / 'tools' / 'playwright')
    if plattform.WIN or plattform.MODUS != 'apple': env['ES_H264_ENCODER'] = plattform.encoder('h264', 24)[1]   # motion/render.mjs: Encoder dieses Rechners statt Apples
    return env


def node():
    sys.path.insert(0, str(ROOT / 'pipeline')); import plattform; return plattform.node()


def themen():
    """Eigene Themen und der Standard des Nutzers (eigene/animationen/)."""
    d = ROOT / 'eigene' / 'animationen'
    try: eig = json.loads((d / 'themen.json').read_text())
    except Exception: eig = {}
    try: std = json.loads((d / 'einstellung.json').read_text()).get('thema')
    except Exception: std = None
    return eig, std


def zahlen():
    """Schreibweise von Zahlen in Grafiken: englisch, wenn die Oberfläche auf Englisch steht (workspace/data/sprache.json), sonst deutsch."""
    try: en = json.loads((ROOT / 'workspace' / 'data' / 'sprache.json').read_text()).get('sprache') == 'en'
    except Exception: en = False
    return {'zahlen': 'en-US'} if en else {}


def renderer_fehlt(ausgabe):
    """Klare Meldung, wenn der Grafik-Renderer (Chromium) nicht eingerichtet ist, statt der rohen Playwright-Meldung, die nach einem
    Node-Problem klingt (echter Lauf mit Claude Code am 23.11.2026: der Nutzer legte daraufhin Node in den Suchpfad, das half nichts)."""
    if "Executable doesn't exist" in ausgabe or 'playwright install' in ausgabe or 'browserType.launch' in ausgabe:
        sys.path.insert(0, str(ROOT / 'pipeline')); import plattform
        return 'Der Grafik-Renderer (Chromium) fehlt oder ist unvollständig. Einmal ausführen: ' + ('powershell -ExecutionPolicy Bypass -File pipeline/setup.ps1' if plattform.WIN else 'zsh pipeline/setup.sh --motion-only') + ' (lädt etwa 400 MB), danach den Schritt wiederholen.'
    return None


def renderer_da():
    """None, wenn der Grafik-Renderer (Node, Playwright, Chromium) startklar ist, sonst die Meldung für den Nutzer."""
    try:
        r = subprocess.run([node(), '-e', "require('playwright').chromium.launch({executablePath: process.env.ES_CHROME || undefined}).then(b=>b.close()).then(()=>process.exit(0)).catch(()=>process.exit(3))"], cwd=MOTION, env=node_env(), capture_output=True, text=True, timeout=45)   # startet den Browser einmal kurz: nur das zeigt verlässlich, ob er da ist
    except (OSError, subprocess.TimeoutExpired): return renderer_fehlt('playwright install')
    return None if r.returncode == 0 else renderer_fehlt('playwright install')


def eigene_js(ordner):
    """Die eigenen Bausteine des Nutzers (eigene/animationen/bausteine/*.js) als eine Datei neben die Bühne legen, damit der Renderer sie lädt."""
    d = ROOT / 'eigene' / 'animationen' / 'bausteine'; fs = sorted(d.glob('*.js')) if d.is_dir() else []
    js = '\n'.join(f'// --- {f.name}\ntry {{\n{f.read_text()}\n}} catch (e) {{ console.log("Baustein {f.stem}: " + e.message); }}' for f in fs) + '\n'
    import animation as A   # fremde Lottie-Animationen: Inhalt einbetten und je Datei einen Baustein anmelden
    for e in A.lottie_liste():
        js += f"// --- Lottie {e['datei']}\nESLib.LOTTIE[{json.dumps(e['datei'])}] = {(A.LOTTIE / e['datei']).read_text()};\nESLib.lottieBaustein({json.dumps(e['key'])}, {json.dumps(e['datei'])}, {json.dumps({k: e[k] for k in ('name', 'quelle', 'lizenz')}, ensure_ascii=False)});\n"
    (Path(ordner) / 'eigene.js').write_text(js)


def lage(reel, version=None):
    import bearbeiten as B
    d = REELS / reel; V = version or B.aktuell(d); ed = d / 'versions' / V / 'edit'; tl = B.jload(ed / 'timeline.json') or {}
    prep = B.jload(ed / f"prepared-{tl.get('mode', 'enhanced')}.json")
    if not prep: raise SystemExit(f'{V} hat noch keinen Schnitt-Vermerk. Erst rohschnitt oder fertig.')
    takes = {t['id']: t for t in B.jload(d / 'edit' / 'takes.json')}; return d, V, prep, B.take_worte(d, takes, prep)


FORMATE = ('oben', 'karte', 'voll')


def aufbereiten(reel, version=None):
    """spec.json lesen, Zeiten auflösen und die Bühnen vorbereiten. Liefert (ordner, prep, {take: {format, szenen, r0, r1}}).
    Format je Satz (Feld `format` der ersten Szene des Satzes, sonst das der spec, sonst oben):
      oben   Grafik in der oberen Bildhälfte, Sprecher rutscht nach unten  -> Video grafik/takeNN.mp4, im Plan broll mit layout split_top
      karte  Karte schwebt über dem laufenden Bild, Sprecher bleibt         -> Bildfolge mit Durchsicht grafik/tNN/, im Plan motion
      voll   Grafik füllt das ganze Bild                                    -> Bildfolge grafik/tNN/, im Plan motion"""
    d, V, prep, W = lage(reel, version); g = d / 'grafik'; sp = g / 'spec.json'
    if not sp.exists(): raise SystemExit(f'{sp} fehlt (Aufbau: siehe engine/grafik.py oder docs/15-ANIMATIONS-LIBRARY.md).')
    spec = json.loads(sp.read_text()); eig, std = themen(); th = spec.get('thema') or std or 'glas-blau'
    if isinstance(th, str) and th in eig: th = eig[th]
    fps = prep['fps']; r0 = {}; r1 = {}
    for s in prep['shots']: r0.setdefault(s['take'], s['record_in']); r1[s['take']] = s['record_out']
    je = {}
    for s in spec.get('szenen', []):
        tk = int(s['take'])
        if tk not in r0: raise SystemExit(f'Szene mit Take {tk}: Den Take gibt es in {V} nicht.')
        ws = W.get(tk) or []; i = int(s.get('wort', 0))
        if ws and not 0 <= i < len(ws): raise SystemExit(f"Take {tk}: Wort {i} gibt es nicht (0 bis {len(ws) - 1}).")
        je.setdefault(tk, {'szenen': []})['szenen'].append({'von': ws[i]['t'] if ws else r0[tk] / fps, 'baustein': s['baustein'], 'props': s.get('props') or {}, 'quelle': s.get('quelle'), 'format': s.get('format'), 'wort': i})
    g.mkdir(exist_ok=True); oben = []
    for tk, e in je.items():
        ss = e['szenen']; ss.sort(key=lambda x: x['von']); f = ss[0].get('format') or spec.get('format') or 'oben'; e.update(format=f if f in FORMATE else 'oben', r0=r0[tk], r1=r1[tk])
        if e['format'] != 'karte': ss[0]['von'] = r0[tk] / fps   # die erste Szene steht ab dem Schnitt, sonst wäre die Fläche kurz leer (eine schwebende Karte darf später kommen)
        ss[-1]['bis'] = (r1[tk] + 6) / fps
        if e['format'] == 'oben': oben += ss
        else:
            (g / f'szenen-t{tk:02d}.json').write_text(json.dumps({**zahlen(), 'thema': th, 'breite': 1080, 'hoehe': 1920, 'fps': fps, 'frames': r1[tk] - r0[tk] + 3, 'versatz': r0[tk] / fps, 'szenen': ss,
                                                                 **({'transparent': True, 'karte': {'skala': spec.get('karte_skala', 0.78), 'y': spec.get('karte_y', 430)}} if e['format'] == 'karte' else {})}, ensure_ascii=False, indent=1))
            shutil.copy2(MOTION / 'library' / 'buehne.html', g / f'buehne-t{tk:02d}.html')
    (g / 'szenen.json').write_text(json.dumps({**zahlen(), 'thema': th, 'breite': 1080, 'hoehe': 960, 'fps': fps, 'frames': prep['frames'] + 6, 'szenen': sorted(oben, key=lambda x: x['von'])}, ensure_ascii=False, indent=1))
    shutil.copy2(MOTION / 'library' / 'buehne.html', g / 'buehne.html'); eigene_js(g); return g, prep, je


def plan_eintrag(b, e, g):
    """Den Beat eines Satzes an sein Grafik-Format anpassen (e = Eintrag aus aufbereiten oder None, wenn der Satz keine Grafik mehr hat)."""
    tk = b['take']; gs = str(g)
    if str((b.get('broll') or {}).get('file', '')).startswith(gs): b.pop('broll'); b['layout'] = 'behind_head' if b.get('title') else 'talking_head'
    if str((b.get('motion') or {}).get('frames', '')).startswith('grafik/'): b.pop('motion')
    if not e: return
    if e['format'] == 'oben': b['broll'] = {'file': f'{gs}/take{tk:02d}.mp4', 'layout': 'split_top'}; b['layout'] = 'demo_split'
    else: b['motion'] = {'frames': f'grafik/t{tk:02d}/f-%04d.png'}
    if e['format'] != 'karte':   # oben und Vollbild: was sonst im Bild läge, wäre verdeckt oder passt nicht zum geteilten Bild
        for k in ('card', 'markers', 'behind'): b.pop(k, None)
        if b.pop('title', None): b['sfx'] = [f for f in b.get('sfx', []) if f.get('event') != 'title']; b.get('sfx') or b.pop('sfx', None)
        if e['format'] == 'voll': b['layout'] = 'talking_head'


def film():
    reel = arg('--reel'); g, prep, je = aufbereiten(reel, arg('--version')); nur = {int(x) for x in arg('--takes').split(',')} if arg('--takes') else None
    jobs = [(tk, e) for tk, e in sorted(je.items()) if not nur or tk in nur]
    def lauf(j):
        tk, e = j
        if e['format'] == 'oben':
            out = g / f'take{tk:02d}.mp4'; out.unlink(missing_ok=True)
            cmd = [node(), str(MOTION / 'render.mjs'), str(g / 'buehne.html'), 'film', str(out), '--w', '1080', '--h', '960', '--dpr', arg('--dpr', '1'), '--from', str(e['r0']), '--to', str(e['r1'] + 3)]
        else:
            out = g / f't{tk:02d}'; shutil.rmtree(out, ignore_errors=True); n = e['r1'] - e['r0'] + 3
            cmd = [node(), str(MOTION / 'render.mjs'), str(g / f'buehne-t{tk:02d}.html'), 'frames', str(out), '--w', '1080', '--h', '1920', '--dpr', arg('--dpr', '1'), '--from', '0', '--to', str(n)]
        r = subprocess.run(cmd, cwd=MOTION, env=node_env(), capture_output=True, text=True)
        ok = r.returncode == 0 and (out.exists() if e['format'] == 'oben' else (out / f"f-{e['r1'] - e['r0'] + 2:04d}.png").exists())
        return tk, out, ok, renderer_fehlt(r.stdout + r.stderr) or (r.stdout + r.stderr)[-500:]
    fehler = 0
    with ThreadPoolExecutor(max_workers=int(arg('--workers', '4'))) as ex:
        for tk, out, ok, log in ex.map(lauf, jobs):
            print(f"Take {tk} ({je[tk]['format']}): {'OK ' + str(out.relative_to(ROOT)) if ok else 'FEHLER ' + log}", flush=True); fehler += not ok
    if fehler: raise SystemExit(f'{fehler} Grafiken nicht gerendert.')
    if '--eintragen' in sys.argv:
        pp = REELS / reel / 'edit' / 'EDIT-PLAN.json'; plan = json.loads(pp.read_text())
        for b in plan['beats']:
            if b['take'] in je and (not nur or b['take'] in nur): plan_eintrag(b, je[b['take']], g)
        pp.write_text(json.dumps(plan, indent=1, ensure_ascii=False)); print('Im Schnittplan eingetragen: Takes', ', '.join(str(t) for t, _ in jobs))
    print('GRAFIK FERTIG', g)


def standbild():
    reel = arg('--reel'); g, prep, je = aufbereiten(reel, arg('--version')); fps = prep['fps']; ts = [a for a in sys.argv[2:] if re.fullmatch(r'\d+(\.\d+)?', a) and a != arg('--reel')]; aus = ''
    for t in ts:   # die Bühne des Satzes nehmen, in dem die Sekunde liegt (Sätze mit Karte oder Vollbild haben ihre eigene, sie zählt ab Satzanfang)
        tk = next((k for k, e in je.items() if e['r0'] / fps <= float(t) < e['r1'] / fps), None); e = je.get(tk) or {'format': 'oben'}
        seite, tt, h = ('buehne.html', t, '960') if e['format'] == 'oben' else (f'buehne-t{tk:02d}.html', f"{float(t) - e['r0'] / fps:.3f}", '1920')
        r = subprocess.run([node(), str(MOTION / 'render.mjs'), str(g / seite), 'stills', tt, '--w', '1080', '--h', h], cwd=MOTION, env=node_env(), capture_output=True, text=True); aus += r.stdout + r.stderr
    if renderer_fehlt(aus): raise SystemExit(renderer_fehlt(aus))
    print(aus[-1500:]); print('Bilder in', g / 'stills')


def woerter():
    d, V, prep, W = lage(arg('--reel'), arg('--version'))
    for tk in sorted(W): print(f'\nTake {tk}'); [print(f"  {w['i']:>3}  {w['t']:7.2f} s  {w['w']}") for w in W[tk]]


def bausteine():
    d = ROOT / 'eigene' / 'animationen' / 'bausteine'; eig = {f.stem: f.read_text() for f in sorted(d.glob('*.js'))} if d.is_dir() else {}
    def zeile(key, name, kurz, felder, tags, marke=''):
        tg = ', '.join(re.findall(r"'([^']+)'", tags)) or '-'; fl = ', '.join(f'{a} ({b})' for a, b in re.findall(r"\['(\w+)', '([^']+)'", felder + ']'))
        print(f'{key:12} {name}: {kurz}{marke}'); print(f'             Schlagworte: {tg} | Felder: {fl}')
    muster = r"name: '([^']+)', kurz: '([^']+)'.*?felder: \[(.*?)\]\],"
    for m in re.finditer(r"B\.(\w+) = \{ tags: \[(.*?)\], " + muster, (MOTION / 'library' / 'bausteine.js').read_text()):
        if m.group(1) not in eig: zeile(m.group(1), m.group(3), m.group(4), m.group(5), m.group(2))
    for key, js in eig.items():
        n = re.search(r"name: '([^']+)'", js); k = re.search(r"kurz: '([^']+)'", js); f = re.search(r"felder: \[(.*?)\]\]", js, re.S); t = re.search(r"tags: \[(.*?)\]", js)
        zeile(key, n.group(1) if n else key, k.group(1) if k else '', f.group(1) if f else '', t.group(1) if t else '', f'   [eigene Fassung: eigene/animationen/bausteine/{key}.js]')
    import animation as A
    for e in A.lottie_liste(): print(f"{e['key']:12} {e['name']}: Lottie-Animation, steht frei im Bild   [eigene/animationen/lottie/{e['datei']}]"); print(f"             Quelle: {e['quelle'] or 'nicht angegeben'} | Felder: titel, groesse, tempo, schleife")


def probe():
    """probe <schlüssel> [sek …] [--format karte|oben|voll] [--thema <name>] [--werte '{"wert": 70}']: Prüfbilder eines einzelnen Bausteins
    nach eigene/animationen/probe/, um einen eigenen oder angepassten Baustein anzusehen, bevor er in ein Video kommt."""
    key = sys.argv[2]; ts = [a for a in sys.argv[3:] if re.fullmatch(r'\d+(\.\d+)?', a)] or ['0.4', '1.2', '3']; fmt = arg('--format', 'oben'); eig, std = themen(); th = arg('--thema') or std or 'glas-blau'
    if isinstance(th, str) and th in eig: th = eig[th]
    d = ROOT / 'eigene' / 'animationen' / 'probe'; d.mkdir(parents=True, exist_ok=True); hoch = 960 if fmt == 'oben' else 1920
    (d / 'szenen.json').write_text(json.dumps({**zahlen(), 'thema': th, 'breite': 1080, 'hoehe': hoch, 'fps': 30, 'frames': 300, 'szenen': [{'von': 0, 'baustein': key, 'props': json.loads(arg('--werte', '{}'))}],
                                               **({'transparent': True, 'karte': {'skala': 0.78, 'y': 430}} if fmt == 'karte' else {})}, ensure_ascii=False))
    shutil.copy2(MOTION / 'library' / 'buehne.html', d / 'buehne.html'); eigene_js(d); shutil.rmtree(d / 'stills', ignore_errors=True)
    r = subprocess.run([node(), str(MOTION / 'render.mjs'), str(d / 'buehne.html'), 'stills', *ts, '--w', '1080', '--h', str(hoch)], cwd=MOTION, env=node_env(), capture_output=True, text=True)
    aus = r.stdout + r.stderr; fehler = [z for z in aus.splitlines() if 'pageerror' in z or 'Baustein' in z or 'FEHLER' in z]
    for t in ts:
        b = d / 'stills' / f'{t}.png'; ziel = d / f'{key}-{fmt}-{t}.png'
        if b.exists(): shutil.move(str(b), str(ziel)); print(ziel.relative_to(ROOT))
    for z in fehler: print('MELDUNG DER SEITE:', z)
    if r.returncode or fehler: raise SystemExit(renderer_fehlt(aus) or ('Der Baustein hat Fehler gemeldet (siehe oben).' if fehler else aus[-800:]))



def zaehlung(reel=None, root=None, n=6):
    """Welche Bausteine die letzten n Videos dieses Profils (gleicher Style, Selbsttests ausgenommen) wie oft nutzten. Gegen das Immer-Gleiche:
    Der Assistent sieht es vor dem Schnittplan bzw. dem Storyboard. Kein Zwang zur Abwechslung, nur Sicht."""
    root = Path(root or ROOT); R = root / 'reels'
    def jl(p):
        try: return json.loads(Path(p).read_text(encoding='utf-8'))
        except Exception: return None
    stil = ((jl(R / reel / 'reel.json') or {}).get('stil') or '') if reel else ''; vs = []
    for d in R.iterdir() if R.is_dir() else []:
        cfg = jl(d / 'reel.json')
        if cfg is None or d.name == reel or 'selbsttest' in d.name or (d / 'ENGINE-SELBSTTEST').exists() or (cfg.get('stil') or '') != stil: continue
        keys = [x.get('baustein') for x in ((jl(d / 'grafik' / 'spec.json') or {}).get('szenen') or [])] + [x.get('baustein') for x in ((jl(d / 'film' / 'film.json') or {}).get('szenen') or [])]
        keys = [k for k in keys if k]
        if keys: vs.append(((d / 'reel.json').stat().st_mtime, cfg.get('title') or d.name, keys))
    vs = sorted(vs)[-n:]; z = {}
    for _, _, keys in vs:
        for i, k in enumerate(keys): e = z.setdefault(k, {'mal': 0, 'videos': 0, 'erste': 0}); e['mal'] += 1
        for k in set(keys): z[k]['videos'] += 1
        if keys: z[keys[0]]['erste'] += 1
    eig = sorted(f.stem for f in (root / 'eigene' / 'animationen' / 'bausteine').glob('*.js')) if (root / 'eigene' / 'animationen' / 'bausteine').is_dir() else []
    return {'videos': len(vs), 'stil': stil or 'Stilprofil', 'bausteine': dict(sorted(z.items(), key=lambda x: -x[1]['mal'])), 'eigene': eig}


def zaehlen():
    reel = sys.argv[sys.argv.index('--reel') + 1] if '--reel' in sys.argv else None; z = zaehlung(reel)
    print(f"Bausteine der letzten {z['videos']} Videos im Profil {z['stil']}:")
    for k, e in z['bausteine'].items(): print(f"  {k:22} {e['mal']}× in {e['videos']} Video{'' if e['videos'] == 1 else 's'}" + (f", {e['erste']}× als erste Grafik" if e['erste'] else ''))
    if not z['bausteine']: print('  (noch keine)')
    print('Eigene Bausteine (Library „Meine“): ' + (', '.join(z['eigene']) or 'keine'))
    print('Trägt ein Baustein den Satz nicht wirklich, bau einen neuen (docs/15 → Wenn ein Baustein fehlt) statt den ähnlichsten zu nehmen. Denselben nicht in jedem Video an dieselbe Stelle, außer der Nutzer will genau das (GELERNT.md).')


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import lizenz; lizenz.pruefen()
    {'film': film, 'standbild': standbild, 'woerter': woerter, 'bausteine': bausteine, 'probe': probe, 'zaehlen': zaehlen}.get((sys.argv[1:] or [''])[0], lambda: sys.exit(__doc__))()
