"""Film ohne Kamera (23.11.2026): ein ganzes Video nur aus Animationen, Bildern und Clips, ohne Rohaufnahme.

Für Erklärvideos, Firmenkanäle ohne Gesicht und Videos aus KI-B-Roll. Den Takt gibt der Sprecherton vor (eigene Aufnahme oder eine
Stimme aus einem verbundenen Dienst); ohne Ton wird die Länge jeder Szene aus ihrem Text geschätzt.

Alles steht in reels/<id>/film/film.json:

  {"thema": "nacht",                      Name eines Themas der Animations-Library oder ein Objekt mit Werten
   "ton": "sprecher.wav",                 Datei in reels/<id>/film/ (fehlt sie: stummer Film mit geschätzten Längen)
   "musik": "musik.mp3",                  optional, läuft leise unter dem Sprecher
   "untertitel": true,                    Wörter unten im Bild, im Takt des Tons
   "untertitel_stil": "leise",            optional: dünn und klein, bis 4 Wörter, kommende Wörter gedimmt (fehlt: fett wie bisher)
   "bewegung": "feder",                   optional: Einstieg per Feder 2 Bilder vor dem Wort, langsamer Kamerazug über jede Szene
   "look": "studio",                      optional: Film-Look als Schicht (Abdunklung, Glühen, Körnung)
   "fps": 24,                             optional: 24, 25 oder 30 Bilder pro Sekunde (fehlt: 30)
   "unschaerfe": 6,                       optional: Bewegungsunschärfe über so viele Zwischenbilder je Bild (Verschluss 0,35), kostet das Mehrfache an Rechenzeit
   "szenen": [
     {"text": "Gesprochener Satz.", "kopf": "Überschrift mit *Akzent*", "baustein": "zaehler", "props": {"wert": 70}},
     {"text": "Nächster Satz.", "bild": "material/foto.png", "kopf": "…"},      Standbild im Vollbild mit langsamem Zoom
     {"text": "Noch ein Satz.", "clip": "material/stadt.mp4", "ab": 2.0},        Clip im Vollbild (eigener oder KI-B-Roll), ohne seinen Ton
     {"dauer": 2.5, "baustein": "wortmarke", "props": {"text": "Fertig"}}        ohne Text: feste Länge in Sekunden
   ]}

Stil „eine Welt“ (24.11.2026, docs/21): statt einer Folie pro Satz eine feste 3D-Szene, pro Satz eine neue Kamera-Lage:
  {"stil": "welt", "qualitaet": "normal",
   "welt": {"marke": "Autocut", "dinge": [{"id": "tor", "art": "tor", "ort": [0, -2.6]}, {"id": "karten", "art": "karten", "anzahl": 12, "ort": [0, .6]}]},
   "szenen": [{"text": "Eine Aufnahme wird zu zwölf Varianten.", "blick": "aufsicht", "auf": "karten", "tu": [{"was": "raster", "wer": "karten", "wort": 5}]}]}

Stile je Szene mischen (26.11.2026, docs/16): jede Szene darf "stil": "karten" | "studio" | "welt" tragen. Ist mehr als ein Stil dabei, wird
der Film in Abschnitten gerendert und mit Überblendungen verbunden (gleiche Länge, Zeiten aus dem ganzen Ton).

Eine Szene steht, solange ihr Satz gesprochen wird. `text` muss dem entsprechen, was im Ton gesagt wird (Reihenfolge wie im Ton).
Bilder, Clips und Ton werden mit ihrem Dateinamen gefunden, wenn sie in reels/<id>/film/, in reels/<id>/film/material/ oder im
Belege-Ordner des Videos liegen (Videos/<Titel>/Belege/, dorthin legt pipeline/holen.py Ergebnisse aus verbundenen Diensten).

Aufruf (immer mit `zsh pipeline/run ../engine/film.py …`, unter Windows `pipeline/run.cmd`):
  neu "<Titel>"                        legt reels/<id>/ mit einer Beispiel-film.json an und Videos/<Titel>/Export/
  zeiten --reel <id>                   zeigt, wann welche Szene läuft (aus dem Ton oder geschätzt)
  standbild --reel <id> <sek> […]      Prüfbilder nach reels/<id>/film/stills/ (Clips erscheinen dort als leere Fläche)
  zeit --reel <id>                     misst kurz und sagt, wie lange der Render dauern wird (vor jedem Render im Stil „welt“ nennen)
  storyboard --reel <id>               ein Bild je Szene auf einem Bogen (film/storyboard/), ohne Ton und ohne Guthaben: vor Stimme und Clips zeigen
  pruefen --reel <id>                  Stil welt: prüft die Szene aus ihrer Geometrie (Beschriftung verdeckt oder außerhalb, Dinge ineinander,
                                       im Boden, Kamera durch ein Ding), ohne zu rendern. Läuft auch beim Storyboard und vor fertig
  fertig --reel <id> [--4k]            rendert eine neue Version (Stil „welt“ mit "qualitaet": "blender": --skala 50 für halbe Größe, --proben 64,
                                       --nur-zeit misst nur; fertige Bilder bleiben stehen, ein abgebrochener Lauf setzt fort)
  fertig --reel <id> [--4k]            (wie oben) rendert eine neue Version nach Videos/<Titel>/Export/ und zeigt sie im Workspace
"""
import difflib, json, os, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; REELS = ROOT / 'reels'; MOTION = ROOT / 'motion'; FPS = 30
sys.path.insert(0, str(ROOT / 'pipeline')); sys.path.insert(0, str(ROOT / 'workspace')); sys.path.insert(0, str(Path(__file__).resolve().parent))
BILD = {'.png', '.jpg', '.jpeg', '.webp'}; CLIP = {'.mp4', '.mov', '.m4v', '.webm'}
# Stil „eine Welt“: was motion/library/welt.js kennt (dort ARTEN, EREIGNISSE, BLICKE, QUALITAET; test_welt.py hält beide Listen gleich)
W_DINGE = ('saeulen', 'stationen', 'tafel', 'bahn', 'clips', 'kopf', 'monitor', 'feld', 'schrift', 'leiste', 'kasten', 'podest', 'schild', 'zahl', 'karten'); W_BLICKE = ('totale', 'nah', 'aufsicht', 'seite', 'flach', 'schraeg'); W_QUAL = {'entwurf': 8, 'normal': 32, 'fein': 96}; W_EINSCHUB = ('uhr', 'kalender')
W_TUN = {'rein': W_DINGE, 'raus': W_DINGE, 'fahren': W_DINGE, 'an': ('leiste', 'monitor'), 'farbe': ('schild',), 'text': ('schild', 'monitor'), 'legen': ('clips',), 'schneiden': ('clips',), 'spielen': ('kopf',), 'wachsen': ('saeulen',), 'weiter': ('stationen',), 'zeilen': ('tafel',), 'haken': ('tafel',), 'zaehlen': ('zahl',), 'raster': ('karten',), 'reihe': ('karten',), 'leuchten': ('karten', 'clips'), 'dimmen': ('karten',), 'heben': ('karten', 'clips', 'saeulen'), 'fliegen': ('karten',)}


def ist_welt(spec): return spec.get('stil') == 'welt'


# Stile je Szene mischen (26.11.2026): jede Szene darf "stil": "karten" | "studio" | "welt" tragen (fehlt: Stil des Films). Stehen im Film mehr als
# ein Stil, wird er in Abschnitte zerlegt (aufeinanderfolgende Szenen gleichen Stils), jeder Abschnitt mit seiner eigenen Bühne gerendert und mit
# einer Überblendung verbunden, die die Länge nicht ändert. Die Zeiten kommen einmal für den ganzen Film aus dem Ton, Untertitel, Takt (24 Bilder,
# sobald Tiefe oder 3D dabei ist) und Untertitel-Stil gelten für den ganzen Film. docs/16 → Stile mischen.
STUDIO = {'bewegung': 'feder', 'look': 'studio', 'untertitel_stil': 'leise', 'fps': 24, 'unschaerfe': 4}; STILE = ('karten', 'studio', 'welt'); UEBERGANG = .4


def grundstil(spec): return 'welt' if spec.get('stil') == 'welt' or spec.get('_grundstil') == 'welt' else 'studio' if spec.get('bewegung') else 'karten'
def stil_szene(spec, s): return s.get('stil') if s.get('stil') in STILE else grundstil(spec)
def ist_gemischt(spec): return bool(spec.get('_gemischt'))


def gemischt_vorbereiten(spec):
    """Prüft die Stile der Szenen. Ist mehr als einer dabei, wird der Film als gemischt markiert (spec['stil'] = 'gemischt')."""
    for i, s in enumerate(spec['szenen']):
        if s.get('stil') is not None and s['stil'] not in STILE: raise SystemExit(f"Szene {i + 1}: stil {s['stil']!r} gibt es nicht. Es gibt: karten (Motion-Grafik), studio (Motion-Grafik mit Tiefe), welt (3D-Szene).")
    st = {stil_szene(spec, s) for s in spec['szenen']}
    if len(st) < 2: return spec
    g = grundstil(spec); spec['_grundstil'] = g; spec['_gemischt'] = True; spec['stil'] = 'gemischt'
    for s in spec['szenen']: s['_stil'] = s.get('stil') if s.get('stil') in STILE else g
    return spec


def film_fps(spec):
    try: v = int(spec.get('fps') or 0)
    except (TypeError, ValueError): v = 0
    if v in (24, 25, 30): return v
    return 24 if any(s['_stil'] != 'karten' for s in spec['szenen']) else FPS


def abschnitte(f, spec):
    """Zerlegt einen gemischten Film in Abschnitte. Jeder trägt ein eigenes Teil-film.json mit festen Zeiten ('_zeiten'), damit alle Abschnitte
    auf derselben Zeitachse liegen wie der Ton."""
    sz, gesamt, ut = zeiten(f, spec); bps = fps_von(spec); us = spec.get('untertitel_stil') or ('leise' if any(s['_stil'] != 'karten' for s in spec['szenen']) else None)
    gruppen = []
    for i, s in enumerate(sz):
        if gruppen and gruppen[-1]['stil'] == spec['szenen'][i]['_stil']: gruppen[-1]['nr'].append(i)
        else: gruppen.append({'stil': spec['szenen'][i]['_stil'], 'nr': [i]})
    raus = []
    for j, g in enumerate(gruppen):
        a = 0.0 if j == 0 else sz[g['nr'][0]]['von']; b = gesamt if j + 1 == len(gruppen) else sz[gruppen[j + 1]['nr'][0]]['von']
        lok = []
        for i in g['nr']:
            s = dict(sz[i]); s['von'] = round(max(0.0, s['von'] - a), 3); s['bis'] = round(min(b, s['bis']) - a, 3); s['wz'] = [round(max(0.0, w - a), 3) for w in s.get('wz') or []]; s.pop('_stil', None); s.pop('stil', None); lok.append(s)
        lok[0]['von'] = 0.0; lok[-1]['bis'] = round(b - a, 3)
        u2 = [{**u, 'von': round(u['von'] - a, 3), 'bis': round(min(u['bis'], b) - a, 3), **({'woerter': [[w, round(t - a, 3)] for w, t in u['woerter']]} if u.get('woerter') else {})} for u in ut if a <= u['von'] < b]
        sub = {k: v for k, v in spec.items() if k not in ('szenen', 'stil', '_gemischt', '_grundstil', *STUDIO)}
        sub.update({'fps': bps, **({'untertitel_stil': us} if us else {})})
        if g['stil'] == 'studio': sub.update({k: v for k, v in STUDIO.items() if k not in ('fps', 'untertitel_stil')})
        if g['stil'] == 'welt':
            sub['stil'] = 'welt'
            if sub.get('qualitaet') == 'blender': sub['qualitaet'] = 'fein'   # Blender rechnet nur ganze Welt-Filme
        sub['szenen'] = [{k: v for k, v in spec['szenen'][i].items() if k not in ('stil', '_stil')} for i in g['nr']]
        sub['_zeiten'] = (lok, round(b - a, 3), u2 if spec.get('untertitel', True) else [])
        raus.append({'stil': g['stil'], 'nr': g['nr'], 'von': a, 'bis': b, 'spec': sub})
    return raus


def welt_pruefen(spec):
    """Prüft die Angaben für den Stil „eine Welt“ und sagt bei Fehlern, welche Szene und was erlaubt ist."""
    w = spec.get('welt') if isinstance(spec.get('welt'), dict) else {}; dinge = {}
    for d in w.get('dinge') or []:
        if not isinstance(d, dict) or not re.fullmatch(r'[a-z0-9_]{1,24}', str(d.get('id') or '')): raise SystemExit(f"Welt: Jedes Ding braucht eine id aus Kleinbuchstaben, Ziffern, Unterstrich ({d!r}).")
        if d.get('art') not in W_DINGE: raise SystemExit(f"Welt: Ding {d['id']} hat die unbekannte Art {d.get('art')!r}. Es gibt: {', '.join(W_DINGE)}.")
        if d['id'] in dinge: raise SystemExit(f"Welt: Die id {d['id']} gibt es zweimal.")
        o = d.get('ort', [0, 0])
        if not (isinstance(o, list) and len(o) == 2 and all(isinstance(v, (int, float)) for v in o)): raise SystemExit(f"Welt: Ding {d['id']} braucht ort als [x, z] in Metern.")
        if d['art'] in ('clips', 'kopf') and dinge.get(d.get('bahn')) != 'bahn': raise SystemExit(f"Welt: {d['id']} braucht bahn = die id einer Bahn, die in der Liste davor steht.")
        dinge[d['id']] = d['art']
    if not dinge: raise SystemExit('Stil „welt“: film.json braucht "welt": {"dinge": [...]} mit mindestens einem Ding (docs/21).')
    if spec.get('qualitaet') and spec['qualitaet'] not in W_QUAL and spec['qualitaet'] != 'blender': raise SystemExit(f"qualitaet: {spec['qualitaet']!r} gibt es nicht. Es gibt: {', '.join(W_QUAL)}, blender.")
    for i, s in enumerate(spec['szenen']):
        b = s.get('blick')
        if b is not None and b not in W_BLICKE and not (isinstance(b, list) and len(b) == 6): raise SystemExit(f"Szene {i + 1}: blick {b!r} gibt es nicht. Es gibt: {', '.join(W_BLICKE)}.")
        for a in ([s['auf']] if isinstance(s.get('auf'), str) else s.get('auf') or []):
            if a != 'alles' and a not in dinge: raise SystemExit(f"Szene {i + 1}: auf {a!r} ist kein Ding der Welt ({', '.join(dinge)}).")
        nw = len(str(s.get('text') or '').split()); es = s.get('einschub')
        if es is not None and not (isinstance(es, dict) and es.get('art') in W_EINSCHUB): raise SystemExit(f"Szene {i + 1}: einschub braucht art, es gibt: {', '.join(W_EINSCHUB)}.")
        if es and es.get('wort') is not None and not (isinstance(es['wort'], int) and 1 <= es['wort'] <= max(1, nw)): raise SystemExit(f"Szene {i + 1}: einschub.wort {es['wort']!r} liegt außerhalb des Satzes (1 bis {nw}).")
        for e in s.get('tu') or []:
            if e.get('was') not in W_TUN: raise SystemExit(f"Szene {i + 1}: tu.was {e.get('was')!r} gibt es nicht. Es gibt: {', '.join(W_TUN)}.")
            if e.get('wer') not in dinge: raise SystemExit(f"Szene {i + 1}: tu.wer {e.get('wer')!r} ist kein Ding der Welt ({', '.join(dinge)}).")
            if dinge[e['wer']] not in W_TUN[e['was']]: raise SystemExit(f"Szene {i + 1}: „{e['was']}“ geht nicht mit {e['wer']} (Art {dinge[e['wer']]}), nur mit: {', '.join(W_TUN[e['was']])}.")
            if e.get('wort') is not None and not (isinstance(e['wort'], int) and 1 <= e['wort'] <= max(1, nw)): raise SystemExit(f"Szene {i + 1}: wort {e['wort']!r} liegt außerhalb des Satzes (1 bis {nw}).")
            for k in ('nach', 'von_ding'):
                if isinstance(e.get(k), str) and e[k] not in dinge: raise SystemExit(f"Szene {i + 1}: {k} {e[k]!r} ist kein Ding der Welt.")
            for z in ([e['zu']] if isinstance(e.get('zu'), str) else e.get('zu') or []):
                if isinstance(z, str) and z not in dinge: raise SystemExit(f"Szene {i + 1}: zu {z!r} ist kein Ding der Welt.")
            if e['was'] == 'fliegen' and not e.get('zu'): raise SystemExit(f"Szene {i + 1}: „fliegen“ braucht zu (ein Ding oder mehrere).")
    return dinge


def arg(n, d=None): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
def jload(p, d=None):
    try: return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception: return d


def ff():
    import grafik; return grafik.node_env()


def lage(reel):
    d = REELS / reel; f = d / 'film'; spec = jload(f / 'film.json')
    if not spec: raise SystemExit(f'{f / "film.json"} fehlt oder ist kein gültiges JSON. Neu anlegen: film.py neu "<Titel>"')
    if not spec.get('szenen'): raise SystemExit('film.json hat keine Szenen.')
    cfg = jload(d / 'reel.json') or {}; belege = Path(cfg.get('media_dir') or d) / 'Belege'
    def finde(name, was):
        # Material liegt im Film-Ordner, im Belege-Ordner des Videos (dorthin legt pipeline/holen.py Ergebnisse aus verbundenen Diensten) oder irgendwo mit vollem Pfad
        for q in (f / name, f / 'material' / name, belege / name, Path(os.path.expanduser(name))):
            if q.is_file():
                if f.resolve() in q.resolve().parents: return str(q.resolve().relative_to(f.resolve())).replace(os.sep, '/')
                ziel = f / 'material' / q.name; ziel.parent.mkdir(exist_ok=True)   # die Bühne liefert nur Dateien aus dem Film-Ordner aus, darum eine Kopie
                if not ziel.exists() or ziel.stat().st_size != q.stat().st_size: shutil.copy2(q, ziel)
                return 'material/' + q.name
        raise SystemExit(f"{was}: {name} gibt es nicht (gesucht in {f}, {f / 'material'} und {belege}).")
    for i, s in enumerate(spec['szenen']):
        for k in ('bild', 'clip'):
            if s.get(k): s[k] = finde(s[k], f'Szene {i + 1}, {k}')
        if s.get('bild') and Path(s['bild']).suffix.lower() not in BILD: raise SystemExit(f"Szene {i + 1}: {s['bild']} ist kein Bild (png, jpg, webp).")
        if s.get('clip') and Path(s['clip']).suffix.lower() not in CLIP: raise SystemExit(f"Szene {i + 1}: {s['clip']} ist kein Clip (mp4, mov, m4v, webm).")
    gemischt_vorbereiten(spec)
    for i, s in enumerate(spec['szenen']):
        if not (s.get('baustein') or s.get('bild') or s.get('clip')) and (s.get('_stil') or stil_szene(spec, s)) != 'welt':
            raise SystemExit(f'Szene {i + 1} hat weder baustein noch bild noch clip' + (' (im gemischten Film braucht jede Szene außerhalb der 3D-Szene einen Baustein, ein Bild oder einen Clip).' if ist_gemischt(spec) else '.'))
    for k in ('ton', 'musik'):
        if spec.get(k): spec[k] = finde(spec[k], 'Ton' if k == 'ton' else 'Musik')
    if ist_welt(spec): welt_pruefen(spec)
    if ist_gemischt(spec) and any(s['_stil'] == 'welt' for s in spec['szenen']):
        welt_pruefen({**spec, 'szenen': [s if s['_stil'] == 'welt' else {k: v for k, v in s.items() if k in ('text',)} for s in spec['szenen']]})
    return d, f, spec


def fps_von(spec):
    """Bilder pro Sekunde des Films: 24 (Film-Takt), 25 oder 30. Alles andere fällt auf 30 zurück."""
    if ist_gemischt(spec): return film_fps(spec)
    std = 24 if ist_welt(spec) else FPS   # eine Welt läuft im Film-Takt, wenn nichts anderes verlangt ist
    try: v = int(spec.get('fps') or std)
    except (TypeError, ValueError): v = std
    return v if v in (24, 25, 30) else std


def unschaerfe_von(spec):
    """Zwischenbilder je Bild für die Bewegungsunschärfe (0 = aus). true = 6, höchstens 16."""
    u = spec.get('unschaerfe')
    if u is True: return 6
    try: u = int(u or 0)
    except (TypeError, ValueError): u = 0
    return 0 if u < 2 else min(u, 16)


def norm(w): return re.sub(r'[^a-zäöüß0-9]', '', w.lower())


def woerter_aus_ton(f, spec):
    """Wörter mit Zeiten aus dem Sprecherton. Das Ergebnis wird neben dem Ton aufbewahrt, solange sich der Ton nicht ändert."""
    ton = f / spec['ton']; lager = f / 'ton-woerter.json'; marke = f'{ton.name}:{ton.stat().st_size}:{int(ton.stat().st_mtime)}'
    alt = jload(lager) or {}
    if alt.get('marke') == marke: return alt['woerter'], alt['dauer']
    import plattform
    wav = f / 'ton-16k.wav'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(ton), '-ac', '1', '-ar', '16000', str(wav)], check=True, env=ff())
    r = plattform.asr(wav); out = []
    for s in r['sentences']:
        for t in s['tokens']:
            if t['text'].startswith(' ') or not out: out.append([t['text'].strip(), t['start'], t['end']])
            else: out[-1][0] += t['text']; out[-1][2] = t['end']
    p = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(ton)], capture_output=True, text=True, env=ff())
    dauer = float(p.stdout.strip() or 0) or (out[-1][2] + .5 if out else 0); wav.unlink(missing_ok=True)
    lager.write_text(json.dumps({'marke': marke, 'dauer': dauer, 'woerter': out}, ensure_ascii=False), encoding='utf-8'); return out, dauer


def zeiten(f, spec):
    """Liefert (szenen mit von/bis, gesamtdauer, untertitel). Mit Ton: jede Szene beginnt, wo ihr erster Satz gesprochen wird."""
    if spec.get('_zeiten'): a, b, c = spec['_zeiten']; return json.loads(json.dumps(a)), b, json.loads(json.dumps(c))   # Abschnitt eines gemischten Films: Zeiten stehen fest
    sz = [dict(s) for s in spec['szenen']]; ut = []; tief = ist_welt(spec) or (ist_gemischt(spec) and any(s['_stil'] != 'karten' for s in spec['szenen']))
    leise = spec.get('untertitel_stil', 'leise' if tief else None) == 'leise'; mw, mz = (4, 30) if leise else (3, 18); bps = fps_von(spec)
    vorlauf = 2 / bps if spec.get('bewegung') or tief else .12   # Bewegung „Feder“: die Szene beginnt 2 Bilder vor ihrem ersten Wort
    def raus(cur):
        u = {'von': cur[0][1], 'bis': cur[-1][2], 'text': ' '.join(x[0] for x in cur)}
        if leise: u['woerter'] = [[x[0], round(x[1], 3)] for x in cur]   # je Wort seine Sekunde: bis dahin steht es gedimmt
        ut.append(u)
    def phrasen(ws):   # Untertitel: höchstens drei Wörter oder 18 Zeichen (leise: vier Wörter, 30 Zeichen), Satzende trennt
        cur = []
        for w, a, b in ws:
            if cur and (len(cur) >= mw or len(' '.join(x[0] for x in cur)) + len(w) > mz or b - cur[0][1] > 2.2): raus(cur); cur = []
            cur.append((w, a, b))
            if re.search(r'[.!?]$', w): raus(cur); cur = []
        if cur: raus(cur)
    if spec.get('ton'):
        ws, dauer = woerter_aus_ton(f, spec); asr = [norm(w[0]) for w in ws]; skript = []; erst = []; roh = []
        for i, s in enumerate(sz):
            erst.append(len(skript) if s.get('text') else None)
            for w in str(s.get('text') or '').split():
                if norm(w): skript.append(norm(w)); roh.append(w)
        bl = difflib.SequenceMatcher(None, skript, asr, autojunk=False).get_matching_blocks(); paar = {}
        for b in bl:
            for k in range(b.size): paar[b.a + k] = b.b + k
        def ort(j):   # Stelle im Ton für das j-te Wort des Skripts: getroffen, sonst das nächste getroffene danach
            for k in range(j, len(skript)):
                if k in paar: return max(0, paar[k] - (k - j))
            return None
        letzte = 0.0; ohne = []
        for i, s in enumerate(sz):
            if erst[i] is None: s['von'] = None; continue
            o = ort(erst[i])
            if o is None or o >= len(ws): ohne.append(i + 1); s['von'] = None; continue
            s['von'] = 0.0 if i == 0 else max(letzte + .2, ws[o][1] - vorlauf); letzte = s['von']
        if sz[0].get('von') is None: sz[0]['von'] = 0.0
        # Szenen ohne Text (feste Dauer) oder ohne Treffer: hinter die vorige setzen
        for i, s in enumerate(sz):   # eine Szene ohne Text mitten im Film steht mit ihrer eigenen Dauer vor der nächsten gesprochenen, ohne Überlappung
            if s['von'] is None:
                v = sz[i - 1]; nxt = next((x['von'] for x in sz[i + 1:] if x['von'] is not None), None)
                if nxt is None: s['von'] = v['von'] + max(.3, float(v.get('dauer') or 2.0))
                else:
                    lo, hi = v['von'] + .3, nxt - .3
                    s['von'] = (v['von'] + nxt) / 2 if hi < lo else min(max(nxt - float(s.get('dauer') or 2.0), lo), hi)
        ende = dauer + .4
        for i, s in enumerate(sz):
            n = sz[i + 1]['von'] if i + 1 < len(sz) else max(ende, s['von'] + float(s.get('dauer') or 0))
            if s.get('dauer') and not s.get('text') and i + 1 == len(sz): n = max(n, s['von'] + float(s['dauer']))
            s['bis'] = max(n, s['von'] + .3)
        gesamt = sz[-1]['bis']
        # Untertitel zeigen den Text aus film.json (die Erkennung verhört sich bei Namen und Zahlen), die Zeiten kommen aus dem Ton.
        # Wörter, die die Erkennung nicht getroffen hat, liegen gleichmäßig zwischen ihren Nachbarn.
        zt = [(ws[paar[j]][1], ws[paar[j]][2]) if j in paar else None for j in range(len(roh))]; j = 0
        while j < len(zt):
            if zt[j] is None:
                k = j
                while k < len(zt) and zt[k] is None: k += 1
                a0 = zt[j - 1][1] if j else 0.0; b0 = zt[k][0] if k < len(zt) else dauer; st = max(.05, (b0 - a0) / (k - j))
                for m in range(j, k): zt[m] = (a0 + (m - j) * st, a0 + (m - j + 1) * st)
                j = k
            else: j += 1
        phrasen([(w, a0, b0) for w, (a0, b0) in zip(roh, zt)] if roh else ws)
        for i, s in enumerate(sz):   # Sekunde jedes Wortes der Szene (für Ereignisse im Stil „welt“)
            k = len(str(s.get('text') or '').split()); s['wz'] = [round(zt[erst[i] + j][0], 3) if erst[i] is not None and erst[i] + j < len(zt) else round(s['von'], 3) for j in range(k)]
        if ohne: print(f"Hinweis: Szene {', '.join(map(str, ohne))} im Ton nicht gefunden (Text weicht vom Gesprochenen ab), sie folgt direkt auf die Szene davor.", flush=True)
    else:
        t = 0.0
        for s in sz:
            n = len(str(s.get('text') or '').split()); d = float(s.get('dauer') or max(1.8, n / 2.6 + .6)); s['von'] = t; s['bis'] = t + d
            wl = str(s.get('text') or '').split()
            vl = min(.2, d / 4); st = max(.02, d - 2 * vl) / len(wl) if wl else 0   # sehr kurze Szene: Vorlauf schrumpft mit, Wortzeiten laufen nie rückwärts
            if wl: phrasen([(w, t + vl + k * st, t + vl + (k + 1) * st) for k, w in enumerate(wl)]); s['wz'] = [round(t + vl + k * st, 3) for k in range(len(wl))]
            t += d
        gesamt = t
    for u in ut: u['von'] = round(u['von'], 3)
    for a, b in zip(ut, ut[1:]): a['bis'] = round(min(b['von'], max(a['bis'], a['von'] + .25) + .25), 3)   # Untertitel bleibt kurz stehen, aber nie in den nächsten hinein
    if ut: ut[-1]['bis'] = round(ut[-1]['bis'] + .3, 3)
    return sz, gesamt, (ut if spec.get('untertitel', True) else [])


def thema(spec):
    import grafik; eig, std = grafik.themen(); th = spec.get('thema') or std or 'nacht'
    return eig[th] if isinstance(th, str) and th in eig else th


def seite(f, spec): return f / ('welt.html' if ist_welt(spec) else 'buehne.html')


def welt_buehne(f, spec):
    """Schreibt welt.json für motion/library/welt.js: die Dinge, je Szene eine Kamera-Einstellung und die Ereignisse mit ihrer Sekunde.
    Ein Ereignis beginnt 1,5 Bilder vor seinem Stichwort (`wort` = das wievielte Wort des Satzes, sonst das erste; `sek` = Sekunden nach Szenenbeginn).
    Szenen ohne `blick` bleiben in der Einstellung davor: So läuft ein Kamerazug über mehrere Sätze."""
    sz, gesamt, ut = zeiten(f, spec); bps = fps_von(spec); n = int(round(gesamt * bps)); ein = []; ev = []; es = []
    for i, s in enumerate(sz):
        if s.get('einschub'):   # 2D-Einschub: füllt das Bild für die Dauer des Satzes, die Welt läuft darunter weiter
            q = s['einschub']; wz = s.get('wz') or []; t = wz[min(len(wz), int(q.get('wort') or 1)) - 1] - 1.5 / bps if wz else s['von']
            es.append({**{k: v for k, v in q.items() if k != 'wort'}, 'von': round(s['von'], 3), 'bis': round(s['bis'], 3), 't': round(max(s['von'], t), 3)})
        if s.get('blick') or not ein: ein.append({'von': round(s['von'], 3), 'bis': round(s['bis'], 3), 'blick': s.get('blick') or 'totale', 'auf': s.get('auf') or 'alles', **({'weite': s['weite']} if s.get('weite') else {})})
        else: ein[-1]['bis'] = round(s['bis'], 3)
        for e in s.get('tu') or []:
            wz = s.get('wz') or []; t = s['von'] + float(e['sek']) if e.get('sek') is not None else (wz[min(len(wz), int(e.get('wort') or 1)) - 1] - 1.5 / bps if wz else s['von'])
            ev.append({**{k: v for k, v in e.items() if k not in ('wort', 'sek')}, 't': round(max(0.0, t), 3)})
    w = {'breite': 1080, 'hoehe': 1920, 'fps': bps, 'frames': n, 'dauer': round(gesamt, 3), 'qualitaet': 'fein' if spec.get('qualitaet') == 'blender' else spec.get('qualitaet') or 'normal', 'untertitel_stil': spec.get('untertitel_stil') or 'leise',
         **({'look': spec['look']} if isinstance(spec.get('look'), dict) else {}), 'welt': spec['welt'], 'einstellungen': ein, 'einschuebe': es, 'ereignisse': sorted(ev, key=lambda e: e['t']), 'untertitel': ut}
    (f / 'welt.json').write_text(json.dumps(w, ensure_ascii=False, indent=1), encoding='utf-8'); shutil.copy2(MOTION / 'library' / 'welt.html', f / 'welt.html')
    return sz, gesamt, n, False


def welt_zeit(f, spec, n, k=4):
    """Misst drei Bilder aus der Mitte des Films und rechnet auf den ganzen Render hoch. Liefert (Sekunden je Bild, geschätzte Minuten)."""
    import grafik; bps = fps_von(spec); ts = [f'{n * a / bps:.3f}' for a in (.3, .5, .7)]
    aus = lauf([grafik.node(), str(MOTION / 'render.mjs'), str(f / 'welt.html'), 'stills', *ts, '--w', '1080', '--h', '1920'], 'Die Zeitmessung')
    ms = sorted(int(m) for m in re.findall(r'still \S+ (\d+) ms', aus)); je = (ms[len(ms) // 2] if ms else 500) / 1000
    return je, welt_dauer(n, je, spec.get('qualitaet') == 'fein') / 60


def welt_geometrie(f, spec):
    """Prüft die Welt-Szenen aus ihrer Geometrie, ohne zu rendern (motion/library/welt-pruefung.js): Beschriftungen verdeckt, hinter der Kamera,
    außerhalb des Bildes oder der Safe Zone; Dinge ineinander, im Boden oder schwebend; Kamera durch ein Ding. Gemessen an den Zeiten des
    Storyboards, die Kamera zwölfmal je Sekunde. Liefert die Funde mit Szene (ab 1) und Sekunde im ganzen Film."""
    import grafik
    teile = [(a['von'], a['spec'], a['nr']) for a in abschnitte(f, spec) if a['stil'] == 'welt'] if ist_gemischt(spec) else [(0.0, spec, None)] if ist_welt(spec) else []
    funde = []; o = f / 'pruefung'
    try:
        for von, sub, nr in teile:
            sz = welt_buehne(f, sub)[0]; w = json.loads((f / 'welt.json').read_text(encoding='utf-8'))
            w.update(qualitaet='entwurf', proben=1, pruefung=[round(s['von'] + (s['bis'] - s['von']) * .8, 2) for s in sz])   # dieselben Zeiten wie das Storyboard
            shutil.rmtree(o, ignore_errors=True); o.mkdir(); (o / 'pruef.json').write_text(json.dumps(w, ensure_ascii=False), encoding='utf-8'); shutil.copy2(MOTION / 'library' / 'welt.html', o / 'pruef.html')
            aus = lauf([grafik.node(), str(MOTION / 'render.mjs'), str(o / 'pruef.html'), 'stills', '--w', '1080', '--h', '1920'], 'Die Prüfung der Szene')
            m = re.search(r'PRUEFUNG (\[.*\])', aus)
            for x in json.loads(m.group(1)) if m else []:
                i = max([j for j, s in enumerate(sz) if s['von'] <= x['t'] + 1e-6] or [0])
                funde.append({**x, 'szene': (nr[i] if nr else i) + 1, 't': round(x['t'] + von, 2), 'bis': round(x['bis'] + von, 2)})
    finally: shutil.rmtree(o, ignore_errors=True)
    return sorted(funde, key=lambda x: (x['szene'], x['t']))


def geometrie_melden(funde):
    for x in funde: print(f"PRUEFUNG Szene {x['szene']} bei {x['t']:.1f} s" + (f" (bis {x['bis']:.1f} s)" if x['mal'] > 1 and x['bis'] > x['t'] else '') + f": {x['text']}", flush=True)
    print('PRUEFUNG ' + (f"{len(funde)} Fund(e) aus der Geometrie der Szene. Behebe sie vor dem Render in film.json (ort, dreh, blick, weite, auf; docs/21, Abschnitt Prüfung)." if funde else 'Geometrie der Szene ohne Befund (Beschriftungen, Abstände, Boden, Kamera).'), flush=True)


def cmd_pruefen():
    d, f, spec = lage(arg('--reel'))
    if not (ist_welt(spec) or (ist_gemischt(spec) and any(s.get('_stil') == 'welt' for s in spec['szenen']))): raise SystemExit('Die Prüfung gibt es nur für Filme im Stil „welt“.')
    funde = welt_geometrie(f, spec); geometrie_melden(funde)
    if '--json' in sys.argv: print('FUNDE ' + json.dumps(funde, ensure_ascii=False))


def welt_dauer(n, je, fein=False):
    """Sekunden für n Bilder bei je Sekunden pro Einzelbild. Vom Einzelbild sind rund 0,22 s Aufnahme und Kodieren (laufen in vier Prozessen nebeneinander),
    der Rest ist Grafikkarte, und die teilen sich alle Prozesse. Gemessen am 24.11.2026 auf einem M4: vier Prozesse brauchen zusammen 0,39 bis 0,78 der Zeit eines
    einzelnen (leere Szene normal 0,44, fein 0,78, volle Szene normal 0,39). Motiv Schnittplatz, 508 Bilder: normal 0,33 s je Einzelbild und 81 s gesamt (Faktor 0,39), fein 0,48 s und 274 s (Faktor 1,06:
    bei 96 Proben bremsen sich vier Prozesse auf der Grafikkarte gegenseitig aus). Darum 0,45 für entwurf und normal, 1,1 für fein."""
    return n * je * (1.1 if fein else .45) + 15


BLENDER_SEITE = 'https://www.blender.org/download/'


def blender_programm():
    """Pfad zu Blender, falls es auf diesem Rechner installiert ist (es liegt dem Paket nicht bei). ES_BLENDER überschreibt die Suche."""
    import glob
    kand = [os.environ.get('ES_BLENDER'), shutil.which('blender'), '/Applications/Blender.app/Contents/MacOS/Blender', str(Path.home() / 'Applications' / 'Blender.app' / 'Contents' / 'MacOS' / 'Blender')]
    for basis in (os.environ.get('PROGRAMFILES'), os.environ.get('PROGRAMFILES(X86)')):
        if basis: kand += sorted(glob.glob(os.path.join(basis, 'Blender Foundation', '*', 'blender.exe')), reverse=True)
    for k in kand:
        if k and Path(k).is_file(): return k
    return None


def blender_skript(): return ROOT / 'blender' / 'autocut_blender.py'   # eigenes Stück unter der GPL, liegt getrennt vom übrigen Programm (blender/LIESMICH.md)


def blender_bereit():
    """(Programm, Skript) oder (None, Grund): Qualität „blender“ geht nur, wenn Blender installiert ist und das Steuerskript beiliegt."""
    if not blender_skript().is_file(): return None, 'Das Steuerskript für Blender (blender/autocut_blender.py) liegt diesem Paket nicht bei.'
    b = blender_programm()
    if not b: return None, f'Blender ist auf diesem Rechner nicht installiert. Es ist kostenlos: {BLENDER_SEITE} (danach noch einmal rendern).'
    return b, str(blender_skript())


def blender_dauer(n, je): return n * je + 20   # Blender rechnet ein Bild nach dem anderen


def welt_blender(f, spec, n, bps, arbeit, prog, nur_zeit=False):
    """Abgabe-Fassung in Blender (Cycles): Die Szene wird aus der 3D-Bühne ausgeführt (motion/welt-ausfuhr.mjs) und von blender/autocut_blender.py
    Bild für Bild gerechnet. Einschübe und Untertitel kommen weiter aus der eigenen Engine. Fertige Bilder bleiben in film/blender/bilder stehen:
    Ein abgebrochener Lauf macht dort weiter. Liefert das Video ohne Ton (basis.mp4)."""
    import grafik, hashlib
    ord_ = f / 'blender'; ord_.mkdir(exist_ok=True); skala = int(arg('--skala', '100')); proben = int(arg('--proben', '64'))
    print('==> Szene für Blender ausführen', flush=True); lauf([grafik.node(), str(MOTION / 'welt-ausfuhr.mjs'), str(f / 'welt.html'), str(ord_)], 'Die Ausfuhr der Szene')
    sj = ord_ / 'szene.json'; marke = hashlib.sha1(sj.read_bytes()).hexdigest()[:16] + f'-{skala}-{proben}'; bilder = ord_ / 'bilder'
    if (ord_ / 'marke.txt').exists() and (ord_ / 'marke.txt').read_text() != marke: shutil.rmtree(bilder, ignore_errors=True)   # andere Szene oder Einstellung: alte Bilder gelten nicht mehr
    bilder.mkdir(exist_ok=True); (ord_ / 'marke.txt').write_text(marke); sz = json.loads(sj.read_text(encoding='utf-8'))
    welt = [b['n'] for b in sz['bilder'] if not b.get('einschub')]; es = [b['n'] for b in sz['bilder'] if b.get('einschub')]; fehlt = [k for k in welt if not (bilder / f'f-{k:04d}.png').exists()]
    def blender(von, bis, zeile=None):
        pr = subprocess.Popen([prog, '-b', '-P', str(blender_skript()), '--', '--szene', str(sj), '--aus', str(bilder), '--von', str(von), '--bis', str(bis), '--skala', str(skala), '--proben', str(proben)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); zeiten_ = []; ende = ''
        for z in pr.stdout:
            ende = (ende + z)[-1500:]; m = re.match(r'BILDZEIT (\d+) ([\d.]+) s', z)
            if m: zeiten_.append(float(m.group(2))); zeile and zeile(int(m.group(1)), zeiten_)
        if pr.wait() or 'BLENDER FERTIG' not in ende: raise SystemExit('Blender ist mit einem Fehler ausgestiegen:\n' + ende[-900:])
        return zeiten_
    if fehlt:   # ehrliche Zeitangabe: ein Bild aus der Mitte rechnen, hochrechnen (das Bild bleibt stehen)
        probe = fehlt[len(fehlt) // 2]; zz = blender(probe, probe + 2); je = zz[-1] if zz else 30.0; fehlt = [k for k in fehlt if not (bilder / f'f-{k:04d}.png').exists()]; sek = blender_dauer(len(fehlt), je)   # zwei Bilder rechnen, das zweite zählt: im ersten steckt das Aufwärmen der Grafikkarte
        print(f'ZEIT Qualität Blender: {je:.0f} s je Bild, noch {len(fehlt)} Bilder, der Render dauert rund ' + (f'{sek / 3600:.1f} Stunden' if sek > 5400 else f'{max(1, round(sek / 60))} Minuten') + '. Er lässt sich abbrechen und später fortsetzen.', flush=True)
    if nur_zeit: return None
    if fehlt:
        print(f'==> Blender rechnet {len(fehlt)} Bilder', flush=True)
        blender(min(fehlt), max(fehlt) + 1, lambda k, zz: len(zz) % 24 == 0 and print(f'    {len(zz)} von {len(fehlt)} Bildern, noch rund {max(1, round((len(fehlt) - len(zz)) * sum(zz[-24:]) / 24 / 60))} Minuten', flush=True))
    if es:   # Einschübe (Strichgrafik) rechnet weiter die eigene Engine, in dieselbe Bildfolge
        print('==> Einschübe aus der eigenen Engine', flush=True)
        bloecke = []; start = prev = es[0]
        for k in es[1:] + [None]:
            if k is None or k != prev + 1: bloecke.append((start, prev + 1)); start = k
            prev = k
        for a, b in bloecke: lauf([grafik.node(), str(MOTION / 'render.mjs'), str(f / 'welt.html'), 'frames', str(bilder), '--w', '1080', '--h', '1920', '--from', str(a), '--to', str(b)], 'Der Einschub')
    else: bloecke = []
    print('==> Untertitel als eigene Schicht', flush=True); ut = ord_ / 'untertitel'; shutil.rmtree(ut, ignore_errors=True)
    hat_ut = bool(json.loads((f / 'welt.json').read_text(encoding='utf-8')).get('untertitel'))
    if hat_ut: lauf([grafik.node(), str(MOTION / 'render.mjs'), str(f / 'welt.html'), 'frames', str(ut), '--w', '1080', '--h', '1920', '--captions'], 'Die Untertitel')
    # Zusammensetzen: Abdunklung am Rand und Körnung nur über den Blender-Bildern (die Einschübe bringen beides schon mit), Untertitel darüber
    aus_ = ' + '.join(f'between(n,{a},{b - 1})' for a, b in bloecke) or '0'; an = f"enable='not({aus_})'"; basis = arbeit / 'basis.mp4'
    fl = f"[0:v]scale=1080:1920:flags=lanczos,format=yuv420p,vignette=angle=PI/4.6:{an},noise=alls=5:allf=t:{an}[b]" + (';[b][1:v]overlay=format=auto[v]' if hat_ut else ';[b]null[v]')
    cmd = ['ffmpeg', '-v', 'error', '-y', '-framerate', str(bps), '-i', str(bilder / 'f-%04d.png')] + (['-framerate', str(bps), '-i', str(ut / 'f-%04d.png')] if hat_ut else []) + ['-filter_complex', fl, '-map', '[v]', *__import__('plattform').encoder('h264', 40, shutil.which('ffmpeg', path=ff()['PATH']) or 'ffmpeg'), '-pix_fmt', 'yuv420p', str(basis)]   # außerhalb von Apple nicht videotoolbox verlangen (auf Windows ungeprüft)
    r = subprocess.run(cmd, env=ff(), capture_output=True, text=True)
    if r.returncode or not basis.exists(): raise SystemExit('Das Zusammensetzen der Blender-Bilder ist fehlgeschlagen:\n' + r.stderr[-900:])
    return basis


def buehnen(f, spec, dpr=1):
    """Schreibt die Bühne des ganzen Films (szenen.json) und, falls Clips mit Überschrift oder Untertiteln da sind, eine durchsichtige
    zweite Bühne (szenen-ueber.json), die später über den Clips liegt."""
    import grafik
    if ist_welt(spec): return welt_buehne(f, spec)
    sz, gesamt, ut = zeiten(f, spec); bps = fps_von(spec); n = int(round(gesamt * bps)); th = thema(spec); unten = []; ueber = []
    for s in sz:
        e = {'von': round(s['von'], 3), 'bis': round(s['bis'], 3), 'kopf': s.get('kopf')}
        if s.get('clip'):
            unten.append({**e, 'baustein': 'leer', 'kopf': None}); ueber.append({**e, 'baustein': 'leer'})
        elif s.get('bild'): unten.append({**e, 'baustein': 'bild', 'props': {'datei': s['bild'], **(s.get('props') or {})}})
        else: unten.append({**e, 'baustein': s['baustein'], 'props': s.get('props') or {}, 'quelle': s.get('quelle')})
    clips = [s for s in sz if s.get('clip')]
    def in_clip(u): return any(c['von'] <= u['von'] < c['bis'] for c in clips)
    basis = {'thema': th, 'breite': 1080, 'hoehe': 1920, 'fps': bps, 'frames': n, **{k: spec[k] for k in ('bewegung', 'look', 'untertitel_stil') if spec.get(k)}, **({'text_fest': True} if unschaerfe_von(spec) else {}), **grafik.zahlen()}
    (f / 'szenen.json').write_text(json.dumps({**basis, 'szenen': unten, 'untertitel': [u for u in ut if not in_clip(u)]}, ensure_ascii=False, indent=1), encoding='utf-8')
    shutil.copy2(MOTION / 'library' / 'buehne.html', f / 'buehne.html'); grafik.eigene_js(f)
    hat_ueber = bool(clips) and (any(c.get('kopf') for c in clips) or any(in_clip(u) for u in ut))
    if hat_ueber:
        (f / 'szenen-ueber.json').write_text(json.dumps({**basis, 'transparent': True, 'szenen': ueber, 'untertitel': [u for u in ut if in_clip(u)]}, ensure_ascii=False, indent=1), encoding='utf-8')
        shutil.copy2(MOTION / 'library' / 'buehne.html', f / 'buehne-ueber.html')
    return sz, gesamt, n, hat_ueber


def lauf(cmd, was):
    r = subprocess.run(cmd, cwd=MOTION, env=ff(), capture_output=True, text=True)
    aus = r.stdout + r.stderr; fehler = [z for z in aus.splitlines() if 'pageerror' in z or 'FEHLER' in z or 'Baustein ' in z]
    if r.returncode or fehler:
        import grafik; raise SystemExit(grafik.renderer_fehlt(aus) or f'{was} ist fehlgeschlagen:\n' + ('\n'.join(fehler) or aus[-900:]))
    return aus


def basis_rendern(f, spec, gesamt, n, arbeit, dpr, k, name='basis.mp4'):
    """Rendert die Bühne (Bausteine oder Welt) in k Teilen nebeneinander und hängt sie zu arbeit/<name> zusammen."""
    import grafik
    zw = unschaerfe_von(spec); blur = ['--zwischenbilder', str(zw)] if zw else []; bps = fps_von(spec)
    print(f'==> Animation rendern ({gesamt:.0f} s, {n} Bilder bei {bps} fps' + (f', Bewegungsunschärfe mit {zw} Zwischenbildern: rund {zw}-fache Rechenzeit' if zw else '') + ')', flush=True)
    if ist_welt(spec):   # ehrliche Zeitangabe vor dem Render: drei Bilder messen, hochrechnen
        je, mi = welt_zeit(f, spec, n, k); print(f'ZEIT Stil „eine Welt“, Qualität {spec.get("qualitaet") or "normal"}: {je:.2f} s je Bild, der Render dauert rund {max(1, round(mi))} Minute(n).', flush=True)
    kanten = [round(i * n / k) for i in range(k + 1)]; teile = [(a, b) for a, b in zip(kanten, kanten[1:]) if b > a]; stamm = Path(name).stem
    def teil(j):
        a, b = teile[j]; out = arbeit / f'{stamm}-teil{j:02d}.mp4'
        lauf([grafik.node(), str(MOTION / 'render.mjs'), str(seite(f, spec)), 'film', str(out), '--w', '1080', '--h', '1920', '--dpr', dpr, '--from', str(a), '--to', str(b), *blur], f'Der Render (Teil {j + 1})'); return out
    with ThreadPoolExecutor(max_workers=k) as ex: outs = list(ex.map(teil, range(len(teile))))
    liste = arbeit / f'{stamm}-liste.txt'; liste.write_text(''.join(f"file '{o.name}'\n" for o in outs)); basis = arbeit / name
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', liste.name, '-c', 'copy', name], cwd=arbeit, check=True, env=ff())
    for o in outs: o.unlink(missing_ok=True)
    return basis


NAMEN = {'karten': 'Motion-Grafik', 'studio': 'Motion-Grafik mit Tiefe', 'welt': '3D-Szene'}


def gemischt_rendern(f, spec, arbeit, dpr, k):
    """Gemischter Film: jeden Abschnitt mit seiner Bühne rendern (Schichten über Clips gleich mit), dann mit Überblendungen verbinden.
    Die Überblendung nimmt das letzte Bild eines Abschnitts als Standbild dazu, so bleibt jeder Abschnitt genau so lang wie seine Szenen."""
    import grafik
    ab = abschnitte(f, spec); bps = fps_von(spec); teile = []
    print('GEMISCHT ' + ' | '.join(f"{NAMEN[a['stil']]}: Szene {a['nr'][0] + 1}" + (f" bis {a['nr'][-1] + 1}" if len(a['nr']) > 1 else '') + f" ({a['bis'] - a['von']:.1f} s)" for a in ab), flush=True)
    for j, a in enumerate(ab):
        sub = a['spec']; ssz, g, n, hu = buehnen(f, sub)
        n = max(1, int(round(a['bis'] * bps)) - int(round(a['von'] * bps)))   # Bildzahl aus der ganzen Zeitachse: je Abschnitt gerundet liefe das Bild gegen den Ton weg
        print(f"==> Abschnitt {j + 1} von {len(ab)}: {NAMEN[a['stil']]}", flush=True)
        teile.append((basis_rendern(f, sub, g, n, arbeit, dpr, k, f'abschnitt{j:02d}.mp4'), n / bps))
        if hu:   # Überschriften und Untertitel über Clips dieses Abschnitts, Bildnummern danach auf die ganze Zeitachse verschoben
            zw = unschaerfe_von(sub); blur = ['--zwischenbilder', str(zw)] if zw else []; a0 = int(round(a['von'] * bps))
            for li, s in enumerate(ssz):
                if not s.get('clip'): continue
                gi = a['nr'][li]; x, y = int(round(s['von'] * bps)), int(round(s['bis'] * bps)); tmp = arbeit / f'ueber-lok{gi:02d}'
                lauf([grafik.node(), str(MOTION / 'render.mjs'), str(f / 'buehne-ueber.html'), 'frames', str(tmp), '--w', '1080', '--h', '1920', '--dpr', dpr, '--from', str(x), '--to', str(y), *blur], 'Die Schicht über dem Clip')
                ziel = arbeit / f'ueber{gi:02d}'; ziel.mkdir(exist_ok=True)
                for p in sorted(tmp.glob('f-*.png')): p.rename(ziel / f'f-{int(p.stem[2:]) + a0:04d}.png')
                shutil.rmtree(tmp, ignore_errors=True)
    if len(teile) == 1: return teile[0][0]
    print(f'==> Abschnitte verbinden ({len(teile) - 1} Überblendung(en))', flush=True)
    ein = []; fl = []; letzt = '0:v'; t = 0.0
    for p, _ in teile: ein += ['-i', str(p)]
    for j in range(1, len(teile)):
        t += teile[j - 1][1]; d = round(min(UEBERGANG, teile[j - 1][1] / 3, teile[j][1] / 3), 3)
        fl.append(f"[{letzt}]tpad=stop_mode=clone:stop_duration={d},settb=AVTB,fps={bps}[p{j}]"); fl.append(f"[{j}:v]settb=AVTB,fps={bps}[q{j}]")
        fl.append(f"[p{j}][q{j}]xfade=transition=fade:duration={d}:offset={t:.3f}[x{j}]"); letzt = f'x{j}'
    basis = arbeit / 'basis.mp4'
    import plattform; env = ff(); enc = plattform.encoder('h264', 40 if dpr == '2' else 24, shutil.which('ffmpeg', path=env['PATH']) or 'ffmpeg')   # Arbeitskopie wie die Bühne (kein x264 im Paket)
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', *ein, '-filter_complex', ';'.join(fl), '-map', f'[{letzt}]', *enc, '-pix_fmt', 'yuv420p', str(basis)], env=env, capture_output=True, text=True)
    if r.returncode: raise SystemExit('Die Abschnitte ließen sich nicht verbinden:\n' + r.stderr[-700:])
    for p, _ in teile: p.unlink(missing_ok=True)
    return basis


def standbilder(f, spec, ts, was='Das Standbild'):
    """Rendert Standbilder nach f/stills/<t>.png. Im gemischten Film aus der Bühne des Abschnitts, in dem die Sekunde liegt."""
    import grafik
    shutil.rmtree(f / 'stills', ignore_errors=True)
    if not ist_gemischt(spec):
        lauf([grafik.node(), str(MOTION / 'render.mjs'), str(seite(f, spec)), 'stills', *ts, '--w', '1080', '--h', '1920'], was); return
    ab = abschnitte(f, spec); sammel = f / 'stills-gemischt'; shutil.rmtree(sammel, ignore_errors=True); sammel.mkdir()
    for a in ab:
        hier = [t for t in ts if a['von'] <= float(t) < a['bis'] or (a is ab[-1] and float(t) >= a['bis'])]
        if not hier: continue
        buehnen(f, a['spec']); lok = [f'{max(0.0, float(t) - a["von"]):.3f}' for t in hier]; shutil.rmtree(f / 'stills', ignore_errors=True)
        lauf([grafik.node(), str(MOTION / 'render.mjs'), str(seite(f, a['spec'])), 'stills', *lok, '--w', '1080', '--h', '1920'], was)
        for t, l in zip(hier, lok): shutil.move(str(f / 'stills' / f'{l}.png'), sammel / f'{t}.png')
    shutil.rmtree(f / 'stills', ignore_errors=True); sammel.rename(f / 'stills')


def dateiname(titel):
    """Titel als Datei- und Ordnername: „Vorher/Nachher“, „24/7“ und Zeichen, die Windows nicht erlaubt (? : " * < > |), werden zu Bindestrichen."""
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]', '-', str(titel)).strip(' .') or 'Film'


def cmd_neu():
    titel = sys.argv[2] if len(sys.argv) > 2 else ''
    if not titel.strip(): raise SystemExit('Aufruf: film.py neu "<Titel>"')
    rid = re.sub(r'[^a-z0-9]+', '-', titel.lower().replace('ä', 'ae').replace('ö', 'oe').replace('ü', 'ue').replace('ß', 'ss')).strip('-')[:40] or 'film'
    d = REELS / rid
    if (d / 'reel.json').exists(): raise SystemExit(f'reels/{rid} gibt es schon.')
    ex = ROOT / 'Videos' / dateiname(titel) / 'Export'; ex.mkdir(parents=True, exist_ok=True); (d / 'film' / 'material').mkdir(parents=True, exist_ok=True); (d / 'preview').mkdir(exist_ok=True)
    (d / 'reel.json').write_text(json.dumps({'title': titel, 'art': 'film', 'format': 'hoch', 'fps': str(FPS), 'width': 1080, 'height': 1920, 'media_dir': str(ex.parent), 'export_dir': str(ex)}, ensure_ascii=False, indent=1), encoding='utf-8')
    (d / 'film' / 'film.json').write_text(json.dumps({'thema': 'nacht', 'ton': None, 'untertitel': True, 'szenen': [
        {'text': 'Der erste Satz deines Films.', 'kopf': 'Deine *Überschrift*', 'baustein': 'aussage', 'props': {'zeile1': 'Erste Zeile', 'zeile2': 'zweite Zeile.'}},
        {'text': 'Hier kommt eine Zahl.', 'kopf': 'So viel *mehr*', 'baustein': 'zaehler', 'props': {'titel': 'Beispielwert', 'wert': 70, 'einheit': '%', 'unter': 'nur ein Platzhalter'}}]}, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'Angelegt: reels/{rid}/film/film.json (Bilder und Clips nach reels/{rid}/film/material/, Sprecherton nach reels/{rid}/film/).\nReel-ID: {rid}')


def cmd_zeiten():
    d, f, spec = lage(arg('--reel')); sz, gesamt, ut = zeiten(f, spec)
    for i, s in enumerate(sz):
        was = s.get('baustein') or ('Bild ' + s['bild'] if s.get('bild') else 'Clip ' + s['clip'] if s.get('clip') else 'Einschub: ' + s['einschub']['art'] if s.get('einschub') else 'Welt: ' + str(s.get('blick') or 'gleiche Einstellung'))
        if ist_gemischt(spec): was = f"[{NAMEN[spec['szenen'][i]['_stil']]}] " + was
        print(f"{i + 1:>2}  {s['von']:6.2f} bis {s['bis']:6.2f} s  {was:22}  {str(s.get('text') or '(ohne Text)')[:60]}")
    print(f"Gesamt {gesamt:.1f} s, {'aus dem Ton ' + spec['ton'] if spec.get('ton') else 'geschätzt, weil kein Ton eingetragen ist'}.")


def cmd_standbild():
    d, f, spec = lage(arg('--reel')); ts = [a for i, a in enumerate(sys.argv[2:], 2) if re.fullmatch(r'\d+(\.\d+)?', a) and sys.argv[i - 1] not in ('--reel', '--dpr')]   # eine Reel-ID aus Ziffern ist keine Sekunde
    if not ts: raise SystemExit('Mindestens eine Sekunde angeben.')
    if not ist_gemischt(spec): buehnen(f, spec)
    standbilder(f, spec, ts)
    for t in ts: print((f / 'stills' / f'{t}.png').relative_to(ROOT))
    import bogen
    b = bogen.bauen([f / 'stills' / f'{t}.png' for t in ts], f / 'stills' / 'kontaktbogen.png')   # die Einzelbilder sind 1080 x 1920: der Bogen spart dem Assistenten den Großteil des Kontexts
    if b: print(f"KONTAKTBOGEN {b.relative_to(ROOT)}  (zuerst ansehen; zeilenweise von links oben: {', '.join(t + ' s' for t in ts)})")


def cmd_zeit():
    """Sagt vor dem Render, wie lange er dauert. Im Stil „welt“ gemessen an drei Bildern, sonst aus der bekannten Rate der Bühne."""
    d, f, spec = lage(arg('--reel'))
    if ist_gemischt(spec):   # je Abschnitt schätzen und zusammenzählen
        summe = 0.0; bps = fps_von(spec)
        for a in abschnitte(f, spec):
            sub = a['spec']; _, g, n, _ = buehnen(f, sub)
            if a['stil'] == 'welt': je, mi = welt_zeit(f, sub, max(1, n))
            else: zw = unschaerfe_von(sub); mi = n * .45 * (zw * 1.15 if zw else 1) / 4 / 60
            summe += mi; print(f"     {NAMEN[a['stil']]:24} Szene {a['nr'][0] + 1}" + (f" bis {a['nr'][-1] + 1}" if len(a['nr']) > 1 else '') + f": {g:.1f} s Film, rund {max(1, round(mi))} Minute(n)")
        print(f"ZEIT rund {max(1, round(summe + .5))} Minute(n) für {zeiten(f, spec)[1]:.0f} s gemischten Film bei {bps} Bildern pro Sekunde (dazu kurz das Verbinden der Abschnitte)"); return
    sz, gesamt, n, _ = buehnen(f, spec)
    if ist_welt(spec) and spec.get('qualitaet') == 'blender':
        bl, grund = blender_bereit()
        if not bl: print(f'HINWEIS Qualität Blender geht hier nicht: {grund}'); spec = {**spec, 'qualitaet': 'fein'}; sz, gesamt, n, _ = buehnen(f, spec)
        else: arbeit = f / 'arbeit'; arbeit.mkdir(exist_ok=True); welt_blender(f, spec, n, fps_von(spec), arbeit, bl, nur_zeit=True); return
    if ist_welt(spec):
        je0 = None   # Messung der gewählten Stufe (erste Runde); die anderen Stufen werden daraus hochgerechnet
        for q in [spec.get('qualitaet') or 'normal'] + [x for x in ('entwurf', 'normal', 'fein') if x != (spec.get('qualitaet') or 'normal')]:
            je, mi = welt_zeit(f, {**spec, 'qualitaet': q}, n) if q == (spec.get('qualitaet') or 'normal') else (None, None)
            if je is None:   # andere Stufen aus der Zahl der Proben hochgerechnet (Grundlast je Bild rund 0,2 s)
                p0 = W_QUAL[spec.get('qualitaet') or 'normal']; je = .22 + (je0 - .22) * W_QUAL[q] / p0; mi = welt_dauer(n, je, q == 'fein') / 60
            else: je0 = je
            print(f"{'ZEIT' if q == (spec.get('qualitaet') or 'normal') else '    '} Qualität {q:8} ({W_QUAL[q]} Proben je Bild): {je:.2f} s je Bild, rund {max(1, round(mi))} Minute(n) für {gesamt:.0f} s Film ({n} Bilder)")
    else:
        zw = unschaerfe_von(spec); je = .45 * (zw * 1.15 if zw else 1); print(f'ZEIT rund {max(1, round(n * je / 4 / 60 + .3))} Minute(n) für {gesamt:.0f} s Film ({n} Bilder' + (f', Bewegungsunschärfe mit {zw} Zwischenbildern' if zw else '') + ')')


def cmd_storyboard():
    """Ein Bild je Szene aus ihrer Mitte, alle auf einem Bogen, dazu die Sätze in Reihenfolge. Braucht keinen Sprecherton und kostet kein
    Guthaben: die Stelle, an der der Nutzer umentscheidet, bevor Stimme und Clips bezahlt werden (docs/20, Station 5)."""
    d, f, spec = lage(arg('--reel'))
    if not ist_gemischt(spec): buehnen(f, spec)
    sz, gesamt, ut = zeiten(f, spec)
    if not sz: raise SystemExit('Der Film hat noch keine Szenen (film/film.json).')
    def welt_bild(i): return ist_welt(spec) or (ist_gemischt(spec) and spec['szenen'][i]['_stil'] == 'welt')
    ts = [f"{(s['von'] + s['bis']) / 2 if not welt_bild(i) else s['von'] + (s['bis'] - s['von']) * .8:.2f}" for i, s in enumerate(sz)]
    import bogen
    standbilder(f, spec, ts, 'Das Storyboard')
    ziel = f / 'storyboard'; shutil.rmtree(ziel, ignore_errors=True); ziel.mkdir()
    (ziel / 'stile.json').write_text(json.dumps([s.get('_stil') or grundstil(spec) for s in spec['szenen']]), encoding='utf-8')   # Stil je Szene für die Kacheln im Workspace
    for i, s in enumerate(sz):
        was = s.get('baustein') or ('Bild ' + s['bild'] if s.get('bild') else 'Clip ' + s['clip'] + ' (im Storyboard leere Fläche)' if s.get('clip') else 'Einschub: ' + s['einschub']['art'] if s.get('einschub') else 'Welt: ' + str(s.get('blick') or 'gleiche Einstellung'))
        if ist_gemischt(spec): was = f"[{NAMEN[spec['szenen'][i]['_stil']]}] " + was
        print(f"{i + 1:>2}  {was:24}  {str(s.get('text') or '(ohne Text)')[:90]}")
    ff = shutil.which('ffmpeg') or str(ROOT / 'tools' / 'bin' / 'ffmpeg')   # dazu ein kleines Bild je Szene für die Storyboard-Ansicht im Workspace (anklicken, Notiz, ändern)
    for i, t in enumerate(ts):
        try: subprocess.run([ff, '-v', 'error', '-y', '-i', str(f / 'stills' / f'{t}.png'), '-vf', 'scale=360:-2', '-q:v', '4', str(ziel / f'szene-{i + 1:02d}.jpg')], timeout=60)
        except Exception: pass
    for n in range(0, len(ts), 9):   # neun Szenen je Bogen, damit jedes Bild lesbar bleibt
        teil = ts[n:n + 9]; z = ziel / (f'storyboard-{n // 9 + 1}.png' if len(ts) > 9 else 'storyboard.png')
        if len(teil) == 1: shutil.copy2(f / 'stills' / f'{teil[0]}.png', z)
        elif not bogen.bauen([f / 'stills' / f'{t}.png' for t in teil], z, spalten=3): raise SystemExit('Das Storyboard ließ sich nicht zusammensetzen (ffmpeg).')
        print(f'STORYBOARD {z.relative_to(ROOT)}  (Szenen {n + 1} bis {n + len(teil)}, zeilenweise von links oben)')
    if any(welt_bild(i) for i in range(len(sz))):   # Geometrie der Welt-Szenen prüfen: was das Bild leicht verschweigt
        funde = welt_geometrie(f, spec); (ziel / 'pruefung.json').write_text(json.dumps(funde, ensure_ascii=False, indent=1), encoding='utf-8'); geometrie_melden(funde)
    print(f"Gesamt {gesamt:.1f} s, {'aus dem Ton' if spec.get('ton') else 'Längen geschätzt, noch ohne Sprecherton'}. Zeig dem Nutzer das Storyboard (im Workspace steht es groß in der Mitte) und warte auf sein Okay, bevor du renderst; nur bei „mach einfach durch“ gleich weiter.")


def cmd_fertig():
    import grafik, plattform
    t0 = time.time(); d, f, spec = lage(arg('--reel')); cfg = jload(d / 'reel.json') or {}; dpr = '2' if '--4k' in sys.argv else '1'
    sz, gesamt, n, hat_ueber = buehnen(f, spec) if not ist_gemischt(spec) else (*zeiten(f, spec)[:2], 0, False); FPS = fps_von(spec); zw = unschaerfe_von(spec); blur = ['--zwischenbilder', str(zw)] if zw else []; arbeit = f / 'arbeit'; shutil.rmtree(arbeit, ignore_errors=True); arbeit.mkdir()
    if (ist_welt(spec) or (ist_gemischt(spec) and any(s.get('_stil') == 'welt' for s in spec['szenen']))) and '--ohne-pruefung' not in sys.argv: geometrie_melden(welt_geometrie(f, spec))   # Befunde vor dem Render nennen, nicht sperren
    bl = None
    if ist_welt(spec) and spec.get('qualitaet') == 'blender':   # Abgabe-Fassung in Blender, wenn es da ist. Sonst klare Meldung und der normale Weg in „fein“
        bl, grund = blender_bereit()
        if not bl: print(f'HINWEIS Qualität Blender geht hier nicht: {grund} Der Film wird stattdessen in Qualität fein gerechnet.', flush=True); spec = {**spec, 'qualitaet': 'fein'}; sz, gesamt, n, hat_ueber = buehnen(f, spec)
    if bl:
        basis = welt_blender(f, spec, n, FPS, arbeit, bl, nur_zeit='--nur-zeit' in sys.argv)
        if basis is None: return
    elif ist_gemischt(spec):
        basis = gemischt_rendern(f, spec, arbeit, dpr, int(arg('--workers', '4')))
    else:
        basis = basis_rendern(f, spec, gesamt, n, arbeit, dpr, int(arg('--workers', '4')))
    k = int(arg('--workers', '4'))
    clips = [(i, s) for i, s in enumerate(sz) if s.get('clip')]
    if ist_gemischt(spec): hat_ueber = any((arbeit / f'ueber{i:02d}').exists() for i, _ in clips)   # hat jeder Abschnitt selbst gerendert, Bildnummern auf der ganzen Zeitachse
    elif hat_ueber:
        print('==> Überschriften und Untertitel über den Clips', flush=True)
        def ueb(c):
            i, s = c; a, b = int(round(s['von'] * FPS)), int(round(s['bis'] * FPS))
            lauf([grafik.node(), str(MOTION / 'render.mjs'), str(f / 'buehne-ueber.html'), 'frames', str(arbeit / f'ueber{i:02d}'), '--w', '1080', '--h', '1920', '--dpr', dpr, '--from', str(a), '--to', str(b), *blur], 'Die Schicht über dem Clip')
        with ThreadPoolExecutor(max_workers=k) as ex: list(ex.map(ueb, clips))
    print('==> Zusammensetzen' + (f' mit {len(clips)} Clip(s)' if clips else '') + (', Ton' if spec.get('ton') else ''), flush=True)
    W, H = 1080 * int(dpr), 1920 * int(dpr); ein = ['-i', str(basis)]; fl = []; letzt = '0:v'; nr = 1
    for i, s in clips:
        a, b = s['von'], s['bis']; ein += ['-ss', str(float(s.get('ab') or 0)), '-t', f'{b - a + .2:.3f}', '-i', str(f / s['clip'])]
        fl.append(f"[{nr}:v]fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,format=yuv420p,tpad=stop_mode=clone:stop_duration=30,setpts=PTS-STARTPTS+{a:.3f}/TB[c{i}]")
        fl.append(f"[{letzt}][c{i}]overlay=enable='between(t,{a:.3f},{b:.3f})':eof_action=pass[v{nr}]"); letzt = f'v{nr}'; nr += 1
        if hat_ueber and (arbeit / f'ueber{i:02d}').exists():
            a0 = int(round(a * FPS)); ein += ['-framerate', str(FPS), '-start_number', str(a0), '-i', str(arbeit / f'ueber{i:02d}' / 'f-%04d.png')]
            fl.append(f"[{nr}:v]setpts=PTS-STARTPTS+{a0 / FPS:.3f}/TB[u{i}]"); fl.append(f"[{letzt}][u{i}]overlay=enable='between(t,{a:.3f},{b:.3f})':eof_action=pass[v{nr}]"); letzt = f'v{nr}'; nr += 1
    ton = []
    if spec.get('ton'):
        ein += ['-i', str(f / spec['ton'])]; a_in = f'{nr}:a'; nr += 1
        if spec.get('musik') and (f / spec['musik']).exists():
            ein += ['-stream_loop', '-1', '-i', str(f / spec['musik'])]
            fl.append(f"[{a_in}]loudnorm=I=-12:TP=-1.5:LRA=11[sp];[{nr}:a]volume={float(spec.get('musik_pegel', 0.12))},afade=t=in:d=1[mu];[sp][mu]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.89[a]"); nr += 1
        else: fl.append(f"[{a_in}]loudnorm=I=-12:TP=-1.5:LRA=11[a]")
        ton = ['-map', '[a]', '-c:a', 'aac', '-b:a', '256k', '-ar', '48000']
    elif spec.get('musik') and (f / spec['musik']).exists():
        ein += ['-stream_loop', '-1', '-i', str(f / spec['musik'])]; fl.append(f"[{nr}:a]loudnorm=I=-14:TP=-1.5:LRA=11[a]"); ton = ['-map', '[a]', '-c:a', 'aac', '-b:a', '256k', '-ar', '48000']; nr += 1
    vs = sorted([v.name for v in (d / 'versions').iterdir() if v.is_dir()], key=lambda v: (len(v), v)) if (d / 'versions').exists() else []
    V = f'V{len(vs) + 1}'; titel = cfg.get('title') or d.name; name = f'{dateiname(titel)} {V}.mp4'; ziel = d / 'preview' / name; ziel.parent.mkdir(exist_ok=True)
    env = ff(); enc = plattform.encoder('hevc', 28 if dpr == '2' else 12, shutil.which('ffmpeg', path=env['PATH']) or 'ffmpeg')
    cmd = ['ffmpeg', '-v', 'error', '-y', *ein]
    if fl: cmd += ['-filter_complex', ';'.join(fl)]
    cmd += ['-map', f'[{letzt}]' if letzt != '0:v' else '0:v', *ton, *enc, '-pix_fmt', 'yuv420p', '-t', f'{gesamt:.3f}', '-movflags', '+faststart', str(ziel)]
    r = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if r.returncode or not ziel.exists(): raise SystemExit('Das Zusammensetzen ist fehlgeschlagen:\n' + r.stderr[-900:])
    ed = d / 'versions' / V / 'edit'; ed.mkdir(parents=True); (ed / 'exports.json').write_text(json.dumps([{'file': name, 'art': 'film'}], ensure_ascii=False)); shutil.copy2(f / 'film.json', ed / 'film.json')
    (d / 'versions' / 'CURRENT').write_text(V); shutil.rmtree(arbeit, ignore_errors=True)
    ex = Path(cfg.get('export_dir') or ROOT / 'Videos' / dateiname(titel) / 'Export'); ex.mkdir(parents=True, exist_ok=True); plattform.ablegen(ziel, ex / name)
    p = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_name,width,height:format=duration', '-of', 'json', str(ziel)], capture_output=True, text=True, env=env)
    info = json.loads(p.stdout or '{}'); st = info.get('streams', []); v = next((x for x in st if x.get('width')), {})
    print(f"FERTIG {ex / name}\n{V}: {float(info.get('format', {}).get('duration', 0)):.1f} s, {v.get('width')}x{v.get('height')} {v.get('codec_name')}, Ton: {'ja' if any(x.get('codec_name') == 'aac' for x in st) else 'nein'}, {time.time() - t0:.0f} s Rechenzeit")
    if not spec.get('ton'): print('Hinweis: Kein Sprecherton eingetragen, die Längen sind geschätzt. Mit Ton sitzen die Szenen auf dem gesprochenen Wort.')


if __name__ == '__main__':
    import lizenz; lizenz.pruefen()
    {'neu': cmd_neu, 'zeit': cmd_zeit, 'zeiten': cmd_zeiten, 'standbild': cmd_standbild, 'storyboard': cmd_storyboard, 'pruefen': cmd_pruefen, 'fertig': cmd_fertig}.get((sys.argv[1:] or [''])[0], lambda: sys.exit(__doc__))()
