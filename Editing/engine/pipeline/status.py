"""Fortschritt eines Reels: welche Schritte gelaufen sind, welche veraltet sind (Eingabe geändert) und was als Nächstes kommt.
Grundlage ist reels/<id>/state.json (jeder Schritt schreibt Fingerabdrücke seiner Ein- und Ausgaben).
Regel: veraltet -> diesen Schritt und alle folgenden neu ausführen. Unverändert -> fortsetzen, nichts neu rechnen.
Aufruf: zsh pipeline/run status.py --reel <id>"""
from common import reel_from_argv, log

ORDER = ['01_extract_audio', '02_transcribe', '05_build_cutlist', '06_restart_guard', '07_adobe_selects', '08_enhance',
         '10_prepare_audio', '11_build_timeline', '12_build_visuals', '14_prepare_sounddesign', '15_integrate_sound', '16_render']
reel, _ = reel_from_argv()
steps = reel._state()['steps']; stale = reel.stale_steps()
log(f'Reel {reel.id} · aktuelle Version {reel.version}' + (' (gesperrt)' if reel.approval.get('locked') else ''))
from pathlib import Path as _P
OHNE_DAVINCI = bool((reel.edit_json('timeline.json', {}) or {}).get('engine')) or not any(_P(__file__).with_name('11_build_timeline' + e).exists() for e in ('.py', '.pyc'))
if OHNE_DAVINCI:   # Reel ohne DaVinci (engine/durchlauf.py): Schritt 15 entfällt, 11/12/16 erledigt `durchlauf.py fertig`
    ORDER = [s for s in ORDER if s != '15_integrate_sound']; log('  (ohne DaVinci: Schritte 11, 12, 14, 16 und die Abnahme fährt engine/durchlauf.py fertig)')
nxt = None
for s in ORDER:
    key = s if int(s[:2]) < 10 else f'{s}@{reel.version}'
    if key in steps:
        mark = 'VERALTET: ' + stale[key] if key in stale else 'ok'
        log(f"  {s:24} {steps[key]['time']}  {mark}")
        if key in stale and not nxt: nxt = s
    else:
        log(f'  {s:24} -')
        if not nxt: nxt = s
if nxt == '05_build_cutlist' and not (reel.edit / 'takes.json').exists():
    nxt = 'Takes auswählen (03/04) -> edit/takes.json'
if nxt == '12_build_visuals' and not (reel.edit / 'EDIT-PLAN.json').exists():
    nxt = 'Schnittplan schreiben -> edit/EDIT-PLAN.json'
if OHNE_DAVINCI and nxt:   # ohne DaVinci gibt es die Schritte 11, 12, 14, 16 nicht einzeln (Probe-Schnitt 19.11.2026: der Verweis auf Schritt 11 führte ins Leere)
    nxt = {'11_build_timeline': 'Rohschnitt rendern: ../engine/durchlauf.py rohschnitt', '12_build_visuals': 'Fertigstellen: ../engine/durchlauf.py fertig',
           '14_prepare_sounddesign': 'Fertigstellen: ../engine/durchlauf.py fertig', '16_render': 'Fertigstellen: ../engine/durchlauf.py fertig'}.get(nxt, nxt)
log('Nächster Schritt:', nxt or '17_qa (Export prüfen) bzw. Nutzerabnahme')
