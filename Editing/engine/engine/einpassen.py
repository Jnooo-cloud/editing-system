"""Clips in ein anderes Bildformat einpassen (24.11.2026): Wählt der Nutzer ausdrücklich ein Reel aus Querformat-Clips (oder umgekehrt),
wird das Bild auf das Zielformat zugeschnitten statt gestaucht. Welcher Teil des Bildes bleibt, steht in reel.json -> "ausschnitt":
{"x": 0.5, "y": 0.5}, jeweils 0 bis 1 (x: 0 = linker Rand, 1 = rechter Rand; y: 0 = oben, 1 = unten). Steht "ausschnitt" im Video,
nutzen Render, Personenmasken und Gesichtserkennung denselben Zuschnitt. Ohne den Eintrag bleibt alles wie bisher.
"""


def anders(bw, bh, W, H, tol=0.02):
    """Hat das Material ein anderes Seitenverhältnis als das Video?"""
    return bool(bw and bh) and abs(bw / bh - W / H) > tol


def ausschnitt(cfg):
    a = (cfg or {}).get('ausschnitt')
    if not isinstance(a, dict): return None
    kl = lambda v: min(1.0, max(0.0, float(v))) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.5
    return {'x': kl(a.get('x', 0.5)), 'y': kl(a.get('y', 0.5))}


def masken_zusatz(cfg):
    """Namenszusatz der Personenmasken, wenn das Material zugeschnitten wird: Planung (engine/plan.py) und Render (engine/render.py)
    müssen dieselbe Maske finden. Echter Lauf am 24.11.2026: Die Planung legte matte-…-a0.50-0.50 an, der Render suchte ohne Zusatz,
    der Titel hinter dem Kopf fiel weg."""
    a = ausschnitt(cfg)
    return f"-a{a['x']:.2f}-{a['y']:.2f}" if a else ''


def filter(W, H, a=None, flags='lanczos'):
    """ffmpeg-Filter: füllend skalieren, dann auf W x H zuschneiden. Bei gleichem Seitenverhältnis schneidet er nichts weg."""
    a = a or {'x': 0.5, 'y': 0.5}
    return f"scale={W}:{H}:force_original_aspect_ratio=increase:flags={flags},crop={W}:{H}:(iw-{W})*{a['x']:.4f}:(ih-{H})*{a['y']:.4f}"
