"""Hilfe beim Take-Auswählen: Wörter mit Zeitstempeln für einen Zeitbereich eines Clips.
Wörter, unter denen der Pegel durchgehend leise ist, bekommen ein „(STILLE?)“: Parakeet ergänzt manchmal ein Wort, das nie
gesagt wurde (Test Sam: „… Views habe.“), oder dehnt das letzte Wort in die Stille. So ein Wort nie als Take-Ende nehmen.
Aufruf: zsh pipeline/run 03_words.py --reel <id> CLIP START END"""
import numpy as np, soundfile as sf
from common import reel_from_argv, words, FIXED

reel, a = reel_from_argv()
c, s0, s1 = a[0], float(a[1]), float(a[2])
x, sr = sf.read(reel.orig_wav(c), dtype='float32', always_2d=True); m = x.mean(1); h = sr // 100; n = len(m) // h
e = 20 * np.log10(np.sqrt((m[:n * h].reshape(n, h) ** 2).mean(1)) + 1e-12)
TH = FIXED['pause_removal']['threshold']
thr = float(np.clip(max(np.percentile(e, 95) + TH['relative_to_speech_db'], np.percentile(e, 10) + TH['above_noise_db']), TH['min_dbfs'], TH['max_dbfs']))
out = []
for w, s, t in words(reel, c):
    if s0 <= s <= s1:
        seg = e[int(s * 100):max(int(s * 100) + 1, int(t * 100))]
        loud = (seg >= thr).mean() if len(seg) else 0
        out.append(f'{w}[{s:.2f}-{t:.2f}]' + (' (STILLE?)' if loud < 0.1 else ''))
print('  '.join(out))
