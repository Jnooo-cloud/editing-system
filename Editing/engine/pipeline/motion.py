"""Motion-Modul (HTML/WebGL, ersetzt After Effects/Tesseract): 3D-Hook, Schlüsselwörter (Liquid Glass oder Solid-Schrift, style-profile
motion_graphics.hero_style, Presets motion/templates/hook3d/hero-styles.json), Demos, Glaskarten.
Das Bild eines Takes wird als HTML-Seite gebaut (Vorlage motion/templates/…), deterministisch gerendert und in Schritt 12
als PNG-Sequenz auf die Motion-Spur (V3) gelegt. Die Engine rendert UNGEGRADET; Schritt 12 legt dieselbe LUT wie auf der Kamera
auf den Motion-Clip (apply_grade), Captions entfallen für diesen Take (no_captions).
Dauer: ca. 0,5 s pro Frame in 1080p, 1,45 s in 4K, je Prozess; render läuft mit mehreren Prozessen parallel (workers(), M3 Max: 10 -> 4K 84 s -> 11 s).
Der Stil der Schlüsselwörter (Glas oder Solid) ändert die Renderzeit nicht messbar (82 vs. 84 s).

  prepare --reel <id> --take N [--name hook] [--template hook3d]
      Kameraframes aller Shots des Takes (genau die Timeline-Frames) + Personenmasken + spec.json-Entwurf (Wörter mit Zeiten)
      nach reels/<id>/motion/<name>/. Danach spec.json gestalten (docs/06-MOTION-GRAFIKEN.md).
  stills  --reel <id> <name> t1 t2 …   Standbilder mit Safe-Zone-Overlay -> reels/<id>/motion/<name>/stills/
  render  --reel <id> <name>           PNG-Sequenz -> reels/<id>/motion/<name>/frames/ und den Eintrag für den EDIT-PLAN
Voraussetzung: zsh pipeline/setup.sh --motion-only (Node + Chromium unter tools/). Schritt 11 (Timeline) muss gelaufen sein."""
import json, os, shutil, subprocess
from pathlib import Path
from common import reel_from_argv, words as clip_words, save, log, ROOT, STYLE, safe_zone, motion_workers as workers

reel, argv = reel_from_argv()
if not argv:
    raise SystemExit(__doc__)
cmd = argv.pop(0)
MOTION = ROOT / 'motion'; NODE = Path(__import__('plattform').node())
BW, BH = reel.base; _sz = safe_zone(reel)['box_px']; SAFE = [_sz['x'][0], _sz['y'][0], _sz['x'][1], _sz['y'][1]]
FLACH = reel.quer or getattr(reel, 'quadrat', False)   # Querformat 1920x1080 (seit 1.1) und 1:1 1080x1080 (seit 1.3): eigene Bühne, Zeilen weiter oben
SIZE = ['--w', str(BW), '--h', str(BH), '--safe', ','.join(map(str, SAFE))] if FLACH else []
FPS = reel.fps


def opt(k, d=None):
    return argv[argv.index(k) + 1] if k in argv else d


def hero_style(d):
    """Stil der Schlüsselwörter (Liquid Glass oder Solid-Schrift) aus dem Stilprofil nach spec.json -> hero_style schreiben.
    spec.hero_style_lock = true hält einen von Hand gesetzten Stil fest."""
    sp = json.loads((d / 'spec.json').read_text())
    if sp.get('hero_style_lock'):
        return sp.get('hero_style')
    v = STYLE.get('motion_graphics', {}).get('hero_style', 'glass'); presets = json.loads((MOTION / 'templates' / 'hook3d' / 'hero-styles.json').read_text())
    hs = v if isinstance(v, dict) else presets.get(v)
    if hs is None:
        raise SystemExit(f'motion_graphics.hero_style {v!r} unbekannt ({", ".join(k for k in presets if not k.startswith("_"))})')
    hs = {k: x for k, x in hs.items() if k not in ('label', 'desc')}
    if sp.get('hero_style') != hs:
        sp['hero_style'] = hs; save(d / 'spec.json', sp)
    return hs


def node_frames(page, out, n, dpr):
    k = min(workers(), max(1, n // 5)); cuts = [round(i * n / k) for i in range(k + 1)]
    if not NODE.exists():
        raise SystemExit('Motion-Modul fehlt: zsh pipeline/setup.sh --motion-only')
    log(f'Rendere {n} Frames mit {k} Prozessen …')
    ps = [subprocess.Popen([*([] if os.name == 'nt' else ['nice', '-n', '10']), str(NODE), str(MOTION / 'render.mjs'), str(page), 'frames', str(out), '--dpr', str(dpr), '--from', str(a), '--to', str(b)] + SIZE,
                           cwd=MOTION, stdout=None if i == 0 else subprocess.DEVNULL) for i, (a, b) in enumerate(zip(cuts, cuts[1:]))]
    codes = [q.wait() for q in ps]
    if 3 in codes:
        raise SystemExit('Safe Zone verletzt (siehe SAFE-ZONE-FEHLER oben): Zeilen in spec.json kleiner/näher zur Mitte setzen.')
    if any(codes):
        raise SystemExit(f'Render fehlgeschlagen ({codes})')


def node(*args):
    if not NODE.exists():
        raise SystemExit('Motion-Modul fehlt: zsh pipeline/setup.sh --motion-only')
    r = subprocess.run([str(NODE), str(MOTION / 'render.mjs'), *map(str, args), *SIZE], cwd=MOTION)
    if r.returncode == 3:
        raise SystemExit('Safe Zone verletzt (siehe SAFE-ZONE-FEHLER oben): Zeilen in spec.json kleiner/näher zur Mitte setzen.')
    if r.returncode:
        raise SystemExit(f'Render fehlgeschlagen ({r.returncode})')


if cmd == 'prepare':
    tk = int(opt('--take')); name = opt('--name', f'hook-t{tk}'); tpl = opt('--template', 'hook3d')
    tl = reel.edit_json('timeline.json'); prep = reel.edit_json(f'prepared-{tl["mode"]}.json')
    shots = [s for s in prep['shots'] if s['take'] == tk]
    if not shots:
        raise SystemExit(f'Take {tk} steht nicht in der Timeline (Schritt 11).')
    d = reel.dir / 'motion' / name; d.mkdir(parents=True, exist_ok=True)
    t_in, n_all = shots[0]['record_in'], shots[-1]['record_out'] - shots[0]['record_in']
    spec_shots = []
    for i, s in enumerate(shots):
        sid = chr(65 + i); n = s['record_out'] - s['record_in']; fdir, mdir = d / 'shots' / sid, d / 'shots' / f'{sid}-mask'
        src = {'clip': s['clip'], 'video_src_in': s['video_src_in'], 'n': n, 'size': [reel.width, reel.height]}
        if not (mdir / f'mask-{n - 1:04d}.png').exists() or (json.loads((fdir / 'source.json').read_text()) if (fdir / 'source.json').exists() else None) != src:
            shutil.rmtree(fdir, ignore_errors=True); shutil.rmtree(mdir, ignore_errors=True)  # anderer Schnitt/andere Größe -> neu holen
            fdir.mkdir(parents=True, exist_ok=True); a = s['video_src_in']
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(reel.clip_file(s['clip'])), '-vf',
                            f"select='between(n\\,{a}\\,{a + n - 1})',scale={reel.width}:{reel.height}:force_original_aspect_ratio=increase,crop={reel.width}:{reel.height}",
                            '-fps_mode', 'passthrough', '-q:v', '2', '-start_number', '0', str(fdir / 'frame-%04d.jpg')], check=True)
            got = len(list(fdir.glob('frame-*.jpg')))
            assert got >= n, f'Shot {sid}: {got} statt {n} Frames extrahiert'
            import plattform; plattform.personenmaske(fdir, mdir, n, reel.width, reel.height)
            (fdir / 'source.json').write_text(json.dumps(src))
        spec_shots.append({'id': sid, 'start_frame': s['record_in'] - t_in, 'n': n, 'frames': f'shots/{sid}/frame-%04d.jpg', 'masks': f'shots/{sid}-mask/mask-%04d.png',
                           'plate': {'refU': BW // 2, 'refV': BH // 2, 'refX': BW // 2, 'refY': BH // 2, 'S0': 1.0},
                           'camera': {'start': {'m': 1, 'px': 0, 'py': 0}, 'moves': []}, 'source': {'clip': s['clip'], 'video_src_in': s['video_src_in']}})
    # Wörter des Takes mit Filmzeit (Sekunden ab Take-Beginn), über die Shots (Pausenschnitt) abgebildet
    take = {t['id']: t for t in reel.edit_json('takes.json')}[tk]; ws = []
    for w, s0, s1 in clip_words(reel, take['clip']):
        f = s0 * FPS
        for s in shots:
            if s['video_src_in'] - 2 <= f < s['video_src_out']:
                ws.append([w, round((s['record_in'] - t_in + max(0, f - s['video_src_in'])) / FPS, 3)]); break
    # Entwurf: Zeilen à 2-3 Wörter, links oben in der sicheren Zone; Claude gestaltet danach (Tiefe, Glaswort, Kamera)
    lines, grp = [], []
    for w in ws:
        grp.append(w)
        if len(grp) == 3 or w[0].endswith((',', '.', '?', '!')):
            lines.append(grp); grp = []
    if grp: lines.append(grp)
    spec_lines = []
    for i, g in enumerate(lines):   # Paare von Zeilen stehen zusammen und gehen, wenn das nächste Paar beginnt
        nxt = i - i % 2 + 2
        spec_lines.append({'shot': next(s['id'] for s in reversed(spec_shots) if g[0][1] * FPS >= s['start_frame'] - 1e-6), 'size': 72 if i % 2 else 58,
                           'x': 190 if reel.quer else 130, 'y': (170 if FLACH else 340) + (i % 2) * 90, 'D0': 1500 if i % 2 else 2400, 'tland': round(g[-1][1] + 0.3, 3), 'rise': 44,
                           'off': lines[nxt][0][1] if nxt < len(lines) else None, 'glass': None, 'words': g})
    spec = {'_info': 'Entwurf von motion.py prepare. Gestalten nach docs/06-MOTION-GRAFIKEN.md: Zeilen in Tiefen (D0), Kamerafahrten (glide), '
                     'ein bis zwei Schlüsselwörter als Glas ("glass": "B" hinter dem Kopf, "F" davor), alles im Landezustand in der Safe Zone.',
            'fps': FPS, 'frames': n_all, 'lead_s': 0.2, 'take': tk, **({'stage': [BW, BH], 'safe': SAFE} if FLACH else {}), 'shots': spec_shots, 'lines': spec_lines, 'words_timeline': ws}
    if not (d / 'spec.json').exists():
        save(d / 'spec.json', spec)
    else:  # gestaltete spec behalten, nur Timing an den neuen Schnitt anpassen (Pausen/Überlappung verschieben die Wortzeiten)
        old = json.loads((d / 'spec.json').read_text()); ow = old.get('words_timeline', [])
        if [w for w, _ in ow] != [w for w, _ in ws] or len(old['shots']) != len(spec_shots):
            save(d / 'spec.draft.json', spec)
            log('ACHTUNG: Wörter oder Shots des Takes haben sich geändert -> spec.json passt nicht mehr. Neuer Entwurf in spec.draft.json, '
                'Gestaltung (Zeilen, Kamera) von Hand übertragen.')
        else:
            shift = {(w, t): nt for (w, t), (_, nt) in zip(ow, ws)}; moved = sum(abs(t - nt) > 1e-3 for (_, t), (_, nt) in zip(ow, ws))
            def remap(t):  # Zeit an das nächstliegende alte Wort koppeln und mit ihm verschieben
                if t is None or not ow: return t
                i = min(range(len(ow)), key=lambda k: abs(ow[k][1] - t)); return round(t + ws[i][1] - ow[i][1], 3)
            for ln in old.get('lines', []):
                ln['words'] = [[w, shift.get((w, t), remap(t))] for w, t in ln['words']]
                ln['tland'] = remap(ln.get('tland')); ln['off'] = remap(ln.get('off'))
            if old.get('ring'):
                old['ring']['words'] = [[w, k, sz, remap(t)] for w, k, sz, t in old['ring']['words']]
                old['ring']['t0'], old['ring']['t1'] = remap(old['ring']['t0']), remap(old['ring']['t1'])
            for o, n_ in zip(old['shots'], spec_shots):
                for k in ('start_frame', 'n', 'frames', 'masks', 'source'): o[k] = n_[k]
                for mv in o.get('camera', {}).get('moves', []): mv['t0'] = remap(mv['t0'])
            old.update(frames=n_all, words_timeline=ws, fps=FPS); save(d / 'spec.json', old)
            log(f'spec.json an den neuen Schnitt angepasst ({moved} Wortzeiten verschoben, Gestaltung behalten). Standbilder prüfen.')
    shutil.copy(MOTION / 'templates' / tpl / 'hook.html', d / 'hook.html')
    log(f'Vorbereitet: {d} ({len(shots)} Shots, {n_all} Frames, {len(ws)} Wörter). Nächster Schritt: spec.json gestalten, dann motion.py stills.')

elif cmd == 'stills':
    name = argv[0]; ts = argv[1:]; hero_style(reel.dir / 'motion' / name)
    node(reel.dir / 'motion' / name / 'hook.html', 'stills', *ts, '--safezone')
    log('Standbilder:', reel.dir / 'motion' / name / 'stills')

elif cmd == 'render':
    name = argv[0]; d = reel.dir / 'motion' / name; hs = hero_style(d)
    # jede Fassung in einen neuen Ordner frames-vN: Fusion hält alte Loader-Bilder im Cache, alte Versionen behalten ihre Frames
    spec = json.loads((d / 'spec.json').read_text()); ver = int(spec.get('render_version', 0)) + 1; spec['render_version'] = ver; save(d / 'spec.json', spec)
    out = d / f'frames-v{ver}'
    node_frames(d / 'hook.html', out, spec['frames'], round(reel.k))  # 4K = Faktor 2 (Seite ist 1080x1920 bzw. 1920x1080 CSS)
    n = len(list(out.glob('f-*.png'))); assert n == spec['frames'], (n, spec['frames'])
    entry = {'frames': f'motion/{name}/frames-v{ver}/f-%04d.png', 'no_captions': True, 'apply_grade': True, 'why': 'HTML-Motion (3D-Hook)', 'sfx': []}
    log('Schlüsselwörter:', 'Liquid Glass' if hs.get('type', 'glass') == 'glass' else f"Solid ({hs.get('font')}, {hs.get('color')})")
    log('Fertig:', n, 'Frames. In den EDIT-PLAN beim Beat von Take', spec['take'], 'eintragen:')
    print(json.dumps({'motion': entry}, ensure_ascii=False, indent=1))
else:
    raise SystemExit(__doc__)
