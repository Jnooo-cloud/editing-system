"""Schritt 8 ohne Adobe-Abo: lokale Sprachbereinigung (ffmpeg, kostenlos). Klingt schwächer als Adobe Podcast,
hält aber den Ablauf lauffähig. Standard ist Adobe Podcast mit kostenlosem Konto (Schritt 8); 8b nur, wenn Adobe nicht geht.
Wichtig: ffmpeg `afftdn` verzögert den Ton um ~1200 Samples (25 ms) bei gleicher Dateilänge. Der Versatz wird gemessen und
ausgeglichen; danach muss die Datei wie beim Adobe-Weg auf ±4 Samples synchron zur Vorlage sein.
--raw: spontane iPhone-Vlogs/Reactions klingen mit Adobe „viel zu sehr nach Studio“ -> Originalton unverändert
übernehmen; Schritt 10 macht ihn wie immer laut (Kompressor + Limiter). Für Talking-Head-Reels mit Kamera bleibt Adobe der Standard.
Aufruf: zsh pipeline/run 08b_local_enhance.py --reel <id> [--raw]"""
import numpy as np, soundfile as sf
from scipy.signal import correlate
from common import reel_from_argv, ffmpeg, FIXED, log

reel, argv = reel_from_argv()
src = reel.audio / 'for-adobe' / f'{reel.id}-Selects.wav'; reel.guard([src]); out = reel.audio / 'enhanced'; out.mkdir(exist_ok=True)
dst = out / f'{reel.id}-Selects-enhanced.wav'; tmp = out / f'{reel.id}-Selects-enhanced.tmp.wav'
if '--raw' in argv:   # Originalton (iPhone-Vlog/Reaction): keine Bereinigung, nur laut in Schritt 10
    import shutil; shutil.copy(src, dst); (out / 'SOURCE.txt').write_text('raw_original\n')
    reel.record('08_enhance', [src], [dst]); log('OK', dst, '(Originalton, ohne Bereinigung; Schritt 10 macht ihn laut)'); raise SystemExit(0)
ffmpeg('-i', src, '-af', FIXED['local_enhance_filter'], '-c:a', 'pcm_f32le', tmp)  # erst nach bestandener Sync-Prüfung umbenennen


def lags(a, b):
    res = []; schwelle = min(0.05, 0.3 * float(np.abs(a).max()))   # leise Aufnahme: Schwelle relativ zur lautesten Stelle, sonst gibt es kein einziges Fenster
    for t in np.linspace(2, len(a) / 48000 - 2, 9):
        s = int(t * 48000); x = a[s:s + 48000]; y = b[max(0, s - 4000):s + 52000]
        if len(y) == 52000 + 4000 and schwelle > 0 and np.abs(x).max() > schwelle:  # nur Fenster mit Sprache (fast stille Fenster liefern Zufallswerte, Test Sam)
            res.append(int(np.argmax(correlate(y, x, 'valid')) - 4000))
    return res


a = sf.read(src, dtype='float32', always_2d=True)[0].mean(1); y, sr = sf.read(tmp, dtype='float32', always_2d=True)
lg = lags(a, y.mean(1))
if not lg: tmp.unlink(); raise SystemExit('Lokale Bereinigung: In der Aufnahme ist keine Sprache zu finden (still oder sehr kurz). Ton prüfen.')
lag = int(np.median(lg))
if lag:
    y = np.concatenate([y[lag:], np.zeros((lag, y.shape[1]), np.float32)]) if lag > 0 else np.concatenate([np.zeros((-lag, y.shape[1]), np.float32), y[:lag]])
rest = lags(a, y.mean(1))
if not (rest and max(map(abs, rest)) <= 4):
    tmp.unlink(); raise SystemExit(f'Lokale Bereinigung nicht synchron: {rest}')
sf.write(tmp, y, sr, subtype='PCM_24'); tmp.replace(dst)
(out / 'SOURCE.txt').write_text('local_ffmpeg_afftdn\n')
reel.record('08_enhance', [src], [dst])
log('OK', dst, f'(lokal, ohne Adobe; Filterverzögerung {lag} Samples ausgeglichen, Rest {rest})')
