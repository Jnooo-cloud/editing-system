"""Bild-Planung ohne DaVinci (Prototyp, 18.11.2026): ersetzt den Planungsteil von pipeline/12_build_visuals.py.

Rechnet aus EDIT-PLAN, Schnitt (prepared-*.json), Wort-Zeiten und Stilprofil aus, was wann im Bild passiert, und schreibt
reels/<id>/engine/<V>/visuals.engine.json (gleiches Format wie visuals.json, plus die Angaben, die der Renderer für Titel braucht).
Erzeugt außerdem, was der Renderer als Datei braucht: Hook-Text-PNG (motion/social-text) und Personenmasken (Apple Vision).

Abgedeckt: Zoom, Captions (Standard-Stil, 1 oder 2 Zeilen, Teilen zu langer Phrasen), Hook-Text, Titel hinter dem Kopf.
Seit v0.4 auch Belegkarten mit Markern und B-Roll/Demo (Vollbild-Karte, Demo oben, 50/50) über engine/einblendungen.py.
Seit v0.5 außerdem Bild hinter dem Kopf, Motion-Clips, Keyword-Stacks, Caption-Stile als PNG und Transitions (Full -> 50/50).
Seit v0.6 auch Querformat (16:9): Captions unten, Karten neben dem Sprecher, eigener Randschutz.
Noch nicht: Stabilisierung.

Aufruf: <python> engine/plan.py --reel <id> [--version V1] [--mode enhanced]
"""
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline')); sys.path.insert(0, str(ROOT / 'engine'))
from render import here, fit_title, arg, FFMPEG   # noqa: E402
import einblendungen as E   # noqa: E402

load = lambda p: json.loads(Path(p).read_text())


def clip_words(reel, clip):
    """[wort, start_s, ende_s] aus der Parakeet-Transkription (wie common.words)."""
    out = []
    for s in load(reel / 'analysis' / 'parakeet' / f'{clip}.json')['sentences']:
        for t in s['tokens']:
            if t['text'].startswith(' ') or not out: out.append([t['text'].strip(), t['start'], t['end']])
            else: out[-1][0] += t['text']; out[-1][2] = t['end']
    return out


def person_matte(reel, src, shot, fps, quer=False, quadrat=False):
    """Apple-Vision-Personenmaske für die Shot-Dauer (wie pipeline/12 person_matte, gleicher Ordnername -> vorhandene Masken werden wiederverwendet)."""
    import einpassen; _a = einpassen.ausschnitt(load(reel / 'reel.json')) if (reel / 'reel.json').exists() else None
    dur = shot['record_out'] - shot['record_in']; d = reel / 'derived' / (f"matte-{shot['clip']}-{shot['video_src_in']}-{dur}" + (f"-a{_a['x']:.2f}-{_a['y']:.2f}" if _a else '')); masks = d / 'masks'
    if (masks / f'mask-{dur - 1:04d}.png').exists():
        return masks
    frames = d / 'frames'; frames.mkdir(parents=True, exist_ok=True)
    subprocess.run([FFMPEG, '-v', 'error', '-y', '-ss', str(shot['video_src_in'] / fps), '-i', str(src), '-frames:v', str(dur), '-vf', (einpassen.filter(*((720, 720) if quadrat else (1280, 720) if quer else (720, 1280)), _a or {'x': 0.5, 'y': 0.5}, 'bicubic') if _a or quadrat else 'scale=1280:720' if quer else 'scale=720:1280'), '-q:v', '3',
                    '-start_number', '0', str(frames / 'frame-%04d.jpg')], check=True)
    sys.path.insert(0, str(ROOT / 'pipeline')); import plattform   # Apple Vision auf dem Mac, MediaPipe auf dem portablen Weg
    plattform.personenmaske(frames, masks, dur, *((1080, 1080) if quadrat else (1920, 1080) if quer else ()))
    return masks


def main():
    reel = ROOT / 'reels' / arg('--reel'); V = arg('--version') or (reel / 'versions' / 'CURRENT').read_text().strip(); mode = arg('--mode', 'enhanced')
    ved = reel / 'versions' / V / 'edit'; cfg = load(reel / 'reel.json')
    plan = load(ved / 'EDIT-PLAN.frozen.json') if (ved / 'EDIT-PLAN.frozen.json').exists() else load(reel / 'edit' / 'EDIT-PLAN.json')
    STYLE = load(ved / 'style-profile.frozen.json') if (ved / 'style-profile.frozen.json').exists() else load(ROOT / 'config' / 'style-profile.json')
    FIXED = load(ROOT / 'config' / 'fixed-rules.json')
    prep = load(ved / f'prepared-{mode}.json'); shots = prep['shots']; FPS = prep['fps']
    takes = {t['id']: t for t in load(reel / 'edit' / 'takes.json')}; beats = {b['take']: b for b in plan['beats']}
    words = {c['name']: clip_words(reel, c['name']) for c in cfg['clips']}
    media = here(cfg['media_dir']); files = {c['name']: media / c['file'] for c in cfg['clips']}
    R = E.rahmen(cfg, files[shots[0]['clip']], STYLE, FIXED); STYLE, SZ, QUER, BW, BH, W, H = R['STYLE'], R['SZ'], R['quer'], R['BW'], R['BH'], R['W'], R['H']; QUADRAT = R.get('quadrat', False)
    STAGE = {'stage': [BW, BH]} if QUER or QUADRAT else {}   # Bühne der Text-PNGs (Hochformat ohne Eintrag = 1080 x 1920)
    CAP, TITLE, GRADE = STYLE['captions'], STYLE['title_behind_head'], STYLE['grade']
    CARD, MARK, LAYOUTS = STYLE.get('cards', {}), STYLE.get('markers', {}), STYLE.get('layouts', {})
    def asset(name):   # Belege-Ordner erst auflösen, wenn ein Beat wirklich eine Datei daraus braucht
        if Path(str(name)).is_absolute() and Path(str(name)).exists(): return Path(str(name))   # voller Pfad (zum Beispiel eine gerenderte Grafik in reels/<id>/grafik): der Belege-Ordner wird dafür nicht gebraucht
        d = here(cfg['assets_dir']) if cfg.get('assets_dir') else media / 'Assets'
        if not (d / name).exists(): raise SystemExit(f'Beleg/B-Roll nicht gefunden: {d / name}')
        return d / name
    K = W / BW; lut_file = E.lut_pfad(GRADE.get('preset') or 'warm'); ov_cache = {}
    MAXW = CAP.get('max_words'); TEXT = reel / 'derived' / 'text'; (SX0, SX1), (SY0, SY1) = SZ['box_px']['x'], SZ['box_px']['y']
    SOCIAL = CAP.get('social')   # Caption-Stil als PNG (motion/social-text) statt Helvetica
    LINES = 2 if SOCIAL and SOCIAL.get('preset') == 'zweizeilig' else int(CAP.get('lines', 1))
    SPRE = load(ROOT / 'motion' / 'social-text' / 'presets.json').get(SOCIAL['preset'], {}) if SOCIAL else {}
    CSCALE = SOCIAL.get('scale', 0.6) * (SPRE.get('one_line_scale', 1) if LINES == 1 else 1) if SOCIAL else 1
    KSTACK = CAP.get('keyword_stacks', {}); SPLIT = LAYOUTS.get('split', {})
    BEH = {'width': 0.72, 'y': 0.72, 'rise_frames': 22, 'rise_from': 0.3, 'corner_radius': 0.05, **STYLE.get('behind_head', {})}

    take_shots = {}
    for s in shots: take_shots.setdefault(s['take'], []).append(s)
    rec_in = lambda tk: take_shots[tk][0]['record_in']; rec_out = lambda tk: take_shots[tk][-1]['record_out']

    def src_to_rec(tk, t):
        f = t * FPS
        for s in take_shots[tk]:
            if f < s['video_src_out']: return s['record_in'] + max(0, round(f - s['video_src_in']))
        return rec_out(tk)

    def take_words(tk):
        t = takes[tk]; return [x for x in words[t['clip']] if x[1] >= t['in'] - 0.25 and x[1] < t['out']]

    def word_rec(tk, i):
        tw = take_words(tk)
        if i >= len(tw): raise SystemExit(f'Take {tk}: Wort {i} gibt es nicht (nur {len(tw)} Wörter: {" ".join(w for w, _, _ in tw)})')
        return max(rec_in(tk), src_to_rec(tk, tw[i][1]))

    def zoom_at(tk, rec):
        a, b = beats[tk].get('zoom', [1.0, 1.0]); r0, r1 = rec_in(tk), rec_out(tk) - 1
        return a + (b - a) * min(max((rec - r0) / max(1, r1 - r0), 0), 1)

    # ---------- Captions (wie pipeline/12: clean_caption, fits, balanced, fit_caps, caption_list, after_hook) ----------
    def clean(t):
        for ch in CAP.get('remove_punctuation', []): t = re.sub(re.escape(ch) + r'(?=\s|$)', '', t)
        if '\n' in t and CAP.get('max_lines', 1) == 1: raise SystemExit(f'Caption mit Zeilenumbruch, Profil erlaubt 1 Zeile: {t!r}')
        return t.strip()
    def cap_w(t):
        if SOCIAL: return len(t) * SPRE['size'] * CSCALE * SPRE.get('avg_char_em', .5), SZ['caption_max_width_px']
        return len(t) * CAP['size_px_at_1080'] * CAP.get('avg_char_em', 0.34) * CAP['spacing'], min(CAP.get('max_width_px', 900), SZ['caption_max_width_px'])
    split2 = lambda ws: min(([ws[:k], ws[k:]] for k in range(1, len(ws))), key=lambda ab: max(len(' '.join(x)) for x in ab))

    def fits(ws):
        if LINES == 1 or len(ws) < 2:
            w, mx = cap_w(' '.join(ws)); return w <= mx
        if SPRE.get('kicker'):   # Cinematic: erstes Wort klein darüber, der Rest in einer großen Zeile
            w, mx = cap_w(' '.join(ws[1:])); return w <= mx
        return all(cap_w(' '.join(x))[0] <= cap_w('')[1] for x in split2(ws))

    def balanced(ws, m):
        best = None
        def rec(i, m, acc):
            nonlocal best
            if m == 1:
                g = acc + [ws[i:]]; v = max(len(' '.join(x)) for x in g)
                if ws[i:] and (best is None or v < best[0]): best = (v, g)
                return
            for j in range(i + 1, len(ws) - m + 2): rec(j, m - 1, acc + [ws[i:j]])
        rec(0, m, []); return best[1] if best else [ws]

    cache = {}
    def fit_caps(tk):
        if tk in cache: return cache[tk]
        src = [(i, t if isinstance(t, dict) else clean(t).replace('\n', ' ')) for i, t in beats[tk].get('captions') or []]; out = []
        for k, (i, t) in enumerate(src):
            if isinstance(t, dict): out.append([i, t]); continue
            nxt = src[k + 1][0] if k + 1 < len(src) else 10 ** 9; ws = t.split(); parts = [ws]
            for m in range(1, len(ws) + 1):
                cand = balanced(ws, m)
                if all(fits(c) for c in cand) and (not MAXW or all(len(c) <= MAXW for c in cand)) and (LINES == 1 or all(len(c) >= 2 for c in cand) or m == 1):
                    parts = cand; break
            else:
                parts = balanced(ws, max(1, len(ws) // LINES)) if LINES == 2 else [[w] for w in ws]
            off = 0
            for c in parts: out.append([min(i + off, nxt - 1) if off else i, c]); off += len(c)
        if LINES == 2:
            txt = lambda k: 0 <= k < len(out) and not isinstance(out[k][1], dict); k = 0
            while k < len(out):
                if txt(k) and len(out[k][1]) == 1 and (txt(k - 1) or txt(k + 1)):
                    j = k - 1 if txt(k - 1) and fits(out[k - 1][1] + out[k][1]) else k + 1 if txt(k + 1) and fits(out[k][1] + out[k + 1][1]) else (k - 1 if txt(k - 1) else k + 1)
                    if j < k: out[j][1] += out[k][1]
                    else: out[j] = [out[k][0], out[k][1] + out[j][1]]
                    out.pop(k); continue
                k += 1
        cache[tk] = [(i, c if isinstance(c, dict) else ' '.join(c)) for i, c in out]; return cache[tk]

    def caption_list(shot):
        tk = shot['take']; dur = shot['record_out'] - shot['record_in']; fc = fit_caps(tk)
        if not fc: return []   # Beat ohne Captions
        caps = [(word_rec(tk, i) - shot['record_in'], txt) for i, txt in fc]; caps = [(max(0, f), txt) for f, txt in caps if f < dur]
        cur = [txt for f, txt in caps if f <= 0]; first = cur[-1] if cur else fc[0][1]
        return [(0, first)] + [(f, txt) for f, txt in caps if f > 0]

    # ---------- Hook-Text ----------
    HT = None; ht = plan.get('hook_text')
    if ht and ht.get('text') and STYLE.get('hook_text', {}).get('use', True) is not False:   # Stil sagt ausdrücklich „kein Hook-Text“ (auch über einen eigenen Style): dann keiner, selbst wenn der Plan einen hat
        d = dict(STYLE.get('hook_text', {})); d.update(ht); txt = d['text'].replace('\\n', '\n')
        f0, f1 = d.get('frames') or [0, rec_out(d.get('until_take') or plan['beats'][0]['take'])]
        HT = (f0, f1, {'id': 'hook', 'preset': d.get('preset', 'tiktok'), 'variant': d.get('variant', 'box-white'), 'text': txt, 'cx': BW / 2, 'cy': d.get('cy', 430),
                       'scale': d.get('scale', 0.65), 'nowrap': '\n' in txt, **STAGE})
    HOOK_END = HT[1] if HT and not STYLE.get('hook_text', {}).get('captions_under', False) else None

    def after_hook(shot, cs):
        if not HOOK_END or shot['record_in'] >= HOOK_END: return cs
        b = HOOK_END - shot['record_in']; cur = [t for f, t in cs if f <= b]
        out = ([(b, cur[-1])] if cur else []) + [(f, t) for f, t in cs if f > b]
        return [(0, '')] + out if out else []

    # ---------- pro Shot ----------
    look = GRADE.get('preset') or 'warm'; report = []
    for shot in shots:
        tk = shot['take']; b = beats[tk]; off = shot['record_in'] - rec_in(tk)
        info = {'shot': shot['shot'], 'take': tk, 'zoom': [round(zoom_at(tk, shot['record_in']), 4), round(zoom_at(tk, shot['record_out'] - 1), 4)]}
        if tk not in ov_cache:   # Einblendungen laufen über den ganzen Take: einmal pro Take planen, alle Shots des Takes teilen sie
            ov, pub = {}, {}; n_take = rec_out(tk) - rec_in(tk); br = b.get('broll')
            if br:
                src = asset(br['file']); lay = br.get('layout', 'full')
                if (QUER or QUADRAT) and lay in ('split', 'split_top'): raise SystemExit(f'Take {tk}: Layout {lay} (50/50, Demo-Split) gibt es nur im Hochformat. Im Querformat und im Format 1:1 broll.layout full nehmen.')
                seq = E.broll_frames(reel / 'derived', src, br, n_take, cfg['fps'] if '/' in str(cfg.get('fps', '')) else str(FPS), W, H, BW, LAYOUTS, lut_file)
                ov['broll'] = {'seq': str(seq.relative_to(reel)), 'layout': lay}; pub['broll'] = {'file': br['file'], 'layout': lay}
                ov['caption_center'] = E.broll_caption_center(src, br, W, H, BW, BH, K, LAYOUTS, CAP, SZ)
                if lay == 'split_top': ov['camera_shift_y'] = LAYOUTS['split_top']['camera_shift_y']
                if lay == 'split':
                    sp = LAYOUTS.get('split', {}); ov['split'] = pub['split'] = {'zoom': br.get('zoom', sp.get('zoom', 1.12)), 'face_y': br.get('face_y', sp.get('face_y_1080', 660))}
            card = b.get('card'); mk = []
            if card and card.get('instant'):   # Karte des vorherigen Takes steht schon
                prev = beats[tk - 1]; mk = [{'rect_src': m['rect_src'], 'grow': None} for m in prev.get('markers', [])]; card = dict(prev['card'], instant=True)
            if card:
                for m in b.get('markers', []):
                    if m.get('keep_previous'): continue
                    st = word_rec(tk, m['anchor_word']) - rec_in(tk) + 2; mk.append({'rect_src': m['rect_src'], 'grow': [st, st + MARK['grow_frames']]})
                    pub.setdefault('markers', []).append({'label': m.get('label', ''), 'local': [st, st + MARK['grow_frames']], 'timeline': rec_in(tk) + st})
                g = E.card_layer(reel / 'derived', asset(card['asset']), card, mk, n_take, FPS, W, H, BW, BH, SZ, CARD, MARK)
                ov['card'] = {'file': str(Path(g['file']).relative_to(reel)), 'seq': g['seq'], 'x': g['x'], 'y': g['y'], 'instant': bool(card.get('instant'))}
                if g['notes']: pub.setdefault('safe_zone', []).append({'card': card['asset'], 'angepasst': g['notes']})
                pub['card_box_px'] = bx = g['box_px']
                if bx[0] < SX0 or bx[2] > SX1 or bx[1] < SY0 or bx[3] > SY1: pub.setdefault('safe_zone_errors', []).append(f"Karte {card['asset']} {bx} außerhalb x {SX0}-{SX1} / y {SY0}-{SY1}")   # liest die Abnahme (17) und der Selbsttest
                if not card.get('instant'):
                    st = card.get('delay_frames', 0); ov['card'].update(entry=[st, st + CARD['entry_frames']], side=1 if card.get('entry', 'slide_right') == 'slide_right' else -1)
                    pub['card_entry_local'] = ov['card']['entry']; pub['card_entry_timeline'] = rec_in(tk) + st
                pub['card'] = card['asset']
            if b.get('motion'):   # fertige Animation (PNG-Folge aus motion.py) über den ganzen Take
                m = b['motion']
                if not (reel / m['frames'].replace('%04d', '0000')).exists(): raise SystemExit(f"Take {tk}: Motion-Frames fehlen: {reel / m['frames']}")
                ov['motion'] = {'seq': m['frames'], 'apply_grade': bool(m.get('apply_grade'))}; pub['motion'] = m['frames']
            ov_cache[tk] = (ov, pub, shot['shot'])
        ov, pub, first = ov_cache[tk]
        if shot['shot'] == first: info.update(pub)
        en = {**ov, 'take_offset': off} if ov else {}
        if b.get('behind'):   # Bild hinter dem Kopf: steigt weich auf, hält bis zum Schnitt, Person per Maske davor (wie pipeline/12)
            bh = b['behind']
            if b.get('title') or (b.get('broll') or {}).get('layout') == 'split': raise SystemExit(f'Take {tk}: behind nicht zusammen mit title oder 50/50')
            g = E.card_layer(reel / 'derived', asset(bh['asset']), {'crop': bh.get('crop'), 'width': bh.get('width', BEH['width']), 'y': bh.get('y', BEH['y']), 'x': .5}, [], 1, FPS, W, H, BW, BH, SZ, CARD, MARK,
                             radius=bh.get('corner_radius', BEH['corner_radius']))
            st = (word_rec(tk, bh['anchor_word']) - rec_in(tk) if 'anchor_word' in bh else bh.get('delay_frames', 0)) - off; rf = BEH['rise_frames']
            en['behind'] = {'file': str(Path(g['file']).relative_to(reel)), 'x': g['x'], 'y': g['y'], 'rise_px': round(BEH['rise_from'] * H)}
            if st + rf > 0:
                en['behind']['rise'] = info['behind_local'] = [max(st, 0), st + rf]; info['behind_timeline'] = shot['record_in'] + max(st, 0)
            if g['notes']: info.setdefault('safe_zone', []).append({'behind': bh['asset'], 'angepasst': g['notes']})
            info['behind'] = bh['asset']
            person_matte(reel, files[shot['clip']], shot, FPS, QUER, QUADRAT)
        if en: info['engine'] = en
        if b.get('title'):
            t = b['title']; st = word_rec(tk, t['anchor_word']) - rec_in(tk) - off - 4; size, cy = fit_title(t['text'], TITLE, SZ, BW, BH)
            info['title_local'] = [st, st + TITLE['rise_frames']]; info['title_timeline'] = shot['record_in'] + st
            info['title'] = {'text': t['text'], 'size': round(size, 5), 'center_y': round(cy, 5)}
            tn = ([f"Größe {TITLE['size']:.3f} -> {size:.3f}"] if abs(size - TITLE['size']) > 1e-9 else []) + ([f"center_y {TITLE['center_y']:.3f} -> {cy:.3f}"] if abs(cy - TITLE['center_y']) > 1e-9 else [])
            if tn: info.setdefault('safe_zone', []).append({'title': t['text'], 'angepasst': tn})   # wie pipeline/12: landet als Prüfpunkt in der Abnahme
            person_matte(reel, files[shot['clip']], shot, FPS, QUER, QUADRAT)
        info['lut'] = f'{look}.cube'
        if GRADE.get('adjust'): info['grade'] = GRADE['adjust']   # Farbregler (Stärke des Looks, Helligkeit, Kontrast, Sättigung, Wärme), siehe einblendungen.look_filter
        cs = after_hook(shot, caption_list(shot))
        if (b.get('motion') or {}).get('no_captions') or not cs: info['captions'] = []
        else:
            dur = shot['record_out'] - shot['record_in']; r0 = shot['record_in']; en = info.setdefault('engine', {'take_offset': off})
            center = en.get('caption_center') or CAP['center']
            cy_px = (1 - center[1]) * BH
            if not SY0 <= cy_px <= SY1: info.setdefault('safe_zone_errors', []).append(f'Caption-Zeile bei y {cy_px:.0f} px außerhalb {SY0}-{SY1}')
            for kk, (f, st_) in enumerate(cs):   # Keyword-Stacks: PNG-Folge aus der HTML-Engine, Wörter erscheinen zu ihren Zeitpunkten (wie pipeline/12 stack_seq)
                if not isinstance(st_, dict): continue
                import keyword_stack
                f1 = min(cs[kk + 1][0] if kk + 1 < len(cs) else dur + 1, dur); fc = fit_caps(tk); i = next(i for i, v in fc if v is st_); tw = take_words(tk); n = keyword_stack.count(st_['stack'])
                got = [w for w, _, _ in tw[i:i + n]]
                if len(got) < n: raise SystemExit(f"Take {tk}: Keyword-Stack {st_['stack']!r} hat {n} Wörter, ab Wort {i} gibt es nur {len(got)}")
                lay = 'S' if (b.get('broll') or {}).get('layout') == 'split' else 'F'; t0 = r0 + f
                sp = keyword_stack.spec(st_['stack'], st_.get('align'), lay, FPS, max(1, f1 - f), lambda k_: word_rec(tk, i + k_) - t0); sp.update(bottom_full=KSTACK.get('bottom_full_px', 1300))
                if QUER or QUADRAT: sp.update(w=BW, h=BH, bottom_full=KSTACK.get('bottom_full_px', 760), key_max=KSTACK.get('key_max_px', 200), key_width=KSTACK.get('key_width_px', 1100))
                inf = {'stack': st_['stack'], 'transcript': ' '.join(got), 'frames': [r0 + f, r0 + f1]}
                first = keyword_stack.render(sp, reel / 'derived' / 'stacks', round(K)); en.setdefault('stacks', []).append({'frames': inf['frames'], 'seq': str((first.parent / 'f-%04d.png').relative_to(reel))})
                info.setdefault('keyword_stacks', []).append(inf)
            cs = [(f, '' if isinstance(v, dict) else v) for f, v in cs]   # während eines Stacks keine normale Caption
            if SOCIAL:   # Caption-Stil als PNG: je Caption ein Bild in Bühnengröße 1080 x 1920
                items = [{'id': f"cap-{shot['shot']:02}-{i}", 'preset': SOCIAL['preset'], 'variant': SOCIAL.get('variant', 'white'), 'text': txt, 'cx': BW / 2, 'cy': (1 - center[1]) * BH,
                          'scale': CSCALE, 'lines': LINES, 'max_w': SZ['caption_max_width_px'], **STAGE} for i, (_, txt) in enumerate(cs)]
                import social_text
                png = social_text.render([x for x in items if x['text']], TEXT, round(K))
                en['caption_pngs'] = [[r0 + f, r0 + (cs[i + 1][0] if i + 1 < len(cs) else dur), str(png[items[i]['id']].relative_to(reel))] for i, (f, txt) in enumerate(cs) if txt]
            elif LINES == 2:   # Helvetica: Zeilenumbruch an der ausgewogensten Stelle
                cs = [(f, '\n'.join(' '.join(x) for x in split2(t.split())) if len(t.split()) > 1 else t) for f, t in cs]
            info['captions'] = [[r0 + f, t] for f, t in cs]
            if not en or en == {'take_offset': off}: info.pop('engine', None)
        report.append(info)
    order = [b['take'] for b in plan['beats']]; is_split = lambda tk: (beats[tk].get('broll') or {}).get('layout') == 'split'; wipe_i = 0; by_shot = {v['shot']: v for v in report}
    for k, tk in enumerate(order):   # Transition nur beim Wechsel Full -> 50/50: volle Deckung genau auf dem Schnitt, Modus Screen; zurück immer hart
        if not (tk in take_shots and is_split(tk) and k > 0 and not is_split(order[k - 1])): continue
        name = beats[tk].get('transition', SPLIT.get('transition', 'auto'))
        if name in ('none', False, None): continue
        if name == 'auto': wp = SPLIT.get('wipes') or ['lila', 'gruen', 'blau', 'orange']; name = wp[wipe_i % len(wp)]; wipe_i += 1   # auch mit weniger als vier Wipes im Stil
        path, peak, nf = E.transition(name, cfg['fps'] if '/' in str(cfg.get('fps', '')) else str(FPS), W, H, reel / 'derived' / 'transitions'); cut = rec_in(tk)
        if cut < peak: continue
        v = by_shot[take_shots[tk][0]['shot']]; v['transition'] = {'name': name, 'cut': cut, 'peak_frame': peak, 'screen': True}
        v.setdefault('engine', {'take_offset': 0})['transition'] = {'file': str(path.relative_to(reel)), 'start': cut - peak, 'frames': nf}
    if HT:
        f0, f1, item = HT
        import social_text
        png = social_text.render([item], reel / 'derived' / 'text', 1)['hook']
        report[0]['hook_text'] = {'text': item['text'], 'frames': [f0, f1], 'style': f"{item['preset']} {item['variant']}", **({'png': png.name} if png else {})}
    for v in report:   # Vermerke, die die Abnahme (Schritt 17) und der Selbsttest lesen
        if v.get('card') or v.get('title_local'): v['motion_qa'] = {'engine': 'Bewegung als Formel gerechnet, keine Keyframe-Prüfung nötig'}
        if v.get('behind'): v['lut_in_comp'] = True
    in_version = '--in-version' in sys.argv   # frisches Reel: Planung dorthin, wo Endmix (14) und Abnahme (17) sie erwarten
    ziel = ved / 'visuals.json' if in_version else reel / 'engine' / V / 'visuals.engine.json'; ziel.parent.mkdir(parents=True, exist_ok=True)   # sonst eigener Ordner: freigegebene Versionen sind schreibgeschützt
    ziel.write_text(json.dumps(report, indent=1, ensure_ascii=False))
    # Ton-Ereignisse für Schritt 14 (wie pipeline/12): nur was den Ton betrifft
    ev = {}
    for v in report:
        e = ev.setdefault(str(v['take']), {'markers': []})
        for k in ('card_entry_timeline', 'title_timeline', 'behind_timeline'):
            if k in v: e[k] = v[k]
        if 'transition' in v: e['transition_timeline'] = v['transition']['cut']
        e['markers'] = sorted(set(e['markers'] + [m['timeline'] for m in v.get('markers', [])]))
    snd = {'music': plan.get('music'), 'style_sound': STYLE['sound'],
           'beats': {str(b['take']): {'sfx': b.get('sfx', []), 'motion_sfx': (b.get('motion') or {}).get('sfx', []),
                                      'expects': {'card_entry': bool(b.get('card') and not b['card'].get('instant')), 'title': bool(b.get('title')),
                                                  'markers': len([m for m in b.get('markers', []) if not m.get('keep_previous')])}} for b in plan['beats']}}
    sound = {'events': ev, 'sound_plan': snd}; (ziel.parent / ('sound-events.json' if in_version else 'sound-events.engine.json')).write_text(json.dumps(sound, indent=1, ensure_ascii=False))
    print(f'Planung: {len(report)} Shots -> {ziel}')


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import lizenz; lizenz.pruefen()
    main()
