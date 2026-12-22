"""Stand eines Videos auf einer Seite (23.11.2026): damit ein Assistent ohne den alten Verlauf weiterarbeiten kann.
Gebraucht wird das, wenn eine Unterhaltung frisch beginnt: nach einer Freigabe, wenn sie zu lang geworden ist, oder wenn der Nutzer
den Assistenten wechselt. Der Workspace stellt den Text dann der ersten Nachricht voran (workspace/server.py).

  zsh pipeline/run ../engine/stand.py --reel <id>     Stand ausgeben und nach reels/<id>/STAND.md schreiben

  text(reel)        der Stand als Text, höchstens rund 30 Zeilen
  schreiben(reel)   dasselbe nach reels/<id>/STAND.md, gibt den Text zurück
  freigabe_seit(reel, zeit)   True, wenn seit diesem Zeitpunkt eine Version freigegeben wurde
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(Path(__file__).resolve().parent))


def jload(p, default=None):
    try: return json.loads(Path(p).read_text())
    except Exception: return default


def _kurz(t, n): t = ' '.join(str(t or '').split()); return t if len(t) <= n else t[:n - 1].rstrip() + '…'


def _versionen(d):
    return sorted((p.name for p in (d / 'versions').glob('V*') if p.is_dir()), key=lambda v: int(re.sub(r'\D', '', v) or 0)) if (d / 'versions').is_dir() else []


def _hand(note):   # Zeilen unter „Im Workspace geändert:“ aus dem Vermerk einer Version
    return [l[2:].strip() for l in note.split('Im Workspace geändert:')[-1].splitlines() if l.startswith('- ')] if 'Im Workspace geändert:' in note else []


def freigabe_seit(reel, zeit, root=ROOT):
    return any(p.stat().st_mtime > zeit for p in (Path(root) / 'reels' / reel / 'versions').glob('V*/APPROVAL.json'))


def text(reel, root=ROOT):
    root = Path(root); d = root / 'reels' / reel; cfg = jload(d / 'reel.json') or {}; film = (d / 'film' / 'film.json').exists(); vs = _versionen(d)
    cur = (d / 'versions' / 'CURRENT').read_text().strip() if (d / 'versions' / 'CURRENT').exists() else (vs[-1] if vs else '')
    z = [f"Stand des Videos „{cfg.get('title') or reel}“ (reels/{reel})",
         f"- Art: {'Film ohne Kamera (docs/16)' if film else 'Schnitt'}, Format {cfg.get('format') or 'hoch'}" + (' (vom Nutzer ausdrücklich gewählt)' if cfg.get('format_gewaehlt') else '') + (f", Stil „{cfg['stil']}“" if cfg.get('stil') else ', Stil aus dem Stilprofil')]
    if isinstance(cfg.get('ausschnitt'), dict): z.append(f"- Die Clips haben ein anderes Format als das Video: Das Bild ist zugeschnitten, Ausschnitt x {cfg['ausschnitt'].get('x', 0.5)} / y {cfg['ausschnitt'].get('y', 0.5)} (reel.json -> ausschnitt, 0 bis 1, Mitte 0.5). Mit dem Nutzer klären, falls noch nicht geschehen.")
    if cfg.get('anpassung'): z.append('- Nur für dieses Video abweichend: ' + ', '.join(sorted(cfg['anpassung'])) + ' (reel.json -> anpassung)')
    if not vs: z.append('- Noch keine Version. Rohschnitte liegen, falls vorhanden, in reels/' + reel + '/preview/.')
    else:
        z.append(f"- Versionen: {len(vs)}, aktuell {cur}")
        for v in vs[-4:]:
            note = (d / 'versions' / v / 'NOTE.txt').read_text(errors='replace') if (d / 'versions' / v / 'NOTE.txt').exists() else ''; hand = _hand(note)
            frei = sorted((jload(d / 'versions' / v / 'APPROVAL.json') or {}).get('parts') or {}); erste = next((l for l in note.splitlines() if l.strip() and not l.startswith('- ') and 'Im Workspace geändert' not in l), '').split(', ohne DaVinci')[0].split(' Ton-Dateien liegen')[0]
            z.append(f"  - {v}: " + ('; '.join(x for x in [_kurz(erste, 110), (f"vom Nutzer in der Zeitleiste geändert: {_kurz('; '.join(hand), 200)}" if hand else ''), ('freigegeben: ' + ', '.join(frei) if frei else '')] if x) or 'ohne Vermerk'))
    vids = sorted((d / 'preview').glob('*.mp4'), key=lambda p: p.stat().st_mtime) if (d / 'preview').is_dir() else []
    if vids: z.append(f"- Neuester Export: {vids[-1].name}" + (f" (auch in {Path(cfg['export_dir']).name}/ beim Nutzer)" if cfg.get('export_dir') else ''))
    verlauf = jload(root / 'workspace' / 'data' / 'verlauf' / f'{reel}.json') or []
    du = [e.get('t', '') for e in verlauf if e.get('r') == 'du' and str(e.get('t', '')).strip()]; du = [t for i, t in enumerate(du) if i == 0 or t != du[i - 1]]; cl = [e.get('t', '') for e in verlauf if e.get('r') == 'cl' and str(e.get('t', '')).strip()]
    if du:
        z.append('- Was der Nutzer bisher wollte (älteste zuerst):')
        z += [f'  {i}. {_kurz(t, 170)}' for i, t in enumerate(du[-6:], 1)]
    if cl: z.append('- Zuletzt hat der Assistent gesagt: ' + _kurz(re.sub(r'\]\(<[^>]*>\)|\]\([^)]*\)', ']', cl[-1]), 360))
    try:
        import notiz
        offen = [n for n in notiz.lesen(reel, root) if n.get('offen')]
        if offen: z.append(f"- Offene Notizen des Nutzers am Bild: {len(offen)}. `notiz.py liste --reel {reel}` zeigt sie, jede überall beheben, wo sie zutrifft")
    except Exception: pass
    try:   # was für dieses Profil gelernt ist und ob ein Vorschlag wartet (engine/lernen.py)
        import lernen
        st = lernen.stand(cfg.get('stil') or None, root, pflegen=False); gel = lernen.ordner(cfg.get('stil') or None, root) / 'GELERNT.md'
        if st['aktiv']: z.append(f"- Gelernt für dieses Profil: {len(st['aktiv'])} Regeln, lies {gel.relative_to(root)} vor dem Schnittplan")
        if st['vorschlaege']: z.append(f"- Ein Lern-Vorschlag wartet: nach dem nächsten Ergebnis `lernen.py stand --reel {reel}` aufrufen und den Nutzer in einem Satz fragen")
    except Exception: pass
    z.append('- Vor einer Korrektur: aktuellen EDIT-PLAN.json, takes.json und reel.json -> anpassung lesen (der Nutzer kann dort selbst geändert haben). Schritte und Veraltetes zeigt status.py.' if not film
             else '- Vor einer Änderung: film/film.json lesen (der Nutzer kann Szenen im Workspace selbst geändert haben).')
    return '\n'.join(z)


def schreiben(reel, root=ROOT):
    t = text(reel, root); d = Path(root) / 'reels' / reel
    if d.is_dir(): (d / 'STAND.md').write_text(t + '\n')
    return t


if __name__ == '__main__':
    reel = sys.argv[sys.argv.index('--reel') + 1] if '--reel' in sys.argv and len(sys.argv) > sys.argv.index('--reel') + 1 else None
    if not reel or not (ROOT / 'reels' / reel / 'reel.json').exists(): sys.exit('Aufruf: stand.py --reel <id>   (die Kennung ist der Ordnername unter reels/)')
    print(schreiben(reel))
