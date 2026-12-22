"""Schritt 8c (FESTE REGEL): Einatmer an Take-Anfängen abschneiden. Läuft nach Adobe (8/8b), vor Schritt 10.

Warum: Die Spracherkennung schreibt Einatmer nie mit, und die Pegel-Grenzen (Schritt 5) halten ein Einatmen für einen leisen
Wortanfang: gleicher Pegel, und Adobe + Lautheit heben ihn weiter an. So rutschten Einatmer an den Take-Anfang.
Stimmhaftigkeit allein reicht nicht: ein lachendes Einatmen ist halb stimmhaft.
Muster am Take-ANFANG (erste window_s des bereinigten Tons, 10-ms-Fenster):
  [leiserer Laut] -> [echte Stille >= gap_min_s] -> [anhaltende Sprache]
  Sprach-Median = Median-Pegel der stimmhaften Fenster des ganzen Segments (Autokorrelation 70-400 Hz >= voiced)
  Lücke         = >= gap_min_s unter Median - gap_db, beginnt innerhalb max_pre_s, danach innerhalb 50 ms anhaltende Sprache
  Atmer         = hörbarer Teil vor der Lücke, >= min_breath_s lang, im Schnitt >= level_gap_db unter dem Median
  -> neuer Einstieg = Lückenende - keep_s
Absicherung: Jedes gekürzte Segment wird neu transkribiert. Ändert sich das erste Wort, wird die Kürzung verworfen.
Werte: config/fixed-rules.json -> breath_trim. Ergebnis: edit/cutlist-v3.json + analysis/breath-trim.json.
Aufruf: zsh pipeline/run 08c_breath_trim.py --reel <id>"""
import re, tempfile
import numpy as np, soundfile as sf
from pathlib import Path
from common import reel_from_argv, FIXED, save, log

reel, _ = reel_from_argv()
B = FIXED['breath_trim']; FPS = reel.fps; HOP = 0.01
ENH = reel.audio / 'enhanced' / f'{reel.id}-Selects-enhanced.wav'
if not ENH.exists():
    raise SystemExit(f'{ENH} fehlt: zuerst Schritt 8 (Adobe) oder 8b (lokal)')
reel.guard([reel.edit / 'cutlist-v2.json', reel.edit / 'adobe-selects-map.json', ENH])
reel.require_step('08_enhance', [ENH])
cut = reel.edit_json('cutlist-v2.json'); amap = reel.edit_json('adobe-selects-map.json')
x, sr = sf.read(ENH, always_2d=True); x = x.mean(1)


def enhanced(clip, t0, t1):
    s0, s1 = round(t0 * sr), round(t1 * sr)
    for g in amap['segments']:
        if g['clip'] == clip and g['src_sample_start'] <= s0 and s1 <= g['src_sample_end']:
            o = g['selects_sample_start'] - g['src_sample_start']; return x[s0 + o:s1 + o]
    raise ValueError(f'{clip} {t0:.2f}-{t1:.2f}s liegt nicht in den Adobe-Selects')


def frames(y):
    n = int(HOP * sr); w = int(0.03 * sr); out = []
    for i in range(0, len(y) - w, n):
        f = y[i:i + w] * np.hanning(w); rms = 20 * np.log10(np.sqrt((f ** 2).mean()) + 1e-9)
        ac = np.correlate(f, f, 'full')[w - 1:]; ac /= ac[0] + 1e-12; out.append((rms, ac[int(sr / 400):int(sr / 70)].max()))
    return np.array(out)


def runs(mask):
    r = []; k = 0
    while k < len(mask):
        if mask[k]:
            j = k
            while j < len(mask) and mask[j]:
                j += 1
            r.append((k, j)); k = j
        else:
            k += 1
    return r


import plattform
norm = lambda t: re.sub(r'[^a-zäöüß0-9 ]', '', t.lower()).split()


def first_word(clip, t0, t1):
    y = enhanced(clip, t0, t1); y16 = np.interp(np.arange(0, len(y), sr / 16000), np.arange(len(y)), y)
    f = tempfile.mktemp(suffix='.wav'); sf.write(f, np.concatenate([np.zeros(8000), y16, np.zeros(8000)]), 16000)
    w = norm(plattform.asr_text(f)); Path(f).unlink(); return w[0] if w else ''


out, rep = [], []
for i, s in enumerate(cut):
    if i == 0 or cut[i - 1]['take'] != s['take']:  # nur Take-Anfänge (innerhalb eines Takes schneidet Schritt 5 die Pausen)
        t0, t1 = s['src_in_s'], s['src_out_s']; body = frames(enhanced(s['clip'], t0, t1)); F = body[:int(B['window_s'] / HOP)]
        voiced = body[:, 1] >= B['voiced']
        med = float(np.median(body[voiced, 0])) if voiced.any() else float(np.median(body[:, 0]))
        speech = lambda k: k + 5 <= len(F) and (F[k:k + 5, 0] > med - 10).all()
        cand = [g for g in runs(F[:, 0] < med - B['gap_db']) if (g[1] - g[0]) * HOP >= B['gap_min_s'] and g[0] > 0
                and g[0] * HOP <= B['max_pre_s'] and any(speech(k) for k in range(g[1], min(len(F), g[1] + 5)))]
        r = {'take': s['take'], 'speech_median_db': round(med, 1), 'breath': False}
        if cand:
            g0, g1 = cand[-1]; pre = F[:g0]; aud = pre[pre[:, 0] > med - 32]
            lvl = 10 * np.log10((10 ** (aud[:, 0] / 10)).mean()) if len(aud) else -99
            r.update(gap_s=[round(g0 * HOP, 2), round(g1 * HOP, 2)], pre_audible_s=round(len(aud) * HOP, 2), pre_level_db=round(float(lvl), 1))
            if len(aud) * HOP >= B['min_breath_s'] and lvl <= med - B['level_gap_db']:
                f0 = round((t0 + max(0, g1 * HOP - B['keep_s'])) * FPS); new = f0 / FPS
                a, b = first_word(s['clip'], t0, t1), first_word(s['clip'], new, t1)
                r.update(first_word_before=a, first_word_after=b)
                if a == b and f0 < s['src_out_frame'] - 2:
                    r.update(breath=True, trimmed_s=round(new - t0, 3))
                    s = dict(s, src_in_frame=f0, src_in_s=round(new, 4), breath_trimmed=round(new - t0, 3))
                else:
                    r['rejected'] = 'erstes Wort hat sich geändert'
        rep.append(r)
    out.append(s)
reel.save_edit('cutlist-v3.json', out)
save(reel.analysis / 'breath-trim.json', rep)
reel.record('08c_breath_trim', [reel.edit / 'cutlist-v2.json', reel.edit / 'adobe-selects-map.json', ENH], [reel.edit / 'cutlist-v3.json'])
done = [r for r in rep if r['breath']]
log(f"Einatmer entfernt an {len(done)} von {len(rep)} Take-Anfängen:", [(r['take'], r['trimmed_s']) for r in done])
for r in rep:
    if r.get('rejected'):
        log(f"Take {r['take']}: Kürzung verworfen ({r['rejected']}: {r['first_word_before']!r} -> {r['first_word_after']!r})")
