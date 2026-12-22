"""Animations-Library im Workspace (20.11.2026): eigene Themen und das Standard-Thema des Nutzers.
Die Bausteine selbst liegen in motion/library/bausteine.js und laufen in der Oberfläche live. Hier wird nur gespeichert:
  eigene/animationen/themen.json        {name: {name, basis, bg, glow, karte, karte_deckung, rand, text, text2, akzent, gut, schlecht, warn, schrift, radius, glas}}
  eigene/animationen/einstellung.json   {"thema": "<name>"}   Standard für neue Grafiken (engine/grafik.py nimmt ihn, wenn die spec kein Thema nennt)
"""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; ORT = ROOT / 'eigene' / 'animationen'
FARBEN = ('bg', 'glow', 'karte', 'rand', 'text', 'text2', 'akzent', 'gut', 'schlecht', 'warn'); SCHRIFTEN = ('Inter', 'Montserrat'); EINGEBAUT = ('glas-blau', 'nacht', 'hell', 'kontrast')


def _l(n, d):
    try: x = json.loads((ORT / n).read_text()); return x if isinstance(x, dict) else d
    except Exception: return d


BAUSTEINE = ORT / 'bausteine'; LIB = ROOT / 'motion' / 'library' / 'bausteine.js'
KOPF = """// Eigener Baustein „{name}“ für die Animations-Library. Regeln und Aufbau: docs/15-ANIMATIONS-LIBRARY.md (Abschnitt „Eigene Bausteine“).
// html(p, T) baut den Inhalt einer Karte von 864 x 628 (p = Werte der Felder, T = Thema mit Farben und Schrift).
// zeig(el, t, p, T) stellt den Zustand zur Zeit t (Sekunden seit Beginn der Szene). Keine Zufallswerte, keine laufenden CSS-Animationen.
(() => {{ const {{ esc, a, kl, aus, weich, teil, zahl, liste, rgb }} = ESLib.h;
{code}
}})();
"""


def eigene_bausteine():
    """Eigene Bausteine des Nutzers: eine Datei je Baustein, das Verzeichnis ergibt sich aus dem Ordner."""
    return [{'key': f.stem, 'datei': f.name, 'v': int(f.stat().st_mtime)} for f in sorted(BAUSTEINE.glob('*.js')) if re.fullmatch(r'[a-z0-9_]{2,24}', f.stem)] if BAUSTEINE.is_dir() else []


def original(key):
    """Quelltext eines mitgelieferten Bausteins aus der Library, als Ausgangspunkt für eine eigene Fassung."""
    zeilen = LIB.read_text().splitlines(); a = next((i for i, z in enumerate(zeilen) if z.startswith(f'  B.{key} = {{')), None)
    if a is None: return None
    b = next(i for i in range(a + 1, len(zeilen)) if zeilen[i].startswith('  B.') or zeilen[i].startswith('  //') or zeilen[i].startswith('  const '))
    code = '\n'.join(z[2:] if z.startswith('  ') else z for z in zeilen[a:b]).rstrip(); name = re.search(r"name: '([^']+)'", code)
    code = re.sub(rf'^B\.{key} = \{{', f"ESLib.neu('{key}', {{", code, count=1); code = re.sub(r'\};\s*$', '});', code)
    return KOPF.format(name=name.group(1) if name else key, code=code)


def anpassen(key):
    """Mitgelieferten Baustein als eigene Fassung ablegen (gleicher Schlüssel: sie ersetzt das Original, bis man sie löscht)."""
    key = str(key)
    if not re.fullmatch(r'[a-z0-9_]{2,24}', key): raise ValueError('Unbekannter Baustein.')
    ziel = BAUSTEINE / f'{key}.js'
    if not ziel.exists():
        src = original(key)
        if not src: raise ValueError('Diesen Baustein gibt es nicht.')
        BAUSTEINE.mkdir(parents=True, exist_ok=True); ziel.write_text(src)
    return str(ziel.relative_to(ROOT))


def baustein_weg(key):
    key = str(key); p = BAUSTEINE / f'{key}.js'
    if not re.fullmatch(r'[a-z0-9_]{2,24}', key) or not p.exists(): raise ValueError('Diesen eigenen Baustein gibt es nicht.')   # Audit K7: vorher „ok“
    p.unlink()



def baustein_name(key, name):
    """Eigenen Baustein umbenennen (Galerie „Meine“): ändert nur die Zeile name: '…' in der Datei, der Schlüssel bleibt."""
    key = str(key); name = ' '.join(str(name or '').split())[:40].replace('\\', '').replace("'", '’')
    p = BAUSTEINE / f'{key}.js'
    if not re.fullmatch(r'[a-z0-9_]{2,24}', key) or not p.exists() or not name: raise ValueError('Das geht so nicht.')
    s = p.read_text(encoding='utf-8'); neu, n = re.subn(r"name:\s*(['\"`]).*?\1", "name: '" + name + "'", s, count=1)
    if not n: raise ValueError('In dieser Datei steht kein Name.')
    p.write_text(neu, encoding='utf-8')


LOTTIE = ORT / 'lottie'


def lottie_schluessel(name):
    return 'l_' + (re.sub(r'[^a-z0-9]+', '_', Path(name).stem.lower()).strip('_')[:22] or 'animation')


def lottie_liste():
    """Fremde Animationen des Nutzers (Lottie-JSON) mit Herkunft: eigene/animationen/lottie/<name>.json und <name>.herkunft.json."""
    out = []
    for f in sorted(LOTTIE.glob('*.json')) if LOTTIE.is_dir() else []:
        if f.name.endswith('.herkunft.json'): continue
        try: m = json.loads(f.with_suffix('').with_suffix('.herkunft.json').read_text()) if f.with_suffix('').with_suffix('.herkunft.json').exists() else {}
        except Exception: m = {}
        out.append({'key': lottie_schluessel(f.name), 'datei': f.name, 'name': m.get('name') or f.stem, 'quelle': m.get('quelle', ''), 'lizenz': m.get('lizenz', ''), 'v': int(f.stat().st_mtime)})
    return out


def lottie_aufnehmen(name, roh, quelle='', lizenz=''):
    """Hochgeladene Datei prüfen und ablegen. Annahme: Lottie-JSON oder dotLottie (.lottie, ein Zip mit animations/*.json). Liefert den Eintrag."""
    import io, time, zipfile
    stamm = re.sub(r'[^A-Za-z0-9äöüÄÖÜß _-]+', '', Path(name).stem).strip()[:40] or 'animation'
    if Path(name).suffix.lower() == '.lottie':
        try:
            z = zipfile.ZipFile(io.BytesIO(roh)); kand = sorted(n for n in z.namelist() if n.endswith('.json') and ('animations/' in n or n.startswith('a/')))
            if not kand: raise ValueError('In der .lottie-Datei steckt keine Animation.')
            if z.getinfo(kand[0]).file_size > 12_000_000: raise ValueError('Die Animation ist zu groß.')
            roh = z.read(kand[0])
        except zipfile.BadZipFile: raise ValueError('Die .lottie-Datei lässt sich nicht öffnen.')
    try: d = json.loads(roh)
    except Exception: raise ValueError('Das ist keine Lottie-Datei (kein gültiges JSON).')
    if not isinstance(d, dict) or not isinstance(d.get('layers'), list) or 'fr' not in d or 'op' not in d: raise ValueError('Das ist keine Lottie-Animation (layers, fr, op fehlen).')
    if any(isinstance(a, dict) and a.get('p') and not str(a.get('p', '')).startswith('data:') and a.get('e') != 1 and 'layers' not in a for a in d.get('assets', [])): raise ValueError('Diese Animation braucht Bilddateien von außen. Bitte eine Fassung mit eingebetteten Bildern oder reine Vektor-Animation nehmen.')
    quelle = str(quelle or '').strip()[:300]
    if quelle and not re.match(r'https?://', quelle): quelle = ''
    LOTTIE.mkdir(parents=True, exist_ok=True); ziel = LOTTIE / f'{stamm}.json'
    if ziel.exists(): raise ValueError(f'{ziel.name} gibt es schon.')
    if any(e['key'] == lottie_schluessel(ziel.name) for e in lottie_liste()): raise ValueError('Eine Animation mit sehr ähnlichem Namen gibt es schon.')
    ziel.write_text(json.dumps(d, separators=(',', ':')))
    (LOTTIE / f'{stamm}.herkunft.json').write_text(json.dumps({'name': stamm, 'quelle': quelle, 'lizenz': str(lizenz or '').strip()[:200], 'hinzugefuegt': time.strftime('%Y-%m-%d')}, indent=1, ensure_ascii=False))
    return next(e for e in lottie_liste() if e['datei'] == ziel.name)


def lottie_weg(key):
    for e in lottie_liste():
        if e['key'] == key: (LOTTIE / e['datei']).unlink(missing_ok=True); (LOTTIE / (Path(e['datei']).stem + '.herkunft.json')).unlink(missing_ok=True)


def uebersicht():
    return {'eigene': _l('themen.json', {}), 'standard': _l('einstellung.json', {}).get('thema') or 'glas-blau', 'bausteine': eigene_bausteine(), 'lottie': lottie_liste()}


def sauber(w):
    out = {}
    for k in FARBEN:
        if re.fullmatch(r'#[0-9a-fA-F]{6}', str(w.get(k, ''))): out[k] = w[k].lower()
    if w.get('schrift') in SCHRIFTEN: out['schrift'] = w['schrift']
    if w.get('basis') in EINGEBAUT: out['basis'] = w['basis']
    try: out['radius'] = int(min(80, max(0, float(w.get('radius', 40)))))
    except (TypeError, ValueError): pass
    try: out['karte_deckung'] = round(min(1, max(0.1, float(w.get('karte_deckung', 1)))), 2)
    except (TypeError, ValueError): pass
    out['glas'] = bool(w.get('glas')); return out


def aendern(b):
    if b.get('anpassen'): return {**uebersicht(), 'datei': anpassen(b['anpassen']), 'bausteine': eigene_bausteine()}
    if b.get('baustein_weg'): baustein_weg(b['baustein_weg']); return uebersicht()
    if b.get('baustein_name'): baustein_name(b['baustein_name'].get('key'), b['baustein_name'].get('name')); return uebersicht()
    if b.get('lottie_weg'): lottie_weg(str(b['lottie_weg'])); return uebersicht()
    th = _l('themen.json', {}); ein = _l('einstellung.json', {}); ORT.mkdir(parents=True, exist_ok=True)
    if b.get('speichern'):
        name = re.sub(r'[^a-z0-9äöüß-]+', '-', str(b['speichern'].get('name', '')).lower()).strip('-')[:30]
        if not name or name in EINGEBAUT: raise ValueError('Gib dem Thema einen eigenen Namen.')
        th[name] = {'name': str(b['speichern'].get('name')).strip()[:30], **sauber(b['speichern'].get('werte') or {})}
    if b.get('loeschen') in th:
        th.pop(b['loeschen'])
        if ein.get('thema') == b['loeschen']: ein.pop('thema')
    if b.get('standard') is not None:
        if b['standard'] not in th and b['standard'] not in EINGEBAUT: raise ValueError('Dieses Thema gibt es nicht.')
        ein['thema'] = b['standard']
    (ORT / 'themen.json').write_text(json.dumps(th, indent=1, ensure_ascii=False)); (ORT / 'einstellung.json').write_text(json.dumps(ein, indent=1, ensure_ascii=False))
    return uebersicht()
