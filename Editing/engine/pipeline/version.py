"""Versionen eines Reels verwalten. Jede Version hat einen eigenen Ordner reels/<id>/versions/<V>/ mit Schnittplan-/Stil-Stand,
Ton (Rohschnitt, Sounddesign, Final-Mix), Planung und QA. Alte Versionen werden nie überschrieben.

  list                                   Versionen, aktuelle Version, Exporte, Freigaben
  new V2                                 neue Version anlegen und zur aktuellen machen (Korrektur aus einer Version: engine/durchlauf.py korrektur)
  use V1                                 aktuelle Version umstellen
  approve V1 --teil bild|ton|timing|alles [--notiz "..."]
                                         Freigabe des Nutzers (getrennt nach Bild, Ton, Timing). Sind alle drei frei, wird die
                                         Version gesperrt (schreibgeschützt; Skripte verweigern Änderungen).
Aufruf: zsh pipeline/run version.py --reel <id> <befehl> ..."""
import os, stat, time
from common import reel_from_argv, Reel, load, save, log

reel, argv = reel_from_argv()
if not argv:
    raise SystemExit(__doc__)
cmd, rest = argv[0], argv[1:]
VROOT = reel.dir / 'versions'


def opt(name, default=None):
    return rest[rest.index(name) + 1] if name in rest else default


def versions():
    return sorted([d.name for d in VROOT.iterdir() if d.is_dir()], key=lambda v: (len(v), v))


def set_current(v):
    (VROOT / 'CURRENT').write_text(v)


def lock(vdir, on=True):
    paths = [str(vdir)] + [os.path.join(r, f) for r, ds, fs in os.walk(vdir) for f in fs + ds]
    for p in paths:
        m = os.stat(p).st_mode
        os.chmod(p, (m & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH)) if on else (m | stat.S_IWUSR))


if cmd == 'list':
    cur = reel.version
    for v in versions():
        d = VROOT / v; ap = load(d / 'APPROVAL.json') if (d / 'APPROVAL.json').exists() else {}
        tlj = d / 'edit' / 'timeline.json'; tln = load(tlj)['timeline'] if tlj.exists() else '-'
        ex = [e['file'] for e in load(d / 'edit' / 'exports.json')] if (d / 'edit' / 'exports.json').exists() else []
        qa = sorted(d.glob('qa-*.json'), key=lambda p: p.stat().st_mtime); qs = load(qa[-1])['status'] if qa else '-'   # die neueste, nicht die alphabetisch letzte
        log(f"{'*' if v == cur else ' '} {v:4} Timeline: {tln} | Exporte: {ex or '-'} | QA: {qs} | Freigabe: {sorted(ap.get('parts', {})) or '-'}"
            + (' | GESPERRT' if ap.get('locked') else ''))

elif cmd == 'new':
    v = rest[0]
    if (VROOT / v).exists():
        raise SystemExit(f'Version {v} gibt es schon.')
    Reel(reel.id, v)
    log(f'{v}: leer angelegt. Weiter ab 10_prepare_audio.py (bzw. ab 5 bei geänderten Takes), dann engine/durchlauf.py.')
    set_current(v)

elif cmd == 'use':
    if rest[0] not in versions():
        raise SystemExit(f'Version {rest[0]} gibt es nicht: {versions()}')
    set_current(rest[0]); log('aktuelle Version:', rest[0])

elif cmd == 'approve':
    v = rest[0]; parts = opt('--teil', 'alles'); note = opt('--notiz', '')
    if v not in versions(): raise SystemExit(f'Version {v} gibt es nicht: {versions()}')
    d = VROOT / v; ap = load(d / 'APPROVAL.json') if (d / 'APPROVAL.json').exists() else {'parts': {}}
    if ap.get('locked'):
        raise SystemExit(f'{v} ist schon vollständig freigegeben und gesperrt.')
    qa = sorted(d.glob('qa-*.json'), key=lambda p: p.stat().st_mtime); qs = load(qa[-1])['status'] if qa else None
    if qs in (None, 'FAIL'):
        log(f'WARNUNG: technische QA für {v} ist {qs or "nicht gelaufen"}. Freigabe wird trotzdem vermerkt (Entscheidung des Nutzers).')
    for part in (('bild', 'ton', 'timing') if parts == 'alles' else parts.split(',')):
        if part not in ('bild', 'ton', 'timing'): raise SystemExit(f'Unbekannter Teil {part!r}: bild, ton oder timing')
        ap['parts'][part] = {'time': time.strftime('%Y-%m-%d %H:%M'), 'note': note, 'qa_status': qs}
    ap['locked'] = all(k in ap['parts'] for k in ('bild', 'ton', 'timing'))
    lock(d, False); save(d / 'APPROVAL.json', ap)
    if ap['locked']:
        lock(d, True); log(f'{v} vollständig freigegeben und gesperrt.')
    else:
        log(f'{v}: freigegeben {sorted(ap["parts"])}, offen {sorted({"bild", "ton", "timing"} - set(ap["parts"]))}')

else:
    raise SystemExit(__doc__)
