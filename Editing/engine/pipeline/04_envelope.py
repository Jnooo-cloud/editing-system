"""Hilfe beim Verfeinern der Take-Grenzen: 10-ms-Pegelverlauf (dBFS) um Anfang/Ende jedes Takes.
Nur Kandidatensuche, keine Entscheidung. Aufruf: python 04_envelope.py --reel <id>"""
import numpy as np, soundfile as sf
from common import reel_from_argv

reel, _ = reel_from_argv()
takes = reel.edit_json('takes.json'); cache = {}
def env(clip):
    if clip not in cache:
        x, sr = sf.read(reel.orig_wav(clip)); x = x.mean(1); h = sr // 100; n = len(x) // h
        cache[clip] = 20 * np.log10(np.sqrt((x[:n * h].reshape(n, h) ** 2).mean(1) + 1e-12))
    return cache[clip]
def show(e, t0, t1):
    return ' '.join(f'{v:.0f}' for v in e[max(0, int(t0 * 100)):int(t1 * 100)])
for t in takes:
    e = env(t['clip'])
    print(f"#{t['id']} {t['clip']} Grundrauschen(p10)={np.percentile(e, 10):.0f} dB")
    print('  IN  %.2f..%.2f: ' % (t['in'] - 0.6, t['in'] + 0.3) + show(e, t['in'] - 0.6, t['in'] + 0.3))
    print('  OUT %.2f..%.2f: ' % (t['out'] - 0.4, t['out'] + 0.9) + show(e, t['out'] - 0.4, t['out'] + 0.9))
