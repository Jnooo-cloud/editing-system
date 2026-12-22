"""Plattform-Schicht (20.11.2026): alles, was am Betriebssystem hängt, an einer Stelle. Der Rest der Pipeline ruft nur diese Funktionen.

Zwei Wege:
  apple     Mac mit Apple-Chip: Parakeet über MLX, Apple Vision (pipeline/tools/person-matte, gesicht). Der gemessene Standardweg.
  portabel  läuft auf Mac und Windows gleich: faster-whisper (CTranslate2) und MediaPipe. Grundlage für Windows.
            Auf dem Mac zum Testen erzwingbar: ES_PLATTFORM=portabel (braucht die Pakete faster-whisper und mediapipe in der Python-Umgebung).

  asr(wav, stueck, ueberlapp)   -> {'text', 'sentences': [{'text', 'start', 'end', 'tokens': [{'text', 'start', 'end'}]}]}
                                   Aufbau wie die JSON-Ausgabe von Parakeet: ein Token mit führendem Leerzeichen beginnt ein neues Wort.
  asr_text(wav)                 -> nur der Text (kurze Stücke: Fehlstart-Prüfung, Einatmer, Abnahme)
  personenmaske(bilder, masken, n, breite, hoehe)   frame-0000.jpg … -> mask-0000.png … (Graustufen, hell = Person)
  gesichter(bilder)             -> [{'file', 'faces': [[x, y, breite, hoehe]]}] in Anteilen des Bildes, Ursprung unten links
"""
import json, os, platform, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODUS = os.environ.get('ES_PLATTFORM') or ('apple' if sys.platform == 'darwin' and platform.machine() == 'arm64' else 'portabel')
MODELLE = Path(os.environ.get('ES_MODELLE') or ROOT / 'tools' / 'models')
WHISPER = os.environ.get('ES_WHISPER', 'large-v3-turbo')
_cache = {}


# ---------- Transkription ----------
def _parakeet():
    if 'parakeet' not in _cache:
        from common import parakeet
        _cache['parakeet'] = parakeet()
    return _cache['parakeet']


def _whisper():
    if 'whisper' not in _cache:
        try: from faster_whisper import WhisperModel
        except ImportError: raise SystemExit('faster-whisper fehlt in dieser Python-Umgebung (portabler Weg). Einrichtung erneut ausführen.')
        ort = MODELLE / 'whisper'; lokal = next((p for p in ort.glob(f'models--*{WHISPER}*/snapshots/*') if (p / 'model.bin').exists()), None) if ort.exists() else None
        geraet = os.environ.get('ES_WHISPER_GERAET', 'auto')   # auto: Nvidia-Karte, wenn da, sonst Prozessor
        try: _cache['whisper'] = WhisperModel(str(lokal) if lokal else WHISPER, device=geraet, compute_type='default' if geraet != 'cpu' else 'int8', download_root=str(ort))
        except Exception: _cache['whisper'] = WhisperModel(str(lokal) if lokal else WHISPER, device='cpu', compute_type='int8', download_root=str(ort))
    return _cache['whisper']


def _sprache():
    """Sprache der Aufnahme für Whisper: ES_SPRACHE, sonst `video_sprache` im Nutzerprofil, sonst Deutsch. Bei englischer Oberfläche
    (workspace/data/sprache.json) erkennt Whisper die Sprache selbst (None), damit englische und deutsche Aufnahmen beide gehen."""
    if os.environ.get('ES_SPRACHE'): return None if os.environ['ES_SPRACHE'] == 'auto' else os.environ['ES_SPRACHE']
    def lies(p):
        try: return json.loads(p.read_text(encoding='utf-8'))
        except Exception: return {}
    v = lies(ROOT / 'config' / 'user-profile.json').get('video_sprache')
    if v: return None if v == 'auto' else v
    return None if lies(ROOT / 'workspace' / 'data' / 'sprache.json').get('sprache') == 'en' else 'de'


def _whisper_lauf(wav, strahl=5):
    import soundfile as sf
    x, sr = sf.read(str(wav), dtype='float32', always_2d=True); x = x.mean(1)
    if sr != 16000:
        from scipy.signal import resample_poly
        from math import gcd
        g = gcd(16000, sr); x = resample_poly(x, 16000 // g, sr // g).astype('float32')
    # ohne Vorgeschichte und ohne VAD: so glättet Whisper Wiederholungen und Fehlstarts am wenigsten, und die Zeiten bleiben am Ton
    segs, _ = _whisper().transcribe(x, language=_sprache(), word_timestamps=True, vad_filter=False, condition_on_previous_text=False, beam_size=strahl)
    out = []
    for s in segs:
        toks = [{'text': (w.word if w.word.startswith(' ') else ' ' + w.word), 'start': round(float(w.start), 3), 'end': round(float(w.end), 3)} for w in (s.words or [])]
        out.append({'text': s.text, 'start': round(float(s.start), 3), 'end': round(float(s.end), 3), 'tokens': toks})
    return {'text': ''.join(s['text'] for s in out).strip(), 'sentences': out}


def asr(wav, stueck=None, ueberlapp=None):
    if MODUS == 'apple':
        from parakeet_mlx.cli import to_json
        m, mx = _parakeet(); kw = {'chunk_duration': stueck, 'overlap_duration': ueberlapp} if stueck else {}
        return json.loads(to_json(m.transcribe(str(wav), dtype=mx.bfloat16, **kw)))
    return _whisper_lauf(wav)   # Whisper teilt selbst in 30-s-Fenster


def asr_text(wav):
    if MODUS == 'apple':
        m, mx = _parakeet(); return m.transcribe(str(wav), dtype=mx.bfloat16).text.strip()
    return _whisper_lauf(wav, 1)['text']   # kurze Prüfstücke (Fehlstart, Einatmer, Abnahme): ohne Strahlsuche, auf dem Prozessor sonst minutenlang (Windows-Lauf 21.11.: 310 s)


# ---------- Bild: Personenmaske und Gesicht ----------
def _mp_modell(name):
    for p in (MODELLE / 'mediapipe' / name, ROOT / 'tools' / 'portabel' / 'modelle' / 'mediapipe' / name):
        if p.exists(): return str(p)
    raise SystemExit(f'MediaPipe-Modell fehlt: {MODELLE / "mediapipe" / name}. Einrichtung erneut ausführen.')


def personenmaske(bilder, masken, n, breite=None, hoehe=None):
    bilder, masken = Path(bilder), Path(masken); masken.mkdir(parents=True, exist_ok=True)
    if MODUS == 'apple':
        exe = ROOT / 'pipeline' / 'tools' / 'person-matte'
        if not exe.exists(): subprocess.run(['swiftc', '-O', str(exe.with_suffix('.swift')), '-o', str(exe)], check=True)
        subprocess.run([str(exe), str(bilder), str(masken), str(n)] + ([str(breite), str(hoehe)] if breite and hoehe else []), check=True); return masken
    import numpy as np, mediapipe as mp, cv2
    from mediapipe.tasks import python as P
    from mediapipe.tasks.python import vision as V
    # Mehrklassen-Modell (Hintergrund, Haare, Haut, Gesicht, Kleidung, Sonstiges): Person = alles außer Hintergrund. Sauberere Haar- und Schulterkanten als das kleine Modell.
    seg = V.ImageSegmenter.create_from_options(V.ImageSegmenterOptions(base_options=P.BaseOptions(model_asset_path=_mp_modell('selfie_multiclass_256x256.tflite')), output_confidence_masks=True, output_category_mask=False))
    try:
        for i in range(int(n)):
            f = bilder / f'frame-{i:04d}.jpg'; img = cv2.imread(str(f))
            if img is None: raise SystemExit(f'Bild fehlt: {f}')
            h, w = img.shape[:2]; r = seg.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(img, cv2.COLOR_BGR2RGB)))
            m = 1.0 - r.confidence_masks[0].numpy_view().astype('float32').reshape(r.confidence_masks[0].height, r.confidence_masks[0].width)
            m = cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR) if m.shape[:2] != (h, w) else m
            m = np.clip((m - 0.35) / 0.3, 0, 1)   # Kante straffen: unter 35 % sicher Hintergrund, über 65 % sicher Person
            m = cv2.GaussianBlur(m, (0, 0), max(1.0, w / 720 * 1.2)); cv2.imwrite(str(masken / f'mask-{i:04d}.png'), (m * 255).astype('uint8'))
    finally: seg.close()
    return masken


def gesichter(bilder):
    bilder = [str(b) for b in bilder]
    if not bilder: return []
    if MODUS == 'apple':
        exe = ROOT / 'pipeline' / 'tools' / 'gesicht'
        if not exe.exists(): return []
        r = subprocess.run([str(exe), *bilder], capture_output=True, text=True); out = []
        for z in (r.stdout.splitlines() if r.returncode == 0 else []):
            try: out.append(json.loads(z))
            except Exception: pass
        return out
    import mediapipe as mp, cv2
    from mediapipe.tasks import python as P
    from mediapipe.tasks.python import vision as V
    det = V.FaceDetector.create_from_options(V.FaceDetectorOptions(base_options=P.BaseOptions(model_asset_path=_mp_modell('blaze_face_short_range.tflite')), min_detection_confidence=0.5)); out = []
    try:
        for b in bilder:
            img = cv2.imread(b); fs = []
            if img is not None:
                h, w = img.shape[:2]
                for d in det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(img, cv2.COLOR_BGR2RGB))).detections:
                    bb = d.bounding_box; fs.append([round(bb.origin_x / w, 4), round(1 - (bb.origin_y + bb.height) / h, 4), round(bb.width / w, 4), round(bb.height / h, 4)])
            out.append({'file': b, 'faces': fs})
    finally: det.close()
    return out


def gesichter_da():
    """Ob die Gesichtserkennung auf diesem Weg bereitsteht (sonst überspringt die Caption-Automatik sich selbst)."""
    if MODUS == 'apple': return (ROOT / 'pipeline' / 'tools' / 'gesicht').exists()
    try:
        import mediapipe  # noqa: F401
        _mp_modell('blaze_face_short_range.tflite'); return True
    except (ImportError, SystemExit): return False


# ---------- Betriebssystem: Start, Suchpfad, Encoder, Schrift, Öffnen (21.11.2026, Windows Stufe 2) ----------
WIN = os.name == 'nt'


def ff_ordner():
    """Ordner mit ffmpeg und ffprobe, an einer Stelle für alle Teile: ES_FFMPEG_DIR (zum Testen eines anderen Builds), sonst der selbst gebaute
    LGPL-Build der Arbeitskopie, sonst der mitgelieferte unter tools/bin."""
    lg = ROOT / 'verkauf' / 'ffmpeg-lgpl' / 'bin'
    return Path(os.environ.get('ES_FFMPEG_DIR') or (lg if (lg / 'ffmpeg').exists() or (lg / 'ffmpeg.exe').exists() else ROOT / 'tools' / 'bin'))


def ff(name='ffmpeg'):
    """Voller Pfad zu ffmpeg oder ffprobe; gibt es keins im Paket, das aus dem Suchpfad."""
    d = ff_ordner()
    for n in (name + '.exe', name) if WIN else (name,):
        if (d / n).exists(): return str(d / n)
    import shutil; return shutil.which(name) or name


def suchpfad(vor=()):
    """PATH mit den Werkzeugen des Pakets vorn (ffmpeg, Node). Auf dem Mac liegt Node unter tools/node/bin, unter Windows direkt in tools/node."""
    teile = [str(p) for p in (*vor, ff_ordner(), ROOT / 'tools' / 'bin', ROOT / 'tools' / 'node' / 'bin', ROOT / 'tools' / 'node')]
    return os.pathsep.join(teile + [os.environ.get('PATH', '')])


def node():
    import shutil
    for p in (ROOT / 'tools' / 'node' / 'bin' / 'node', ROOT / 'tools' / 'node' / 'node.exe'):
        if p.exists(): return str(p)
    return shutil.which('node', path=suchpfad()) or 'node'


def start(args, env=None, **kw):
    """Einen Schritt des Pakets als Prozess starten (für Workspace und Brücke). Auf dem Mac über das zsh-Skript pipeline/run.
    Sonst direkt mit dem laufenden Python, ohne Zwischenprozess: Unter Windows beendet „Abbrechen“ nur den gestarteten Prozess selbst,
    ein Starter dazwischen ließe den Render verwaist weiterlaufen. ES_STARTER=python erzwingt diesen Weg zum Testen."""
    env = dict(os.environ if env is None else env); args = [str(a) for a in args]
    if not WIN: kw.setdefault('start_new_session', True)   # eigene Prozessgruppe: beenden() trifft dann auch render und ffmpeg darunter
    if not WIN and os.environ.get('ES_STARTER') != 'python': return subprocess.Popen(['zsh', str(ROOT / 'pipeline' / 'run'), *args], cwd=ROOT, env=env, **kw)
    pipe = ROOT / 'pipeline'
    if not (pipe / args[0]).exists() and args[0].endswith('.py') and (pipe / (args[0][:-3] + '.pyc')).exists(): args[0] = args[0][:-3] + '.pyc'   # gebautes Paket
    env['PATH'] = os.pathsep.join([str(ROOT / 'tools' / 'bin'), str(ROOT / 'tools' / 'node' / 'bin'), str(ROOT / 'tools' / 'node'), env.get('PATH', '')])
    env.update(PYTHONUTF8='1', PYTHONIOENCODING='utf-8', PLAYWRIGHT_BROWSERS_PATH=str(ROOT / 'tools' / 'playwright'))
    return subprocess.Popen([sys.executable, *args], cwd=pipe, env=env, **kw)


def beenden(pr):
    """Einen gestarteten Schritt samt allem beenden, was er selbst gestartet hat. Unter Windows trifft terminate() nur den einen Prozess:
    render und ffmpeg darunter liefen weiter (Windows-Lauf 21.11.2026), deshalb dort der ganze Prozessbaum."""
    if pr is None or pr.poll() is not None: return
    if WIN: subprocess.run(['taskkill', '/T', '/F', '/PID', str(pr.pid)], capture_output=True)
    else:
        import signal
        try:
            if os.getpgid(pr.pid) == pr.pid: os.killpg(pr.pid, signal.SIGTERM); return   # mit start() gestartet: die ganze Gruppe
        except OSError: pass
        pr.terminate()


_ENC = {'h264': ['h264_videotoolbox', 'h264_nvenc', 'h264_qsv', 'h264_amf', 'h264_mf', 'libopenh264'], 'hevc': ['hevc_videotoolbox', 'hevc_nvenc', 'hevc_qsv', 'hevc_amf', 'hevc_mf']}


def _encoder_finden(art, ffmpeg):
    """Ersten Encoder nehmen, der auf diesem Rechner wirklich ein Bild kodiert (Grafikkarte von Nvidia, Intel, AMD, sonst Windows selbst).
    Ergebnis merkt sich tools/encoder.json. ES_ENCODER_H264 / ES_ENCODER_HEVC legen einen fest."""
    fest = os.environ.get(f'ES_ENCODER_{art.upper()}')
    if fest: return fest
    lager = ROOT / 'tools' / 'encoder.json'
    try: d = json.loads(lager.read_text(encoding='utf-8'))
    except Exception: d = {}
    if d.get(art): return d[art]   # nur einen gefundenen Encoder merken: „keiner“ wird beim nächsten Mal neu geprüft (neuer Treiber, anderes ffmpeg)
    for e in _ENC[art]:
        r = subprocess.run([ffmpeg, '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', 'color=c=gray:s=1280x720:r=30:d=0.4', '-pix_fmt', 'yuv420p', '-c:v', e, '-b:v', '4M', '-f', 'null', '-'], capture_output=True)
        if r.returncode == 0: d[art] = e; break
    else: return None
    try: lager.parent.mkdir(parents=True, exist_ok=True); lager.write_text(json.dumps(d, indent=1), encoding='utf-8')
    except OSError: pass
    return d[art]


def ablegen(quelle, ziel):
    """Fertiges Video in den Export-Ordner des Nutzers legen, ohne den Platz doppelt zu belegen (26.11.2026, langer Lauf: 14 Minuten
    Rohschnitt lagen zweimal mit je 950 MB auf der Platte). Harte Verknüpfung auf dieselbe Datei; geht das nicht (anderes Laufwerk,
    Dateisystem ohne Verknüpfungen), eine Kopie wie bisher. Liefert True bei Verknüpfung."""
    import shutil
    quelle, ziel = Path(quelle), Path(ziel)
    try:
        if ziel.exists() and os.path.samefile(quelle, ziel): return True
    except OSError: pass
    try:
        if ziel.exists() or ziel.is_symlink(): ziel.unlink()
        os.link(quelle, ziel); return True
    except OSError:
        shutil.copy2(quelle, ziel); return False


def encoder(art, mbit, ffmpeg='ffmpeg'):
    """ffmpeg-Argumente für den Video-Encoder. art: 'h264' (Arbeitskopien, Entwürfe) oder 'hevc' (fertiges Video, wie Instagram Edits)."""
    if MODUS == 'apple' and not WIN: e = f'{art}_videotoolbox'
    else:
        e = _encoder_finden(art, ffmpeg)
        if not e and art == 'hevc':
            if not _cache.get('hinweis_hevc'): _cache['hinweis_hevc'] = True; print('Hinweis: Auf diesem Rechner ist kein HEVC-Encoder nutzbar, das Video wird als H.264 geschrieben.', flush=True)
            return encoder('h264', mbit, ffmpeg)
        if not e: raise SystemExit('Kein Video-Encoder nutzbar (weder Grafikkarte noch Windows-eigener). Grafiktreiber aktualisieren und die Einrichtung erneut ausführen.')
    a = ['-c:v', e, '-b:v', f'{mbit}M']
    if art == 'hevc' and e.startswith('hevc'): a += (['-profile:v', 'main'] if not e.endswith('_mf') else []) + ['-tag:v', 'hvc1']
    return a


def schrift():
    """Schriftdatei für ffmpeg-Texte (drawtext), so maskiert, dass sie in einem Filter stehen darf (Laufwerks-Doppelpunkt unter Windows)."""
    p = Path('/System/Library/Fonts/Helvetica.ttc')
    if WIN or not p.exists(): p = ROOT / 'motion' / 'assets' / 'fonts' / 'Inter-Variable.ttf'
    return "'" + str(p).replace('\\', '/').replace(':', '\\:') + "'"   # in Anführungszeichen: sonst frisst schon die erste Ebene des Filters den Schutz vor dem Doppelpunkt (Windows-Lauf 21.11.2026)


def oeffnen(ziel):
    if os.environ.get('ES_NICHT_OEFFNEN') == '1' or os.environ.get('AUTOCUT_NICHT_OEFFNEN') == '1': return   # Testläufe öffnen keine Fenster außerhalb der App (Finder, Browser)
    """Ordner oder Adresse mit dem Standardprogramm des Systems öffnen."""
    if WIN: os.startfile(str(ziel))   # gibt es nur unter Windows
    else: subprocess.run(['open' if sys.platform == 'darwin' else 'xdg-open', str(ziel)])


def config_sicher():
    """Stilprofil, Nutzerprofil und Änderungsliste aus ihren Vorlagen anlegen, falls sie fehlen (das macht sonst die Einrichtung). Ohne Stilprofil
    brach der Rohschnitt erst nach Minuten mit einem rohen Fehler ab (echter Lauf vom 23.11.2026, Notiz des Assistenten in berichte/)."""
    import shutil
    c = ROOT / 'config'
    for ziel, vorlage in (('style-profile.json', 'style-profile.template.json'), ('user-profile.json', 'user-profile.template.json'), ('aenderungen.md', 'aenderungen.template.md')):
        if not (c / ziel).exists() and (c / vorlage).exists():
            try: shutil.copy2(c / vorlage, c / ziel); print(f'Hinweis: config/{ziel} fehlte und wurde aus der Vorlage angelegt.', flush=True)
            except OSError: pass


