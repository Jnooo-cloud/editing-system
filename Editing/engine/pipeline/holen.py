"""Material in den Belege-Ordner eines Videos legen (21.11.2026): Clips und Bilder, die ein verbundener Dienst erzeugt hat
(Higgsfield und andere), oder eine Datei, die schon auf dem Mac liegt. Danach steht sie im Workspace unter „Material“ und lässt sich als B-Roll einsetzen.

  zsh pipeline/run holen.py --reel <id> <https-Adresse oder Dateipfad> [--name <dateiname>]

Nimmt nur Bilder und Videos (mp4, mov, m4v, png, jpg, webp; nach Dateityp und nach der Angabe des Servers), höchstens 2 GB, überschreibt nichts.
Stock-Material aus dem Netz erst holen, nachdem der Nutzer die Liste bestätigt hat (Anleitung, Abschnitt Sicherheit).
"""
import re, shutil, urllib.request
from pathlib import Path
from urllib.parse import urlparse, unquote
from common import reel_from_argv, log

ENDUNG = {'.mp4', '.mov', '.m4v', '.png', '.jpg', '.jpeg', '.webp'}   # genau das, was der Workspace unter „Material“ zeigt
TYP = {'video/mp4': '.mp4', 'video/quicktime': '.mov', 'video/x-m4v': '.m4v', 'image/png': '.png', 'image/jpeg': '.jpg', 'image/webp': '.webp'}
GRENZE = 2 * 1024 ** 3


def frei(ordner, name):
    name = re.sub(r'[^\w .()-]', '_', name).strip(' .') or 'material'; p = ordner / name; i = 2
    while p.exists(): p = ordner / f'{Path(name).stem} {i}{Path(name).suffix}'; i += 1
    return p


def main():
    reel, rest = reel_from_argv(); name = None
    if '--name' in rest: i = rest.index('--name'); name = rest[i + 1]; del rest[i:i + 2]
    if len(rest) != 1: raise SystemExit('Aufruf: holen.py --reel <id> <https-Adresse oder Dateipfad> [--name <dateiname>]')
    quelle = rest[0]; ziel = reel.media / 'Belege'; ziel.mkdir(parents=True, exist_ok=True)
    if not re.match(r'https?://', quelle):   # Datei auf dem Mac: kopieren, das Original bleibt
        src = Path(quelle).expanduser()
        if not src.is_file(): raise SystemExit(f'Datei nicht gefunden: {src}')
        if src.suffix.lower() not in ENDUNG: raise SystemExit(f'Kein Bild oder Video, das der Editor einsetzen kann (mp4, mov, m4v, png, jpg, webp): {src.name}')
        p = frei(ziel, name or src.name); shutil.copy2(src, p); log(f'Liegt jetzt in Belege: {p.name} ({p.stat().st_size / 1e6:.1f} MB)'); return
    if not quelle.startswith('https://'): raise SystemExit('Nur https-Adressen.')
    req = urllib.request.Request(quelle, headers={'User-Agent': 'Autocut'})
    with urllib.request.urlopen(req, timeout=60) as r:
        typ = (r.headers.get('Content-Type') or '').split(';')[0].strip().lower(); gross = int(r.headers.get('Content-Length') or 0)
        end = Path(unquote(urlparse(r.geturl()).path)).suffix.lower(); end = end if end in ENDUNG else TYP.get(typ)
        if not end or (typ and not typ.startswith(('video/', 'image/', 'application/octet-stream', 'binary/'))): raise SystemExit(f'Das ist kein Bild oder Video, das der Editor einsetzen kann (Server meldet: {typ or "unbekannt"}).')
        if gross > GRENZE: raise SystemExit(f'Zu groß: {gross / 1e9:.1f} GB (Grenze 2 GB).')
        basis = name or Path(unquote(urlparse(r.geturl()).path)).name or 'material'; basis = basis if Path(basis).suffix.lower() == end else Path(basis).stem + end
        p = frei(ziel, basis); teil = p.with_name(p.name + '.teil'); n = 0
        try:
            with teil.open('wb') as f:
                while True:
                    b = r.read(1 << 20)
                    if not b: break
                    n += len(b)
                    if n > GRENZE: raise SystemExit('Zu groß: mehr als 2 GB. Abgebrochen.')
                    f.write(b)
            teil.replace(p)
        finally: teil.unlink(missing_ok=True)
    log(f'Liegt jetzt in Belege: {p.name} ({n / 1e6:.1f} MB)')


if __name__ == '__main__': main()
