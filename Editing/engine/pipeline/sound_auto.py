"""Sounds an Schnitten und Einblendungen nach dem Stil setzen (26.11.2026). Der Stil sagt in sound.auto, an welchem Anteil der Stellen welche
Sound-Art liegt (gemessen am Vorbild mit engine/referenz.py, Vorschlag in analyse/<video>/stilwerte.json):
  "auto": {"use": true, "schnitt": {"art": "whoosh", "anteil": 0.6}, "einblendung": {"art": "plop", "anteil": 0.8}}
Die Stellen werden gleichmäßig verteilt (bei 0,5 jede zweite), die Spitze des Sounds liegt auf dem Ereignis. Wo der Schnittplan schon einen
Sound hat (±0,35 s), kommt keiner dazu. Ohne use: true passiert nichts."""


def setzen(auto, kinds, specs, schnitte, einblendungen, fps, abstand_s=0.35):
    if not isinstance(auto, dict) or not auto.get('use'): return []
    belegt = [s['frame'] + s.get('peak_frames', 0) for s in specs]; neu = []
    for ziel, stellen in (('schnitt', schnitte), ('einblendung', einblendungen)):
        r = auto.get(ziel) or {}; art = r.get('art'); anteil = float(r.get('anteil') or 0)
        if not art or art not in kinds or anteil <= 0: continue
        konto = 0.0
        for f in sorted(int(x) for x in stellen):
            konto += min(anteil, 1.0)
            if konto < 1 - 1e-9: continue
            if any(abs(f - b) < abstand_s * fps for b in belegt): continue
            konto -= 1; d = dict(kinds[art]); start = f - d.get('peak_frames', 0)
            s = dict(d, kind=art, frame=max(0, start), take=0, why=f'{art} @ {ziel} (Stil, sound.auto)'); neu.append(s); belegt.append(f)
    return neu
