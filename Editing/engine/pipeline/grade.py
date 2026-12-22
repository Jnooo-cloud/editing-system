"""Farb-Looks als LUT (fixed-rules.json -> grade): Der Look liegt als .cube auf der Kamera-Spur in Resolve (Color-Seite, Node 1).
Eine Look-Änderung braucht so keinen neuen Render: LUT tauschen (App oder Color-Seite) oder Key Output Gain für die Stärke.
Die Looks stammen aus abgenommenen Reels; dieselbe Formel rechnet die
App-Vorschau (ffmpeg lut3d mit genau dieser Datei), Vorschau = Ergebnis.

  zsh pipeline/run grade.py build          -> assets/luts/<look>.cube + presets.json neu erzeugen
  zsh pipeline/run grade.py install <look> [stärke]  -> LUT in den Resolve-Systemordner kopieren (nur dort findet Resolve sie)
Stärke (style-profile.json -> grade.strength, 0–1, Standard 1): „Look nur 60 %“ im Chat -> grade.strength = 0.6. Die LUT wird dann
zwischen neutral und dem Look gemischt (assets/luts/staerke/<look>-60.cube) und gilt überall gleich (Kamera, Stock im 50/50, Comp).
"""
import json, shutil, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LUTS = ROOT / 'assets' / 'luts'
SYS = Path('/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT/editing-system')
N = 33

# Parameter wie analysis/tag159/grade/looks.py im Arbeitsprojekt (slope/offset/power = CDL, hi = weiches Lichter-Knie ab 0,70)
LOOKS = {   # klar verschiedene Richtungen, alle bewusst leicht dosiert (mix) 29.09.2026; „dunkel“ = eigener Look seit
    'warm': {'label': 'Warm Golden', 'desc': 'sonnig und warm, weiche Haut', 'mix': .45,
             'p': dict(slope=(1.06, 1.0, .9), offset=(.01, 0, -.02), power=1.02, contrast=.08, sat=1.1, hi=.3)},
    'kuehl': {'label': 'Kühl & Clean', 'desc': 'frisch, leicht bläulich, sauberes Weiß', 'mix': .45,
              'p': dict(slope=(.94, 1.0, 1.08), offset=(-.01, 0, .015), power=1.0, contrast=.12, sat=.95)},
    'cinema': {'label': 'Teal & Orange', 'desc': 'Kino-Look: Schatten petrol, Haut warm', 'mix': .45,
               'p': dict(shadow_tint=(-.05, .02, .06), high_tint=(.05, .015, -.05), contrast=.14, sat=1.08, power=1.03)},
    'moody': {'label': 'Moody', 'desc': 'dunkel und ruhig, wenig Farbe, grünliche Schatten', 'mix': .5,
              'p': dict(offset=(-.03,) * 3, power=1.12, contrast=.16, sat=.62, shadow_tint=(-.03, .025, .01), high_tint=(.015, .01, -.01), hi=.45)},
    'dunkel': {'label': 'Dunkel & Warm', 'desc': 'dunkel, leicht warm, ruhige Lichter', 'mix': .8,   # 30.09.2026: „02b noch dunkler“ mit 80 %
               'p': dict(slope=(.9, .8775, .837), offset=(-.035,) * 3, power=1.09, knee=1.3, contrast=.18, sat=1.05)},
    'punch': {'label': 'Punch', 'desc': 'knallig und satt, kräftiger Kontrast', 'mix': .45,
              'p': dict(offset=(-.025,) * 3, power=1.05, contrast=.22, sat=1.24, hi=.35)},
}


def look(c, p):
    c = np.clip(c * np.array(p.get('slope', (1, 1, 1))) + np.array(p.get('offset', (0, 0, 0))), 0, 1) ** p.get('power', 1.)
    if p.get('lift'):  # Schwarzwerte anheben (matter Film-Look)
        c = p['lift'] + c * (1 - p['lift'])
    if p.get('knee'):  # Lichter-Knie ab 0,60 (Tag-161-Formel, analysis/tag161/grade/looks.py): helle Flächen (Tisch) nicht ausbrennen
        e = np.maximum(c - .6, 0); c = np.where(c > .6, .6 + e / (1 + p['knee'] * e / .4), c)
    hi = p.get('hi', 0)
    if hi:
        k = .70; c = np.where(c > k, k + (c - k) / (1 + hi * (c - k) / (1 - k)), c)
    d = c - .42; c = np.clip(c + d * p.get('contrast', 0) * np.clip(1 - np.abs(d) * 1.6, 0, 1), 0, 1)
    l = (c * [.2126, .7152, .0722]).sum(-1, keepdims=True)
    if p.get('shadow_tint') or p.get('high_tint'):  # Split-Toning: Schatten und Lichter getrennt einfärben
        w = np.clip(l, 0, 1)
        c = c + (1 - w) ** 2 * np.array(p.get('shadow_tint', (0, 0, 0))) + w ** 2 * np.array(p.get('high_tint', (0, 0, 0)))
        l = (np.clip(c, 0, 1) * [.2126, .7152, .0722]).sum(-1, keepdims=True)
    c = l + (c - l) * p.get('sat', 1.)
    return np.clip(c, 0, 1)


def build():
    LUTS.mkdir(parents=True, exist_ok=True); g = np.linspace(0, 1, N)
    b, gg, r = np.meshgrid(g, g, g, indexing='ij'); c = np.stack([r, gg, b], -1).reshape(-1, 3)  # .cube: R läuft am schnellsten
    for key, L in LOOKS.items():
        y = c + (look(c, L['p']) - c) * L['mix']
        with open(LUTS / f'{key}.cube', 'w') as f:
            f.write(f'TITLE "{L["label"]}"\nLUT_3D_SIZE {N}\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n')
            f.writelines('%.6f %.6f %.6f\n' % tuple(v) for v in y)
    (LUTS / 'presets.json').write_text(json.dumps({k: {'label': v['label'], 'desc': v['desc'], 'file': f'{k}.cube'} for k, v in LOOKS.items()},
                                                  indent=1, ensure_ascii=False))
    print('LUTs:', ', '.join(LOOKS))


def lut_file(key, strength=1.0):
    """Pfad der LUT für Look + Stärke (0–1). 1 = die mitgelieferte Datei; sonst einmal gemischt und gespeichert."""
    src = LUTS / f'{key}.cube'
    if not src.exists():
        raise SystemExit(f'Look {key} unbekannt ({", ".join(LOOKS)})')
    s = min(1.0, max(0.0, float(strength)))
    if s >= 0.999:
        return src
    dst = LUTS / 'staerke' / f'{key}-{round(s * 100)}.cube'
    if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
        lines = src.read_text().splitlines(); head = [l for l in lines if l[:1].isalpha()]; vals = np.array([[float(x) for x in l.split()] for l in lines if l[:1].isdigit() or l[:1] == '-'])
        g = np.linspace(0, 1, N); b, gg, r = np.meshgrid(g, g, g, indexing='ij'); c = np.stack([r, gg, b], -1).reshape(-1, 3)
        y = c + (vals - c) * s; dst.parent.mkdir(exist_ok=True)
        dst.write_text('\n'.join(head) + '\n' + ''.join('%.6f %.6f %.6f\n' % tuple(v) for v in y))
    return dst


def install(key, strength=1.0):
    """LUT nach /Library/.../LUT/editing-system/ kopieren (der Resolve-Installer legt den Ordner für alle beschreibbar an).
    Liefert den Pfad, den Resolve in SetLUT erwartet (relativ zum LUT-Ordner)."""
    src = lut_file(key, strength)
    SYS.mkdir(parents=True, exist_ok=True); dst = SYS / src.name
    if not dst.exists() or dst.read_bytes() != src.read_bytes():
        shutil.copyfile(src, dst)
    return f'{SYS.name}/{src.name}'


if __name__ == '__main__':
    if sys.argv[1:2] == ['build']:
        build()
    elif sys.argv[1:2] == ['install']:
        print(install(sys.argv[2], float(sys.argv[3]) if sys.argv[3:] else 1.0))
    else:
        print(__doc__)
