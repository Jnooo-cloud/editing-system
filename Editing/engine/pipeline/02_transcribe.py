"""Schritt 2: Lokale Transkription mit Parakeet (Wort-Zeitstempel, keine Uploads).
Transkribiert nur neu, wenn sich der Ton des Clips geändert hat.

Verschluckte Takes: Parakeet transkribiert lang am Stück (30-s-Stücke) und verschluckt dabei manchmal einen kompletten
Take; seine Wörter landen beim Abbruch davor. Deshalb meldet der Schritt jede Transkript-Lücke > 2 s, in der der Pegel Sprache
zeigt. So ein Fenster einzeln neu transkribieren (15-s-Stücke): fast immer steckt dort der vollständige Take.
Aufruf: zsh pipeline/run 02_transcribe.py --reel <id>                          ->  analysis/parakeet/<clip>.json + .txt
        zsh pipeline/run 02_transcribe.py --reel <id> --window CLIP START END  ->  analysis/parakeet/<clip>-window-<start>.json + Ausgabe"""
import json, time
import numpy as np, soundfile as sf
from common import reel_from_argv, FIXED, log

reel, argv = reel_from_argv()
out = reel.analysis / 'parakeet'; out.mkdir(exist_ok=True)
GAP_S = 2.0; TH = FIXED['pause_removal']['threshold']


def window(clip, a, b):
    """Fenster einzeln transkribieren (kurze Stücke). Zeiten absolut im Clip."""
    import plattform
    x, sr = sf.read(reel.analysis_wav(clip)); tmp = reel.analysis / f'_win-{clip}.wav'
    sf.write(tmp, x[int(a * sr):int(b * sr)], sr)
    d = plattform.asr(tmp, 15, 3); tmp.unlink()   # Parakeet auf dem Mac, faster-whisper auf dem portablen Weg (pipeline/plattform.py)
    for s in d['sentences']:
        s['start'] += a; s['end'] += a
        for t in s['tokens']:
            t['start'] += a; t['end'] += a
    f = out / f'{clip}-window-{a:.0f}.json'; f.write_text(json.dumps(d, ensure_ascii=False))
    for s in d['sentences']:
        print(f"{s['start']:8.3f}–{s['end']:8.3f}  {s['text'].strip()}")
    log(f'Gespeichert: {f.name}. Stimmt der Take hier, die Take-Grenzen in edit/takes.json danach setzen.')


def gaps(clip):
    """Transkript-Lücken > GAP_S, in denen der Pegel trotzdem Sprache zeigt (verschluckter Take?)."""
    d = json.loads((out / f'{clip}.json').read_text()); x, sr = sf.read(reel.orig_wav(clip), always_2d=True); m = x.mean(1); h = sr // 100; n = len(m) // h
    e = 20 * np.log10(np.sqrt((m[:n * h].reshape(n, h) ** 2).mean(1)) + 1e-12)
    thr = max(np.percentile(e, 95) + TH['relative_to_speech_db'], np.percentile(e, 10) + TH['above_noise_db'])
    ss = d['sentences']; found = []
    for p, q in zip(ss, ss[1:]):
        a, b = p['end'], q['start']
        if b - a > GAP_S and (e[int(a * 100):int(b * 100)] >= thr).mean() > 0.25:
            found.append((round(a, 1), round(b, 1)))
    return found


if '--window' in argv:
    i = argv.index('--window'); window(argv[i + 1], float(argv[i + 2]), float(argv[i + 3])); raise SystemExit(0)
reel.guard([reel.analysis_wav(c['name']) for c in reel.clips])
todo = [c['name'] for c in reel.clips if not reel.fresh(out / f"{c['name']}.json", [reel.analysis_wav(c['name'])])]
if todo:
    import plattform
for name in todo:
    t = time.monotonic(); wav = reel.analysis_wav(name)
    d = plattform.asr(wav, 30, 5)
    (out / f'{name}.json').write_text(json.dumps(d, ensure_ascii=False))
    (out / f'{name}.txt').write_text('\n'.join(f"{s['start']:8.3f}–{s['end']:8.3f}  {s['text'].strip()}" for s in d['sentences']) + '\n')
    reel.mark_fresh(out / f'{name}.json', [wav])
    log(name, f'{time.monotonic() - t:.1f}s', len(d['sentences']), 'Sätze')
for c in reel.clips:
    if c['name'] not in todo:
        log(c['name'], 'schon transkribiert (Ton unverändert)')
    for a, b in gaps(c['name']):
        log(f"PRÜFEN {c['name']}: {a}–{b} s kein Text, aber Sprache im Ton (verschluckter Take?) -> "
            f"zsh pipeline/run 02_transcribe.py --reel {reel.id} --window {c['name']} {max(0, a - 1):.0f} {b + 1:.0f}")
reel.record('02_transcribe', [reel.analysis_wav(c['name']) for c in reel.clips], [out / f"{c['name']}.json" for c in reel.clips])
log('Nächster Schritt: Takes auswählen -> edit/takes.json (siehe docs/13-OHNE-DAVINCI.md)')
