"""Notizen des Nutzers am Bild (24.11.2026): Er hält im Player an und schreibt an diese Stelle, was ihn stört. Die Notizen liegen in
reels/<id>/notizen.jsonl. Der Assistent arbeitet sie ab und vermerkt je Notiz in einem Satz, was er geändert hat.

  zsh pipeline/run ../engine/notiz.py liste --reel <id>                       offene Notizen mit Nummer, Version und Sekunde
  zsh pipeline/run ../engine/notiz.py erledigt --reel <id> <Nr> "<was geändert>"   Notiz abschließen, mit Antwort für den Nutzer

Regel für den Assistenten: jede Notiz überall beheben, wo derselbe Fehler vorkommt, nicht nur an der markierten Stelle. Alle offenen
Notizen in einer neuen Version zusammen beheben, dann jede einzeln als erledigt vermerken.
"""
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def datei(reel, root=ROOT): return Path(root) / 'reels' / reel / 'notizen.jsonl'


def lesen(reel, root=ROOT):
    p = datei(reel, root); out = []
    for l in p.read_text().splitlines() if p.exists() else []:
        try: out.append(json.loads(l))
        except ValueError: pass
    return out


def _schreiben(reel, alle, root=ROOT): datei(reel, root).write_text(''.join(json.dumps(n, ensure_ascii=False) + '\n' for n in alle))


def neu(reel, t, text, version='', root=ROOT, szene=None):
    """Neue Notiz ablegen (ruft der Workspace auf). Zugleich ein Signal fürs Lernen mit Quelle „notiz“: Eine Regel wird daraus erst, wenn sich
    dieselbe Art Notiz wiederholt oder der Nutzer „immer“ sagt, nie aus einer einzelnen Notiz."""
    text = ' '.join(str(text or '').split())[:500]
    if not text: raise ValueError('Die Notiz ist leer.')
    alle = lesen(reel, root); n = {'nr': max([x.get('nr', 0) for x in alle], default=0) + 1, 'zeit': time.strftime('%Y-%m-%d %H:%M'), 'version': str(version or ''), 't': round(float(t or 0), 2), 'text': text, 'offen': True}
    if szene: n['szene'] = int(szene)   # Notiz an einer Szene im Storyboard (Film ohne Kamera)
    _schreiben(reel, alle + [n], root)
    try:
        import lernen; p = lernen.ordner(lernen.stil_von(reel, root), root) / 'signale.jsonl'; p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('a') as f: f.write(json.dumps({'zeit': n['zeit'], 'video': reel, 'version': n['version'], 'quelle': 'notiz', 'griff': 'notiz', 'text': text, 't': n['t']}, ensure_ascii=False) + '\n')
    except Exception: pass
    return n


def erledigt(reel, nr, antwort, root=ROOT):
    alle = lesen(reel, root); n = next((x for x in alle if x.get('nr') == int(nr)), None)
    if not n: raise SystemExit(f'Notiz {nr} gibt es bei diesem Video nicht. `notiz.py liste --reel {reel}` zeigt die Nummern.')
    n.update(offen=False, antwort=' '.join(str(antwort or '').split())[:400], erledigt_am=time.strftime('%Y-%m-%d %H:%M')); _schreiben(reel, alle, root); return n


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent)); a = sys.argv[1:]; reel = a[a.index('--reel') + 1] if '--reel' in a and len(a) > a.index('--reel') + 1 else None
    if not reel or not (ROOT / 'reels' / reel / 'reel.json').exists(): sys.exit(__doc__)
    rest = [x for i, x in enumerate(a) if x != '--reel' and (i == 0 or a[i - 1] != '--reel')]
    if rest[:1] == ['liste']:
        offen = [n for n in lesen(reel) if n.get('offen')]
        if not offen: print('Keine offenen Notizen.')
        for n in offen: print(f"Notiz {n['nr']}  {n.get('version') or '?':>4}  bei {n['t']:6.2f} s  {n['text']}")
        if offen: print('Jede Notiz überall beheben, wo derselbe Fehler vorkommt. Danach je Notiz: notiz.py erledigt --reel ' + reel + ' <Nr> "<was du geändert hast>"')
    elif rest[:1] == ['erledigt'] and len(rest) >= 3: n = erledigt(reel, rest[1], rest[2]); print(f"ERLEDIGT Notiz {n['nr']}: {n['antwort']}")
    else: sys.exit(__doc__)
