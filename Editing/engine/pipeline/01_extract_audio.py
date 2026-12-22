"""Schritt 1: Mediencheck + Ton extrahieren.

Mediencheck (feste Technik-Regel): Jeder Kameraclip bekommt vor dem Schnitt eine Entscheidung:
  ok         direkt verwendbar (konstante Reel-Framerate, gleiches Format wie das Video (hoch oder quer), SDR, richtig gedreht)
  normalize  Arbeitskopie nötig (VFR, Vielfaches der Reel-Framerate, HDR/HLG) -> mit --normalize erzeugen
Die Reel-Framerate ist die des ersten Clips (new_reel.py): iPhone-60-fps bleiben 60 fps. Bei HDR ändert die Arbeitskopie nur die Farbe
(HLG/PQ -> SDR Rec.709, gleiche Framerate), weil das kostenlose Resolve HDR-Material sonst grau und flau zeigt.
  ask        Nutzer fragen (andere Framerate, anderes Format als das Video, mehrere Tonspuren, kein Ton, zu kleine Auflösung)
Format (seit 1.1): Das Video hat das Format seiner Kameraclips. Querformat (16:9) bleibt Querformat (reel.json -> format: quer,
Timeline 1920x1080 bzw. 3840x2160); es entstehen KEINE Hochformat-Kopien. Nur ein einzelner Clip im anderen Format wird nachgefragt.
Danach haben ALLE Clips die Reel-Framerate: Quellframes und Timelineframes haben dieselbe Zeitbasis.
Ergebnis: analysis/media-check.json. Der Ton wird erst extrahiert, wenn jeder Clip 'ok' ist.

Ton: audio/<clip>-orig.wav (48 kHz Stereo) und audio/<clip>-analysis.wav (16 kHz Mono für ASR), meldet Übersteuerung.
Arbeitskopien (--normalize) haben die Reel-Auflösung (hoch 1080x1920/2160x3840, quer 1920x1080/3840x2160) und nutzen den Hardware-Encoder des Macs:
4K60-Handymaterial wird damit ca. 10x schneller und 4-5x kleiner (Test Sam: 6 min iPhone-4K60 = 24 min / 5,7 GB mit
libx264 in 4K). Vorher wird der freie Speicher geprüft; reicht er nicht, bricht der Schritt mit einer klaren Meldung ab.
Aufruf: zsh pipeline/run 01_extract_audio.py --reel <id> [--normalize]"""
import json, shutil, subprocess, sys
from fractions import Fraction
import numpy as np, soundfile as sf
from common import reel_from_argv, ffmpeg, save, load, log, FIXED
import plattform

reel, argv = reel_from_argv()
NORMALIZE = '--normalize' in argv; MC = FIXED['media']
out_mc = reel.analysis / 'media-check.json'
prev = load(out_mc).get('clips', {}) if out_mc.exists() else {}


def probe(p):
    j = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(p)]))
    v = next((s for s in j['streams'] if s['codec_type'] == 'video'), None)
    a = [s for s in j['streams'] if s['codec_type'] == 'audio']
    return v, a, j['format']


def rotation(v):
    for sd in v.get('side_data_list', []):
        if 'rotation' in sd:
            return int(round(float(sd['rotation']))) % 360
    return int(v.get('tags', {}).get('rotate', 0)) % 360


def check(name, src):
    v, a, fmt = probe(src)
    if not v:
        return {'decision': 'ask', 'reasons': ['keine Videospur']}
    r = Fraction(v['r_frame_rate']); avg = Fraction(v['avg_frame_rate']) if v.get('avg_frame_rate', '0/0') != '0/0' else r
    rot = rotation(v); w, h = (v['height'], v['width']) if rot in (90, 270) else (v['width'], v['height'])
    trc = v.get('color_transfer', ''); hdr = trc in ('smpte2084', 'arib-std-b67')
    info = {'file': str(src), 'fps': round(float(r), 3), 'avg_fps': round(float(avg), 3), 'size': [w, h], 'rotation': rot,
            'color_transfer': trc, 'pix_fmt': v.get('pix_fmt'), 'audio_streams': len(a), 'duration_s': round(float(fmt.get('duration', 0)), 2)}
    fix, ask = [], []
    if abs(float(avg) - float(r)) / float(r) > MC['vfr_tolerance']:
        fix.append(f'variable Framerate ({float(avg):.3f} statt {float(r):.3f})')
    ratio = float(r) / reel.fps
    if abs(ratio - 1) > MC['fps_tolerance']:
        if abs(ratio - round(ratio)) < MC['fps_tolerance'] and round(ratio) >= 2:
            fix.append(f'{float(r):.3f} fps -> {reel.fps:.3f} fps (jedes {round(ratio)}. Bild)')
        else:
            ask.append(f'Framerate {float(r):.3f} passt nicht zur Reel-Framerate {reel.fps:.3f}. Empfehlung: reel.json -> fps auf die Kamera-Framerate setzen, wenn das der Hauptclip ist')
    if rot:  # Resolve 21 und ffmpeg werten die Drehung aus den Metadaten aus (getestet mit Sony-Hochformat); nur sichtprüfen
        info['hint'] = f'Drehung {rot}° steht in den Metadaten: im ersten Standbild (Schritt 13) prüfen, ob das Bild aufrecht ist.'
    if hdr:
        fix.append(f'HDR ({trc}) -> SDR Rec.709')
    if reel.cfg.get('format_gewaehlt') or getattr(reel, 'quadrat', False):   # der Nutzer hat das Format ausdrücklich gewählt: zugeschnitten wird nach reel.json -> ausschnitt, keine Rückfrage
        if getattr(reel, 'quadrat', False) or (w > h) != reel.quer: info['hint'] = (info.get('hint', '') + f' Clip {w}x{h} wird auf das gewählte Format zugeschnitten (reel.json -> ausschnitt).').strip()
    elif (w > h) != reel.quer:   # Clip passt nicht zum Format des Videos
        if w > h:
            ask.append(f'Querformat-Clip {w}x{h} in einem Hochformat-Video. Ist das ganze Video quer (YouTube)? Dann reel.json -> "format": "quer" und Schritt 1 neu. '
                       f'Sonst als B-Roll/Demo im EDIT-PLAN verwenden (Belege-Ordner) oder den Bildausschnitt für 9:16 klären')
        else:
            ask.append(f'Hochformat-Clip {w}x{h} in einem Querformat-Video. Ist das ganze Video hoch (Reel)? Dann reel.json -> "format": "hoch" und Schritt 1 neu. '
                       f'Sonst als B-Roll im EDIT-PLAN verwenden (Belege-Ordner)')
    elif max(w, h) < MC['min_height_px']:
        ask.append(f'geringe Auflösung {w}x{h} (lange Seite unter {MC["min_height_px"]} px): wirkt unscharf')
    if not a:
        ask.append('keine Tonspur')
    elif len(a) > 1 and 'audio_stream' not in reel.clip_cfg(name):
        ask.append(f'{len(a)} Tonspuren: in reel.json beim Clip "audio_stream": <0..{len(a) - 1}> festlegen (welche ist das Mikro?)')
    if trc in ('', 'unknown') and v.get('color_primaries') in (None, '', 'unknown'):
        info['hint'] = (info.get('hint', '') + ' ' if info.get('hint') else '') + 'Farbraum nicht markiert. Wirkt das Bild flau/grau (Log-Profil)? Dann den Nutzer fragen und im Grade berücksichtigen.'
    info['decision'] = 'ask' if ask else ('normalize' if fix else 'ok'); info['reasons'] = ask + fix
    return info


WORK_MBPS = (40 if reel.k <= 1 else 110) * (2 if reel.fps > 31 else 1)  # Arbeitskopie, VideoToolbox H.264: optisch verlustfrei für den Schnitt (1080p 40, 4K 110 Mbit/s)


def norm_params(name, info):
    return {'fps': str(reel.fps_frac), 'hdr': info['color_transfer'], 'audio_stream': reel.audio_stream(name),
            'size': [reel.width, reel.height], 'codec': f'h264_videotoolbox-{WORK_MBPS}M'}


def normalize(name, src, info):
    dst = reel.derived / 'media' / f'{name}-{reel.fps:.3f}fps.mov'; dst.parent.mkdir(parents=True, exist_ok=True)
    params = norm_params(name, info)
    if reel.fresh(dst, [src], params):
        return dst
    vf = [f'fps={reel.fps_frac}', f'scale={reel.width}:{reel.height}:force_original_aspect_ratio=increase:flags=lanczos', f'crop={reel.width}:{reel.height}']
    if info['color_transfer'] in ('smpte2084', 'arib-std-b67'):
        vf = ['zscale=t=linear:npl=203', 'format=gbrpf32le', 'zscale=p=bt709', 'tonemap=hable:desat=0', 'zscale=t=bt709:m=bt709:r=tv', 'format=yuv420p'] + vf
    log(f'{name}: Arbeitskopie wird erstellt ({", ".join(info["reasons"])}) ...')
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', str(src), '-map', '0:v:0', '-map', f'0:a:{reel.audio_stream(name)}',
                    '-vf', ','.join(vf), '-fps_mode', 'cfr', *plattform.encoder('h264', WORK_MBPS), *(['-maxrate', f'{WORK_MBPS * 2}M'] if plattform.MODUS == 'apple' else []), '-pix_fmt', 'yuv420p',
                    '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-c:a', 'pcm_s24le', '-ar', '48000', str(dst)], check=True)
    reel.mark_fresh(dst, [src], params)
    return dst


res = {}
if NORMALIZE:  # Speicher vorher prüfen (Arbeitskopien + Ton + Puffer 5 GB)
    need = 0
    for c in reel.clips:
        src = reel.original_clip_file(c['name'])
        if src.exists():
            need += float(probe(src)[2].get('duration', 0)) * (WORK_MBPS + 2.5) / 8 * 1e6
    free = shutil.disk_usage(reel.dir).free
    log(f'Arbeitskopien brauchen ca. {need / 1e9:.1f} GB, frei sind {free / 1e9:.1f} GB.')
    if need + 5e9 > free:
        raise SystemExit(f'SPEICHER_KNAPP: Für die Arbeitskopien fehlen ca. {(need + 5e9 - free) / 1e9:.1f} GB. Bitte Platz schaffen und Schritt 1 erneut starten.')
log(f"Format: {'Quadrat 1:1' if getattr(reel, 'quadrat', False) else 'Querformat 16:9' if reel.quer else 'Hochformat 9:16'}, {reel.width}x{reel.height}, {reel.fps:.3f} fps")
for c in reel.clips:
    name, src = c['name'], reel.original_clip_file(c['name'])
    if not src.exists():
        raise SystemExit(f'Clip fehlt: {src}')
    info = check(name, src)
    if info['decision'] == 'normalize':
        if NORMALIZE:
            info['work_file'] = str(normalize(name, src, info).relative_to(reel.dir)); info['decision'] = 'ok'; info['normalized'] = True
        elif prev.get(name, {}).get('work_file') and reel.fresh(reel.dir / prev[name]['work_file'], [src], norm_params(name, info)):
            info['work_file'] = prev[name]['work_file']; info['decision'] = 'ok'; info['normalized'] = True
    res[name] = info
    log(f"{name}: {info['decision'].upper()}  {info['fps']} fps {info['size'][0]}x{info['size'][1]}"
        + (f"  -> {'; '.join(info['reasons'])}" if info['reasons'] else '') + (f"  ({info['hint']})" if info.get('hint') else ''))
save(out_mc, {'reel_fps': reel.fps, 'format': reel.format, 'size': [reel.width, reel.height], 'clips': res})
todo = {n: i for n, i in res.items() if i['decision'] != 'ok'}
if todo:
    if any(i['decision'] == 'normalize' for i in todo.values()):
        log('-> Arbeitskopien erzeugen: zsh pipeline/run 01_extract_audio.py --reel', reel.id, '--normalize')
    if any(i['decision'] == 'ask' for i in todo.values()):
        log('-> Diese Punkte mit dem Nutzer klären, reel.json anpassen und Schritt 1 erneut starten.')
    sys.exit(1)

# ---------- Ton ----------
report = {}
for c in reel.clips:
    name = c['name']; src = reel.clip_file(name); o, a = reel.orig_wav(name), reel.analysis_wav(name)
    stream = 0 if res[name].get('normalized') else reel.audio_stream(name)
    po, pa = {'audio_stream': stream, 'sr': 48000, 'ch': 2}, {'audio_stream': stream, 'sr': 16000, 'ch': 1}  # Parameter gehören zum Fingerabdruck
    if not reel.fresh(o, [src], po):
        ffmpeg('-i', src, '-map', f'0:a:{stream}', '-ar', 48000, '-ac', 2, '-c:a', 'pcm_s24le', o); reel.mark_fresh(o, [src], po)
    if not reel.fresh(a, [src], pa):
        ffmpeg('-i', src, '-map', f'0:a:{stream}', '-ar', 16000, '-ac', 1, '-c:a', 'pcm_s16le', a); reel.mark_fresh(a, [src], pa)
    x, sr = sf.read(o, dtype='float32', always_2d=True)
    clipped = int((np.abs(x) >= 10 ** (-0.1 / 20)).any(1).sum())
    report[name] = {'seconds': round(len(x) / sr, 2), 'peak_dbfs': round(float(20 * np.log10(np.abs(x).max() + 1e-12)), 2),
                    'samples_at_ceiling': clipped, 'needs_declip': clipped > 20}
    log(name, report[name])
save(reel.analysis / 'audio-report.json', report)
reel.record('01_extract_audio', [reel.clip_file(c['name']) for c in reel.clips],
            [out_mc] + [p for c in reel.clips for p in (reel.orig_wav(c['name']), reel.analysis_wav(c['name']))])
if any(r['needs_declip'] for r in report.values()):
    log('HINWEIS: Kameraton ist übersteuert. Schritt 7 repariert das automatisch per Declip vor Adobe Podcast.')
