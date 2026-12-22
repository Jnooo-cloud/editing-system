"""Fertigen Schnitt als Projekt für ein Schnittprogramm ausgeben (24.11.2026, Version 1.3).

Schreibt nach Videos/<Name>/Export/<Titel> <V> Projekt/:
  <Titel> <V>.xml       Final-Cut-7-XML (xmeml 5): lesen Premiere Pro und DaVinci Resolve direkt
  <Titel> <V>.fcpxml    FCPXML 1.9 für Final Cut Pro (DaVinci liest es auch)
  <Titel> <V>.srt       Captions als Untertitel, im Programm editierbar
  Medien/               alles, worauf das Projekt zeigt: Originalclips (als harte Verknüpfung, kostet keinen Platz), bereinigter Dialog,
                        Sounds, Musik, Look (.cube) und die Einblendungen als durchsichtige Videos (ProRes 4444)
  projekt.json          dieselbe Zeitleiste als einfache Liste (für die Rücklese-Prüfung und zum Nachsehen)
  LIES-MICH.txt         was auf welcher Spur liegt und was das Format nicht trägt

Spuren:  V1 Kamera (Schnitte auf den Originalclips, Zoom als Keyframes)   V2 Grafik (Titel, Karten, B-Roll, Animationen)   V3 Text (Captions, Hook-Text)
         A1/A2 Originalton der Schnitte, überlappend im Wechsel (stumm geschaltet)   A3 bereinigter Dialog   A4 Sounds   A5 Musik

Die durchsichtigen Ebenen entstehen ohne zweiten Bildweg: Das Programm rendert die Einblendungen mit der normalen Engine einmal über
Weiß und einmal über Schwarz (statt der Kamera eine Farbfläche) und rechnet daraus die Deckkraft. Rohmaterial wird nur gelesen.

Aufruf:  zsh pipeline/run ../engine/projekt_export.py --reel <id> [V<n>] [--ohne-ebenen] [--ohne-originale] [--ziel <Ordner>]
         zsh pipeline/run ../engine/projekt_export.py verbinden "<Projektordner>"      nach dem Verschieben: Pfade in XML und FCPXML neu setzen
         zsh pipeline/run ../engine/projekt_export.py pruefen "<Projektordner>"        XML zurücklesen und gegen projekt.json vergleichen
"""
import json, os, re, shutil, subprocess, sys, time
from pathlib import Path
from urllib.parse import quote, unquote
from xml.sax.saxutils import escape
attr = lambda s: escape(str(s), {'"': '&quot;'})   # Wert in einem XML-Attribut: auch das Anführungszeichen maskieren (Dateiname mit " machte das FCPXML ungültig)

HIER = Path(__file__).resolve().parent; ROOT = HIER.parent
sys.path.insert(0, str(HIER))
sys.path.insert(0, str(ROOT / 'pipeline')); import plattform as _P; FFMPEG, FFPROBE = _P.ff('ffmpeg'), _P.ff('ffprobe')   # eine Stelle für alle Teile (pipeline/plattform.ff), ES_FFMPEG_DIR gilt überall
WIN = os.name == 'nt'


def ort(p):
    """Pfade, die der Nutzer nennt, gelten auch relativ zum Paketordner (pipeline/run wechselt den Arbeitsordner)."""
    p = Path(p).expanduser()
    return p if p.is_absolute() or p.exists() or not (ROOT / p).exists() else ROOT / p


def run(*a, **k):
    return subprocess.run([str(x) for x in a], capture_output=True, text=True, **k)


def hier(p):
    """Absolute Pfade aus älteren Läufen (anderer Ablageort des Pakets) auf diesen Ordner umbiegen."""
    p = Path(p)
    if p.exists(): return p
    parts = p.parts
    for anker in ('reels', 'Videos', 'assets', 'eigene'):
        if anker in parts:
            q = ROOT.joinpath(*parts[parts.index(anker):])
            if q.exists(): return q
    return p


def probe(f):
    """Maße einer Mediendatei: Breite, Höhe (gedreht berücksichtigt), Bilder, Sekunden, Tonkanäle, Abtastrate."""
    d = json.loads(run(FFPROBE, '-v', 'error', '-show_entries', 'stream=codec_type,width,height,r_frame_rate,nb_frames,channels,sample_rate,duration:stream_side_data=rotation:format=duration', '-of', 'json', f).stdout or '{}')
    o = {'breite': 0, 'hoehe': 0, 'kanaele': 0, 'rate': 48000, 'sekunden': float((d.get('format') or {}).get('duration') or 0), 'video': False}
    for s in d.get('streams', []):
        if s['codec_type'] == 'video' and not o['video']:
            w, h = s['width'], s['height']
            if any(abs(int(x.get('rotation', 0))) == 90 for x in s.get('side_data_list', [])): w, h = h, w
            o.update(breite=w, hoehe=h, video=True)
        elif s['codec_type'] == 'audio' and not o['kanaele']:
            o.update(kanaele=int(s.get('channels') or 2), rate=int(s.get('sample_rate') or 48000))
    return o


def takt(fps):
    """(timebase, ntsc, zaehler, nenner): 29,97 -> (30, True, 1001, 30000); 30 -> (30, False, 1, 30)."""
    for tb in (24, 30, 60, 48, 120):
        if abs(fps - tb * 1000 / 1001) < 0.01: return tb, True, 1001, tb * 1000
    tb = round(fps); return tb, False, 1, tb


def url(p):
    p = Path(p).resolve().as_posix()
    return 'file://localhost' + quote(p if p.startswith('/') else '/' + p)


# ---------- Zeitleiste aus den Dateien der Version zusammentragen ----------
def zeitleiste(reel_id, V=None, mode='enhanced'):
    reel = ROOT / 'reels' / reel_id
    if not (reel / 'reel.json').exists(): raise SystemExit(f'Reel nicht gefunden: {reel_id}')
    V = V or (reel / 'versions' / 'CURRENT').read_text().strip(); ved = reel / 'versions' / V / 'edit'
    if not (ved / f'prepared-{mode}.json').exists(): raise SystemExit(f'Version {V} hat keinen fertigen Schnitt (prepared-{mode}.json fehlt). Erst rendern.')
    cfg = json.loads((reel / 'reel.json').read_text()); plan = json.loads((ved / f'prepared-{mode}.json').read_text()); shots = plan['shots']; fps = float(plan['fps']); total = int(plan['frames'])
    media = hier(cfg['media_dir']); files = {c['name']: media / c['file'] for c in cfg['clips']}
    eplan = reel / 'engine' / V / 'visuals.engine.json'; vf = eplan if eplan.exists() else ved / 'visuals.json'
    vis = {v['shot']: v for v in json.loads(vf.read_text())} if vf.exists() else {}
    style = json.loads((ved / 'style-profile.frozen.json').read_text()) if (ved / 'style-profile.frozen.json').exists() else json.loads((ROOT / 'config' / 'style-profile.json').read_text())
    fixed = json.loads((ROOT / 'config' / 'fixed-rules.json').read_text())
    import einblendungen as E
    R = E.rahmen(cfg, files[shots[0]['clip']], style, fixed); W, H = R['W'], R['H']
    import render
    dialog = render.ton_datei(reel, V, mode, False); mix = render.ton_datei(reel, V, mode, True)
    sp = ved / 'sound-plan.json'; tj = json.loads((ved / 'timeline.json').read_text()) if (ved / 'timeline.json').exists() else {}
    if not sp.exists() and (tj.get('sound_version') or tj.get('audio_version')): sp = reel / 'versions' / (tj.get('sound_version') or tj['audio_version']) / 'edit' / 'sound-plan.json'
    sound = json.loads(sp.read_text()) if sp.exists() else {}
    ex = json.loads((ved / 'exports.json').read_text()) if (ved / 'exports.json').exists() else {}
    if isinstance(ex, list): ex = ex[-1] if ex else {}
    titel = (ex.get('timeline') or f"{cfg.get('title', reel_id)}-{V}")
    Z = {'reel': reel_id, 'version': V, 'titel': titel, 'fps': fps, 'bilder': total, 'breite': W, 'hoehe': H, 'video': [], 'ton': [], 'captions': [], 'luts': [],
         '_': {'reel': reel, 'ved': ved, 'vis': vis, 'vf': vf, 'cfg': cfg, 'files': files, 'style': R['STYLE'], 'mode': mode, 'export_dir': hier(cfg.get('export_dir') or media / 'Export')}}
    kam = []; luts = set()
    for s in shots:
        f = files[s['clip']]; n = s['video_src_out'] - s['video_src_in']; v = vis.get(s['shot'], {}); z = v.get('zoom') or [1, 1]; en = v.get('engine') or {}
        lage = None
        if en.get('split'): lage = {'art': 'geteilt', 'zoom': en['split']['zoom'], 'gesicht_y': en['split']['face_y']}
        elif en.get('camera_shift_y'): lage = {'art': 'verschoben', 'dy': round(-en['camera_shift_y'], 4)}
        kam.append({'datei': str(f), 'name': f.name, 'von': s['record_in'], 'bis': s['record_in'] + n, 'quelle_von': s['video_src_in'], 'quelle_bis': s['video_src_out'], 'take': s['take'], 'shot': s['shot'],
                    'zoom': [float(z[0]), float(z[1])], 'lage': lage, 'text': s.get('asr', '')})
        if v.get('lut'): luts.add(v['lut'])
    Z['video'].append({'name': 'Kamera', 'clips': kam})
    orig = [[], []]; letzte = [-1, -1]
    for s in shots:   # Originalton: so lang, wie der Satz im Ton wirklich läuft (mit Vorlauf und Ausklang), deshalb überlappen sich Nachbarn
        f = files[s['clip']]; a0 = s.get('src_in_frame', s['video_src_in']); n = s.get('audio_frames') or s['video_src_out'] - s['video_src_in']; r0 = max(0, s['record_in'] + a0 - s['video_src_in'])
        t = 0 if r0 >= letzte[0] else 1
        if r0 < letzte[t]: r0, a0, n = letzte[t], a0 + letzte[t] - r0, n - (letzte[t] - r0)
        if n <= 0: continue
        orig[t].append({'datei': str(f), 'name': f.name, 'von': r0, 'bis': r0 + n, 'quelle_von': a0, 'quelle_bis': a0 + n, 'take': s['take']}); letzte[t] = r0 + n
    Z['ton'].append({'name': 'Originalton A', 'stumm': True, 'clips': orig[0]})
    Z['ton'].append({'name': 'Originalton B', 'stumm': True, 'clips': orig[1]})
    Z['ton'].append({'name': 'Dialog bereinigt', 'stumm': False, 'clips': [{'datei': str(dialog), 'name': 'Dialog bereinigt.wav', 'von': 0, 'bis': total, 'quelle_von': 0, 'quelle_bis': total}] if dialog.exists() else []})
    cues = []
    for c in sound.get('cues', []):
        f = hier(c['file'])
        if f.exists(): cues.append({'datei': str(f), 'name': f"Sound {c['name']}.wav", 'von': int(c['frame']), 'bis': int(c['frame']) + int(c['frames']), 'quelle_von': 0, 'quelle_bis': int(c['frames']), 'art': c.get('kind', '')})
    Z['ton'].append({'name': 'Sounds', 'stumm': False, 'clips': sorted(cues, key=lambda c: c['von'])})
    mus = mix.parent / 'music.wav'
    Z['ton'].append({'name': 'Musik', 'stumm': False, 'clips': [{'datei': str(mus), 'name': 'Musik.wav', 'von': 0, 'bis': total, 'quelle_von': 0, 'quelle_bis': total}] if sound.get('music') and mus.exists() else []})
    rec_out = {s['shot']: s['record_in'] + s['video_src_out'] - s['video_src_in'] for s in shots}
    for v in sorted(vis.values(), key=lambda v: v['shot']):
        cs = v.get('captions') or []
        for i, c in enumerate(cs):
            f0, txt = c[0], c[1]; f1 = cs[i + 1][0] if i + 1 < len(cs) else rec_out.get(v['shot'], f0)
            if isinstance(txt, dict): txt = txt.get('text') or ' '.join(str(w) for w in txt.get('words', [])) if isinstance(txt.get('words'), list) else txt.get('text', '')
            if str(txt).strip() and f1 > f0: Z['captions'].append({'von': int(f0), 'bis': int(f1), 'text': str(txt).strip()})
    import einblendungen as _E
    for l in sorted(luts):
        try: Z['luts'].append(str(_E.lut_pfad(l)))
        except (SystemExit, Exception): pass
    return Z


# ---------- Durchsichtige Ebenen: Einblendungen über Weiß und über Schwarz rendern, daraus die Deckkraft ----------
GRAFIK = ('card', 'broll', 'motion', 'behind', 'transition', 'split', 'camera_shift_y')
TEXT = ('caption_pngs', 'stacks', 'caption_center')


def ebenen_plan(vis):
    """Teilt die Planung in zwei Fassungen: nur Grafik (Titel, Karten, B-Roll, Animationen, Übergänge) und nur Text (Captions, Hook-Text, Keyword-Stacks).
    Look und Farbe entfallen (die Kamera ist hier eine Farbfläche). Zoom bleibt nur dort, wo eine Personenmaske mitlaufen muss."""
    g, t = [], []
    for v in sorted(vis.values(), key=lambda v: v['shot']):
        en = v.get('engine') or {}; maske = bool(v.get('title_local') or en.get('behind'))
        a = {k: x for k, x in v.items() if k not in ('lut', 'grade', 'captions', 'hook_text', 'engine')}; a['captions'] = []
        a['engine'] = {k: x for k, x in en.items() if k not in ('caption_pngs', 'stacks')}
        if not maske: a['zoom'] = [1, 1]
        b = {k: x for k, x in v.items() if k in ('shot', 'take', 'captions', 'hook_text')}; b['zoom'] = [1, 1]
        b['engine'] = {k: x for k, x in en.items() if k in TEXT or k == 'take_offset'}
        g.append(a); t.append(b)
    hat_g = any(v.get('title_local') or any((v.get('engine') or {}).get(k) for k in GRAFIK if k not in ('split', 'camera_shift_y')) for v in vis.values())
    hat_t = any(v.get('hook_text') or any(str(c[1]).strip() if not isinstance(c[1], dict) else True for c in (v.get('captions') or [])) or (v.get('engine') or {}).get('caption_pngs') or (v.get('engine') or {}).get('stacks') for v in vis.values())
    return {'Grafik': g if hat_g else None, 'Text': t if hat_t else None}


def verknuepfen(quelle, ziel):
    """Ordner oder Datei ohne Kopie in den Arbeitsordner hängen (Windows: Verbindung für Ordner, harte Verknüpfung oder Kopie für Dateien)."""
    quelle, ziel = Path(quelle), Path(ziel)
    try: os.symlink(quelle, ziel, target_is_directory=quelle.is_dir()); return
    except OSError: pass
    if quelle.is_dir():
        if run('cmd', '/c', 'mklink', '/J', ziel, quelle).returncode: shutil.copytree(quelle, ziel)
    else:
        try: os.link(quelle, ziel)
        except OSError: shutil.copy2(quelle, ziel)


def loesen(p):
    """Arbeitsordner entfernen, ohne den Verknüpfungen zu folgen."""
    p = Path(p)
    if not p.exists() and not p.is_symlink(): return
    for x in list(p.iterdir()):
        if x.is_symlink() or (WIN and x.is_dir() and os.path.realpath(x) != str(x.absolute())):
            try: x.unlink()
            except OSError: os.rmdir(x)
        elif x.is_dir(): loesen(x)
        else: x.unlink()
    p.rmdir()


def schattenordner(Z, arbeit, name, vis_neu, farbe):
    """Ein zweiter Paketordner aus Verknüpfungen: gleiche Dateien, aber eigene Planung und statt der Clips eine Farbfläche. Das Original bleibt unberührt."""
    I = Z['_']; reel, V = I['reel'], Z['version']; T = arbeit / f'{name}-{farbe}'; loesen(T); (T / 'reels').mkdir(parents=True)
    for n in ('config', 'pipeline', 'assets', 'eigene', 'tools', 'verkauf', 'motion'):
        if (ROOT / n).exists(): verknuepfen(ROOT / n, T / n)
    tr = T / 'reels' / Z['reel']; tr.mkdir()
    for x in reel.iterdir():
        if x.name not in ('reel.json', 'versions', 'engine'): verknuepfen(x, tr / x.name)
    (tr / 'versions' / V).mkdir(parents=True)
    for x in (reel / 'versions' / V).iterdir():
        if x.name != 'edit': verknuepfen(x, tr / 'versions' / V / x.name)
    for x in (reel / 'versions').iterdir():   # Ton kann einer anderen Version gehören (Bildkopie)
        if x.name != V and x.is_dir() and not x.name.startswith('.'): verknuepfen(x, tr / 'versions' / x.name)
    (tr / 'versions' / V / 'edit').mkdir()
    for x in (reel / 'versions' / V / 'edit').iterdir():
        if x.name != 'visuals.json': verknuepfen(x, tr / 'versions' / V / 'edit' / x.name)
    (tr / 'versions' / V / 'edit' / 'visuals.json').write_text(json.dumps(vis_neu, ensure_ascii=False))
    fl = T / 'flaeche'; fl.mkdir(); cfg = dict(I['cfg']); cfg['media_dir'] = str(fl)
    tb, ntsc, zn, nn = takt(Z['fps'])
    for c in cfg['clips']:
        q = I['files'][c['name']]; m = probe(q); ende = max((k['quelle_bis'] for k in Z['video'][0]['clips'] if k['datei'] == str(q)), default=30) / Z['fps'] + 3
        r = run(FFMPEG, '-v', 'error', '-y', '-f', 'lavfi', '-i', f"color=c={farbe}:s={m['breite']}x{m['hoehe']}:r={nn}/{zn}", '-t', f'{ende:.3f}', '-c:v', 'mpeg4', '-q:v', '2', '-g', '15', '-pix_fmt', 'yuv420p',
                '-color_range', 'tv', fl / c['file'])
        if r.returncode: raise SystemExit('Farbfläche ließ sich nicht schreiben:\n' + r.stderr[-800:])
    (tr / 'reel.json').write_text(json.dumps(cfg, ensure_ascii=False)); return T


def deckkraft(weiss, schwarz, ziel, bilder, name='Ebene'):
    """Aus demselben Bild über Weiß und über Schwarz ein Video mit Deckkraft: Deckkraft = 1 - (Weiß-Fassung - Schwarz-Fassung),
    Farbe = Schwarz-Fassung, durch die Deckkraft geteilt (ProRes 4444 erwartet gerade, nicht vormultiplizierte Deckkraft)."""
    teilen = r"if(y\,min(255\,x*255/y)\,0)"   # Farbe durch Deckkraft, als Tabelle gerechnet (der Filter unpremultiply ließ die Farbe hier unverändert)
    graph = ("[0:v]format=gbrp[w];[1:v]format=gbrp,split[b1][b2];[w][b1]blend=all_mode=difference,extractplanes=g,negate,"
             f"lut=y='clip((val-10)*255/235,0,255)',split[a1][a2];[a1]format=gbrp[ag];[b2][ag]lut2=c0='{teilen}':c1='{teilen}':c2='{teilen}'[c];[c][a2]alphamerge,format=yuva444p10le[v]")
    r = run(FFMPEG, '-v', 'error', '-y', '-i', weiss, '-i', schwarz, '-filter_complex', graph, '-map', '[v]', '-frames:v', bilder, '-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le',
            '-alpha_bits', '16', '-q:v', '11', '-vendor', 'apl0', '-an', ziel)
    if r.returncode or not Path(ziel).exists(): raise SystemExit(f'Ebene {name}: Deckkraft ließ sich nicht rechnen:\n{r.stderr[-1200:]}')


def _ebenen_warten(procs, Z, name, melde):
    for farbe, aus, pr in procs:
        o, _ = pr.communicate()
        if pr.returncode or not aus.exists():
            fehlt = sorted({m for m in re.findall(r"reels/[^/'\s]+/derived/([^/'\s]+)/f-%04d", o) if not (ROOT / 'reels' / Z['reel'] / 'derived' / m).is_dir()})
            if fehlt: raise SystemExit(f'Ebene {name}: Die Bilder der Einblendungen dieses Videos fehlen ({len(fehlt)} Stück, zum Beispiel {fehlt[0]}), wohl weil Arbeitsdateien aufgeräumt wurden. '
                                       'Erst das Video einmal neu rendern (gleiche Version), dann den Export wiederholen. Ohne Einblendungen geht es mit --ohne-ebenen.')
            raise SystemExit(f'Ebene {name} ({farbe}) ließ sich nicht rendern:\n{o[-1500:]}')
        for l in o.splitlines():
            if l.startswith('NICHT GERENDERT'): melde(f'  {name}: {l}')


def ebene_rendern(Z, arbeit, name, vis_neu, ziel, melde=print):
    """Eine Ebene als ProRes 4444 mit Deckkraft. Liefert Sekunden Rechenzeit."""
    t0 = time.time(); procs = []
    for farbe in ('white', 'black'):
        T = schattenordner(Z, arbeit, name, vis_neu, farbe); aus = arbeit / f'{name}-{farbe}.mp4'; aus.unlink(missing_ok=True)
        code = ("import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import render; render.ROOT = Path(sys.argv[2]); "
                "sys.argv = ['render.py', '--reel', sys.argv[3], '--version', sys.argv[4], '--stufe', 'voll', '--mode', sys.argv[5], '--ohne-ton', '--arbeit', sys.argv[7], sys.argv[6]]; render.main()")
        procs.append((farbe, aus, subprocess.Popen([sys.executable, '-c', code, str(HIER), str(T), Z['reel'], Z['version'], Z['_']['mode'], str(aus), str(arbeit / f'{name}-{farbe}-arbeit')],
                                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=str(ROOT))))
    try: _ebenen_warten(procs, Z, name, melde)
    finally:   # scheitert eine Fassung, läuft die andere nicht weiter, während aufgeräumt wird
        for _, _, pr in procs:
            if pr.poll() is None: pr.kill(); pr.wait()
    w, b = arbeit / f'{name}-white.mp4', arbeit / f'{name}-black.mp4'
    deckkraft(w, b, ziel, Z['bilder'], name)
    for x in (w, b): x.unlink(missing_ok=True)
    for farbe in ('white', 'black'): loesen(arbeit / f'{name}-{farbe}'); shutil.rmtree(arbeit / f'{name}-{farbe}-arbeit', ignore_errors=True)
    return time.time() - t0


# ---------- Dateien schreiben ----------
def srt(Z):
    def t(f):
        ms = round(f / Z['fps'] * 1000); return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'
    return ''.join(f"{i}\n{t(c['von'])} --> {t(c['bis'])}\n{c['text']}\n\n" for i, c in enumerate(Z['captions'], 1))


def _rate(tb, ntsc):
    return f"<rate><timebase>{tb}</timebase><ntsc>{'TRUE' if ntsc else 'FALSE'}</ntsc></rate>"


def xmeml(Z, medien):
    """Final-Cut-7-XML. medien: {Quelldatei: Datei im Medienordner}. Jede Datei wird einmal voll beschrieben, danach nur noch mit ihrer Kennung genannt."""
    tb, ntsc, _, _ = takt(Z['fps']); rate = _rate(tb, ntsc); W, H = Z['breite'], Z['hoehe']; bekannt = {}; info = {}; zaehler = [0]
    def datei(q, video):
        z = medien[q]
        if z in bekannt: return f'<file id="{bekannt[z]}"/>'
        fid = bekannt[z] = f'datei-{len(bekannt) + 1}'; m = info.setdefault(z, probe(z)); n = max(1, round(m['sekunden'] * Z['fps']))
        med = (f"<video><samplecharacteristics>{rate}<width>{m['breite']}</width><height>{m['hoehe']}</height><anamorphic>FALSE</anamorphic><pixelaspectratio>square</pixelaspectratio>"
               f"<fielddominance>none</fielddominance></samplecharacteristics></video>" if m['video'] else '')
        if m['kanaele']: med += f"<audio><samplecharacteristics><depth>16</depth><samplerate>{m['rate']}</samplerate></samplecharacteristics><channelcount>{m['kanaele']}</channelcount></audio>"
        return (f'<file id="{fid}"><name>{escape(Path(z).name)}</name><pathurl>{escape(url(z))}</pathurl>{rate}<duration>{n}</duration>'
                f'<timecode>{rate}<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode><media>{med}</media></file>')
    def clip(c, video, stumm=False, extra=''):
        zaehler[0] += 1; z = medien[c['datei']]; m = info.setdefault(z, probe(z)); n = max(1, round(m['sekunden'] * Z['fps']))
        return (f'<clipitem id="clip-{zaehler[0]}"><name>{escape(c.get("anzeige") or Path(z).name)}</name><enabled>{"FALSE" if stumm else "TRUE"}</enabled><duration>{n}</duration>{rate}'
                f'<start>{c["von"]}</start><end>{c["bis"]}</end><in>{c["quelle_von"]}</in><out>{c["quelle_bis"]}</out>{datei(c["datei"], video)}'
                + ('' if video else '<sourcetrack><mediatype>audio</mediatype><trackindex>1</trackindex></sourcetrack>') + extra + '</clipitem>')
    def bewegung(c):
        """Zoom und Lage als „Basic Motion“. 100 = Originalgröße des Clips; der Grundwert füllt das Bild, darauf liegt der Zoom."""
        m = info.setdefault(medien[c['datei']], probe(medien[c['datei']])); grund = 100 * max(W / max(1, m['breite']), H / max(1, m['hoehe'])); z0, z1 = c['zoom']; lage = c.get('lage') or {}; mitte = ''
        if lage.get('art') == 'geteilt':
            z0 *= lage['zoom']; z1 *= lage['zoom']; yz = 960 + (lage['gesicht_y'] - 960) * lage['zoom']; mitte = -(yz - 480) / 1920
        elif lage.get('art') == 'verschoben': mitte = lage['dy']
        if abs(z0 - 1) < 1e-6 and abs(z1 - 1) < 1e-6 and abs(grund - 100) < 0.01 and mitte == '': return ''
        keys = '' if abs(z0 - z1) < 1e-6 else (f'<keyframe><when>{c["quelle_von"]}</when><value>{grund * z0:.3f}</value></keyframe>'
                                               f'<keyframe><when>{c["quelle_bis"] - 1}</when><value>{grund * z1:.3f}</value></keyframe>')
        par = f'<parameter authoringApp="PremierePro"><parameterid>scale</parameterid><name>Scale</name><valuemin>0</valuemin><valuemax>1000</valuemax><value>{grund * z0:.3f}</value>{keys}</parameter>'
        if mitte != '': par += f'<parameter authoringApp="PremierePro"><parameterid>center</parameterid><name>Center</name><value><horiz>0</horiz><vert>{mitte:.5f}</vert></value></parameter>'
        return f'<filter><effect><name>Basic Motion</name><effectid>basic</effectid><effectcategory>motion</effectcategory><effecttype>motion</effecttype><mediatype>video</mediatype>{par}</effect></filter>'
    vspuren = ''
    for sp in Z['video']:
        if not sp['clips']: continue
        vspuren += '<track>' + ''.join(clip(c, True, extra=bewegung(c) if sp['name'] == 'Kamera' else '<compositemode>normal</compositemode>') for c in sp['clips']) + '<enabled>TRUE</enabled><locked>FALSE</locked></track>'
    aspuren = ''
    for sp in Z['ton']:
        if not sp['clips']: continue
        aspuren += '<track>' + ''.join(clip(c, False, stumm=sp.get('stumm', False)) for c in sp['clips']) + f'<enabled>{"FALSE" if sp.get("stumm") else "TRUE"}</enabled><locked>FALSE</locked></track>'
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="5"><sequence id="sequenz-1"><name>' + escape(Z['titel']) + f'</name><duration>{Z["bilder"]}</duration>{rate}'
            f'<timecode>{rate}<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode><in>-1</in><out>-1</out><media>'
            f'<video><format><samplecharacteristics>{rate}<width>{W}</width><height>{H}</height><anamorphic>FALSE</anamorphic><pixelaspectratio>square</pixelaspectratio><fielddominance>none</fielddominance>'
            f'</samplecharacteristics></format>{vspuren}</video>'
            f'<audio><numOutputChannels>2</numOutputChannels><format><samplecharacteristics><depth>16</depth><samplerate>48000</samplerate></samplecharacteristics></format>{aspuren}</audio>'
            '</media></sequence></xmeml>\n')


def fcpxml(Z, medien):
    """FCPXML 1.9: Kamera in der Hauptspur, alles andere als verbundene Clips am ersten Schnitt (Ebenen darüber, Ton darunter)."""
    tb, ntsc, zn, nn = takt(Z['fps']); W, H = Z['breite'], Z['hoehe']; t = lambda f: f'{int(f) * zn}/{nn}s' if f else '0s'; res = [f'<format id="r1" name="FFVideoFormat{W}x{H}p{tb}" frameDuration="{zn}/{nn}s" width="{W}" height="{H}"/>']; ids = {}
    def asset(q):
        z = medien[q]
        if z in ids: return ids[z]
        m = probe(z); rid = ids[z] = f'r{len(ids) + 2}'; n = max(1, round(m['sekunden'] * Z['fps']))
        res.append(f'<asset id="{rid}" name="{attr(Path(z).stem)}" start="0s" duration="{t(n)}" hasVideo="{1 if m["video"] else 0}" hasAudio="{1 if m["kanaele"] else 0}"'
                   + (' format="r1"' if m['video'] else '') + (f' audioSources="1" audioChannels="{m["kanaele"]}" audioRate="{m["rate"]}"' if m['kanaele'] else '')
                   + f'><media-rep kind="original-media" src="{attr(url(z).replace("file://localhost", "file://"))}"/></asset>'); return rid
    kam = Z['video'][0]['clips']; anker = kam[0]; verbunden = ''
    def rel(f): return t(anker['quelle_von'] + f - anker['von'])   # Zeit eines verbundenen Clips: in der Quellzeit des Ankers gezählt
    for lane, sp in enumerate(Z['video'][1:], 1):
        for c in sp['clips']:
            verbunden += f'<asset-clip ref="{asset(c["datei"])}" lane="{lane}" offset="{rel(c["von"])}" name="{attr(sp["name"])}" start="{t(c["quelle_von"])}" duration="{t(c["bis"] - c["von"])}"/>'
    lane = 0
    for sp in Z['ton']:
        if not sp['clips'] or sp['name'].startswith('Originalton'): continue
        lane -= 1
        for c in sp['clips']:
            verbunden += (f'<asset-clip ref="{asset(c["datei"])}" lane="{lane}" offset="{rel(c["von"])}" name="{attr(Path(medien[c["datei"]]).stem)}" start="{t(c["quelle_von"])}" duration="{t(c["bis"] - c["von"])}"'
                          f' audioRole="{"dialogue" if "Dialog" in sp["name"] else "music" if sp["name"] == "Musik" else "effects"}"/>')
    spine = ''; pos = 0
    for i, c in enumerate(kam):
        if c['von'] > pos: spine += f'<gap name="Lücke" offset="{t(pos)}" start="0s" duration="{t(c["von"] - pos)}"/>'
        z0, z1 = c['zoom']; tr = ''
        if abs(z0 - 1) > 1e-6 or abs(z1 - 1) > 1e-6:
            tr = (f'<adjust-transform><param name="scale"><keyframeAnimation><keyframe time="{t(c["quelle_von"])}" value="{z0:.4f} {z0:.4f}"/>'
                  f'<keyframe time="{t(c["quelle_bis"] - 1)}" value="{z1:.4f} {z1:.4f}"/></keyframeAnimation></param></adjust-transform>')
        spine += (f'<asset-clip ref="{asset(c["datei"])}" offset="{t(c["von"])}" name="{attr(Path(c["datei"]).stem)} Satz {c["take"]}" start="{t(c["quelle_von"])}" duration="{t(c["bis"] - c["von"])}" tcFormat="NDF">'
                  + tr + '<adjust-volume amount="-96dB"/>' + (verbunden if i == 0 else '') + '</asset-clip>'); pos = c['bis']
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n<fcpxml version="1.9"><resources>' + ''.join(res) + '</resources><library><event name="Autocut"><project name="'
            + attr(Z['titel']) + f'"><sequence format="r1" duration="{t(Z["bilder"])}" tcStart="0s" tcFormat="NDF" audioLayout="stereo" audioRate="48k"><spine>{spine}</spine></sequence></project></event></library></fcpxml>\n')


def lies_mich(Z, groesse, luecken):
    sek = Z['bilder'] / Z['fps']; sp = [f"V{i}  {s['name']} ({len(s['clips'])} Clips)" for i, s in enumerate(Z['video'], 1) if s['clips']]
    sp += [f"A{i}  {s['name']} ({len(s['clips'])} Clips{', stumm' if s.get('stumm') else ''})" for i, s in enumerate([s for s in Z['ton'] if s['clips']], 1)]
    return (f"{Z['titel']} als Projekt für dein Schnittprogramm\n{'=' * 60}\n\nLänge {sek:.1f} s, {Z['breite']} x {Z['hoehe']}, {Z['fps']:g} Bilder pro Sekunde, Ordner {groesse / 1e6:.0f} MB.\n\n"
            "Öffnen\n  Premiere Pro:     Datei > Importieren > die .xml wählen\n  DaVinci Resolve:  Datei > Importieren > Timeline > die .xml wählen\n  Final Cut Pro:    Ablage > Importieren > XML > die .fcpxml wählen\n\n"
            "Spuren\n  " + '\n  '.join(sp) + "\n\n"
            "Der Originalton liegt stumm dabei, damit du an den Schnitten nachziehen kannst. Was du hörst, ist der bereinigte Dialog.\n"
            "Captions und Hook-Text liegen als durchsichtiges Video auf der Text-Spur. Willst du sie im Programm ändern: Text-Spur ausschalten und die .srt als Untertitel importieren.\n"
            + ("Look: Die Kamera-Spur ist ohne Farbe. Den Look legst du als LUT auf die Kamera-Clips, die Datei liegt in Medien/.\n" if Z['luts'] else '')
            + "\nWas das Format nicht trägt\n  " + '\n  '.join(luecken) + "\n\n"
            "Ordner verschoben? Die Medien liegen alle in Medien/. Das Schnittprogramm fragt einmal nach dem Ordner, oder du lässt die Pfade neu setzen:\n"
            "  im Chat: „Verbinde das Projekt in <Ordner> neu“\n")


def exportieren(reel_id, V=None, ebenen=True, originale=True, ziel=None, melde=lambda *a: print(*a, flush=True)):
    Z = zeitleiste(reel_id, V); I = Z['_']; t0 = time.time()
    aus = Path(ziel) if ziel else I['export_dir'] / f"{Z['titel']} Projekt"; med = aus / 'Medien'; med.mkdir(parents=True, exist_ok=True); medien = {}; luecken = []
    def hinein(q, name, kopie=False):
        z = med / name
        if not z.exists():
            if kopie: shutil.copy2(q, z)
            else:
                try: os.link(q, z)
                except OSError: shutil.copy2(q, z)
        medien[str(q)] = str(z); return z
    for c in Z['video'][0]['clips']:
        if c['datei'] not in medien:
            if originale: hinein(c['datei'], c['name'])
            else: medien[c['datei']] = c['datei']
    for sp in Z['ton']:
        for c in sp['clips']:
            if c['datei'] not in medien: hinein(c['datei'], c['name'], kopie=True)
    for l in Z['luts']: hinein(l, Path(l).name, kopie=True)
    zeiten = {}
    if ebenen:
        arbeit = aus / '.arbeit'; arbeit.mkdir(exist_ok=True)
        try:
            for name, v in ebenen_plan(I['vis']).items():
                if v is None: continue
                z = med / f'Ebene {name}.mov'; z.unlink(missing_ok=True); melde(f'Ebene {name} wird gerendert (zweimal das ganze Video, das dauert etwa so lange wie zwei normale Render) ...')
                zeiten[name] = round(ebene_rendern(Z, arbeit, name, v, z, melde)); medien[str(z)] = str(z)
                Z['video'].append({'name': name, 'clips': [{'datei': str(z), 'name': z.name, 'von': 0, 'bis': Z['bilder'], 'quelle_von': 0, 'quelle_bis': Z['bilder']}]})
        finally:
            loesen(arbeit) if arbeit.exists() else None
    else: luecken.append('Ohne Ebenen exportiert: Captions, Titel, Karten und Grafiken fehlen im Projekt (Captions liegen als .srt bei).')
    if any(c['zoom'][0] != c['zoom'][1] for c in Z['video'][0]['clips']): luecken.append('Zooms sind Keyframes am Anfang und Ende jedes Schnitts und laufen gleichmäßig. Im fertigen Video laufen sie weich an und aus.')
    if any(c.get('lage') for c in Z['video'][0]['clips']): luecken.append('Geteiltes Bild: Lage und Größe der Kamera sind als Werte mitgegeben, aber in keinem Programm geprüft. Stimmt der Ausschnitt nicht, die Kamera-Clips von Hand schieben.')
    if any(v.get('title_local') or (v.get('engine') or {}).get('behind') for v in I['vis'].values()):
        luecken.append('Titel und Bilder hinter dem Kopf: Die Person ist in der Grafik-Ebene ausgespart, passend zum Zoom des fertigen Videos. Änderst du den Zoom, passt die Aussparung nicht mehr.')
    m0 = probe(Z['video'][0]['clips'][0]['datei'])
    if I['cfg'].get('ausschnitt') or abs(m0['breite'] / max(1, m0['hoehe']) - Z['breite'] / Z['hoehe']) > 0.01:
        luecken.append('Zuschnitt: Die Clips haben ein anderes Seitenverhältnis als das Video. Im Projekt füllen sie das Bild von der Mitte aus, ein eigens gewählter Ausschnitt ist nicht übertragen: Kamera-Clips im Programm nachschieben.')
    luecken.append('Look (Farbe) liegt nicht auf den Clips. Übergänge mit Lichteffekt sind in der Grafik-Ebene als helle Fläche angenähert.')
    luecken.append('Lautstärke-Fahrten des Endmix (Musik unter Sprache absenken) sind nicht als Keyframes dabei, die Spuren liegen mit ihrem Grundpegel.')
    return schreiben(Z, medien, aus, luecken, zeiten, t0)


def schreiben(Z, medien, aus, luecken=(), zeiten=None, t0=None):
    """XML, FCPXML, SRT, projekt.json und LIES-MICH in den Projektordner schreiben. medien: {Quelldatei: Datei, auf die das Projekt zeigt}."""
    aus = Path(aus); med = aus / 'Medien'; luecken = list(luecken); t0 = t0 or time.time()
    name = re.sub(r'[\\/:*?"<>|]', '-', Z['titel'])
    (aus / f'{name}.xml').write_text(xmeml(Z, medien), encoding='utf-8'); (aus / f'{name}.fcpxml').write_text(fcpxml(Z, medien), encoding='utf-8')
    if Z['captions']: (aus / f'{name}.srt').write_text(srt(Z), encoding='utf-8')
    P = {k: v for k, v in Z.items() if k != '_'}
    for sp in P['video'] + P['ton']:
        for c in sp['clips']: c['medium'] = Path(medien[c['datei']]).name if Path(medien[c['datei']]).parent == med else medien[c['datei']]
    P['luts'] = [Path(l).name for l in Z['luts']]; P['rechenzeit_ebenen_s'] = zeiten or {}; P['geschrieben'] = time.strftime('%Y-%m-%d %H:%M')
    (aus / 'projekt.json').write_text(json.dumps(P, ensure_ascii=False, indent=1), encoding='utf-8')
    groesse = sum(f.stat().st_size for f in aus.rglob('*') if f.is_file())
    (aus / 'LIES-MICH.txt').write_text(lies_mich(Z, groesse, luecken), encoding='utf-8')
    return {'ordner': str(aus), 'xml': str(aus / f'{name}.xml'), 'fcpxml': str(aus / f'{name}.fcpxml'), 'srt': str(aus / f'{name}.srt') if Z['captions'] else None, 'mb': round(groesse / 1e6), 'sekunden': round(Z['bilder'] / Z['fps'], 2),
            'spuren_video': [s['name'] for s in Z['video'] if s['clips']], 'spuren_ton': [s['name'] for s in Z['ton'] if s['clips']], 'rechenzeit_s': round(time.time() - t0), 'luecken': luecken}


# ---------- Zurücklesen: prüft, dass die XML dieselbe Zeitleiste beschreibt wie projekt.json ----------
def xml_lesen(pfad):
    """Liest eine xmeml-Datei in dieselbe einfache Form (Spuren mit Clips: von, bis, quelle_von, quelle_bis, medium)."""
    import xml.etree.ElementTree as ET
    seq = ET.parse(pfad).getroot().find('.//sequence'); dateien = {}; out = {'titel': seq.findtext('name'), 'bilder': int(seq.findtext('duration')), 'video': [], 'ton': []}
    sc = seq.find('media/video/format/samplecharacteristics'); out['breite'], out['hoehe'] = int(sc.findtext('width')), int(sc.findtext('height'))
    tb = int(seq.findtext('rate/timebase')); out['fps'] = tb * 1000 / 1001 if seq.findtext('rate/ntsc') == 'TRUE' else float(tb)
    for art, ziel in (('video', out['video']), ('audio', out['ton'])):
        for tr in seq.findall(f'media/{art}/track'):
            clips = []
            for ci in tr.findall('clipitem'):
                f = ci.find('file'); fid = f.get('id')
                if f.find('pathurl') is not None:
                    pf = unquote(f.findtext('pathurl').replace('file://localhost', '').replace('file://', ''))
                    dateien[fid] = pf[1:] if re.match(r'^/[A-Za-z]:/', pf) else pf   # Windows: /C:/… zurück zu C:/… (auf Windows ungeprüft)
                keys = [(int(k.findtext('when')), float(k.findtext('value'))) for p in ci.findall('filter/effect/parameter') if p.findtext('parameterid') == 'scale' for k in p.findall('keyframe')]
                clips.append({'von': int(ci.findtext('start')), 'bis': int(ci.findtext('end')), 'quelle_von': int(ci.findtext('in')), 'quelle_bis': int(ci.findtext('out')), 'pfad': dateien.get(fid), 'medium': Path(dateien.get(fid, '')).name,
                              'an': ci.findtext('enabled') != 'FALSE', 'zoom_keys': keys})
            ziel.append(clips)
    return out


def pruefen(ordner):
    """Vergleicht XML und projekt.json und prüft, dass jede genannte Datei da ist und lang genug. Liefert (Liste der Fehler, Kennzahlen)."""
    ordner = Path(ordner); P = json.loads((ordner / 'projekt.json').read_text()); x = xml_lesen(next(ordner.glob('*.xml'))); fehler = []
    if x['bilder'] != P['bilder']: fehler.append(f"Länge {x['bilder']} statt {P['bilder']} Bilder")
    if (x['breite'], x['hoehe']) != (P['breite'], P['hoehe']): fehler.append('Bildgröße weicht ab')
    for art, soll in (('video', [s for s in P['video'] if s['clips']]), ('ton', [s for s in P['ton'] if s['clips']])):
        ist = x[art]
        if len(ist) != len(soll): fehler.append(f'{art}: {len(ist)} Spuren statt {len(soll)}'); continue
        for sp, clips in zip(soll, ist):
            if len(clips) != len(sp['clips']): fehler.append(f"{sp['name']}: {len(clips)} Clips statt {len(sp['clips'])}"); continue
            for a, b in zip(sp['clips'], clips):
                if (a['von'], a['bis'], a['quelle_von'], a['quelle_bis']) != (b['von'], b['bis'], b['quelle_von'], b['quelle_bis']): fehler.append(f"{sp['name']}: Schnitt bei Bild {a['von']} weicht ab")
                if b['bis'] - b['von'] != b['quelle_bis'] - b['quelle_von']: fehler.append(f"{sp['name']}: Clip bei Bild {a['von']} ist in Quelle und Zeitleiste verschieden lang")
                f = Path(b['pfad'] or '')
                if not f.exists(): fehler.append(f"{sp['name']}: Datei fehlt: {f.name}"); continue
    for pf in {c['pfad'] for sp in x['video'] + x['ton'] for c in sp if c['pfad'] and Path(c['pfad']).exists()}:
        m = probe(pf); brauch = max(c['quelle_bis'] for sp in x['video'] + x['ton'] for c in sp if c['pfad'] == pf)
        if m['sekunden'] * x['fps'] + 1.5 < brauch: fehler.append(f"{Path(pf).name}: zu kurz ({m['sekunden']:.2f} s) für Bild {brauch}")
    kam = x['video'][0] if x['video'] else []
    if any(a['bis'] != b['von'] for a, b in zip(kam, kam[1:])): fehler.append('Kamera-Spur hat Lücken oder Überlappungen')
    return fehler, {'spuren_video': len(x['video']), 'spuren_ton': len(x['ton']), 'schnitte': len(kam), 'bilder': x['bilder'], 'zoom_keyframes': sum(len(c['zoom_keys']) for c in kam)}


def verbinden(ordner):
    """Nach dem Verschieben: alle Pfade in XML und FCPXML auf den Ordner Medien/ an seinem jetzigen Ort setzen."""
    ordner = Path(ordner).resolve(); med = ordner / 'Medien'; n = 0
    for f in list(ordner.glob('*.xml')) + list(ordner.glob('*.fcpxml')):
        s = f.read_text(encoding='utf-8')
        def neu(m):
            nonlocal n
            alt = unquote(m.group(2).replace('file://localhost', '').replace('file://', '')); z = med / Path(alt).name
            if not z.exists(): return m.group(0)
            n += 1; u = url(z); return m.group(1) + escape(u if 'localhost' in m.group(2) or f.suffix == '.xml' else u.replace('file://localhost', 'file://')) + m.group(3)
        s = re.sub(r'(<pathurl>)([^<]+)(</pathurl>)', neu, s); s = re.sub(r'(src=")([^"]+)(")', neu, s); f.write_text(s, encoding='utf-8')
    return n


def main():
    a = sys.argv[1:]
    if a and a[0] == 'verbinden':
        print(f'{verbinden(ort(a[1]))} Pfade neu gesetzt.'); return
    if a and a[0] == 'pruefen':
        fehler, k = pruefen(ort(a[1])); print(json.dumps(k, ensure_ascii=False)); print('\n'.join('FEHLER ' + f for f in fehler) or 'Rücklese-Prüfung bestanden.'); sys.exit(1 if fehler else 0)
    if '--reel' not in a: raise SystemExit(__doc__)
    reel = a[a.index('--reel') + 1]; V = next((x for x in a if re.fullmatch(r'V\d+', x)), None); ziel = a[a.index('--ziel') + 1] if '--ziel' in a else None
    if ziel and not Path(ziel).expanduser().is_absolute(): ziel = str(ROOT / ziel)
    r = exportieren(reel, V, ebenen='--ohne-ebenen' not in a, originale='--ohne-originale' not in a, ziel=ziel)
    fehler, k = pruefen(r['ordner'])
    print(f"FERTIG Projekt: {r['ordner']}\n  {r['sekunden']} s, {r['mb']} MB, Video-Spuren: {', '.join(r['spuren_video'])}; Ton-Spuren: {', '.join(r['spuren_ton'])}; Rechenzeit {r['rechenzeit_s']} s")
    print('  Rücklese-Prüfung: ' + ('bestanden' if not fehler else '; '.join(fehler)) + f" ({k['schnitte']} Schnitte, {k['zoom_keyframes']} Zoom-Keyframes)")
    for l in r['luecken']: print('  Hinweis:', l)
    if fehler: sys.exit(1)


if __name__ == '__main__':
    import lizenz; lizenz.pruefen()
    main()
