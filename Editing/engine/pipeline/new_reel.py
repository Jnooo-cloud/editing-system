"""Neues Reel aus einem Ordner des Nutzers anlegen.

Der Nutzer legt pro Video einen Ordner in `Videos/` an und zieht seine Clips hinein:
  Videos/Mein Video/            Kamera-Clips (auch in Unterordnern)
  Videos/Mein Video/Belege/     optional: Screenshots, Bilder, B-Roll zum Einblenden
  Videos/Mein Video/Export/     legt das System an: Rohschnitt-Ansicht und fertige Exporte
Die Arbeitsdateien liegen in reels/<id>/ (Nutzer muss dort nie rein). Rohmaterial wird nur gelesen.

  zsh pipeline/run new_reel.py "Videos/Mein Video" [--id mein-video] [--title "…"] [--update] [--format hoch|quer]
--update trägt neu dazugekommene Clips in ein bestehendes Reel ein. Gibt die Reel-ID aus.
--format: Der Nutzer will ausdrücklich ein Reel (hoch, 9:16) oder ein YouTube-Video (quer, 16:9), auch wenn die Clips anders sind.
Dieselbe Wahl kann im Ordner stehen (Datei `.autocut-format` mit „hoch“ oder „quer“, legt der Workspace beim Anlegen ab).
Passt sie nicht zu den Clips, wird zugeschnitten statt gestaucht: reel.json -> ausschnitt {"x": 0.5, "y": 0.5} (engine/einpassen.py)."""
import json, re, subprocess, sys, unicodedata
from fractions import Fraction
from pathlib import Path
from common import ROOT, log, probe_size

VIDEO = {'.mp4', '.mov', '.m4v', '.mts', '.mxf', '.avi', '.mkv'}
SKIP = {'belege', 'export', 'assets'}
# Original-Framerate behalten
FPS = {23.976: '24000/1001', 24.0: '24/1', 25.0: '25/1', 29.97: '30000/1001', 30.0: '30/1', 50.0: '50/1', 59.94: '60000/1001', 60.0: '60/1'}


def slug(t):
    t = unicodedata.normalize('NFKD', t.lower().replace('ä', 'ae').replace('ö', 'oe').replace('ü', 'ue').replace('ß', 'ss'))
    return re.sub(r'-+', '-', re.sub(r'[^a-z0-9]+', '-', t.encode('ascii', 'ignore').decode())).strip('-')[:40] or 'reel'


def fps_of(f):
    """Framerate der ersten Videospur. Sony XAVC liefert mit csv-Ausgabe „30000/1001,“ (Datenspur) -> Wert einzeln lesen."""
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=r_frame_rate', '-of', 'default=nw=1:nk=1', str(f)],
                       capture_output=True, text=True)
    raw = (r.stdout.strip().splitlines() or [''])[0].strip().strip(',')
    try:
        if not 10 <= float(Fraction(raw)) <= 240: return None   # Zeitraffer, Zeitlupen-Container, Unsinn im Kopf der Datei: Standard nehmen und Schritt 01 prüfen lassen
        return FPS.get(round(float(Fraction(raw)), 3), raw)
    except (ValueError, ZeroDivisionError):
        return None


def clips_in(src):
    vids = [p for p in sorted(src.rglob('*')) if p.suffix.lower() in VIDEO and not p.name.startswith('.')
            and not any(part.lower() in SKIP for part in p.relative_to(src).parts[:-1])]
    out, seen = [], set()
    for p in vids:
        n = re.sub(r'[^A-Za-z0-9_-]', '_', p.stem)[:40]; k = 2
        while n in seen: n = f'{n[:37]}_{k}'; k += 1   # gleiche Dateinamen in Unterordnern bekommen eindeutige Namen
        seen.add(n); out.append({'name': n, 'file': str(p.relative_to(src))})
    return out


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a or a[0].startswith('--'):
        raise SystemExit(__doc__)
    opt = lambda k: a[a.index(k) + 1] if k in a else None
    src = Path(a[0]).expanduser(); src = src if src.is_absolute() else (ROOT / src)
    if not src.is_dir():
        raise SystemExit(f'Ordner nicht gefunden: {src}')
    title = opt('--title') or src.name; rid = opt('--id') or slug(title)
    d = ROOT / 'reels' / rid; rj = d / 'reel.json'
    if rj.exists() and '--update' not in a:
        old = json.loads(rj.read_text())
        if Path(old.get('media_dir', '')).resolve() != src.resolve():
            raise SystemExit(f'Reel-ID {rid} gibt es schon für einen anderen Ordner. Andere ID mit --id wählen.')
    clips = clips_in(src)
    if not clips:
        raise SystemExit(f'Keine Videoclips in {src} gefunden (mp4/mov/mxf …). Belege gehören nach {src.name}/Belege/.')
    cfg = json.loads(rj.read_text()) if rj.exists() else {k: v for k, v in json.loads((ROOT / 'templates' / 'reel.template.json').read_text()).items() if k != '_info'}
    known = {c['file']: c for c in cfg.get('clips', []) if rj.exists()}
    cfg.update({'title': title, 'media_dir': str(src), 'assets_dir': str(src / 'Belege'), 'export_dir': str(src / 'Export'),
                'clips': [known.get(c['file'], c) for c in clips], 'created_by': 'new_reel.py'})
    if not rj.exists():
        cfg.update({'resolve_project': title, 'script': '', 'vocabulary': []})
    f = fps_of(src / clips[0]['file'])
    if f: cfg['fps'] = f
    else: log('WARNUNG: Framerate nicht lesbar, Standard 29,97 bleibt. Schritt 01 prüft das Material.')
    # Format wie das Material (seit 1.1): Querformat-Clips ergeben ein Querformat-Video, keine 9:16-Kopien. Ein bestehendes Reel behält sein Format.
    if not rj.exists() or cfg.get('format') in (None, 'auto'):
        if not rj.exists() or 'format' in cfg:
            sz = probe_size(src / clips[0]['file']); cfg['format'] = 'quer' if sz and sz[0] > sz[1] else 'hoch'
    # Ausdrückliche Wahl des Nutzers (24.11.2026): als Option oder aus der Datei, die der Workspace beim Anlegen in den Ordner legt.
    wahl = opt('--format') or ((src / '.autocut-format').read_text().strip().lower() if (src / '.autocut-format').exists() else None); abweichend = False
    if wahl is not None and wahl not in ('hoch', 'quer', 'quadrat'): raise SystemExit(f'Format „{wahl}“ gibt es nicht. Möglich: hoch (Reel, 9:16), quer (YouTube, 16:9) oder quadrat (Beitrag, 1:1).')
    if wahl:
        sz = probe_size(src / clips[0]['file']); clips_quer = bool(sz and sz[0] > sz[1]); abweichend = bool(sz) and (sz[0] != sz[1] if wahl == 'quadrat' else clips_quer != (wahl == 'quer'))
        cfg['format'] = wahl; cfg['format_gewaehlt'] = wahl
        if abweichend: cfg.setdefault('ausschnitt', {'x': 0.5, 'y': 0.5})
        else: cfg.pop('ausschnitt', None)
    d.mkdir(parents=True, exist_ok=True); (src / 'Export').mkdir(exist_ok=True)
    rj.write_text(json.dumps(cfg, indent=1, ensure_ascii=False))
    log(f'Reel {rid}: {len(clips)} Clips, {cfg["fps"]} fps, {"Quadrat 1:1" if cfg.get("format") == "quadrat" else "Querformat 16:9" if cfg.get("format") == "quer" else "Hochformat 9:16"}{" (vom Nutzer gewählt)" if wahl else ""}, Belege: {"ja" if (src / "Belege").is_dir() else "keine"}. Weiter mit Schritt 01.')
    if abweichend and wahl == 'quadrat': log('ACHTUNG: Gewünscht ist ein quadratisches Video (1:1), die Clips sind es nicht. Das Bild wird zugeschnitten, oben und unten oder links und rechts fällt etwas weg. Sag das dem Nutzer in einem Satz und klär den Ausschnitt: reel.json -> ausschnitt.x von 0 (links) bis 1 (rechts), ausschnitt.y von 0 (oben) bis 1 (unten), Mitte ist 0.5. Bei Hochformat-Clips sitzt das Gesicht meist im oberen Teil: dann y eher 0.3. Zeig ihm nach dem Rohschnitt ein Standbild.')
    elif abweichend: log(f'ACHTUNG: Die Clips sind im {"Hochformat" if wahl == "quer" else "Querformat"}, gewünscht ist {"Querformat" if wahl == "quer" else "Hochformat"}. Das Bild wird zugeschnitten, es bleibt nur ein Teil sichtbar. Sag das dem Nutzer in einem Satz und klär den Ausschnitt: reel.json -> ausschnitt.x von 0 (links) bis 1 (rechts), ausschnitt.y von 0 (oben) bis 1 (unten), Mitte ist 0.5. Zeig ihm nach dem Rohschnitt ein Standbild.')
    print(rid)
