"""Schritt 11b: Den Schnittplan prüfen, bevor Schritt 12 das Bild baut. Ändert nichts, baut nichts, braucht kein DaVinci.

Prüft den EDIT-PLAN gegen die Regeln aus docs/10-SCHNITTLOGIK.md, die sich ausrechnen lassen:
FEHLER (Exit-Code 1, Schritt 12 würde daran scheitern oder etwas Falsches bauen):
- Take im Plan, den es in takes.json nicht gibt; unbekanntes Layout; Layout ohne seinen Inhalt (Karte ohne card, B-Roll ohne broll ...)
- Wort-Nummern (anchor_word, Captions), die es im Take nicht gibt oder die nicht aufsteigen
- Beleg- oder B-Roll-Datei, die weder im Belege-Ordner noch in derived/ liegt
- Bild hinter dem Kopf zusammen mit 50/50
WARNUNG (Exit-Code 0, ansehen und entscheiden):
- Einblendung (Titel, Bild hinter dem Kopf, Karte, Marker) steht kürzer als 1 s, bevor der Take endet
- Caption steht kürzer als 0,3 s; Caption, Titel, Hook-Text oder Marker-Beschriftung hat zu viele Wörter
- drei oder mehr Takes mit Einblendung am Stück, ohne dass der Sprecher eine ruhige Passage bekommt
- Sounds dichter als 0,4 s hintereinander, im Schnitt mehr als einer alle 2 s, Whoosh auf jeder Karte
- mehr als 6 Keyword-Stacks; Hook-Text wiederholt nur die erste Caption; Take ohne Beat im Plan

Die Zeit-Prüfungen brauchen die Timeline (Schritt 11). Fehlt sie, laufen nur die Prüfungen am Plan selbst.
Schwellen: unten in STANDARD, überschreibbar in config/style-profile.json -> plan_check.
Ergebnis: Ausgabe im Terminal + reels/<id>/edit/plan-check.json. Schritt 12 ruft die Prüfung selbst auf und zeigt sie an.
Vorbild für die Idee: `validate` aus bennetts-ai-editor (MIT, github.com/Bennettxai/bennetts-ai-editor), Regeln und Code sind eigene.
Aufruf: zsh pipeline/run 11b_plan_check.py --reel <id> [--version V2]"""
import re, sys
from common import reel_from_argv, style_for, save, log
from timing import Timing

STANDARD = {
    'einblendung_min_s': 1.0,      # Titel/Karte/Marker: so lange muss sie vor dem Take-Ende stehen
    'caption_min_s': 0.3,          # kürzer kann niemand lesen
    'caption_max_woerter_hoch': 5, 'caption_max_woerter_quer': 7,
    'titel_max_woerter': 3, 'titel_max_zeichen': 16,
    'hooktext_max_zeilen': 2, 'hooktext_max_woerter_pro_zeile': 6,
    'marker_max_woerter': 3,
    'einblendungen_am_stueck': 3,  # ab so vielen Takes ohne freie Sprecher-Passage warnen
    'sfx_min_abstand_s': 0.4, 'sfx_max_pro_s': 0.5,
    'keyword_stacks_max': 6,
}
LAYOUTS = ('talking_head', 'evidence_card', 'broll_full', 'demo_split', 'split', 'motion_graphic', 'behind_head')

reel, argv = reel_from_argv()
STYLE = style_for(reel); C = {**STANDARD, **{k: v for k, v in STYLE.get('plan_check', {}).items() if not k.startswith('_')}}
FPS = reel.fps; plan = reel.plan; beats = plan.get('beats', [])
takes = {t['id']: t for t in reel.edit_json('takes.json')}
fehler, warn = [], []
try:
    T = Timing(reel)
except (SystemExit, FileNotFoundError) as e:
    T = None; log(f'Hinweis: keine Timeline gefunden ({e}). Zeit-Prüfungen entfallen, erst Schritt 10/11 laufen lassen.')

n_words = lambda s: len(str(s).replace('\\n', ' ').split())
norm = lambda s: re.sub(r'[^a-zäöüß0-9 ]', '', str(s).lower().replace('\\n', ' ').replace('\n', ' ')).split()
sec = lambda fr: fr / FPS
def cap_text(c): return c[1] if isinstance(c[1], str) else None   # Keyword-Stack = Objekt statt Text

def asset_da(name):
    try:
        reel.asset(name); return True
    except FileNotFoundError:
        return False

# ---------- Aufbau des Plans ----------
gesehen = set(); stacks = 0
for b in beats:
    tk = b.get('take'); wo = f'Take {tk}'
    if tk not in takes:
        fehler.append(f'{wo}: steht im Plan, aber nicht in takes.json'); continue
    if tk in gesehen: fehler.append(f'{wo}: zwei Beats für denselben Take')
    gesehen.add(tk)
    lay = b.get('layout', 'talking_head'); br = b.get('broll') or {}
    if lay not in LAYOUTS: fehler.append(f'{wo}: Layout "{lay}" gibt es nicht ({", ".join(LAYOUTS)})')
    if lay == 'evidence_card' and 'card' not in b: fehler.append(f'{wo}: Layout evidence_card ohne card')
    if lay in ('broll_full', 'demo_split', 'split') and not br.get('file'): fehler.append(f'{wo}: Layout {lay} ohne broll.file')
    if lay == 'motion_graphic' and not (b.get('motion') or {}).get('frames'): fehler.append(f'{wo}: Layout motion_graphic ohne motion.frames')
    if lay == 'behind_head' and not (b.get('title') or b.get('behind')): fehler.append(f'{wo}: Layout behind_head ohne title oder behind')
    if (b.get('behind') or b.get('title')) and br.get('layout') == 'split': fehler.append(f'{wo}: Bild/Titel hinter dem Kopf zusammen mit 50/50 geht nicht (docs/10 §6)')
    for name in [x for x in ((b.get('card') or {}).get('asset'), br.get('file'), (b.get('behind') or {}).get('asset')) if x]:
        if not asset_da(name): fehler.append(f'{wo}: Datei "{name}" liegt weder im Belege-Ordner noch in derived/')

    nw = len(T.take_words(tk)) if T and tk in T.by_take else None
    anker = [('Titel', (b.get('title') or {}).get('anchor_word')), ('Bild hinter dem Kopf', (b.get('behind') or {}).get('anchor_word'))]
    anker += [('Marker', m.get('anchor_word')) for m in b.get('markers', [])] + [('Sound', s.get('anchor_word')) for s in b.get('sfx', []) if s.get('event') == 'word']
    for was, i in anker:
        if i is not None and nw is not None and not 0 <= i < nw: fehler.append(f'{wo}: {was} hängt an Wort {i}, der Take hat nur {nw} Wörter (0–{nw - 1})')
    if not b.get('captions') and not (b.get('motion') or {}).get('no_captions'): warn.append(f'{wo}: Beat ohne captions, der Take bekommt keine Untertitel')
    kt = (b.get('card') or {})
    if kt.get('instant') and not (next((x for x in beats if x.get('take') == tk - 1), {}) or {}).get('card'):   # die Karte bleibt vom Take davor stehen: der muss eine haben
        fehler.append(f'{wo}: card.instant, aber Take {tk - 1} davor hat keine Karte')
    caps = b.get('captions', []); idx = [c[0] for c in caps]
    if idx != sorted(set(idx)): fehler.append(f'{wo}: Wort-Nummern der Captions steigen nicht auf: {idx}')
    if nw is not None and idx and max(idx) >= nw: fehler.append(f'{wo}: Caption beginnt bei Wort {max(idx)}, der Take hat nur {nw} Wörter')
    if idx and idx[0] != 0 and not (b.get('motion') or {}).get('no_captions'): warn.append(f'{wo}: erste Caption beginnt erst bei Wort {idx[0]}, davor steht keine')
    mx = STYLE['captions'].get('max_words') or C['caption_max_woerter_quer' if reel.quer else 'caption_max_woerter_hoch']   # 1:1 zählt wie hoch, der Stilblock „quadrat“ setzt max_words ohnehin
    for c in caps:
        t = cap_text(c)
        if t is None: stacks += 1
        elif n_words(t) > mx: warn.append(f'{wo}: Caption "{t}" hat {n_words(t)} Wörter (höchstens {mx})')
    ti = (b.get('title') or {}).get('text')
    if ti and (n_words(ti) > C['titel_max_woerter'] or len(ti) > C['titel_max_zeichen']):
        warn.append(f'{wo}: Titel "{ti}" ist lang für ein Wort hinter dem Kopf ({n_words(ti)} Wörter, {len(ti)} Zeichen)')
    for m in b.get('markers', []):
        if m.get('label') and n_words(m['label']) > C['marker_max_woerter']: warn.append(f'{wo}: Marker-Beschriftung "{m["label"]}" hat mehr als {C["marker_max_woerter"]} Wörter')
for tk in takes:
    if tk not in gesehen and T is not None and tk in T.by_take: fehler.append(f'Take {tk}: liegt in der Timeline, hat aber keinen Beat im Plan')   # sonst bricht die Planung roh ab
    elif tk not in gesehen and T is None: warn.append(f'Take {tk}: hat keinen Beat im Plan')
if stacks > C['keyword_stacks_max']: warn.append(f'{stacks} Keyword-Stacks im Reel (gedacht sind 4–6, sonst wirkt keiner mehr besonders)')

ht = (plan.get('hook_text') or {}).get('text')
if ht:
    zeilen = [z for z in re.split(r'\\n|\n', ht) if z.strip()]
    if len(zeilen) > C['hooktext_max_zeilen']: warn.append(f'Hook-Text hat {len(zeilen)} Zeilen (höchstens {C["hooktext_max_zeilen"]} kurze)')
    for z in zeilen:
        if n_words(z) > C['hooktext_max_woerter_pro_zeile']: warn.append(f'Hook-Text-Zeile "{z}" hat {n_words(z)} Wörter (höchstens {C["hooktext_max_woerter_pro_zeile"]})')
    erste = ' '.join(' '.join(norm(cap_text(c) or '')) for c in (beats[0].get('captions', []) if beats else []))
    if norm(ht) and ' '.join(norm(ht)) in erste: warn.append('Hook-Text wiederholt nur die Caption des ersten Takes. Er soll den Hook zuspitzen (docs/10 §6)')

# ---------- dichte Passagen: Einblendung an Einblendung ----------
lauf = []
def lauf_ende():
    if len(lauf) >= C['einblendungen_am_stueck']:
        arten = {l for _, l in lauf}; art = f'dasselbe Layout ({arten.pop()})' if len(arten) == 1 else 'Einblendungen'
        warn.append(f'Takes {lauf[0][0]}–{lauf[-1][0]}: {len(lauf)}× {art} am Stück, der Sprecher bekommt dazwischen keine ruhige Passage (docs/10 §5)')
    lauf.clear()
for b in beats:
    lay = b.get('layout', 'talking_head')
    if lay == 'talking_head': lauf_ende()
    elif not (b.get('card') or {}).get('instant') and not (lay == 'demo_split' and lauf and lauf[-1][1] == 'demo_split'): lauf.append((b.get('take'), lay))
lauf_ende()

# ---------- Zeiten (nur mit Timeline) ----------
if T and not fehler:
    ok = [b for b in beats if b.get('take') in T.by_take]
    def halt_bis(k):   # eine Karte bleibt über folgende Takes mit card.instant stehen
        while k + 1 < len(ok) and (ok[k + 1].get('card') or {}).get('instant'): k += 1
        return T.rec_out(ok[k]['take'])
    cues = []
    for k, b in enumerate(ok):
        tk = b['take']; wo = f'Take {tk}'; r0, r1 = T.rec_in(tk), T.rec_out(tk)
        ein = []   # (was, Frame des Erscheinens, Frame des Verschwindens)
        for was, key in (('Titel', 'title'), ('Bild hinter dem Kopf', 'behind')):
            o = b.get(key)
            if o: ein.append((f'{was} "{o.get("text") or o.get("asset")}"', T.word_rec(tk, o['anchor_word']) if 'anchor_word' in o else r0 + o.get('delay_frames', 0), r1))
        if b.get('card') and not b['card'].get('instant'): ein.append(('Karte', r0 + b['card'].get('delay_frames', 0), halt_bis(k)))
        for m in b.get('markers', []):
            if 'anchor_word' in m: ein.append((f'Marker "{m.get("label", "")}"', T.word_rec(tk, m['anchor_word']), halt_bis(k)))
        for was, a, e in ein:
            if sec(e - a) < C['einblendung_min_s']:
                warn.append(f'{wo}: {was} steht nur {sec(e - a):.1f} s, dann endet der Take (mindestens {C["einblendung_min_s"]:.1f} s; früheres Wort wählen oder weglassen)')
        caps = b.get('captions', [])
        if not (b.get('motion') or {}).get('no_captions'):
            for j, c in enumerate(caps):
                a = T.word_rec(tk, c[0]) if j else r0; e = T.word_rec(tk, caps[j + 1][0]) if j + 1 < len(caps) else r1
                if cap_text(c) and sec(e - a) < C['caption_min_s']: warn.append(f'{wo}: Caption "{cap_text(c)}" steht nur {sec(e - a):.2f} s (mindestens {C["caption_min_s"]} s; mit der Nachbar-Caption zusammenlegen)')
        for s in b.get('sfx', []):
            ev = s.get('event')
            if ev == 'word' and 'anchor_word' in s: cues.append((T.word_rec(tk, s['anchor_word']), s.get('kind'), tk, ev))
            elif ev == 'title' and (b.get('title') or {}).get('anchor_word') is not None: cues.append((T.word_rec(tk, b['title']['anchor_word']), s.get('kind'), tk, ev))
            elif ev == 'card_entry': cues.append((r0 + (b.get('card') or {}).get('delay_frames', 0), s.get('kind'), tk, ev))
            elif ev == 'markers': cues += [(T.word_rec(tk, m['anchor_word']), s.get('kind'), tk, ev) for m in b.get('markers', []) if 'anchor_word' in m]
        cues += [(r0 + round(s.get('t', 0) * FPS), s.get('kind'), tk, 'motion') for s in (b.get('motion') or {}).get('sfx', [])]
    cues.sort()
    for (f0, k0, t0, _), (f1, k1, t1, _) in zip(cues, cues[1:]):
        if sec(f1 - f0) < C['sfx_min_abstand_s']: warn.append(f'Sounds "{k0}" (Take {t0}) und "{k1}" (Take {t1}) liegen nur {sec(f1 - f0):.2f} s auseinander')
    dauer = sec(T.rec_out(ok[-1]['take'])) if ok else 0
    if dauer and len(cues) / dauer > C['sfx_max_pro_s']: warn.append(f'{len(cues)} Sounds in {dauer:.0f} s (im Schnitt einer alle {dauer / len(cues):.1f} s). Gedacht ist etwa einer alle 2–3 s, viele Stellen ohne (docs/10 §8)')
    karten = [c for c in cues if c[3] == 'card_entry']
    if len(karten) >= 3 and all('whoosh' in str(c[1]) for c in karten): warn.append(f'Whoosh auf jeder der {len(karten)} Karten. Kein Whoosh bei jedem Einspieler (docs/10 §8)')

res = {'status': 'FEHLER' if fehler else ('WARNUNGEN' if warn else 'OK'), 'mit_zeiten': bool(T) and not fehler, 'fehler': fehler, 'warnungen': warn, 'schwellen': C}
save(reel.edit / 'plan-check.json', res)
for f in fehler: log('FEHLER  ', f)
for w in warn: log('WARNUNG ', w)
log(f'Plan-Prüfung: {res["status"]} ({len(fehler)} Fehler, {len(warn)} Warnungen, {len(beats)} Beats' + ('' if res['mit_zeiten'] else ', ohne Zeit-Prüfungen') + ')')
sys.exit(1 if fehler else 0)
