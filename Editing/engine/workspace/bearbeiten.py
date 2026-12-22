"""Bearbeiten ohne Assistent (20.11.2026): Was der Nutzer in der Zeitleiste anfasst, wird hier direkt in den Schnittplan
eingetragen und als neue Version gerendert. Kein Modell, keine Wartezeit auf eine Antwort, nur der Render.

  daten(d, V)            alles, was die Leiste zum Anfassen braucht: Wörter mit Zeit, Captions, Titel, Sounds, Karten, Takes, Ton-Einsätze
  anwenden(plan, takes, ops, worte)   reine Funktion: Änderungen eintragen, liefert (plan, takes, ton_neu, vermerke)
  start(reel, ops)       neue Version anlegen, Plan ändern, prüfen, rendern (läuft im Hintergrund, Stand über stand())
  zurueck(reel, V)       Plan und Takes einer früheren Version wieder zum aktuellen Stand machen und neu rendern
  welle(d, datei)        Pegelkurve eines Exports für die Tonspur
  material(d)            Bilder und Videos aus dem Belege-Ordner zum Aufziehen auf die Leiste

Änderungen (ops), jede ein Objekt mit "op":
  caption_text {take, wort, text}      caption_move {take, wort, nach}      caption_del {take, wort}      caption_neu {take, wort, text}
  zoom {take, von, bis}                titel_text {take, text}              titel_move {take, nach}       titel_del {take}      titel_neu {take, wort, text}
  sfx_move {take, i, nach}             sfx_del {take, i}                    sfx_neu {take, wort, kind}
  trim {take, seite: in|out, delta_s}  take_del {take}   teilen {take, wort} (Schnitt vor diesem Wort)   ausschnitt_weg {take, von, bis} (Wörter von bis einschließlich)
  karte {take, datei, wort}            karte_del {take}                     broll {take, datei}           broll_del {take}
  grafik {take, wort, baustein, props, format?}  grafik_props {take, n, props}  grafik_move {take, n, nach}  grafik_del {take, n}  grafik_format {take, format: oben|karte|voll}   (Animations-Library)
  farbe {look?, staerke?, helligkeit?, kontrast?, saettigung?, waerme?}     (gilt nur für dieses Video: reel.json -> anpassung.grade)
"""
import copy, json, os, re, shutil, subprocess, sys, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; REELS = ROOT / 'reels'; DATA = Path(__file__).resolve().parent / 'data'
BILD = {'.png', '.jpg', '.jpeg', '.webp'}; FILM = {'.mp4', '.mov', '.m4v'}
FARBE = {'staerke': (0.0, 1.0, 1.0), 'helligkeit': (-0.3, 0.3, 0.0), 'kontrast': (-0.4, 0.4, 0.0), 'saettigung': (-1.0, 1.0, 0.0), 'waerme': (-1.0, 1.0, 0.0)}   # (min, max, neutral)
JOB = {'laeuft': False}


def jload(p, default=None):
    try: return json.loads(Path(p).read_text())
    except Exception: return default


def empfangen(quelle, n, ziel, pruefen=None):
    """Hochgeladene Datei schreiben (eine Stelle für alle Uploads): erst in eine Teildatei, vollständig dann umbenennen. Bricht die Übertragung ab
    oder scheitert die Prüfung, ist die Teildatei weg und der Fehler geht an den Aufrufer."""
    ziel = Path(ziel); ziel.parent.mkdir(parents=True, exist_ok=True); tmp = ziel.with_name('.' + ziel.name + '.teil'); rest = n
    try:
        with tmp.open('wb') as f:
            while rest > 0:
                c = quelle.read(min(1 << 20, rest))
                if not c: break
                f.write(c); rest -= len(c)
        if rest: raise IOError('Übertragung abgebrochen')
        if pruefen: pruefen(tmp)
        tmp.replace(ziel)
    except BaseException: tmp.unlink(missing_ok=True); raise


def ffmpeg():
    sys.path.insert(0, str(ROOT / 'pipeline')); import plattform; return plattform.ff()   # eine Stelle für alle Teile


def aktuell(d): return (d / 'versions' / 'CURRENT').read_text().strip() if (d / 'versions' / 'CURRENT').exists() else 'V1'


# ---------- Daten für die Leiste ----------
def clip_worte(d, clip):
    out = []
    for s in (jload(d / 'analysis' / 'parakeet' / f'{clip}.json') or {}).get('sentences', []):
        for t in s['tokens']:
            if t['text'].startswith(' ') or not out: out.append([t['text'].strip(), t['start'], t['end']])
            else: out[-1][0] += t['text']; out[-1][2] = t['end']
    return out


def take_worte(d, takes, prep):
    """{take: [{i, w, t}]} mit t = Sekunde im fertigen Video; dieselbe Rechnung wie engine/plan.py (take_words, word_rec)."""
    fps = prep['fps']; shots = {}; cw = {}; out = {}
    for s in prep['shots']: shots.setdefault(s['take'], []).append(s)
    for tk, t in takes.items():
        if tk not in shots: continue
        if t['clip'] not in cw: cw[t['clip']] = clip_worte(d, t['clip'])
        ss = shots[tk]; r0 = ss[0]['record_in']; r1 = ss[-1]['record_out']
        def rec(sek):
            f = sek * fps
            for s in ss:
                if f < s['video_src_out']: return s['record_in'] + max(0, round(f - s['video_src_in']))
            return r1
        out[tk] = [{'i': i, 'w': w, 't': round(max(r0, rec(a)) / fps, 3)} for i, (w, a, _) in enumerate(x for x in cw[t['clip']] if x[1] >= t['in'] - 0.25 and x[1] < t['out'])]
    return out


def daten(d, V):
    ed = d / 'versions' / V / 'edit'; tl = jload(ed / 'timeline.json') or {}; prep = jload(ed / f"prepared-{tl.get('mode', 'enhanced')}.json")
    if not prep: return None
    cur = aktuell(d); plan = (jload(d / 'edit' / 'EDIT-PLAN.json') if V == cur else None) or jload(ed / 'EDIT-PLAN.frozen.json') or {}
    takes = {t['id']: t for t in (jload(ed / 'takes.frozen.json') if V != cur else None) or jload(d / 'edit' / 'takes.json') or []}
    fps = prep['fps']; W = take_worte(d, takes, prep); r0 = {}; r1 = {}
    for s in prep['shots']: r0.setdefault(s['take'], s['record_in'] / fps); r1[s['take']] = s['record_out'] / fps
    def wz(tk, i): ws = W.get(tk) or []; return ws[min(max(int(i), 0), len(ws) - 1)]['t'] if ws else r0.get(tk, 0)
    caps, titel, sounds, karten = [], [], [], []
    for b in plan.get('beats', []):
        tk = b['take']
        if tk not in r0: continue
        for c in b.get('captions', []):
            if isinstance(c[1], str) and c[1].strip(): caps.append({'take': tk, 'wort': c[0], 'text': c[1], 't': wz(tk, c[0])})
        if b.get('title'): titel.append({'take': tk, 'wort': b['title'].get('anchor_word', 0), 'text': b['title'].get('text', ''), 't': wz(tk, b['title'].get('anchor_word', 0))})
        for i, f in enumerate(b.get('sfx', [])):
            an = f.get('anchor_word') if f.get('event', 'word') == 'word' else (b.get('title') or {}).get('anchor_word') if f.get('event') == 'title' else None
            sounds.append({'take': tk, 'i': i, 'kind': str(f.get('kind')), 'event': f.get('event', 'word'), 'wort': an, 't': wz(tk, an) if an is not None else r0[tk]})
        if b.get('card'): karten.append({'take': tk, 'art': 'karte', 'datei': b['card'].get('asset', ''), 't': r0[tk], 'bis': r1[tk]})
        if b.get('broll') and not grafik_broll(b['broll'].get('file', ''), d): karten.append({'take': tk, 'art': 'broll', 'datei': b['broll'].get('file', ''), 'layout': b['broll'].get('layout', 'full'), 't': r0[tk], 'bis': r1[tk]})
        if b.get('behind'): karten.append({'take': tk, 'art': 'hinten', 'datei': b['behind'].get('asset', ''), 't': r0[tk], 'bis': r1[tk]})
    sp = jload(ed / 'sound-plan.json') or {}; cues = [{'kind': c.get('kind'), 't': round(c['frame'] / fps, 3), 'dauer': round(c.get('frames', 0) / fps, 3)} for c in sp.get('cues', [])]
    ap = jload(d / 'versions' / V / 'APPROVAL.json') or {}; cfg = jload(d / 'reel.json') or {}
    gs = grafik_szenen(jload(d / 'grafik' / 'spec.json') or {}); grafik = [{**g, 't': wz(g['take'], g['wort'])} for g in gs if g['take'] in r0]
    return {'fps': fps, 'worte': W, 'grafik': grafik, 'hoch': str(cfg.get('format', 'hoch')).lower() not in ('quer', 'quadrat'), 'caps': caps, 'titel': titel, 'sounds': sounds, 'karten': karten, 'cues': cues,
            'takes': {tk: {'in': t['in'], 'out': t['out'], 'rand_in': t.get('rand_in_s', 0), 'rand_out': t.get('rand_out_s', 0), 'a': r0.get(tk), 'b': r1.get(tk)} for tk, t in takes.items() if tk in r0},
            'zoom': {b['take']: b.get('zoom', [1.0, 1.0]) for b in plan.get('beats', [])}, 'aktuell': V == cur, 'gesperrt': bool(ap.get('locked')),
            'farbe': farbe_werte(cfg), 'stil': cfg.get('stil'), 'stillook': ((jload(ed / 'style-profile.frozen.json') or {}).get('grade') or {}).get('preset') or 'warm',
            'sound_arten': sorted(((jload(ROOT / 'config' / 'style-profile.json') or {}).get('sound') or {}).get('kinds') or {})}


def grafik_broll(datei, d):
    """Liegt das B-Roll im Grafik-Ordner des Videos? grafik_beat schreibt den Pfad mit /, unter Windows trennt os.sep mit \\: beide gelten (auf Windows ungeprüft)."""
    return str(datei).replace('\\', '/').startswith(str(d / 'grafik').replace('\\', '/') + '/')


GFORMATE = ('oben', 'karte', 'voll')


def grafik_beat(b, fmt, ordner):
    """Beat an das Grafik-Format seines Satzes anpassen (fmt None = keine Grafik mehr). Gleiche Regeln wie engine/grafik.plan_eintrag. Liefert True, wenn ein Titel entfiel."""
    tk = b['take']; weg = False
    if str((b.get('broll') or {}).get('file', '')).startswith(ordner or '\0'): b.pop('broll'); b['layout'] = 'behind_head' if b.get('title') else 'talking_head'
    if str((b.get('motion') or {}).get('frames', '')).startswith('grafik/'): b.pop('motion')
    if not fmt: return weg
    if fmt == 'oben': b['broll'] = {'file': f'{ordner}/take{tk:02d}.mp4', 'layout': 'split_top'}; b['layout'] = 'demo_split'
    else: b['motion'] = {'frames': f'grafik/t{tk:02d}/f-%04d.png'}
    if fmt != 'karte':
        for k in ('card', 'markers', 'behind'): b.pop(k, None)
        if b.pop('title', None): b['sfx'] = [f for f in b.get('sfx', []) if f.get('event') != 'title']; b.get('sfx') or b.pop('sfx', None); weg = True
        if fmt == 'voll': b['layout'] = 'talking_head'
    return weg


def grafik_szenen(spec):
    """Szenen der Grafik-Spur, je Take nach Wort sortiert und durchnummeriert (n)."""
    out = []; je = {}
    for g in spec.get('szenen', []):
        try: je.setdefault(int(g['take']), []).append({'take': int(g['take']), 'wort': int(g.get('wort', 0)), 'baustein': str(g['baustein']), 'props': g.get('props') or {}, 'format': g.get('format') if g.get('format') in GFORMATE else spec.get('format') if spec.get('format') in GFORMATE else 'oben'})
        except (KeyError, TypeError, ValueError): continue
    for tk in sorted(je):
        ss = sorted(je[tk], key=lambda x: x['wort'])
        for n, g in enumerate(ss): out.append({**g, 'n': n, 'format': ss[0]['format']})   # das Format gilt für den ganzen Satz (das der ersten Szene)
    return out


def farbe_werte(cfg):
    g = ((cfg.get('anpassung') or {}).get('grade') or {}); a = g.get('adjust') or {}
    return {'look': g.get('preset'), **{k: a.get(k, n) for k, (_, _, n) in FARBE.items()}}


def material(d):
    cfg = jload(d / 'reel.json') or {}; b = Path(os.path.expanduser(cfg.get('media_dir', ''))) / 'Belege'; out = []
    if b.is_dir():
        for p in sorted(b.rglob('*')):
            if p.is_file() and p.suffix.lower() in BILD | FILM and not p.name.startswith('.'): out.append({'datei': str(p.relative_to(b)), 'art': 'bild' if p.suffix.lower() in BILD else 'video', 'mb': round(p.stat().st_size / 1e6, 1)})
    return out


def material_pfad(d, datei):
    cfg = jload(d / 'reel.json') or {}; b = (Path(os.path.expanduser(cfg.get('media_dir', ''))) / 'Belege').resolve(); p = (b / datei).resolve()
    return p if str(p).startswith(str(b) + os.sep) and p.is_file() else None


def material_bild(d, datei):
    """Vorschaubild eines Belegs (Bild verkleinert, Video: ein Standbild), einmal erzeugt."""
    p = material_pfad(d, datei)
    if not p or not ffmpeg(): return None
    ziel = DATA / 'belege' / f"{d.name}-{re.sub(r'[^A-Za-z0-9]+', '_', datei)}-{int(p.stat().st_mtime)}.jpg"
    if not ziel.exists():
        ziel.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([ffmpeg(), '-v', 'error', '-y', *(['-ss', '0.5'] if p.suffix.lower() in FILM else []), '-i', str(p), '-frames:v', '1', '-vf', 'scale=-2:200', '-q:v', '5', str(ziel)], capture_output=True)
    return ziel if ziel.exists() else None


def welle(d, datei, n=1400):
    """Pegelkurve (0..1, n Werte) des Tons einer Exportdatei; wird je Datei einmal gerechnet."""
    v = d / 'preview' / Path(datei).name
    if not v.is_file() or not ffmpeg(): return None
    ziel = DATA / 'wellen' / f'{d.name}-{v.stem}-{int(v.stat().st_mtime)}.json'
    if ziel.exists(): return jload(ziel)
    r = subprocess.run([ffmpeg(), '-v', 'error', '-i', str(v), '-vn', '-ac', '1', '-ar', '4000', '-f', 's16le', '-'], capture_output=True)
    if r.returncode or not r.stdout: return None
    import array
    a = array.array('h'); a.frombytes(r.stdout[:len(r.stdout) // 2 * 2]); m = max(1, len(a) // n); out = []
    for i in range(0, len(a) - m + 1, m):
        teil = a[i:i + m]; out.append(max(max(teil), -min(teil)) / 32768)
    spitze = max(out) or 1; out = [round(x / spitze, 3) for x in out[:n]]
    ziel.parent.mkdir(parents=True, exist_ok=True); ziel.write_text(json.dumps(out)); return out


def farbbild(d, V, sek, w):
    """Standbild der Aufnahme an dieser Stelle (ohne Captions und Einblendungen) mit Look und Farbreglern, 540 px breit. Für die Regler im Bereich Farbe."""
    import hashlib
    sys.path.insert(0, str(ROOT / 'engine')); import einblendungen as E
    ed = d / 'versions' / V / 'edit'; tl = jload(ed / 'timeline.json') or {}; prep = jload(ed / f"prepared-{tl.get('mode', 'enhanced')}.json"); cfg = jload(d / 'reel.json') or {}
    if not prep or not ffmpeg(): return None
    fps = prep['fps']; f = sek * fps; sh = next((s for s in prep['shots'] if s['record_in'] <= f < s['record_out']), prep['shots'][0])
    clip = next((c for c in cfg.get('clips', []) if c.get('name') == sh['clip']), None); src = Path(os.path.expanduser(cfg.get('media_dir', ''))) / clip['file'] if clip else None
    if not src or not src.exists(): return None
    t = (sh['video_src_in'] + max(0, f - sh['record_in'])) / fps; roh = DATA / 'farbe' / f"{d.name}-{sh['clip'][:12]}-{round(t * 2)}.png"; roh.parent.mkdir(parents=True, exist_ok=True)
    if not roh.exists(): subprocess.run([ffmpeg(), '-v', 'error', '-y', '-ss', f'{t:.3f}', '-i', str(src), '-frames:v', '1', '-vf', 'scale=540:-2', str(roh)], capture_output=True)
    if not roh.exists(): return None
    adj = {k: max(lo, min(hi, float(w[k]))) for k, (lo, hi, _) in FARBE.items() if k in w}; look = str(w.get('look') or '')
    ziel = DATA / 'farbe' / f"f-{hashlib.sha1(json.dumps([roh.name, look, adj], sort_keys=True).encode()).hexdigest()[:14]}.jpg"
    if not ziel.exists():
        lut = f'{look}.cube' if look and E.lut_pfad(f'{look}.cube').exists() else None
        r = subprocess.run([ffmpeg(), '-v', 'error', '-y', '-i', str(roh), '-filter_complex', '[0:v]format=rgb24' + E.look_filter(lut, adj, 'v') + '[o]', '-map', '[o]', '-q:v', '3', str(ziel)], capture_output=True, text=True)
        if r.returncode: return None
        alt = sorted((DATA / 'farbe').glob('f-*.jpg'), key=lambda q: q.stat().st_mtime)
        for q in alt[:-60]: q.unlink(missing_ok=True)
    return ziel


# ---------- Änderungen eintragen (reine Funktion) ----------
class Fehler(Exception): pass


def anwenden(plan, takes, ops, worte=None, cfg=None, grafik=None, grafik_ordner='', woerter=None):
    """plan = EDIT-PLAN (dict), takes = Liste aus takes.json, worte = {take: Anzahl Wörter} zum Begrenzen, cfg = reel.json (für Farbe).
    grafik = Inhalt von grafik/spec.json; wird an Ort und Stelle geändert (Schlüssel '_takes' = Takes, deren Grafik neu gerendert werden muss).
    woerter = {clip: [[wort, start_s, ende_s], …]} aus dem Transkript, nötig für Schnitt setzen und Stück herausschneiden.
    Liefert (plan, takes, ton_neu, vermerke). ton_neu: Schnitt hat sich geändert, der Ton muss ab Schritt 05 neu."""
    plan = copy.deepcopy(plan); takes = copy.deepcopy(takes); ton = False; vm = []; worte = worte or {}
    beats = {b['take']: b for b in plan.get('beats', [])}; tk_ = {t['id']: t for t in takes}
    def beat(o):
        b = beats.get(_int(o.get('take')))
        if not b: raise Fehler(f"Take {o.get('take')} gibt es im Schnittplan nicht.")
        return b
    def wort(b, i):
        n = worte.get(b['take']); i = _int(i); return max(0, min(i, n - 1)) if n else max(0, i)
    def cap(b, w):
        c = next((c for c in b.get('captions', []) if c[0] == _int(w) and isinstance(c[1], str)), None)
        if not c: raise Fehler(f"Take {b['take']}: Bei Wort {w} steht keine Caption.")
        return c
    # --- Schnitt setzen: ein Satz wird an einer Wortgrenze in zwei geteilt. Alles, was an Wörtern hängt, wandert mit seinem Wort mit.
    def wl(t): return [x for x in (woerter or {}).get(t['clip'], []) if x[1] >= t['in'] - 0.25 and x[1] < t['out']]   # dieselbe Zählung wie engine/plan.py
    def idx(t, start):
        ws = wl(t); return min(range(len(ws)), key=lambda k: abs(ws[k][1] - start)) if ws else 0
    def loesche(i):
        nonlocal ton
        if i not in tk_ or len(takes) < 2: raise Fehler('Dieser Satz lässt sich nicht entfernen.')
        takes[:] = [t for t in takes if t['id'] != i]; plan['beats'] = [b for b in plan['beats'] if b['take'] != i]; beats.pop(i, None); tk_.pop(i); ton = True
        ids = [t['id'] for t in takes]; ht = plan.get('hook_text') or {}
        if ht.get('until_take') == i: ht['until_take'] = max([x for x in ids if x < i], default=ids[0])
        for b in plan['beats']:   # eine stehenbleibende Karte braucht ihren Vorgänger
            if (b.get('card') or {}).get('instant') and b['take'] - 1 == i: b.pop('card'); b.pop('markers', None)
        if grafik is not None and any(int(g.get('take', -1)) == i for g in grafik.get('szenen', [])): grafik['szenen'] = [g for g in grafik['szenen'] if int(g.get('take', -1)) != i]
    def teile(i, w, hart=True):
        """Take i vor seinem Wort w teilen. Liefert die Kennung des neuen hinteren Teils."""
        nonlocal ton
        if woerter is None: raise Fehler('Schneiden braucht das Transkript des Videos.')
        t = tk_.get(i); b = beats.get(i)
        if not t or not b: raise Fehler(f'Take {i} gibt es nicht.')
        ws = wl(t)
        if not 0 < w < len(ws): raise Fehler(f'Take {i}: Hier lässt sich nicht schneiden (der Schnitt muss zwischen zwei Wörtern des Satzes liegen).')
        zeit = {k: ws[k][1] for k in range(len(ws))}; schnitt = ws[w][1]; neu = max(tk_) + 1
        hinten = {**{k: v for k, v in t.items() if k not in ('rand_in_s',)}, 'id': neu, 'in': round(schnitt - 0.05, 3), 'text': ' '.join(x[0] for x in ws[w:])}
        if hart: hinten['hard_in'] = True
        else: hinten.pop('hard_in', None)
        t['out'] = round(schnitt - 0.02, 3); t.pop('rand_out_s', None); t['text'] = ' '.join(x[0] for x in ws[:w]); takes.insert(takes.index(t) + 1, hinten); tk_[neu] = hinten
        z0, z1 = b.get('zoom', [1.0, 1.0]); zm = round(z0 + (z1 - z0) * w / len(ws), 3)
        bh = {'take': neu, 'function': b.get('function', ''), 'layout': 'talking_head', 'why': 'im Workspace geteilt', 'zoom': [zm, z1], 'captions': []}; b['zoom'] = [z0, zm]; vorn = []
        for c in sorted(b.get('captions', []), key=lambda c: c[0]):
            st = zeit.get(c[0], schnitt)
            if st < schnitt - 1e-6: vorn.append([idx(t, st), c[1]])
            else: bh['captions'].append([idx(hinten, st), c[1]])
        if not any(c[0] == 0 for c in bh['captions']):   # der hintere Teil braucht eine Caption ab seinem ersten Wort: die laufende Caption an der Schnittstelle teilen
            lauf = next((c for c in reversed(vorn) if isinstance(c[1], str)), None); rest = ''
            if lauf:
                alt = next(c for c in b['captions'] if c[1] == lauf[1]); n_vor = w - alt[0]; tw = lauf[1].split()
                if 0 < n_vor < len(tw): lauf[1] = ' '.join(tw[:n_vor]); rest = ' '.join(tw[n_vor:])
            erst = min((c[0] for c in bh['captions']), default=len(wl(hinten)))
            bh['captions'].insert(0, [0, rest or ' '.join(x[0].strip('.,!?') for x in wl(hinten)[:max(1, min(3, erst))])])
        b['captions'] = vorn; bh['captions'].sort(key=lambda c: c[0])
        ti = b.get('title')
        if ti and zeit.get(ti.get('anchor_word', 0), 0) >= schnitt - 1e-6:
            bh['title'] = {**ti, 'anchor_word': idx(hinten, zeit[ti['anchor_word']])}; bh['layout'] = 'behind_head'; b.pop('title'); b['layout'] = 'talking_head' if b.get('layout') == 'behind_head' and not b.get('behind') else b.get('layout', 'talking_head')
        elif ti: ti['anchor_word'] = idx(t, zeit.get(ti.get('anchor_word', 0), 0))
        vs = []
        for f in b.get('sfx', []):
            st = zeit.get(f.get('anchor_word', 0), 0) if f.get('event', 'word') == 'word' else None
            if f.get('event') == 'title': (bh.setdefault('sfx', []) if 'title' in bh else vs).append(f)
            elif st is not None and st >= schnitt - 1e-6: bh.setdefault('sfx', []).append({**f, 'anchor_word': idx(hinten, st)})
            else: vs.append({**f, 'anchor_word': idx(t, st)} if st is not None else f)
        if vs: b['sfx'] = vs
        else: b.pop('sfx', None)
        if b.get('markers'): b['markers'] = [m for m in b['markers'] if zeit.get(m.get('anchor_word', 0), 0) < schnitt - 1e-6]
        if b.get('behind') and 'anchor_word' in b['behind']: b['behind']['anchor_word'] = idx(t, min(zeit.get(b['behind']['anchor_word'], 0), ws[w - 1][1]))
        plan['beats'].insert(plan['beats'].index(b) + 1, bh); beats[neu] = bh
        if grafik is not None and grafik.get('szenen'):   # Grafiken wandern mit ihrem Wort in den passenden Teil
            fmt = next((g['format'] for g in grafik_szenen(grafik) if g['take'] == i), 'oben')
            for g in grafik['szenen']:
                if int(g.get('take', -1)) != i: continue
                st = zeit.get(int(g.get('wort', 0)), 0)
                if st >= schnitt - 1e-6: g['take'] = neu; g['wort'] = idx(hinten, st); g['format'] = fmt
                else: g['wort'] = idx(t, st)
        ton = True; return neu
    for o in ops:
        op = o.get('op')
        if op == 'teilen':
            i = _int(o.get('take')); teile(i, _int(o.get('wort'))); vm.append(f"Take {i}: Schnitt gesetzt vor „{wl(tk_[max(tk_)])[0][0] if wl(tk_[max(tk_)]) else ''}“"); continue
        if op == 'ausschnitt_weg':
            i = _int(o.get('take')); von, bis = _int(o.get('von')), _int(o.get('bis')); t = tk_.get(i)
            if not t or woerter is None: raise Fehler('Herausschneiden braucht den Satz und das Transkript.')
            ws = wl(t); n = len(ws)
            if not 0 <= von <= bis < n or (von == 0 and bis == n - 1): raise Fehler(f'Take {i}: Dieser Bereich lässt sich nicht herausschneiden (für den ganzen Satz: Satz entfernen).')
            raus = ' '.join(x[0] for x in ws[von:bis + 1]); ende = ws[bis + 1][1] if bis < n - 1 else None
            if von == 0: h = teile(i, bis + 1, hart=False); loesche(i)
            elif bis == n - 1: h = teile(i, von); loesche(h)
            else: m = teile(i, von); h = teile(m, idx(tk_[m], ende)); loesche(m)
            vm.append(f'Take {i}: „{raus}“ herausgeschnitten'); continue
        if op == 'caption_text':
            b = beat(o); c = cap(b, o['wort']); neu = _text(o.get('text'), 80)
            if not neu: raise Fehler('Eine Caption braucht Text. Zum Entfernen: löschen.')
            vm.append(f"Take {b['take']}: Caption „{c[1]}“ wird „{neu}“"); c[1] = neu
        elif op == 'caption_move':
            b = beat(o); c = cap(b, o['wort']); n = wort(b, o['nach'])
            if any(x is not c and x[0] == n for x in b['captions']): raise Fehler(f"Take {b['take']}: Bei diesem Wort beginnt schon eine andere Caption.")
            vm.append(f"Take {b['take']}: Caption „{c[1]}“ beginnt bei Wort {n} statt {c[0]}"); c[0] = n; b['captions'].sort(key=lambda x: x[0])
        elif op == 'caption_del':
            b = beat(o); c = cap(b, o['wort']); b['captions'].remove(c); vm.append(f"Take {b['take']}: Caption „{c[1]}“ entfernt")
        elif op == 'caption_neu':
            b = beat(o); n = wort(b, o['wort']); neu = _text(o.get('text'), 80)
            if not neu or any(x[0] == n for x in b.get('captions', [])): raise Fehler(f"Take {b['take']}: Hier steht schon eine Caption oder der Text fehlt.")
            b.setdefault('captions', []).append([n, neu]); b['captions'].sort(key=lambda x: x[0]); vm.append(f"Take {b['take']}: neue Caption „{neu}“")
        elif op == 'zoom':
            b = beat(o); z = [round(min(1.6, max(1.0, float(o['von']))), 3), round(min(1.6, max(1.0, float(o['bis']))), 3)]; vm.append(f"Take {b['take']}: Zoom {b.get('zoom', [1, 1])} wird {z}"); b['zoom'] = z
        elif op == 'titel_text':
            b = beat(o); neu = _text(o.get('text'), 40)
            if not b.get('title') or not neu: raise Fehler(f"Take {b['take']}: kein Titel vorhanden oder Text fehlt.")
            vm.append(f"Take {b['take']}: Titel „{b['title']['text']}“ wird „{neu}“"); b['title']['text'] = neu
        elif op == 'titel_move':
            b = beat(o)
            if not b.get('title'): raise Fehler(f"Take {b['take']}: kein Titel vorhanden.")
            b['title']['anchor_word'] = wort(b, o['nach']); vm.append(f"Take {b['take']}: Titel kommt bei Wort {b['title']['anchor_word']}")
        elif op == 'titel_del':
            b = beat(o); t = b.pop('title', None); b['sfx'] = [f for f in b.get('sfx', []) if f.get('event') != 'title']
            if b.get('layout') == 'behind_head' and not b.get('behind'): b['layout'] = 'talking_head'
            if not b['sfx']: b.pop('sfx')
            if t: vm.append(f"Take {b['take']}: Titel „{t.get('text')}“ entfernt")
        elif op == 'titel_neu':
            b = beat(o); neu = _text(o.get('text'), 40)
            if b.get('title') or b.get('behind') or not neu: raise Fehler(f"Take {b['take']}: Hier liegt schon ein Titel oder ein Bild hinter dem Kopf, oder der Text fehlt.")
            if (b.get('broll') or {}).get('layout') == 'split': raise Fehler(f"Take {b['take']}: Im 50/50 gibt es keinen Titel hinter dem Kopf.")
            b['title'] = {'text': neu, 'anchor_word': wort(b, o.get('wort', 0))}; b['layout'] = 'behind_head' if b.get('layout', 'talking_head') == 'talking_head' else b['layout']; vm.append(f"Take {b['take']}: neuer Titel „{neu}“")
        elif op == 'sfx_move':
            b = beat(o); f = _sfx(b, o); f['event'] = 'word'; f['anchor_word'] = wort(b, o['nach']); vm.append(f"Take {b['take']}: Sound {f.get('kind')} kommt bei Wort {f['anchor_word']}")
        elif op == 'sfx_del':
            b = beat(o); f = _sfx(b, o); b['sfx'].remove(f); vm.append(f"Take {b['take']}: Sound {f.get('kind')} entfernt")
            if not b['sfx']: b.pop('sfx')
        elif op == 'sfx_neu':
            b = beat(o); kind = re.sub(r'[^a-z0-9_-]', '', str(o.get('kind', '')).lower())[:24]
            if not kind: raise Fehler('Sound-Art fehlt.')
            b.setdefault('sfx', []).append({'kind': kind, 'event': 'word', 'anchor_word': wort(b, o.get('wort', 0)), 'why': 'im Workspace gesetzt'}); vm.append(f"Take {b['take']}: Sound {kind} neu")
        elif op == 'trim':
            t = tk_.get(_int(o.get('take'))); seite = 'rand_in_s' if o.get('seite') == 'in' else 'rand_out_s'
            if not t: raise Fehler(f"Take {o.get('take')} gibt es nicht.")
            neu = round(max(-1.0, min(1.0, t.get(seite, 0) + float(o['delta_s']))), 3)
            if neu != t.get(seite, 0): t[seite] = neu; ton = True; vm.append(f"Take {t['id']}: {'Anfang' if seite == 'rand_in_s' else 'Ende'} um {neu:+.2f} s versetzt")
        elif op == 'take_del':
            i = _int(o.get('take')); loesche(i); vm.append(f'Take {i}: Satz entfernt')
        elif op in ('karte', 'broll'):
            b = beat(o); datei = str(o.get('datei') or '')
            if not datei or '..' in Path(datei).parts or Path(datei).is_absolute(): raise Fehler('Datei fehlt.')
            if op == 'karte':
                if Path(datei).suffix.lower() not in BILD: raise Fehler('Eine Karte ist ein Bild (PNG, JPG, WEBP).')
                if b.get('broll'): raise Fehler(f"Take {b['take']}: Hier liegt schon B-Roll.")
                b['card'] = {'asset': datei}; b.pop('markers', None); b['layout'] = 'evidence_card'; vm.append(f"Take {b['take']}: Karte {datei}")
            else:
                if b.get('title') or b.get('behind'): raise Fehler(f"Take {b['take']}: Hier liegt ein Titel oder Bild hinter dem Kopf. Erst das entfernen.")
                b['broll'] = {'file': datei, 'layout': o.get('layout') if o.get('layout') in ('full', 'split_top', 'split') else 'full'}; b.pop('card', None); b.pop('markers', None); b['layout'] = 'broll_full'; vm.append(f"Take {b['take']}: B-Roll {datei}")
        elif op in ('karte_del', 'broll_del'):
            b = beat(o); k = 'card' if op == 'karte_del' else 'broll'
            if b.pop(k, None) is not None:
                b.pop('markers', None); b['layout'] = 'behind_head' if b.get('title') else 'talking_head'; vm.append(f"Take {b['take']}: {'Karte' if k == 'card' else 'B-Roll'} entfernt")
                for nb in plan['beats']:
                    if k == 'card' and nb['take'] == b['take'] + 1 and (nb.get('card') or {}).get('instant'): nb.pop('card'); nb.pop('markers', None)
        elif op in ('grafik', 'grafik_props', 'grafik_move', 'grafik_del', 'grafik_format'):
            if grafik is None: raise Fehler('Grafik braucht das Video.')
            b = beat(o); tk = b['take']; sz = grafik_szenen(grafik); mein = [g for g in sz if g['take'] == tk]; rest = [g for g in sz if g['take'] != tk]; fmt = mein[0]['format'] if mein else 'oben'
            if op == 'grafik':
                name = re.sub(r'[^a-z0-9_]', '', str(o.get('baustein', '')).lower())[:24]
                if not name: raise Fehler('Baustein fehlt.')
                if not mein and o.get('format') in GFORMATE: fmt = o['format']
                if b.get('broll') and not str(b['broll'].get('file', '')).startswith(grafik_ordner or '\0'): raise Fehler(f'Take {tk}: Hier liegt schon B-Roll. Erst das entfernen.')
                if b.get('motion') and not str(b['motion'].get('frames', '')).startswith('grafik/'): raise Fehler(f'Take {tk}: Hier liegt schon eine Animation.')
                n = wort(b, o.get('wort', 0))
                if any(g['wort'] == n for g in mein): raise Fehler(f'Take {tk}: An dieser Stelle beginnt schon eine Grafik.')
                mein.append({'take': tk, 'wort': n, 'baustein': name, 'props': _props(o.get('props'))}); vm.append(f'Take {tk}: Grafik {name} neu')
            elif op == 'grafik_format':
                if not mein or o.get('format') not in GFORMATE: raise Fehler(f'Take {tk}: keine Grafik oder unbekanntes Format.')
                fmt = o['format']; vm.append(f"Take {tk}: Grafik als {dict(oben='obere Bildhälfte', karte='Karte über dem Bild', voll='Vollbild')[fmt]}")
            else:
                n = _int(o.get('n'))
                if not 0 <= n < len(mein): raise Fehler(f'Take {tk}: Diese Grafik gibt es nicht.')
                if op == 'grafik_props': mein[n]['props'] = _props(o.get('props')); vm.append(f"Take {tk}: Grafik {mein[n]['baustein']} geändert")
                elif op == 'grafik_move':
                    z = wort(b, o['nach'])
                    if any(g is not mein[n] and g['wort'] == z for g in mein): raise Fehler(f'Take {tk}: An dieser Stelle beginnt schon eine Grafik.')
                    mein[n]['wort'] = z; vm.append(f"Take {tk}: Grafik {mein[n]['baustein']} verschoben")
                else: vm.append(f"Take {tk}: Grafik {mein.pop(n)['baustein']} entfernt")
            grafik['szenen'] = [{k: g[k] for k in ('take', 'wort', 'baustein', 'props', 'format')} for g in rest] + [{**{k: g[k] for k in ('take', 'wort', 'baustein', 'props')}, 'format': fmt} for g in mein]
            grafik.setdefault('_takes', set()).add(tk)
            if grafik_beat(b, fmt if mein else None, grafik_ordner): vm.append(f'Take {tk}: Titel hinter dem Kopf entfällt (die Grafik liegt darüber)')
        elif op == 'farbe':
            if cfg is None: raise Fehler('Farbe braucht das Video.')
            g = cfg.setdefault('anpassung', {}).setdefault('grade', {}); a = g.setdefault('adjust', {})
            if 'look' in o:
                if o['look']: g['preset'] = str(o['look'])[:60]
                else: g.pop('preset', None)
            for k, (lo, hi, n) in FARBE.items():
                if k in o:
                    v = round(max(lo, min(hi, float(o[k]))), 3)
                    if v == n: a.pop(k, None)
                    else: a[k] = v
            if not a: g.pop('adjust')
            if not g: cfg['anpassung'].pop('grade')
            if not cfg['anpassung']: cfg.pop('anpassung')
            cfg['anpassung_wunsch'] = sorted(set(cfg.get('anpassung_wunsch') or []) | {'grade'})   # in der Zeitleiste hat der Nutzer selbst gedreht: zählt fürs Lernen (engine/lernen.py)
            vm.append('Farbe für dieses Video angepasst')
        else: raise Fehler(f'Unbekannte Änderung: {op}')
    # Nach Schneiden oder Entfernen: Sätze der Reihe nach neu durchzählen (Nachbarschaft zählt, zum Beispiel für stehenbleibende Karten), alles mitziehen
    neu_nr = {t['id']: n for n, t in enumerate(takes, 1)}
    if any(a != b for a, b in neu_nr.items()):
        for t in takes: t['id'] = neu_nr[t['id']]
        for b in plan['beats']: b['take'] = neu_nr[b['take']]
        plan['beats'].sort(key=lambda b: b['take']); ht = plan.get('hook_text') or {}
        if ht.get('until_take') in neu_nr: ht['until_take'] = neu_nr[ht['until_take']]
        if grafik is not None and grafik.get('szenen'):
            for g in grafik['szenen']: g['take'] = neu_nr.get(int(g.get('take', -1)), g.get('take'))
            grafik['_takes'] = {g['take'] for g in grafik['szenen']}
    if grafik is not None and grafik.get('szenen') and (ton or any(a != b for a, b in neu_nr.items())):   # Dateinamen der Grafiken hängen an der Satznummer
        fm = {g['take']: g['format'] for g in grafik_szenen(grafik)}
        for b in plan['beats']: grafik_beat(b, fm.get(b['take']), grafik_ordner)
    return plan, takes, ton, vm


def _int(x):
    try: return int(x)
    except Exception: raise Fehler(f'Zahl erwartet, bekommen: {x!r}')


def _props(p):
    """Eingaben eines Bausteins: nur einfache Werte, begrenzt."""
    out = {}
    for k, v in (p or {}).items() if isinstance(p, dict) else []:
        if re.fullmatch(r'[a-z0-9_]{1,24}', str(k)) and isinstance(v, (str, int, float)) and not isinstance(v, bool): out[k] = v[:600] if isinstance(v, str) else v
    return out


def _text(t, n): return re.sub(r'[\x00-\x09\x0b-\x1f]', '', str(t or '')).strip()[:n]


def _sfx(b, o):
    i = _int(o.get('i')); s = b.get('sfx', [])
    if not 0 <= i < len(s): raise Fehler(f"Take {b['take']}: Diesen Sound gibt es nicht.")
    return s[i]


# ---------- als neue Version rendern ----------
def stand():
    return {k: JOB.get(k) for k in ('laeuft', 'reel', 'version', 'phase', 'seit', 'fehler', 'fertig', 'vermerke', 'zeilen')}


def _naechste(d):
    vs = [int(v.name[1:]) for v in (d / 'versions').iterdir() if v.is_dir() and re.fullmatch(r'V\d+', v.name)]; return f'V{max(vs) + 1}'


def _basisname(d, V):
    tl = jload(d / 'versions' / V / 'edit' / 'timeline.json') or {}; n = str(tl.get('timeline') or (jload(d / 'reel.json') or {}).get('title') or d.name)
    return re.sub(r'[\s-]*V\d+$', '', n).strip() or d.name


def start(reel, ops, von=None):
    """Neue Version aus den Änderungen. von = frühere Version, deren Plan und Takes zuerst wiederhergestellt werden (Zurücksetzen)."""
    if JOB['laeuft']: raise Fehler('Es wird gerade gerendert.')
    d = REELS / Path(reel).name
    if not (d / 'reel.json').exists(): raise Fehler('Video nicht gefunden.')
    cur = aktuell(d); quelle = von or cur; ed = d / 'versions' / quelle / 'edit'
    if not (ed / 'timeline.json').exists(): raise Fehler(f'{quelle} ist noch nicht fertig gerendert. Bearbeiten geht ab dem ersten fertigen Video.')
    cfg = jload(d / 'reel.json')
    if not isinstance(cfg, dict): raise Fehler('Die Angaben des Videos (reel.json) sind beschädigt. Sag dem Assistenten im Chat, er soll sie reparieren.')
    plan = jload(ed / 'EDIT-PLAN.frozen.json') if von else jload(d / 'edit' / 'EDIT-PLAN.json'); takes = (jload(ed / 'takes.frozen.json') if von else None) or jload(d / 'edit' / 'takes.json')
    if not plan or not takes: raise Fehler('Schnittplan fehlt.')
    tl = jload(ed / 'timeline.json') or {}; prep = jload(ed / f"prepared-{tl.get('mode', 'enhanced')}.json"); W = take_worte(d, {t['id']: t for t in takes}, prep) if prep else {}
    gord = str(d / 'grafik'); gspec = jload(d / 'grafik' / 'spec.json') or {}; galt = json.dumps(gspec, sort_keys=True)
    if any(str(o.get('op', '')).startswith('grafik') for o in ops) and str(cfg.get('format', 'hoch')).lower() in ('quer', 'quadrat'): raise Fehler('Grafiken aus der Library gibt es bisher nur im Hochformat.')
    cfg_neu = copy.deepcopy(cfg); plan2, takes2, ton, vm = anwenden(plan, takes, ops, {k: len(v) for k, v in W.items()}, cfg_neu, gspec, gord, {c: clip_worte(d, c) for c in {t['clip'] for t in takes}})
    gtakes = sorted(gspec.pop('_takes', set())); gtakes = sorted({g['take'] for g in grafik_szenen(gspec)}) if ton and gspec.get('szenen') else [t for t in gtakes if any(g['take'] == t for g in grafik_szenen(gspec))]
    gneu = gspec if json.dumps(gspec, sort_keys=True) != galt else None
    if von and jload(d / 'edit' / 'takes.json') != takes2: ton = True
    if not vm and not von: raise Fehler('Keine Änderung.')
    neu = _naechste(d); name = f'{_basisname(d, quelle)}-{neu}'
    JOB.update(laeuft=True, gestoppt=False, reel=d.name, version=neu, phase='Bereite vor', seit=time.time(), fehler=None, fertig=None, vermerke=vm, zeilen=[], ops=copy.deepcopy(ops))
    threading.Thread(target=_lauf, args=(d, cur, quelle, neu, name, plan2, takes2, cfg_neu if cfg_neu != cfg else None, ton, vm, von, gneu, gtakes), daemon=True).start()
    return {'version': neu, 'name': name, 'ton_neu': ton, 'vermerke': vm}


def _lauf(d, cur, quelle, neu, name, plan, takes, cfg, ton, vm, von, gspec=None, gtakes=()):
    sicher = {p: p.read_text() for p in (d / 'edit' / 'EDIT-PLAN.json', d / 'edit' / 'takes.json', d / 'reel.json', d / 'state.json', d / 'versions' / 'CURRENT', d / 'grafik' / 'spec.json') if p.exists()}
    r = ['--reel', d.name]; env = dict(os.environ); sys.path.insert(0, str(ROOT / 'pipeline')); import plattform; env['PATH'] = plattform.suchpfad()
    def schritt(phase, *a):
        if JOB.get('gestoppt'): raise Fehler('Abgebrochen. Das Video steht wieder wie vorher.')   # zwischen zwei Schritten gestoppt: nicht weiterlaufen
        JOB['phase'] = phase
        pr = plattform.start(a, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); JOB['proc'] = pr
        for line in pr.stdout:
            line = line.rstrip()
            if line.startswith('==> '): JOB['phase'] = {'Planung': 'Plant Bild und Captions', 'Sounddesign': 'Mischt den Ton', 'Endmix': 'Ton bleibt, wie er ist', 'Render': 'Rendert', 'Technische': 'Prüft das Ergebnis'}.get(line[4:].split()[0], line[4:])
            if line: JOB['zeilen'] = (JOB['zeilen'] + [line])[-12:]
        rc = pr.wait()
        if rc and (JOB.get('gestoppt') or rc < 0 or rc in (130, 137, 143)): raise Fehler('Abgebrochen. Das Video steht wieder wie vorher.')   # wie filmedit: keine Zufallszeile aus dem Protokoll
        if rc: raise Fehler(next((z for z in reversed(JOB['zeilen']) if z.strip() and not z.startswith((' ', 'ABBRUCH', '==>'))), 'Schritt fehlgeschlagen')[:400])
    try:
        if ton or von and not (d / 'versions' / quelle / 'edit' / 'timeline.json').exists(): schritt('Legt die Version an', 'version.py', *r, 'new', neu)
        else: schritt('Legt die Version an', '../engine/durchlauf.py', 'korrektur', *r, neu, '--from', quelle)
        (d / 'edit' / 'EDIT-PLAN.json').write_text(json.dumps(plan, indent=1, ensure_ascii=False))
        # takes.json nur schreiben, wenn sich inhaltlich etwas geändert hat. Sonst ändert schon eine andere Schreibweise (Einrückung, wie sie der
        # Assistent gewählt hat) die Prüfsumme, und alle Ton-Schritte gelten als veraltet (echter Lauf vom 23.11.2026: Render brach mit „timeline.json ist veraltet“ ab).
        if jload(d / 'edit' / 'takes.json') != takes: (d / 'edit' / 'takes.json').write_text(json.dumps(takes, indent=1, ensure_ascii=False))
        if cfg is not None: (d / 'reel.json').write_text(json.dumps(cfg, indent=1, ensure_ascii=False))
        if ton:
            for phase, s in (('Schneidet neu', '05_build_cutlist.py'), ('Prüft auf Fehlstarts', '06_restart_guard.py'), ('Bereitet den Ton vor', '07_adobe_selects.py'), ('Bereinigt den Ton', '08b_local_enhance.py'),
                             ('Entfernt Einatmer', '08c_breath_trim.py'), ('Mastert den Dialog', '10_prepare_audio.py')): schritt(phase, s, *r)
        if gspec is not None: (d / 'grafik').mkdir(exist_ok=True); (d / 'grafik' / 'spec.json').write_text(json.dumps(gspec, indent=1, ensure_ascii=False))
        if gtakes: schritt('Rendert die Grafiken', '../engine/grafik.py', 'film', *r, '--version', neu, '--takes', ','.join(str(t) for t in gtakes))
        schritt('Prüft den Schnittplan', '11b_plan_check.py', *r)
        schritt('Plant Bild und Captions', '../engine/durchlauf.py', 'fertig', *r, name)
        ve = d / 'versions' / neu / 'edit'; (ve / 'takes.frozen.json').write_text(json.dumps(takes, indent=1, ensure_ascii=False))
        (d / 'versions' / neu / 'NOTE.txt').open('a').write(('Zurückgesetzt auf ' + von + '\n' if von else '') + 'Im Workspace geändert:\n' + '\n'.join('- ' + v for v in vm) + '\n')
        try:   # Handgriffe für das Lernen je Profil mitschreiben (engine/lernen.py). Scheitert das, bleibt der Render trotzdem gültig.
            sys.path.insert(0, str(ROOT / 'engine')); import lernen; lernen.signal(d.name, neu, JOB.get('ops'), ROOT)
        except Exception: pass
        JOB.update(fertig=neu, phase='Fertig')
    except Exception as e:
        JOB['fehler'] = str(e) if isinstance(e, Fehler) else f'{type(e).__name__}: {e}'
        try:   # alles zurück auf den Stand vor dem Versuch: die halbe Version entfernen, Plan, Takes und Vermerke wiederherstellen
            vd = d / 'versions' / neu
            if vd.exists() and not (vd / 'edit' / 'exports.json').exists(): shutil.rmtree(vd, ignore_errors=True)
            if not vd.exists():
                for p, t in sicher.items(): p.write_text(t)
                gs = d / 'grafik' / 'spec.json'
                if gs not in sicher and gspec is not None: gs.unlink(missing_ok=True)
                for p in list((d / 'derived' / 'engine-arbeit').glob(f'{name}*')) if (d / 'derived' / 'engine-arbeit').exists() else []:
                    shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
        except Exception as e2: JOB['fehler'] += f' (Aufräumen: {e2})'
    finally:
        JOB.update(laeuft=False, proc=None)


def stopp():
    p = JOB.get('proc')
    if JOB['laeuft']: JOB['gestoppt'] = True
    if JOB['laeuft'] and p: sys.path.insert(0, str(ROOT / 'pipeline')); import plattform; plattform.beenden(p)
