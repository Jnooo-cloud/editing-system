"""Selbsttest mit synthetischem Material (kein eigenes Video nötig). Prüft Installation UND Schnittlogik:
Mediencheck, Pausenschnitt, Neustart-Guard (eingebauter Fehlstart), Einatmer-Trimmen, Timeline mit Spuren V1-V5, Look (LUT),
Belegkarte mit Marker, B-Roll-Vollbild, Demo-Split, Captions, Hook-Text (TikTok-Look), SFX, HEVC-Export, Start-Schutz,
QA (inkl. Lippensync) und Versionen.

  create   erzeugt reels/selbsttest/ (Kameraclip mit deutscher Sprachausgabe "Anna", Beleg-PNG, B-Roll) + takes.json
  plan     schreibt edit/EDIT-PLAN.json aus dem Transkript (nach Schritt 2)
  check    vergleicht das Ergebnis mit dem erwarteten Ergebnis und gibt BESTANDEN / NICHT BESTANDEN aus

Den ganzen Ablauf fährt engine/durchlauf.py selbsttest (ohne DaVinci). Der alte DaVinci-Ablauf (all, Schritte 09 bis 16) liegt seit 26.11.2026 im Archiv.
--stil: Take 1 mit Bild hinter dem Kopf, Take 3 als 50/50 (Testbild unten, Transition Full -> 50/50 mit Whoosh),
Take 4 mit einem Keyword-Stack. Für den Kunden-Funktionstest in der Einrichtung bleibt es aus.
--quer (seit 1.1): derselbe Test im Querformat (Kameraclip 1920x1080, Timeline und Export 1920x1080, Caption-Zeile unten, Karte neben dem Sprecher,
Vollbild-B-Roll statt Demo-Split). Nicht zusammen mit --stil.
Aufruf: zsh pipeline/run selftest.py create|plan|check|all [--stil | --quer | --quadrat]"""
import os, re, shutil, subprocess, sys
from pathlib import Path
import numpy as np, soundfile as sf
from common import ROOT, save, load, log, safe_zone

RID = __import__('os').environ.get('SELBSTTEST_ID', 'selbsttest'); D = ROOT / 'reels' / RID; M = D / 'media'; SR = 48000; FPS = '30000/1001'
import plattform
FONT = plattform.schrift(); TON = Path(__file__).resolve().parent / 'selbsttest-ton'   # fertig gesprochene Sätze für Rechner ohne die Mac-Sprachausgabe
QUER = '--quer' in sys.argv; SIZE = (1920, 1080) if QUER else (1080, 1920)
QUADRAT = '--quadrat' in sys.argv   # Beitragsvideo 1:1 (seit 1.3): Hochformat-Clip, Video 1080 x 1080, Bild wird zugeschnitten
# (Text für die Sprachausgabe, Take-Text wie ihn ein Agent aus dem Transkript übernimmt)
TAKES = [('Das ist der Selbsttest [[slnc 380]] für dein neues Schnittsystem.', 'Das ist der Selbsttest für dein neues Schnittsystem.'),
         ('Hier kommt [[slnc 500]] Hier kommt eine Zahl. Dreiundzwanzig Prozent mehr Tempo.', 'Hier kommt eine Zahl. Dreiundzwanzig Prozent mehr Tempo.'),
         ('So sieht ein Vollbild Beleg aus.', 'So sieht ein Vollbild Beleg aus.'),
         ('Und so sieht ein Demo Split aus. Der Test ist bestanden.', 'Und so sieht ein Demo Split aus. Der Test ist bestanden.')]


def sh(*a):
    subprocess.run([str(x) for x in a], check=True)


def tts(text, out):
    fertig = TON / (out.stem.lstrip('_') + '.flac')
    if shutil.which('say') is None or os.environ.get('ES_SELBSTTEST_TON'):   # Windows: mitgelieferte Aufnahme derselben Sätze
        x, _ = sf.read(fertig, dtype='float32'); return x
    aiff = out.with_suffix('.aiff')
    try: subprocess.run(['say', '-v', 'Anna', '-r', '185', '-o', str(aiff), text], check=True, timeout=60)
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError):   # 24.11.2026: die Sprachausgabe von macOS hing einmal zwei Stunden. Dann die mitgelieferte Aufnahme nehmen.
        aiff.unlink(missing_ok=True); print('Sprachausgabe antwortet nicht, nehme die mitgelieferte Aufnahme', flush=True); x, _ = sf.read(fertig, dtype='float32'); return x
    x = np.frombuffer(subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(aiff), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-']), np.float32)
    aiff.unlink(); e = np.abs(x) > 10 ** (-40 / 20); i = np.flatnonzero(e)
    return x[max(0, i[0] - 240):i[-1] + 240] * 0.5  # ~ -12 dBFS Spitze wie ein Kameramikro


def create():
    if D.exists():
        raise SystemExit(f'{D} existiert schon (zum Neuanlegen den Ordner löschen).')
    M.mkdir(parents=True); (D / 'edit').mkdir()
    rng = np.random.default_rng(7); parts, takes, pos = [np.zeros(SR)], [], SR
    for i, (say_text, text) in enumerate(TAKES, 1):
        x = tts(say_text, M / f'_t{i}.wav')
        takes.append({'id': i, 'clip': 'CAM1', 'in': round(pos / SR - 0.05, 3), 'out': round((pos + len(x)) / SR + 0.06, 3), 'text': text})
        parts += [x, np.zeros(int(1.2 * SR))]; pos += len(x) + int(1.2 * SR)
    a = np.concatenate(parts); a += rng.normal(0, 10 ** (-62 / 20), len(a)).astype(np.float32)  # Raumrauschen
    sf.write(M / 'cam1.wav', np.stack([a, a], 1), SR, subtype='PCM_24'); dur = len(a) / SR
    sh('ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'gradients=s={SIZE[0]}x{SIZE[1]}:r={FPS}:c0=0x2b3a55:c1=0x7a5a3f:speed=0.008:d={dur}',
       '-i', M / 'cam1.wav', '-vf', f"drawtext=fontfile={FONT}:text='SELBSTTEST':fontsize=110:fontcolor=white@0.85:x=(w-tw)/2:y=h*0.2,"
       f"drawtext=fontfile={FONT}:text='%{{frame_num}}':fontsize=70:fontcolor=white@0.6:x=(w-tw)/2:y=h*0.62,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709",
       *plattform.encoder('h264', 14), '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
       '-c:a', 'pcm_s24le', '-shortest', '-movflags', '+write_colr', M / 'CAM1.mov')
    (M / 'cam1.wav').unlink()
    for f in M.glob('_t*.wav'): f.unlink()
    (M / 'Assets').mkdir()
    sh('ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=white:s=1000x640', '-frames:v', '1', '-vf',
       f"drawtext=fontfile={FONT}:text='Tempo-Studie 2026':fontsize=58:fontcolor=0x222222:x=60:y=60,"
       f"drawtext=fontfile={FONT}:text='23 %':expansion=none:fontsize=230:fontcolor=black:x=60:y=200,"
       f"drawtext=fontfile={FONT}:text='mehr Tempo durch Schnitt ohne Pausen':fontsize=40:fontcolor=0x444444:x=60:y=520", M / 'Assets' / 'beleg.png')
    sh('ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'testsrc2=s=1920x1080:r={FPS}:d=8', *plattform.encoder('h264', 14), '-pix_fmt', 'yuv420p',
       M / 'Assets' / 'demo-querformat.mov')
    save(D / 'reel.json', {'title': 'Selbsttest', 'resolve_project': 'Selbsttest Reel-System', 'media_dir': str(M), 'assets_dir': str(M / 'Assets'),
                           'clips': [{'name': 'CAM1', 'file': 'CAM1.mov'}], 'fps': FPS, 'width': SIZE[0], 'height': SIZE[0] if QUADRAT else SIZE[1], **({'format': 'quadrat', 'format_gewaehlt': 'quadrat', 'ausschnitt': {'x': 0.5, 'y': 0.4}} if QUADRAT else {}),
                           'script': ' '.join(t for _, t in TAKES)})
    save(D / 'edit' / 'takes.json', takes)
    save(D / 'expected.json', {'restarts_dropped_min': 1, 'restart_text': 'hier kommt', 'pauses_cut_min': 2, 'takes': 4,
                               'qa_status': ['PASS', 'PASS_MIT_PRUEFPUNKTEN'], 'av_offset_ms_max': 25})
    log(f'Selbsttest angelegt: {D} ({dur:.1f} s Kameraclip, 4 Takes, 1 Fehlstart, 2 Pausen)')


def plan():
    from common import Reel, words
    reel = Reel(RID); takes = reel.edit_json('takes.json'); ws = words(reel, 'CAM1')
    def tw(t): return [w for w, s, _ in ws if t['in'] - 0.25 <= s < t['out']]
    def idx(t, *keys):
        n = [re.sub(r'[^a-zäöüß0-9]', '', w.lower()) for w in tw(t)]
        for k in keys:
            for i, w in enumerate(n):
                if w.startswith(k):
                    return i
        raise SystemExit(f'Take {t["id"]}: keins von {keys} im Transkript {tw(t)}')
    t1, t2, t3, t4 = takes
    beats = [
        {'take': 1, 'function': 'hook', 'layout': 'talking_head', 'why': 'Aussage trägt allein', 'zoom': [1.0, 1.1],
         'captions': [[0, 'Das ist der Selbsttest'], [idx(t1, 'für'), 'für dein neues Schnittsystem.']]},
        {'take': 2, 'function': 'evidence', 'layout': 'evidence_card', 'why': 'Zahl wird genannt -> Beleg zeigen und markieren', 'zoom': [1.0, 1.06],
         'card': {'asset': 'beleg.png', 'crop': None, 'width': 0.8, 'y': 0.27, 'entry': 'slide_right', 'delay_frames': 6},
         'markers': [{'anchor_word': idx(t2, '23', 'dreiundzwanzig'), 'rect_src': [50, 215, 560, 450], 'label': '23 %'}],
         'captions': [[0, 'Hier kommt eine Zahl'], [idx(t2, '23', 'dreiundzwanzig'), '23 % mehr Tempo']],
         'sfx': [{'kind': 'whoosh', 'event': 'card_entry'}, {'kind': 'marker', 'event': 'markers'}]},
        {'take': 3, 'function': 'demo', 'layout': 'broll_full', 'why': 'Querformat-Beleg braucht volle Aufmerksamkeit',
         'broll': {'file': 'demo-querformat.mov', 'src_in_s': 0.5, 'layout': 'full'}, 'captions': [[0, 'So sieht ein Vollbild-Beleg aus']]},
        {'take': 4, 'function': 'cta', 'layout': 'demo_split', 'why': 'Demo oben, Sprecher unten', 'zoom': [1.0, 1.0],
         'broll': {'file': 'demo-querformat.mov', 'src_in_s': 3.0, 'layout': 'split_top'},
         'captions': [[0, 'Und so sieht ein Demo-Split aus'], [idx(t4, 'der'), 'Der Test ist bestanden']],
         'sfx': [{'kind': 'boom', 'event': 'word', 'anchor_word': idx(t4, 'bestanden')}]}]
    if QUADRAT:   # 1:1: Karte schmaler und mittig, kein Demo-Split -> Vollbild-B-Roll
        beats[1]['card'].update(width=0.62, y=0.42)
        beats[3].update(layout='broll_full', why='1:1: Vollbild statt Demo-Split', broll={'file': 'demo-querformat.mov', 'src_in_s': 3.0, 'layout': 'full'})
    if QUER:   # Querformat: Karte neben dem Sprecher, kein Demo-Split (nur Hochformat) -> Vollbild-B-Roll
        beats[1]['card'].update(width=0.4, y=0.55, x=0.73)
        beats[3].update(layout='broll_full', why='Querformat: Vollbild statt Demo-Split', broll={'file': 'demo-querformat.mov', 'src_in_s': 3.0, 'layout': 'full'})
    if '--stil' in sys.argv:   # 50/50 + Transition + Keyword-Stack
        beats[2].update(layout='split', why='50/50-Test', broll={'file': 'demo-querformat.mov', 'src_in_s': 0.5, 'layout': 'split'})
        beats[0]['behind'] = {'asset': 'beleg.png', 'width': 0.7, 'y': 0.72, 'delay_frames': 6}   # Bild hinter dem Kopf, steigt auf
        d = idx(t4, 'der'); beats[3]['captions'] = [[0, 'Und so sieht ein Demo-Split aus'], [d, {'stack': 'Der Test|ist [bestanden]', 'align': 'C'}]]
    reel.save_edit('EDIT-PLAN.json', {'music': {'file': None, 'start_s': 0, 'why': 'Selbsttest ohne Musik'},
                                      'hook_text': {'text': 'Selbsttest\nläuft', 'until_take': 1, 'preset': 'tiktok', 'variant': 'box-white'}, 'beats': beats})
    log('EDIT-PLAN geschrieben:', reel.edit / 'EDIT-PLAN.json')


def check():
    from common import Reel
    reel = Reel(RID); exp = load(D / 'expected.json'); res = []
    rs = reel.edit_json('cutlist-v2.restarts.json', [])
    res.append(('Fehlstart entfernt', len(rs) >= exp['restarts_dropped_min'] and any(exp['restart_text'] in r['text'].lower() for r in rs), [r['text'] for r in rs]))
    ps = load(reel.analysis / 'pauses.json')['pauses'] if (reel.analysis / 'pauses.json').exists() else []
    res.append(('Pausen erkannt (bleiben in Sätzen)', len(ps) >= exp['pauses_cut_min'], [(p['start_s'], p['len_s']) for p in ps]))
    qa = sorted(reel.vdir.glob('qa-*.json'), key=lambda p: p.stat().st_mtime)
    q = load(qa[-1]) if qa else {}
    res.append(('QA-Status', q.get('status') in exp['qa_status'], q.get('status', 'keine QA')))
    av = [abs(x['offset_ms']) for x in q.get('av_sync_ms', []) if x['corr'] >= 0.35]
    res.append(('Lippensync', bool(av) and max(av) <= exp['av_offset_ms_max'], f'max {max(av) if av else "-"} ms'))
    sz = [z for v in reel.edit_json('visuals.json', []) for z in v.get('safe_zone_errors', [])]
    res.append(('Safe Zones', not sz, sz or 'alles im sicheren Bereich'))
    sd = q.get('start_frames_dbfs', [])
    res.append(('Start-Schutz', bool(sd) and max(sd[:len(sd) - 4]) <= -24, f'erste Frames {sd[:len(sd) - 3]} dBFS'))   # 17_qa misst Vorlauf + 4 Frames
    v = q.get('video', {})
    hevc = plattform.encoder('hevc', 35)[1].startswith('hevc')   # Rechner ohne HEVC-Encoder (manche Windows-Rechner) schreiben H.264
    res.append(('Export HEVC' if hevc else 'Export H.264 (kein HEVC-Encoder auf diesem Rechner)', (v.get('codec_name'), v.get('codec_tag_string')) == ('hevc', 'hvc1') if hevc else v.get('codec_name') == 'h264', f"{v.get('codec_name')}/{v.get('codec_tag_string')}"))
    vis = reel.edit_json('visuals.json', [])
    res.append(('Look und Hook-Text', all(x.get('lut', '').endswith('.cube') or x.get('lut_in_comp') for x in vis) and any('hook_text' in x for x in vis),
                f"LUT {vis[0].get('lut') if vis else '-'}, Hook-Text {'ja' if any('hook_text' in x for x in vis) else 'nein'}"))
    res.append(('Alle Takes im Export', len([t for t in q.get('takes', []) if t['coverage_in_place'] >= 0.7]) == exp['takes'], [t['coverage_in_place'] for t in q.get('takes', [])]))
    if '--stil' in sys.argv:
        tr = [x['transition'] for x in vis if 'transition' in x]; ks = [k for x in vis for k in x.get('keyword_stacks', [])]
        res.append(('50/50 + Transition', bool(tr) and all(x['screen'] for x in tr), tr or 'keine Transition'))
        res.append(('Keyword-Stack', bool(ks), [k['transcript'] for k in ks] or 'kein Stack'))
        bh = [x for x in vis if x.get('behind')]
        res.append(('Bild hinter dem Kopf', bool(bh) and all(x.get('lut_in_comp') for x in bh), [x.get('lut') for x in bh] or 'fehlt'))
    if getattr(reel, 'quadrat', False):
        sz = safe_zone(reel)['box_px']; boxen = [x['card_box_px'] for x in vis if x.get('card_box_px')]
        res.append(('Quadrat 1:1', int(v.get('width', 0)) == int(v.get('height', 0)) and (reel.width, reel.height) in ((1080, 1080), (2160, 2160)) and reel.base == (1080, 1080) and sz['x'] == [60, 1020],
                    f"Export {v.get('width')}x{v.get('height')}, Karte {boxen[:1] if boxen else '-'}"))
    if reel.quer:
        cy = [c for x in vis for c in x.get('card_box_px', [])]
        res.append(('Querformat', int(v.get('width', 0)) > int(v.get('height', 0)) and (reel.width, reel.height) in ((1920, 1080), (3840, 2160)),
                    f"Export {v.get('width')}x{v.get('height')}, Karte {cy[:4] if cy else '-'}"))
    ok = all(r[1] for r in res)
    for name, good, detail in res:
        log(f"{'✅' if good else '❌'} {name}: {detail}")
    log('SELBSTTEST', 'BESTANDEN' if ok else 'NICHT BESTANDEN'); sys.exit(0 if ok else 1)


if __name__ == '__main__':
    {'create': create, 'plan': plan, 'check': check}.get((sys.argv[1:] or [''])[0], lambda: sys.exit(__doc__))()
