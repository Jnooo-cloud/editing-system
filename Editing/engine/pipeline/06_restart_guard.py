"""Schritt 6 (FESTE REGEL): Neustart-Guard gegen Satzanfangs-Wiederholungen ("Der... Der ..."), danach Pausen in Sätzen zurück.
1. Jedes Kandidaten-Segment aus Schritt 5 wird EINZELN transkribiert (ASR des Gesamttons versteckt direkte Wiederholungen).
   Ein Segment fliegt raus, wenn es Präfix/ähnlich zum nächsten Segment desselben Takes MIT Wörtern ist oder ein abgebrochenes
   Wort enthält. Ein leerer Atem-Krümel dazwischen versteckte „und ich | und ich hab“, deshalb wird über Krümel hinweg verglichen.
2. Krümel ohne Wörter (< 0,4 s) an Take-Rändern fliegen raus; Krümel zwischen zwei behaltenen Segmenten sind Teil einer Pause.
3. Zusammenfügen: Nachbarn desselben Takes mit aufeinanderfolgendem `idx` werden wieder EIN Segment,
   die Pause dazwischen bleibt. Geschnitten wird nur, wo etwas entfernt wurde (Neustart, Krümel, manuelle Streichung).
Ergebnis: cutlist-v2-split.json (Segmente vor dem Zusammenfügen, für manuelle Streichungen), cutlist-v2.json (zusammengefügt),
cutlist-v2.restarts.json. Manuelle Streichung: Segment aus cutlist-v2-split.json löschen, dann `06_restart_guard.py --reel <id> --merge-only`.
Aufruf: zsh pipeline/run 06_restart_guard.py --reel <id> [--merge-only]"""
import re, difflib, tempfile, numpy as np, soundfile as sf
from pathlib import Path
from common import reel_from_argv, FIXED, log

reel, argv = reel_from_argv()
RG = FIXED['restart_guard']; CRUMB_S = RG.get('crumb_s', 0.4)
norm = lambda t: re.sub(r'[^a-zäöüß0-9 ]', '', t.lower().replace('-', ' ')).split()


def merge(cut):
    out, joined = [], []
    for s in cut:
        p = out[-1] if out else None
        if p and 'idx' in s and p['take'] == s['take'] and p.get('idx_last', p['idx']) + 1 == s['idx']:
            joined.append((s['take'], round(p['src_out_s'], 2), round(s['src_in_s'] - p['src_out_s'], 2)))
            p.update(src_out_frame=s['src_out_frame'], src_out_s=s['src_out_s'], idx_last=s['idx'], asr=(p.get('asr', '') + ' ' + s.get('asr', '')).strip())
        else:
            out.append(dict(s))
    return out, joined


if '--merge-only' in argv:
    split = reel.edit_json('cutlist-v2-split.json')
else:
    import plattform; src = {}
    def asr(s):
        c = s['clip']
        if c not in src:
            src[c] = sf.read(reel.analysis_wav(c))[0]
        x = np.concatenate([np.zeros(8000), src[c][int(s['src_in_s'] * 16000):int(s['src_out_s'] * 16000)], np.zeros(8000)])
        f = tempfile.mktemp(suffix='.wav'); sf.write(f, x, 16000)
        t = plattform.asr_text(f); Path(f).unlink(); return t
    reel.guard([reel.edit / 'cutlist-v1.json'])
    cut = reel.edit_json('cutlist-v1.json')
    for i, s in enumerate(cut):
        s.setdefault('idx', i)   # alte cutlist-v1 ohne idx
    texts = [asr(s) for s in cut]; keep, dropped = [], []
    for i, s in enumerate(cut):
        a = norm(texts[i])
        j = next((j for j in range(i + 1, len(cut)) if cut[j]['take'] != s['take'] or norm(texts[j])), None)   # nächstes Segment mit Wörtern
        if a and j is not None and cut[j]['take'] == s['take']:
            b = norm(texts[j]); head = ' '.join(b[:len(a) + 1])
            sim = difflib.SequenceMatcher(None, ' '.join(a), head).ratio(); dur = s['src_out_s'] - s['src_in_s']
            cutword = any(len(w) >= 3 and any(v.startswith(w) and v != w for v in b[:3]) for w in a)  # 'mit' -> 'mitarbeiter'
            if b[:len(a)] == a or sim > RG['similarity'] or (dur < RG['short_s'] and (a[0] == (b[0] if b else None) or cutword)):
                dropped.append({'segment': i + 1, 'take': s['take'], 'text': texts[i], 'next': texts[j], 'sim': round(sim, 2), 'dur': round(dur, 2)}); continue
        keep.append(dict(s, asr=texts[i]))
    split = []
    for i, s in enumerate(keep):   # Krümel ohne Wörter an Take-Rändern raus; zwischen zwei Nachbarn desselben Takes gehören sie zur Pause
        pv, nx = (keep[i - 1] if i else None), (keep[i + 1] if i + 1 < len(keep) else None)
        inner = pv and nx and pv['take'] == s['take'] == nx['take'] and pv['idx'] + 1 == s['idx'] == nx['idx'] - 1
        if not s['asr'] and s['src_out_s'] - s['src_in_s'] < CRUMB_S and not inner:
            dropped.append({'segment': s['idx'] + 1, 'take': s['take'], 'text': '', 'next': '', 'why': 'Krümel ohne Wörter am Take-Rand'}); continue
        split.append(s)
    reel.save_edit('cutlist-v2-split.json', split); reel.save_edit('cutlist-v2.restarts.json', dropped)
    for d in dropped:
        log('entfernt:', d['text'] or '(Krümel)', '->', d['next'])
merged, joined = merge(split)
reel.save_edit('cutlist-v2.json', merged)
reel.record('06_restart_guard', [reel.edit / 'cutlist-v1.json'] + [reel.analysis_wav(c['name']) for c in reel.clips], [reel.edit / 'cutlist-v2.json'])
log('Pausen in Sätzen bleiben drin (Take, Sekunde, Länge):', joined)
log(len(split), '->', len(merged), 'Segmente. Bitte die ASR-Texte in cutlist-v2.json einmal gegen das Skript lesen.')
