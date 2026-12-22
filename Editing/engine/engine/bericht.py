"""Fehlernotiz in festem Format (23.11.2026): ein Befehl statt einer frei geschriebenen Datei, damit jede Notiz dieselben Angaben hat
und der Hersteller sie ohne Deuten auswerten kann. Die Notiz bleibt auf diesem Gerät in berichte/, es wird nichts verschickt.

  zsh pipeline/run ../engine/bericht.py "<Schritt>" "<Meldung>" ["<was versucht wurde>"] [--reel <id>] [--vorschlag "<Lösung>"]

Legt berichte/<Datum>-<Stichwort>.md an und gibt den Pfad aus.
"""
import platform, re, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def schreiben(schritt, meldung, versucht='', reel='', vorschlag='', root=ROOT):
    root = Path(root); d = root / 'berichte'; d.mkdir(exist_ok=True)
    stich = re.sub(r'[^a-z0-9]+', '-', schritt.lower().replace('ä', 'ae').replace('ö', 'oe').replace('ü', 'ue').replace('ß', 'ss')).strip('-')[:40] or 'notiz'
    p = d / f"{time.strftime('%Y-%m-%d')}-{stich}.md"; i = 2
    while p.exists(): p = d / f"{time.strftime('%Y-%m-%d')}-{stich}-{i}.md"; i += 1
    version = (root / 'VERSION').read_text().strip() if (root / 'VERSION').exists() else '?'
    z = [f'# {schritt}', '', f"- Datum: {time.strftime('%Y-%m-%d %H:%M')}", f'- Version: {version}', f'- System: {platform.system()} {platform.release()} ({platform.machine()})']
    if reel: z.append(f'- Video: {reel}')
    z += ['', '## Meldung', '', '```', meldung.strip()[:3000], '```']
    if versucht: z += ['', '## Versucht', '', versucht.strip()[:2000]]
    if vorschlag: z += ['', '## Vorschlag', '', vorschlag.strip()[:2000]]
    p.write_text('\n'.join(z) + '\n'); return p


if __name__ == '__main__':
    a = sys.argv[1:]; opt = {}
    for k in ('--reel', '--vorschlag'):
        if k in a: i = a.index(k); opt[k[2:]] = a[i + 1] if i + 1 < len(a) else ''; del a[i:i + 2]
    if len(a) < 2: sys.exit(__doc__)
    print('NOTIZ', schreiben(a[0], a[1], a[2] if len(a) > 2 else '', **opt).relative_to(ROOT))
