"""Kontaktbogen (23.11.2026): mehrere Prüfbilder als ein Bild, damit der Assistent mit einem Blick prüft statt jedes Bild einzeln zu laden.
Ein einzelnes Standbild in voller Größe kostet ein Modell etwa so viel Kontext wie zwei Seiten Text, ein Bogen aus acht Bildern etwa so viel wie eines.

  bauen(bilder, ziel)   Bilder zeilenweise von links oben nach rechts unten, alle gleich breit. Gibt den Pfad zurück, bei nur einem Bild oder einem Fehler None.
"""
import subprocess
from pathlib import Path


def bauen(bilder, ziel, kachel=360, spalten=None, ffmpeg='ffmpeg'):
    bilder = [str(b) for b in bilder if Path(b).exists()]; n = len(bilder)
    if n < 2: return None
    spalten = spalten or (2 if n <= 4 else 3 if n <= 9 else 4)
    lage = '|'.join(('+'.join(['w0'] * (i % spalten)) or '0') + '_' + ('+'.join(['h0'] * (i // spalten)) or '0') for i in range(n))
    kette = ''.join(f'[{i}:v]scale={kachel}:-2,setsar=1[k{i}];' for i in range(n)) + ''.join(f'[k{i}]' for i in range(n)) + f'xstack=inputs={n}:layout={lage}:fill=black[aus]'
    cmd = [ffmpeg, '-v', 'error', '-y']
    for b in bilder: cmd += ['-i', b]
    r = subprocess.run(cmd + ['-filter_complex', kette, '-map', '[aus]', '-frames:v', '1', str(ziel)], capture_output=True, text=True)
    return Path(ziel) if r.returncode == 0 and Path(ziel).exists() else None
