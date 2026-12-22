"""Render-Engine ohne DaVinci (v0.6, 18.11.2026).

Liest dieselben Dateien, die bisher DaVinci zusammengesetzt hat, und rendert das Video direkt mit ffmpeg:
  versions/<V>/edit/prepared-<mode>.json   Schnitt (Shots, Quell-Frames, Lage in der Timeline)
  versions/<V>/edit/visuals.json           Zoom pro Shot, Captions, Hook-Text, Look, Titel-Zeitpunkt
  versions/<V>/edit/EDIT-PLAN.frozen.json  Titel-Texte
  versions/<V>/audio/...                   fertiger Ton (Dialog-Master bzw. Endmix aus Schritt 15)
  derived/matte-*/masks                    Personenmasken (Apple Vision, aus Schritt 12)

Stufen:
  rohschnitt   nur Schnitt + Dialog-Master (entspricht 16_render.py --entwurf nach Schritt 11)
  voll         Schnitt + Zoom + Titel hinter dem Kopf + Look (LUT) + Captions + Hook-Text + Endmix

Noch NICHT enthalten (siehe engine/STAND.md): Stabilisierung, Bewegungsunschärfe am Titel.

Aufruf: zsh pipeline/run ../engine/render.py --reel <id> [--version V1] [--stufe rohschnitt|voll] [--entwurf] [--von F --bis F] <ausgabe.mp4>
"""
import json, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parents[1]
import os
sys.path.insert(0, str(ROOT / 'pipeline')); import plattform as _P; FFMPEG, FFPROBE = _P.ff('ffmpeg'), _P.ff('ffprobe')   # eine Stelle für alle Teile (pipeline/plattform.ff), ES_FFMPEG_DIR gilt überall
# An Reel 26-10-2026 gegen den DaVinci-Export vermessen: Text+ setzt Helvetica etwas enger und kleiner als libass.
CAL = {'tracking_em': 0.006, 'size_factor': 0.94, 'shadow_blur_factor': 0.5, 'dy_em': 0.035,
       # Karten-Einfahrt, am Selbsttest-Reel vermessen: Fusion zeigt die Bewegung ein Bild später; Unschärfe = halbes Bild Belichtung
       'entry_delay': 1, 'shutter': 0.5, 'blur_samples': 13}


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def here(p):
    """Absolute Pfade aus älteren Läufen (anderer Ablageort des Pakets) auf diesen Ordner umbiegen."""
    p = Path(p)
    if p.exists():
        return p
    parts = p.parts
    for anchor in ('reels', 'Videos', 'assets', 'eigene'):
        if anchor in parts:
            q = ROOT.joinpath(*parts[parts.index(anchor):])
            if q.exists():
                return q
    raise SystemExit(f'Datei nicht gefunden: {p}')


def esc(p):
    return str(p).replace('\\', '/').replace(':', '\\:').replace("'", "\\'").replace(',', '\\,').replace('[', '\\[').replace(']', '\\]')


def ease(p, tangent):
    """Wie pipeline/12 lua_keys: Bezier mit waagerechten Tangenten (slow-fast-slow). x(u) wird per root() nach u aufgelöst, y(u) = 3u²-2u³."""
    a1, a2, a3 = 3 * tangent, 3 - 9 * tangent, 6 * tangent - 2
    return f"(st(1,root({a1:.5f}*ld(0)+{a2:.5f}*ld(0)*ld(0)+{a3:.5f}*ld(0)*ld(0)*ld(0)-clip({p},0,1),1))*0+3*ld(1)*ld(1)-2*ld(1)*ld(1)*ld(1))"


def ease_wert(p, tangent):
    """Dieselbe Bezier-Kurve wie ease(), als Zahl: x(u) = p per Bisektion nach u auflösen, y(u) = 3u²-2u³."""
    p = min(max(p, 0.0), 1.0); a1, a2, a3 = 3 * tangent, 3 - 9 * tangent, 6 * tangent - 2; lo, hi = 0.0, 1.0
    for _ in range(40):
        u = (lo + hi) / 2
        if a1 * u + a2 * u * u + a3 * u ** 3 < p: lo = u
        else: hi = u
    return 3 * u * u - 2 * u ** 3


_ROTZOOM = None
def rotate_kann_zoom():
    """Der mitgelieferte ffmpeg-Build trägt einen kleinen Patch (verkauf/ffmpeg-lgpl/rotate-zoom.patch): Der LGPL-Filter rotate kennt
    einen Zoomfaktor. Damit ist der Zoom so schnell wie früher mit perspective. Fehlt der Patch (fremdes ffmpeg), rechnet v360."""
    global _ROTZOOM
    if _ROTZOOM is None:
        _ROTZOOM = 'zoom factor' in subprocess.run([FFMPEG, '-hide_banner', '-h', 'filter=rotate'], capture_output=True, text=True).stdout
    return _ROTZOOM


def zoom_filter(work, name, zs, W, H, fps, interp='cubic'):
    """Zoom um die Bildmitte, subpixelgenau und ohne GPL-Filter: v360 flach -> flach, der Bildwinkel wird pro Bild per Befehl gesetzt
    (tan(Winkel/2) teilt sich durch den Zoomfaktor). Ersetzt seit 19.11.2026 den Filter perspective (nur unter GPL erhältlich);
    gemessen 99 % Bildgleichheit dazu. zs = Zoomfaktor je Ausgabebild. Liefert den Filtertext für die Kette."""
    import math
    ih = 40.0; th = math.tan(math.radians(ih / 2)); tv = th * H / W; iv = 2 * math.degrees(math.atan(tv)); f = work / f'{name}.cmd'
    wink = lambda t, z: 2 * math.degrees(math.atan(t / z))
    f.write_text('\n'.join(f"{max(0, (j - 0.5) / fps):.6f} v360@{name} h_fov {wink(th, z):.7f}, v360@{name} v_fov {wink(tv, z):.7f};" for j, z in enumerate(zs)) + '\n')
    return (f"sendcmd=f='{esc(f)}',v360@{name}=input=flat:output=flat:ih_fov={ih}:iv_fov={iv:.7f}:h_fov={wink(th, zs[0]):.7f}:v_fov={wink(tv, zs[0]):.7f}"
            f":interp={interp}:w={W}:h={H}")


def ass_time(frame, fps):
    cs = max(0, round(frame / fps * 100)); return f'{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}'


ASS_HEAD = ['[Script Info]', 'ScriptType: v4.00+', 'YCbCr Matrix: None', 'PlayResX: {W}', 'PlayResY: {H}', 'WrapStyle: 2', 'ScaledBorderAndShadow: yes', '', '[V4+ Styles]',
            'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
            'Style: T,{font},{size:.1f},&H00{bgr},&H00FFFFFF,&H00000000,&H00000000,{bold},0,0,0,100,100,0,0,1,0,0,5,0,0,0,1',
            '', '[Events]', 'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text']


def text_events(txt, t0, t1, cx, cy, size, st, k):
    """Text mit weichem Schatten darunter (wie Text+ + Blur in DaVinci). Laufweite inline, im Style greift sie bei libass nicht."""
    sh = st['shadow']; off = sh.get('offset_down_px', sh.get('offset_px', 0)) * k
    cy += CAL['dy_em'] * size; fsp = size * ((st.get('spacing', 1) - 1) + CAL['tracking_em']); a = f'{round((1 - sh["alpha"]) * 255):02X}'; t = txt.replace('\n', '\\N')
    return [f"Dialogue: 0,{t0},{t1},T,,0,0,0,,{{\\pos({cx:.1f},{cy + off:.1f})\\1c&H000000&\\1a&H{a}&\\blur{sh['blur'] * k * CAL['shadow_blur_factor']:.1f}\\fsp{fsp:.2f}}}{t}",
            f'Dialogue: 1,{t0},{t1},T,,0,0,0,,{{\\pos({cx:.1f},{cy:.1f})\\fsp{fsp:.2f}}}{t}']


def ass_file(path, W, H, st, size, events):
    r, g, b = (round(c * 255) for c in st.get('color', (1, 1, 1)))
    head = [l.format(W=W, H=H, font=st['font'], size=size, bgr=f'{b:02X}{g:02X}{r:02X}', bold=-1 if 'bold' in st.get('style', '').lower() else 0) for l in ASS_HEAD]
    Path(path).write_text('\n'.join(head + events) + '\n', encoding='utf-8')


def fit_title(text, T, SZ, BW=1080, BH=1920):
    """Wie pipeline/12 fit_title: Titel so groß, dass er in die Safe-Box passt (Raum 1080 x 1920 bzw. 1920 x 1080)."""
    (SX0, SX1), (SY0, _) = SZ['box_px']['x'], SZ['box_px']['y']; size, cy = T['size'], T['center_y']
    est = len(text) * size * BW * SZ['title_char_em'] * T['spacing'] / 0.9; maxw = min(SZ['glass_word_max_width_px'], 2 * min(BW / 2 - SX0, SX1 - BW / 2))
    if est > maxw: size *= maxw / est
    if (1 - cy) * BH - SZ['title_half_height_em'] * size * BW < SY0 + 20:
        cy = 1 - (SY0 + 20 + SZ['title_half_height_em'] * size * BW) / BH
    return size, cy


def ton_datei(reel, V, mode, voll):
    """Endmix (voll) bzw. Dialog-Master. Bildkopie (durchlauf.py korrektur): beides gehört der Quellversion, außer diese Version hat einen
    eigenen Endmix (wie pipeline/common: audio_read, sound_dir)."""
    vroot = reel / 'versions'; ved = vroot / V / 'edit'; vau = vroot / V / 'audio'
    tj = json.loads((ved / 'timeline.json').read_text()) if (ved / 'timeline.json').exists() else {}
    av, sv = tj.get('audio_version'), tj.get('sound_version') or tj.get('audio_version')
    mix = vau / 'sounddesign' / 'final-mix-master.wav'
    if not mix.exists() and sv: mix = vroot / sv / 'audio' / 'sounddesign' / 'final-mix-master.wav'
    return mix if voll and mix.exists() else (vroot / av / 'audio' if av else vau) / f'roughcut-{mode}' / 'dialogue-master-24.wav'


def hevc_da():
    """Ob dieser Rechner das fertige Video wirklich als HEVC schreibt (manche Windows-Rechner haben keinen HEVC-Encoder, dann ist es H.264)."""
    sys.path.insert(0, str(ROOT / 'pipeline')); import plattform; return plattform.encoder('hevc', 35, FFMPEG)[1].startswith('hevc')


def zusammen(out, work, teile, f_von, frames, fps, audio, hevc):
    """Fertig gerenderte Bildteile ohne Neukodierung aneinanderhängen und den Ton einmal dazulegen. Prüft die Bildzahl."""
    liste = work / 'teile.txt'; liste.write_text(''.join(f"file '{str(Path(t).resolve()).replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'\n" for t in teile))
    subprocess.run([FFMPEG, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(liste), '-ss', f'{f_von / fps:.6f}', '-t', f'{frames / fps:.6f}', '-i', str(audio),
                    '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', *(['-tag:v', 'hvc1'] if hevc and hevc_da() else []), '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-movflags', '+faststart', str(out)], check=True)
    got = int(subprocess.run([FFPROBE, '-v', 'error', '-count_packets', '-select_streams', 'v:0', '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', str(out)], capture_output=True, text=True).stdout.strip() or 0)
    if got != frames:
        out.unlink(missing_ok=True); raise SystemExit(f'Zusammenfügen ergab {got} statt {frames} Bilder.')


# ---------- Teil-Render: jeder Satz wird einzeln gerendert und aufbewahrt; beim nächsten Mal rechnet nur neu, was sich geändert hat ----------
def _sig(p):
    """Kurzer Fingerabdruck einer Datei oder Bildfolge: Inhalt bei kleinen Dateien, sonst Größe; bei Ordnern Namen, Größen und drei Stichproben."""
    import hashlib
    p = Path(p)
    if p.is_file():
        n = p.stat().st_size; return f'{n}:' + (hashlib.sha1(p.read_bytes()).hexdigest()[:12] if n < 8_000_000 else str(int(p.stat().st_mtime)))
    if p.is_dir():
        fs = sorted(x for x in p.iterdir() if x.is_file()); h = hashlib.sha1(''.join(f'{x.name}{x.stat().st_size}' for x in fs).encode())
        for x in ([fs[0], fs[len(fs) // 2], fs[-1]] if fs else []): h.update(x.read_bytes()[:400_000])
        return f'd{len(fs)}:{h.hexdigest()[:12]}'
    return 'fehlt'


MZ = ''   # Namenszusatz der Personenmasken, setzt main()


def segment_plan(reel, shots, vis, beats, style, fixed, files, total, extra):
    """Teilt das Video an den Satzgrenzen und liefert je Teil (von, bis, fingerabdruck). In den Fingerabdruck geht alles ein, was das Bild
    dieses Teils bestimmt: Schnitt, Planung, Einblendungen samt ihrer Dateien, Stil, Regeln, Masken, Look, Programmstand."""
    import hashlib
    hier = Path(__file__).resolve().parent; prog = hashlib.sha1(b''.join((hier / n).read_bytes() for n in sorted(x.name for x in hier.iterdir() if x.stem in ('render', 'einblendungen')))).hexdigest()[:12]
    stil = hashlib.sha1(json.dumps({k: v for k, v in style.items() if k not in ('sound', '_changes', 'music')}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
    regeln = hashlib.sha1(json.dumps(fixed, sort_keys=True).encode()).hexdigest()[:12]; cache = {}
    def datei(x):
        if x not in cache: cache[x] = _sig(x)
        return cache[x]
    def pfade(o, out):   # alle Dateien und Bildfolgen, die in der Planung genannt sind
        if isinstance(o, dict): [pfade(v, out) for v in o.values()]
        elif isinstance(o, list): [pfade(v, out) for v in o]
        elif isinstance(o, str) and 2 < len(o) < 400 and ('/' in o or '.' in o):
            for q in (reel / o, Path(o)):
                try:
                    z = q.parent if '%' in q.name else q
                    if z.exists() and (z.is_file() or '%' in q.name): out.add(str(z)); break
                except OSError: pass
    grenzen = sorted({s['record_in'] for i, s in enumerate(shots) if i == 0 or shots[i - 1]['take'] != s['take']} | {0}); grenzen = [g for g in grenzen if g < total] + [total]
    hook = sorted((reel / 'derived' / 'text').glob('hook-*.png'), key=lambda q: q.stat().st_mtime); out = []
    for a, b in zip(grenzen, grenzen[1:]):
        drin = [s for s in shots if s['record_in'] < b and s['record_in'] + s['video_src_out'] - s['video_src_in'] > a]; teile = {'bereich': [a, b], 'prog': prog, 'stil': stil, 'regeln': regeln, 'extra': extra, 'shots': [], 'quer': []}
        ps = set()
        for s in drin:
            v = vis.get(s['shot'], {}); teile['shots'].append([{k: s.get(k) for k in ('shot', 'take', 'clip', 'video_src_in', 'video_src_out', 'record_in')}, v, beats.get(s['take'])]); pfade(v, ps); pfade(beats.get(s['take']), ps)
            ps.add(str(files[s['clip']])); m = reel / 'derived' / (f"matte-{s['clip']}-{s['video_src_in']}-{s['video_src_out'] - s['video_src_in']}" + MZ) / 'masks'
            if m.is_dir(): ps.add(str(m))
            if v.get('lut'):
                import einblendungen as _E; ps.add(str(_E.lut_pfad(v['lut'])))
        for v in vis.values():   # was über Satzgrenzen hinweg im Bild liegt: Hook-Text, Übergänge, Keyword-Stacks, Caption-Bilder
            en = v.get('engine') or {}; ht = v.get('hook_text'); tr = en.get('transition')
            if ht and ht['frames'][0] < b and ht['frames'][1] > a: teile['quer'].append(['hook', ht, datei(str(hook[-1])) if hook else None])
            if tr and tr['start'] < b and tr['start'] + tr['frames'] > a: teile['quer'].append(['tr', tr]); pfade(tr, ps)
            for st in en.get('stacks', []):
                if st['frames'][0] < b and st['frames'][1] > a: teile['quer'].append(['stack', st]); pfade(st, ps)
            for c in en.get('caption_pngs', []):
                if c[0] < b and c[1] > a: teile['quer'].append(['cap', c]); pfade(c, ps)
        teile['dateien'] = sorted((x, datei(x)) for x in ps)
        out.append((a, b, hashlib.sha1(json.dumps(teile, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:20]))
    return out


def in_segmenten(out, work, reel, segs, fps, audio, total):
    """Fehlende Sätze rendern (nur Bild), vorhandene aus dem Zwischenspeicher nehmen, alles zusammenfügen. Liefert (neu, gesamt, sekunden)."""
    lager = reel / 'derived' / 'segmente'; lager.mkdir(parents=True, exist_ok=True); skip = {'--von', '--bis', '--arbeit'}; a = sys.argv[1:]; basis = []; i = 0
    while i < len(a):
        if a[i] in skip: i += 2; continue
        if not a[i].endswith('.mp4') and a[i] != '--segmente': basis.append(a[i])
        i += 1
    t0 = time.time(); teile = []; neu = 0; meld = []
    for n, (v0, v1, h) in enumerate(segs):
        f = lager / f'{h}.mp4'
        if not f.exists():
            tmp = lager / f'.{h}.teil.mp4'; tmp.unlink(missing_ok=True); neu += 1
            pr = subprocess.run([sys.executable, __file__, *basis, '--ohne-ton', '--von', str(v0), '--bis', str(v1), '--arbeit', str(work / f'seg-{n:02d}'), str(tmp)], capture_output=True, text=True)
            if pr.returncode or not tmp.exists(): raise SystemExit(f'Teil {n + 1} ({v0}-{v1}) fehlgeschlagen:\n{(pr.stdout + pr.stderr)[-2000:]}')
            m_ = [l for l in pr.stdout.splitlines() if l.startswith('NICHT GERENDERT')]; meld += m_
            if m_: tmp.replace(work / f'seg-{n:02d}.mp4'); f = work / f'seg-{n:02d}.mp4'   # unvollständig gerenderte Teile nicht aufbewahren
            else: tmp.replace(f)
        else: os.utime(f)   # zuletzt benutzt
        teile.append(f)
    zusammen(out, work, teile, 0, total, fps, audio, True)
    alt = sorted(lager.glob('*.mp4'), key=lambda q: q.stat().st_mtime); gross = sum(q.stat().st_size for q in alt)   # Zwischenspeicher klein halten: höchstens 3 GB, die ältesten zuerst weg
    for q in alt:
        if gross <= 3_000_000_000 or q in teile: break
        gross -= q.stat().st_size; q.unlink()
    for m in dict.fromkeys(meld): print(m)
    return neu, len(segs), time.time() - t0


def main():
    reel_id = arg('--reel'); stufe = arg('--stufe', 'voll'); draft = '--entwurf' in sys.argv; mode = arg('--mode', 'enhanced')
    out = Path([a for a in sys.argv[1:] if a.endswith('.mp4')][-1]).expanduser()
    if out.exists():
        raise SystemExit(f'{out} existiert schon, neuen Namen wählen.')
    work = Path(arg('--arbeit') or out.parent / (out.stem + '-arbeit')); work.mkdir(parents=True, exist_ok=True)
    reel = ROOT / 'reels' / reel_id; V = arg('--version') or (reel / 'versions' / 'CURRENT').read_text().strip()
    ved = reel / 'versions' / V / 'edit'; cfg = json.loads((reel / 'reel.json').read_text())
    global MZ; import einpassen as _ep; MZ = _ep.masken_zusatz(cfg)   # Personenmasken bei zugeschnittenem Material (siehe engine/einpassen.py)
    plan = json.loads((ved / f'prepared-{mode}.json').read_text()); shots = plan['shots']; fps = plan['fps']; total = plan['frames']
    f_von, f_bis = int(arg('--von', 0)), int(arg('--bis', total)); frames = f_bis - f_von
    import os
    media = here(cfg['media_dir']); files = {c['name']: media / c['file'] for c in cfg['clips']}
    probe = json.loads(subprocess.run([FFPROBE, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,pix_fmt', '-of', 'json',
                                       str(files[shots[0]['clip']])], capture_output=True, text=True, check=True).stdout)['streams'][0]
    full = probe['pix_fmt'].startswith('yuvj')
    fit_src = (probe['width'], probe['height'])
    voll = stufe == 'voll'
    eplan = reel / 'engine' / V / 'visuals.engine.json'   # eigene Planung (engine/plan.py) hat Vorrang vor der aus dem DaVinci-Weg
    vis = {v['shot']: v for v in json.loads((eplan if eplan.exists() else ved / 'visuals.json').read_text())} if voll else {}
    style = json.loads((ved / 'style-profile.frozen.json').read_text()) if (ved / 'style-profile.frozen.json').exists() else json.loads((ROOT / 'config' / 'style-profile.json').read_text())
    fixed = json.loads((ROOT / 'config' / 'fixed-rules.json').read_text())
    import einblendungen as E, einblendungen as EIN   # E wird weiter unten als Zählvariable für die Karten-Einfahrt benutzt, deshalb der zweite Name
    R = E.rahmen(cfg, files[shots[0]['clip']], style, fixed); style, SZ, W, H, BW, BH = R['STYLE'], R['SZ'], R['W'], R['H'], R['BW'], R['BH']
    k = min(W, H) / 1080; import einpassen; _a = einpassen.ausschnitt(cfg) or ({'x': 0.5, 'y': 0.5} if W == H and einpassen.anders(*fit_src, W, H) else None)   # gewähltes Format passt nicht zu den Clips: zuschneiden statt stauchen (1:1 immer)
    fit = [] if fit_src == (W, H) and not _a else [einpassen.filter(W, H, _a), 'setsar=1'] if _a else [f'scale={W}:{H}:flags=lanczos', 'setsar=1']; tangent = style.get('cards', {}).get('entry_tangent', 0.45)
    beats = {b['take']: b for b in json.loads((ved / 'EDIT-PLAN.frozen.json').read_text())['beats']} if voll and (ved / 'EDIT-PLAN.frozen.json').exists() else {}
    per_take = {}
    for s in shots: per_take[s['take']] = per_take.get(s['take'], 0) + 1

    lang = os.name == 'nt' and len(shots) > 150   # Windows: ein Eingang je Schnitt, ab rund 280 Schnitten über 32.767 Zeichen Befehlszeile; dann in Teilen (auf Windows ungeprüft)
    if ('--segmente' in sys.argv or lang) and voll and not draft and arg('--von') is None and arg('--bis') is None and len({s['take'] for s in shots}) > 1:
        segs = segment_plan(reel, shots, vis, beats, style, fixed, files, total, [W, H, fps, 'line', bool(full), sorted(CAL.items()), *([cfg['ausschnitt']] if cfg.get('ausschnitt') else [])])
        audio = ton_datei(reel, V, mode, True); neu, n, dt = in_segmenten(out, work, reel, segs, fps, audio, total)
        print(f'FERTIG {out.name}: {total} Frames ({total / fps:.1f} s) in {dt:.0f} s, Stufe {stufe}, {neu} von {n} Sätzen neu gerendert, Ton {audio.name}'); return
    inputs, graph, labels, n_in, skipped = [], [], [], 0, []
    MW, MH = (720, 720) if W == H else (1280, 720) if W > H else (720, 1280)   # Größe der Personenmasken aus Apple Vision
    ZOOM_INTERP = 'line'   # 'line' ist ein Drittel schneller als 'cubic' und lag gegen DaVinci gleichauf (0,957 zu 0,956, 19.11.2026)
    for s in shots:
        a, b = s['video_src_in'], s['video_src_out']; r0 = s['record_in']; dur = b - a; r1 = r0 + dur
        lo, hi = max(r0, f_von), min(r1, f_bis)
        if hi <= lo:
            continue
        off, d = lo - r0, hi - lo; cam = n_in
        inputs += ['-ss', f'{(a + off - 0.4) / fps:.6f}', '-t', f'{(d + 2) / fps:.6f}', '-i', str(files[s['clip']])]; n_in += 1
        chain = [f'[{cam}:v]trim=end_frame={d}', 'setpts=PTS-STARTPTS', *fit]; persp = None
        v = vis.get(s['shot'], {})
        if voll:
            z0, z1 = v.get('zoom', [1, 1])
            if abs(z0 - 1) > 1e-6 or abs(z1 - 1) > 1e-6:
                weich = per_take[s['take']] == 1   # ein Shot pro Take: weich (Bezier); sonst linear über die Schnitte
                if rotate_kann_zoom():   # schnell: Zoomfaktor als Ausdruck pro Bild im gepatchten Filter rotate (n zählt ab 0)
                    pz = f'((n+{off})/{max(1, dur - 1)})'; ez = ease(pz, tangent) if weich else f'clip({pz},0,1)'
                    persp = lambda tag, w=W, h=H, z=f"rotate=a=0:bilinear=1:zoom='{z0}+({z1 - z0:.6f})*{ez}'": z
                else:
                    zs = [z0 + (z1 - z0) * (ease_wert((j + off) / max(1, dur - 1), tangent) if weich else min(1, (j + off) / max(1, dur - 1))) for j in range(d)]
                    persp = lambda tag, zs=zs, w=W, h=H: zoom_filter(work, f"z{cam}{tag}", zs, w, h, fps, ZOOM_INTERP)
                chain.append(persp('k'))
        lab = f'v{cam}'; en = v.get('engine') or {}
        if en.get('split'):   # 50/50: Sprecher oben, Gesicht mittig in der oberen Hälfte (wie pipeline/12 SplitCamera)
            z, fy = en['split']['zoom'], en['split']['face_y']; yz = 960 + (fy - 960) * z; dyp = round((yz - 480) / 1920 * H)
            chain.append(f'scale={round(W * z / 2) * 2}:{round(H * z / 2) * 2}:flags=bicubic,crop={W}:{H}:(iw-{W})/2:(ih-{H})/2+{dyp},setsar=1')
        if en.get('camera_shift_y'):   # Demo oben: Sprecher rutscht nach unten
            sy = round(-en['camera_shift_y'] * H); chain.append(f'crop={W}:{H - sy}:0:0,pad={W}:{H}:0:{sy}:black')
        title = (v.get('title') or (beats.get(s['take']) or {}).get('title')) if voll and v.get('title_local') else None
        if title:
            T = style['title_behind_head']; masks = reel / 'derived' / (f"matte-{s['clip']}-{a}-{dur}" + MZ) / 'masks'
            if not (masks / f'mask-{dur - 1:04d}.png').exists():
                skipped.append(f"Shot {s['shot']}: Titel '{title['text']}' ohne Personenmaske ({masks.parent.name}), ausgelassen"); title = None
        if title:
            size, cy = (title['size'], title['center_y']) if 'size' in title else fit_title(title['text'], T, SZ, BW, BH); st_f, rf = v['title_local'][0], T['rise_frames']
            R = round(T['rise_from'] * H); ty = (1 - cy) * H
            ta = work / f"titel-{s['shot']:02d}.ass"; tp = work / f"titel-{s['shot']:02d}.png"
            ass_file(ta, W, H + R, T, size * BW * k * CAL['size_factor'], text_events(title['text'], ass_time(0, fps), ass_time(30, fps), W / 2, ty + R, size * BW * k, T, k))
            subprocess.run([FFMPEG, '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c=black@0.0:s={W}x{H + R}:d=1,format=rgba', '-vf', f"ass='{esc(ta)}':alpha=1", '-frames:v', '1', str(tp)], check=True)
            wt, wb = max(0, round((1 - cy - .06 - .17) * H)), min(H, round((1 - cy - .06 + .17) * H))   # „TitleRevealWall“: der Titel steigt hinter einer unsichtbaren Kante auf
            dy = f"({R}*(1-{ease(f'((n+{off}-{st_f})/{rf})', tangent)}))"
            ti, mi = n_in, n_in + 1
            inputs += ['-loop', '1', '-framerate', str(fps), '-t', f'{(d + 2) / fps:.6f}', '-i', str(tp),
                       '-framerate', str(fps), '-start_number', str(off), '-i', str(masks / 'mask-%04d.png')]; n_in += 2
            graph.append(','.join(chain) + f'[c{cam}];[c{cam}]split[bg{cam}][fg{cam}]')
            graph.append(f"[{ti}:v]format=rgba,crop=w={W}:h={H}:x=0:y='{R}-{dy}',crop={W}:{wb - wt}:0:{wt},trim=end_frame={d},setpts=PTS-STARTPTS[t{cam}]")
            graph.append(f'[bg{cam}][t{cam}]overlay=0:{wt}:format=auto[g{cam}]')
            graph.append(f"[{mi}:v]trim=end_frame={d},setpts=PTS-STARTPTS,format=gray{',' + persp('m', w=MW, h=MH) if persp else ''},scale={W}:{H}[m{cam}]")
            graph.append(f'[fg{cam}][m{cam}]alphamerge[p{cam}];[g{cam}][p{cam}]overlay=0:0:format=auto,format=yuv420p[{lab}]')
        else:
            graph.append(','.join(chain) + (',format=yuv420p' if voll else '') + f'[{lab}]')
        if voll:   # Look nur auf der Kamera, Einblendungen liegen ungegradet darüber (wie die getrennten Spuren in DaVinci)
            lut = v.get('lut'); cur = f'g{cam}'
            graph.append(f"[{lab}]scale=in_color_matrix=bt709:in_range={'full' if full else 'tv'},format=rgb24" + EIN.look_filter(lut, v.get('grade'), f'c{cam}') + f'[{cur}]')
            toff = en.get('take_offset', 0) + off   # Frame im Take, an dem dieser Ausschnitt beginnt
            bhd = en.get('behind'); masks = reel / 'derived' / (f"matte-{s['clip']}-{a}-{dur}" + MZ) / 'masks'
            if bhd and not (masks / f'mask-{dur - 1:04d}.png').exists():
                skipped.append(f"Shot {s['shot']}: Bild hinter dem Kopf ohne Personenmaske ({masks.parent.name}), ausgelassen"); bhd = None
            if bhd:   # Bild steigt hinter dem Sprecher auf: Kamera, darüber das Bild, darüber der Sprecher per Maske (Bild bleibt ungegradet)
                y = str(bhd['y'])
                if bhd.get('rise'): y = f"{bhd['y']}+{bhd['rise_px']}*(1-{ease(f'((n+{off}-{bhd['rise'][0]})/{bhd['rise'][1] - bhd['rise'][0]})', tangent)})"
                inputs += ['-loop', '1', '-framerate', str(fps), '-t', f'{(d + 2) / fps:.6f}', '-i', str(reel / bhd['file']),
                           '-framerate', str(fps), '-start_number', str(off), '-i', str(masks / 'mask-%04d.png')]
                graph.append(f"[{cur}]split[ha{cam}][hb{cam}];[{n_in}:v]trim=end_frame={d},setpts=PTS-STARTPTS,format=rgba[hi{cam}];[ha{cam}][hi{cam}]overlay=x={bhd['x']}:y='{y}':format=rgb,format=rgb24[ho{cam}]")
                graph.append(f"[{n_in + 1}:v]trim=end_frame={d},setpts=PTS-STARTPTS,format=gray{',' + persp('h', w=MW, h=MH) if persp else ''},scale={W}:{H}[hm{cam}];[hb{cam}][hm{cam}]alphamerge[hp{cam}];"
                             f"[ho{cam}][hp{cam}]overlay=0:0:format=rgb,format=rgb24[gh{cam}]"); cur = f'gh{cam}'; n_in += 2
            if en.get('broll'):
                inputs += ['-framerate', str(fps), '-start_number', str(toff), '-i', str(reel / en['broll']['seq'])]
                graph.append(f'[{n_in}:v]trim=end_frame={d},setpts=PTS-STARTPTS,format=rgba[b{cam}];[{cur}][b{cam}]overlay=0:0:format=rgb:eof_action=repeat,format=rgb24[gb{cam}]'); cur = f'gb{cam}'; n_in += 1
            c = en.get('card')
            if c:
                if c['seq']: inputs += ['-framerate', str(fps), '-start_number', str(toff), '-i', str(reel / c['file'])]
                else: inputs += ['-loop', '1', '-framerate', str(fps), '-t', f'{(d + 2) / fps:.6f}', '-i', str(reel / c['file'])]
                kin = f'k{cam}'; graph.append(f'[{n_in}:v]trim=end_frame={d},setpts=PTS-STARTPTS,format=rgba[{kin}]'); n_in += 1
                E = 0
                if not c.get('instant'):   # Einfahrt von der Seite mit Bewegungsunschärfe: mehrere Zwischenstände pro Bild gemittelt (wie MotionBlur in Fusion)
                    e0, e1 = c['entry']; E = min(d, max(0, e1 + CAL['entry_delay'] + 2 - toff)); N = CAL['blur_samples']
                if E:   # die ersten E Bilder: N Zwischenstände der fahrenden Karte fertig aufs Bild gesetzt und gemittelt (keine Alpha-Rechnung nötig)
                    graph.append(f'[{kin}]split[ka{cam}][kb{cam}];[kb{cam}]trim=end_frame={E},split={N}' + ''.join(f'[ks{cam}_{i}]' for i in range(N)))
                    graph.append(f'[{cur}]split[ga{cam}][gb{cam}];[gb{cam}]trim=end_frame={E},split={N}' + ''.join(f'[gs{cam}_{i}]' for i in range(N)))
                    for i in range(N):
                        dt = (i / (N - 1) - .5) * CAL['shutter']
                        x = f"{c['x']}+{c['side'] * W}*(1-{ease(f'((n+{toff - e0 - CAL['entry_delay'] + dt:.4f})/{e1 - e0})', tangent)})"
                        graph.append(f"[gs{cam}_{i}][ks{cam}_{i}]overlay=x='{x}':y={c['y']}:format=rgb,format=rgb24[kp{cam}_{i}]")
                    graph.append(''.join(f'[kp{cam}_{i}]' for i in range(N)) + f'mix=inputs={N},format=rgb24[km{cam}]')
                    if E < d:
                        graph.append(f"[ga{cam}]trim=start_frame={E},setpts=PTS-STARTPTS[gr{cam}];[ka{cam}]trim=start_frame={E},setpts=PTS-STARTPTS[kr{cam}];"
                                     f"[gr{cam}][kr{cam}]overlay=x={c['x']}:y={c['y']}:format=rgb:eof_action=repeat,format=rgb24[ko{cam}];[km{cam}][ko{cam}]concat=n=2:v=1:a=0[gk{cam}]")
                    else:
                        graph.append(f'[ga{cam}]nullsink;[ka{cam}]nullsink;[km{cam}]null[gk{cam}]')
                else:
                    graph.append(f"[{cur}][{kin}]overlay=x={c['x']}:y={c['y']}:format=rgb:eof_action=repeat,format=rgb24[gk{cam}]")
                cur = f'gk{cam}'
            mo = en.get('motion')
            if mo:   # fertige Animation (PNG-Folge) über dem Bild, auf Wunsch mit demselben Look wie die Kamera
                inputs += ['-framerate', str(fps), '-start_number', str(toff), '-i', str(reel / mo['seq'])]
                look = EIN.look_filter(lut, v.get('grade'), f'm{cam}') if mo.get('apply_grade') else ''
                graph.append(f'[{n_in}:v]trim=end_frame={d},setpts=PTS-STARTPTS,scale={W}:{H}:flags=lanczos,format=rgba{look}[mo{cam}];[{cur}][mo{cam}]overlay=0:0:format=rgb:eof_action=repeat,format=rgb24[gm{cam}]'); cur = f'gm{cam}'; n_in += 1
            lab = cur
        labels.append(f'[{lab}]')
    graph.append(''.join(labels) + f'concat=n={len(labels)}:v=1:a=0[cut]'); last = 'cut'

    if voll:
        for b in beats.values():
            if any(b.get(key) for key in ('card', 'broll', 'behind', 'motion')) and not any(v.get('engine') for v in vis.values() if v['take'] == b['take']):
                skipped.append(f"Take {b['take']}: Einblendung fehlt in der Planung (erst engine/plan.py laufen lassen)")
        cap = style['captions']; size = cap['size_px_at_1080'] * k; ev = []
        rec_out = {s['shot']: s['record_in'] + s['video_src_out'] - s['video_src_in'] for s in shots}
        for v in vis.values():
            cs = v.get('captions') or []; cc = (v.get('engine') or {}).get('caption_center') or cap['center']; cx = cc[0] * W; cyc = (1 - cc[1]) * H
            if (v.get('engine') or {}).get('caption_pngs') or style['captions'].get('social'): continue   # Caption-Stil als PNG: kommt weiter unten als eigene Bildspur
            for i, (f0, txt) in enumerate(cs):
                f1 = (cs[i + 1][0] if i + 1 < len(cs) else rec_out[v['shot']]) - f_von; f0 = max(f0 - f_von, 0)
                if isinstance(txt, dict): continue
                if txt.strip() and f1 > f0: ev += text_events(txt, ass_time(f0, fps), ass_time(f1, fps), cx, cyc, size, cap, k)
        if ev:
            ca = work / 'captions.ass'; ass_file(ca, W, H, cap, size * CAL['size_factor'], ev)
            graph.append(f"[{last}]ass='{esc(ca)}'[capped]"); last = 'capped'
        # Caption-Stile als PNG: eine durchgehende Bildspur aus den einzelnen Bildern (jedes genau so viele Frames, wie es steht), Lücken transparent
        segs = sorted((max(c[0], f_von), min(c[1], f_bis), c[2]) for v in vis.values() for c in (v.get('engine') or {}).get('caption_pngs', []) if min(c[1], f_bis) > max(c[0], f_von))
        if segs:
            blank = work / 'leer.png'; subprocess.run([FFMPEG, '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=black@0.0:s={W}x{H},format=rgba', '-frames:v', '1', str(blank)], check=True)
            track, pos = [], f_von
            for c0, c1, png in segs:
                c0 = max(c0, pos)
                if c0 > pos: track.append((c0 - pos, blank))
                if c1 > c0: track.append((c1 - c0, reel / png)); pos = c1
            if pos < f_bis: track.append((f_bis - pos, blank))
            labs = []
            for i, (n, png) in enumerate(track):
                inputs += ['-framerate', str(fps), '-i', str(png)]
                graph.append(f'[{n_in}:v]scale={W}:{H},format=rgba,loop=loop={n - 1}:size=1:start=0,setpts=N/FRAME_RATE/TB,trim=end_frame={n}[cp{i}]'); labs.append(f'[cp{i}]'); n_in += 1
            graph.append(''.join(labs) + f'concat=n={len(labs)}:v=1:a=0[ctrack];[{last}][ctrack]overlay=0:0:format=rgb:eof_action=pass,format=rgb24[pcap]'); last = 'pcap'
        for v in vis.values():   # Keyword-Stacks: PNG-Folge ab ihrem Startbild
            for j, st in enumerate((v.get('engine') or {}).get('stacks', [])):
                s0, s1 = max(st['frames'][0], f_von), min(st['frames'][1], f_bis)
                if s1 <= s0: continue
                inputs += ['-framerate', str(fps), '-start_number', str(s0 - st['frames'][0]), '-i', str(reel / st['seq'])]; nm = f"st{v['shot']}_{j}"
                graph.append(f"[{n_in}:v]scale={W}:{H},format=rgba,tpad=start={s0 - f_von}:start_mode=clone[{nm}];[{last}][{nm}]overlay=0:0:format=rgb:eof_action=pass:enable='between(n,{s0 - f_von},{s1 - f_von - 1})',format=rgb24[o{nm}]")
                last = f'o{nm}'; n_in += 1
        for v in vis.values():
            ht = v.get('hook_text')
            if ht:
                pngs = sorted((reel / 'derived' / 'text').glob('hook-*.png'), key=lambda p: p.stat().st_mtime)
                h0, h1 = max(ht['frames'][0], f_von) - f_von, min(ht['frames'][1], f_bis) - f_von
                if pngs and h1 > h0:
                    inputs += ['-loop', '1', '-framerate', str(fps), '-t', f'{frames / fps:.3f}', '-i', str(pngs[-1])]
                    graph.append(f"[{n_in}:v]scale={W}:{H}[hook];[{last}][hook]overlay=0:0:enable='between(n,{h0},{h1 - 1})':format=auto[hooked]"); last = 'hooked'; n_in += 1
    for v in vis.values():   # Transition (Clip auf Schwarz) im Modus Screen über allem, volle Deckung genau auf dem Schnitt
        tr = (v.get('engine') or {}).get('transition')
        if tr and tr['start'] < f_bis and tr['start'] + tr['frames'] > f_von:
            skip = max(0, f_von - tr['start']); inputs += ['-i', str(reel / tr['file'])]; nm = f"tr{v['shot']}"
            graph.append(f"[{n_in}:v]trim=start_frame={skip},setpts=N/({fps})/TB,scale={W}:{H},format=gbrp,tpad=start={max(0, tr['start'] - f_von)}:stop=-1:start_mode=add:stop_mode=add:color=black[{nm}];"
                         f"[{last}]format=gbrp[b{nm}];[b{nm}][{nm}]blend=all_mode=screen:shortest=1[o{nm}]"); last = f'o{nm}'; n_in += 1
    graph.append(f'[{last}]scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[vout]')

    audio = ton_datei(reel, V, mode, voll)
    sys.path.insert(0, str(ROOT / 'pipeline')); import plattform   # Encoder je Rechner: Apple-Hardware auf dem Mac, sonst Grafikkarte oder Windows selbst
    enc = plattform.encoder('h264', 12, FFMPEG) if draft or not voll else plattform.encoder('hevc', 35 if k > 1 else 12, FFMPEG)
    (work / 'filtergraph.txt').write_text(';\n'.join(graph))
    ton = '--ohne-ton' not in sys.argv   # Teil-Render fürs parallele Rechnen: nur Bild, der Ton kommt beim Zusammenfügen
    cmd = [FFMPEG, '-v', 'error', '-y', *inputs, *(['-ss', f'{f_von / fps:.6f}', '-t', f'{frames / fps:.6f}', '-i', str(audio)] if ton else []),
           '-/filter_complex', str(work / 'filtergraph.txt'), '-map', '[vout]', *(['-map', f'{n_in}:a:0'] if ton else []), '-frames:v', str(frames), '-r', str(fps), *enc,
           '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv',
           *(['-c:a', 'aac', '-b:a', '256k', '-ar', '48000'] if ton else []), '-movflags', '+faststart', str(out)]
    t0 = time.time(); subprocess.run(cmd, check=True)
    for m in dict.fromkeys(skipped): print('NICHT GERENDERT:', m)
    print(f'FERTIG {out.name}: {frames} Frames ({frames / fps:.1f} s) in {time.time() - t0:.0f} s, Stufe {stufe}, Ton {audio.name}')


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import lizenz; lizenz.pruefen()
    main()
