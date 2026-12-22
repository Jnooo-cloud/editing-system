"""Schritt 5 (feste Schnittregel): Kandidaten-Schnitte an Pausen innerhalb der Takes UND Stille am Take-Anfang/-Ende kürzen.

Seit ist der Split an Pausen nur ein KANDIDAT für den
Neustart-Guard (6): Jedes Segment trägt `idx`. Schritt 6 entfernt Neustarts/Krümel und fügt danach alle Nachbarn desselben Takes
wieder zusammen. Pausen innerhalb eines Satzes bleiben also drin; geschnitten wird nur dort, wo etwas rausfliegt.

Take-Ränder: Die ASR-Grenzen liegen oft 0,2-0,4 s neben dem echten Sprachbeginn/-ende, manchmal mehrere Sekunden
(Parakeet dehnt das letzte Wort in die Stille, Test Sam: 9 s). Deshalb wird jeder Take am Pegel ausgerichtet:
vorn bleiben edge_lead_s vor dem ersten Laut, hinten edge_tail_s nach dem letzten Laut (Ausklang). Mehr als 0,5 s
gekürzte Rand-Stille wird gemeldet (Take-Grenze prüfen). Dieselbe Pegel-Schwelle wie für die Pausen.

Die Stille-Schwelle richtet sich nach dem Clip (Sprachpegel p95 + relative_to_speech_db, mindestens Rauschpegel +
above_noise_db, begrenzt auf min/max_dbfs). So werden leise und laute Mikros, Räume mit und ohne Rauschen gleich behandelt.
Bewusst KEIN Abgleich mit den Wort-Zeitstempeln: Parakeet setzt sie im Gesamt-Transkript zu ungenau (es verschluckt sogar
Wiederholungen wie "Der... Der"); im Tag-152-Test hätte das alle drei echten Pausen samt Fehlstarts blockiert.
Absicherung stattdessen: jede geschnittene Lücke steht in analysis/pauses.json, der Neustart-Guard (6) prüft jedes Segment
per ASR, und 17_qa prüft den Export auf fehlende Wörter. Werte: config/fixed-rules.json -> pause_removal.
Ergebnis: edit/cutlist-v1.json, analysis/pauses.json + Vorhör-WAV audio/cutlist-v1-preview.wav.
Aufruf: zsh pipeline/run 05_build_cutlist.py --reel <id>"""
import numpy as np, soundfile as sf
from common import reel_from_argv, FIXED, save, log

reel, _ = reel_from_argv()
PR = FIXED['pause_removal']; TH = PR['threshold']; MIN_GAP, KEEP = PR['min_gap_s'], PR['keep_s']
LEAD, TAIL = PR.get('edge_lead_s', 0.04), PR.get('edge_tail_s', 0.08)
FPS = reel.fps
takes = reel.edit_json('takes.json')
reel.require_media_ok(); reel.guard([reel.orig_wav(c['name']) for c in reel.clips])
aud, env, thr = {}, {}, {}
for c in {t['clip'] for t in takes}:
    x, sr = sf.read(reel.orig_wav(c)); aud[c] = (x, sr); m = x.mean(1); h = sr // 100; n = len(m) // h
    env[c] = e = 20 * np.log10(np.sqrt((m[:n * h].reshape(n, h) ** 2).mean(1)) + 1e-12)
    inside = np.zeros(n, bool)
    for t in takes:
        if t['clip'] == c:
            inside[int(t['in'] * 100):int(t['out'] * 100)] = True
    speech, noise = float(np.percentile(e[inside], 95)), float(np.percentile(e, 10))
    thr[c] = float(np.clip(max(speech + TH['relative_to_speech_db'], noise + TH['above_noise_db']), TH['min_dbfs'], TH['max_dbfs']))
    log(f'{c}: Sprache p95 {speech:.1f} dBFS, Rauschen p10 {noise:.1f} dBFS -> Stille-Schwelle {thr[c]:.1f} dBFS')


segs, pauses, edges = [], [], []
for t in takes:
    c = t['clip']; e = env[c]; a, b = t['in'], t['out']; i0, i1 = int(a * 100), int(b * 100)
    loud = np.nonzero(e[i0:i1] >= thr[c])[0]
    if len(loud) == 0:
        raise SystemExit(f"Take {t['id']} ({c} {a}-{b}) enthält keine Sprache über der Schwelle {thr[c]:.1f} dBFS: Take-Grenzen prüfen (03_words.py).")
    na, nb = max(a, a + loud[0] / 100 - LEAD), min(b, a + (loud[-1] + 1) / 100 + TAIL)
    if na - a >= MIN_GAP or b - nb >= MIN_GAP:  # Rand-Stille kürzen
        edges.append({'take': t['id'], 'clip': c, 'cut_start_s': round(na - a, 2), 'cut_end_s': round(b - nb, 2)})
        a = na if na - a >= MIN_GAP else a; b = nb if b - nb >= MIN_GAP else b; i0, i1 = int(a * 100), int(b * 100)
    # Rand von Hand versetzt (Workspace-Zeitleiste): rand_in_s / rand_out_s in takes.json, negativ = früher. Gilt nach der Pegel-Ausrichtung.
    a = max(0.0, a + t.get('rand_in_s', 0)); b = min(len(e) / 100, b + t.get('rand_out_s', 0)); i0, i1 = int(a * 100), int(b * 100)
    sil = e[i0:i1] < thr[c]; n = len(sil); cur = a; j = 0
    while j < n:
        if not sil[j]:
            j += 1; continue
        k = j
        while k < n and sil[k]:
            k += 1
        g0, g1 = a + j / 100, a + k / 100
        if j > 0 and k < n and g1 - g0 >= MIN_GAP:
            segs.append([t['id'], c, cur, g0 + KEEP]); cur = g1 - KEEP
            pauses.append({'take': t['id'], 'clip': c, 'start_s': round(g0, 2), 'len_s': round(g1 - g0, 2)})
        j = k
    segs.append([t['id'], c, cur, b])
out = []
for s in segs:
    f0 = round(s[2] * FPS); f1 = round(s[3] * FPS)
    if f1 - f0 < 2:
        continue
    out.append({'idx': len(out), 'take': s[0], 'clip': s[1], 'src_in_frame': f0, 'src_out_frame': f1, 'src_in_s': round(f0 / FPS, 4), 'src_out_s': round(f1 / FPS, 4)})
reel.save_edit('cutlist-v1.json', out)
save(reel.analysis / 'pauses.json', {'thresholds_dbfs': thr, 'pauses': pauses, 'take_edges': edges})
wav = []
for s in out:
    x, sr = aud[s['clip']]; wav.append(x[int(s['src_in_s'] * sr):int(s['src_out_s'] * sr)])
sf.write(reel.audio / 'cutlist-v1-preview.wav', np.concatenate(wav), 48000, subtype='PCM_24')
reel.record('05_build_cutlist', [reel.edit / 'takes.json'] + [reel.orig_wav(c) for c in aud],
            [reel.edit / 'cutlist-v1.json'])
log('Pausen-Kandidaten (Take, Sekunde, Länge; bleiben drin, außer Schritt 6 entfernt dort etwas):', [(p['take'], p['start_s'], p['len_s']) for p in pauses])
log('gekürzte Rand-Stille (Take, vorn s, hinten s):', [(x['take'], x['cut_start_s'], x['cut_end_s']) for x in edges])
for x in edges:
    if max(x['cut_start_s'], x['cut_end_s']) > 0.5:
        log(f"PRÜFEN: Take {x['take']} hatte {max(x['cut_start_s'], x['cut_end_s']):.1f} s Stille am Rand. Die ASR-Grenze lag daneben: "
            f"stimmt der Satz noch (letztes Wort wirklich gesagt)? -> 03_words.py markiert Wörter in Stille.")
log(len(out), 'Segmente', round(sum(s['src_out_frame'] - s['src_in_frame'] for s in out) / FPS, 2), 's')
