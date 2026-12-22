"""Schritt 17: Technische Abnahme des fertigen Exports. Ersetzt NICHT das Anhören und Anschauen durch den Menschen;
dessen Freigabe ist ein eigener Status (version.py approve).

Prüft:
- Video: Framezahl, Größe und Framerate gegen Timeline/Reel, Codec HEVC/hvc1 (fixed-rules.json -> export).
- Bild (qa_bild.py): erstes Bild schwarz = FAIL; Standbild länger als 0,5 s = Prüfpunkt (Screenshot im Vollbild steht absichtlich).
- Start-Schutz: Im Vorlauf-Frame ist nur leiser Raumton (≤ −35 dBFS im Dialog, ≤ −24 dBFS im Export), der Ton blendet über 3 Frames ein.
- Ton: Lautheit, True Peak, geclippte Samples; Export gegen den vorbereiteten Final-Mix (Mix vollständig, nicht verschoben).
- Lippensync: pro Shot Export-Ton gegen den ORIGINAL-Kameraton an der gezeigten Quellstelle (Hüllkurven-Korrelation, ms genau).
- Aussagen: Die Dialogspur des Exports (vor Musik/SFX, gleiche Zeitachse) wird transkribiert; mit Musik gab es sonst
  Fehlalarme (Test Sam 3.23). Dass der Dialog vollständig im Export ist, sichert der Abgleich Export == Final-Mix. Jeder Take muss mit seinen Wörtern (inkl. Zahlen) im Zeitfenster stehen, in dem die
  Timeline ihn zeigt -> prüft Vollständigkeit, Reihenfolge und Timing zugleich. Dazu Satzanfangs-Wiederholungen.
- Safe Zones 9:16: Geometrie aus Schritt 12 (FAIL bei Verstoß) + Overlay-Bild <name>-safezone.jpg zum Ansehen.
- Prüfpunkte (kein FAIL, aber ansehen/anhören): Rest-Pausen in der Sprache, zu breite Captions, fehlende Bewegungsprüfung,
  helle Fläche hinter Captions (schlecht lesbar). Eigennamen aus reel.json -> vocabulary zählen nicht als fehlend.
Ergebnis: versions/<V>/qa-<name>.json + Kontaktbogen. Status PASS / PASS_MIT_PRUEFPUNKTEN / FAIL (Exit-Code 1).
Aufruf: zsh pipeline/run 17_qa.py --reel <id> NAME.mp4 [--version V2]"""
import json, re, subprocess, sys, tempfile, difflib
from pathlib import Path
from fractions import Fraction
import numpy as np, soundfile as sf
from scipy.signal import correlate, butter, sosfiltfilt
from common import reel_from_argv, loudness, overlap_frames, cut_frames, FIXED, ROOT, save, log, style_for
from timing import Timing

reel, argv = reel_from_argv()
if not argv:   # echter Lauf mit Codex am 24.11.2026: Aufruf ohne Dateinamen endete in einem rohen IndexError
    da = sorted((p.name for p in reel.preview.glob('*.mp4') if 'Rohschnitt' not in p.name), key=lambda n: (reel.preview / n).stat().st_mtime)
    raise SystemExit('Der Dateiname des Exports fehlt. Aufruf: 17_qa.py --reel <id> "<Datei.mp4>"' + (f' (neuester Export: "{da[-1]}")' if da else '') + '. Die Abnahme läuft sonst von selbst am Ende von `durchlauf.py fertig`.')
V = reel.preview / argv[0]
if not V.exists(): raise SystemExit(f'{argv[0]} liegt nicht in reels/{reel.id}/preview/. Den Namen des Exports nennt die letzte Zeile von `durchlauf.py fertig`.')
tl = reel.edit_json('timeline.json'); Q = FIXED['qa']; res = {'file': str(V), 'version': reel.version, 'timeline': tl['timeline']}
fails, review = [], []
FPS, SR = reel.fps, 48000
shots = reel.edit_json(f'prepared-{tl["mode"]}.json')['shots']

# --- Video
# Bilder über die Pakete zählen (sofort) statt alles zu dekodieren (27 s bei 90 s Video). Dass sich das Video vollständig dekodieren lässt, prüft weiter unten die Standbild-Erkennung, die jedes Bild liest.
pr = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-count_packets', '-select_streams', 'v:0', '-show_entries',
                                         'stream=width,height,r_frame_rate,nb_read_packets,codec_name,codec_tag_string', '-of', 'json', str(V)]))['streams'][0]
pr['nb_read_frames'] = pr.pop('nb_read_packets')
res['video'] = pr
if int(pr['nb_read_frames']) != tl['frames']: fails.append(f"Frames {pr['nb_read_frames']} != Timeline {tl['frames']}")
if (pr['width'], pr['height']) != (reel.width, reel.height): fails.append(f"Größe {pr['width']}x{pr['height']} statt {reel.width}x{reel.height}")
if abs(float(Fraction(pr['r_frame_rate'])) - reel.fps) > 0.01: fails.append(f"Framerate {pr['r_frame_rate']} statt {reel.fps:.3f}")
if (pr.get('codec_name'), pr.get('codec_tag_string')) != ('hevc', 'hvc1'): review.append(f"Codec {pr.get('codec_name')}/{pr.get('codec_tag_string')} statt HEVC/hvc1 (Standard-Export)")
# --- Bild: erstes Bild schwarz (FAIL), Standbilder über 0,5 s (Prüfpunkt) -> qa_bild.py
import qa_bild
bf, br_, res['bild'] = qa_bild.check(V, Q); fails += bf; review += br_

# --- Ton: Pegel
a = np.frombuffer(subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(V), '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-']), np.float32).reshape(-1, 2)
m = loudness(a); res['loudness'] = {'I': float(m['input_i']), 'TP': float(m['input_tp'])}
clipped = int((np.abs(a) >= 0.999).sum()); res['clipped_samples'] = clipped
if clipped: fails.append(f'{clipped} geclippte Samples')
if float(m['input_tp']) > Q['max_true_peak_dbtp']: fails.append(f"True Peak {m['input_tp']} dBTP")
if float(m['input_i']) < Q['min_lufs']: fails.append(f"zu leise: {m['input_i']} LUFS (Ziel >= {Q['min_lufs']})")

# --- Start-Schutz: Instagram verschluckt den Anfang -> die ersten `lead` Frames sind Vorlauf (Ton blendet ein, noch kein Wort)
LEAD = cut_frames(FPS)['lead']
if LEAD:
    fr = [a[round(i / FPS * SR):round((i + 1) / FPS * SR)].mean(1) for i in range(LEAD + 4)]
    db = [round(float(20 * np.log10(np.sqrt((y ** 2).mean()) + 1e-9)), 1) for y in fr]; res['start_frames_dbfs'] = db
    if max(db[:LEAD]) > -24:
        fails.append(f"Start-Schutz: lauter Ton in den ersten {LEAD} Frames ({db[:LEAD]} dBFS) -> erstes Wort zu früh (Schritt 10 / Vorlauf prüfen)")
    dm, _ = sf.read(reel.audio_read / f'roughcut-{tl["mode"]}' / 'dialogue-master-24.wav', dtype='float32', always_2d=True)
    dpre = float(20 * np.log10(np.sqrt((dm[:round(LEAD / FPS * SR)] ** 2).mean()) + 1e-9)); res['start_dialogue_dbfs'] = round(dpre, 1)
    if dpre > FIXED['start_lead']['check_limit_dbfs']:
        fails.append(f"Start-Schutz: Vorlauf im Dialog zu laut ({dpre:.0f} dBFS, Atmer oder Klick statt Raumton) -> Schritt 10 neu")

# --- Ton: Export == vorbereiteter Final-Mix (nichts verschoben/vergessen beim Rendern)
master, _ = sf.read(reel.sound_dir / 'final-mix-master.wav', dtype='float32', always_2d=True)
lags = []
for t in np.linspace(2, len(master) / SR - 2, 5):
    s = int(t * SR); x = master[s:s + 24000, 0]; y = a[s - 480:s + 24480, 0]
    if len(y) >= len(x) + 960: lags.append(int(np.argmax(correlate(y, x, 'valid')) - 480))
res['mix_lag_samples'] = lags
if lags and max(map(abs, lags)) > Q['max_sync_lag_samples']: fails.append(f'Export weicht vom Final-Mix ab (Versatz {lags} Samples)')

# --- Lippensync: Export-Ton gegen Original-Kameraton pro Shot
SOS = butter(4, [150, 4000], 'bandpass', fs=SR, output='sos')
def env(x):
    e = np.abs(sosfiltfilt(SOS, x)); k = 48; n = len(e) // k
    e = np.log(e[:n * k].reshape(n, k).mean(1) + 1e-6)  # 1-ms-Hüllkurve
    return (e - e.mean()) / (e.std() + 1e-9)
ADV, POST = overlap_frames(FPS); cams = {}; av = []
mono = a.mean(1)
for s in shots:
    r0, r1 = s['record_in'] + ADV + POST + 1, s['record_out'] - 1
    if r1 - r0 < round(0.4 * FPS):
        continue
    if s['clip'] not in cams:
        cams[s['clip']] = sf.read(reel.orig_wav(s['clip']), dtype='float32', always_2d=True)[0].mean(1)
    cam = cams[s['clip']]; src0 = (s['video_src_in'] + r0 - s['record_in']) / FPS
    L = 80  # ±80 ms Suchfenster
    ex = env(mono[round(r0 / FPS * SR):round(r1 / FPS * SR)])
    c0 = round((src0 - L / 1000) * SR); cm = env(cam[max(0, c0):c0 + round((r1 - r0) / FPS * SR) + 2 * L * 48])
    if len(cm) < len(ex) + 2 * L:
        continue
    cc = correlate(cm, ex, 'valid') / len(ex); lag = int(np.argmax(cc)) - L; conf = float(cc.max())
    av.append({'shot': s['shot'], 'offset_ms': -lag, 'corr': round(conf, 2)})  # >0: Ton im Export kommt später als das Bild
res['av_sync_ms'] = av
sure = [x for x in av if x['corr'] >= 0.35]
bad = [x for x in sure if abs(x['offset_ms']) > Q['max_av_offset_ms']]
if bad: fails.append(f"Lippensync > {Q['max_av_offset_ms']} ms: {[(x['shot'], x['offset_ms']) for x in bad]}")
if len(sure) < len(av):
    review.append(f"Lippensync bei Shots {[x['shot'] for x in av if x['corr'] < 0.35]} nicht sicher messbar (Musik/SFX laut?) -> ansehen")

# --- Aussagen: Transkript des Exports
import plattform; tmp = tempfile.mktemp(suffix='.wav')
DIA = reel.audio_read / f'roughcut-{tl["mode"]}' / 'dialogue-master-24.wav'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(DIA), '-ac', '1', '-ar', '16000', tmp], check=True)
try: r = plattform.asr(tmp)   # Parakeet auf dem Mac, faster-whisper auf dem portablen Weg
finally: Path(tmp).unlink(missing_ok=True)   # keine Temp-WAV liegen lassen
UNITS = {'ein': 1, 'eins': 1, 'eine': 1, 'zwei': 2, 'drei': 3, 'vier': 4, 'fünf': 5, 'sechs': 6, 'sieben': 7, 'acht': 8, 'neun': 9}
TEENS = {'zehn': 10, 'elf': 11, 'zwölf': 12, 'sechzehn': 16, 'siebzehn': 17}
TENS = {'zwanzig': 20, 'dreißig': 30, 'vierzig': 40, 'fünfzig': 50, 'sechzig': 60, 'siebzig': 70, 'achtzig': 80, 'neunzig': 90}
def de_num(w):
    """'dreiundzwanzig' -> '23', 'hundertfünf' -> '105' (ASR schreibt Zahlen mal als Wort, mal als Ziffer)."""
    n = 0
    if 'hundert' in w:
        a, w = w.split('hundert', 1); n = 100 * (UNITS.get(a, 1) if a else 1)
    if not w: return str(n) if n else None
    if w in TEENS: return str(n + TEENS[w])
    if w.endswith('zehn') and w[:-4] in UNITS: return str(n + 10 + UNITS[w[:-4]])
    if w in TENS: return str(n + TENS[w])
    if 'und' in w:
        a, b = w.split('und', 1)
        if a in UNITS and b in TENS: return str(n + UNITS[a] + TENS[b])
    if w in UNITS and w not in ('ein', 'eine'): return str(n + UNITS[w])
    return str(n) if n and not w else None
def norm1(w):
    w = re.sub(r'[^a-zäöüß0-9]', '', w.lower())
    m = re.fullmatch(r'(.+?)(fachen|fache|facher|fach)', w)  # "zwanzigfache" / "20-fache" -> "20"
    if m and (m[1].isdigit() or de_num(m[1])):
        w = m[1]
    return de_num(w) or w
norm = lambda t: [x for x in (norm1(w) for w in t.replace('-', ' ').replace('%', ' prozent').split()) if x and x not in ('fache', 'fach', 'fachen', 'facher')]
ew = []  # (wort, startsekunde)
for sent in r['sentences']:
    for tok in sent['tokens']:
        if tok['text'].startswith(' ') or not ew:
            ew.append([tok['text'].strip(), tok['start']])
        else:
            ew[-1][0] += tok['text']
ew = [(x, t0) for w, t0 in ew for x in norm(w)]
res['transcript'] = [(round(s['start'], 2), round(s['end'], 2), s['text'].strip()) for s in r['sentences']]
ws = [w for w, _ in ew]
reps = [' '.join(ws[i:i + n]) for n in (1, 2, 3) for i in range(len(ws) - 2 * n + 1) if ws[i:i + n] == ws[i + n:i + 2 * n] and (n > 1 or len(ws[i]) > 2)]
res['adjacent_repeats'] = reps
# Einzelwort doppelt ist oft gewollt („sehr, sehr gut“, „die Leute, die die Regeln kennen“): nur anhören. Ab zwei Wörtern ist es ein Fehlstart.
if [r for r in reps if ' ' in r]: fails.append(f"Wiederholungen im Export: {[r for r in reps if ' ' in r]}  (Neustart-Guard / Schnitt prüfen)")
if [r for r in reps if ' ' not in r]: review.append(f"Wort doppelt hintereinander: {[r for r in reps if ' ' not in r]} -> anhören, ob gewollt")

def found(w, vocab):  # unscharf: ASR schreibt Namen anders (Anthropic/Entropic) und Komposita zusammen (Vollbild Beleg/Vollbildbeleg)
    return w in vocab or (not w.isdigit() and (any(len(w) >= 4 and w in v for v in vocab)
                                                or any(difflib.SequenceMatcher(None, w, v, autojunk=False).ratio() >= 0.75 for v in vocab)))
T = Timing(reel, tl['mode']); tol = Q['take_time_tolerance_s']; per_take = []
VOCAB = {x for v in reel.cfg.get('vocabulary', []) for x in norm(v)}  # Eigennamen, die die ASR oft anders schreibt (More Nutrition ...)
for t in reel.edit_json('takes.json'):
    if t['id'] not in T.by_take:
        continue  # Take wurde komplett verworfen (z. B. Neustart)
    tw = [w for w in norm(t.get('text', '')) if (len(w) >= 3 or w.isdigit()) and w not in VOCAB]
    if not tw:
        continue
    t0, t1 = T.rec_in(t['id']) / FPS - tol, T.rec_out(t['id']) / FPS + tol
    local = {w for w, s in ew if t0 <= s <= t1}; anywhere = set(ws)
    cov_local = sum(found(w, local) for w in tw) / len(tw); cov_all = sum(found(w, anywhere) for w in tw) / len(tw)
    per_take.append({'take': t['id'], 'window_s': [round(t0, 2), round(t1, 2)], 'coverage_in_place': round(cov_local, 2), 'coverage_anywhere': round(cov_all, 2),
                     'missing': [w for w in tw if not found(w, local)][:12]})
    if cov_local < Q['min_take_coverage']:
        where = 'fehlt im Export' if cov_all < Q['min_take_coverage'] else 'steht an der falschen Stelle/Reihenfolge'
        fails.append(f"Take {t['id']} {where} (im Zeitfenster {cov_local:.0%}, gesamt {cov_all:.0%}): fehlt {per_take[-1]['missing']}")
    elif cov_local < 1:
        review.append(f"Take {t['id']}: {per_take[-1]['missing']} nicht erkannt (ASR-Schreibweise oder abgeschnittenes Wort?) -> anhören")
res['takes'] = per_take

# --- Rest-Pausen im Sprachsignal (Prüfpunkte)
dia, _ = sf.read(reel.audio_read / f'roughcut-{tl["mode"]}' / 'dialogue-master-24.wav', dtype='float32', always_2d=True); d = dia.mean(1); h = 480; k = len(d) // h
e = 20 * np.log10(np.sqrt((d[:k * h].reshape(k, h) ** 2).mean(1)) + 1e-9); speech = e > np.percentile(e, 60) - 18
gaps = []; j = 0
while j < k:
    if not speech[j]:
        s0 = j
        while j < k and not speech[j]: j += 1
        if s0 > 0 and j < k and (j - s0) * 0.01 >= Q['pause_candidate_s']: gaps.append([round(s0 * 0.01, 2), round((j - s0) * 0.01, 2)])
    else: j += 1
res['pause_candidates_s'] = gaps
if gaps: review.append(f'Pausen im Ton (Sekunde, Länge): {gaps} -> anhören. Pausen innerhalb eines Satzes bleiben absichtlich; nur eine hörbare Lücke an einer Schnittstelle neu schneiden')

# --- Bild-Prüfpunkte aus Schritt 12
vis = reel.edit_json('visuals.json', [])
for v in vis:
    for w in v.get('caption_warnings', []): review.append(f"Shot {v['shot']}: Caption {w}")
    if ('card' in v or 'title_local' in v) and not v.get('motion_qa'): review.append(f"Shot {v['shot']}: Einfahrt ohne Bewegungsprüfung")

# --- Safe Zones 9:16: Geometrie (aus 12) + Overlay-Bild der Momente mit Karten/Titeln und einer Caption
for v in vis:
    for z in v.get('safe_zone_errors', []): fails.append(f"Shot {v['shot']}: Safe Zone verletzt: {z}")
    for z in v.get('safe_zone', []): review.append(f"Shot {v['shot']}: automatisch in die Safe Zone gesetzt {z['angepasst']} -> im Safe-Zone-Bild ansehen")
moments = [shots[0]['record_in'] + 5]
for v in vis:
    if v.get('card_entry_local'): moments.append(v['card_entry_timeline'] + v['card_entry_local'][1] - v['card_entry_local'][0] + 3)
    if v.get('title_local'): moments.append(v['title_timeline'] + v['title_local'][1] - v['title_local'][0] + 3)
moments = sorted({min(max(0, f), tl['frames'] - 1) for f in moments})[:8]


def einzelbilder(frames):
    """Die genannten Bilder einzeln holen (an die Stelle springen statt das ganze Video zu dekodieren). Liefert das Muster der Bildfolge."""
    d = Path(tempfile.mkdtemp(prefix='qa-bilder-'))
    for i, f in enumerate(frames):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{max(0, f - 0.25) / FPS:.5f}', '-i', str(V), '-frames:v', '1', str(d / f'{i:03d}.png')], check=True)
    return d


ov = ROOT / 'assets' / 'safe-zones' / (f"quadrat-1x1-overlay-{2160 if reel.k > 1 else 1080}.png" if getattr(reel, 'quadrat', False) else f"quer-16x9-overlay-{3840 if reel.k > 1 else 1920}.png" if reel.quer else f"reels-9x16-overlay-{2160 if reel.width >= 2000 else 1080}.png")
sz_sheet = reel.preview / (V.stem + '-safezone.jpg')
if ov.exists():
    bd = einzelbilder(moments)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', '1', '-i', str(bd / '%03d.png'), '-i', str(ov), '-filter_complex',
                    f"[0][1]overlay,scale={640 if reel.quer else 480 if getattr(reel, 'quadrat', False) else 360}:-1,tile={'1x' + str(len(moments)) if reel.quer else str(len(moments)) + 'x1'}", '-frames:v', '1', '-update', '1', str(sz_sheet)], check=True)
    res['safezone_sheet'] = str(sz_sheet)
# --- Lesbarkeit: sehr helle Fläche hinter der Caption-Zeile (weiße Schrift auf weißem B-Roll, Test Sam 3.21)
cy = round((1 - style_for(reel)['captions']['center'][1]) * reel.height); bright = []
for sh in shots:
    f = sh['record_in'] + 5
    # direkt an die Stelle springen statt das Video bis dorthin zu dekodieren (20.11.2026: 45 s der Abnahme gingen in diese Schleife)
    g = np.frombuffer(subprocess.check_output(['ffmpeg', '-v', 'error', '-ss', f'{max(0, f - 0.25) / FPS:.5f}', '-i', str(V), '-vf', f"crop={reel.width // 2}:{reel.height // 24}:{reel.width // 4}:{cy - reel.height // 48},format=gray",
                                               '-frames:v', '1', '-f', 'rawvideo', '-']), np.uint8)
    if g.size and np.median(g) > 185: bright.append(sh['shot'])
if bright: review.append(f'Helle Fläche hinter der Caption in Shots {bright} -> Lesbarkeit prüfen (dunklere Stelle, Caption-Box oder andere Position)')

# --- Kontaktbogen (je Shot Frame 5)
cols = 7; rows = -(-len(shots) // cols); sheet = reel.preview / (V.stem + '-kontaktbogen.png')
kd = einzelbilder([s['record_in'] + 5 for s in shots])
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', '1', '-i', str(kd / '%03d.png'), '-vf', f"scale=216:-1,tile={cols}x{rows}", '-frames:v', '1', '-update', '1', str(sheet)], check=True)
import shutil as _sh
for _d in (kd, locals().get('bd')):
    if _d: _sh.rmtree(_d, ignore_errors=True)
res['contact_sheet'] = str(sheet); res['fails'] = fails; res['review'] = review
res['status'] = 'FAIL' if fails else ('PASS_MIT_PRUEFPUNKTEN' if review else 'PASS')
res['human_approval'] = reel.approval.get('parts') or 'offen: Nutzer hört/sieht an, dann version.py approve (bild/ton/timing getrennt)'
try: save(reel.vdir / f'qa-{V.stem}.json', res)
except PermissionError: log(f'Hinweis: {reel.version} ist freigegeben und gesperrt, das Ergebnis dieser Abnahme wird nur angezeigt, nicht abgelegt.')
log(json.dumps({k: res[k] for k in ('status', 'loudness', 'clipped_samples', 'mix_lag_samples', 'adjacent_repeats', 'fails', 'review')}, ensure_ascii=False, indent=1))
log('Lippensync (ms, Korrelation):', [(x['shot'], x['offset_ms'], x['corr']) for x in av])
for s in res['transcript']: log(f'{s[0]:7.2f}-{s[1]:7.2f} {s[2]}')
sys.exit(1 if fails else 0)
