"""Lernen je Profil (23.11.2026): Was der Nutzer bei mehreren Videos gleich korrigiert, wird als Vorschlag erkannt, auf sein Ja ins Profil
übernommen und lässt sich jederzeit zurücknehmen. Alles liegt als lesbare Datei im Paket, damit jeder Assistent es findet, und bleibt
auf diesem Gerät. Kein Modell, kein Training: gezählt wird, was in den Videos steht.

Profil = das Stilprofil (config/style-profile.json) oder ein eigener Style (eigene/styles/<name>/, reel.json -> "stil").
Ablage je Profil: config/gelernt/ bzw. eigene/styles/<name>/gelernt/ mit
  signale.jsonl   was der Nutzer in der Zeitleiste selbst geändert hat, eine Zeile je Änderung (schreibt workspace/bearbeiten.py)
  regeln.json     jede Regel mit Satz, Wirkung, Belegen, Zählern und Stand (vorschlag, aktiv, ruht, abgelehnt, zurueckgenommen)
  GELERNT.md      die aktiven Regeln als Sätze, höchstens 40 Zeilen: Das liest der Assistent vor dem Schnittplan

Zwei Quellen für Vorschläge, beide erst ab MIN_VIDEOS Videos im selben Profil:
  Anpassungen   derselbe Wert steht bei mehreren Videos unter reel.json -> anpassung (nur für dieses Video): Dann gehört er ins Profil.
                Gezählt wird nur, was der Nutzer verlangt hat (reel.json -> anpassung_wunsch, eine Liste von Pfaden wie "captions.center").
                Was der Assistent von sich aus je Video setzt, etwa einen kleineren Titel, damit er in den Randschutz passt, ist keine
                Vorliebe des Nutzers und taucht nie als Vorschlag auf (echter Lauf am 24.11.2026: „Größe des Titels“ wurde angeboten).
  Stilwahl      zwei Videos nacheinander im selben eigenen Style (reel.json -> stil, nur Standardprofil): „ab jetzt immer dieser Style?“
  Handgriffe    derselbe Eingriff in der Zeitleiste bei mehreren Videos (Sounds entfernt, Titel entfernt, Satzenden verlängert …).

  zsh pipeline/run ../engine/lernen.py stand [--reel <id> | --stil <name>] [--alle]   aktive Regeln und der nächste Vorschlag
  zsh pipeline/run ../engine/lernen.py merken <Kennung> [--reel <id> | --stil <name>]   Vorschlag übernehmen (Ja des Nutzers)
  zsh pipeline/run ../engine/lernen.py ablehnen <Kennung> […]                           nicht übernehmen und nicht wieder fragen
  zsh pipeline/run ../engine/lernen.py zurueck <Kennung> […]                            eine aktive Regel zurücknehmen, alter Wert kommt wieder
  zsh pipeline/run ../engine/lernen.py regel "<Satz>" [--reel <id> | --stil <name>]     eine Vorliebe festhalten, die kein Stilwert ist („nie Sounds bei ernsten Themen“)
  zsh pipeline/run ../engine/lernen.py wunsch --reel <id> <Pfad> [<Pfad> …]             vermerken, dass der Nutzer diese Anpassung verlangt hat (z. B. captions.center)
  zsh pipeline/run ../engine/lernen.py rueckfragen aus|an                               „frag mich nicht mehr“ vor neuen Vorhaben festhalten bzw. zurücknehmen
  zsh pipeline/run ../engine/lernen.py messung                                           je Video: Versionen, Handgriffe, Freigabe (wird es weniger?)
  --json gibt die Daten für die Oberfläche aus
"""
import json, os, re, shutil, statistics, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIN_VIDEOS = 2          # ab so vielen Videos mit derselben Korrektur wird daraus ein Vorschlag. Eine einzelne Korrektur ist noch keine Vorliebe.
MAX_ZEILEN = 40         # Obergrenze für GELERNT.md: Was der Assistent immer liest, muss klein bleiben
WIDERSPRUCH = 2         # so oft darf der Nutzer eine aktive Regel bei späteren Videos wieder ändern, dann ruht sie
NAMEN = {'captions.center': 'Lage der Captions', 'captions.size_px_at_1080': 'Größe der Captions', 'captions.max_words': 'Wörter je Caption', 'captions.max_lines': 'Zeilen je Caption',
         'captions.social': 'Caption-Stil', 'captions.preset': 'Caption-Stil', 'captions.keyword_stacks.use': 'Keyword-Stacks', 'captions.color': 'Farbe der Captions',
         'grade.preset': 'Look', 'grade.strength': 'Stärke des Looks', 'grade.adjust.helligkeit': 'Helligkeit', 'grade.adjust.kontrast': 'Kontrast', 'grade.adjust.saettigung': 'Sättigung', 'grade.adjust.waerme': 'Wärme',
         'hook_text.use': 'Hook-Text', 'title_behind_head.spacing': 'Buchstabenabstand im Titel', 'title_behind_head.size': 'Größe des Titels', 'zoom.default': 'Zoom'}
HANDGRIFFE = {   # Kennung: (Satz, Gegenteil)
    'sfx_del': ('Weniger Sounds setzen', 'sfx_neu'), 'sfx_neu': ('Mehr Sounds setzen', 'sfx_del'),
    'titel_del': ('Weniger Titel hinter dem Kopf', 'titel_neu'), 'titel_neu': ('Mehr Titel hinter dem Kopf', 'titel_del'),
    'grafik_del': ('Weniger Grafik-Bausteine', 'grafik'), 'grafik': ('Mehr Grafik-Bausteine', 'grafik_del'),
    'karte_del': ('Weniger Belegkarten', 'karte'), 'karte': ('Mehr Belegkarten, wenn Material da ist', 'karte_del'),
    'broll_del': ('Weniger B-Roll', 'broll'), 'broll': ('Mehr B-Roll, wenn Material da ist', 'broll_del'),
    'caption_del': ('Weniger Captions, ruhigeres Bild', 'caption_neu'),
    'trim_out_plus': ('Satzenden etwas länger stehen lassen', 'trim_out_minus'), 'trim_out_minus': ('Satzenden knapper schneiden', 'trim_out_plus'),
    'trim_in_plus': ('Satzanfänge knapper schneiden', 'trim_in_minus'), 'trim_in_minus': ('Vor dem Satz etwas mehr Luft lassen', 'trim_in_plus'),
    'zoom_aus': ('Weniger Zoom, ruhigeres Bild', None), 'take_del': ('Strenger kürzen: Sätze, die nichts tragen, früher weglassen', None)}


def jload(p, default=None):
    try: return json.loads(Path(p).read_text())
    except Exception: return default


def jsave(p, d):
    """Atomar schreiben: erst eine Teildatei, dann umbenennen. Ein Abbruch mittendrin hinterlässt nie eine halbe Datei."""
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True); tmp = p.with_name(p.name + f'.{os.getpid()}.teil')
    tmp.write_text(json.dumps(d, indent=1, ensure_ascii=False) + '\n'); os.replace(tmp, p)


def jload_fest(p, default=None):
    """Für Dateien, die danach wieder geschrieben werden (Lernstand, Stilprofil): Ist die Datei da, aber unlesbar, wird sie nach .kaputt
    gesichert und gemeldet. Sonst überschriebe das nächste Schreiben den Lernstand bzw. das ganze Profil mit fast nichts."""
    p = Path(p)
    if not p.exists(): return default
    try: return json.loads(p.read_text())
    except Exception:
        k = p.with_name(p.name + '.kaputt'); shutil.copy2(p, k)
        raise SystemExit(f'{p.name} ist beschädigt und wird nicht überschrieben. Eine Kopie liegt unter {k}. Den Assistenten bitten, sie zu reparieren.')


def ordner(stil=None, root=ROOT):
    return Path(root) / 'eigene' / 'styles' / Path(str(stil)).name / 'gelernt' if stil else Path(root) / 'config' / 'gelernt'


def stil_von(reel, root=ROOT): return (jload(Path(root) / 'reels' / reel / 'reel.json') or {}).get('stil') or None


def _zahl(x): return isinstance(x, (int, float)) and not isinstance(x, bool)


def _flach(d, vor=''):
    """{'captions': {'center': [0.5, 0.2]}} → {'captions.center': [0.5, 0.2]}. Listen und einfache Werte sind Blätter."""
    out = {}
    for k, v in (d or {}).items():
        if k.startswith('_'): continue
        if isinstance(v, dict) and v: out.update(_flach(v, f'{vor}{k}.'))
        else: out[vor + k] = v
    return out


def _hole(d, pfad):
    for k in pfad.split('.'):
        if not isinstance(d, dict) or k not in d: return None
        d = d[k]
    return d


def _setze(d, pfad, wert):
    teile = pfad.split('.')
    for k in teile[:-1]:
        if not isinstance(d.get(k), dict): d[k] = {}
        d = d[k]
    if wert is None: d.pop(teile[-1], None)
    else: d[teile[-1]] = wert


def _aehnlich(a, b, eng=False):
    """Meinen zwei Werte dasselbe? Zwischen Videos großzügig (der Nutzer trifft nie exakt denselben Wert), gegen das Profil eng."""
    if _zahl(a) and _zahl(b): return abs(a - b) <= (0.005 if eng else max(0.05, 0.1 * abs(a)))
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b) and all(_zahl(x) for x in a + b): return all(_aehnlich(x, y, eng) for x, y in zip(a, b))
    return a == b


def _mitte(werte):
    if all(_zahl(w) for w in werte): return round(statistics.median(werte), 3)
    if all(isinstance(w, list) and all(_zahl(x) for x in w) for w in werte): return [round(statistics.median(x), 3) for x in zip(*werte)]
    return werte[-1]


def _txt(w):
    if isinstance(w, bool): return 'an' if w else 'aus'
    if _zahl(w): return f'{w:g}'.replace('.', ',')
    if isinstance(w, list) and all(_zahl(x) for x in w): return ' / '.join(_txt(x) for x in w)
    if isinstance(w, dict): return ', '.join(f'{k} {_txt(v)}' for k, v in w.items())
    return 'nichts' if w is None else str(w)


def videos(stil=None, root=ROOT):
    """Videos dieses Profils mit mindestens einer Version, älteste zuerst. Selbsttests zählen nicht."""
    out = []
    for d in (Path(root) / 'reels').iterdir() if (Path(root) / 'reels').is_dir() else []:
        cfg = jload(d / 'reel.json')
        if cfg is None or 'selbsttest' in d.name or (d / 'ENGINE-SELBSTTEST').exists() or (cfg.get('stil') or None) != (stil or None): continue
        vs = [p for p in (d / 'versions').glob('V*') if p.is_dir()] if (d / 'versions').is_dir() else []
        gew = [str(w) for w in cfg.get('anpassung_wunsch') or []]   # nur was der Nutzer verlangt hat: der Pfad selbst oder ein Abschnitt darüber („captions“ deckt „captions.center“)
        anp = {pf: w for pf, w in _flach(cfg.get('anpassung')).items() if any(pf == g or pf.startswith(g + '.') for g in gew)}
        if vs: out.append({'id': d.name, 'titel': cfg.get('title') or d.name, 'anpassung': anp, 'seit': min(anlage(p) for p in vs), 'versionen': len(vs)})
    return sorted(out, key=lambda v: v['seit'])


def anlage(p):
    """Wann ein Versionsordner angelegt wurde. Nicht die Änderungszeit: Eine spätere Freigabe schreibt in den Ordner, das alte Video wirkte sonst neu
    und widerspräche einer Regel, die nach ihm entstanden ist."""
    st = Path(p).stat(); return getattr(st, 'st_birthtime', None) or st.st_mtime


def profil_wert(pfad, stil=None, root=ROOT):
    root = Path(root)
    if stil:
        w = _hole((jload(root / 'eigene' / 'styles' / Path(str(stil)).name / 'stil.json') or {}).get('profil') or {}, pfad)
        if w is not None: return w
    return _hole(jload(root / 'config' / 'style-profile.json') or {}, pfad)


def profil_setzen(pfad, wert, stil=None, root=ROOT, grund=''):
    root = Path(root)
    if stil:
        p = root / 'eigene' / 'styles' / Path(str(stil)).name / 'stil.json'; d = jload_fest(p) or {'name': stil}; d.setdefault('profil', {}); _setze(d['profil'], pfad, wert); jsave(p, d)
    else:
        p = root / 'config' / 'style-profile.json'; d = jload_fest(p) or {}; alt = _hole(d, pfad); _setze(d, pfad, wert)
        d.setdefault('_changes', []).append({'date': time.strftime('%Y-%m-%d'), 'what': f'{pfad} {_txt(alt)} -> {_txt(wert)}', 'source': 'Gelernt', 'why': grund}); jsave(p, d)


def wunsch(reel, pfade, root=ROOT):
    """Vermerken, dass der Nutzer diese Anpassungen an diesem Video verlangt hat (im Chat, per Notiz oder in der Zeitleiste)."""
    p = Path(root) / 'reels' / reel / 'reel.json'; cfg = jload(p)
    if cfg is None: raise SystemExit(f'Das Video „{reel}“ gibt es nicht.')
    flach = _flach(cfg.get('anpassung')); neu = []
    for pf in pfade:
        pf = str(pf).strip().strip('.')
        if not pf: continue
        if not any(k == pf or k.startswith(pf + '.') for k in flach): raise SystemExit(f'Unter reel.json -> anpassung steht nichts zu „{pf}“. Erst die Anpassung eintragen, dann den Wunsch vermerken. Vorhanden: {", ".join(sorted(flach)) or "nichts"}')
        neu.append(pf)
    alt = [str(w) for w in cfg.get('anpassung_wunsch') or []]; cfg['anpassung_wunsch'] = sorted(set(alt) | set(neu)); jsave(p, cfg); return cfg['anpassung_wunsch']


def signal(reel, version, ops, root=ROOT):
    """Handgriffe des Nutzers aus der Zeitleiste mitschreiben (ruft workspace/bearbeiten.py nach einem gelungenen Render auf)."""
    zeilen = []
    for o in ops or []:
        op = str(o.get('op', '')); k = op
        if op == 'trim': k = f"trim_{'in' if o.get('seite') == 'in' else 'out'}_{'plus' if float(o.get('delta_s') or 0) > 0 else 'minus'}"
        elif op == 'zoom': k = 'zoom_aus' if o.get('von') == o.get('bis') else 'zoom'
        elif op in ('ausschnitt_weg',): k = 'take_del'
        zeilen.append(json.dumps({'zeit': time.strftime('%Y-%m-%d %H:%M'), 'video': reel, 'version': version, 'quelle': 'hand', 'griff': k, 'op': {a: b for a, b in o.items() if a != 'props'}}, ensure_ascii=False))
    if zeilen:
        p = ordner(stil_von(reel, root), root) / 'signale.jsonl'; p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('a') as f: f.write('\n'.join(zeilen) + '\n')
    return len(zeilen)


def signale(stil=None, root=ROOT):
    p = ordner(stil, root) / 'signale.jsonl'; out = []
    for l in p.read_text().splitlines() if p.exists() else []:
        try: out.append(json.loads(l))
        except ValueError: pass
    return out


def regeln(stil=None, root=ROOT): return jload_fest(ordner(stil, root) / 'regeln.json') or []


def _auswerten(stil, root):
    """Alle Muster, die sich aus den Videos dieses Profils ergeben: {Kennung: {satz, wirkung, belege, n}}."""
    vs = videos(stil, root); titel = {v['id']: v['titel'] for v in vs}; out = {}
    pfade = {}
    for v in vs:
        for pf, w in v['anpassung'].items(): pfade.setdefault(pf, []).append((v['id'], w))
    for pf, paare in pfade.items():
        gruppe = [p for p in paare if _aehnlich(p[1], paare[-1][1])]   # die Videos, die es so haben wie das jüngste
        if len(gruppe) < MIN_VIDEOS: continue
        ziel = _mitte([w for _, w in gruppe]); alt = profil_wert(pf, stil, root)
        if alt is not None and _aehnlich(alt, ziel, eng=True): continue   # steht schon so im Profil
        name = NAMEN.get(pf, pf); richtung = ''
        if pf == 'captions.center' and isinstance(alt, list) and isinstance(ziel, list) and len(alt) == len(ziel) == 2: richtung = ' tiefer' if ziel[1] < alt[1] else ' höher' if ziel[1] > alt[1] else ''
        out['anpassung:' + pf] = {'satz': f"{name}{richtung}: {_txt(ziel)} statt {_txt(alt)}", 'wirkung': {pf: ziel}, 'belege': [titel[i] for i, _ in gruppe], 'n': len(gruppe), 'art': 'wert'}
    je = {}
    for s in signale(stil, root):
        if s.get('video') in titel: je.setdefault(s.get('griff'), {}).setdefault(s['video'], 0); je[s['griff']][s['video']] += 1
    for k, (satz, gegen) in HANDGRIFFE.items():
        da = je.get(k, {}); n = len(da)
        if n < MIN_VIDEOS or (gegen and sum(je.get(gegen, {}).values()) >= sum(da.values())): continue
        out['hand:' + k] = {'satz': satz, 'wirkung': None, 'belege': [titel[i] for i in da], 'n': n, 'art': 'ermessen'}
    if not stil: out.update(_stilwahl(root))
    return out, vs, je


def _stilwahl(root):
    """Die beiden jüngsten Videos (mit Version, ohne Selbsttests) haben denselben eigenen Style: Vorschlag, ihn ab jetzt ohne Frage zu nehmen."""
    vs = []
    for d in (Path(root) / 'reels').iterdir() if (Path(root) / 'reels').is_dir() else []:
        cfg = jload(d / 'reel.json')
        if cfg is None or 'selbsttest' in d.name or (d / 'ENGINE-SELBSTTEST').exists(): continue
        vv = [p for p in (d / 'versions').glob('V*') if p.is_dir()] if (d / 'versions').is_dir() else []
        if vv: vs.append((min(p.stat().st_mtime for p in vv), cfg.get('stil') or '', cfg.get('title') or d.name))
    vs.sort(); letzte = vs[-MIN_VIDEOS:]
    if len(letzte) < MIN_VIDEOS or not letzte[-1][1] or any(v[1] != letzte[-1][1] for v in letzte): return {}
    name = letzte[-1][1]
    return {'stilwahl:' + name: {'satz': f'Neue Videos im Style „{name}“ schneiden, ohne nach dem Style zu fragen', 'wirkung': None, 'belege': [v[2] for v in letzte], 'n': len(letzte), 'art': 'ermessen'}}


RUECKFRAGEN = 'gesagt:rueckfragen-aus'


def rueckfragen(an, root=ROOT):
    """„Frag mich nicht mehr“ (aus) bzw. wieder fragen (an). Gilt fürs ganze Paket, der Workspace liest es für seinen Schalter."""
    rs, r = _regel(None, root, RUECKFRAGEN)
    if an:
        if r and r.get('stand') == 'aktiv': return zurueck(RUECKFRAGEN, None, root)
        return {'id': RUECKFRAGEN, 'stand': 'zurueckgenommen'}
    if not r: r = {'id': RUECKFRAGEN}; rs.append(r)
    r.update(satz='Vor einem neuen Vorhaben nicht nachfragen, selbst entscheiden', wirkung=None, belege=[], stand='aktiv', herkunft='gesagt', seit=time.strftime('%Y-%m-%d'), seit_zeit=time.time(), bestaetigt=0, widersprochen=0)
    jsave(ordner(None, root) / 'regeln.json', rs); schreibe_gelernt(None, root); return r


def stand(stil=None, root=ROOT, pflegen=True):
    """Aktive Regeln, offene Vorschläge und was ruht. Zählt dabei nach, ob spätere Videos eine aktive Regel bestätigen oder ihr widersprechen."""
    muster, vs, je = _auswerten(stil, root); rs = regeln(stil, root); geaendert = False
    for r in rs:
        if r.get('stand') != 'aktiv': continue
        spaeter = [v for v in vs if v['seit'] > r.get('seit_zeit', 0)]; wider = 0
        if r.get('wirkung'):
            pf, ziel = next(iter(r['wirkung'].items())); wider = sum(1 for v in spaeter if pf in v['anpassung'] and not _aehnlich(v['anpassung'][pf], ziel))
        elif r['id'].startswith('hand:'):
            gegen = HANDGRIFFE.get(r['id'][5:], (None, None))[1]; wider = sum(1 for v in spaeter if je.get(gegen, {}).get(v['id'])) if gegen else 0
        best = len(spaeter) - wider
        if (r.get('bestaetigt'), r.get('widersprochen')) != (best, wider): r['bestaetigt'], r['widersprochen'] = best, wider; geaendert = True
        if pflegen and wider >= WIDERSPRUCH:   # der Nutzer macht es inzwischen anders: Regel ruht, der alte Wert gilt wieder
            if r.get('wirkung'):
                for pf in r['wirkung']: profil_setzen(pf, r.get('vorher', {}).get(pf), stil, root, f"Regel ruht: bei {wider} späteren Videos wieder geändert")
            r['stand'] = 'ruht'; r['ruht_seit'] = time.strftime('%Y-%m-%d'); geaendert = True
    bekannt = {r['id'] for r in rs}
    vorschlaege = sorted(({'id': k, **m} for k, m in muster.items() if k not in bekannt), key=lambda m: (-m['n'], m['art'] != 'wert', m['id']))
    if geaendert and pflegen: jsave(ordner(stil, root) / 'regeln.json', rs); schreibe_gelernt(stil, root)
    return {'profil': stil or 'Stilprofil', 'aktiv': [r for r in rs if r.get('stand') == 'aktiv'], 'ruht': [r for r in rs if r.get('stand') == 'ruht'],
            'vorschlaege': vorschlaege, 'videos': len(vs), 'alle': rs}


def schreibe_gelernt(stil=None, root=ROOT):
    rs = [r for r in regeln(stil, root) if r.get('stand') == 'aktiv']; p = ordner(stil, root) / 'GELERNT.md'
    z = [f"# Gelernt für {'den Style „' + str(stil) + '“' if stil else 'das Stilprofil'}", '',
         'Vorlieben des Nutzers aus seinen bisherigen Videos. Halte dich daran, außer er sagt bei diesem Video etwas anderes. Stilwerte sind schon ins Profil eingetragen, die Sätze hier erklären sie nur.', '']
    for r in rs[-(MAX_ZEILEN - 6):]:
        z.append(f"- {r['satz']}" + (f" (aus: {', '.join(r.get('belege', [])[:3])})" if r.get('belege') else '') + ('' if r.get('wirkung') else ' [dein Ermessen im Schnittplan]'))
    if not rs:
        p.unlink(missing_ok=True); return None
    p.parent.mkdir(parents=True, exist_ok=True); p.write_text('\n'.join(z) + '\n'); return p


def _regel(stil, root, rid):
    rs = regeln(stil, root); return rs, next((r for r in rs if r['id'] == rid), None)


def merken(rid, stil=None, root=ROOT):
    """Vorschlag übernehmen: Stilwert ins Profil eintragen (alter Wert wird für die Rücknahme aufgehoben), Regel wird aktiv."""
    if rid.startswith('stilwahl:'): stil = None   # die Wahl des Styles gehört zum Standardprofil
    rs, r = _regel(stil, root, rid)
    if r and r.get('stand') == 'aktiv': return r
    m = _auswerten(stil, root)[0].get(rid)
    if not m and not r: raise SystemExit(f'Den Vorschlag „{rid}“ gibt es für dieses Profil nicht. `lernen.py stand --alle` zeigt die Kennungen.')
    if not r: r = {'id': rid}; rs.append(r)
    if m: r.update(satz=m['satz'], wirkung=m['wirkung'], belege=m['belege'])
    if r.get('wirkung'):
        r['vorher'] = {pf: profil_wert(pf, stil, root) for pf in r['wirkung']}
        for pf, w in r['wirkung'].items(): profil_setzen(pf, w, stil, root, f"in {len(r.get('belege', []))} Videos so gesetzt: {', '.join(r.get('belege', []))}")
    r.update(stand='aktiv', seit=time.strftime('%Y-%m-%d'), seit_zeit=time.time(), bestaetigt=0, widersprochen=0, herkunft=r.get('herkunft') or 'beobachtet')
    jsave(ordner(stil, root) / 'regeln.json', rs); schreibe_gelernt(stil, root); return r


def ablehnen(rid, stil=None, root=ROOT):
    if rid.startswith('stilwahl:'): stil = None
    rs, r = _regel(stil, root, rid); m = _auswerten(stil, root)[0].get(rid)
    if not r:
        if not m: raise SystemExit(f'Den Vorschlag „{rid}“ gibt es für dieses Profil nicht.')
        r = {'id': rid, 'satz': m['satz'], 'belege': m['belege']}; rs.append(r)
    r.update(stand='abgelehnt', seit=time.strftime('%Y-%m-%d')); jsave(ordner(stil, root) / 'regeln.json', rs); schreibe_gelernt(stil, root); return r


def zurueck(rid, stil=None, root=ROOT):
    """Eine aktive oder ruhende Regel zurücknehmen: Der Wert von vorher steht wieder im Profil, gefragt wird danach nicht noch einmal."""
    if rid.startswith('stilwahl:'): stil = None
    rs, r = _regel(stil, root, rid)
    if not r: raise SystemExit(f'Die Regel „{rid}“ gibt es für dieses Profil nicht.')
    if r.get('stand') == 'aktiv' and r.get('wirkung'):
        for pf in r['wirkung']: profil_setzen(pf, (r.get('vorher') or {}).get(pf), stil, root, 'Gelernte Regel zurückgenommen')
    r.update(stand='zurueckgenommen', zurueck_am=time.strftime('%Y-%m-%d')); jsave(ordner(stil, root) / 'regeln.json', rs); schreibe_gelernt(stil, root); return r


def regel(satz, stil=None, root=ROOT, beleg=None):
    """Eine ausdrücklich gesagte Vorliebe festhalten, die kein Stilwert ist. Gilt sofort (Gesagtes schlägt Beobachtetes)."""
    satz = ' '.join(str(satz).split())[:240]
    if not satz: raise SystemExit('Der Satz fehlt.')
    rs = regeln(stil, root); rid = 'gesagt:' + re.sub(r'[^a-z0-9]+', '-', satz.lower())[:40].strip('-')
    r = next((x for x in rs if x['id'] == rid), None) or {'id': rid}
    if r not in rs: rs.append(r)
    r.update(satz=satz, wirkung=None, belege=[beleg] if beleg else [], stand='aktiv', herkunft='gesagt', seit=time.strftime('%Y-%m-%d'), seit_zeit=time.time(), bestaetigt=0, widersprochen=0)
    jsave(ordner(stil, root) / 'regeln.json', rs); schreibe_gelernt(stil, root); return r


def messung(root=ROOT):
    """Je Video, älteste zuerst: Versionen, Handgriffe des Nutzers, Freigabe. Sinkt das über die Videos, wird der erste Wurf besser."""
    root = Path(root); out = []
    for stil in sorted({(jload(d / 'reel.json') or {}).get('stil') or '' for d in (root / 'reels').iterdir() if (d / 'reel.json').exists()} if (root / 'reels').is_dir() else []):
        hand = {}
        for s in signale(stil or None, root): hand[s.get('video')] = hand.get(s.get('video'), 0) + 1
        for v in videos(stil or None, root):
            frei = any((p / 'APPROVAL.json').exists() for p in (root / 'reels' / v['id'] / 'versions').glob('V*'))
            out.append({'video': v['titel'], 'profil': stil or 'Stilprofil', 'datum': time.strftime('%Y-%m-%d', time.localtime(v['seit'])), 'versionen': v['versionen'], 'handgriffe': hand.get(v['id'], 0), 'freigegeben': frei, 'seit': v['seit']})
    return sorted(out, key=lambda x: x['seit'])


def zeige(st, alle=False):
    print(f"Profil: {st['profil']} ({st['videos']} Videos)")
    if st['aktiv']: print('Gelernt und aktiv:'); [print(f"  - {r['satz']}  [{r['id']}]") for r in st['aktiv']]
    if st['ruht']: print('Ruht, weil später anders gemacht:'); [print(f"  - {r['satz']}  [{r['id']}]") for r in st['ruht']]
    vs = st['vorschlaege'] if alle else st['vorschlaege'][:1]
    if vs:
        print('Vorschlag (frag den Nutzer in einem Satz, übernimm nur auf sein Ja):' if not alle else 'Vorschläge:')
        for v in vs: print(f"  - {v['satz']}. Gesehen in {v['n']} Videos: {', '.join(v['belege'][:4])}.\n    Ja:   lernen.py merken {v['id']}\n    Nein: lernen.py ablehnen {v['id']}")
    elif not st['aktiv'] and not st['ruht']: print('Noch nichts gelernt und kein Vorschlag. Vorschläge entstehen, wenn dieselbe Korrektur bei mindestens zwei Videos vorkommt.')
    else: print('Kein neuer Vorschlag.')


if __name__ == '__main__':
    a = sys.argv[1:]; als_json = '--json' in a; alle = '--alle' in a; a = [x for x in a if x not in ('--json', '--alle')]; stil = None
    if '--stil' in a: i = a.index('--stil'); stil = a[i + 1] if i + 1 < len(a) else None; del a[i:i + 2]
    reel = None
    if '--reel' in a:
        i = a.index('--reel'); reel = a[i + 1] if i + 1 < len(a) else None; del a[i:i + 2]
        if not reel or not (ROOT / 'reels' / reel / 'reel.json').exists(): sys.exit('Aufruf mit --reel <id>: Die Kennung ist der Ordnername unter reels/.')
        stil = stil_von(reel)
    cmd = a[0] if a else ''
    if cmd == 'stand':
        st = stand(stil)
        if stil: st['vorschlaege'] += [v for v in stand(None)['vorschlaege'] if v['id'].startswith('stilwahl:')]   # Wahl des Styles: Standardprofil
        print(json.dumps(st, ensure_ascii=False, indent=1)) if als_json else zeige(st, alle)
    elif cmd in ('merken', 'ablehnen', 'zurueck') and len(a) > 1:
        r = {'merken': merken, 'ablehnen': ablehnen, 'zurueck': zurueck}[cmd](a[1], stil)
        print(json.dumps(r, ensure_ascii=False) if als_json else {'merken': 'GEMERKT', 'ablehnen': 'ABGELEHNT', 'zurueck': 'ZURÜCKGENOMMEN'}[cmd] + f": {r.get('satz', a[1])}")
    elif cmd == 'wunsch' and reel and len(a) > 1: print('VERMERKT als Wunsch des Nutzers: ' + ', '.join(wunsch(reel, a[1:])))
    elif cmd == 'regel' and len(a) > 1: r = regel(a[1], stil, beleg=reel); print(json.dumps(r, ensure_ascii=False) if als_json else f"GEMERKT: {r['satz']}")
    elif cmd == 'rueckfragen' and len(a) > 1 and a[1] in ('aus', 'an'):
        rueckfragen(a[1] == 'an'); print('VERMERKT: vor neuen Vorhaben ' + ('wieder kurz nachfragen' if a[1] == 'an' else 'nicht mehr nachfragen, selbst entscheiden'))
    elif cmd == 'messung':
        m = messung()
        if als_json: print(json.dumps(m, ensure_ascii=False, indent=1))
        else:
            print(f"{'Datum':10}  {'Profil':12}  {'Versionen':>9}  {'Handgriffe':>10}  {'frei':>4}  Video")
            for x in m: print(f"{x['datum']:10}  {x['profil'][:12]:12}  {x['versionen']:>9}  {x['handgriffe']:>10}  {'ja' if x['freigegeben'] else '':>4}  {x['video']}")
    else: print(__doc__)
