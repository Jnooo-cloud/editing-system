"""Durchlauf ohne DaVinci (v0.7, 18.11.2026): ersetzt die Schritte 09, 11, 12, 15 und 16 des alten Wegs.

Die Schritte 01 bis 08c und 10 (Ton, Transkript, Schnittliste, Dialog-Master) laufen wie bisher über pipeline/. Danach:

  rohschnitt   Schnitt-Vermerk (timeline.json) + schnelle Ansicht nur mit Schnitt und Dialog
  fertig       Schnitt-Vermerk, Planung (engine/plan.py), Endmix (Schritt 14), Render (engine/render.py), Abnahme (Schritt 17)
  korrektur    neue Version als Bildkopie (ersetzt version.py new --copy-timeline): Schnitt und Ton der Quellversion bleiben gültig,
               danach EDIT-PLAN ändern und `fertig` aufrufen. Der Endmix wird nur neu gerechnet, wenn sich vertonte Ereignisse ändern.
               Für andere Takes, Timing oder neuen Ton weiter: version.py new <V> (ohne --copy-timeline), ab Schritt 05 bzw. 10, dann `fertig`.
  bereit       prüft auf einmal, ob alles da ist (Lizenz, Profil, ffmpeg, Sprachmodell, Gesichtserkennung, Grafik-Renderer, Speicher)
  standbilder  Standbilder aus dem neuesten Export ziehen (Sekunden anhängen, sonst je Shot eines), zum Prüfen von Captions, Titeln, Look
  selbsttest   erzeugt ein Test-Reel von Null (synthetisches Material), fährt alle Schritte und prüft das Ergebnis.
               Eigener Ordner reels/engine-selbsttest[-stil|-quer|-quadrat], das Reel „selbsttest“ aus dem alten Weg bleibt unberührt.

Der Export landet wie bisher in reels/<id>/preview/ und im Export-Ordner des Nutzers (reel.json -> export_dir), als harte Verknüpfung auf dieselbe Datei (kein doppelter Platz), sonst als Kopie.
Zustand (state.json) wird unter denselben Schrittnamen geführt wie im alten Weg, damit status.py und die Wächter weiter stimmen.

Aufruf (aus dem Paketordner):
  zsh pipeline/run ../engine/durchlauf.py rohschnitt --reel <id> "<Titel> - Rohschnitt V1"
  zsh pipeline/run ../engine/durchlauf.py fertig     --reel <id> "<Titel>-V1" [--entwurf] [--ohne-abnahme]
  zsh pipeline/run ../engine/durchlauf.py korrektur  --reel <id> V2 [--from V1]
  zsh pipeline/run ../engine/durchlauf.py standbilder --reel <id> [--datei <name.mp4>] [2 8 35.5]
  zsh pipeline/run ../engine/durchlauf.py selbsttest [--stil | --quer | --quadrat]
"""
import json, os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; PIPE = ROOT / 'pipeline'; ENG = ROOT / 'engine'
sys.path.insert(0, str(PIPE))
import plattform; os.environ['PATH'] = plattform.suchpfad(); plattform.config_sicher()
os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / 'tools' / 'playwright'))


def run(script, *a, ok=(0,), env=None):
    """Ein Skript aus pipeline/ oder engine/ starten; bricht mit dessen Meldung ab, wenn es scheitert."""
    path = next((d / n for d in (ENG, PIPE) for n in (script, script[:-3] + '.pyc') if (d / n).exists()), PIPE / script)   # gebautes Paket: nur .pyc
    r = subprocess.run([sys.executable, str(path), *map(str, a)], cwd=PIPE, env={**os.environ, **(env or {})})
    if r.returncode not in ok:
        raise SystemExit(f'ABBRUCH bei {script} (Code {r.returncode})')
    return r.returncode


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def get_reel():
    from common import Reel
    if not arg('--reel'): raise SystemExit('Es fehlt --reel <id> (Kennung unter reels/). Beispiel: zsh pipeline/run ../engine/durchlauf.py standbilder --reel <id>')   # Audit K6
    return Reel(arg('--reel'), arg('--version')) if arg('--version') else Reel(arg('--reel'))


def name_arg():
    skip = {arg('--reel'), arg('--version'), arg('--mode')}
    names = [a for a in sys.argv[2:] if not a.startswith('--') and a not in skip]
    if not names: raise SystemExit('Name fehlt, z. B. "Mein Video-V1".')
    return names[0]


def timeline(reel, name, mode):
    """Schnitt-Vermerk für Endmix und Abnahme (im alten Weg schrieb ihn Schritt 11 beim Bauen der DaVinci-Timeline)."""
    tj = reel.vedit / 'timeline.json'; prep = reel.vedit / f'prepared-{mode}.json'; psig = lambda: [prep.stat().st_mtime_ns, prep.stat().st_size]
    if tj.exists():
        alt = json.loads(tj.read_text())
        # Wurden nach dem ersten Rohschnitt Takes geändert (Schritte 05 bis 10 neu), ist der Vermerk veraltet: neu schreiben, solange
        # die Version noch nicht exportiert ist. Bildkopien und Vermerke aus dem DaVinci-Weg bleiben unberührt. (Probe-Schnitt 19.11.2026)
        frisch = not alt.get('engine') or alt.get('audio_version') or not prep.exists() or alt.get('prepared_sig') in (None, psig()) and alt.get('frames') == json.loads(prep.read_text())['frames']
        if frisch or (reel.vedit / 'exports.json').exists(): return alt
        name = alt['timeline']; tj.unlink()
    reel.assert_writable()
    if not prep.exists(): raise SystemExit(f'{prep.name} fehlt: zuerst Schritt 10 (10_prepare_audio.py).')
    reel.guard([prep]); plan = json.loads(prep.read_text())
    out = {'timeline': name, 'timeline_id': None, 'engine': True, 'version': reel.version, 'base': 0, 'frames': plan['frames'], 'mode': mode, 'prepared_sig': psig(),
           'items': [dict(shot=s['shot'], take=s['take'], record_in=s['record_in']) for s in plan['shots']]}
    reel.save_edit('timeline.json', out); reel.record('11_build_timeline', [prep], [tj], versioned=True)
    print('Schnitt-Vermerk:', name, plan['frames'], 'Frames | Version', reel.version); return out


def deliver(reel, dst):
    if reel.cfg.get('export_dir'):
        ud = Path(reel.cfg['export_dir']).expanduser(); ud.mkdir(parents=True, exist_ok=True); import plattform; plattform.ablegen(dst, ud / dst.name); print('Für den Nutzer:', ud / dst.name)


def rohschnitt():
    reel = get_reel(); name = name_arg(); mode = arg('--mode', 'enhanced'); tl = timeline(reel, name.split(' - Rohschnitt')[0], mode)
    dst = reel.preview / (name + '.mp4')
    if dst.exists(): raise SystemExit(f'{dst.name} existiert schon, neuen Namen wählen.')
    tmp = reel.derived / 'engine-arbeit' / f'{name}.mp4'; tmp.parent.mkdir(parents=True, exist_ok=True); tmp.unlink(missing_ok=True)   # erst fertig rendern, dann verschieben: der Player sieht nie eine halbe Datei
    run('render.py', '--reel', reel.id, '--version', reel.version, '--mode', tl['mode'], '--stufe', 'rohschnitt', '--arbeit', reel.derived / 'engine-arbeit' / name, tmp); shutil.move(str(tmp), str(dst))
    deliver(reel, dst); print('ROHSCHNITT', dst)


def korrektur():
    """Bildkopie einer Version ohne DaVinci: gleiche Dateien und Vermerke wie version.py new --copy-timeline, nur ohne Timeline-Duplikat."""
    import stat
    from common import Reel, load, save, sig
    base = get_reel(); v = name_arg(); src = arg('--from', base.version); vroot = base.dir / 'versions'
    if (vroot / v).exists(): raise SystemExit(f'Version {v} gibt es schon.')
    if not (vroot / src / 'edit' / 'timeline.json').exists(): raise SystemExit(f'{src} hat noch keinen Schnitt-Vermerk (timeline.json). Erst `fertig` in {src}.')
    old = Reel(base.id, src); new = Reel(base.id, v); otl = load(old.vedit / 'timeline.json')
    for f in ('prepared-enhanced.json', 'prepared-orig.json', 'visuals.json', 'sound-events.json', 'sound-plan.json', 'EDIT-PLAN.frozen.json', 'style-profile.frozen.json'):
        if (old.vedit / f).exists():
            shutil.copy2(old.vedit / f, new.vedit / f); os.chmod(new.vedit / f, os.stat(new.vedit / f).st_mode | stat.S_IWUSR)   # Quelle kann gesperrt sein, die Kopie nicht
    name = f"{otl['timeline'].rsplit('-' + src, 1)[0].rsplit(' - ' + src, 1)[0]}-{v}"
    save(new.vedit / 'timeline.json', dict(otl, timeline=name, timeline_id=None, engine=True, version=v, audio_version=otl.get('audio_version', src),
                                           sound_version=old.sound_dir.parent.parent.name, copied_from=f"{src}: {otl['timeline']}"))
    st = base._state()   # Fortschritt übernehmen (außer Export), Fingerabdrücke der kopierten Dateien neu berechnen
    for k, s_ in list(st['steps'].items()):
        if k.endswith('@' + src) and not k.startswith('16_render'):
            ren = lambda d: {r.replace(f'versions/{src}/edit/', f'versions/{v}/edit/'): (sig(base.dir / r.replace(f'versions/{src}/edit/', f'versions/{v}/edit/'))
                             if f'versions/{src}/edit/' in r else h) for r, h in d.items()}
            st['steps'][k.split('@')[0] + '@' + v] = dict(s_, version=v, inputs=ren(s_['inputs']), outputs=ren(s_['outputs']))
    save(base.dir / 'state.json', st)
    (new.vdir / 'NOTE.txt').write_text(f'Bildkopie von {src} ({otl["timeline"]}), ohne DaVinci. Ton-Dateien liegen in versions/{otl.get("audio_version", src)}/audio und bleiben dort.\n')
    (vroot / 'CURRENT').write_text(v)
    print(f'{v}: Bildkopie von {src}, jetzt aktuelle Version. Weiter: EDIT-PLAN ändern, dann durchlauf.py fertig --reel {base.id} "{name}"')
    hand = []   # was der Nutzer selbst in der Zeitleiste geändert hat: steht im aktuellen Plan und darf bei der Korrektur nicht verloren gehen
    for q in sorted((p for p in vroot.glob('V*') if p.is_dir() and p.name != v), key=lambda p: int(''.join(c for c in p.name if c.isdigit()) or 0))[-3:]:
        n = (q / 'NOTE.txt').read_text(errors='replace') if (q / 'NOTE.txt').exists() else ''
        if 'Im Workspace geändert:' in n: hand += [f'  {q.name}: {l[2:].strip()}' for l in n.split('Im Workspace geändert:')[-1].splitlines() if l.startswith('- ')]
    if hand: print('Der Nutzer hat selbst geändert (steht schon im Plan, nicht überschreiben):\n' + '\n'.join(hand[-12:]))
    if base.cfg.get('anpassung'): print('Nur für dieses Video gilt abweichend vom Stil: ' + ', '.join(sorted(base.cfg['anpassung'])) + ' (reel.json -> anpassung)')


def standbilder():
    """Standbilder aus dem neuesten Export (oder --datei) ziehen, um Captions, Titel und Look zu prüfen: Sekunden als Zahlen anhängen.
    Ohne Sekunden: je Shot ein Bild. Ergebnis in reels/<id>/preview/stills-<Name>/."""
    reel = get_reel(); datei = arg('--datei'); vids = sorted(reel.preview.glob('*.mp4'), key=lambda p: p.stat().st_mtime)
    v = reel.preview / datei if datei else (vids[-1] if vids else None)
    if not v or not v.exists(): raise SystemExit('Kein Video gefunden. Erst rohschnitt oder fertig.')
    skip = {arg('--reel'), arg('--version'), arg('--datei')}; secs = [float(a) for a in sys.argv[2:] if a not in skip and not a.startswith('--') and a.replace('.', '', 1).isdigit()]
    if not secs:
        tj = json.loads((reel.vedit / 'timeline.json').read_text()); prep = json.loads((reel.vedit / f"prepared-{tj['mode']}.json").read_text()); secs = [(s['record_in'] + 20) / prep['fps'] for s in prep['shots']]
    ziel = reel.preview / f'stills-{v.stem}'; ziel.mkdir(exist_ok=True)
    for s in secs:
        out = ziel / f'still-{s:06.2f}.png'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{s:.3f}', '-i', str(v), '-frames:v', '1', '-vf', 'scale=540:-2', str(out)], check=True); print(out)
    import bogen
    b = bogen.bauen([ziel / f'still-{s:06.2f}.png' for s in secs], ziel / 'kontaktbogen.png')   # ein Bild statt vieler: zuerst den Bogen ansehen, ein Einzelbild nur, wenn dort etwas unklar ist
    if b: print(f"KONTAKTBOGEN {b}  (zuerst ansehen; zeilenweise von links oben: {', '.join(f'{s:g} s' for s in secs)})")


STIL_ABSCHNITTE = ('captions', 'hook_text', 'grade', 'zoom', 'title_behind_head', 'cards', 'markers', 'layouts', 'sound')   # sound seit 26.11.2026 (Sounds und Musikpegel aus der Stil-Übernahme)


def stil_anwenden(reel):
    """Eigener Style für dieses Video (reel.json -> "stil": "<name>", docs/14): die Werte aus eigene/styles/<name>/stil.json über das
    eingefrorene Stilprofil der Version legen. Nur die Abschnitte, die das Bild betreffen; alles andere im Profil bleibt.
    Danach die Anpassungen nur für dieses Video (reel.json -> "anpassung", zum Beispiel Look und Farbregler aus dem Workspace)."""
    name = reel.cfg.get('stil'); eigen = reel.cfg.get('anpassung') or {}
    if not name and not eigen: return
    fz = reel.vedit / 'style-profile.frozen.json'; st = json.loads(fz.read_text())
    def merge(a, b):
        for k, v in b.items():
            if isinstance(v, dict) and isinstance(a.get(k), dict): merge(a[k], v)
            else: a[k] = v
    if name:
        sj = ROOT / 'eigene' / 'styles' / Path(str(name)).name / 'stil.json'
        if not sj.exists(): raise SystemExit(f'Style „{name}“ nicht gefunden: {sj} fehlt (docs/14-STIL-AUS-REFERENZ.md).')
        prof = json.loads(sj.read_text()).get('profil', {})
        for ab in STIL_ABSCHNITTE:
            if isinstance(prof.get(ab), dict):
                if ab == 'captions' and prof[ab].get('preset') and 'social' not in prof[ab]:   # Caption-Stil beim Namen genannt: sein Paket an Werten zuerst
                    try:
                        sys.path.insert(0, str(ROOT / 'workspace')); import stil as _s
                        if prof[ab]['preset'] in _s.CAPTION_STILE: merge(st.setdefault(ab, {}), json.loads(json.dumps(_s.CAPTION_STILE[prof[ab]['preset']]['captions'])))
                    except Exception: pass
                merge(st.setdefault(ab, {}), prof[ab])
        st['_stil'] = name; print(f'Style „{name}“ über das Stilprofil gelegt:', ', '.join(a for a in STIL_ABSCHNITTE if a in prof))
    for ab in STIL_ABSCHNITTE:
        if isinstance(eigen.get(ab), dict):
            if ab == 'grade' and 'adjust' in eigen[ab]: st.setdefault('grade', {}).pop('adjust', None)   # Regler des Videos ersetzen die des Profils, statt sich zu mischen
            merge(st.setdefault(ab, {}), eigen[ab])
    if eigen: st['_anpassung'] = sorted(k for k in eigen if k in STIL_ABSCHNITTE); print('Anpassung für dieses Video:', ', '.join(st['_anpassung']))
    fz.write_text(json.dumps(st, indent=1, ensure_ascii=False))


def gesicht_ausweichen(reel, mode='enhanced'):
    """Captions nicht aufs Gesicht (20.11.2026): Aus jedem Satz ein Bild der Aufnahme, Gesicht mit Apple Vision suchen (pipeline/tools/gesicht),
    und wenn die Caption-Zeile aus dem Stilprofil Augen oder Mund treffen würde, im eingefrorenen Profil dieser Version unter das Kinn
    (sonst über den Kopf) setzen. Greift nicht, wenn das Video eine eigene Lage hat (reel.json -> anpassung.captions.center), einen eigenen
    Style nutzt oder `captions.face_avoid` im Stil auf false steht. Nur Hochformat. Geteilte Bilder haben ihre eigene Caption-Lage."""
    import hashlib
    sys.path.insert(0, str(ROOT / 'pipeline')); import plattform; fz = reel.vedit / 'style-profile.frozen.json'; pp = reel.vedit / f'prepared-{mode}.json'
    if not plattform.gesichter_da() or not fz.exists() or not pp.exists() or str(reel.cfg.get('format', 'hoch')).lower() in ('quer', 'quadrat') or reel.cfg.get('stil'): return   # quer und 1:1: Captions stehen ohnehin unten
    if ((reel.cfg.get('anpassung') or {}).get('captions') or {}).get('center'): return
    st = json.loads(fz.read_text()); cap = st.get('captions') or {}
    if cap.get('face_avoid') is False or not cap.get('center'): return
    prep = json.loads(pp.read_text()); fps = prep['fps']; media = Path(os.path.expanduser(reel.cfg.get('media_dir', ''))); files = {c['name']: media / c['file'] for c in reel.cfg.get('clips', [])}
    stellen = {}
    for sh in prep['shots']: stellen.setdefault(sh['take'], (sh['clip'], (sh['video_src_in'] + sh['video_src_out']) // 2))
    key = hashlib.sha1(json.dumps([sorted(stellen.values()), reel.cfg.get('ausschnitt'), reel.format] if reel.cfg.get('ausschnitt') else sorted(stellen.values())).encode()).hexdigest()[:12]; ablage = reel.dir / 'analysis' / 'gesicht.json'
    try: alt = json.loads(ablage.read_text())
    except Exception: alt = {}
    if alt.get('key') == key: box = alt.get('box')
    else:
        d = reel.derived / 'gesicht'; d.mkdir(parents=True, exist_ok=True); bilder = []
        import einpassen; _a = einpassen.ausschnitt(reel.cfg); vf = einpassen.filter(*((960, 540) if reel.quer else (540, 960)), _a, 'bicubic') if _a else 'scale=540:-2'   # Gesicht dort suchen, wo es im zugeschnittenen Bild liegt
        for tk, (clip, f) in sorted(stellen.items()):
            if clip not in files or not files[clip].exists(): continue
            b = d / f't{tk:02d}.jpg'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{f / fps:.3f}', '-i', str(files[clip]), '-frames:v', '1', '-vf', vf, '-q:v', '4', str(b)], capture_output=True)
            if b.exists(): bilder.append(b)
        ys = []
        for e in plattform.gesichter(bilder):
            fs = e.get('faces') or []
            if fs: g = max(fs, key=lambda x: x[2] * x[3]); ys.append((g[1], g[1] + g[3]))
        box = [round(min(y[0] for y in ys), 4), round(max(y[1] for y in ys), 4)] if ys else None
        ablage.parent.mkdir(exist_ok=True); ablage.write_text(json.dumps({'key': key, 'box': box, 'bilder': len(bilder), 'mit_gesicht': len(ys)}))
    if not box: return
    zoom = 1.12; f0, f1 = (0.5 + (y - 0.5) * zoom for y in box); f0 -= 0.015; f1 += 0.015   # Zooms vergrößern das Gesicht um die Bildmitte, dazu etwas Luft
    cy = cap['center'][1]; h = cap.get('size_px_at_1080', 60) * 1.25 * cap.get('lines', 2) / 2 / 1920
    if cy + h < f0 or cy - h > f1: return   # liegt schon frei
    unten = f0 - 0.03 - h; oben = f1 + 0.03 + h; neu = unten if unten - h >= 0.14 else oben if oben + h <= 0.9 else None
    if neu is None: print(f'HINWEIS: Captions liegen im Gesicht (Gesicht bei {f0:.2f} bis {f1:.2f} von unten), darunter und darüber ist kein Platz. Bitte Lage von Hand wählen: reel.json -> anpassung.captions.center.'); return
    cap['center'] = [cap['center'][0], round(neu, 3)]; st['captions'] = cap; st['_gesicht'] = {'gesicht': [round(f0, 3), round(f1, 3)], 'vorher': cy, 'jetzt': round(neu, 3)}
    fz.write_text(json.dumps(st, indent=1, ensure_ascii=False))
    print(f"Captions aus dem Gesicht genommen: Lage {cy:.2f} -> {neu:.2f} von unten (Gesicht bei {f0:.2f} bis {f1:.2f}). Dauerhaft für dieses Video: reel.json -> anpassung.captions.center.")


def fertig():
    reel = get_reel(); name = name_arg(); mode = arg('--mode', 'enhanced'); draft = '--entwurf' in sys.argv; v = ['--reel', reel.id, '--version', reel.version]
    dst = reel.preview / (name + '.mp4')
    if dst.exists(): raise SystemExit(f'Export {dst.name} existiert schon. Neuer Name für neue Version (z. B. ...-{reel.version}).')
    reel.assert_not_exported('Neuer Export'); tl = timeline(reel, name, mode); reel.guard([reel.vedit / 'timeline.json']); reel.freeze_plan(); stil_anwenden(reel); gesicht_ausweichen(reel, tl['mode'])
    se = reel.vedit / 'sound-events.json'; copy = bool(tl.get('audio_version')); before = se.read_text() if copy and se.exists() else None
    print('==> Planung (Bild, Einblendungen, Captions)', flush=True)
    run('plan.py', *v, '--mode', tl['mode'], '--in-version')
    reel.record('12_build_visuals', [reel.edit / 'EDIT-PLAN.json', ROOT / 'config' / 'style-profile.json', reel.vedit / 'timeline.json'],
                [reel.vedit / 'visuals.json', reel.vedit / 'sound-events.json'], versioned=True)
    own_mix = (reel.vaudio / 'sounddesign' / 'final-mix-master.wav').exists()
    if copy and not own_mix and before is not None and json.loads(before) == json.loads(se.read_text()):
        print(f"==> Endmix unverändert: Ton aus {tl.get('sound_version') or tl['audio_version']} bleibt gültig (keine vertonten Ereignisse geändert)", flush=True)
    else:
        print('==> Sounddesign und Endmix', flush=True)
        run('14_prepare_sounddesign.py', *v)
        stil_anwenden(reel); gesicht_ausweichen(reel, tl['mode'])   # Schritt 14 friert das Stilprofil neu ein: Style und Anpassung des Videos wieder darüberlegen, sonst rendert der Schritt danach mit dem Standardprofil
    print('==> Render', flush=True)
    tmp = reel.derived / 'engine-arbeit' / f'{name}.mp4'; tmp.parent.mkdir(parents=True, exist_ok=True); tmp.unlink(missing_ok=True)
    run('render.py', *v, '--mode', tl['mode'], '--stufe', 'voll', *(['--entwurf'] if draft else []), *([] if draft or '--am-stueck' in sys.argv else ['--segmente']), '--arbeit', reel.derived / 'engine-arbeit' / name, tmp); shutil.move(str(tmp), str(dst))   # --segmente: nur geänderte Sätze neu rendern (render.segment_plan), --am-stueck schaltet das ab
    deliver(reel, dst)
    if draft:
        print('ENTWURF', dst); return
    reel.record('16_render', [reel.vedit / 'timeline.json', reel.vedit / 'visuals.json', reel.vedit / 'sound-plan.json'], [dst], versioned=True)
    ex = reel.vedit / 'exports.json'; prev = json.loads(ex.read_text()) if ex.exists() else []
    ex.write_text(json.dumps(prev + [{'file': dst.name, 'timeline': tl['timeline'], 'time': time.strftime('%Y-%m-%d %H:%M'), 'engine': True}], indent=1, ensure_ascii=False))
    if '--ohne-abnahme' not in sys.argv:
        print('==> Technische Abnahme', flush=True)
        code = run('17_qa.py', *v, dst.name, ok=(0, 1)); print('ABNAHME', 'mit Fehlern (siehe oben)' if code else 'ohne Fehler')
    print('FERTIG', dst)


def bereit():
    """Alles, was ein Schnitt oder ein Film braucht, auf einmal prüfen und in Klartext melden, mit dem Befehl, der es behebt.
    Grund: Im echten Lauf am 23.11.2026 fiel Fehlendes erst nach Minuten mitten im Schritt auf, einmal als roher Traceback.
    Letzte Zeile BEREIT oder NICHT BEREIT, Rückgabewert 1, wenn etwas fehlt, ohne das nichts läuft."""
    import plattform
    einrichten = 'powershell -ExecutionPolicy Bypass -File pipeline/setup.ps1' if plattform.WIN else 'zsh pipeline/setup.sh'
    hart, weich = [], []   # hart: ohne das läuft kein Schnitt. weich: nur ein Teil fehlt
    def punkt(name, ok, hilfe='', muss=True):
        print(('  ok     ' if ok else '  FEHLT  ') + name + ('' if ok or not hilfe else '\n         → ' + hilfe), flush=True)
        if not ok: (hart if muss else weich).append(name)
    print('Prüfe, ob alles da ist:')
    try:
        import lizenz; lizenz.pruefen(); punkt('Lizenz', True)
    except SystemExit as e: punkt('Lizenz', False, ' '.join(str(e).split()))
    plattform.config_sicher(); punkt('Stilprofil und Nutzerprofil', (ROOT / 'config' / 'style-profile.json').exists(), 'Aus der Vorlage anlegen: config/style-profile.template.json nach config/style-profile.json kopieren.')
    ff = shutil.which('ffmpeg'); punkt('ffmpeg', bool(ff), f'Einrichtung erneut ausführen: {einrichten}')
    try:
        import numpy, soundfile  # noqa: F401
        punkt('Ton-Werkzeuge', True)
    except ImportError as e: punkt('Ton-Werkzeuge', False, f'{e.name} fehlt in der Python-Umgebung. Einrichtung erneut ausführen: {einrichten}')
    try:
        if plattform.MODUS == 'apple':
            from common import parakeet; parakeet(); punkt('Sprachmodell (Transkript)', True)
        else: plattform._whisper(); punkt('Sprachmodell (Transkript)', True)
    except (SystemExit, Exception) as e: punkt('Sprachmodell (Transkript)', False, f'{" ".join(str(e).split())[:200]} Einrichtung erneut ausführen: {einrichten}')
    punkt('Gesichtserkennung (Captions weichen dem Gesicht aus)', plattform.gesichter_da(), f'Ohne sie setzt du die Lage der Captions von Hand (reel.json -> anpassung.captions.center). Beheben: {einrichten}', muss=False)
    try:
        import grafik; fehlt = grafik.renderer_da()
    except Exception as e: fehlt = f'Der Grafik-Renderer ließ sich nicht prüfen ({e}).'
    punkt('Grafik-Renderer (Animationen, Filme ohne Kamera)', not fehlt, fehlt or '', muss=False)
    frei = shutil.disk_usage(ROOT).free / 1e9; punkt(f'Freier Speicher ({frei:.0f} GB)', frei >= 5, 'Unter 5 GB frei: Ein Schnitt braucht Platz für Zwischendateien. Alte Exporte oder Videos auslagern.', muss=False)
    if hart: print(f"NICHT BEREIT: {', '.join(hart)}"); sys.exit(1)
    print('BEREIT' + (f" (eingeschränkt: {', '.join(weich)})" if weich else ''))


def selbsttest():
    """Frisches Test-Reel von Null bis zur Abnahme, ohne DaVinci. Prüfung = die des alten Selbsttests (ohne dessen Aufräumen in DaVinci)."""
    try:   # den Grafik-Renderer gleich am Anfang prüfen, damit alles Fehlende auf einmal gemeldet wird (er kommt im Test selbst erst spät oder gar nicht dran)
        import grafik; fehlt = grafik.renderer_da()
        if fehlt: print('WARNUNG: ' + fehlt, flush=True)
    except Exception: pass
    fl = [a for a in ('--stil', '--quer', '--quadrat') if a in sys.argv]; rid = 'engine-selbsttest' + ''.join(fl).replace('--', '-'); env = {'SELBSTTEST_ID': rid}; r = ['--reel', rid]
    d = ROOT / 'reels' / rid; laeuft = ROOT / 'reels' / f'.{rid}.laeuft'   # Laufzeichen vor Schritt 1: ein abgebrochener Lauf bleibt als eigener erkennbar (Audit B3)
    if d.exists():   # nur der eigene, früher erzeugte Testordner (Kennzeichen-Datei), nie ein echtes Reel
        if not (d / 'ENGINE-SELBSTTEST').exists() and not laeuft.exists(): raise SystemExit(f'{d} existiert und ist kein Engine-Selbsttest. Nichts gelöscht.')
        for q in [d, *d.rglob('*')]:   # freigegebene Versionen eines früheren Testlaufs sind schreibgeschützt
            if not q.is_symlink(): os.chmod(q, q.stat().st_mode | 0o200)
        shutil.rmtree(d)
    steps = [('Testmaterial erzeugen', 'selftest.py', ['create'] + fl), ('Mediencheck und Ton', '01_extract_audio.py', r), ('Transkript', '02_transcribe.py', r),
             ('Schnittplan', 'selftest.py', ['plan'] + fl), ('Pausenschnitt', '05_build_cutlist.py', r), ('Neustart-Prüfung', '06_restart_guard.py', r),
             ('Ton vorbereiten', '07_adobe_selects.py', r), ('Tonbereinigung (lokal)', '08b_local_enhance.py', r), ('Einatmer', '08c_breath_trim.py', r),
             ('Dialog und Lautheit', '10_prepare_audio.py', r), ('Rohschnitt (Engine)', 'durchlauf.py', ['rohschnitt'] + r + ['Selbsttest - Rohschnitt V1']),
             ('Planung, Endmix, Render, Abnahme (Engine)', 'durchlauf.py', ['fertig'] + r + ['Selbsttest-V1'])]
    t0 = time.time(); laeuft.parent.mkdir(parents=True, exist_ok=True); laeuft.write_text('Selbsttest läuft (engine/durchlauf.py).\n')
    for i, (title, script, a) in enumerate(steps, 1):
        print(f'==> [{i}/{len(steps) + 1}] {title}', flush=True); t1 = time.time()
        run(script, *a, env=env)
        if i == 1: (d / 'ENGINE-SELBSTTEST').write_text('Von engine/durchlauf.py selbsttest erzeugt. Darf beim nächsten Lauf gelöscht werden.\n'); laeuft.unlink(missing_ok=True)
        print(f'    {time.time() - t1:.0f} s', flush=True)
    print(f'==> [{len(steps) + 1}/{len(steps) + 1}] Ergebnis prüfen ({time.time() - t0:.0f} s bis hier)', flush=True)
    code = ('import sys; sys.argv = ["selftest.py", "check"] + %r; import selftest; selftest.cleanup = lambda: None; selftest.check()' % fl)
    sys.exit(subprocess.run([sys.executable, '-c', code], cwd=PIPE, env={**os.environ, **env}).returncode)


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    if (sys.argv[1:] or [''])[0] == 'bereit': bereit(); sys.exit(0)   # prüft die Lizenz selbst und meldet sie zusammen mit allem anderen
    import lizenz; lizenz.pruefen()
    {'rohschnitt': rohschnitt, 'fertig': fertig, 'korrektur': korrektur, 'standbilder': standbilder, 'selbsttest': selbsttest}.get((sys.argv[1:] or [''])[0], lambda: sys.exit(__doc__))()
