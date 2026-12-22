"""Referenzvideo für die Stil-Übernahme aufbereiten (19.11.2026).

Aus einem fremden Video, dessen Schnitt-Stil übernommen werden soll, wird Material gemacht, das sich lesen und ansehen lässt:
  eigene/referenzen/<name>/<video>            das eingeworfene Video (bleibt unverändert)
  eigene/referenzen/<name>/analyse/<video>/
      messung.json      Länge, Größe, Framerate, Schnitte im ganzen Bild und Wechsel je Bildhälfte (Zeitpunkte), Shot-Länge, Sprechtempo, Lautheit
      transkript.txt    was gesagt wird, mit Zeitstempeln      (worte.json: jedes Wort mit Zeit)
      bilder/           ein Bild kurz nach jedem Schnitt und dazwischen alle 1,5 s (Dateiname = Sekunde)
      bogen-N.jpg       Kontaktbögen: je 12 Bilder mit Zeitstempel, zum schnellen Überblick

Das ist nur die Vorarbeit. Die Auswertung (welche Elemente, wie nachbauen) macht Claude nach docs/14-STIL-AUS-REFERENZ.md.
Seit 26.11.2026 außerdem: Ton zerlegt (engine/ton.py: Sounds mit Zeit, Länge, Art, worauf sie landen; Musik ja/nein, Pegel unter der Stimme, Verlauf),
Schnittrhythmus und Kamera-Zoom als Zahlen, jeder Wert mit Herkunft (messung.json -> herkunft), werte.md als Messblatt, stilwerte.json als Vorschlag
fürs Stilprofil (sound.auto, music_below_dialogue_lu), ton-bilder/ mit Wellenform und Spektrogramm je gefundenem Sound zum Gegenprüfen.

Aufruf: zsh pipeline/run ../engine/referenz.py vorbereiten <name> [--neu]   (alle Videos im Ordner; --neu rechnet schon aufbereitete neu)
        zsh pipeline/run ../engine/referenz.py vergleichen <name> [<name2> …]  (mehrere Vorbilder in Zahlen: Stil gegen Geschmack, vergleich.md)
        zsh pipeline/run ../engine/referenz.py ton-zusatz [--ja]             (optional, rund 150 MB: Sounds auch unter der Stimme; ohne --ja nur die Ansage)
"""
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; REF = ROOT / 'eigene' / 'referenzen'
VIDEO = {'.mp4', '.mov', '.m4v', '.mkv', '.webm'}
sys.path.insert(0, str(ROOT / 'pipeline')); import plattform as _P; FFMPEG, FFPROBE = _P.ff('ffmpeg'), _P.ff('ffprobe')   # eine Stelle für alle Teile (pipeline/plattform.ff), ES_FFMPEG_DIR gilt überall
sys.path.insert(0, str(ROOT / 'pipeline')); import plattform; FONT = plattform.schrift()


def run(*a, **k):
    return subprocess.run([str(x) for x in a], capture_output=True, text=True, **k)


def messen(v):
    st = json.loads(run(FFPROBE, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate:stream_side_data=rotation:format=duration', '-of', 'json', v).stdout)
    s = st['streams'][0]; w, h = s['width'], s['height']
    if any(abs(d.get('rotation', 0)) == 90 for d in s.get('side_data_list', [])): w, h = h, w
    a, b = s['r_frame_rate'].split('/'); return {'dauer_s': round(float(st['format']['duration']), 2), 'breite': w, 'hoehe': h, 'fps': round(int(a) / int(b), 3)}


def szenenwerte(v, teil=''):
    """Ein Durchlauf je Bildteil: jedes Bild mit Bildwechsel-Wert über 0,10 (Zeit, Wert). Die Schwelle 0,30 ist eine Teilmenge davon,
    der Wert eines Bildes hängt nur am Bild davor (26.11.2026: drei statt sechs Durchläufe, gleiches Ergebnis, test_ton)."""
    r = run(FFMPEG, '-hide_banner', '-i', v, '-vf', f"{teil}scale=320:-2,select='gt(scene,0.10)',metadata=print:key=lavfi.scene_score", '-an', '-f', 'null', '-')
    out = []; t = None
    for z in r.stderr.splitlines():
        if m := re.search(r'pts_time:([\d.]+)', z): t = float(m.group(1))
        elif (m := re.search(r'lavfi\.scene_score=([\d.]+)', z)) and t is not None: out.append((t, float(m.group(1)))); t = None
    return out


def aus_werten(werte, dauer, schwelle=0.30):
    """Zeitpunkte harter Bildwechsel aus den Werten eines Durchlaufs. 0,30 findet Schnitte mit neuem Bild und Vollbild-Einblendungen; Sprünge im
    selben Bildausschnitt (Jump Cuts) brauchen 0,10 (gemessen 26.11.2026: 11 von 11 Schnitten eines eigenen Videos bei 0,10, keiner bei 0,30)."""
    out = []
    for t in sorted({round(t, 2) for t, s in werte if s > schwelle}):
        if 0.2 < t < dauer - 0.2 and (not out or t - out[-1] > 0.25): out.append(t)
    return out


def worte(v, ziel):
    """Wort-Zeiten per Parakeet (lokal). Ohne Sprache oder ohne Modell: leere Liste."""
    rk = Path(str(v) + '.words.json')   # Wortliste des Autocut Kit neben dem Video: dann keine eigene Erkennung
    if rk.exists():
        try: return [{'w': x['text'].strip(), 's': round(x['start'], 2), 'e': round(x['end'], 2)} for x in json.loads(rk.read_text())['words']]
        except (ValueError, KeyError, TypeError): pass
    sys.path.insert(0, str(ROOT / 'pipeline')); wav = ziel / '_ton.wav'
    if run(FFMPEG, '-y', '-v', 'error', '-i', v, '-ac', '1', '-ar', '16000', wav).returncode or not wav.exists(): return []
    try:
        import plattform; d = plattform.asr(str(wav), 15, 3)
    except (SystemExit, Exception) as e:
        print('Transkript nicht möglich:', str(e)[:120]); return []
    finally:
        wav.unlink(missing_ok=True)
    out = []
    for s in d.get('sentences', []):
        cur = None
        for t in s['tokens']:
            if t['text'].startswith(' ') or cur is None:
                if cur: out.append(cur)
                cur = {'w': t['text'].strip(), 's': round(t['start'], 2), 'e': round(t['end'], 2)}
            else: cur['w'] += t['text']; cur['e'] = round(t['end'], 2)
        if cur: out.append(cur)
    return out


def tonbild(v, t, ziel, breite=2.0, inst=None):
    """Prüfbild für einen gefundenen Sound, 2 s um die Stelle, rote Linie auf der Stelle. Mit Tonspuren oben Wellenform und Spektrogramm des
    Instrumentals (dort ist der Sound ohne Stimme zu sehen), darunter das Spektrogramm der Mischung. Zum Gegenprüfen mit dem Auge."""
    a = max(0.0, t - breite / 2); x = int((t - a) / breite * 900); quellen = ['-i', v]
    if inst is not None: quellen = ['-i', inst, '-i', v]
    teil = lambda k, n: (f"[{k}:a]atrim=start={a}:duration={breite},asetpts=PTS-STARTPTS,aformat=channel_layouts=mono,asplit=2[{n}w][{n}s];"
                         f"[{n}w]showwavespic=s=900x140:colors=0x4fc3f7,format=rgba[{n}w1];color=c=0x111111:s=900x140:d=1[{n}bg];[{n}bg][{n}w1]overlay=format=auto[{n}wb];"
                         f"[{n}s]showspectrumpic=s=900x220:legend=0:scale=log:fscale=log[{n}sp]")
    if inst is not None:
        g = teil(0, 'i') + ';' + teil(1, 'm') + f";[iwb][isp][mwb][msp]vstack=4,drawbox=x={x}:y=0:w=2:h=ih:color=red@0.9:t=fill,drawtext=fontfile={FONT}:text='{t:.2f} s  oben Instrumental, unten Mischung':fontsize=20:fontcolor=white:box=1:boxcolor=black@0.6:x=8:y=8[o]"
    else:
        g = teil(0, 'm') + f";[mwb][msp]vstack,drawbox=x={x}:y=0:w=2:h=ih:color=red@0.9:t=fill,drawtext=fontfile={FONT}:text='{t:.2f} s  Mischung':fontsize=20:fontcolor=white:box=1:boxcolor=black@0.6:x=8:y=8[o]"
    r = run(FFMPEG, '-v', 'error', '-y', *quellen, '-filter_complex', g, '-map', '[o]', '-frames:v', '1', ziel)
    return r.returncode == 0


HERKUNFT = {'dauer_s': 'gemessen', 'breite': 'gemessen', 'hoehe': 'gemessen', 'fps': 'gemessen', 'format': 'gemessen', 'schnitte': 'gemessen', 'shots': 'gemessen',
            'shot_mittel_s': 'gemessen', 'schnitte_pro_10s': 'gemessen', 'wechsel_obere_haelfte': 'gemessen', 'wechsel_untere_haelfte': 'gemessen', 'lautheit_lufs': 'gemessen',
            'woerter_pro_minute': 'gemessen', 'sprechanteil': 'gemessen', 'rhythmus': 'gemessen', 'kamera': 'gemessen (Bildvergleich; bei starker Bewegung des Sprechers unsicher)',
            'bild_geteilt': 'gemessen'}


def aufbereiten(v, neu=False):
    ziel = v.parent / 'analyse' / v.stem
    if (ziel / 'messung.json').exists() and not neu: print('schon aufbereitet:', v.name, '(neu rechnen: --neu)'); return ziel
    (ziel / 'bilder').mkdir(parents=True, exist_ok=True); m = messen(v); D = m['dauer_s']
    # Schnitt = beide Bildhälften wechseln zugleich (auch Jump Cuts im selben Ausschnitt). Wechselt nur eine Hälfte (Grafik oben, Sprecher unten), ist es eine Einblendung.
    wg, wo, wu = szenenwerte(v), szenenwerte(v, 'crop=iw:ih/2:0:0,'), szenenwerte(v, 'crop=iw:ih/2:0:ih/2,'); nah = lambda t, zs: any(abs(t - z) <= 0.08 for z in zs)
    oben, unten = aus_werten(wo, D, 0.10), aus_werten(wu, D, 0.10)
    grob = aus_werten(wg, D); o3, u3 = aus_werten(wo, D), aus_werten(wu, D)
    geteilt = sum(1 for t in o3 + u3 if not nah(t, grob)) >= 3   # geteiltes Bild: mehrere klare Wechsel nur in einer Hälfte
    fein = aus_werten(wg, D, 0.10)
    cuts = sorted({t for t in fein if not geteilt or (nah(t, oben) and nah(t, unten))} | set(grob)); m['bild_geteilt'] = geteilt
    oben = [t for t in oben if not nah(t, cuts)]; unten = [t for t in unten if not nah(t, cuts)]; halb = sorted(set(oben) | set(unten))
    grenzen = [0.0] + cuts + [D]; shots = [round(b - a, 2) for a, b in zip(grenzen, grenzen[1:])]
    m.update(datei=v.name, format='hoch' if m['hoehe'] > m['breite'] else 'quer', schnitte=cuts, shots=len(shots), shot_mittel_s=round(sum(shots) / len(shots), 2), shot_kuerzester_s=min(shots), shot_laengster_s=max(shots),
             schnitte_pro_10s=round(len(cuts) / D * 10, 1), wechsel_obere_haelfte=oben, wechsel_untere_haelfte=unten,
             wechsel_obere_haelfte_pro_10s=round(len(oben) / D * 10, 1), wechsel_untere_haelfte_pro_10s=round(len(unten) / D * 10, 1))
    lo = run(FFMPEG, '-hide_banner', '-i', v, '-af', 'ebur128', '-vn', '-f', 'null', '-').stderr; i = re.findall(r'I:\s+(-?[\d.]+) LUFS', lo)
    if i: m['lautheit_lufs'] = float(i[-1])
    ws = worte(v, ziel)
    if ws:
        sprech = sum(w['e'] - w['s'] for w in ws); m.update(woerter=len(ws), woerter_pro_minute=round(len(ws) / D * 60), erstes_wort_s=ws[0]['s'], sprechanteil=round(sprech / D, 2))
        (ziel / 'worte.json').write_text(json.dumps(ws, ensure_ascii=False)); zeilen, z = [], []
        for w in ws:   # Zeilen von etwa 3 Sekunden
            if z and (w['s'] - z[0]['s'] > 3 or re.search(r'[.!?]$', z[-1]['w'])): zeilen.append(z); z = []
            z.append(w)
        if z: zeilen.append(z)
        (ziel / 'transkript.txt').write_text('\n'.join(f"[{int(x[0]['s'] // 60)}:{x[0]['s'] % 60:05.2f}] " + ' '.join(w['w'] for w in x) for x in zeilen) + '\n')
    # Bilder: kurz nach jedem Schnitt (so sieht man, was der Schnitt bringt) und dazwischen in festem Abstand
    zeiten = sorted({0.3} | {round(c + 0.2, 2) for c in list(cuts) + halb} | {round(k * 1.5, 2) for k in range(1, int(D / 1.5) + 1)}); sauber = []
    for t in zeiten:
        if t < D - 0.1 and (not sauber or t - sauber[-1] >= 0.4): sauber.append(t)
    sauber = sauber[:120]
    for t in sauber:
        run(FFMPEG, '-v', 'error', '-y', '-ss', f'{t:.2f}', '-i', v, '-frames:v', '1', '-vf', 'scale=540:-2', '-q:v', '4', ziel / 'bilder' / f'{t:07.2f}.jpg')
    bilder = sorted((ziel / 'bilder').glob('*.jpg')); hoch = m['format'] == 'hoch'; je = 12 if hoch else 9; spalten = 6 if hoch else 3
    for n in range(0, len(bilder), je):
        teil = bilder[n:n + je]; eing = []; graph = []
        for k, b in enumerate(teil):
            eing += ['-i', b]; t = float(b.stem); ist_schnitt = any(abs(t - (c + 0.2)) < 0.05 for c in list(cuts) + halb)
            graph.append(f"[{k}:v]scale={270 if hoch else 480}:-2,drawtext=fontfile={FONT}:text='{int(t // 60)}\\:{t % 60:04.1f}{' Wechsel' if ist_schnitt else ''}':fontsize=20:fontcolor=white:box=1:boxcolor={'red' if ist_schnitt else 'black'}@0.75:boxborderw=5:x=6:y=6[b{k}]")
        graph.append(''.join(f'[b{k}]' for k in range(len(teil))) + (f'xstack=inputs={len(teil)}:grid={spalten}x{-(-len(teil) // spalten)}:fill=black' if len(teil) > 1 else 'null') + '[o]')
        run(FFMPEG, '-v', 'error', '-y', *eing, '-filter_complex', ';'.join(graph), '-map', '[o]', '-frames:v', '1', '-q:v', '4', ziel / f'bogen-{n // je + 1}.jpg')
    m['bilder'] = len(bilder); m['boegen'] = len(list(ziel.glob('bogen-*.jpg')))
    # Rhythmus, Kamera, Ton (26.11.2026): als Zahlen, jeder Wert mit Herkunft
    m['rhythmus'] = rhythmus(cuts, D)
    try: m['kamera'] = kamera(v, cuts, D)
    except Exception as e: m['kamera'] = {'fehler': str(e)[:200]}
    import ton
    t = ton.zerlegen(v, ws, cuts, halb); m['ton'] = t; tb = ziel / 'ton-bilder'; tb.mkdir(exist_ok=True); inst = None
    if ton.SPUREN.get('instrumental') is not None:
        import soundfile as sf; inst = ziel / '_instrumental.wav'; sf.write(inst, ton.SPUREN['instrumental'], ton.SR)
    for e in t['soundeffekte'][:8]:
        if tonbild(v, e['spitze_s'], tb / f"sound-{e['spitze_s']:07.2f}-{e['art']}.png", inst=inst): e['bild'] = f"ton-bilder/sound-{e['spitze_s']:07.2f}-{e['art']}.png"
    if inst: inst.unlink(missing_ok=True)
    m['herkunft'] = {**{k: HERKUNFT[k] for k in m if k in HERKUNFT}, **{'ton.' + k: v_ for k, v_ in t.get('herkunft', {}).items()}}
    (ziel / 'stilwerte.json').write_text(json.dumps({'sound': ton.stilwerte(t), 'zoom': {'_gemessen': m['kamera'].get('zoom_median'), '_dauer_s': m['kamera'].get('zoom_dauer_median_s')}}, indent=1, ensure_ascii=False))
    (ziel / 'messung.json').write_text(json.dumps(m, indent=1, ensure_ascii=False)); (ziel / 'werte.md').write_text(werte_md(m))
    print(f"{v.name}: {m['dauer_s']} s, {m['breite']}x{m['hoehe']}, {len(cuts)} Schnitte im ganzen Bild, {len(oben)} Wechsel oben, {len(unten)} unten, {m.get('woerter', 0)} Wörter, {m['bilder']} Bilder, {m['boegen']} Bögen")
    print(f"  Ton ({t['verfahren']}): {t['soundeffekte_anzahl']} Sounds ({', '.join(f'{k} {n}' for k, n in t['arten'].items() if n)}), Musik: {({True: 'ja', False: 'nein', None: 'unklar'})[t['musik'].get('ja')]}. Kamera: {m['kamera'].get('einstellungen_mit_zoom', 0)} Einstellungen mit Zoom, Median {m['kamera'].get('zoom_median')}")
    if not ton.zusatz_da(): print('  Hinweis: ohne Ton-Zusatz sind Sounds unter der Stimme kaum zu finden. Zusatz laden: referenz.py ton-zusatz (rund 150 MB, fragt vorher)')
    return ziel


def rhythmus(cuts, D):
    """Schnittrhythmus als Zahlen: Schnitte in den ersten 3 Sekunden, Verteilung der Einstellungslängen."""
    g = [0.0] + list(cuts) + [D]; sh = sorted(round(b - a, 2) for a, b in zip(g, g[1:])); q = lambda p: sh[min(len(sh) - 1, int(p * len(sh)))]
    return {'schnitte_erste_3s': sum(1 for c in cuts if c < 3), 'einstellung_p10_s': q(.1), 'einstellung_median_s': q(.5), 'einstellung_p90_s': q(.9),
            'einstellungen_verteilung': {'unter_1s': sum(1 for x in sh if x < 1), '1_bis_2s': sum(1 for x in sh if 1 <= x < 2), '2_bis_4s': sum(1 for x in sh if 2 <= x < 4), 'ab_4s': sum(1 for x in sh if x >= 4)}}


def kamera(v, cuts, D, schritt=0.25):
    """Kamerabewegung je Einstellung: Zoom-Stärke (Maßstab am Ende gegen den Anfang der Einstellung), Dauer bis 90 % des Zooms.
    Gemessen durch Vergleich verkleinerter Bilder (160 px): für jedes Bild der Maßstab, mit dem das erste Bild der Einstellung am besten passt.
    Bewegt sich der Sprecher stark, ist der Wert unsicherer; reine Schnitte ohne Zoom ergeben 1,0."""
    import numpy as np
    from scipy.ndimage import zoom as vergr
    r = subprocess.run([FFMPEG, '-v', 'error', '-i', str(v), '-vf', f'fps={1 / schritt},scale=160:-2,format=gray', '-f', 'rawvideo', '-'], capture_output=True)   # Rohbilder: Bytes, kein Text
    m = messen(v); w = 160; h = int(round(m['hoehe'] / m['breite'] * 160 / 2) * 2); n = len(r.stdout) // (w * h)
    if not n: return {}
    B = np.frombuffer(r.stdout[:n * w * h], np.uint8).reshape(n, h, w).astype(np.float32)
    def mass(a, b):   # Maßstab s, mit dem a (vergrößert um s, Mitte) b am besten trifft
        best = (1e18, 1.0)
        for s in np.arange(1.0, 1.36, 0.01):
            z = vergr(a, s, order=1); y0, x0 = (z.shape[0] - h) // 2, (z.shape[1] - w) // 2; c = z[y0:y0 + h, x0:x0 + w]
            ry, rx = int(h * .2), int(w * .2); e = float(np.abs(c[ry:-ry, rx:-rx] - b[ry:-ry, rx:-rx]).mean())
            if e < best[0]: best = (e, float(s))
        return best[1]
    g = [0.0] + list(cuts) + [D]; zooms = []
    for a, b in zip(g, g[1:]):
        i0, i1 = int(np.ceil((a + .1) / schritt)), int((b - .1) / schritt)
        if i1 - i0 < 2 or i1 >= n: continue
        ms = [mass(B[i0], B[k]) for k in range(i0, i1 + 1)]; end = ms[-1]; voll = next((k for k, x in enumerate(ms) if x - 1 >= (end - 1) * .9), len(ms) - 1)
        zooms.append({'von_s': round(a, 2), 'bis_s': round(b, 2), 'zoom': round(end, 2), 'dauer_s': round(voll * schritt, 2) if end > 1.02 else 0.0})
    mit = [z for z in zooms if z['zoom'] > 1.02]
    return {'einstellungen_gemessen': len(zooms), 'einstellungen_mit_zoom': len(mit), 'zoom_median': round(float(np.median([z['zoom'] for z in mit])), 2) if mit else 1.0,
            'zoom_max': max((z['zoom'] for z in mit), default=1.0), 'zoom_dauer_median_s': round(float(np.median([z['dauer_s'] for z in mit])), 2) if mit else 0.0, 'je_einstellung': zooms}


def werte_md(m):
    """Messblatt zum Abschreiben in STIL.md: jeder Wert mit Herkunft (gemessen, geschätzt). Was man nur im Bild sieht, trägt der Assistent als „gesehen“ ein."""
    t = m.get('ton') or {}; mu = t.get('musik') or {}; k = m.get('kamera') or {}; r = m.get('rhythmus') or {}; z = []
    def zeile(was, wert, her): z.append(f'| {was} | {wert} | {her} |')
    zeile('Länge', f"{m['dauer_s']} s", 'gemessen'); zeile('Format', f"{m['format']} {m['breite']}x{m['hoehe']}, {m['fps']} fps", 'gemessen')
    zeile('Bild geteilt', 'ja' if m.get('bild_geteilt') else 'nein', 'gemessen')
    zeile('Schnitte je 10 s', m.get('schnitte_pro_10s'), 'gemessen'); zeile('Schnitte in den ersten 3 s', r.get('schnitte_erste_3s'), 'gemessen')
    zeile('Einstellungslänge (10 % / Median / 90 %)', f"{r.get('einstellung_p10_s')} / {r.get('einstellung_median_s')} / {r.get('einstellung_p90_s')} s", 'gemessen')
    zeile('Wechsel oben / unten je 10 s', f"{m.get('wechsel_obere_haelfte_pro_10s')} / {m.get('wechsel_untere_haelfte_pro_10s')}", 'gemessen')
    zeile('Zoom (Median, stärkster)', f"{k.get('zoom_median')} / {k.get('zoom_max')} in {k.get('einstellungen_mit_zoom', 0)} von {k.get('einstellungen_gemessen', 0)} Einstellungen", m['herkunft'].get('kamera', 'gemessen'))
    zeile('Zoom-Dauer (Median)', f"{k.get('zoom_dauer_median_s')} s", m['herkunft'].get('kamera', 'gemessen'))
    zeile('Wörter je Minute', m.get('woerter_pro_minute'), 'gemessen'); zeile('Lautheit', f"{m.get('lautheit_lufs')} LUFS", 'gemessen')
    zeile('Sounds je 10 s', t.get('soundeffekte_pro_10s'), t.get('herkunft', {}).get('soundeffekte', 'geschätzt'))
    zeile('Arten der Sounds', ', '.join(f'{a} {n}' for a, n in (t.get('arten') or {}).items() if n) or 'keine', 'geschätzt (aus Länge und Klangfarbe)')
    zeile('Sounds landen auf', ', '.join(f'{a} {n}' for a, n in (t.get('landet_auf') or {}).items() if n) or '-', t.get('herkunft', {}).get('soundeffekte', 'geschätzt'))
    zeile('Schnitte mit Sound', f"{round((t.get('anteil_schnitte_mit_sound') or 0) * 100)} %" if t.get('anteil_schnitte_mit_sound') is not None else '-', t.get('herkunft', {}).get('soundeffekte', 'geschätzt'))
    zeile('Einblendungen mit Sound', f"{round((t.get('anteil_einblendungen_mit_sound') or 0) * 100)} %" if t.get('anteil_einblendungen_mit_sound') is not None else '-', t.get('herkunft', {}).get('soundeffekte', 'geschätzt'))
    zeile('Musik', {True: 'ja', False: 'nein', None: 'unklar'}[mu.get('ja')], mu.get('herkunft', 'geschätzt'))
    if mu.get('ja'):
        zeile('Musik unter der Stimme', f"{mu.get('unter_stimme_db')} dB", mu.get('herkunft')); zeile('Musik-Tempo', f"{mu.get('tempo_bpm')} BPM" if mu.get('tempo_bpm') else 'kein klarer Takt', mu.get('herkunft'))
        zeile('Musik setzt ein / fällt ab / setzt aus', f"{mu.get('einsatz_s')} s / {mu.get('abfallen_s')} / {mu.get('aussetzer_s')}", mu.get('herkunft'))
    return ('# Messblatt ' + m.get('datei', '') + '\n\nVerfahren Ton: ' + str(t.get('verfahren')) + '. Werte aus dem Bild, die nur du siehst (Schrift, Farben, Grafikart), trägst du in STIL.md als „gesehen“ ein.\n\n'
            '| Wert | Messung | Herkunft |\n|---|---|---|\n' + '\n'.join(z) + '\n')


def vergleichen(namen):
    """Mehrere Vorbilder in Zahlen: was kaum schwankt (Streuung unter 25 % des Mittels), ist der Stil, was stark schwankt, ist Geschmack."""
    import statistics as st
    ms = []
    for n in namen:
        for f in sorted((REF / Path(n).name / 'analyse').glob('*/messung.json')): ms.append((f.parent.name, json.loads(f.read_text())))
    if len(ms) < 2: raise SystemExit('Zum Vergleichen braucht es mindestens zwei aufbereitete Vorbilder (referenz.py vorbereiten <name>).')
    def hole(m, pfad):
        x = m
        for k in pfad.split('.'): x = x.get(k) if isinstance(x, dict) else None
        return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None
    GROESSEN = [('Schnitte je 10 s', 'schnitte_pro_10s'), ('Schnitte in den ersten 3 s', 'rhythmus.schnitte_erste_3s'), ('Einstellung Median (s)', 'rhythmus.einstellung_median_s'),
                ('Wechsel oben je 10 s', 'wechsel_obere_haelfte_pro_10s'), ('Zoom Median', 'kamera.zoom_median'), ('Zoom-Dauer (s)', 'kamera.zoom_dauer_median_s'),
                ('Wörter je Minute', 'woerter_pro_minute'), ('Lautheit (LUFS)', 'lautheit_lufs'), ('Sounds je 10 s', 'ton.soundeffekte_pro_10s'),
                ('Schnitte mit Sound', 'ton.anteil_schnitte_mit_sound'), ('Musik unter der Stimme (dB)', 'ton.musik.unter_stimme_db')]
    zeilen = []; gemeinsam = {}
    for name, pfad in GROESSEN:
        w = [hole(m, pfad) for _, m in ms]; da = [x for x in w if x is not None]
        if len(da) < 2: urteil = 'zu wenig Werte'; mittel = da[0] if da else None
        else:
            mittel = st.median(da); streu = st.pstdev(da); rel = streu / abs(st.mean(da)) if st.mean(da) else (0 if streu == 0 else 9)
            urteil = 'Stil (kaum Schwankung)' if rel < 0.25 else 'Geschmack (schwankt stark)'
            if rel < 0.25: gemeinsam[pfad] = round(mittel, 2)
        zeilen.append(f"| {name} | {' | '.join('-' if x is None else str(round(x, 2)) for x in w)} | {urteil} |")
    kopf = '| Größe | ' + ' | '.join(n[:24] for n, _ in ms) + ' | Urteil |\n|' + '---|' * (len(ms) + 2)
    md = '# Vergleich der Vorbilder\n\nStreuung unter 25 % des Mittels gilt als Stil, darüber als Geschmack. Alle Werte gemessen (Ton je nach Verfahren teils geschätzt, siehe Messblätter).\n\n' + kopf + '\n' + '\n'.join(zeilen) + '\n\n## Gemeinsamer Stil\n\n' + ('\n'.join(f'- {n}: {gemeinsam[p]}' for n, p in GROESSEN if p in gemeinsam) or '- nichts ist über alle Vorbilder stabil') + '\n'
    ziel = REF / Path(namen[0]).name / 'vergleich.md'; ziel.write_text(md); (ziel.with_suffix('.json')).write_text(json.dumps({'vorbilder': [n for n, _ in ms], 'gemeinsam': gemeinsam}, ensure_ascii=False, indent=1))
    print(md); print('VERGLEICH', ziel); return gemeinsam


def ton_zusatz(ja=False):
    """Optionalen Ton-Zusatz laden: onnxruntime (aus PyPI) und das Trennmodell UVR MDX-Net Inst HQ 3 (aus dem Modell-Verzeichnis des UVR-Projekts),
    zusammen rund 150 MB, nach tools/ton-zusatz. Prüfsumme des Modells wird verglichen. Ohne --ja nur die Ansage."""
    import shutil, hashlib, urllib.request, ton
    if ton.zusatz_da(): print('Ton-Zusatz ist schon da:', ton.ZUSATZ); return
    ansage = ('Ton-Zusatz: rund 150 MB (onnxruntime rund 80 MB, Trennmodell 67 MB) nach tools/ton-zusatz. Danach findet die Stil-Übernahme Sounds auch unter der Stimme '
              'und misst Musik genau. Rechenzeit gemessen: rund 20 s je Minute Video auf einem M-Chip, auf älteren Rechnern mehr. Modell: UVR MDX-Net Inst HQ 3 vom UVR-Projekt, die Lizenz '
              'des Modells nennt das Projekt nicht ausdrücklich; es wird nur geladen, nicht weitergegeben.')
    if not ja: print(ansage + '\nNICHTS GELADEN. Laden mit: referenz.py ton-zusatz --ja'); return
    print(ansage, flush=True); z = ton.ZUSATZ; (z / 'modell').mkdir(parents=True, exist_ok=True)
    uv = shutil.which('uv') or str(Path.home() / '.local' / 'bin' / 'uv')
    cmd = [uv, 'pip', 'install', '--quiet', '--python', sys.executable] if Path(uv).exists() else [sys.executable, '-m', 'pip', 'install', '--quiet']
    r = subprocess.run(cmd + ['--target', str(z / 'py'), 'onnxruntime'], capture_output=True, text=True)
    if r.returncode: raise SystemExit('onnxruntime ließ sich nicht laden: ' + (r.stderr or r.stdout)[-300:])
    for d in list((z / 'py').glob('numpy*')): shutil.rmtree(d, ignore_errors=True)   # das numpy des Pakets bleibt maßgeblich
    tmp = ton.MODELL.with_suffix('.teil'); urllib.request.urlretrieve(ton.MODELL_URL, tmp)
    h = hashlib.sha256(tmp.read_bytes()).hexdigest()
    if h != ton.MODELL_SHA256: tmp.unlink(); raise SystemExit(f'Trennmodell hat eine falsche Prüfsumme ({h[:12]}…), nichts übernommen.')
    tmp.replace(ton.MODELL); print('TON-ZUSATZ BEREIT', z)


def vorbereiten(name):
    d = REF / Path(name).name
    if not d.is_dir(): raise SystemExit(f'Ordner fehlt: {d}')
    vids = sorted(p for p in d.iterdir() if p.suffix.lower() in VIDEO)
    if not vids: raise SystemExit(f'Kein Video in {d}')
    for v in vids: aufbereiten(v, '--neu' in sys.argv)
    print('AUFBEREITET', d / 'analyse')


if __name__ == '__main__':
    a = sys.argv[1:]
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    if a[:1] == ['vorbereiten'] and len(a) >= 2:
        import lizenz; lizenz.pruefen(); vorbereiten(a[1])
    elif a[:1] == ['vergleichen'] and len(a) >= 2:
        import lizenz; lizenz.pruefen(); vergleichen([x for x in a[1:] if not x.startswith('--')])
    elif a[:1] == ['ton-zusatz']:
        import lizenz; lizenz.pruefen(); ton_zusatz('--ja' in a)
    else: sys.exit(__doc__)
