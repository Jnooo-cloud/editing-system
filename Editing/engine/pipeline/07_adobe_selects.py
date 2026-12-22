"""Schritt 7: Selects-WAV für Adobe Podcast bauen (Takes + 1 s Handles, 1 s Stille dazwischen).
Übersteuerter Kameraton wird vorher mit -6 dB Headroom per ffmpeg adeclip repariert (FESTE REGEL).
Aufruf: python 07_adobe_selects.py --reel <id>  ->  audio/for-adobe/<id>-Selects.wav + edit/adobe-selects-map.json"""
import numpy as np, soundfile as sf
from common import reel_from_argv, ffmpeg, FIXED, log

reel, _ = reel_from_argv()
SR = 48000; H = 1.0; GAP = 1.0; D = FIXED['declip']
reel.guard([reel.orig_wav(c['name']) for c in reel.clips])
takes = reel.edit_json('takes.json'); src = {}; parts = []; seg = []; pos = 0
for t in takes:
    c = t['clip']
    if c not in src:
        src[c] = sf.read(reel.orig_wav(c))[0].mean(1)
    x = src[c]; s0 = max(0, int(round((t['in'] - H) * SR))); s1 = min(len(x), int(round((t['out'] + H) * SR)))
    parts += [x[s0:s1], np.zeros(int(GAP * SR))]
    seg.append({'take': t['id'], 'clip': c, 'src_sample_start': s0, 'src_sample_end': s1, 'selects_sample_start': pos})
    pos += s1 - s0 + int(GAP * SR)
y = np.concatenate(parts); out = reel.audio / 'for-adobe'; out.mkdir(exist_ok=True)
raw = out / f'{reel.id}-Selects-raw.wav'; sf.write(raw, y, SR, subtype='PCM_24')
clipped = int((np.abs(y) >= 10 ** (-0.1 / 20)).sum())
final = out / f'{reel.id}-Selects.wav'
if clipped > D['min_clipped_samples']:
    ffmpeg('-i', raw, '-af', D['filter'], '-c:a', 'pcm_s24le', final); log(f'{clipped} übersteuerte Samples -> declipped')
else:
    ffmpeg('-i', raw, '-c:a', 'pcm_s24le', final); log('kein Clipping, kein Declip nötig')
reel.save_edit('adobe-selects-map.json', {'sr': SR, 'handles_s': H, 'gap_s': GAP, 'declipped': clipped > D['min_clipped_samples'],
                                          'gain_db': -6 if clipped > D['min_clipped_samples'] else 0, 'segments': seg})
reel.record('07_adobe_selects', [reel.edit / 'takes.json'] + [reel.orig_wav(c) for c in src], [final, reel.edit / 'adobe-selects-map.json'])
log(final, round(len(y) / SR, 1), 's  ->  Schritt 8: Adobe Podcast')
