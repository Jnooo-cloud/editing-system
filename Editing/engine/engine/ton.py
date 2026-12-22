"""Ton eines Vorbild-Videos zerlegen (26.11.2026): Stimme, Musik und Soundeffekte trennen, so gut es ohne Hören geht, und als Messung ablegen.

Zwei Stufen:
  leicht (immer, nur numpy/scipy, im Grundpaket): Sprache aus den Wort-Zeiten des Transkripts, Soundeffekte als plötzliche Anstiege, die nicht
      wie ein Wortanfang klingen, Musik aus den Lücken zwischen den Wörtern. Unter durchgehender Sprache sieht die leichte Stufe weniger.
  mit Tonspuren (optional, `referenz.py ton-zusatz`): ein Trennmodell (UVR MDX-Net Inst HQ 3, ONNX, rund 67 MB, onnxruntime auf dem
      Prozessor) teilt in Stimme und Instrumental. Soundeffekte und Musik werden dann auf dem Instrumental gemessen, auch unter der Stimme.

Je Soundeffekt: Zeitpunkt, Länge, Art (whoosh, klick, schlag, ton, sonstig), Pegel, worauf er landet (schnitt, einblendung, wort, frei).
Musik: ja oder nein, Tempo, Lautheit unter der Stimme, wo sie einsetzt, abfällt und aussetzt.
Jeder Wert trägt seine Herkunft: gemessen (gerechnet aus Ton oder Bild), geschätzt (aus einem Teil hochgerechnet oder unsicher).
Die Art eines Sounds ist eine Einordnung aus Länge und Klangfarbe, kein Hören: Ein Klick kann auch ein kurzer Schlag sein.
"""
import json, os, subprocess, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SR = 22050; HOP = 220   # 10 ms je Rahmen
ZUSATZ = Path(os.environ.get('ES_TON_ZUSATZ') or ROOT / 'tools' / 'ton-zusatz'); MODELL = ZUSATZ / 'modell' / 'UVR-MDX-NET-Inst_HQ_3.onnx'
MODELL_SHA256 = '317554b07fe1ea5279a77f2b1520a41ea4b93432560c4ffd08792c30fddf9adc'; MODELL_URL = 'https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/UVR-MDX-NET-Inst_HQ_3.onnx'
SPUREN = {}; ARTEN = ('whoosh', 'klick', 'schlag', 'ton', 'sonstig'); AEHNLICH = 0.6


def _ffmpeg():
    sys.path.insert(0, str(ROOT / 'pipeline')); import plattform; return plattform.ff()


def laden(quelle, sr=SR, kanaele=1):
    """Ton einer Datei als float32 (Samples x Kanäle bzw. Samples), über ffmpeg."""
    r = subprocess.run([_ffmpeg(), '-v', 'error', '-i', str(quelle), '-vn', '-ac', str(kanaele), '-ar', str(sr), '-f', 'f32le', '-'], capture_output=True)
    x = np.frombuffer(r.stdout, np.float32)
    return x.reshape(-1, kanaele) if kanaele > 1 else x


def db(x): return 20 * np.log10(np.maximum(x, 1e-9))


def rahmen(x):
    n = len(x) // HOP; return x[:n * HOP].reshape(n, HOP)


def spektrum(x, n=1024):
    """Betrag des Spektrums je 10-ms-Rahmen (Fenster n), Frequenzachse in Hz."""
    pad = np.pad(x, (n // 2, n // 2)); k = (len(pad) - n) // HOP + 1
    idx = np.arange(n)[None, :] + HOP * np.arange(k)[:, None]
    S = np.abs(np.fft.rfft(pad[idx] * np.hanning(n), axis=1)).astype(np.float32)
    return S, np.fft.rfftfreq(n, 1 / SR)


def sprachmaske(worte, n, rand=0.06):
    """True in Rahmen, in denen gesprochen wird (aus den Wort-Zeiten, mit kleinem Rand)."""
    m = np.zeros(n, bool)
    for w in worte or []:
        a, b = int(max(0, w['s'] - rand) * 100), int((w['e'] + rand) * 100); m[a:min(n, b)] = True
    return m


def merkmale(S, f, a, b):
    """Klang eines Ausschnitts (Rahmen a..b): Schwerpunkt, Flachheit, Anteil unter 250 Hz, Tonhaftigkeit (stärkster Ton gegen den Rest)."""
    E = S[a:b].mean(0) + 1e-9; p = E ** 2
    zentrum = float((f * p).sum() / p.sum()); flach = float(np.exp(np.log(E).mean()) / E.mean()); tief = float(p[f < 250].sum() / p.sum())
    band = (f > 300) & (f < 8000); tonal = float(E[band].max() / (np.median(E[band]) + 1e-9)) if band.any() else 0.0
    return zentrum, flach, tief, tonal


def einordnen(dauer, zentrum, flach, tief, tonal, anstieg):
    """Grobe Art aus Länge, Anstieg und Klangfarbe. Eingestellt an den mitgelieferten Sounds (26.11.2026): Ein Whoosh schwillt an (Anstieg ab
    0,1 s), auch wenn er tief klingt; ein Schlag (Boom) ist ein tiefer, fast reiner Ton oder setzt hart ein; ein Klick ist sehr kurz oder ein kurzes Rauschen."""
    if dauer < 0.1: return 'klick'
    if tief > 0.6 and flach < 0.15: return 'schlag'
    if anstieg >= 0.1 and dauer >= 0.25: return 'whoosh'
    if tonal > 100 and flach < 0.2: return 'ton'
    if anstieg < 0.05 and tief > 0.5: return 'schlag'
    if flach > 0.6 and dauer < 0.25: return 'klick'
    return 'sonstig'


def soundeffekte(x, worte, mit_spuren=False, stimme=None):
    """Plötzliche Anstiege, die kein Wortanfang sind. x: Mischung (leicht) oder Instrumental (mit Tonspuren).
    Anstieg gegen den Grundpegel der letzten halben Sekunde (ein Whoosh steigt über 50 bis 100 ms an, nicht in einem Rahmen).
    Mit Tonspuren: Reste der Stimme im Instrumental sind 25 bis 35 dB leiser als die Stimme; ein Sound liegt höchstens 22 dB darunter."""
    R = rahmen(x); n = len(R); lv = db(np.sqrt((R ** 2).mean(1)) + 1e-9); S, f = spektrum(x); S = S[:n]
    m = sprachmaske(worte, n)
    from scipy.ndimage import percentile_filter
    grund = np.r_[np.full(55, np.percentile(lv[:55], 20)), percentile_filter(lv, 20, size=100, mode='nearest')[:-55]][:n]   # Grundpegel: unteres Fünftel von 1,05 s bis 0,05 s vorher
    ls = None
    if stimme is not None:
        RS = rahmen(stimme)[:n]; ls = db(np.sqrt((RS ** 2).mean(1)) + 1e-9); ls = np.maximum.reduce([np.roll(ls, k) for k in range(-10, 11)])   # Stimme ±0,1 s
        SV = spektrum(stimme)[0][:n]
    schwelle = 12 if mit_spuren else 14; out = []; i = 5
    while i < n - 2:
        drueber = lambda j: lv[j] > -45 and lv[j] - grund[i] > schwelle
        if drueber(i) and not drueber(i - 1):   # erster Rahmen, in dem beide Bedingungen zusammen gelten
            spitze = i + int(np.argmax(lv[i:i + 40])); top = lv[spitze]
            ende = spitze + int(np.argmax(np.r_[lv[spitze:spitze + 200] < top - 15, True]))
            beginn = i
            while beginn > 0 and lv[beginn - 1] > grund[i] + 4 and i - beginn < 20: beginn -= 1   # weicher Einstieg: dort beginnt der Sound
            dauer = (ende - beginn) / 100; z, fl, tf, tn = merkmale(S, f, beginn, max(beginn + 2, ende))
            wortanfang = any(abs(w['s'] - i / 100) < 0.08 for w in worte or [])
            redet = bool(m[i]) or wortanfang
            if mit_spuren and top < -40: echt = False   # leiser als jeder echte Sound der Probe (−20 bis −26 dB), Rauschen oder Stimmrest
            elif mit_spuren:   # Stimmrest im Instrumental: gleiches Spektrum wie die Stimme zur selben Zeit; ein Sound hat sein eigenes
                if ls is None: echt = True
                else:
                    a_, b_ = beginn, max(beginn + 3, min(ende, beginn + 30)); u, v = np.log1p(S[a_:b_].mean(0)), np.log1p(SV[a_:b_].mean(0)); u, v = u - u.mean(), v - v.mean()
                    aehnlich = float((u * v).sum() / (np.sqrt((u * u).sum() * (v * v).sum()) + 1e-9))
                    echt = top - ls[spitze] >= -22 or (top - ls[spitze] >= -32 and aehnlich < AEHNLICH)
            else: echt = not redet   # ohne Tonspuren nur außerhalb der Sprache: an Wortanfängen ist ein Sound von einer Silbe nicht verlässlich zu trennen (Probe 26.11.: 27 Fehlalarme)
            if echt:
                out.append({'t': round(beginn / 100, 2), 'spitze_s': round(spitze / 100, 2), 'dauer_s': round(dauer, 2), 'pegel_db': round(float(top), 1),
                            'art': einordnen(dauer, z, fl, tf, tn, (spitze - beginn) / 100), 'unter_sprache': bool(redet),
                            'klang': {'zentrum_hz': round(z), 'flach': round(fl, 2), 'tief': round(tf, 2), 'tonal': round(tn, 1)}})
                i = max(ende, i + 25); continue
        i += 1
    return out


def landung(fx, schnitte, einblendungen, worte, fenster=0.15):
    """Worauf ein Sound landet: Schnitt (ganzes Bild), Einblendung (Wechsel in einer Bildhälfte), Wortanfang, sonst frei.
    Gezählt wird Anfang oder Spitze des Sounds; ein Whoosh hat seine Spitze oft auf dem Schnitt."""
    for e in fx:
        ts = (e['t'], e['spitze_s']); nah = lambda zs: min((abs(z - t) for z in zs for t in ts), default=9)
        if nah(schnitte) <= fenster: e['landet'] = 'schnitt'
        elif nah(einblendungen) <= fenster: e['landet'] = 'einblendung'
        else:
            w = min(worte or [], key=lambda w: min(abs(w['s'] - t) for t in ts), default=None)
            e['landet'] = 'wort' if w and min(abs(w['s'] - t) for t in ts) <= 0.12 else 'frei'
            if e['landet'] == 'wort': e['wort'] = w['w']
    return fx


def an_stellen(x, stellen, stimme=None, worte=None):
    """Für jede Stelle (Schnitt, Einblendung): liegt ein Sound darauf? Gezielter als die allgemeine Suche, weil Musik den Grundpegel hebt:
    Höchster Pegel in -0,40 bis +0,12 s gegen den Median davor (-1,4 bis -0,6 s) und danach (+0,5 bis +1,2 s). Mindestens 6 dB darüber = Sound.
    Mit Tonspuren auf dem Instrumental; dort darf die Stelle nicht nur Stimmrest sein (höchstens 26 dB unter der Stimme)."""
    R = rahmen(x); lv = db(np.sqrt((R ** 2).mean(1)) + 1e-9); n = len(lv); out = []
    ls = db(np.sqrt((rahmen(stimme)[:n] ** 2).mean(1)) + 1e-9) if stimme is not None else None
    for t in stellen:
        i = int(t * 100); a, b = max(0, i - 40), min(n, i + 12)
        umg = np.r_[lv[max(0, i - 140):max(0, i - 60)], lv[min(n, i + 50):min(n, i + 120)]]
        if b <= a or len(umg) < 10: out.append(None); continue
        k = a + int(np.argmax(lv[a:b])); hub = float(lv[k] - np.median(umg))
        ok = hub >= 6 and lv[k] > -45 and (ls is None or lv[k] - ls[max(0, k - 10):k + 10].max() >= -26)
        if ok and ls is None and any(w['s'] - 0.12 <= k / 100 <= w['e'] for w in worte or []): out.append(None); continue   # ohne Tonspuren: Spitze in einem Wort, nicht zu trennen
        out.append({'t': round(t, 2), 'sound': bool(ok), 'hub_db': round(hub, 1), 'spitze_s': round(k / 100, 2)})
    return out


def lufs(x, sr=SR):
    """Lautheit nach EBU R128 (integriert, LUFS) über ffmpeg, wie das Programm den Musikpegel einstellt."""
    import re, tempfile, soundfile as sf
    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as f: p = f.name
    try:
        sf.write(p, x, sr); r = subprocess.run([_ffmpeg(), '-hide_banner', '-i', p, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True)
        i = re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr); return float(i[-1]) if i else None
    finally: os.unlink(p)


def musik(x, worte, fx, mit_spuren=False, stimme=None):
    """Liegt Musik unter dem Video? Leicht: aus den Lücken zwischen den Wörtern (ohne Soundeffekte). Mit Tonspuren: aus dem Instrumental."""
    R = rahmen(x); n = len(R); lv = db(np.sqrt((R ** 2).mean(1)) + 1e-9); m = sprachmaske(worte, n, 0.08)
    frei = np.ones(n, bool)
    for e in fx: frei[int(e['t'] * 100):int((e['t'] + e['dauer_s'] + 0.1) * 100)] = False
    mess = (frei if mit_spuren else (~m & frei)); mess[:10] = False
    if mess.sum() < 50: return {'ja': None, 'herkunft': 'geschätzt', 'grund': 'zu wenig Stellen ohne Sprache, um Musik zu messen'}
    S, f = spektrum(x); S = S[:n]; band = (f > 80) & (f < 6000)
    E = S[:, band]; flach = np.exp(np.log(E + 1e-9).mean(1)) / (E.mean(1) + 1e-9)
    # Musik = anhaltender, tonaler Pegel deutlich über dem Grundrauschen. Raumrauschen ist leise und flach, Musik lauter und tonal.
    boden = float(np.percentile(lv[mess], 10)); tonal = flach < 0.35
    an = mess & (lv > -55) & tonal; anteil = float(an.sum() / mess.sum())
    ja = anteil > 0.5 and float(np.median(lv[mess])) > -50
    res = {'ja': bool(ja), 'anteil_mit_musik': round(anteil, 2), 'herkunft': 'gemessen' if mit_spuren else 'geschätzt',
           'grund': 'aus dem Instrumental (Tonspuren)' if mit_spuren else 'aus den Lücken zwischen den Wörtern; unter der Stimme nicht hörbar'}
    if not ja: return res
    # Lautheit unter der Stimme: Musikpegel gegen Stimmpegel (RMS, dB)
    sp = (stimme if stimme is not None else x); RS = rahmen(sp)[:n]; ls = db(np.sqrt((RS ** 2).mean(1)) + 1e-9); sm = sprachmaske(worte, n)
    res['sprechanteil'] = round(float(sm.mean()), 2) if n else 0.0
    if sm.any():
        res['unter_stimme_db'] = round(float(np.median(ls[sm]) - np.median(lv[an])), 1)
    if mit_spuren and stimme is not None:   # in LU wie im Programm (music_below_dialogue_lu): Lautheit der Stimme gegen Lautheit des Instrumentals
        try:
            a_, b_ = lufs(stimme), lufs(x)   # Instrumental ganz: kurze Sounds tragen kaum zur integrierten Lautheit bei, Ausschneiden nahm Musik mit (Probe 26.11.)
            if a_ is not None and b_ is not None: res['unter_stimme_lu'] = round(a_ - b_, 1)
        except Exception: pass
    # Verlauf in Sekunden: Einsatz, Abfallen (mehr als 6 dB leiser als der Median), Aussetzer (unter Grundrauschen + 6 dB, mindestens 0,7 s)
    sek = []
    for s in range(n // 100):
        z = mess[s * 100:(s + 1) * 100]; sek.append(float(np.median(lv[s * 100:(s + 1) * 100][z])) if z.sum() >= 15 else None)
    da = [v for v in sek if v is not None]; mitte = float(np.median([v for v in da if v > boden + 6] or da))
    res['einsatz_s'] = next((float(s) for s, v in enumerate(sek) if v is not None and v > boden + 6), None)
    res['abfallen_s'] = [float(s) for s, v in enumerate(sek) if v is not None and boden + 6 < v < mitte - 6]
    aus = []; lauf = None
    for s, v in enumerate(sek):
        still = v is not None and v <= boden + 6 and res['einsatz_s'] is not None and s > res['einsatz_s']
        if still and lauf is None: lauf = s
        if not still and lauf is not None:
            if s - lauf >= 1: aus.append([float(lauf), float(s)])
            lauf = None
    res['aussetzer_s'] = aus; res['verlauf_db_je_s'] = [round(v, 1) if v is not None else None for v in sek]
    res['tempo_bpm'] = tempo(x if mit_spuren else np.where(np.repeat(mess, HOP)[:len(x)], x[:len(np.repeat(mess, HOP))], 0))
    return res


def tempo(x):
    """Tempo aus der Autokorrelation der Anschläge, 60 bis 190 Schläge je Minute (wie rea-video audio.py). None, wenn kein klarer Takt."""
    S, f = spektrum(x); fl = np.maximum(0, np.diff(np.log1p(S[:, f < 6000]), axis=0)).sum(1); fl -= fl.mean()
    if len(fl) < 400 or not fl.any(): return None
    ac = np.correlate(fl, fl, 'full')[len(fl) - 1:]; ac /= ac[0] + 1e-9
    lo, hi = int(6000 / 190), int(6000 / 60); k = lo + int(np.argmax(ac[lo:hi])); staerke = float(ac[k])
    if staerke < 0.15: return None
    bpm = 6000 / k
    while bpm < 75: bpm *= 2
    return round(bpm, 1)


# ---------- optionaler Zusatz: Trennung in Stimme und Instrumental ----------
def zusatz_da():
    if (ZUSATZ / 'py').is_dir() and str(ZUSATZ / 'py') not in sys.path: sys.path.append(str(ZUSATZ / 'py'))   # hinten: numpy des Pakets bleibt maßgeblich
    try:
        import onnxruntime  # noqa: F401
    except Exception: return False
    return MODELL.exists()


def trennen(quelle):
    """Stimme und Instrumental mit MDX-Net (ONNX). Liefert (stimme, instrumental) als Mono bei 22.050 Hz. Rechnet in Stücken auf dem Prozessor.
    Verfahren wie UVR: STFT 7680/1024 bei 44,1 kHz, das Modell sagt das Instrumental voraus, Stimme = Mischung minus Instrumental."""
    import onnxruntime as ort
    x = laden(quelle, 44100, 2).T.astype(np.float32)   # 2 x N
    sess = ort.InferenceSession(str(MODELL), providers=['CPUExecutionProvider']); inp = sess.get_inputs()[0]; dim_f, dim_t = inp.shape[2], inp.shape[3]
    nfft, hop = 7680, 1024; seg = hop * (dim_t - 1); trim = nfft // 2; gen = seg - 2 * trim
    pad = gen - x.shape[1] % gen; mix = np.concatenate([np.zeros((2, trim)), x, np.zeros((2, pad + trim))], 1)
    win = np.hanning(nfft + 1)[:-1].astype(np.float32); out = []
    for i in range(0, mix.shape[1] - 2 * trim, gen):
        w = mix[:, i:i + seg]
        spec = np.stack([_stft(c, nfft, hop, win) for c in w])[:, :dim_f]   # 2 x F x T komplex
        z = np.concatenate([spec.real, spec.imag])[None].astype(np.float32)
        y = sess.run(None, {inp.name: z})[0][0]
        c = y[:2] + 1j * y[2:]; full = np.zeros((2, nfft // 2 + 1, c.shape[2]), np.complex64); full[:, :dim_f] = c
        wav = np.stack([_istft(full[k], nfft, hop, win, seg) for k in range(2)])
        out.append(wav[:, trim:-trim])
    inst = np.concatenate(out, 1)[:, :x.shape[1]]; stimme = x[:, :inst.shape[1]] - inst
    from scipy.signal import resample_poly
    mono = lambda a: resample_poly(a.mean(0), 1, 2).astype(np.float32)
    return mono(stimme), mono(inst)


def _stft(x, n, hop, win):
    x = np.pad(x, (n // 2, n // 2)); k = (len(x) - n) // hop + 1; idx = np.arange(n)[None, :] + hop * np.arange(k)[:, None]
    return np.fft.rfft(x[idx] * win, axis=1).T


def _istft(S, n, hop, win, laenge):
    fr = np.fft.irfft(S.T, n=n, axis=1) * win; out = np.zeros(laenge + n); norm = np.zeros(laenge + n)
    for i, f in enumerate(fr): out[i * hop:i * hop + n] += f; norm[i * hop:i * hop + n] += win ** 2
    out = out / np.maximum(norm, 1e-8); return out[n // 2:n // 2 + laenge]


# ---------- alles zusammen ----------
def zerlegen(quelle, worte, schnitte, einblendungen, spuren=None):
    """Ton eines Videos zerlegen. spuren=True nutzt den Zusatz (wenn da), False nie, None automatisch. Liefert ein dict für messung.json."""
    import time
    t0 = time.time(); mit = zusatz_da() if spuren is None else (spuren and zusatz_da()); x = laden(quelle); dauer = len(x) / SR
    if dauer < 0.5:   # Vorbild ohne Tonspur (oder fast leer): ein ehrliches „kein Ton“ statt eines Absturzes, messung.json wird trotzdem geschrieben
        return {'verfahren': 'kein Ton', 'rechenzeit_s': round(time.time() - t0, 1), 'soundeffekte': [], 'soundeffekte_anzahl': 0, 'soundeffekte_pro_10s': 0, 'arten': {a: 0 for a in ARTEN},
                'landet_auf': {z: 0 for z in ('schnitt', 'einblendung', 'wort', 'frei')}, 'schnitte_gezielt': [], 'einblendungen_gezielt': [], 'anteil_schnitte_mit_sound': None, 'anteil_einblendungen_mit_sound': None,
                'musik': {'ja': None, 'herkunft': 'kein Ton im Video'}, 'herkunft': {'soundeffekte': 'kein Ton im Video', 'arten': 'kein Ton im Video', 'musik': 'kein Ton im Video'}}
    stimme = inst = None
    if mit:
        stimme, inst = trennen(quelle); SPUREN['stimme'], SPUREN['instrumental'] = stimme, inst   # für Prüfbilder (referenz.tonbild)
    fx = landung(soundeffekte(inst if mit else x, worte, mit, stimme), schnitte, einblendungen, worte)
    mu = musik(inst if mit else x, worte, fx, mit, stimme)
    arten = {a: sum(1 for e in fx if e['art'] == a) for a in ARTEN}; ziele = {z: sum(1 for e in fx if e['landet'] == z) for z in ('schnitt', 'einblendung', 'wort', 'frei')}
    res = {'verfahren': 'mit Tonspuren (MDX-Net)' if mit else 'leicht (ohne Trennmodell)', 'rechenzeit_s': round(time.time() - t0, 1),
           'soundeffekte': fx, 'soundeffekte_anzahl': len(fx), 'soundeffekte_pro_10s': round(len(fx) / max(dauer, 1) * 10, 2), 'arten': arten, 'landet_auf': ziele,
           'schnitte_gezielt': (sg := an_stellen(inst if mit else x, schnitte, stimme, worte)), 'einblendungen_gezielt': (eg := an_stellen(inst if mit else x, einblendungen, stimme, worte)),
           'anteil_schnitte_mit_sound': round(sum(1 for z in sg if z and z['sound']) / max(1, sum(1 for z in sg if z)), 2) if any(sg) else None,   # unklare Stellen zählen nicht mit
           'anteil_einblendungen_mit_sound': round(sum(1 for z in eg if z and z['sound']) / max(1, sum(1 for z in eg if z)), 2) if any(eg) else None,
           'musik': mu,
           'herkunft': {'soundeffekte': 'gemessen' if mit else 'gemessen nur außerhalb der Sprache (ohne Ton-Zusatz), unter der Stimme nicht erfasst', 'arten': 'geschätzt (aus Länge und Klangfarbe)', 'musik': mu.get('herkunft')}}
    if mit and stimme is not None:
        res['stimme_db'] = round(float(db(np.sqrt((stimme ** 2).mean()))), 1)
    return res


def stilwerte(ton, duck_db=3.5):
    """Was der Schnitt aus der Messung übernimmt: Stilprofil -> sound (auto-Sounds an Schnitten und Einblendungen, Musikpegel)."""
    ART = {'whoosh': 'whoosh', 'klick': 'click', 'schlag': 'boom', 'ton': 'plop', 'sonstig': 'plop'}
    def haupt(ziel):
        c = {}
        for e in ton['soundeffekte']:
            if e['landet'] == ziel: c[e['art']] = c.get(e['art'], 0) + 1
        for z in ton.get('schnitte_gezielt' if ziel == 'schnitt' else 'einblendungen_gezielt') or []:   # Art des nächsten gefundenen Sounds an der Stelle
            if z and z['sound']:
                e = min(ton['soundeffekte'], key=lambda e: abs(e['spitze_s'] - z['spitze_s']), default=None)
                if e and abs(e['spitze_s'] - z['spitze_s']) < .5: c[e['art']] = c.get(e['art'], 0) + 1
        return max(c, key=c.get) if c else ('whoosh' if any(z and z['sound'] for z in ton.get('schnitte_gezielt' if ziel == 'schnitt' else 'einblendungen_gezielt') or []) else None)
    auto = {'use': True}
    for ziel, anteil in (('schnitt', ton.get('anteil_schnitte_mit_sound')), ('einblendung', ton.get('anteil_einblendungen_mit_sound'))):
        a = haupt(ziel)
        if a and anteil: auto[ziel] = {'art': ART[a], 'anteil': anteil, '_gemessen': f'{a}, {round(anteil * 100)} % der Stellen'}
    out = {'auto': auto if len(auto) > 1 else {'use': False}}
    mu = ton.get('musik') or {}
    if mu.get('ja') and (mu.get('unter_stimme_lu') is not None or mu.get('unter_stimme_db') is not None):
        w = mu.get('unter_stimme_lu') if mu.get('unter_stimme_lu') is not None else mu['unter_stimme_db']
        # Das Programm stellt den Pegel vor dem Ducken unter der Sprache ein (music_duck_db, Standard 3,5 dB); gemessen ist er danach
        out['music_below_dialogue_lu'] = round(max(6.0, min(30.0, float(w) - duck_db * float(mu.get('sprechanteil') or 0))), 1)
        out['_musik'] = f"Musik {w} {'LU' if mu.get('unter_stimme_lu') is not None else 'dB (RMS, geschätzt)'} unter der Stimme ({mu.get('herkunft')})" + (f", Tempo {mu['tempo_bpm']} BPM" if mu.get('tempo_bpm') else '')
    return out


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) >= 1 and Path(a[0]).exists():
        w = json.loads(Path(a[1]).read_text()) if len(a) > 1 and Path(a[1]).exists() else []
        print(json.dumps(zerlegen(a[0], w, [], []), ensure_ascii=False, indent=1)[:4000])
    else: sys.exit(__doc__)
