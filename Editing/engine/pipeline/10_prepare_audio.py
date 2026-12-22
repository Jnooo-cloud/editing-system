"""Schritt 10 (FESTE REGELN): Dialog pro Shot mit Überlappung + laut und sauber mastern.

Überlappung (fixed-rules.json -> overlap, bei 29,97 fps 8/3/1 Frames): jedes Segment läuft `tail` Frames über seinen
Schnittpunkt hinaus (nicht am Ende), der nächste Clip setzt mit Bild UND Ton `advance` Frames früher ein, der alte Ton bleibt
darunter voll laut und blendet nur über die letzten `fade` Frames aus; neuer Ton 3 ms Anti-Klick-Blende.
Start-Vorlauf: 1 Frame echtes Bild vor dem ersten Wort, der Ton blendet über 3 Frames
ab Frame 0 ein. Alles vor dem ersten Wort ist Raumton, der von 0 einblendet (roomtone_start); vor dem CTA 5 Frames Pause (cta_pause).
Schnittliste: edit/cutlist-v3.json (nach Einatmer-Trimmen, Schritt 8c), sonst cutlist-v2.json.
Lautheit: bereinigter Ton (Adobe) -> Hochpass + EIN langsamer Kompressor -> Gain -> 4x oversampelt
Transienten-Limiter -> Hauptlimiter. Ziel/Grenzen in fixed-rules.json -> loudness.
Alle Ergebnisse liegen in der aktuellen Version (reels/<id>/versions/<V>/), damit ältere Timelines ihren Ton behalten.
Aufruf: zsh pipeline/run 10_prepare_audio.py --reel <id> [--version V2] [--mode enhanced|orig]
"""
import subprocess
import numpy as np, soundfile as sf
from common import reel_from_argv, FIXED, loudness, cut_frames, log

reel, argv = reel_from_argv()
MODE = argv[argv.index('--mode') + 1] if '--mode' in argv else 'enhanced'
FPS, SR = reel.fps, 48000
OV = FIXED['overlap']; CF = cut_frames(FPS); ADV, POST, TAIL, FADE, LEAD, SFADE = CF['advance'], CF['post'], CF['tail'], CF['fade'], CF['lead'], CF['start_fade']
L = FIXED['loudness']
reel.assert_audio_writable()
OUT = reel.vaudio / f'roughcut-{MODE}'; OUT.mkdir(exist_ok=True)
ENH = reel.audio / 'enhanced' / f'{reel.id}-Selects-enhanced.wav'
CUT = 'cutlist-v3.json' if MODE == 'enhanced' and (reel.edit / 'cutlist-v3.json').exists() else 'cutlist-v2.json'
if MODE == 'enhanced' and CUT == 'cutlist-v2.json':
    log('HINWEIS: Einatmer-Trimmen (Schritt 8c) fehlt noch -> zsh pipeline/run 08c_breath_trim.py --reel', reel.id)
reel.guard([reel.edit / CUT, reel.edit / 'adobe-selects-map.json'] + ([ENH] if MODE == 'enhanced' else []))
reel.require_media_ok()
if MODE == 'enhanced' and ENH.exists():
    reel.require_step('08_enhance', [ENH])
cut = reel.edit_json(CUT); amap = reel.edit_json('adobe-selects-map.json')
# takes.json -> "hard_in": true = harter Schnitt IN diesen Take (ohne Nachlauf/Überlappung), für Versprecher mitten im Redefluss,
# wo der alte Ton sonst das nächste Wort überdeckt (docs/10: Jump-Cut mitten in einen Redefluss). Ausblende/Einblende je ~3-5 ms.
HARD = {t['id'] for t in reel.edit_json('takes.json') if t.get('hard_in')}


def ff(inp, af, out):
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', str(inp), '-af', af, '-c:a', 'pcm_f32le', str(out)], check=True)


if MODE == 'enhanced':
    src_file = ENH
    if not src_file.exists():
        raise SystemExit(f'{src_file} fehlt: Schritt 8 (Adobe) oder 8b (lokal) ausführen')
    raw, sr = sf.read(src_file, always_2d=True); assert sr == SR, sr
    tmp = OUT / '_in.wav'; sf.write(tmp, raw.mean(1), SR, subtype='FLOAT')
    comp = OUT / 'compressed.wav'; ff(tmp, L['compressor'], comp); tmp.unlink()
    comp_x = sf.read(comp)[0]

    def master_bus(x):
        i, o = OUT / '_bus_in.wav', OUT / '_bus_out.wav'; sf.write(i, x, SR, subtype='FLOAT')
        tl, ml = 10 ** (L['transient_limit_dbfs'] / 20), 10 ** (L['main_limit_dbfs'] / 20)
        ff(i, f"aresample=192000,alimiter=limit={tl:.4f}:attack=0.5:release=15:level=0:latency=1,"
              f"alimiter=limit={ml:.4f}:attack=5:release=150:level=0:latency=1,aresample=48000", o)
        y = sf.read(o)[0][:len(x)]; i.unlink(); o.unlink(); return np.pad(y, (0, len(x) - len(y)))
    gain = L['dialogue_target_lufs'] - float(loudness(comp_x, tmpdir=OUT)['input_i'])
    proc = {'source': (reel.audio / 'enhanced' / 'SOURCE.txt').read_text().strip() if (reel.audio / 'enhanced' / 'SOURCE.txt').exists() else '?',
            'chain': f"{L['compressor']} -> gain -> transient limiter {L['transient_limit_dbfs']} dBFS (0.5/15 ms) -> main limiter {L['main_limit_dbfs']} dBFS (5/150 ms), 4x oversampled",
            'iterations': []}
else:
    src = {c['name']: sf.read(reel.orig_wav(c['name']))[0].mean(1) for c in reel.clips}
    proc = {'note': 'Original-Kameraton, nur als Platzhalter'}


def get(clip, t0, t1):
    s0, s1 = round(t0 * SR), round(t1 * SR)
    if MODE == 'orig':
        return src[clip][s0:s1]
    for g in amap['segments']:
        if g['clip'] == clip and g['src_sample_start'] <= s0 and s1 <= g['src_sample_end']:
            o = g['selects_sample_start'] - g['src_sample_start']; return loud[s0 + o:s1 + o]
    raise ValueError(f'{clip} {t0:.2f}-{t1:.2f}s liegt nicht in den Adobe-Selects (Handles zu kurz?)')


SL = FIXED.get('start_lead', {}); ROOMTONE = SL.get('roomtone', False)
CTA = int(reel.cfg.get('cta_pause_frames', FIXED.get('cta_pause', {}).get('frames', 0)))   # Pause vor der letzten Zeile
LAST_TAKE = cut[-1]['take'] if cut else None


def roomtone_start(x, lead_n):
    """Alles vor dem ersten anhaltenden Wort wird sauberer Raumton, der von 0 einblendet (einer frühen Fassung/162, 30.09.2026: digitale Stille
    mit hartem Einsatz klang abrupt; Atmer/Lippenklicks vor dem Wort fliegen so mit raus). Raumton = leisestes 30-ms-Stück des Shots."""
    h5 = SR // 200; ev = 20 * np.log10(np.sqrt((x[:len(x) // h5 * h5].reshape(-1, h5) ** 2).mean(1)) + 1e-9)
    on = next((k for k in range(len(ev) - 4) if (ev[k:k + 4] > -24).all()), lead_n // h5) * h5 - round(.008 * SR)
    on = max(on, lead_n)
    w = h5 * 6; q = int(np.argmin([np.sqrt((x[i:i + w] ** 2).mean()) for i in range(0, max(1, len(x) - w), h5)])) * h5
    rt = x[q:q + w]; rt = np.concatenate([rt, rt[::-1]] * (on // max(1, len(rt)) + 2))[:on]
    xf = round(.006 * SR); y = rt * np.linspace(0, 1, on) ** 1.5
    y[-xf:] = y[-xf:] * np.linspace(1, 0, xf) + x[on - xf:on] * np.linspace(0, 1, xf); x[:on] = y
    return on


target, lowered = L['dialogue_target_lufs'], 0.0   # Ziel-Lautheit; wird nur gesenkt, wenn der Limiter sonst zu hart arbeitet (siehe unten)
for it in range(16 if MODE == 'enhanced' else 1):
    if MODE == 'enhanced':
        loud = comp_x * 10 ** (gain / 20)
    shots = []; pos = 0; mix = []
    for ix, s in enumerate(cut):
        a, b = s['src_in_frame'], s['src_out_frame']; last = ix == len(cut) - 1
        pz = CTA if (not last and CTA and cut[ix + 1]['take'] == LAST_TAKE and s['take'] != LAST_TAKE) else 0
        hard = not last and cut[ix + 1]['take'] in HARD and cut[ix + 1]['take'] != s['take']
        if not last and not pz and not hard:
            b += TAIL  # Nachlauf: Wortende klingt unter der Überlappung natürlich aus (nicht am Ende: dort wäre es nur Stille)
        b += pz  # vor dem CTA: keine Überlappung, der Shot läuft pz Frames weiter (echtes Bild + Raumton)
        lead = min(LEAD, a) if ix == 0 else 0; a -= lead  # Start-Vorlauf: echte Quellframes vor dem ersten Wort
        post = 0 if last or pz or hard else POST; adv = 0 if last or pz or hard else min(ADV, max(0, b - a - 3)); n = b - a + post
        if not last and not pz and not hard and adv < ADV and it == 0:   # sehr kurzes Stück (z. B. Rest nach einer Pause): weniger Überlappung statt 0-Frame-Clip
            log(f'Shot {ix + 1} (Take {s["take"]}) ist nur {b - a} Frames lang -> Überlappung hier {adv} statt {ADV} Frames')
        x = get(s['clip'], a / FPS, (a + n) / FPS).astype(np.float32).copy(); size = round(n / FPS * SR)
        x = np.pad(x, (0, max(0, size - len(x))))[:size]
        l0 = round(lead / FPS * SR); fi = round(OV['incoming_fade_s'] * SR); fo = round((FADE / FPS if not (last or pz or hard) else (.005 if hard else .02)) * SR)
        if lead and ROOMTONE:
            roomtone_start(x, l0)   # Raumton blendet von 0 ein, kein harter Einsatz
        else:
            if lead: x[:l0] = 0   # alte Regel (digital stumm), falls start_lead.roomtone = false
            x[l0:l0 + fi] *= np.linspace(0, 1, fi, endpoint=False)
        if ix == 0 and LEAD:   # Einblendung über start_fade Frames ab Frame 0 (bis ins erste Wort)
            sf_n = min(len(x), round(SFADE / FPS * SR)); x[:sf_n] *= np.linspace(0, 1, sf_n, endpoint=False)
        x[-fo:] *= np.linspace(1, 0, fo)
        path = OUT / f'{ix + 1:02}-take{s["take"]:02}-{s["clip"]}.wav'; sf.write(path, np.stack([x, x], 1), SR, subtype='PCM_24')
        shots.append(dict(s, shot=ix + 1, audio_path=str(path), audio_frames=n, video_src_in=a, video_src_out=b - adv,
                          record_in=pos, record_out=pos + b - a - adv, advance=adv, post=post, tail=0 if last or pz or hard else TAIL, lead=lead, cta_pause=pz, hard_out=hard))
        mix.append((round(pos / FPS * SR), x)); pos += b - a - adv
    M = np.zeros(round(pos / FPS * SR) + SR, np.float32)
    for o, x in mix:
        M[o:o + len(x)] += x
    M = M[:round(pos / FPS * SR)]
    if MODE != 'enhanced':
        dmeas = loudness(M, tmpdir=OUT); break
    pre = M.copy(); M = master_bus(M); h = 480; k = len(M) // h
    gr = 20 * np.log10(np.sqrt((pre[:k * h].reshape(k, h) ** 2).mean(1)) + 1e-9) - 20 * np.log10(np.sqrt((M[:k * h].reshape(k, h) ** 2).mean(1)) + 1e-9)
    grs = {q: round(float(np.percentile(gr, v)), 2) for q, v in (('p90', 90), ('p99', 99))}
    dmeas = loudness(M, tmpdir=OUT)
    proc['iterations'].append({'gain_db': round(gain, 2), 'I': dmeas['input_i'], 'TP': dmeas['input_tp'], 'limiter_gr_db': grs})
    d = target - float(dmeas['input_i'])
    if abs(d) < 0.3:
        # Seit 18.11.2026: Arbeitet der Limiter am Ziel zu hart (helle, spitze Stimmen, lokale Klangkurve), wird das Ziel in 0,5-LU-Schritten
        # gesenkt (höchstens 2 LU) statt abzubrechen. „Sauber“ geht vor „maximal laut“ (fixed-rules.json -> loudness.why).
        if grs['p99'] > L['limiter_gr_max_p99'] and lowered < L.get('target_lower_max_lu', 2.0):
            target -= 0.5; lowered += 0.5; gain -= 0.8; continue
        break
    gain += d * 1.6  # der Limiter frisst einen Teil jedes zusätzlichen dB
sf.write(OUT / 'dialogue-master-24.wav', np.stack([M, M], 1), SR, subtype='PCM_24')
if MODE == 'enhanced':
    last = proc['iterations'][-1]
    if lowered:
        proc['target_lowered_lu'] = lowered; log(f'HINWEIS: Ziel-Lautheit um {lowered} LU auf {target:.1f} LUFS gesenkt, weil der Limiter sonst zu hart gearbeitet hätte.')
    assert last['limiter_gr_db']['p99'] <= L['limiter_gr_max_p99'], ('Limiter arbeitet zu hart -> Ziel-LUFS senken', last)
res = {'mode': MODE, 'version': reel.version, 'fps': FPS, 'cutlist': CUT, 'overlap_frames': CF, 'frames': pos, 'seconds': pos / FPS, 'processing': proc, 'dialogue_measure': dmeas, 'shots': shots}
reel.save_edit(f'prepared-{MODE}.json', res)
reel.record('10_prepare_audio', [reel.edit / CUT, reel.edit / 'adobe-selects-map.json'] + ([ENH] if MODE == 'enhanced' else []),
            [reel.vedit / f'prepared-{MODE}.json', OUT / 'dialogue-master-24.wav'], versioned=True)
log(MODE, 'Frames', pos, f'{pos / FPS:.2f}s', 'I=', dmeas['input_i'], 'TP=', dmeas['input_tp'])
